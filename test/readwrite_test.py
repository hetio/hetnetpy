import http.server
import json
import os
import threading

import pytest

import hetnetpy.hetnet
import hetnetpy.readwrite

directory = os.path.dirname(os.path.abspath(__file__))

formats = ["json", "pkl"]

extensions = ["", ".gz", ".bz2", ".xz"]


def read_hetionet_v1_0_metagraph(path, extensions=None):
    """
    Test reading Hetionet v1.0 metagraph for extension options
    """
    if extensions is None:
        extensions = [""]
    for ext in extensions:
        metagraph = hetnetpy.readwrite.read_metagraph(path + ext)
        assert metagraph.n_nodes == 11
        assert metagraph.n_edges == 24


def test_metagraph_reading_from_urls():
    """
    Test reading metagraphs from URLs.
    """
    url = "https://github.com/{repo}/raw/{commit}/{path}".format(
        repo="hetio/hetnetpy",
        commit="main",
        path="test/data/hetionet-v1.0-metagraph.json",
    )
    read_hetionet_v1_0_metagraph(url, extensions)


def test_metagraph_reading_from_paths():
    """
    Test reading metagraphs from paths.
    """
    path = os.path.join(directory, "data", "hetionet-v1.0-metagraph.json")
    read_hetionet_v1_0_metagraph(path, extensions)


def test_metagraph_reading_no_abbrev():
    """
    Test reading metagraph without abbreviations from path.
    """
    path = os.path.join(directory, "data", "hetionet-v1.0-metagraph-no-abbrev.json")
    read_hetionet_v1_0_metagraph(path)


@pytest.fixture
def small_graph():
    metagraph = hetnetpy.hetnet.MetaGraph.from_edge_tuples(
        [("Gene", "Disease", "association", "both")]
    )
    graph = hetnetpy.hetnet.Graph(metagraph)
    gene = graph.add_node("Gene", "g1", name="TNF-α")
    disease = graph.add_node("Disease", "d1", name="Sjögren syndrome")
    graph.add_edge(gene, disease, "association", "both", {"score": 0.5})
    return graph


@pytest.mark.parametrize("extension", ["", ".gz"])
def test_table_bytes_do_not_depend_on_platform(small_graph, tmp_path, extension):
    """
    On Windows, rows were separated by blank lines and characters outside of the
    system encoding raised an error.
    """
    path = tmp_path.joinpath(f"nodes.tsv{extension}")
    hetnetpy.readwrite.write_nodetable(small_graph, path)
    with hetnetpy.readwrite.open_read_file(path, text_mode=False) as read_file:
        assert read_file.read().decode("utf-8").split("\r\n") == [
            "id\tname\tkind",
            "Disease::d1\tSjögren syndrome\tDisease",
            "Gene::g1\tTNF-α\tGene",
            "",
        ]
    path = tmp_path.joinpath(f"edges.sif{extension}")
    hetnetpy.readwrite.write_sif(small_graph, path)
    with hetnetpy.readwrite.open_read_file(path, text_mode=False) as read_file:
        assert read_file.read().decode("utf-8").split("\r\n") == [
            "source\tmetaedge\ttarget",
            "Gene::g1\tGaD\tDisease::d1",
            "",
        ]


def test_read_unescaped_json(small_graph, tmp_path):
    """JSON is UTF-8 whatever the system encoding."""
    path = tmp_path.joinpath("graph.json")
    writable = hetnetpy.readwrite.writable_from_graph(small_graph)
    path.write_text(json.dumps(writable, ensure_ascii=False), encoding="utf-8")
    graph = hetnetpy.readwrite.read_graph(path)
    assert graph.get_node(("Gene", "g1")).name == "TNF-α"


@pytest.mark.parametrize("extension", [".json", ".json.gz", ".pkl", ".pkl.gz"])
def test_read_url_without_charset(small_graph, tmp_path, extension):
    """
    Test reading from a server that does not state the character set, as is usual
    for JSON.
    """
    path = tmp_path.joinpath(f"graph{extension}")
    hetnetpy.readwrite.write_graph(small_graph, path)

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.end_headers()
            self.wfile.write(path.read_bytes())

        def log_message(self, format, *args):
            pass

    with http.server.HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/graph{extension}"
            graph = hetnetpy.readwrite.read_graph(url)
        finally:
            server.shutdown()
            thread.join()
    assert graph.n_nodes == 2
    assert graph.n_edges == 1
