"""Dominion on the realm's own code: the Government decides everything, and nobody else votes."""

import pytest
from ggg import CodexMemory, Court, Department, Proposal, Realm, User, UserProfile
from kit import denied, fire_timers, later, ok, rows
from town import (DAY, FOUNDER, fire, found, give, healthy, holders, invoices, join, package, pay, propose, run, standing,
                  vote)

MINISTERS = ("gina", "hugo", "iris")
CITIZENS = ("ana", "ben", "eva", "leo", "mia")
RIGHTS = {"proposal.create", "proposal.vote", "federal_vote.propose"}


def citizens_vote():
    held = RIGHTS & set(UserProfile["member"].allowed_to)
    assert held in (set(), RIGHTS)
    return bool(held)


@pytest.fixture
def realm():
    """Launched with three of the five seats taken and more citizens than ministers. The founder has no seat and, so that
    only the Government is left to decide, is no administrator either."""
    found("dominion")
    for name in MINISTERS + CITIZENS:
        join(name)
    for name in MINISTERS:
        ok("appoint", FOUNDER, position="government.minister", user=name)
    ok("setup_launch", FOUNDER)
    User[FOUNDER].profiles = [UserProfile["member"]]
    assert healthy()
    later(60)


def decided(who, op, *voters, **args):
    """A minister calls ``op`` and the Government votes: the status it ends with."""
    return vote(ok(op, who, **args)["proposal"], *voters)


def test_the_realm_has_one_body_that_decides(realm):
    assert {d.id for d in rows(Department)} == {"Administration", "Government", "Justice"} and len(rows(Court)) == 3
    assert holders("Government") == set(MINISTERS)  # nobody took the founder for its head: somebody sat there
    assert (Department["Government"].policy["m"], Department["Government"].policy["n"]) == (3, 5)


def test_citizens_neither_propose_nor_vote(realm):
    assert not citizens_vote()
    assert "needs proposal.create" in denied("proposal_create", "ana", title="Bread")
    asked = ok("governance_update", "gina", voting_threshold=60_000_000)["proposal"]
    assert "needs proposal.vote" in denied("proposal_vote", "ana", proposal=asked, choice="no")
    ok("dispute_file", "ana", title="Bread", description="Theirs is mine", respondent="User:ben")


def test_the_government_decides_what_elsewhere_the_whole_realm_does(realm):
    asked = ok("governance_update", "gina", voting_threshold=60_000_000)["proposal"]
    for name in MINISTERS:
        ok("proposal_vote", name, proposal=asked, choice="yes")
    assert Proposal[asked].status == "voting"  # the realm waits for the citizens it counts, until the day is over
    later(DAY + 1)
    fire_timers()
    assert Proposal[asked].status == "executed"
    asked = ok("realm_configure", "gina", manifesto="Obey")["proposal"]
    assert vote(asked, "gina") == "executed"  # nobody else came to vote
    asked = ok("realm_configure", "gina", manifesto="Obey more")["proposal"]
    ok("proposal_vote", "hugo", proposal=asked, choice="no"), ok("proposal_vote", "iris", proposal=asked, choice="no")
    assert vote(asked, "gina") == "rejected" and Realm["1"].manifesto == "Obey"


def test_no_minister_acts_alone(realm):
    calls = {"user_set_status": {"user": "ana", "status": "banned"},
             "appoint": {"position": "government.minister", "user": "ana"},
             "department_set_policy": {"department": "Government", "m": 1, "n": 1}, "user_add": {"user": "zed"},
             "department_expel": {"department": "Government", "user": "hugo"}, "realm_stage_set": {"stage": "beta"},
             "position_edit": {"position": "government.minister", "headcount": 1},
             "transfer_create": {"fund": "ROOT", "to": "ana", "amount": 1}}
    for op, args in calls.items():
        assert ok(op, "gina", **args).get("requires_vote"), op
    for op, args in {"invite_create": {"code": "Y" * 20}, "role_assign": {"user": "ana", "profile": "admin"},
                     "profile_edit": {"profile": "member", "allowed_to": []}}.items():
        assert "needs" in denied(op, "gina", **args)


