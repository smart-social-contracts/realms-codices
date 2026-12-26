"""Join a codex's source files into the one file a realm takes.

    python scripts/build_codex.py agora
    python scripts/build_codex.py --package <dir> agora

A codex may keep its code in several files under ``codices/<id>/src/``, starting at ``codex.py``. A realm installs only
``backend/hooks.py``, so this writes that file: every source file ``codex.py`` reaches by its relative imports, each
after the files it imports. ``tests/test_build.py`` fails when the two differ.

``--package`` writes ``<dir>/<id>-<version>.tar`` instead, the package a release attaches: ``manifest.json`` and
``backend/hooks.py``, the files a realm installs, in a folder of that name, the same bytes on any machine.
"""

import ast
import io
import json
import pathlib
import sys
import tarfile

CODICES = pathlib.Path(__file__).resolve().parents[1] / "codices"
SDK = "ggg_sdk"


def resolve(path, node):
    """The source file that ``node``, a relative import in ``path``, names."""
    base = path.parents[node.level - 1].joinpath(*(node.module or "").split("."))
    return base / "__init__.py" if base.is_dir() else base.with_suffix(".py")


def names_of(node):
    """The names a top-level statement defines."""
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
        return [node.name]
    return [t.id for t in getattr(node, "targets", []) if isinstance(t, ast.Name)]


def build(codex):
    """The text of ``backend/hooks.py`` for ``codex``."""
    src = CODICES / codex / "src"
    parts, seen, sdk, owner = [], set(), set(), {}

    def add(path):
        if path in seen:
            return
        seen.add(path)
        where, text = path.relative_to(src).as_posix(), path.read_text(encoding="utf-8")
        tree, lines = ast.parse(text), text.splitlines()
        dropped = set()
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and all(a.asname is None for a in node.names):
                if node.level:
                    add(resolve(path, node))
                elif node.module == SDK:
                    sdk.update(a.name for a in node.names)
                else:
                    raise SystemExit(f"{where}: a realm has no module {node.module}")
                dropped.update(range(node.lineno, node.end_lineno + 1))
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                raise SystemExit(f"{where}: write it as 'from {SDK} import ...' or 'from .file import ...'")
            for name in names_of(node):  # joined, the files share one set of names
                if name in owner:
                    raise SystemExit(f"{where}: {name} is already defined in {owner[name]}")
                owner[name] = where
        doc = ast.get_docstring(tree) or ""
        if doc:
            dropped.update(range(tree.body[0].lineno, tree.body[0].end_lineno + 1))
        body = "\n".join(line for i, line in enumerate(lines, 1) if i not in dropped).strip("\n")
        if body:
            header = "\n".join(f"# {line}".rstrip() for line in [f"--- {where} ---", *doc.splitlines()])
            parts.append(f"{header}\n\n{body}\n")

    add(src / "codex.py")
    doc = ast.get_docstring(ast.parse((src / "codex.py").read_text(encoding="utf-8")))
    head = (f"# Built from codices/{codex}/src by scripts/build_codex.py: edit those files, not this one.\n"
            f'"""{doc}\n"""\n\nfrom {SDK} import {", ".join(sorted(sdk))}\n')
    return "\n\n".join([head, *parts])


def package(codex, out_dir):
    """Write the package of ``codex`` in ``out_dir``, with every header field fixed, and return its path."""
    root = CODICES / codex
    name = f"{codex}-{json.loads((root / 'manifest.json').read_bytes())['version']}"
    path = pathlib.Path(out_dir) / f"{name}.tar"
    with tarfile.open(path, "w", format=tarfile.USTAR_FORMAT) as tar:
        for file in ("backend/hooks.py", "manifest.json"):
            data = (root / file).read_bytes().replace(b"\r\n", b"\n")
            info = tarfile.TarInfo(f"{name}/{file}")
            info.size, info.mode = len(data), 0o644
            tar.addfile(info, io.BytesIO(data))
    return path


if __name__ == "__main__":
    if sys.argv[1:2] == ["--package"]:
        for name in sys.argv[3:]:
            print(package(name, sys.argv[2]))
    else:
        for name in sys.argv[1:]:
            (CODICES / name / "backend" / "hooks.py").write_text(build(name), encoding="utf-8")
