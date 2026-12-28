"""The code the codices share (codices/common), in a realm of Dominion and in one of Syntropia. Agora's is in tests/e2e."""

import pytest
from ggg import Department, Position, Proposal, Realm, Transfer, UserProfile
from kit import later, ok, rows
from town import DAY, FOUNDER, UNIT, fire, found, give, healthy, invoices, join, package, pay, propose, run, standing, vote

PEOPLE = ("ana", "ben", "eva")
JUDGES = '"permissions": JUDGE,\n    "positions": [{"title": "judge", "headcount": 3, "salary": 5000}]'


@pytest.fixture(params=["dominion", "syntropia"])
def realm(request):
    """In beta, with a judge, and whoever decides there: the members of the Government or the citizens."""
    found(request.param)
    for name in PEOPLE:
        join(name)
        pay(name, "deposit")
    ok("appoint", FOUNDER, position="justice.judge", user="ben")  # first: ministers would vote on it
    for name in PEOPLE if request.param == "dominion" else ():
        ok("appoint", FOUNDER, position="government.minister", user=name)
    ok("setup_launch", FOUNDER)
    later(60)
    assert decide("realm_stage_set", stage="beta") == "executed"
    fire()
    return request.param


def decide(op, **args):
    return propose("ana", *PEOPLE, FOUNDER, op=op, **args)


def majority(department):
    return Department[department].policy["m"], Department[department].policy["n"]


def upgrade(codex, version, *changes):
    """The realm votes for a version of ``codex`` whose code has each of ``changes``, a text in place of another."""
    new = package(codex, version=version)
    for old, text in changes:
        assert new["source"].count(old) == 1, old
        new["source"] = new["source"].replace(old, text)
    assert decide("codex_install", **new) == "executed" and healthy()
    assert Realm["1"].status == "beta" and ok("codex_status", "ctl")["codex"]["version"] == version


def test_a_new_version_changes_what_it_says_and_keeps_what_the_realm_voted(realm):
    assert majority("Justice") == (4, 4)  # one more than its seats: it decides nothing
    more = JUDGES.replace("JUDGE", 'JUDGE + ["land.assess"]').replace('"headcount": 3', '"headcount": 4').replace(
        "5000}", '6000}, {"title": "clerk", "headcount": 1, "salary": 2000}')
    assert decide("position_edit", position="justice.judge", salary=4000 * UNIT) == "executed"
    upgrade(realm, "3.0.0", (JUDGES, more))
    judge, clerk = Position["justice.judge"], Position["justice.clerk"]
    assert (int(judge.headcount), int(judge.salary), int(clerk.salary)) == (4, 4000 * UNIT, 2000 * UNIT)
    assert "land.assess" in UserProfile["justice.judge"].allowed_to and majority("Justice") == (6, 6)
    upgrade(realm, "3.1.0")  # as at first: the clerk's seat, with nobody in it, closes, and the permission goes
    assert clerk.status == "closed" and "land.assess" not in UserProfile["justice.judge"].allowed_to
    assert int(judge.headcount) == 3 and majority("Justice") == (4, 4)


def test_more_seats_need_more_votes(realm):
    assert decide("position_edit", position="justice.judge", headcount=9) == "executed"
    assert majority("Justice") == (10, 10)
    if realm == "dominion":
        assert decide("position_edit", position="government.minister", headcount=8) == "executed"
        assert majority("Government") == (5, 9)


def test_a_new_version_asks_the_realm_before_it_counts_its_votes_differently(realm):
    new = package(realm, version="3.0.0")
    new["manifest"]["governance"] = {**new["manifest"]["governance"], "quorum_percent": 30}
    assert decide("codex_install", **new) == "executed"
    (asked,) = ok("proposal_list", "ctl", status="voting")["proposals"]
    assert asked["action"] == {"op": "governance_update", "args": {"voting_quorum": 30_000_000}}


def test_a_salary_pays_what_its_officer_owes_and_who_goes_on_owing_takes_no_office(realm):
    give("DEPT-JUSTICE", 10**13)
    later(32 * DAY)
    run("collect_taxes"), run("pay_salaries", 2)
    (fee,) = invoices("ben", "membership")
    paid = [t for t in rows(Transfer) if t.payroll and t.invoice]
    assert paid and {(t.invoice.id, t.amount) for t in paid} == {(fee.id, fee.amount)}
    pay("ben", "membership")  # the ledger of this test holds what it is told: there, the salary has paid it
    for name in (FOUNDER, "ana"):
        pay(name, "membership"), pay(name, "surcharge")
    later(31 * DAY)
    run("collect_taxes", 3)
    assert standing("eva") == ("suspended", "debt")
    asked = ok("proposal_create", "ana", title="Judge",
               action={"op": "appoint", "args": {"position": "justice.judge", "user": "eva"}})["proposal"]
    assert vote(asked, "ana", "ben", FOUNDER) == "failed" and "until they are paid" in str(Proposal[asked].result)
