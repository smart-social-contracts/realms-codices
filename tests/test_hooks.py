"""Each codex's hooks, run with the realm's SDK against canned reads: no realm needed.

REALM_BACKEND points at realms-gos/src/realm_backend (default: the checkout this repo is a submodule of).
The realm's own tests (tests/ggg/test_codex.py) run the same hooks in its sandbox against a live world.
"""

import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
BACKEND = pathlib.Path(os.environ.get("REALM_BACKEND", ROOT.parent / "src" / "realm_backend"))
SDK = {}
exec((BACKEND / "core" / "sdk.py").read_text(), SDK)
USERS = [{"id": "alice", "status": "active", "profiles": ["member"]},
         {"id": "founder", "status": "active", "profiles": ["member", "admin"]}]
READS = {"user_list": {"users": USERS, "next": None},
         "department_list": {"departments": [{"id": "Administration"}], "next": None}}


def hooks(codex):
    """What the codex's ``hooks.py`` defines, loaded with the realm's SDK."""
    sdk = type(sys)("ggg_sdk")
    sdk.rpc = lambda op, **kw: {"ok": True, **(READS[op](**kw) if callable(READS[op]) else READS[op])}
    exec(SDK["SOURCE"], sdk.__dict__)
    sys.modules["ggg_sdk"] = sdk
    space = {}
    exec((ROOT / "codices" / codex / "backend" / "hooks.py").read_text(), space)
    return space


def run(codex, fn, args=None, **realm):
    manifest = json.loads((ROOT / "codices" / codex / "manifest.json").read_text())
    space = hooks(codex)
    info = {"name": "", "status": "alpha", "accounting_currency": "REALM", "accounting_currency_decimals": 8,
            "is_capital": True, "open_registration": False, **realm}
    out = space[fn](args or {}, {"config": manifest, "now": 1_790_000_000, "today": "2026-09-21",
                                  "realm": info})
    assert out["ok"], out
    assert {op for op, _ in out["effects"]} <= set(manifest["capabilities"])
    assert set(manifest["hooks"]) <= set(space)
    return out["result"], out["effects"]


def ops(effects):
    return [op for op, _ in effects]


def test_agora_bills_nothing_during_migration_then_registration_at_beta():
    _, effects = run("agora", "on_user_register", {"user": "bob"})
    assert ops(effects) == ["notification_send"]
    result, effects = run("agora", "on_user_register", {"user": "bob"}, status="beta")
    (_, invoice), (_, notice) = effects
    assert result == {"invoice": "$eff:0:invoice"} and notice["recipient"] == "User:bob"
    assert (invoice["payer"], invoice["amount"], invoice["symbol"]) == ("User:bob", 100_000_000, "REALM")


def test_agora_init_creates_its_departments_and_courts_each_after_its_parent():
    _, effects = run("agora", "init")
    assert effects[0] == ["realm_configure", {"open_registration": False, "name": "Agora"}]
    created = [a["department"] for op, a in effects if op == "department_create"]
    assert created == ["Parliament", "Government", "Economy", "Justice"]
    under = {a["department"]: a["parent"] for op, a in effects if op == "department_edit"}
    assert under == {"Government": "Parliament", "Economy": "Government", "Justice": "Parliament"}
    courts = [a for op, a in effects if op == "court_create"]
    assert [c["name"] for c in courts] == ["Supreme Court", "Court of Appeals", "District Court"]
    assert courts[0]["parent"] == "" and courts[1]["parent"].startswith("$eff:")


def test_agora_works_out_how_many_must_agree_from_the_seats():
    policy = hooks("agora")["policy"]
    assert [policy({"positions": [{"headcount": n}]})["m"] for n in (1, 2, 5, 6, 200)] == [1, 2, 3, 4, 101]
    assert policy({"unanimous": True, "positions": [{"headcount": 200}]}) == {"m": 200, "n": 200}


