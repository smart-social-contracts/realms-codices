"""Agora as the own layer of a realm (legislation/agora), run by the realm's own code: tests/e2e runs it on the wasm."""

import pathlib

import fake_chain
import pytest
import world
from api import federation, member_realms, orgs, setup
from core import localtime
from ggg import (Calendar, Court, Department, Fund, Invoice, InstallJob, LayeredCodex, Member, Membership, MembershipVote,
                 Position, Proposal, Realm, Token, UserProfile)
from kit import call, denied, fire_timers, later, ok, rows
from test_treasury import balance_reply, ledger_ok, payouts
from test_installs import active_id, change_list, run_job

FOLDER = pathlib.Path(__file__).resolve().parents[2] / "legislation" / "agora"
AGORA = {f"spain/{p.stem}": p.read_bytes() for p in sorted(FOLDER.glob("*.py"))}
DAY, UNIT = 86400, 10**8
PARLIAMENT = ("alice", "bob", "dana", "carla")
MEMBERS = ("alice", "bob", "carla", "dana", "elena", "erin", "frank")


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
    fire_timers()
    assert failures() == {}


def stage(status):
    """The realm enters ``status`` today, without the vote."""
    Realm["1"].status = status
    data = Realm["1"].manifest_data
    Realm["1"].manifest_data = {**data, "stages": {**data.get("stages", {}), status: localtime.today()}}


def bills(user, reason=None):
    return [i for i in rows(Invoice) if i.payer == "User:" + user and reason in (None, i.reason)]


def seated():
    seat("parliament.speaker", "alice")
    seat("parliament.representative", "bob", "dana", "carla")


def voted(op, voters=PARLIAMENT, **args):
    """A vote for ``op``: of the ``department`` in ``args`` when it names one, whose first voter calls it, else of the whole
    realm, which any member may propose; the proposal, once ``voters`` have voted for it and the others abstained."""
    if args.get("department") and op in ("codex_install", "appoint"):
        p = Proposal[ok(op, voters[0], **args)["proposal"]]
    else:
        p = Proposal[ok("proposal_create", voters[0], title=op, action={"op": op, "args": args})["proposal"]]
    for name in voters:
        if p.status == "voting":
            ok("proposal_vote", name, proposal=p.id, choice="yes")
    return p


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


def test_who_joins_a_realm_that_bills_pays_the_registration_and_no_fee_that_month(realm):
    stage("beta")
    ok("invite_create", "ctl", profile="member", code="CODE-1")
    ok("realm_join", "newcomer", code="CODE-1")
    for _ in range(3):
        tick()
    assert [i.reason for i in bills("newcomer")] == ["registration"]


# ---- debts


def owe(user, days):
    """``user`` owes a membership fee since ``days`` days."""
    return Invoice(id=f"INV-{user}-{days}", payer="User:" + user, amount=100 * UNIT, symbol="REALM", status="overdue",
                   reason="membership", due_at=fake_chain.now() - days * DAY)


def test_a_late_payment_takes_one_surcharge_then_the_vote_until_it_is_paid(realm):
    stage("beta")
    seated()
    i = owe("erin", 1)
    tick()
    extra = [b for b in rows(Invoice) if b.reason.startswith("surcharge")]
    assert [b.amount for b in extra] == [5 * UNIT] and Member["erin"].status == "active"
    i.due_at -= 30 * DAY
    tick()
    assert (Member["erin"].status, Member["erin"].status_reason) == ("suspended", "debt")
    assert len([b for b in rows(Invoice) if b.reason.startswith("surcharge")]) == 1
    p = voted("appoint", MEMBERS[:5], user="erin", position="economy.tax_officer")
    assert "long overdue" in str(p.result)
    i.status = "paid"
    tick()
    assert Member["erin"].status == "active"
    Member["frank"].status, Member["frank"].status_reason = "suspended", "a court's order"
    tick()
    assert Member["frank"].status == "suspended"


# ---- salaries


def test_salaries_are_asked_for_each_month_owed(realm):
    seated()
    stage("beta")
    tick()
    assert payouts() == []  # no money yet
    Fund["DEPT-PARLIAMENT"].balances = {"REALM": 100_000 * UNIT}
    tick()
    tick()
    assert len(payouts()) == 4 and failures() == {}  # each once this month
    later(31 * DAY)
    tick()
    assert len(payouts()) == 8


# ---- majorities


def test_a_majority_follows_the_seats_and_a_rule_of_its_own_stays(realm):
    seated()
    p = voted("position_edit", MEMBERS[:5], position="parliament.representative", headcount=8)
    if p.status != "executed":
        raise AssertionError(p.result)
    assert (Department["Parliament"].policy["m"], Department["Parliament"].policy["n"]) == (5, 9)
    Department["Economy"].policy = {"m": 2, "n": 5}
    voted("position_edit", MEMBERS[:5], position="economy.tax_officer", headcount=9)
    assert Department["Economy"].policy["n"] == 5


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


def test_parliament_changes_the_numbers_within_their_limits(realm):
    seated()
    assert installs(edited("finances", 'pct("5")', 'pct("8")'), PARLIAMENT, department="Parliament") == ""
    assert "surcharge is outside its limits" in installs(
        edited("finances", 'pct("5")', 'pct("21")'), PARLIAMENT, department="Parliament")
    more = edited("finances", "    days_to_pay", "    acts = [\"fund_create\"]\n    days_to_pay")
    assert "not the chapter" in installs(more, PARLIAMENT, department="Parliament")
    hidden = AGORA["spain/finances"] + b"\n    def check_proposal_vote(self, args):\n        return self.deny('no more votes')\n"
    assert "not one of the numbers" in installs({"spain/finances": hidden}, PARLIAMENT, department="Parliament")


@pytest.mark.parametrize("chapter", ["organization", "membership", "payroll", "debts", "amendment"])
def test_parliament_changes_no_other_chapter_and_the_whole_realm_does(realm, chapter):
    seated()
    changed = {f"spain/{chapter}": AGORA[f"spain/{chapter}"] + b"\n"}
    assert "takes a vote of the whole realm" in installs(changed, PARLIAMENT, department="Parliament")
    assert installs(changed, MEMBERS) == ""


def test_parliament_cannot_add_a_chapter_beside_them(realm):
    seated()
    new = b"from realms.legislation import above\n\nclass Coup(above('coup')):\n    acts = ['user_set_status']\n"
    assert "takes a vote of the whole realm" in installs({"spain/coup": new}, PARLIAMENT, department="Parliament")


def test_no_member_of_parliament_decides_alone_for_the_realm(realm):
    seated()
    for op, args in (("codex_install", change_list(edited("organization", "voting_days = 7", "voting_days = 1"),
                                                   realm="spain", replaces=active_id())),
                     ("governance_update", {"voting_window": 3600}), ("department_set_policy", {"department": "Administration", "m": 1, "n": 1})):
        assert Proposal[ok(op, "bob", **args)["proposal"]].status == "voting", op


def test_another_department_changes_nothing(realm):
    seated()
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
