"""Agora goes from alpha to beta on the real realm: the citizens are billed and the officers are paid every month.

tests/test_hooks.py checks what the hook asks for; these check that the money moves on the ledger. The tests of the
module are one story, in order.
"""

import pytest
from conftest import FEE, UNIT, principal

OFFICERS = {"sara": ("Parliament", "speaker", 5000), "pablo": ("Government", "prime_minister", 5000),
            "tina": ("Economy", "treasurer", 4500), "julia": ("Justice", "judge", 5000)}
JOINING = [*OFFICERS, "carl", "ada"]  # carl holds no office; ada is an administrator, whom Agora does not bill
CITIZENS = ["founder", *OFFICERS, "carl"]  # once the realm has launched, its founder is a member like the others
FUNDS = {"Parliament": "DEPT-PARLIAMENT", "Government": "DEPT-GOVERNMENT", "Economy": "DEPT-ECONOMY",
         "Justice": "DEPT-JUSTICE"}
SALARIES = {name: salary * UNIT for name, (_, _, salary) in OFFICERS.items()}
DAY = 86400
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


def hours(realm, count):
    """Let ``count`` hours pass, one at a time: in each the realm runs the payroll, whose payments call the ledger."""
    for _ in range(count):
        realm.canister.wait(3600)
        for _ in range(60):
            realm.canister.pic.tick()


def seat_judges(realm, count):
    """Seat ``count`` more judges, straight in the realm's database: a vote for each would take the test too long.
    Returns their principals."""
    judges = [principal(f"judge {i}") for i in range(count)]
    for start in range(0, count, 50):
        printed = realm.canister.shell(
            "from ggg import Appointment, Position, User\nseat = Position['justice.judge']\n"
            f"seat.headcount = {count + 1}\n"
            f"for i, user in enumerate({judges[start:start + 50]!r}, {start}):\n"
            "    User(id=user)\n"
            "    Appointment(id=f'E2E-{i}', position=seat, user=user, kind='substantive', agent=False, supervisor='',\n"
            "                started_at=1)")
        assert "Traceback" not in printed, printed
    return [realm.who("julia"), *judges]


def judges_paid(realm, judges):
    return sum(realm.ledger.balance(j) > 0 for j in judges)


def give(realm, fund, amount):
    """Put ``amount`` in ``fund``, in the books and on the ledger."""
    realm.ledger.mint(realm.id, amount)
    printed = realm.canister.shell(f"from ggg import Fund\nf = Fund[{fund!r}]\n"
                                   f"f.balances = {{**f.balances, 'TEST': f.balances.get('TEST', 0) + {amount}}}")
    assert "Traceback" not in printed, printed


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
    agora.canister.wait(1)
    assert paid(agora) == SALARIES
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


def test_nobody_is_paid_twice_in_a_month(agora):
    hours(agora, 3)
    agora.enter("beta")  # it schedules the payroll again
    hours(agora, 2)
    assert paid(agora) == SALARIES


def test_the_next_month_is_paid_by_itself(agora):
    fund_departments(agora)
    agora.canister.wait(31 * DAY)
    hours(agora, 2)
    assert paid(agora) == {name: 2 * salary for name, salary in SALARIES.items()}
    assert agora.read("codex_status")["healthy"]


def test_a_department_pays_those_it_has_money_for_and_the_others_when_it_has_more(new_realm):
    """450 judges, and money for 230 of them: more than one batch, and less than all."""
    realm = new_realm("agora")
    populate(realm)
    judges = seat_judges(realm, 450)  # julia is one more
    wage = 5000 * UNIT + FEE
    realm.enter("beta")
    hours(realm, 1)
    assert judges_paid(realm, judges) == 0 and realm.read("codex_status")["healthy"]  # no money yet

    give(realm, "DEPT-JUSTICE", 230 * wage)
    batches = []
    for _ in range(4):
        hours(realm, 1)
        batches.append(judges_paid(realm, judges))
    assert batches == [100, 200, 230, 230] and realm.funds()["DEPT-JUSTICE"] == 0

    give(realm, "DEPT-JUSTICE", 300 * wage)
    hours(realm, 4)
    assert judges_paid(realm, judges) == 451 and realm.funds()["DEPT-JUSTICE"] == 79 * wage
    assert {realm.ledger.balance(j) for j in judges} == {5000 * UNIT}  # each of them once