def test_agora_init_leaves_what_exists_alone(monkeypatch):
    """It runs again on every install: a department's name is its key, and the realm refuses a second one."""
    made = [{"id": name} for name in ("Administration", "Parliament", "Government", "Economy", "Justice")]
    monkeypatch.setitem(READS, "department_list", {"departments": made, "next": None})
    assert run("agora", "init", name="Porto")[1] == []
    monkeypatch.setitem(READS, "department_list", {"departments": made[:2], "next": None})
    _, effects = run("agora", "init", name="Porto")
    assert [a["department"] for op, a in effects if op == "department_create"] == ["Government", "Economy", "Justice"]


def test_agora_beta_bills_members_but_not_admins_and_starts_the_payroll():
    result, effects = run("agora", "on_stage_change", {"stage": "beta"})
    assert result == {"invoiced": 1}
    assert effects[-2:] == [["codex_task_schedule", {"hook": h, "every": 3600}] for h in ("pay_salaries", "collect_taxes")]
    assert run("agora", "on_stage_change", {"stage": "production"})[1] == []


def test_agora_installed_in_a_realm_that_bills_starts_the_payroll():
    assert "codex_task_schedule" not in ops(run("agora", "init")[1])
    assert "codex_task_schedule" in ops(run("agora", "init", status="beta")[1])


def test_agora_pays_what_it_owes_of_each_month_the_oldest_first():
    result, effects = run("agora", "pay_salaries", status="beta", stages={"alpha": "2026-01-01", "beta": "2026-07-15"})
    assert result == {"months": ["2026-07", "2026-08", "2026-09"]}
    assert [a["department"] for _, a in effects[:4]] == ["Parliament", "Government", "Economy", "Justice"]
    assert [(a["period"], a["since"], a["until"]) for _, a in effects[::4]] == [
        ("2026-07", "2026-07-15", "2026-08-01"), ("2026-08", "2026-08-01", "2026-09-01"),
        ("2026-09", "2026-09-01", "2026-10-01")]
    assert all((op, a["limit"], a["withhold"]) == ("payroll_run", 100, 30_000_000) for op, a in effects)
    assert run("agora", "pay_salaries", status="alpha")[1] == []
    assert run("agora", "pay_salaries", status="beta")[0] == {"months": ["2026-09"]}  # no date kept: from now on


def test_agora_looks_back_a_year_and_no_more():
    months = hooks("agora")["months_owed"]("2019-03-01", "2026-01-31")
    assert (months[0][0], months[-1], len(months)) == ("2025-01", ("2026-01", "2026-01-01", "2026-02-01"), 13)


def due_invoices(monkeypatch, rows):
    """The realm answers invoice_due_list with ``rows``, by status and what else is asked."""
    def answer(**kw):
        return {"invoices": rows.get((kw["status"], kw.get("payer_status"))) or [], "next": None}
    monkeypatch.setitem(READS, "invoice_due_list", answer)


def test_agora_follows_up_late_taxes_in_steps(monkeypatch):
    bill = {"payer": "User:carl", "amount": "1000", "symbol": "REALM", "reason": "membership"}
    due_invoices(monkeypatch, {("pending", None): [{"id": "INV-1", **bill}], ("overdue", None): [{"id": "INV-2", **bill}],
                               ("overdue", "active"): [{"id": "INV-3", **bill}, {"id": "INV-4", **bill}]})
    effects = run("agora", "collect_taxes", status="beta")[1]
    assert ops(effects) == ["invoice_refresh", "invoice_surcharge", "notification_send", "user_set_status", "notification_send"]
    assert effects[0][1] == {"invoice": "INV-1"} and (effects[1][1]["invoice"], effects[1][1]["amount"]) == ("INV-2", 50)
    assert effects[3][1] == {"user": "carl", "status": "suspended", "reason": "debt"}
    assert run("agora", "collect_taxes", status="alpha")[1] == []


def test_agora_gives_the_rights_back_only_for_a_debt_that_is_paid(monkeypatch):
    paid = {"invoice": "INV-1", "payer": "User:carl", "reason": "membership"}
    due_invoices(monkeypatch, {})
    monkeypatch.setitem(READS, "member_standing", {"status": "suspended", "reason": "debt"})
    assert run("agora", "on_invoice_paid", paid)[1][0] == ["user_set_status", {"user": "carl", "status": "active"}]
    assert run("agora", "on_invoice_paid", {**paid, "payer": "Organization:x"})[1] == []
    due_invoices(monkeypatch, {("overdue", None): [{"id": "INV-2"}]})
    assert run("agora", "on_invoice_paid", paid)[1] == []
    due_invoices(monkeypatch, {})
    monkeypatch.setitem(READS, "member_standing", {"status": "suspended", "reason": ""})  # by a vote or a judge
    assert run("agora", "on_invoice_paid", paid)[1] == []


