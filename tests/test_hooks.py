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
    sdk.rpc = lambda op, **kw: {"ok": True, **READS[op]}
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
    assert effects[-1] == ["codex_task_schedule", {"hook": "pay_salaries", "every": 3600}]
    assert run("agora", "on_stage_change", {"stage": "production"})[1] == []


def test_agora_installed_in_a_realm_that_bills_starts_the_payroll():
    assert "codex_task_schedule" not in ops(run("agora", "init")[1])
    assert "codex_task_schedule" in ops(run("agora", "init", status="beta")[1])


def test_agora_pays_the_month_in_batches_once_it_bills():
    result, effects = run("agora", "pay_salaries", status="beta")
    assert result == {"month": "2026-09"}
    assert effects == [["payroll_run", {"department": d, "period": "2026-09", "limit": 100}]
                       for d in ("Parliament", "Government", "Economy", "Justice")]
    assert run("agora", "pay_salaries", status="alpha")[1] == []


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
