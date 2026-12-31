"""A codex kept in several files: ``backend/hooks.py``, which a realm installs, is what its ``src`` builds."""

import hashlib
import importlib.util
import pathlib
import re
import runpy
import sys
import tarfile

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
    ({"codex.py": "from .nowhere import X\n"}, "nowhere"),
])
def test_what_a_realm_could_not_run_is_refused(tmp_path, monkeypatch, files, why):
    (tmp_path / "town" / "src").mkdir(parents=True)
    for name, text in files.items():
        (tmp_path / "town" / "src" / name).write_text(text)
    monkeypatch.setattr(tool, "CODICES", tmp_path)
    with pytest.raises(SystemExit, match=why):
        tool.build("town")


def test_a_codex_takes_a_file_it_does_not_have_from_the_common_folder(tmp_path, monkeypatch):
    for name, text in {"town/src/codex.py": "from .a import X\nfrom .b import Y\n", "town/src/b.py": "Y = 'the town'\n",
                       "common/a.py": "from .b import Y\nX = 'common'\n", "common/b.py": "Y = 'common'\n"}.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    monkeypatch.setattr(tool, "CODICES", tmp_path)
    built = tool.build("town")
    assert "X = 'common'" in built and "Y = 'the town'" in built and "Y = 'common'" not in built


def test_a_package_holds_what_a_realm_installs_in_the_same_bytes_on_any_machine(tmp_path, monkeypatch):
    (tmp_path / "town" / "backend").mkdir(parents=True)
    (tmp_path / "town" / "manifest.json").write_bytes(b'{"version": "1.0.0"}\r\n')
    (tmp_path / "town" / "backend" / "hooks.py").write_bytes(b"x = 1\n")
    monkeypatch.setattr(tool, "CODICES", tmp_path)
    path = tool.package("town", tmp_path)
    with tarfile.open(path) as tar:
        assert [(m.name, m.mode, m.mtime, m.uid, m.uname) for m in tar] == [
            ("town-1.0.0/backend/hooks.py", 0o644, 0, 0, ""), ("town-1.0.0/manifest.json", 0o644, 0, 0, "")]
        assert tar.extractfile("town-1.0.0/backend/hooks.py").read() == b"x = 1\n"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == "0bb7276a110c704b206582f0e108a73485d8861bc25d3e6635cd4401cbe1581e"


def test_the_package_of_a_codex_is_written_where_asked(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "--package", str(tmp_path), "dominion"])
    runpy.run_path(str(SCRIPT), run_name="__main__")
    path = pathlib.Path(capsys.readouterr().out.strip())
    with tarfile.open(path) as tar:
        assert [m.name for m in tar] == [f"{path.stem}/backend/hooks.py", f"{path.stem}/manifest.json"]
        assert tar.extractfile(f"{path.stem}/manifest.json").read() == (ROOT / "codices/dominion/manifest.json").read_bytes()


@pytest.mark.parametrize("workflow", ["release.yml", "release-verify.yml"])
def test_a_release_runs_what_a_commit_names(workflow):
    text = (ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
    assert "\npermissions:\n  contents: read\n" in text
    used = re.findall(r"uses: +(?!\./)(\S+)", text)
    assert used and all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", name) for name in used), used
