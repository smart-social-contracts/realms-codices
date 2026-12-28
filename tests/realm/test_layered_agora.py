"""Agora as the own layer of a realm (legislation/agora), run by the realm's own code: tests/e2e runs it on the wasm. What
members owe is followed up in the codex of one file (codices/agora) too, on the same code."""

import json
import pathlib

import fake_chain
import kit
import pytest
import world
from api import codex, federation, member_realms, orgs, setup
from api.proposals import realm_rule
from core import localtime, op
from ggg import (Calendar, CodexMemory, Court, Department, Fund, Invoice, InstallJob, Member, Membership, MembershipVote,
                 Position, Proposal, Realm, TaxDeclaration, TaxPolicy, Token, User, UserProfile)
from kit import call, denied, later, ok, rows
from test_treasury import balance_reply, ledger_ok, payouts
from test_installs import active_id, change_list, run_job

FOLDER = pathlib.Path(__file__).resolve().parents[2] / "legislation" / "agora"
AGORA = {f"spain/{p.stem}": p.read_bytes() for p in sorted(FOLDER.glob("*.py"))}
DAY, UNIT = 86400, 10**8
PARLIAMENT = ("alice", "bob", "dana", "carla")
MEMBERS = ("alice", "bob", "carla", "dana", "elena", "erin", "frank")
fire_schedules = getattr(kit, "fire_schedules", kit.fire_timers)  # newer cores give each run a message of its own


def install(chapters, who="ctl", **args):
    out = call("codex_install", who, **change_list(chapters, realm="spain", replaces=active_id()), **args)
    run_job()
    return out


def failures():
    return ok("codex_status", "ctl")["failures"]


def edited(chapter, old, new):
    text = AGORA[f"spain/{chapter}"].decode()
    assert old in text
    return {f"spain/{chapter}": text.replace(old, new).encode()}


def majority(department):
    return Department[department].policy["m"], Department[department].policy["n"]


def seat(position, *users):
    for user in users:
        orgs.fill(Position[position], user)


@pytest.fixture
def realm():
    """Agora installed in setup, then the launch, as a founder does it."""
    setup.start()
    for name in MEMBERS:
        world.person(name)
    Token["REALM"] or Token(id="REALM", ledger="realm-ledger", indexer="realm-indexer", decimals=8, fee=10)
    Realm["1"].name = "Spain"
    assert install(AGORA)["ok"] and rows(InstallJob)[-1].status == "done", rows(InstallJob)[-1].error
    assert Department["Administration"].policy["n"] == 1  # the founder still decides
    ok("department_set_policy", "ctl", department="Administration", m=2, n=2)  # the launch asks the founder to decide it
    ok("setup_launch", "ctl")
    Calendar["1"].voting_window = 0
    assert Realm["1"].status == "alpha" and failures() == {}
    balance_reply(0)
    ledger_ok()
    assert Department["Administration"].policy["n"] == 2


def test_a_realm_gets_the_departments_courts_and_rules(realm):
    assert {d: (Department[d].policy["m"], Department[d].policy["n"]) for d in ("Parliament", "Government", "Economy", "Justice")
            } == {"Parliament": (4, 6), "Government": (3, 5), "Economy": (3, 5), "Justice": (3, 3)}
    assert Position["parliament.representative"].salary == 4000 * UNIT
    assert Position["parliament.speaker"].profile.id == "parliament.speaker" and Fund["DEPT-ECONOMY"].department.id == "Economy"
    assert [c.name for c in rows(Court)][-3:] == ["Supreme Court", "Court of Appeals", "District Court"]
    assert rows(Court)[-1].parent == rows(Court)[-2]
    assert not Realm["1"].open_registration


def tick():
    later(3600)
    fire_schedules()
    assert failures() == {}


def stage(status):
    """The realm enters ``status`` today, without the vote."""
    Realm["1"].status = status
    data = Realm["1"].manifest_data
    Realm["1"].manifest_data = {**data, "stages": {**data.get("stages", {}), status: localtime.today()}}


def bills(user, reason=None):
    return [i for i in rows(Invoice) if i.payer == "User:" + user and reason in (None, i.reason)]


@pytest.fixture
def seated(realm):
    seat("parliament.speaker", "alice")
    seat("parliament.representative", "bob", "dana", "carla")


def vote(p, voters):
    for name in voters:
        if p.status == "voting":
            ok("proposal_vote", name, proposal=p.id, choice="yes")
    return p


