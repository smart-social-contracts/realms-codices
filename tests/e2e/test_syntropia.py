"""Syntropia on the real realm: any citizen proposes, all decide, and the codex carries out what is routine.

The tests are one story, in order. tests/realm runs the same codex in process, with its rarer cases.
"""

import pytest
from conftest import FEE, UNIT

JOINING = ["ana", "ben", "eva"]
CITIZENS = [*JOINING, "founder"]
DAY = 86400


def city(realm, op, **args):
    """A citizen proposes ``op``, and the others vote."""
    return realm.vote("", CITIZENS, "proposal_create", title=op, action={"op": op, "args": args})


@pytest.fixture(scope="module")
def syntropia(new_realm):
    return new_realm("syntropia")


def test_the_founder_is_an_ordinary_citizen_from_the_launch_on(syntropia):
    assert syntropia.stage() == "alpha" and syntropia.healthy()
    assert "needs invite.manage" in syntropia.call("invite_create", "founder", max_uses=1)["error"]
    assert "needs realm.configure" in syntropia.call("realm_configure", "founder", manifesto="Mine")["error"]
    names = {d["id"] for d in syntropia.read("department_list")["departments"]}
    assert names == {"Administration", "Registry", "Justice"}


def test_the_city_elects_a_registrar_who_invites(syntropia):
    syntropia.vote("", ["founder"], "proposal_create", title="A registrar", action={
        "op": "appoint", "args": {"position": "registry.registrar", "user": syntropia.who("founder")}})
    for name in JOINING:
        code = syntropia.ok("invite_create", "founder", max_uses=1)["invite"]["code"]
        syntropia.ok("realm_join", name, code=code)


def test_a_newcomer_votes_once_the_deposit_is_paid(syntropia):
    assert "needs proposal.create" in syntropia.call("proposal_create", "ana", title="A park")["error"]
    for name in JOINING:
        (deposit,) = syntropia.invoices(name)
        syntropia.pay(name, deposit)
    syntropia.canister.wait(60)
    asked = syntropia.ok("proposal_create", "ana", title="A park", action={
        "op": "department_create", "args": {"department": "Parks"}})["proposal"]
    for name in JOINING:
        syntropia.ok("proposal_vote", name, proposal=asked, choice="yes")
    assert syntropia.read("proposal_get", proposal=asked)["proposal"]["status"] == "voting"  # the founder votes too
    syntropia.ok("proposal_vote", "founder", proposal=asked, choice="no")
    assert syntropia.read("proposal_get", proposal=asked)["proposal"]["status"] == "executed"


def test_the_citizens_vote_a_tax_and_enter_beta(syntropia):
    drafted = city(syntropia, "tax_policy_draft", document={"title": "Taxes of the city"}, taxes=[
        {"code": "poll", "kind": "tax", "subject": "User", "amount": 7 * UNIT}])
    city(syntropia, "tax_policy_propose", policy=drafted["result"]["policy"])
    city(syntropia, "appoint", position="justice.judge", user=syntropia.who("ben"))
    city(syntropia, "realm_stage_set", stage="beta")
    syntropia.hours(2)
    assert syntropia.stage() == "beta" and syntropia.healthy()


def test_the_codex_bills_fees_and_taxes_and_pays_the_helpers(syntropia):
    for name in CITIZENS:
        amounts = {i["reason"]: int(i["amount"]) for i in syntropia.invoices(name) if i["status"] == "pending"}
        assert amounts.pop("membership") > 0 and list(amounts.values()) == [7 * UNIT], amounts
        for bill in syntropia.invoices(name):
            if bill["status"] == "pending":
                syntropia.pay(name, bill)
    for fund in ("DEPT-REGISTRY", "DEPT-JUSTICE"):
        syntropia.give(fund, 10_000 * UNIT)
    syntropia.hours(2)
    assert {n: syntropia.purse(n) for n in CITIZENS} == {"founder": 3000 * UNIT, "ben": 5000 * UNIT, "ana": 0, "eva": 0}
    assert syntropia.funds()["DEPT-JUSTICE"] == 5000 * UNIT - FEE
    assert sum(syntropia.funds().values()) == syntropia.ledger.balance(syntropia.id)


def test_the_city_removes_a_helper_at_any_time(syntropia):
    alone = syntropia.call("department_expel", "ben", department="Registry", user=syntropia.who("founder"))
    assert "needs" in alone["error"]
    city(syntropia, "department_expel", department="Registry", user=syntropia.who("founder"))
    assert "needs invite.manage" in syntropia.call("invite_create", "founder", max_uses=1)["error"] and syntropia.healthy()
