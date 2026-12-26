"""Make the pure-stdlib submodules importable when inspect_ai is not installed."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

PACKAGE = "formal_spec_integrity"
SRC_DIR = Path(__file__).resolve().parents[1] / "src" / PACKAGE

if importlib.util.find_spec("inspect_ai") is None:
    # The package __init__ imports inspect_ai: register the package without running it.
    _spec = importlib.util.spec_from_file_location(
        PACKAGE, SRC_DIR / "__init__.py", submodule_search_locations=[str(SRC_DIR)]
    )
    assert _spec is not None
    sys.modules[PACKAGE] = importlib.util.module_from_spec(_spec)
