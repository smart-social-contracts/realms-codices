"""Syntropia on the realm's own code: any citizen proposes, all decide, and nobody is above them."""

import pytest
import world
from api import codex as codices
from core import auth, legislation, op
from ggg import CodexMemory, Court, Department, Extension, Notification, Proposal, Realm, TaxDeclaration, TaxPolicy, Transfer, User, UserProfile
from kit import denied, later, ok, rows
from town import DAY, FOUNDER, fire, found, give, healthy, holders, invoices, join, package, pay, propose, run, standing, vote

CITIZENS = (FOUNDER, "ana", "ben", "eva")


@pytest.fixture
def city():
    """Launched with four citizens; ana is a registrar and ben a judge."""
    found("syntropia")
    for name in CITIZENS[1:]:
        join(name)
        pay(name, "deposit")
    ok("appoint", FOUNDER, position="registry.registrar", user="ana")
    ok("appoint", FOUNDER, position="justice.judge", user="ben")
    ok("setup_launch", FOUNDER)
    assert healthy()
    later(60)


def beta():
    assert propose("eva", *CITIZENS, op="realm_stage_set", stage="beta") == "executed"
    fire()
    assert Realm["1"].status == "beta" and healthy()


def test_the_city_has_helpers_and_no_government(city):
    assert {d.id for d in rows(Department)} == {"Administration", "Registry", "Justice"}
    assert len(rows(Court)) == 3
    assert not [u.id for u in rows(User) if "admin" in {p.id for p in u.profiles}]  # the founder is a citizen like any other
    assert "needs" in denied("role_assign", FOUNDER, user="eva", profile="admin")


def test_nobody_waits_for_a_deposit_that_the_city_cannot_bill():
    """A realm that has named no currency yet, as in setup."""
    found("syntropia")
    Realm["1"].accounting_currency = ""
    join("ana")
    assert invoices("ana") == [] and standing("ana") == ("active", "")


def test_the_founder_hides_no_power_in_a_seat_before_the_launch():
    found("syntropia")
    ok("profile_edit", FOUNDER, profile="registry.registrar", allowed_to=["all"])
    ok("position_edit", FOUNDER, position="justice.judge", profile="admin")
    for position in ("registry.registrar", "justice.judge"):
        ok("appoint", FOUNDER, position=position, user=FOUNDER)
    ok("setup_launch", FOUNDER)
    assert not {"all", "org.appoint"} & set(auth.permissions(FOUNDER)) and healthy()
    assert "invite.manage" in auth.permissions(FOUNDER) and "resolution.issue" in auth.permissions(FOUNDER)


def test_a_syntropia_tried_in_setup_and_adopted_after_the_launch_lets_the_citizens_vote():
    found("syntropia")
    assert ok("codex_install", FOUNDER, **package("dominion"))["init"]["ok"]
    join("ana")
    ok("setup_launch", FOUNDER)
    later(60)
    assert "needs proposal.create" in denied("proposal_create", "ana", title="Bread")
    assert propose(FOUNDER, FOUNDER, op="codex_install", **package("syntropia")) == "executed" and healthy()
    ok("proposal_vote", "ana", proposal=ok("proposal_create", "ana", title="Bread")["proposal"], choice="yes")


def test_any_citizen_proposes_and_all_decide(city):
    asked = ok("proposal_create", "eva", title="Our word", action={"op": "realm_configure", "args": {"manifesto": "Ours"}})
    assert {Proposal[asked["proposal"]].department.id} == {"Administration"}
    assert vote(asked["proposal"], *CITIZENS) == "executed" and Realm["1"].manifesto == "Ours"
    assert vote(ok("proposal_create", "eva", title="No", action={"op": "realm_configure", "args": {"manifesto": "Mine"}})[
        "proposal"], *CITIZENS[:3], choice="no") == "rejected"