def voted(op, voters=PARLIAMENT, **args):
    """A vote for ``op``: of the ``department`` in ``args`` when it names one, whose first voter calls it, else of the whole
    realm, which any member may propose; the proposal, once ``voters`` have voted for it and the others abstained."""
    if args.get("department") and op in ("codex_install", "appoint"):
        p = Proposal[ok(op, voters[0], **args)["proposal"]]
    else:
        p = Proposal[ok("proposal_create", voters[0], title=op, action={"op": op, "args": args})["proposal"]]
    return vote(p, voters)


def parliament(op, **args):
    """Parliament's vote for ``op``, also in the place of a department under it."""
    p = Proposal[ok("proposal_create", "alice", title=op, department="Parliament", action={"op": op, "args": args})["proposal"]]
    return vote(p, PARLIAMENT)


def installs(chapters, voters, **args):
    p = voted("codex_install", voters, **change_list(chapters, realm="spain", replaces=active_id()), **args)
    run_job()
    assert p.status == "executed", p.result
    return rows(InstallJob)[-1].error


# ---- members and their fees


def test_nobody_is_billed_before_the_realm_bills(realm):
    tick()
    assert not rows(Invoice)
    ok("invite_create", "ctl", profile="member", code="CODE-1")
    ok("realm_join", "newcomer", code="CODE-1")
    assert not rows(Invoice) and "Nothing to pay" in ok("notification_list", "newcomer")["notifications"][0]["body"]


def test_the_fee_is_billed_once_each_month_a_batch_at_a_time(realm):
    assert installs(edited("membership", "batch = 100", "batch = 3"), MEMBERS) == ""
    stage("beta")
    later(40 * DAY)
    for expected in (3, 6, 7, 7):
        tick()
        assert len({i.payer for i in rows(Invoice) if i.reason == "membership"}) >= min(expected, 6)
    first = len(rows(Invoice))
    assert len(bills("alice", "membership")) == 1 and bills("alice")[0].amount == UNIT
    later(31 * DAY)
    for _ in range(4):
        tick()
    assert len(bills("alice", "membership")) == 2 and len(bills("frank", "membership")) == 2
    assert len([i for i in rows(Invoice) if i.reason == "membership"]) == 2 * first


@pytest.mark.parametrize("joins_in, billed", [("beta", "registration"), ("alpha", "membership")])
def test_who_joins_a_realm_that_bills_pays_the_registration_and_who_joined_before_the_fee_of_that_month(realm, joins_in, billed):
    stage(joins_in)
    ok("invite_create", "ctl", profile="member", code="CODE-1")
    ok("realm_join", "newcomer", code="CODE-1")
    stage("beta")
    for _ in range(3):
        tick()
    assert [i.reason for i in bills("newcomer")] == [billed]


def test_a_member_who_goes_while_the_fee_is_billed_costs_nobody_theirs(realm):
    assert installs(edited("membership", "batch = 100", "batch = 3"), MEMBERS) == ""
    stage("beta")
    tick()
    billed = [i.payer[len("User:"):] for i in rows(Invoice) if i.reason == "membership"]
    for name in (billed[-1], MEMBERS[-2]):
        Member[name].delete()
        User[name].delete()
    for _ in range(4):
        tick()
    assert all(len(bills(m.id, "membership")) == 1 for m in rows(Member) if m.id != "ctl")


# ---- debts


def owe(user, days, status="overdue", reason="membership", **facts):
    """``user`` owes an invoice since ``days`` days."""
    return Invoice(id=f"INV-{len(rows(Invoice)) + 1}", payer="User:" + user, amount=100 * UNIT, symbol="REALM", status=status, reason=reason,
                   due_at=fake_chain.now() - days * DAY, facts=facts)


def billing():
    """The realm bills since an hour ago: what counts for a suspension comes after that."""
    stage("beta")
    tick()


def surcharges():
    return [i for i in rows(Invoice) if i.reason.startswith("surcharge")]


