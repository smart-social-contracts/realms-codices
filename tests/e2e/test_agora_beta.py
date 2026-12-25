"""Agora goes from alpha to beta on the real realm: the citizens are billed and the officers are paid.

tests/test_hooks.py checks what the hook asks for; these check that the money moves on the ledger. The tests of the
module are one story, in order.
"""

import pytest
from conftest import FEE, UNIT

OFFICERS = {"sara": ("Parliament", "speaker", 5000), "pablo": ("Government", "prime_minister", 5000),
            "tina": ("Economy", "treasurer", 4500), "julia": ("Justice", "judge", 5000)}
JOINING = [*OFFICERS, "carl", "ada"]  # carl holds no office; ada is an administrator, whom Agora does not bill
CITIZENS = ["founder", *OFFICERS, "carl"]  # once the realm has launched, its founder is a member like the others
FUNDS = {"Parliament": "DEPT-PARLIAMENT", "Government": "DEPT-GOVERNMENT", "Economy": "DEPT-ECONOMY",
         "Justice": "DEPT-JUSTICE"}
SHARE = 10_000 * UNIT  # what each department gets


def populate(realm):
    """The citizens join with a registration code, and the officers take their seats."""
    code = realm.ok("invite_create", "ctl", max_uses=len(JOINING))["invite"]["code"]
    for name in JOINING:
        realm.ok("realm_join", name, code=code)
    realm.ok("role_assign", "ctl", user=realm.who("ada"), profile="admin")
    for name, (department, title, _) in OFFICERS.items():
        realm.ok("appoint", "ctl", user=realm.who(name), position=f"{department.lower()}.{title}")


def fund_departments(realm):
    """A payment to the realm, split among the four departments by an allocation rule."""
    realm.ok("treasury_configure", "ctl", config={"auto_allocate": True})
    rule = realm.ok("allocation_rule_draft", "ctl", source_fund="ROOT",
                    rules=[{"fund": f, "share": 25_000_000} for f in FUNDS.values()])["rule"]
    realm.ok("allocation_rule_propose", "ctl", rule=rule)
    amount = 4 * SHARE + FEE  # the ledger's fee is for moving the payment into the realm's main account
    bill = realm.ok("invoice_create", "ctl", payer=realm.who("carl"), amount=amount,
                    items=[{"concept": "grant", "amount": amount}])["invoice"]
    realm.pay("carl", next(i for i in invoices(realm, "carl") if i["id"] == bill))


def decide(realm, op, **args):
    """The members vote for ``op``, in a vote of the whole realm; returns the proposal, executed."""
    proposal = realm.ok("proposal_create", "carl", title=op, action={"op": op, "args": args})["proposal"]
    for name in CITIZENS:
        if realm.read("proposal_get", proposal=proposal)["proposal"]["status"] != "voting":
            break
        realm.ok("proposal_vote", name, proposal=proposal, choice="yes")
    decided = realm.read("proposal_get", proposal=proposal)["proposal"]
    assert decided["status"] == "executed", decided
    return decided


def invoices(realm, name, reason=None):
    rows = realm.read("my_invoices", name)["invoices"]
    return [i for i in rows if reason is None or i["reason"] == reason]


def paid(realm):
    """What each member holds on the ledger, those with nothing left out."""
    return {name: held for name in [*CITIZENS, "ada"] if (held := realm.purse(name))}


@pytest.fixture(scope="module")
def agora(new_realm):
    return new_realm("agora")


def test_the_realm_launches_in_alpha_with_agoras_departments(agora):
    assert agora.installed["init"]["ok"], agora.installed
    assert agora.stage() == "alpha" and agora.read("codex_status")["healthy"]
    for department, fund in FUNDS.items():
        seats = agora.read("department_get", department=department)["positions"]
        assert seats and all(int(s["salary"]) > 0 for s in seats) and fund in agora.funds()


def test_nobody_is_billed_or_paid_in_alpha(agora):
    populate(agora)
    fund_departments(agora)
    assert all(invoices(agora, name, "membership") == [] for name in [*CITIZENS, "ada"])
    assert paid(agora) == {}
    assert {f: agora.funds()[f] for f in FUNDS.values()} == dict.fromkeys(FUNDS.values(), SHARE)


def test_beta_bills_every_citizen_and_pays_every_officer(agora):
    out = agora.enter("beta")
    assert out["ok"] and all(e["ok"] for e in out["effects"]), out
    assert out["result"] == {"invoiced": len(CITIZENS)}
    for name in CITIZENS:
        (bill,) = invoices(agora, name, "membership")
        assert (int(bill["amount"]), bill["symbol"], bill["status"]) == (UNIT, "TEST", "pending")
    assert invoices(agora, "ada", "membership") == []
    assert paid(agora) == {name: salary * UNIT for name, (_, _, salary) in OFFICERS.items()}
    assert agora.read("codex_status")["healthy"]


def test_the_books_agree_with_the_ledger(agora):
    funds = agora.funds()
    for department, _, salary in OFFICERS.values():
        assert funds[FUNDS[department]] == SHARE - salary * UNIT - FEE
    assert sum(funds.values()) == agora.ledger.balance(agora.id)


def test_a_citizen_pays_the_membership_invoice(agora):
    before = sum(agora.funds().values())
    agora.pay("carl", invoices(agora, "carl", "membership")[0])
    assert sum(agora.funds().values()) == before + UNIT - FEE == agora.ledger.balance(agora.id)


def test_entering_beta_again_pays_no_salary_twice(agora):
    before = paid(agora)
    out = agora.enter("beta")
    refused = [e for e in out["effects"] if e["op"] == "payroll_run"]
    assert len(refused) == len(FUNDS) and all("already ran" in e["error"] for e in refused), refused
    assert paid(agora) == before


def test_departments_without_money_pay_nobody_and_the_realm_says_so(new_realm):
    """What happens today when a realm enters beta before its departments have money: the citizens are billed, no
    salary is paid, and the codex is marked unhealthy with the reason. Nothing tries again: the members must vote each
    department's payroll once it has money."""
    realm = new_realm("agora")
    populate(realm)
    out = realm.enter("beta")
    assert out["result"] == {"invoiced": len(CITIZENS)} and paid(realm) == {}
    status = realm.read("codex_status")
    assert not status["healthy"] and "payroll needs" in status["problem"]["error"], status

    fund_departments(realm)
    realm.ok("governance_update", "ctl", voting_window=0)  # a vote ends as soon as it is decided
    for department in FUNDS:
        decide(realm, "payroll_run", department=department, period="beta")
    assert paid(realm) == {name: salary * UNIT for name, (_, _, salary) in OFFICERS.items()}