@pytest.mark.parametrize("position, somebody", [("registry.registrar", "ana"), ("justice.judge", "ben")])
def test_helpers_decide_nothing_not_even_who_they_are(city, position, somebody):
    """Even with every seat taken: what concerns them is a vote of the whole city."""
    department = position.split(".")[0].title()
    for name in ("cleo", "dan"):
        join(name, "ana")
        pay(name, "deposit")
        later(60)
        assert propose("eva", *CITIZENS, op="appoint", position=position, user=name) == "executed"
    assert len(holders(department)) == 3
    assert {"org.appoint", "transfer.create", "governance.update"} & set(UserProfile[position].allowed_to) == set()
    own = ok("proposal_create", somebody, title="More pay", department=department,
             action={"op": "position_edit", "args": {"position": position, "salary": 9}})["proposal"]
    assert vote(own, *holders(department)) != "executed"
    assert propose("eva", *CITIZENS, "cleo", "dan", op="department_expel", department=department, user=somebody) == "executed"
    assert somebody not in holders(department)
    assert propose("eva", *CITIZENS, "cleo", "dan", op="position_edit", position=position, headcount=9) == "executed"
    assert Department[department].policy["m"] == 10 and healthy()


def test_a_newcomer_votes_only_once_the_deposit_is_paid(city):
    assert "invite code" in denied("realm_join", "nora")
    assert "needs invite.manage" in denied("invite_create", "eva", code="X" * 20)
    assert join("nora", "ana")["status"] == "suspended" and standing("nora") == ("suspended", "deposit")
    first = ok("proposal_create", "eva", title="Before")["proposal"]
    assert "needs proposal.vote" in denied("proposal_vote", "nora", proposal=first, choice="yes")
    assert "needs proposal.create" in denied("proposal_create", "nora", title="Mine")
    asked = ok("proposal_create", "eva", title="Judge",
               action={"op": "appoint", "args": {"position": "justice.judge", "user": "nora"}})["proposal"]
    assert vote(asked, *CITIZENS) == "failed" and "before the deposit" in str(Proposal[asked].result)
    first = ok("proposal_create", "eva", title="Before")["proposal"]
    pay("nora", "deposit")
    assert standing("nora")[0] == "active" and healthy()
    later(60)
    assert "not eligible" in denied("proposal_vote", "nora", proposal=first, choice="yes")
    ok("proposal_vote", "nora", proposal=ok("proposal_create", "nora", title="After")["proposal"], choice="yes")


def test_another_payment_does_not_replace_the_deposit(city):
    beta()
    join("nora", "ana")
    bill = ok("invoice_create", "ctl", payer="User:nora", amount=5, items=[{"concept": "x", "amount": 5}], reason="membership")
    assert bill["ok"]
    pay("nora", "membership")
    assert standing("nora") == ("suspended", "deposit")
    assert propose("eva", *CITIZENS, op="user_set_status", user="ben", status="suspended", reason="a verdict") == "executed"
    ok("invoice_create", "ctl", payer="User:ben", amount=5, items=[{"concept": "x", "amount": 5}], reason="deposit")
    pay("ben", "deposit")
    assert standing("ben") == ("suspended", "a verdict")


def test_a_city_that_asks_no_deposit_admits_who_is_invited():
    found("syntropia", fees={"deposit": 0})
    assert join("ana")["status"] == "active" and invoices("ana") == []


def test_critical_mass_asks_the_city_once_whether_to_enter_beta():
    found("syntropia", lifecycle={"critical_mass": 3})
    join("ana"), join("ben")
    ok("setup_launch", FOUNDER)
    pay("ana", "deposit")
    assert run("count_citizens") == {"citizens": 2, "asked": False}
    pay("ben", "deposit")
    later(60)
    assert run("count_citizens") == {"citizens": 3, "asked": True} and run("count_citizens") == {}
    (asked,) = [p for p in rows(Proposal) if p.status == "voting"]
    assert vote(asked.id, FOUNDER, "ana", "ben") == "executed" and Realm["1"].status == "beta"


