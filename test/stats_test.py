import pathlib

import matplotlib
import matplotlib.pyplot
import numpy
import pandas
import pytest

import hetnetpy.readwrite
import hetnetpy.stats

matplotlib.use("Agg")


@pytest.fixture
def graph():
    directory = pathlib.Path(__file__).parent.absolute()
    path = directory.joinpath("data/disease-gene-example-graph.json")
    return hetnetpy.readwrite.read_graph(path)


def test_plot_degrees(graph, tmp_path):
    path = tmp_path.joinpath("degrees.pdf")
    hetnetpy.stats.plot_degrees(graph, path)
    assert path.read_bytes().startswith(b"%PDF")


def test_histogram_limits_bins():
    """Heavy-tailed degrees should not produce thousands of bars."""
    degrees = [1 + 4000 // i for i in range(1, 3001)]
    assert len(numpy.histogram_bin_edges(degrees, bins="auto")) > 51
    _, axes = matplotlib.pyplot.subplots()
    hetnetpy.stats._plot_histogram(degrees, ax=axes)
    assert len(axes.patches) == 50


def test_degrees_to_excel(graph, tmp_path):
    path = tmp_path.joinpath("degrees.xlsx")
    hetnetpy.stats.degrees_to_excel(graph, path)
    sheets = pandas.read_excel(path, sheet_name=None)
    metanode_to_nodes = graph.get_metanode_to_nodes()
    assert {name: len(df) for name, df in sheets.items()} == {
        str(metanode): len(nodes) for metanode, nodes in metanode_to_nodes.items()
    }


def test_summary_dataframes(graph):
    metanode_df = hetnetpy.stats.get_metanode_df(graph)
    assert metanode_df["nodes"].sum() == graph.n_nodes
    metaedge_df = hetnetpy.stats.get_metaedge_df(graph)
    assert metaedge_df["edges"].sum() == graph.n_edges
    style_df = hetnetpy.stats.get_metaedge_style_df(graph.metagraph)
    assert len(style_df) == graph.metagraph.n_edges + graph.metagraph.n_inverts
