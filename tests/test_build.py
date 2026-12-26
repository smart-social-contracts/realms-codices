"""A codex kept in several files: ``backend/hooks.py``, which a realm installs, is what its ``src`` builds."""

import importlib.util
import pathlib
import runpy
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_codex.py"
spec = importlib.util.spec_from_file_location("build_codex", SCRIPT)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


@pytest.mark.parametrize("codex", sorted(p.parent.name for p in (ROOT / "codices").glob("*/src")))
def test_the_built_file_is_up_to_date(codex, monkeypatch):
    file, written = ROOT / "codices" / codex / "backend" / "hooks.py", {}
    built = file.read_text(encoding="utf-8")
    assert built == tool.build(codex), f"run: python scripts/build_codex.py {codex}"
    monkeypatch.setattr(pathlib.Path, "write_text", lambda path, text, encoding: written.update({path: text}))
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), codex])
    runpy.run_path(str(SCRIPT), run_name="__main__")
    assert written == {file: built}


@pytest.mark.parametrize("files, why", [
    ({"codex.py": "import os\n"}, "write it as"),
    ({"codex.py": "from os import path\n"}, "has no module os"),
    ({"codex.py": "from .a import X\nX = 2\n", "a.py": "X = 1\n"}, "already defined in a.py"),
])
def test_what_a_realm_could_not_run_is_refused(tmp_path, monkeypatch, files, why):
    (tmp_path / "town" / "src").mkdir(parents=True)
    for name, text in files.items():
        (tmp_path / "town" / "src" / name).write_text(text)
    monkeypatch.setattr(tool, "CODICES", tmp_path)
    with pytest.raises(SystemExit, match=why):
        tool.build("town")