def test_a_late_payment_takes_one_surcharge_then_the_vote_until_it_is_paid(seated):
    billing()
    i = owe("erin", 1)
    tick()
    assert [b.amount for b in surcharges()] == [5 * UNIT] and Member["erin"].status == "active"
    i.due_at -= 30 * DAY
    tick()
    assert Member["erin"].status == "active"  # the realm asks the ledger first
    tick()
    assert (Member["erin"].status, Member["erin"].status_reason) == ("suspended", "debt")
    assert len(surcharges()) == 1
    p = voted("appoint", MEMBERS[:5], user="erin", position="economy.tax_officer")
    assert "long overdue" in str(p.result)
    i.status = "paid"
    tick()
    assert Member["erin"].status == "active"
    Member["frank"].status, Member["frank"].status_reason = "suspended", "a court's order"
    tick()
    assert Member["frank"].status == "suspended"


def test_a_surcharge_left_unpaid_suspends_too_and_a_courts_fine_does_not(realm):
    billing()
    fee = owe("erin", 1).id
    owe("frank", 40, reason="Penalty:PEN-1")
    tick()
    Invoice[fee].status = "paid"
    Invoice[surcharges()[0].id].due_at -= 70 * DAY
    ticks(3)
    assert (Member["erin"].status, Member["frank"].status) == ("suspended", "active")


def test_who_has_paid_on_the_ledger_is_not_suspended(realm):
    """The realm learns of a payment when it asks."""
    billing()
    i = owe("erin", 40, surcharge="INV-0")
    balance_reply(100 * UNIT + 10)
    tick()
    tick()
    assert Invoice[i.id].status == "paid" and Member["erin"].status == "active"


def test_nobody_is_suspended_while_the_ledger_does_not_answer(agora):
    for name in ("erin", "dana"):
        bills(name)[0].status = "overdue"
        bills(name)[0].due_at -= 90 * DAY
    fake_chain.state["replies"][("realm-ledger", "icrc1_balance_of")] = Exception("the ledger is stopped")
    for _ in range(3):
        later(3600)
        fire_schedules()
    assert "did not answer" in str(ok("codex_status", "ctl")) and suspended() == set()
    bills("dana")[0].status = "paid"  # what the ledger did not say in time
    balance_reply(0)
    ticks(3)
    assert suspended() == {"erin"}


@pytest.mark.parametrize("op, who", [("invoice_refresh", "ctl"), ("invoice_check", "erin")])
def test_the_rights_come_back_at_once_when_someone_has_the_payment_looked_for(realm, op, who):
    billing()
    i = owe("erin", 40, surcharge="INV-0")
    owe("erin", -30, status="pending")  # not late yet
    tick()
    tick()
    assert Member["erin"].status == "suspended"
    balance_reply(100 * UNIT + 10)
    ok(op, who, invoice=i.id)
    assert Invoice[i.id].status == "paid" and Member["erin"].status == "active" and failures() == {}


def test_old_debts_that_nobody_pays_do_not_hide_the_new_ones(realm):
    chapter = edited("debts", "batch = 10 ", "batch = 2 ")["spain/debts"].replace(b"pages = 10 ", b"pages = 2 ")
    assert installs({"spain/debts": chapter}, MEMBERS) == ""
    billing()
    Member["frank"].status, Member["frank"].status_reason = "suspended", "debt"
    for n in range(30):
        owe("frank", 90 + n, surcharge="INV-0")
    fee = owe("erin", 40)
    for _ in range(20):
        tick()
    assert [b.reason for b in surcharges()] == ["surcharge:" + fee.id] and Member["erin"].status == "suspended"


@pytest.fixture(params=["layered", "plain"])
def agora(request):
    """A realm of the one or the other that has billed its members. Frank is a tax officer."""
    if request.param == "layered":
        request.getfixturevalue("realm")
        stage("beta")
    else:
        setup.start()
        for name in MEMBERS:
            world.person(name)
        Token["REALM"] or Token(id="REALM", ledger="realm-ledger", indexer="realm-indexer", decimals=8, fee=10)
        Realm["1"].require_marketplace_approval = False
        plain = FOLDER.parents[1] / "codices" / "agora"
        ok("codex_install", "ctl", manifest=json.loads((plain / "manifest.json").read_text()),
           source=(plain / "backend" / "hooks.py").read_text())
        stage("beta")
        op.run(codex.hook("on_stage_change", {"stage": "beta"}))
        balance_reply(0)
    ticks(2)
    assert all(len(bills(name, "membership")) == 1 for name in MEMBERS)
    seat("economy.tax_officer", "frank")
    return request.param


def ticks(count):
    for _ in range(count):
        tick()


def suspended():
    return {m.id for m in rows(Member) if m.status == "suspended"}


