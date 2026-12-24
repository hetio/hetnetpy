import functools
import itertools
import operator
import textwrap

import hetnetpy.hetnet


def export_neo4j(graph, uri, node_queue=200, edge_queue=5, show_progress=False):
    """Export hetnet to neo4j"""
    import py2neo

    if show_progress:
        from tqdm import tqdm

    if isinstance(uri, py2neo.Graph):
        db_graph = uri
    else:
        db_graph = py2neo.Graph(uri)

    # Delete all existing nodes
    db_graph.delete_all()

    # Create uniqueness constrains and indexes
    schema = db_graph.schema
    assert schema is not None
    for metanode in graph.metagraph.get_nodes():
        label = metanode.neo4j_label
        if "identifier" not in schema.get_uniqueness_constraints(label):
            schema.create_uniqueness_constraint(label, "identifier")
        if "name" not in schema.get_indexes(label):
            schema.create_index(label, "name")

    # Create nodes
    creator = Creator(db_graph, node_queue)

    queue = graph.get_nodes()
    if show_progress:
        queue = tqdm(queue, total=graph.n_nodes, desc="Importing nodes")

    for node in queue:
        label = node.metanode.neo4j_label
        data = sanitize_data(node.data)
        neo_node = py2neo.Node(
            label, identifier=node.identifier, name=node.name, **data
        )
        creator.append(neo_node)
    creator.create()

    # Create edges
    creator = Creator(db_graph, edge_queue)

    queue = graph.get_edges(exclude_inverts=True)
    if show_progress:
        queue = tqdm(queue, total=graph.n_edges, desc="Importing edges")

    for edge in queue:
        metaedge = edge.metaedge
        rel_type = metaedge.neo4j_rel_type
        source_label = metaedge.source.neo4j_label
        target_label = metaedge.target.neo4j_label
        source = db_graph.nodes.match(
            source_label, identifier=edge.source.identifier
        ).first()
        target = db_graph.nodes.match(
            target_label, identifier=edge.target.identifier
        ).first()
        data = sanitize_data(edge.data)
        neo_rel = py2neo.Relationship(source, rel_type, target, **data)
        creator.append(neo_rel)
    creator.create()

    return db_graph


class Creator(list):
    """Batch creation of py2neo objects"""

    def __init__(self, db_graph, max_queue_size=25):
        super().__init__()
        self.db_graph = db_graph
        self.max_queue_size = max_queue_size
        self.n_created = 0

    def append(self, x):
        super().append(x)
        if len(self) >= self.max_queue_size:
            self.create()

    def create(self):
        if not self:
            return

        # http://stackoverflow.com/a/37697792/4651668
        self.db_graph.create(functools.reduce(operator.or_, self))

        self.n_created += len(self)
        del self[:]


