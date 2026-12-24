import importlib
import platform
import warnings

import pytest


@pytest.mark.skipif(
    platform.system() == "Windows",
    reason="symlink hetio directory does not install as package on Windows",
)
def test_relocation_warning():
    """
    https://github.com/hetio/hetnetpy/issues/40
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        hetio = importlib.import_module("hetio")

    # Reload module to ensure warning tiggers
    with pytest.warns(FutureWarning, match="package has been renamed to 'hetnetpy'"):
        importlib.reload(hetio)


@pytest.mark.filterwarnings("error")
def test_no_relocation_warning():
    """
    https://github.com/hetio/hetnetpy/issues/40
    """
    import hetnetpy

    # Reload module to ensure warning tiggers
    importlib.reload(hetnetpy)
