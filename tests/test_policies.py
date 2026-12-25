"""Who decides in each codex, as its manifest, or for Agora its hooks, declare it: no realm needed.

The realm's own tests (realms-gos tests/ggg/test_our_codices.py) launch each codex and check that the realm applies it.
"""

import json
import pathlib

import pytest
from test_hooks import hooks, run

ROOT = pathlib.Path(__file__).resolve().parents[1]
CODICES = ("agora", "dominion", "syntropia")
SEEDED = ("agora", "syntropia")  # the codices that seed departments
# Permissions whose calls the realm does not put to a department's vote, so that one seat would act alone: an invite
# without a seat, and handing out profiles and roles.
ALONE = {"invite.manage", "permission.grant", "role.assign", "role.revoke"}


def manifest(codex):
    return json.loads((ROOT / "codices" / codex / "manifest.json").read_text())


def departments(codex):
    """Those of the manifest's seed and, for Agora, those its hooks create."""
    seeded = (manifest(codex).get("seed") or {}).get("departments", [])
    if codex != "agora":
        return seeded
    agora = hooks(codex)
    return seeded + [{**d, "policy": agora["policy"](d)} for d in agora["DEPARTMENTS"]]


def seats(department):
    return sum(p["headcount"] for p in department.get("positions", []))


@pytest.mark.parametrize("codex", CODICES)
def test_the_root_decides_by_a_vote_of_the_whole_realm(codex):
    """Not one person's, even if a vote later takes its quorum away: the realm reads 1 of 1 with no quorum as direct."""
    (root,) = [d for d in departments(codex) if d["name"] == "Administration"]
    assert set(root) == {"name", "policy"}  # the realm makes its root department; the seed only sets its policy
    policy = root["policy"]
    assert 2 <= policy["m"] <= policy["n"] and policy["threshold_of"] == "cast"
    assert policy["quorum"] == manifest(codex)["governance"]["quorum_percent"] * 1_000_000


@pytest.mark.parametrize("codex", CODICES)
def test_every_department_decides_by_more_than_one_of_its_seats(codex):
    for d in departments(codex):
        if d["name"] != "Administration":
            assert 2 <= d["policy"]["m"] <= d["policy"]["n"] == seats(d), d["name"]


@pytest.mark.parametrize("codex", CODICES)
def test_no_seat_holds_a_permission_its_department_cannot_put_to_a_vote(codex):
    for d in departments(codex):
        assert not ALONE & set(d.get("permissions", [])), d["name"]


@pytest.mark.parametrize("codex", CODICES)
def test_the_voting_rules_lie_within_the_ranges_the_codex_advises(codex):
    m = manifest(codex)
    ranges = {p["path"].removeprefix("governance."): p for p in m.get("parameters", [])
              if p["path"].startswith("governance.")}
    for key, value in m["governance"].items():
        advised = ranges.get(key, {})
        assert advised.get("min", value) <= value <= advised.get("max", value), key
    assert 0.5 <= m["governance"]["approval_threshold"] < 1  # the realm refuses 1: no yes votes can exceed it


@pytest.mark.parametrize("codex", SEEDED)
def test_init_seeds_each_department_with_its_policy(codex):
    _, effects = run(codex, "init", status="setup")
    seeded = {a["department"]: {k: v for k, v in a.items() if k != "department"}
              for op, a in effects if op == "department_set_policy"}
    assert seeded == {d["name"]: d["policy"] for d in departments(codex) if d["name"] != "Administration"}
