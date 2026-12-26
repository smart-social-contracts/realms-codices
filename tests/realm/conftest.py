"""The layered codices on the realm's own code, in process: realms-gos's test harness (tests/ggg), read from the checkout
REALM_BACKEND points into. Skipped where what that harness needs is not installed."""

import importlib.util
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
BACKEND = pathlib.Path(os.environ.get("REALM_BACKEND", ROOT.parent / "src" / "realm_backend")).resolve()
HARNESS = BACKEND.parents[1] / "tests" / "ggg"

if all(importlib.util.find_spec(name) for name in ("cedarpy", "ic_python_db", "ic_python_repo")) and HARNESS.is_dir():
    sys.path.insert(0, str(HARNESS))
    spec = importlib.util.spec_from_file_location("ggg_conftest", HARNESS / "conftest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    globals().update({name: value for name, value in vars(module).items() if not name.startswith("__")})  # its fixtures and hooks
else:
    collect_ignore_glob = ["test_*.py"]
