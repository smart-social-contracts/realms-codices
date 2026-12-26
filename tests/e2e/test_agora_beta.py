"""Agora goes from alpha to beta on the real realm: the citizens are billed and the officers are paid every month.

tests/test_hooks.py checks what the hook asks for; these check that the money moves on the ledger. The tests of the
module are one story, in order.
"""

import pytest
from conftest import FEE, UNIT, package, principal

PARLIAMENT = ["sara", "rosa", "raul", "rita"]  # four of the six seats: enough to decide
OFFICERS = {"sara": ("Parliament", "speaker", 5000), **{n: ("Parliament", "representative", 4000) for n in PARLIAMENT[1:]}, "pablo": ("Government", "prime_minister", 5000),
            "tina": ("Economy", "treasurer", 4500), "julia": ("Justice", "judge", 5000)}
JOINING = [*OFFICERS, "carl", "ada"]  # carl holds no office; ada is an administrator, whom Agora does not bill
CITIZENS = ["founder", *OFFICERS, "carl"]  # once the realm has launched, its founder is a member like the others
FUNDS = {"Parliament": "DEPT-PARLIAMENT", "Government": "DEPT-GOVERNMENT", "Economy": "DEPT-ECONOMY",
         "Justice": "DEPT-JUSTICE"}
SALARIES = {name: salary * UNIT for name, (_, _, salary) in OFFICERS.items()}
DAY = 86400
SHARE = 20_000 * UNIT  # what each department gets


def populate(realm):
    """The citizens join with a registration code, and the officers take their seats."""
    code = realm.ok("invite_create", "ctl", max_uses=len(JOINING))["invite"]["code"]
    for name in JOINING:
        realm.ok("realm_join", name, code=code)
    decide(realm, "role_assign", user=realm.who("ada"), profile="admin")
    for name, (department, title, _) in OFFICERS.items():
        seat = {"user": realm.who(name), "position": f"{department.lower()}.{title}"}
        if department == "Parliament":
            decide(realm, "appoint", **seat)
        else:  # once Parliament has members enough to vote, it appoints the others
            realm.vote("Parliament", PARLIAMENT, "appoint", **seat)


def fund_departments(realm):
    """A payment to the realm, split among the four departments by an allocation rule."""
    decide(realm, "treasury_configure", config={"auto_allocate": True})
    drafted = decide(realm, "allocation_rule_draft", source_fund="ROOT",
                     rules=[{"fund": f, "share": 25_000_000} for f in FUNDS.values()])
    rule = drafted["result"]["rule"]
    decide(realm, "allocation_rule_propose", rule=rule)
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


def enter(realm, stage):
    realm.vote("Parliament", PARLIAMENT, "realm_stage_set", stage=stage, department="Parliament")
    assert realm.stage() == stage
    for _ in range(20):  # the realm bills the members right after the vote, in messages of its own
        realm.canister.pic.tick()


def invoices(realm, name, reason=None):
    rows = realm.read("my_invoices", name)["invoices"]
    return [i for i in rows if reason is None or i["reason"] == reason]


def paid(realm):
    """What each member holds on the ledger, those with nothing left out."""
    return {name: held for name in [*CITIZENS, "ada"] if (held := realm.purse(name))}


def healthy(realm):
    out = realm.read("codex_status")
    assert out["healthy"], out.get("problem")
    return True


def decide(realm, op, **args):
    """The members vote for ``op``, in a vote of the whole realm: the founder last, who never pays and is
    suspended in the story: the vote is over by then."""
    joined = [n for n in ("nora",) if n in realm.people]  # she joins late in the story
    return realm.vote("", [*OFFICERS, "carl", "ada", *joined, "founder"], "proposal_create", title=op,
                      action={"op": op, "args": args})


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
    # Nobody decides alone for the realm, whatever their seat allows.
    asked = agora.ok("governance_update", "sara", voting_window=3600)["proposal"]
    assert agora.read("proposal_get", proposal=asked)["proposal"]["status"] == "voting"
    fund_departments(agora)
    assert all(invoices(agora, name, "membership") == [] for name in [*CITIZENS, "ada"])
    assert paid(agora) == {}
    assert {f: agora.funds()[f] for f in FUNDS.values()} == dict.fromkeys(FUNDS.values(), SHARE)


def test_only_parliament_or_the_whole_realm_enters_beta(agora):
    assert "needs realm.set_stage" in agora.call("realm_stage_set", "pablo", stage="beta", department="Parliament")["error"]
    assert "does not handle" in agora.call("realm_stage_set", "sara", stage="beta", department="Government")["error"]
    assert "beta comes next" in agora.call("realm_stage_set", "sara", stage="production", department="Parliament")["error"]
    assert agora.stage() == "alpha"