def line(amount):
    return {"concept": "service", "amount": amount}


def test_an_invoice_that_the_codex_did_not_bill_suspends_nobody(agora):
    """The chapters keep the reasons of their own bills to themselves."""
    bill = {"payer": "erin", "amount": UNIT, "items": [line(UNIT)], "due_at": fake_chain.now() + 30 * DAY}
    for reason in ("membership", "registration", "TaxDeclaration:TD-1", "surcharge:INV-1"):
        assert call("invoice_create", "frank", reason=reason, **bill)["ok"] == (agora == "plain")
    ok("invoice_create", "frank", reason="service", **bill)
    for i in bills("erin")[1:]:
        i.due_at -= 90 * DAY
    ticks(8)
    assert suspended() == set() and len(bills("erin")) > 1


def test_an_assessed_tax_suspends_nobody_and_a_declared_one_does_where_it_can_be_told(agora):
    taxes = [{"code": code, "kind": "tax", "subject": subject, "facts": {}, **charge} for code, subject, charge in (
        ("income", "User", {"amount": UNIT}), ("revenue", "Declaration", {"rate": UNIT // 10}),
        ("mixed", "Declaration", {"rate": UNIT // 10}))]
    TaxPolicy(id="TP-1", status="superseded", adopted_at=1, taxes=[{**taxes[2], "subject": "User"}])
    TaxPolicy(id="TP-2", status="adopted", adopted_at=2, document={"symbol": "REALM"}, taxes=taxes)
    assert ok("tax_assess", "frank", period="2026", tax="income")["count"] >= len(MEMBERS)
    ok("tax_declare", "elena", base="revenue", period="2026", amount=50 * UNIT)
    ok("tax_declare", "dana", base="mixed", period="2026", amount=50 * UNIT)  # once assessed: which it was cannot be told
    for i in rows(TaxDeclaration):
        Invoice[i.invoice].due_at -= 90 * DAY
    ticks(8)
    assert suspended() == ({"elena"} if agora == "layered" else set())


def test_the_codexs_bill_counts_for_no_more_than_the_codex_billed(agora):
    """A line may lower it. One that raises it is refused, or it does not count any more where the realm cannot refuse."""
    larger, lower, late = (bills(name)[0].id for name in ("dana", "carla", "erin"))
    ok("invoice_item_add", "frank", invoice=lower, item=line(-UNIT // 2))
    assert call("invoice_item_add", "frank", invoice=larger, item=line(UNIT))["ok"] == (agora == "plain")
    Invoice[late].status = "overdue"
    extra = ok("invoice_surcharge", "frank", invoice=late, amount=UNIT, due_at=fake_chain.now() + 30 * DAY)["surcharge"]
    Invoice[late].status = "paid"
    for i in (larger, lower, extra):
        Invoice[i].due_at -= 90 * DAY
    ticks(6)
    assert suspended() == {"carla"} | ({"dana"} if agora == "layered" else set())


def test_the_codexs_own_bill_suspends_until_it_and_its_surcharge_are_paid(agora):
    fee = bills("erin")[0].id
    Invoice[fee].due_at -= 31 * DAY
    ticks(3)
    (extra,) = surcharges()
    assert extra.payer == "User:erin" and suspended() == set()  # late, and warned
    Invoice[fee].due_at -= 30 * DAY
    ticks(3)
    assert suspended() == {"erin"}
    Invoice[fee].status = "paid"
    Invoice[extra.id].due_at -= 61 * DAY
    ticks(3)
    assert suspended() == {"erin"}
    balance_reply(extra.amount + 10)
    ok("invoice_check", "erin", invoice=extra.id)
    assert suspended() == set() and failures() == {}


def test_many_assessed_taxes_do_not_delay_what_counts(realm):
    billing()
    for _ in range(90):
        owe("frank", 90, reason="TaxDeclaration:TD-0", surcharge="INV-0")
    owe("erin", 90, surcharge="INV-0")
    ticks(2)
    assert suspended() == {"erin"}


def test_what_was_owed_before_this_version_suspends_nobody(realm):
    """The realm cannot tell who billed it. Nor what is billed while the chapter does not run, unlike what came before."""
    stage("beta")
    owe("erin", 90)
    owe("frank", 90)
    Member["frank"].status, Member["frank"].status_reason = "suspended", "debt"
    kept = CodexMemory[codex.memory_key()]
    kept.memory = {**kept.memory, "debts": {"asked": ["INV-1"], "late": 2}}  # as that version left it
    ticks(4)
    assert suspended() == set() and len(surcharges()) == 2
    for name in ("dana", "carla"):
        owe(name, 20)
        tick()
        later(11 * DAY)
        owe("bob", 90)
        ticks(4)
    assert suspended() == {"dana", "carla"}
    for _ in range(20):
        later(DAY)
        owe("bob", 90)
        tick()
    ticks(4)
    assert suspended() == set() and len(CodexMemory[codex.memory_key()].memory["debts"]["gaps"]) == 20  # the oldest gaps became one


# ---- salaries


def test_salaries_are_asked_for_each_month_owed(seated):
    stage("beta")
    tick()
    assert payouts() == []  # no money yet
    Fund["DEPT-PARLIAMENT"].balances = {"REALM": 100_000 * UNIT}
    tick()
    tick()
    assert len(payouts()) == 4 and failures() == {}  # each once this month
    later(31 * DAY)
    tick()
    # Each once more, and a part of it goes to their own fee of last month, which is late by now.
    to_them = [p for p in payouts() if any(f'"{name}"; subaccount = null' in p[2] for name in PARLIAMENT)]
    assert (len(to_them), len(payouts())) == (8, 12)


# ---- majorities


def test_more_seats_raise_a_majority_and_a_rule_of_its_own_stays(realm):
    voted("position_edit", MEMBERS, position="parliament.representative", headcount=8)
    assert majority("Parliament") == (5, 9)
    voted("position_create", MEMBERS, department="Parliament", position="parliament.whip", title="whip", profile="member", headcount=2)
    assert majority("Parliament") == (6, 11)
    voted("department_set_policy", MEMBERS, department="Economy", m=6, n=10)
    voted("position_edit", MEMBERS, position="economy.tax_officer", salary=UNIT)
    voted("position_edit", MEMBERS, position="economy.tax_officer", headcount=14)
    assert majority("Economy") == (6, 10)
    assert installs({"spain/organization": AGORA["spain/organization"] + b"\n"}, MEMBERS) == ""
    assert (majority("Parliament"), majority("Economy")) == ((6, 11), (6, 10)) and failures() == {}


def test_fewer_seats_lower_no_majority(seated):
    """Else a few people could take seats away until they decide alone."""
    voted("position_edit", MEMBERS, position="parliament.representative", headcount=3)
    voted("position_close", MEMBERS, position="economy.tax_officer")
    assert (majority("Parliament"), majority("Economy")) == ((4, 6), (3, 5)) and failures() == {}


def test_nobody_takes_the_only_seat_of_a_department_alone(realm):
    seat("government.minister", "bob")
    voted("position_edit", MEMBERS, position="justice.judge", headcount=1)
    voted("position_close", MEMBERS, position="economy.tax_officer")
    for position in ("justice.judge", "economy.treasurer"):
        assert "proposal" in ok("appoint", "bob", user="bob", position=position), position
        assert not [a for a in Position[position].appointments if a.status == "active"]


@pytest.mark.parametrize("department", ("Parliament", "Justice"))
@pytest.mark.parametrize("rule", ({"m": 1, "n": 1}, {"m": 1, "n": 6}, {"m": 1, "n": 1, "quorum": 10**8}, {"m": 4, "n": 6, "threshold_of": "cast"},
                                  {"m": 4, "n": 5, "quorum": 2 * 10**7, "threshold_of": "cast"},
                                  {"m": 2, "n": 2 * 10**8 + 1}))
def test_only_the_whole_realm_lets_one_person_decide_for_a_department(seated, department, rule):
    was, asked = Department[department].policy, {"department": department, **rule}
    p = parliament("department_set_policy", **asked)
    assert p.status == "failed" and "only the whole realm may let one person decide" in str(p.result)
    assert Department[department].policy == was
    assert voted("department_set_policy", MEMBERS, **asked).status == "executed"
    assert Department[department].policy["n"] == rule["n"] and failures() == {}


def test_a_department_named_by_its_number_is_no_way_around_its_rules(seated):
    number = Department["Justice"]._id
    assert Department[number].id == "Justice"
    assert "unknown Department" in denied("department_set_policy", "alice", department=number, m=1, n=1)
    assert majority("Justice") == (3, 3)


def test_only_the_whole_realm_puts_one_person_above_a_department(seated):
    for council, above in (("Council", "Parliament"), ("Cabinet", "Council")):  # a new department starts as 1 of 1
        assert parliament("department_create", department=council, parent=above).status == "executed"
    assert parliament("department_set_policy", department="Cabinet", m=2, n=3).status == "executed"
    for council in ("Council", "Cabinet"):  # Cabinet itself takes two, but Council may decide in its place
        p = parliament("department_edit", department="Justice", parent=council)
        assert p.status == "failed" and "one person decides for Council" in str(p.result)
    assert Department["Justice"].parent.id == "Parliament"
    assert parliament("department_set_policy", department="Council", m=2, n=3).status == "executed"
    assert parliament("department_edit", department="Justice", parent="Cabinet").status == "executed"
    for council in ("Council", "Cabinet"):  # now it stands above the judges
        assert parliament("department_set_policy", department=council, m=1, n=1).status == "failed"
    assert parliament("department_edit", department="Justice", description="The courts").status == "executed"
    assert voted("department_set_policy", MEMBERS, department="Council", m=1, n=1).status == "executed" and failures() == {}


def test_a_department_deleted_does_not_come_back_with_one_person(seated):
    assert parliament("position_close", position="justice.judge").status == "executed"
    assert parliament("department_delete", department="Justice").status == "executed" and Department["Justice"] is None
    p = parliament("department_create", department="Justice", parent="Parliament")
    assert p.status == "failed" and "only the whole realm may create Justice" in str(p.result) and Department["Justice"] is None


def test_a_new_department_that_stands_above_none_of_them_may_have_one_person(seated):
    assert parliament("department_create", department="Archive", parent="Government").status == "executed"
    assert parliament("department_set_policy", department="Archive", m=1, n=2).status == "executed" and failures() == {}


@pytest.mark.parametrize("rule", ({"m": 2, "n": 6}, {"m": 4, "n": 6, "quorum": 5 * 10**7, "threshold_of": "cast"}))
def test_parliament_votes_a_rule_that_takes_more_than_one(seated, rule):
    p = parliament("department_set_policy", department="Parliament", **rule)
    assert p.status == "executed", p.result


# ---- a new version, and who may change what


def test_a_new_version_changes_what_it_changes_and_keeps_what_the_realm_voted(realm):
    voted("position_edit", MEMBERS, position="government.minister", salary=9000 * UNIT)
    new = edited("organization", '"headcount": 4, "salary": 4500', '"headcount": 6, "salary": 4600')
    text = new["spain/organization"].decode().replace('"codex.revert", ', "").replace("voting_days = 7", "voting_days = 14")
    assert installs({"spain/organization": text.encode()}, MEMBERS) == "" and failures() == {}
    minister = Position["government.minister"]
    assert (minister.headcount, minister.salary) == (6, 9000 * UNIT)
    assert Department["Government"].policy["n"] == 7 and Department["Government"].policy["m"] == 4
    assert "codex.revert" not in UserProfile["parliament.speaker"].allowed_to
    assert "codex.revert" not in UserProfile["parliament.representative"].allowed_to


def test_a_new_version_asks_the_realm_for_other_voting_rules(realm):
    assert installs(edited("organization", 'voting_quorum = pct("20")', 'voting_quorum = pct("30")'), MEMBERS) == ""
    assert failures() == {} and realm_rule()["quorum"] == 20 * 10**6
    (asked,) = [p for p in rows(Proposal) if p.title == "How the votes of the whole realm are counted"]
    assert asked.status == "voting" and asked.department.is_root
    assert asked.action == {"op": "governance_update", "args": {"voting_quorum": 30 * 10**6}}
    assert vote(asked, MEMBERS).status == "executed" and realm_rule()["quorum"] == 30 * 10**6


def test_a_new_version_takes_away_free_seats_and_nobodys_office(realm):
    seat("economy.tax_officer", "bob", "dana")
    text = AGORA["spain/organization"].decode()
    for old, new in (('"tax_officer", "headcount": 4', '"tax_officer", "headcount": 1'),  # two are taken: it stays
                     ('"minister", "headcount": 4', '"minister", "headcount": 2'),
                     ('{"title": "speaker", "headcount": 1, "salary": 5000},', ""),
                     ('"Justice", "parent": "Parliament", "unanimous": True', '"Justice", "parent": "Parliament", "unanimous": False')):
        assert old in text, old
        text = text.replace(old, new)
    assert installs({"spain/organization": text.encode()}, MEMBERS) == "" and failures() == {}
    assert Position["economy.tax_officer"].headcount == 4 and Position["parliament.speaker"].status == "closed"
    assert [majority(d) for d in ("Parliament", "Government", "Economy", "Justice")] == [(3, 5), (2, 3), (3, 5), (2, 3)]


def test_a_department_that_nobody_gave_a_rule_gets_a_majority(realm):
    """As a realm has it that comes from version 1 of the single-file Agora: one person decided."""
    Department["Economy"].policy = {"m": 1, "n": 1, "quorum": 0, "veto": []}
    CodexMemory[codex.memory_key()].memory = {}
    assert installs({"spain/organization": AGORA["spain/organization"] + b"\n"}, MEMBERS) == "" and failures() == {}
    assert majority("Economy") == (3, 5)


@pytest.mark.parametrize("number", ["days_to_pay", "surcharge", "suspend_after_days", "withhold"])
def test_parliament_takes_no_number_away(seated, number):
    """The chapters that read it would stop."""
    lines = AGORA["spain/finances"].decode().splitlines(keepends=True)
    fewer = "".join([line for line in lines if not line.startswith("    " + number)]).encode()
    assert "needs " + number in installs({"spain/finances": fewer}, PARLIAMENT, department="Parliament")


def test_parliament_changes_the_numbers_within_their_limits(seated):
    assert installs(edited("finances", 'pct("5")', 'pct("8")'), PARLIAMENT, department="Parliament") == ""
    assert "surcharge is outside its limits" in installs(
        edited("finances", 'pct("5")', 'pct("21")'), PARLIAMENT, department="Parliament")
    more = edited("finances", "    days_to_pay", "    acts = [\"fund_create\"]\n    days_to_pay")
    assert "not the chapter" in installs(more, PARLIAMENT, department="Parliament")
    hidden = AGORA["spain/finances"] + b"\n    def check_proposal_vote(self, args):\n        return self.deny('no more votes')\n"
    assert "not one of the numbers" in installs({"spain/finances": hidden}, PARLIAMENT, department="Parliament")


@pytest.mark.parametrize("chapter", ["organization", "membership", "payroll", "debts", "amendment"])
def test_parliament_changes_no_other_chapter_and_the_whole_realm_does(seated, chapter):
    changed = {f"spain/{chapter}": AGORA[f"spain/{chapter}"] + b"\n"}
    assert "takes a vote of the whole realm" in installs(changed, PARLIAMENT, department="Parliament")
    assert installs(changed, MEMBERS) == ""


def test_parliament_cannot_add_a_chapter_beside_them(seated):
    new = b"from realms.legislation import above\n\nclass Coup(above('coup')):\n    acts = ['user_set_status']\n"
    assert "takes a vote of the whole realm" in installs({"spain/coup": new}, PARLIAMENT, department="Parliament")


def test_no_member_of_parliament_decides_alone_for_the_realm(seated):
    for op, args in (("codex_install", change_list(edited("organization", "voting_days = 7", "voting_days = 1"),
                                                   realm="spain", replaces=active_id())),
                     ("governance_update", {"voting_window": 3600}), ("department_set_policy", {"department": "Administration", "m": 1, "n": 1})):
        assert Proposal[ok(op, "bob", **args)["proposal"]].status == "voting", op


def test_another_department_changes_nothing(seated):
    asked = change_list(edited("finances", 'pct("5")', 'pct("8")'), realm="spain", replaces=active_id())
    assert "does not handle codex.install" in denied("codex_install", "alice", department="Economy", **asked)


def test_the_government_decides_the_realms_word_in_the_eu(realm):
    """A vote of a realm Spain is a member of, as the realm puts it to Spain (api.member_realms)."""
    action, rule = {"op": "governance_update", "args": {}, "title": "Budget"}, {"voters": "member_realms"}
    deadline = fake_chain.now() + 7 * DAY
    Membership(id="eu", name="The EU", status="active")
    list(member_realms.begin("eu", "The EU", {"id": "FV-1", "action": action, "rule": rule, "deadline": deadline,
                                              "hash": federation.freeze(action, rule, deadline)}))
    assert Proposal[MembershipVote["eu:FV-1"].proposal_id].department.id == "Government"
    assert failures() == {}