def test_every_month_the_citizens_are_billed_and_the_helpers_paid(city):
    for fund in ("DEPT-REGISTRY", "DEPT-JUSTICE"):
        give(fund, 10**13)
    beta()
    assert [len(invoices(name, "membership")) for name in CITIZENS] == [1] * 4
    assert sum("`0.0000005 REALM`" in n.body for n in rows(Notification)) == 4
    for months in (2, 3, 4):
        later(31 * DAY)
        run("bill_beta", 2)
        run("pay_salaries", 2)
        assert [len(invoices(name, "membership")) for name in CITIZENS] == [months] * 4
        # Part of a salary may pay the helper's own late fee, in a transfer of its own.
        assert len({(t.payroll, t.seat) for t in rows(Transfer) if t.payroll}) == 2 * months


def test_who_does_not_pay_the_fee_waits_as_long_as_they_owe_it(city):
    beta()
    for name in CITIZENS[:3]:
        pay(name, "membership")
    later(61 * DAY)
    run("collect_taxes", 3)
    assert standing("eva") == ("suspended", "debt") and standing("ana")[0] == "active"
    pay("eva", "membership"), pay("eva", "surcharge")
    assert standing("eva")[0] == "active"


def adopt(*taxes):
    drafted = ok("proposal_create", "eva", title="Draft", action={"op": "tax_policy_draft", "args": {
        "document": {"title": "Taxes"}, "taxes": list(taxes)}})["proposal"]
    assert vote(drafted, *CITIZENS) == "executed"
    policy = Proposal[drafted].result["policy"]
    assert propose("eva", *CITIZENS, op="tax_policy_propose", policy=policy) == "executed"


def test_the_codex_bills_the_taxes_the_city_voted_and_no_other(city):
    poll = {"code": "poll", "kind": "tax", "subject": "User", "amount": 1000}
    beta()
    assert run("bill_taxes") == {"voted": False} and rows(TaxDeclaration) == []
    assert "needs tax.assess" in denied("tax_assess", "ana", period="2026")
    adopt(poll)
    year = run("bill_taxes")["period"]
    assert sorted(d.declarant for d in rows(TaxDeclaration)) == sorted(f"User:{n}" for n in CITIZENS)
    assert run("bill_taxes", 3) == {"billed": year} and len(rows(TaxDeclaration)) == 4
    adopt({**poll, "code": "other"})
    run("bill_taxes")
    assert len(rows(TaxDeclaration)) == 4  # a later policy starts with the next period
    later(366 * DAY)
    run("bill_taxes", 2)
    assert [d.base for d in rows(TaxDeclaration)[4:]] == ["other"] * 4 and healthy()
    # Taxes twice a year instead of once: the year that is billed already is not billed again, and the next one is.
    assert propose("eva", *CITIZENS, op="codex_setting_set", path="taxes.period_months", value=6) == "executed"
    assert run("bill_taxes", 2) == {"billed": str(int(year) + 1)} and len(rows(TaxDeclaration)) == 8
    later(366 * DAY)
    run("bill_taxes", 2)
    assert len(rows(TaxDeclaration)) == 12


def test_the_taxes_of_a_bigger_city_are_billed_over_several_runs(city):
    beta()
    for i in range(130):
        world.person(f"citizen-{i}")
    policy = TaxPolicy(id="TAX-9", document={"title": "Taxes"}, taxes=[
        {"code": "poll", "kind": "tax", "subject": "User", "amount": 1000, "facts": {}}], status="draft")
    kept = rows(CodexMemory)[0]
    kept.memory = {**kept.memory, "taxes": {"voted": True}}
    assert not op.run(codices.hook("bill_taxes"))["effects"][0]["ok"]  # nothing adopted yet: it tries again
    policy.status = "adopted"
    billed = []
    for _ in range(5):
        run("bill_taxes")
        billed.append(TaxDeclaration.count())
    assert billed == [50, 100, 134, 134, 134]