def test_beta_bills_every_citizen_and_pays_every_officer(agora):
    enter(agora, "beta")
    for name in CITIZENS:
        (bill,) = invoices(agora, name, "membership")
        assert (int(bill["amount"]), bill["symbol"], bill["status"]) == (UNIT, "TEST", "pending")
    assert invoices(agora, "ada", "membership") == []
    hours(agora, 1)
    assert healthy(agora)
    assert paid(agora) == SALARIES


def test_the_books_agree_with_the_ledger(agora):
    spent = dict.fromkeys(FUNDS.values(), 0)
    for department, _, salary in OFFICERS.values():
        spent[FUNDS[department]] += salary * UNIT + FEE
    funds = agora.funds()
    assert {f: funds[f] for f in spent} == {f: SHARE - out for f, out in spent.items()}
    assert sum(funds.values()) == agora.ledger.balance(agora.id)


def test_nobody_is_paid_twice_in_a_month(agora):
    hours(agora, 4)
    assert paid(agora) == SALARIES


def test_the_next_month_a_salary_pays_the_debts_first(agora):
    """Sara pays her fee in time. The others owe it when the next salary comes, and it pays the fee; the surcharge is due a
    month later."""
    agora.pay("sara", invoices(agora, "sara", "membership")[0])
    fund_departments(agora)
    agora.canister.wait(32 * DAY)
    hours(agora, 4)
    assert healthy(agora)
    assert agora.purse("sara") == 2 * SALARIES["sara"]
    for name in ["rosa", "pablo", "tina", "julia"]:
        assert invoices(agora, name, "membership")[0]["status"] == "paid", name
        assert agora.purse(name) == 2 * SALARIES[name] - UNIT, name
    assert sum(agora.funds().values()) == agora.ledger.balance(agora.id)