def test_agora_refuses_an_office_only_to_who_is_suspended_for_a_debt():
    asked = {"user": "carl", "position": "economy.treasurer", "status": "suspended", "reason": "debt"}
    assert "until they are paid" in run("agora", "check_appointment", asked)[0]["refuse"]
    assert run("agora", "check_appointment", {**asked, "reason": ""})[0] == {}


def test_agora_majorities_follow_the_seats_unless_the_department_voted_its_own():
    asked = {"department": "Parliament", "before": 6, "seats": 11, "policy": {"m": 4, "n": 6, "quorum": 5, "veto": ["x"]}}
    assert run("agora", "on_seats_change", asked)[1] == [
        ["department_set_policy", {"department": "Parliament", "quorum": 5, "veto": ["x"], "m": 6, "n": 11}]]
    judges = {"department": "Justice", "before": 3, "seats": 5, "policy": {"m": 3, "n": 3}}
    assert run("agora", "on_seats_change", judges)[1][0][1]["m"] == 5
    assert run("agora", "on_seats_change", {**asked, "policy": {"m": 5, "n": 6}})[1] == []
    assert run("agora", "on_seats_change", {**asked, "department": "Parks"})[1] == []


def test_dominion_invoices_in_its_own_currency():
    _, ((op, invoice), _) = run("dominion", "on_user_register", {"user": "bob"})
    assert (op, invoice["symbol"], invoice["amount"]) == ("invoice_create", "DOM", 100_000_000)


def test_dominion_sends_no_one_to_an_extension_it_does_not_install():
    manifest = json.loads((ROOT / "codices" / "dominion" / "manifest.json").read_text())
    assert "passport_verification" not in manifest.get("dependencies", [])
    _, (_, (op, notice)) = run("dominion", "on_user_register", {"user": "bob"})
    asked, optional = notice["body"].split("\n\n")
    assert op == "notification_send" and "registration invoice" in asked and "Passport" not in asked
    assert optional.startswith("If this realm offers *Passport Verification*")


def test_syntropia_onboarding_needs_no_outside_verifier():
    """Every step a citizen is asked to take works with the realm alone; a ZK passport verifier is optional."""
    manifest = json.loads((ROOT / "codices" / "syntropia" / "manifest.json").read_text())
    assert "passport_verification" not in manifest["dependencies"]
    assert not {"passport_zk", "passport_verified"} & set(manifest["onboarding"]["identity_requirements"])
    _, (_, (op, notice)) = run("syntropia", "on_user_register", {"user": "bob"})
    steps = notice["body"].split("\n\n")[1]
    assert op == "notification_send" and "Pay your deposit" in steps and "Passport" not in steps


def test_syntropia_init_keeps_registration_by_invitation():
    _, effects = run("syntropia", "init", status="setup")
    assert effects[0] == ["realm_configure", {"open_registration": False, "name": "Syntropia"}]
    _, effects = run("syntropia", "init", name="Neo City", open_registration=True)
    assert effects[0] == ["realm_configure", {"open_registration": False}]


def test_syntropia_deposit_identity_requests_and_quarters():
    _, effects = run("syntropia", "on_user_register", {"user": "bob"})
    assert effects[0][1]["amount"] == 1_000_000
    result, _ = run("syntropia", "on_stage_change", {"stage": "beta"})
    assert result == {"invoiced": 1, "identity_requests": 2}
    quarters = [{"id": "north", "population": 5}, {"id": "south", "population": 2}]
    assert run("syntropia", "assign_quarter", {"user": "bob", "quarters": quarters})[0] == {"quarter": "south"}
    assert run("syntropia", "assign_quarter", {"user": "bob", "quarters": quarters, "preferred": "north"})[0] == {
        "quarter": "north"}