def pages(**who):
    """The pages a realm is launched with, for administrators only; or who gets each of them now."""
    for page in () if Extension["vault"] else ("vault", "realm_settings", "admin_dashboard", "public_dashboard"):
        Extension(id=page, version="1.0.0", status="installed", access=None if page == "public_dashboard" else {"profiles": ["admin"]})
    return {e.id: (e.access or {}).get("profiles", []) for e in rows(Extension)}


OPEN = {"vault": ["admin", "member"], "realm_settings": ["admin", "member"], "admin_dashboard": ["admin"], "public_dashboard": []}
opens_pages = pytest.mark.skipif(legislation.refused_effect("extension_set_access", {}) is not None, reason="from Realms GOS 0.9.0 on")


def test_from_the_launch_on_every_citizen_sees_the_treasury_and_proposes_a_payment():
    found("syntropia")
    join("eva")
    assert "needs treasury.view" in denied("treasury_view", "eva")
    ok("setup_launch", FOUNDER)
    assert healthy() and "needs treasury.view" in denied("treasury_view", "eva")  # no vote before the deposit, nor this
    pay("eva", "deposit")
    assert ok("treasury_view", "eva")["funds"] is not None
    assert "needs treasury.view" in denied("treasury_view", "somebody")
    assert "treasury.manage" not in auth.permissions("eva")


@opens_pages
def test_from_the_launch_on_every_citizen_gets_the_pages_of_the_treasury_and_of_the_settings():
    found("syntropia")
    assert pages()["vault"] == ["admin"]
    ok("setup_launch", FOUNDER)
    assert healthy() and pages() == OPEN


@pytest.mark.parametrize("launched_on", ["2.0.0", "dominion"])
def test_a_city_that_launched_without_it_gets_the_view_of_the_treasury_once_with_the_new_version(launched_on):
    found("syntropia" if launched_on == "2.0.0" else "dominion")
    join("ana")
    pages()
    ok("setup_launch", FOUNDER)
    later(60)
    for memory in rows(CodexMemory):  # as 2.0.0 left it
        memory.memory = {k: v for k, v in memory.memory.items() if k != "open"}
    member, voters = UserProfile["member"], (FOUNDER,) if launched_on == "dominion" else (FOUNDER, "ana")
    member.allowed_to = [p for p in member.allowed_to if p != "treasury.view"]
    for page in ("vault", "realm_settings"):
        Extension[page].access = {"profiles": ["admin"], "departments": []}
    assert propose(FOUNDER, *voters, op="codex_install", **package("syntropia", version="2.0.2")) == "executed" and healthy()
    assert {"treasury.view", "proposal.create", "proposal.vote", "resolution.query"} <= set(member.allowed_to)
    if not opens_pages.args[0]:
        assert pages() == OPEN
    member.allowed_to = [p for p in member.allowed_to if p != "treasury.view"]  # the city takes it back
    assert propose(FOUNDER, FOUNDER, "ana", op="codex_install", **package("syntropia", version="2.0.3")) == "executed" and healthy()
    assert "treasury.view" not in member.allowed_to


def test_a_city_of_version_1_keeps_its_departments_and_its_administrators(city):
    """As 1.3.1 left it: a Congress, and nothing remembered."""
    for memory in rows(CodexMemory):
        memory.memory = {}
    ok("department_create", "ctl", department="Congress") if Department["Congress"] is None else None
    Department["Registry"] and propose("eva", *CITIZENS, op="role_assign", user="eva", profile="admin")
    assert propose("eva", *CITIZENS, op="codex_install", **package("syntropia", version="2.0.2")) == "executed"
    assert "admin" in {p.id for p in User["eva"].profiles} and healthy()
    assert ok("codex_status", "ctl")["codex"]["version"] == "2.0.2"
    assert [m.memory.get("older") for m in rows(CodexMemory)] == [True]
