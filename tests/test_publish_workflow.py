"""The step "Publish codices to registry" of .github/workflows/publish-to-registry.yml, run as written with bash, on
codices in a temporary folder, with a stub for icp that logs each call and answers as a test asks. Nothing reaches a
network: a codex is published only when both of its files are in the registry."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
WORKFLOW = REPO / ".github" / "workflows" / "publish-to-registry.yml"
STEP = "Publish codices to registry"

ICP = r'''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
line = " ".join(args)
if "--args-file" in args:
    with open(args[args.index("--args-file") + 1]) as f:
        line += " " + f.read().strip()
with open(os.environ["ICP_LOG"], "a") as f:
    f.write(line + "\n")
reply, code = '("{\\"ok\\": true}")', 0
for text, answer, exit_code in json.loads(os.environ.get("ICP_REPLIES", "[]")):
    if text in line:
        reply, code = answer, exit_code
        break
print(reply)
sys.exit(code)
'''


def step_script():
    """The step's `run:` block, as the runner gets it (its indentation removed)."""
    lines = WORKFLOW.read_text().splitlines()
    at = next(i for i, line in enumerate(lines) if line.strip() == f"- name: {STEP}")
    run = next(i for i in range(at, len(lines)) if lines[i].strip() == "run: |")
    indent = len(lines[run + 1]) - len(lines[run + 1].lstrip())
    body = []
    for line in lines[run + 1:]:
        if line.strip() and len(line) - len(line.lstrip()) < indent:
            break
        body.append(line[indent:])
    return "\n".join(body) + "\n"


def codex(root, name, version="1.0.0", hooks="def on_vote(*a):\n    return None\n"):
    d = root / "codices" / name
    (d / "backend").mkdir(parents=True)
    (d / "manifest.json").write_text(json.dumps({"name": name, "version": version}))
    if hooks is not None:
        (d / "backend" / "hooks.py").write_bytes(hooks if isinstance(hooks, bytes) else hooks.encode())


def publish(tmp_path, codices, replies=()):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "icp").write_text(ICP)
    (bin_dir / "python").write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    for f in bin_dir.iterdir():
        f.chmod(0o755)
    shutil.copytree(REPO / ".github" / "scripts", tmp_path / ".github" / "scripts")
    script = step_script().replace("${{ steps.discover.outputs.codices }}", "\n".join(codices))
    log = tmp_path / "icp.log"
    env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}", REGISTRY_CANISTER="aaaaa-aa",
               ICP_LOG=str(log), ICP_REPLIES=json.dumps([list(r) for r in replies]))
    proc = subprocess.run(["bash", "-e", "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True)
    calls = log.read_text().splitlines() if log.exists() else []
    return proc.returncode, proc.stdout + proc.stderr, calls


def published(calls):
    return [c.split("ext/")[1].split("\\")[0] for c in calls if " publish_namespace " in c]


def test_both_files_then_the_namespace(tmp_path):
    codex(tmp_path, "agora")
    code, out, calls = publish(tmp_path, ["agora"])
    assert code == 0, out
    assert [c.split(" ")[3] for c in calls] == ["store_file", "store_file", "publish_namespace"]
    assert '\\"path\\": \\"manifest.json\\"' in calls[0] and '\\"path\\": \\"backend/hooks.py\\"' in calls[1]
    assert published(calls) == ["agora/1.0.0"]


@pytest.mark.parametrize("refused", ["manifest.json", "backend/hooks.py"])
def test_a_file_the_registry_refuses_stops_its_codex(tmp_path, refused):
    codex(tmp_path, "agora")
    code, out, calls = publish(tmp_path, ["agora"],
                               [(f'\\"path\\": \\"{refused}\\"', '("{\\"error\\": \\"File too large\\"}")', 0)])
    assert code == 1 and "File too large" in out and f"the upload of {refused} failed" in out
    assert "agora v1.0.0 is not published" in out and not published(calls)


def test_a_failed_icp_stops_its_codex(tmp_path):
    codex(tmp_path, "agora")
    code, out, calls = publish(tmp_path, ["agora"], [("backend/hooks.py", "Error: the replica rejected the call", 1)])
    assert code == 1 and "the replica rejected the call" in out and not published(calls)


def test_hooks_too_large_for_one_call_are_not_sent(tmp_path):
    codex(tmp_path, "agora", hooks=b"#" * (256 * 1024 + 1))
    code, out, calls = publish(tmp_path, ["agora"])
    assert code == 1 and "backend/hooks.py is 262145 bytes" in out
    assert not any("backend/hooks.py" in c for c in calls) and not published(calls)


def test_missing_hooks_stop_the_codex(tmp_path):
    codex(tmp_path, "agora", hooks=None)
    code, out, calls = publish(tmp_path, ["agora"])
    assert code == 1 and "backend/hooks.py is missing" in out and not published(calls)


def test_the_other_codices_are_still_published_and_the_job_fails(tmp_path):
    for name in ("agora", "dominion", "syntropia"):
        codex(tmp_path, name)
    code, out, calls = publish(tmp_path, ["agora", "dominion", "syntropia"],
                               [("ext/dominion/1.0.0", '("{\\"error\\": \\"Not a publisher\\"}")', 0)])
    assert code == 1 and "2 published, 1 failed" in out
    assert published(calls) == ["agora/1.0.0", "syntropia/1.0.0"]


def test_a_refused_publish_namespace_fails_the_job(tmp_path):
    codex(tmp_path, "agora")
    code, out, calls = publish(tmp_path, ["agora"], [(" publish_namespace ", '("{\\"error\\": \\"Locked\\"}")', 0)])
    assert code == 1 and "Locked" in out and "Failed to publish namespace for agora" in out
