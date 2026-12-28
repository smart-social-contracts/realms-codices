"""Dominion on the real realm: the Government decides, the citizens pay, and the money moves on the ledger.

The tests are one story, in order. tests/realm runs the same codex in process, with its rarer cases.
"""

import pytest
from conftest import FEE, UNIT

MINISTERS = ["founder", "gina", "hugo"]  # three of the five seats: enough to decide
CITIZENS = ["ana", "ben"]
DAY = 86400


def government(realm, op, **args):
    return realm.vote("Government", MINISTERS, op, **args)


def whole_realm(realm, voters, op, **args):
    """``voters`` vote yes on what the whole realm decides: how it ends once its day is over."""
    asked = realm.ok(op, voters[0], **args)["proposal"]
    for name in voters:
        realm.ok("proposal_vote", name, proposal=asked, choice="yes")
    assert realm.read("proposal_get", proposal=asked)["proposal"]["status"] == "voting"
    realm.canister.wait(DAY)
    realm.hours(1)
    return realm.read("proposal_get", proposal=asked)["proposal"]["status"]


def ministers(realm):
    seats = realm.read("department_get", department="Government")["positions"]
    return sum(int(p["filled"]) for p in seats)


@pytest.fixture(scope="module")
def dominion(new_realm):
    return new_realm("dominion")


def test_the_founder_heads_the_government_from_the_launch(dominion):
    assert dominion.stage() == "alpha" and dominion.healthy() and ministers(dominion) == 1
    code = dominion.ok("invite_create", "ctl", max_uses=4)["invite"]["code"]
    for name in [*MINISTERS[1:], *CITIZENS]:
        dominion.ok("realm_join", name, code=code)


def test_no_citizen_proposes_or_votes(dominion):
    assert "needs proposal.create" in dominion.call("proposal_create", "ana", title="Bread")["error"]
    asked = dominion.ok("appoint", "founder", position="government.minister", user=dominion.who("gina"))["proposal"]
    assert "needs proposal.vote" in dominion.call("proposal_vote", "ana", proposal=asked, choice="no")["error"]
    dominion.ok("proposal_withdraw", "founder", proposal=asked)


def test_the_head_alone_fills_the_government_a_day_later(dominion):
    for name in MINISTERS[1:]:
        assert whole_realm(dominion, ["founder"], "appoint", position="government.minister", user=dominion.who(name)) == "executed"
    assert ministers(dominion) == 3


def test_from_then_on_its_majority_decides_at_once(dominion):
    government(dominion, "appoint", position="justice.judge", user=dominion.who("ben"))
    government(dominion, "realm_stage_set", stage="beta", department="Government")
    dominion.hours(1)
    assert dominion.stage() == "beta" and dominion.healthy()


def test_everybody_pays_and_the_government_pays_itself(dominion):
    for name in [*CITIZENS, *MINISTERS]:
        (bill,) = dominion.invoices(name, "membership")
        dominion.pay(name, bill)
    collected = dominion.funds()["ROOT"]
    assert 5 * (UNIT - FEE) == collected == dominion.ledger.balance(dominion.id)
    dominion.give("DEPT-GOVERNMENT", 20_000 * UNIT)
    dominion.hours(2)
    assert {n: dominion.purse(n) for n in [*MINISTERS, "ana"]} == {
        "founder": 5000 * UNIT, "gina": 4500 * UNIT, "hugo": 4500 * UNIT, "ana": 0}


def test_the_government_spends_the_realms_money_and_changes_its_rules(dominion):
    assert whole_realm(dominion, MINISTERS, "transfer_create", fund="ROOT", to=dominion.who("ben"), amount=UNIT) == "executed"
    assert dominion.purse("ben") == UNIT
    assert whole_realm(dominion, MINISTERS, "governance_update", voting_window=2 * DAY) == "executed"
    assert sum(dominion.funds().values()) == dominion.ledger.balance(dominion.id) and dominion.healthy()


def test_a_citizen_who_does_not_pay_loses_their_rights_until_they_do(dominion):
    dominion.canister.wait(31 * DAY)
    dominion.hours(2)
    late = [i for i in dominion.invoices("ana", "membership") if i["status"] == "pending"]
    assert len(late) == 1  # the second month's
    dominion.canister.wait(31 * DAY)
    dominion.hours(2)
    dominion.canister.wait(31 * DAY)
    dominion.hours(3)
    standing = lambda: dominion.read("member_standing", user=dominion.who("ana"))["status"]  # noqa: E731
    assert standing() == "suspended" and dominion.healthy()
    for bill in dominion.invoices("ana"):
        if bill["status"] in ("pending", "overdue"):
            dominion.pay("ana", bill)
    assert standing() == "active"