def as_label(metanode):
    """
    Retrieve neo4j-style label for a metanode.
    """
    import warnings

    warnings.warn(
        "hetnetpy.neo4j.as_label is deprecated. Use metanode.neo4j_label instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    return metanode.neo4j_label


def as_type(metaedge):
    """
    Convert metaedge to a rel_type-formatted str.
    """
    import warnings

    warnings.warn(
        "hetnetpy.neo4j.as_type is deprecated. Use metaedge.neo4j_rel_type instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    assert isinstance(metaedge, hetnetpy.hetnet.MetaEdge)
    return metaedge.neo4j_rel_type


def sanitize_data(data):
    """Create neo4j safe properties"""
    from pandas import isnull

    sanitized = dict()
    for k, v in data.items():
        if isinstance(v, list):
            sanitized[k] = v
            continue
        if isnull(v):
            continue
        if v is None:
            continue
        sanitized[k] = v
    return sanitized


def metapath_to_metarels(metapath):
    return tuple(metaedge_to_metarel(metaedge) for metaedge in metapath)


@functools.lru_cache
def metaedge_to_metarel(metaedge):
    return (
        metaedge.source.neo4j_label,
        metaedge.target.neo4j_label,
        metaedge.neo4j_rel_type,
        metaedge.direction,
    )


def cypher_path(metarels):
    """
    Format a metapath for cypher.
    """
    # Convert metapath to metarels
    if isinstance(metarels, hetnetpy.hetnet.MetaPath):
        metarels = metapath_to_metarels(metarels)

    # Create cypher query
    q = f"(n0:{metarels[0][0]})"
    for i, (_source_label, target_label, rel_type, direction) in enumerate(metarels):
        kwargs = {
            "i": i + 1,
            "rel_type": rel_type,
            "target_label": f":{target_label}" if i + 1 == len(metarels) else "",
            "dir0": "<-" if direction == "backward" else "-",
            "dir1": "->" if direction == "forward" else "-",
        }
        q += "{dir0}[:{rel_type}]{dir1}(n{i}{target_label})".format(**kwargs)
    return q


def construct_degree_clause(metarels):
    """
    Create a Cypher query clause that calculates the degree of each node

    Parameters
    ----------
    metarels : a metarels or MetaPath object
        the metapath to create the clause for
    """

    degree_strs = list()
    for i, (source_label, target_label, rel_type, direction) in enumerate(metarels):
        kwargs = {
            "i0": i,
            "i1": i + 1,
            "source_label": source_label,
            "target_label": target_label,
            "rel_type": rel_type,
            "dir0": "<-" if direction == "backward" else "-",
            "dir1": "->" if direction == "forward" else "-",
        }
        degree_strs.append(
            textwrap.dedent(
                """\
            size((n{i0}){dir0}[:{rel_type}]{dir1}()),
            size((){dir0}[:{rel_type}]{dir1}(n{i1}))"""
            ).format(**kwargs)
        )
    degree_query = ",\n".join(degree_strs)

    return degree_query


def construct_using_clause(metarels, join_hint, index_hint, property="name"):
    """
    Create a Cypher query clause that gives the planner hints to speed up the query

    Parameters
    ----------
    metarels : a metarels or MetaPath object
        the metapath to create the clause for
    join_hint : 'midpoint', bool, or int
        whether to add a join hint to tell neo4j to traverse form both ends of
        the path and join at a specific index. `'midpoint'` or `True` specifies
        joining at the middle node in the path (rounded down if an even number
        of nodes). `False` specifies not to add a join hint. An int specifies
        the node to join on.
    index_hint : bool
        whether to add index hints which specifies the properties of the source
        and target nodes to use for lookup. Neo4j rejects a
        `join_hint` on the source or target node when `index_hint` is enabled.
    property : str
        which property the index hints refer to, i.e. the property used for
        source and target node lookup
    """
    using_query = ""
    # Specify index hint for node lookup
    if index_hint:
        using_query = "\n" + textwrap.dedent(
            """\
        USING INDEX n0:{source_label}({property})
        USING INDEX n{length}:{target_label}({property})
        """
        ).rstrip().format(
            property=property,
            source_label=metarels[0][0],
            target_label=metarels[-1][1],
            length=len(metarels),
        )

    # Specify join hint with node to join on
    if join_hint is not False:
        if join_hint is True or join_hint == "midpoint":
            join_hint = len(metarels) // 2
            if index_hint and join_hint == 0:
                # the midpoint of a single edge is the source node, which already has
                # an index hint, and Neo4j rejects two hints for the same node
                return using_query
        join_hint = int(join_hint)
        assert join_hint >= 0
        assert join_hint <= len(metarels)
        using_query += f"\nUSING JOIN ON n{join_hint}"

    return using_query


def construct_unique_nodes_clause(metarels, unique_nodes):
    """
    Create a Cypher query clause that gives the planner hints to speed up the query

    Parameters
    ----------
    metarels : a metarels or MetaPath object
        the metapath to create the clause for
    unique_nodes : bool or str
        whether to exclude paths with duplicate nodes. To not enforce node
        uniqueness, use `False`. Methods for enforcing node uniqueness are:
        `nested` the path-length independent query (`ALL (x IN nodes(path) WHERE size(filter(z IN nodes(path) WHERE z = x)) = 1)`)
        `expanded` for the combinatorial and path-length dependent form (`NOT (n0=n1 OR n0=n2 OR n0=n3 OR n1=n2 OR n1=n3 OR n2=n3)`).
        `labeled` to perform an intelligent version of `expanded` where only
        nodes with the same label are checked for duplicity. Specifying `True`,
        which is the default, uses the `labeled` method.
    """
    if unique_nodes == "nested":
        unique_nodes_query = "\nAND ALL (x IN nodes(path) WHERE size(filter(z IN nodes(path) WHERE z = x)) = 1)"
    elif unique_nodes == "expanded":
        pairs = itertools.combinations(range(len(metarels) + 1), 2)
        unique_nodes_query = format_expanded_clause(pairs)
    elif unique_nodes == "labeled" or unique_nodes is True:
        labels = [metarel[0] for metarel in metarels]
        labels.append(metarels[-1][1])
        label_to_nodes = dict()
        for i, label in enumerate(labels):
            label_to_nodes.setdefault(label, list()).append(i)
        pairs = list()
        for nodes in label_to_nodes.values():
            pairs.extend(itertools.combinations(nodes, 2))
        unique_nodes_query = format_expanded_clause(pairs)
    else:
        assert unique_nodes is False
        unique_nodes_query = ""

    return unique_nodes_query


def create_path_return_clause(path_style="list", return_property="name"):
    """
    Create a Cypher query clause to return paths. If path_style is 'list' or 'string',
    then the return_property is extracted for each node along the path. If path_style
    is 'id_lists', then two lists (node_ids and rel_ids) are returned of neo4j databse ids.
    As formatting the output as a string is less efficient in terms of database
    hits, 'list' is the default style.

    Parameters
    ----------
    path_style : str
        the way the user wants the path returned. Currently supported options
        are 'list', 'string', and 'id_lists'
    return_property : str
        which node property to use to describe the path
    """
    if path_style == "string":
        return f"substring(reduce(s = '', node IN nodes(path)| s + '–' + node.{return_property}), 1) AS path,"
    elif path_style == "list":
        return f"[node in nodes(path) | node.{return_property}] AS path,"
    elif path_style == "id_lists":
        return (
            "[node IN nodes(path) | id(node)] AS node_ids,\n"
            "[rel IN relationships(path) | id(rel)] AS rel_ids,"
        )
    else:
        err_string = (
            f"{path_style} is not a style currently implemented by create_path_return_clause. "
            "Valid styles are 'list', 'string', and 'id_lists'."
        )
        raise ValueError(err_string)


def construct_dwpc_query(
    metarels, property="name", join_hint="midpoint", index_hint=False, unique_nodes=True
):
    """
    Create a cypher query for computing the *DWPC* for a type of path.

    Parameters
    ----------
    metarels : a metarels or MetaPath object
        the metapath (path type) to create a query for
    property : str
        which property to use for soure and target node lookup
    join_hint : 'midpoint', bool, or int
        whether to add a join hint to tell neo4j to traverse form both ends of
        the path and join at a specific index. `'midpoint'` or `True` specifies
        joining at the middle node in the path (rounded down if an even number
        of nodes). `False` specifies not to add a join hint. An int specifies
        the node to join on.
    index_hint : bool
        whether to add index hints which specifies the properties of the source
        and target nodes to use for lookup. Neo4j rejects a
        `join_hint` on the source or target node when `index_hint` is enabled.
    unique_nodes : bool or str
        whether to exclude paths with duplicate nodes. To not enforce node
        uniqueness, use `False`. Methods for enforcing node uniqueness are:
        `nested` the path-length independent query (`ALL (x IN nodes(path) WHERE size(filter(z IN nodes(path) WHERE z = x)) = 1)`)
        `expanded` for the combinatorial and path-length dependent form (`NOT (n0=n1 OR n0=n2 OR n0=n3 OR n1=n2 OR n1=n3 OR n2=n3)`).
        `labeled` to perform an intelligent version of `expanded` where only
        nodes with the same label are checked for duplicity. Specifying `True`,
        which is the default, uses the `labeled` method.
    """
    # Convert metapath to metarels
    if isinstance(metarels, hetnetpy.hetnet.MetaPath):
        metarels = metapath_to_metarels(metarels)

    # create cypher path query
    metapath_query = cypher_path(metarels)

    # create cypher path degree query
    degree_query = construct_degree_clause(metarels)

    using_query = construct_using_clause(metarels, join_hint, index_hint, property)

    # Unique node constraint (pevent paths with duplicate nodes)
    unique_nodes_query = construct_unique_nodes_clause(metarels, unique_nodes)

    # combine cypher fragments into a single query and add DWPC logic
    query = (
        textwrap.dedent(
            """\
        MATCH path = {metapath_query}{using_query}
        WHERE n0.{property} = {{ source }}
        AND n{length}.{property} = {{ target }}{unique_nodes_query}
        WITH
        [
        {degree_query}
        ] AS degrees, path
        RETURN
        count(path) AS PC,
        sum(reduce(pdp = 1.0, d in degrees| pdp * d ^ -{{ w }})) AS DWPC
        """
        )
        .rstrip()
        .format(
            metapath_query=metapath_query,
            using_query=using_query,
            unique_nodes_query=unique_nodes_query,
            degree_query=degree_query,
            length=len(metarels),
            property=property,
        )
    )

    return query


def construct_pdp_query(
    metarels,
    dwpc=None,
    path_style="list",
    return_property="name",
    property="name",
    join_hint="midpoint",
    index_hint=False,
    unique_nodes=True,
    aggregate_columns=False,
):
    """
    Create a Cypher query for computing the path degree product for a type of path.
    This function is very similar to construct_dwpc_query, with the main changes occuring in the
    query's aggregation level.

    Parameters
    ----------
    metarels : a metarels or MetaPath object
        the metapath (path type) to create a query for
    dwpc : int
        the degree-weighted path count for the metapath. If dwpc is not provided,
        a subquery will be added to calculate it.
    path_style: str
        the style in which the path information should be returned. This style is
        used by the create_path_return_clause function
    return_property: str
        the property used to represent nodes in the returned path
    property : str
        which property to use for soure and target node lookup
    join_hint : 'midpoint', bool, or int
        whether to add a join hint to tell neo4j to traverse form both ends of
        the path and join at a specific index. `'midpoint'` or `True` specifies
        joining at the middle node in the path (rounded down if an even number
        of nodes). `False` specifies not to add a join hint. An int specifies
        the node to join on.
    index_hint : bool
        whether to add index hints which specifies the properties of the source
        and target nodes to use for lookup. Neo4j rejects a
        `join_hint` on the source or target node when `index_hint` is enabled.
    unique_nodes : bool or str
        whether to exclude paths with duplicate nodes. To not enforce node
        uniqueness, use `False`. Methods for enforcing node uniqueness are:
        `nested` the path-length independent query (`ALL (x IN nodes(path) WHERE size(filter(z IN nodes(path) WHERE z = x)) = 1)`)
        `expanded` for the combinatorial and path-length dependent form (`NOT (n0=n1 OR n0=n2 OR n0=n3 OR n1=n2 OR n1=n3 OR n2=n3)`).
        `labeled` to perform an intelligent version of `expanded` where only
        nodes with the same label are checked for duplicity. Specifying `True`,
        which is the default, uses the `labeled` method.
    aggregate_columns : bool
        whether to return two extra columns (PC and DWPC) that are the same for every path.
    """
    # Convert metapath to metarels
    if isinstance(metarels, hetnetpy.hetnet.MetaPath):
        metarels = metapath_to_metarels(metarels)

    # create cypher path query
    metapath_query = cypher_path(metarels)

    # create cypher path degree query
    degree_query = construct_degree_clause(metarels)

    using_query = construct_using_clause(metarels, join_hint, index_hint, property)

    # Unique node constraint (pevent paths with duplicate nodes)
    unique_nodes_query = construct_unique_nodes_clause(metarels, unique_nodes)

    # decide how the path will be returned
    path_query = create_path_return_clause(
        path_style=path_style, return_property=return_property
    )

    # combine cypher fragments into a single query and add PDP logic
    query = ""
    if dwpc is not None:
        query = (
            textwrap.dedent(
                """\
            MATCH path = {metapath_query}{using_query}
            WHERE n0.{property} = {{ source }}
            AND n{length}.{property} = {{ target }}{unique_nodes_query}
            WITH
            [
            {degree_query}
            ] AS degrees, path
            WITH path, reduce(pdp = 1.0, d in degrees| pdp * d ^ -{{ w }}) AS PDP
            RETURN
            {path_query}
            PDP,
            100 * (PDP / {dwpc}) AS percent_of_DWPC
            ORDER BY percent_of_DWPC DESC
            """
            )
            .rstrip()
            .format(
                metapath_query=metapath_query,
                using_query=using_query,
                unique_nodes_query=unique_nodes_query,
                degree_query=degree_query,
                length=len(metarels),
                property=property,
                path_query=path_query,
                dwpc=dwpc,
            )
        )

    # https://stackoverflow.com/questions/54245415/
    else:
        query = (
            textwrap.dedent(
                """\
            MATCH path = {metapath_query}{using_query}
            WHERE n0.{property} = {{ source }}
            AND n{length}.{property} = {{ target }}{unique_nodes_query}
            WITH
            [
            {degree_query}
            ] AS degrees, path
            WITH path, reduce(pdp = 1.0, d in degrees| pdp * d ^ -{{ w }}) AS PDP
            WITH collect({{paths: path, PDPs: PDP}}) AS data_maps, count(path) AS PC, sum(PDP) AS DWPC
            UNWIND data_maps AS data_map
            WITH data_map.paths AS path, data_map.PDPs AS PDP, PC, DWPC
            RETURN
              {path_query}
              PDP,
              100 * (PDP / DWPC) AS percent_of_DWPC{return_extras}
            ORDER BY percent_of_DWPC DESC
            """
            )
            .rstrip()
            .format(
                metapath_query=metapath_query,
                using_query=using_query,
                unique_nodes_query=unique_nodes_query,
                degree_query=degree_query,
                length=len(metarels),
                property=property,
                path_query=path_query,
                return_extras=",\n  PC, DWPC" if aggregate_columns else "",
            )
        )

    return query


def format_expanded_clause(pairs):
    """
    Given an iterable of node-index pairs, return a cypher `WHERE` clause
    for excluding paths where a pair of nodes are equal.
    """
    if not pairs:
        return ""
    return "\nAND " + " AND ".join(f"n{a} <> n{b}" for a, b in pairs)
