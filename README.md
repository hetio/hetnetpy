# Hetnets in Python

[![GitHub Actions CI Build Status](https://img.shields.io/github/actions/workflow/status/hetio/hetnetpy/build.yaml?branch=main&label=actions&style=for-the-badge&logo=github&logoColor=white)](https://github.com/hetio/hetnetpy/actions)
[![PyPI](https://img.shields.io/pypi/v/hetnetpy.svg?style=for-the-badge&logo=PyPI&logoColor=white)](https://pypi.org/project/hetnetpy/)
[![Zenodo DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.597438-1682D4?style=for-the-badge&logo=zenodo&logoColor=white)](https://doi.org/10.5281/zenodo.597438)
[![GitHub issues](https://img.shields.io/github/issues/hetio/hetnetpy.svg?style=for-the-badge&logo=github&logoColor=white)](https://github.com/hetio/hetnetpy/issues)

## Overview

Hetnetpy is a Python 3 package for creating, querying, and operating on hetnets.
This software provides convenient data structures for hetnets, as well as algorithms for edge prediction.
It is specifically tailored and streamlined for hetnets compared to other more generic network software.
See https://het.io/software for additional software packages designed specifically for hetnets.

## Package relocation

Note that this package was previously named `hetio`, available at the following repositories:

- <https://github.com/hetio/hetnetpy> (current)
- <https://github.com/hetio/hetio> (former)
- <https://github.com/dhimmel/hetio> (former)

In July 2019, the package was [renamed](https://github.com/hetio/hetnetpy/issues/40) to `hetnetpy` to more clearly represent its functionality and disambiguate it from other products.

## Background

**Hetnets**: Hetnets, also [called](https://doi.org/10.15363/thinklab.d104) *heterogeneous information networks*, are graphs with multiple node and edge types. Hetnets are both multipartite and multirelational. They provide a scalable, intuitive, and frictionless structure for data integration.

**Purpose**: This package provides data structures for hetnets and algorithms for [edge prediction](http://het.io/hnep/). It only supports hetnets, which is its primary advantage compared to other network software. Node/edge attributes and edge directionality are supported.

**Impetus**: Development originated with a [study](https://doi.org/10.1371/journal.pcbi.1004259 "Heterogeneous Network Edge Prediction: A Data Integration Approach to Prioritize Disease-Associated Genes") to predict disease-associated genes and continues with a successive [study](https://doi.org/10.7554/eLife.26726 "Systematic integration of biomedical knowledge prioritizes drugs for repurposing") to repurpose drugs.

**Caution**: Documentation is currently spotty, testing coverage is moderate, and the API is not fully stable. Contributions are welcome. Please use [GitHub Issues](https://github.com/hetio/hetnetpy/issues) for feedback, questions, or troubleshooting.

## Installation

[![PyPI](https://img.shields.io/pypi/v/hetnetpy.svg?logo=pypi&logoColor=white)](https://pypi.org/project/hetnetpy/)

To install the current PyPI version (recommended), run:

```sh
pip install hetnetpy
```

Some modules need optional dependencies, which are available as extras:

- `hetnetpy[matrix]` for adjacency matrices in `hetnetpy.matrix`
- `hetnetpy[neo4j]` for exporting to Neo4j with `hetnetpy.neo4j`
- `hetnetpy[stats]` for summary tables and plots in `hetnetpy.stats`.
  Writing Excel files also needs a package such as `openpyxl`.

For the latest GitHub version, run:

```sh
pip install git+https://github.com/hetio/hetnetpy.git
```

## Design

A Graph object stores a heterogeneous network and relies on the following classes:

1. Graph
2. MetaGraph
3. Edge
4. MetaEdge

## Development

```sh
# install the package and its dev dependency group
uv sync

# install git hooks
uv run prek install

# run all prek checks
uv run prek run --all-files

# run tests, some of which need internet access
uv run pytest
```

Maintainers create releases on [GitHub](https://github.com/hetio/hetnetpy/releases/new).
The release workflow then builds the distribution and uploads it to PyPI using [trusted publishing](https://docs.pypi.org/trusted-publishers/).
The version is inferred from the Git tag using [setuptools_scm](https://github.com/pypa/setuptools_scm/).

## License

This repository is dual licensed, available under either or both of the following licenses:

1. BSD-2-Clause Plus Patent License at [`LICENSE-BSD.md`](LICENSE-BSD.md)
2. CC0 1.0 Universal Public Domain Dedication at [`LICENSE-CC0.md`](LICENSE-CC0.md)