def test_who_does_not_pay_takes_a_surcharge_and_then_loses_their_rights(agora):
    fee, late = invoices(agora, "carl", "membership")[0], invoices(agora, "carl", f"surcharge:{carls_fee(agora)}")
    assert fee["status"] == "overdue" and [int(i["amount"]) for i in late] == [UNIT * 5 // 100]
    assert agora.read("member_standing", user=agora.who("carl"))["status"] == "active"
    agora.canister.wait(30 * DAY)
    hours(agora, 3)
    assert healthy(agora)
    assert agora.read("member_standing", user=agora.who("carl")) == {"ok": True, "status": "suspended", "reason": "debt"}
    assert len(invoices(agora, "carl", f"surcharge:{carls_fee(agora)}")) == 1  # once
    seat = {"user": agora.who("carl"), "position": "economy.tax_officer"}
    with pytest.raises(AssertionError, match="until they are paid"):  # Parliament votes for it, and it fails
        agora.vote("Parliament", PARLIAMENT, "appoint", **seat)


def carls_fee(realm):
    return invoices(realm, "carl", "membership")[0]["id"]


def test_the_rights_come_back_with_the_last_payment(agora):
    agora.pay("carl", invoices(agora, "carl", "membership")[0])
    standing = lambda: agora.read("member_standing", user=agora.who("carl"))["status"]  # noqa: E731
    (extra,) = invoices(agora, "carl", f"surcharge:{carls_fee(agora)}")
    assert standing() == "suspended"  # the surcharge, billed over a month ago, is late too
    # He pays it and does not tell the realm, which finds the money by itself.
    agora.ledger.mint(agora.id, int(extra["amount"]), bytes.fromhex(extra["pay_to"]["subaccount"]))
    hours(agora, 1)
    assert standing() == "active" and healthy(agora)


def test_parliament_changes_what_a_late_payer_owes(agora):
    agora.vote("Parliament", PARLIAMENT, "codex_setting_set", path="taxes.surcharge_percent", value=3)
    assert agora.read("codex_status")["config"]["taxes"]["surcharge_percent"] == 3
    assert "from 0 to 20" in agora.call("codex_setting_set", "sara", path="taxes.surcharge_percent", value=50)["error"]
    assert "not a setting" in agora.call("codex_setting_set", "sara", path="governance.quorum_percent", value=1)["error"]
    agora.ok("realm_join", "nora", code=agora.ok("invite_create", "ctl", max_uses=1)["invite"]["code"])
    (fee,) = invoices(agora, "nora", "registration")
    agora.canister.wait(31 * DAY)
    hours(agora, 2)
    assert [int(i["amount"]) for i in invoices(agora, "nora", f"surcharge:{fee['id']}")] == [UNIT * 3 // 100]


def test_a_majority_follows_the_number_of_seats(agora):
    decide(agora, "position_edit", position="parliament.representative", headcount=10)
    policy = agora.read("department_get", department="Parliament")["department"]["policy"]
    assert (policy["m"], policy["n"]) == (6, 11) and healthy(agora)


def test_nobody_seats_themselves_as_the_only_judge(agora):
    """With one seat left and nobody in it, a minister's appointment is a proposal of Parliament, which is above Justice."""
    decide(agora, "department_expel", department="Justice", user=agora.who("julia"))
    decide(agora, "position_edit", position="justice.judge", headcount=1)
    asked = agora.ok("appoint", "pablo", user=agora.who("pablo"), position="justice.judge")
    assert agora.read("proposal_get", proposal=asked["proposal"])["proposal"]["status"] == "voting" and healthy(agora)


def test_a_department_pays_those_it_has_money_for_and_the_others_when_it_has_more(new_realm):
    """450 judges, and money for 230 of them: more than one batch, and less than all."""
    realm = new_realm("agora")
    populate(realm)
    judges = seat_judges(realm, 450)  # julia is one more
    wage = 5000 * UNIT + FEE
    enter(realm, "beta")
    hours(realm, 1)
    assert judges_paid(realm, judges) == 0 and healthy(realm)  # no money yet

    give(realm, "DEPT-JUSTICE", 230 * wage)
    batches = []
    for _ in range(6):
        hours(realm, 1)
        batches.append(judges_paid(realm, judges))
    assert batches == [50, 100, 150, 200, 230, 230] and realm.funds()["DEPT-JUSTICE"] == 0

    give(realm, "DEPT-JUSTICE", 300 * wage)
    hours(realm, 5)
    assert judges_paid(realm, judges) == 451 and realm.funds()["DEPT-JUSTICE"] == 79 * wage
    assert {realm.ledger.balance(j) for j in judges} == {5000 * UNIT}  # each of them once


def test_what_is_owed_of_a_month_is_paid_when_the_money_comes(new_realm):
    """Economy has no money for two months. When it has some, the older month is paid first."""
    realm = new_realm("agora")
    populate(realm)
    enter(realm, "beta")
    for name in CITIZENS:  # nobody owes anything, so the salaries are whole
        realm.pay(name, invoices(realm, name, "membership")[0])
    realm.canister.wait(31 * DAY)
    hours(realm, 1)
    assert realm.purse("tina") == 0
    wage = SALARIES["tina"] + FEE
    give(realm, "DEPT-ECONOMY", wage)
    hours(realm, 2)
    assert realm.purse("tina") == SALARIES["tina"]
    periods = realm.canister.shell("from ggg import Transfer\nprint([t.payroll for t in Transfer.load_some(1, 50)])")
    first = realm.canister.shell("from ggg import Realm\nprint(Realm['1'].manifest_data['stages']['beta'][:7])").strip()
    assert f"payroll {first} Economy" in periods
    give(realm, "DEPT-ECONOMY", 3 * wage)
    hours(realm, 3)
    assert realm.purse("tina") == 2 * SALARIES["tina"] and healthy(realm)


def test_a_new_version_changes_the_departments_and_keeps_what_the_realm_voted(new_realm):
    """The members vote for a version that gives Economy another power and more seats and asks for a higher quorum."""
    realm = new_realm("agora")
    rules = lambda: realm.canister.shell("from api.proposals import realm_rule\nprint(realm_rule()['quorum'])").strip()  # noqa: E731
    assert rules() == "20000000"
    populate(realm)
    decide(realm, "position_edit", position="economy.treasurer", salary=1)

    new = package("agora")
    new["manifest"]["version"] = "9.0.0"
    new["manifest"]["governance"]["quorum_percent"] = 30
    assert new["source"].count('{"title": "tax_officer", "headcount": 4, "salary": 2800}') == 1
    new["source"] = new["source"].replace('{"title": "tax_officer", "headcount": 4,', '{"title": "tax_officer", "headcount": 6,')
    new["source"] = new["source"].replace('["treasury.view", "treasury.manage", "transfer.create", "transfer.delete"',
                                          '["contract.terminate", "treasury.view", "treasury.manage", "transfer.create"')
    decide(realm, "codex_install", **new)
    assert healthy(realm) and realm.read("codex_status")["codex"]["version"] == "9.0.0"
    economy = realm.read("department_get", department="Economy")
    seats = {p["title"]: p for p in economy["positions"]}
    assert (int(seats["tax_officer"]["headcount"]), int(seats["treasurer"]["salary"])) == (6, 1)
    assert (economy["department"]["policy"]["m"], economy["department"]["policy"]["n"]) == (4, 7)
    given = realm.read("profile_get", profile="economy.treasurer")["allowed_to"]
    assert "contract.terminate" in given and "transfer.delete" not in given

    # How the votes of the whole realm are counted changes by a vote of its own, which the realm asks for.
    assert rules() == "20000000"
    counting = "How the votes of the whole realm are counted"
    (asked,) = [p for p in realm.read("proposal_list", status="voting")["proposals"] if p["title"] == counting]
    asked = realm.read("proposal_get", proposal=asked["id"])["proposal"]
    assert asked["action"] == {"op": "governance_update", "args": {"voting_quorum": 30_000_000}}
    for name in [*OFFICERS, "carl", "ada", "founder"]:
        if realm.read("proposal_get", proposal=asked["id"])["proposal"]["status"] == "voting":
            realm.ok("proposal_vote", name, proposal=asked["id"], choice="yes")
    assert rules() == "30000000" and healthy(realm)
