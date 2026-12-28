"""Who decides in each codex, as its manifest and its hooks declare it: no realm needed.

The realm's own tests (realms-gos tests/ggg/test_our_codices.py) launch each codex and check that the realm applies it.
"""

import pytest
from test_hooks import hooks, manifest, run

CODICES = ("agora", "dominion", "syntropia")
# Permissions whose calls the realm does not put to a department's vote, so that one seat would act alone: an invite
# without a seat, and handing out profiles and roles.
ALONE = {"invite.manage", "permission.grant", "role.assign", "role.revoke"}


def departments(codex):
    """Those of the manifest's seed and those its hooks create."""
    space = hooks(codex)
    return manifest(codex)["seed"]["departments"] + [{**d, "policy": space["policy"](d)} for d in space["DEPARTMENTS"]]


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
def test_a_department_decides_by_more_than_one_of_its_seats_or_not_at_all(codex):
    """One that decides nothing asks for more votes than it has seats: the department above it decides."""
    for d in departments(codex)[1:]:
        m, n = d["policy"]["m"], d["policy"]["n"]
        assert 2 <= m <= n == seats(d) if d.get("decides", True) else m == n == seats(d) + 1, d["name"]


@pytest.mark.parametrize("codex", CODICES)
def test_no_seat_holds_a_permission_its_department_cannot_put_to_a_vote(codex):
    for d in departments(codex):
        held = ALONE & set(d.get("permissions", []))
        # In Syntropia and Dominion an invitation gives no role: in the one, who joins does not vote before they pay the
        # deposit, and in the other never.
        invites = (codex, d["name"]) in (("syntropia", "Registry"), ("dominion", "Government"))
        assert held == ({"invite.manage"} if invites else set()), d["name"]


@pytest.mark.parametrize("codex", CODICES)
def test_the_voting_rules_lie_within_the_ranges_the_codex_advises(codex):
    m = manifest(codex)
    ranges = {p["path"].removeprefix("governance."): p for p in m.get("parameters", [])
              if p["path"].startswith("governance.")}
    for key, value in m["governance"].items():
        advised = ranges.get(key, {})
        assert advised.get("min", value) <= value <= advised.get("max", value), key
    assert 0.5 <= m["governance"]["approval_threshold"] < 1  # the realm refuses 1: no yes votes can exceed it


@pytest.mark.parametrize("codex", CODICES)
def test_init_seeds_each_department_with_its_policy(codex):
    _, effects = run(codex, "init", status="setup")
    seeded = {a["department"]: {k: v for k, v in a.items() if k != "department"}
              for op, a in effects if op == "department_set_policy"}
    assert seeded == {d["name"]: d["policy"] for d in departments(codex) if d["name"] != "Administration"}