def test_a_majority_of_the_government_fills_its_seats_at_once(realm):
    assert decided("gina", "appoint", *MINISTERS, position="government.head_of_government", user="leo") == "executed"
    assert holders("Government") == {*MINISTERS, "leo"}
    assert decided("gina", "department_expel", "gina", "hugo", "leo", department="Government", user="iris") == "executed"
    assert decided("gina", "user_set_status", "gina", "hugo", "leo", department="Government", user="ana",
                   status="banned") == "executed"
    assert standing("ana")[0] == "banned"


def test_the_government_names_the_judges_who_decide_nothing_else(realm):
    for name in ("ben", "eva", "mia"):
        asked = ok("appoint", "gina", position="justice.judge", user=name)["proposal"]
        assert Proposal[asked].department.id == "Government" and vote(asked, *MINISTERS) == "executed"
    assert holders("Justice") == {"ben", "eva", "mia"}
    assert "needs proposal.create" in denied("proposal_create", "ben", title="Freedom", department="Justice")
    removed = ok("proposal_create", "gina", title="Out", department="Government",
                 action={"op": "department_expel", "args": {"department": "Justice", "user": "ben"}})["proposal"]
    assert vote(removed, *MINISTERS) == "executed" and holders("Justice") == {"eva", "mia"}


def test_the_founder_heads_a_government_with_nobody_in_it():
    found("dominion")
    join("ana")
    ok("setup_launch", FOUNDER)
    assert holders("Government") == {FOUNDER} and not citizens_vote() and healthy()


def test_with_nobody_in_the_government_the_citizens_decide_until_somebody_is(realm):
    for name in MINISTERS:
        for a in [a for p in Department["Government"].positions for a in p.appointments if a.user == name]:
            a.status = "ended"
    run("watch_the_government")
    assert citizens_vote() and healthy()
    assert propose("ana", *CITIZENS, op="appoint", position="government.head_of_government", user="ana") == "executed"
    run("watch_the_government", 2)
    assert not citizens_vote() and holders("Government") == {"ana"}


def test_a_government_that_lets_the_citizens_vote_is_not_overruled(realm):
    given = {"profile": "member", "allowed_to": sorted({*UserProfile["member"].allowed_to, *RIGHTS})}
    assert propose("gina", *MINISTERS, op="profile_edit", **given) == "executed"
    run("watch_the_government", 2)
    assert citizens_vote()


def test_from_beta_on_the_citizens_pay_and_the_government_is_paid(realm):
    assert invoices("ana") == []  # nothing to pay before beta
    give("DEPT-GOVERNMENT", 10**13)
    assert decided("gina", "realm_stage_set", *MINISTERS, stage="beta", department="Government") == "executed"
    fire()
    assert healthy() and len(invoices("ana", "membership")) == 1
    later(31 * DAY)
    run("bill_beta"), run("pay_salaries")
    assert [len(invoices(name, "membership")) for name in MINISTERS + CITIZENS] == [2] * 8
    join("nora", "ctl")
    assert len(invoices("nora", "registration")) == 1
    later(61 * DAY)
    run("collect_taxes", 3)
    assert standing("ana") == ("suspended", "debt")
    pay("ana", "membership"), pay("ana", "surcharge")
    assert standing("ana")[0] == "active"


def test_a_realm_launched_as_a_direct_democracy_keeps_its_citizens_vote():
    """Version 1 had no department and let everybody vote."""
    found("dominion")
    for name in CITIZENS:
        join(name)
    ok("setup_launch", FOUNDER)
    for department in ("Justice", "Government"):  # back to what version 1 left
        for position in Department[department].positions:
            for a in position.appointments:
                a.status = "ended"
            position.status = "closed"
    UserProfile["member"].allowed_to = sorted({*UserProfile["member"].allowed_to, *RIGHTS})
    for kept in rows(CodexMemory):
        kept.memory = {}
    rules = dict(Realm["1"].manifest_data["governance"])
    assert propose("ana", *CITIZENS, op="codex_install", **package("dominion", version="2.0.1")) == "executed"
    run("watch_the_government", 2)
    assert citizens_vote() and healthy() and Realm["1"].manifest_data["governance"] == rules
    assert [kept.memory["citizens_decide"] for kept in rows(CodexMemory)] == [True]
    assert propose("ana", *CITIZENS, op="codex_install", **package("dominion", version="2.0.2")) == "executed"
    run("watch_the_government")
    assert citizens_vote()
