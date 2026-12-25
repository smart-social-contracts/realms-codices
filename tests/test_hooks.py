"""Each codex's hooks, run with the realm's SDK against canned reads: no realm needed.

REALM_BACKEND points at realms-gos/src/realm_backend (default: the checkout this repo is a submodule of).
The realm's own tests (tests/ggg/test_codex.py) run the same hooks in its sandbox against a live world.
"""

import json
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BACKEND = pathlib.Path(os.environ.get("REALM_BACKEND", ROOT.parent / "src" / "realm_backend"))
SDK = {}
exec((BACKEND / "core" / "sdk.py").read_text(), SDK)
USERS = [{"id": "alice", "status": "active", "profiles": ["member"]},
         {"id": "founder", "status": "active", "profiles": ["member", "admin"]}]
READS = {"user_list": {"users": USERS, "next": None},
         "department_list": {"departments": [{"id": "Administration"}], "next": None},
         "department_get": {"department": {"policy": {"m": 1, "n": 1, "quorum": 0, "veto": []}}, "positions": []}}


READS_AT_START = dict(READS)


def hooks(codex):
    """What the codex's ``hooks.py`` defines, loaded with the realm's SDK."""
    sdk = type(sys)("ggg_sdk")
    sdk.rpc = lambda op, **kw: {"ok": True, **(READS[op](**kw) if callable(READS[op]) else READS[op])}
    exec(SDK["SOURCE"], sdk.__dict__)
    sys.modules["ggg_sdk"] = sdk
    space = {}
    exec((ROOT / "codices" / codex / "backend" / "hooks.py").read_text(), space)
    return space


def run(codex, fn, args=None, memory=None, voting=None, **realm):
    manifest = json.loads((ROOT / "codices" / codex / "manifest.json").read_text())
    space = hooks(codex)
    info = {"name": "", "status": "alpha", "accounting_currency": "REALM", "accounting_currency_decimals": 8,
            "is_capital": True, "open_registration": False, **realm}
    out = space[fn](args or {}, {"config": manifest, "now": 1_790_000_000, "today": "2026-09-21",
                                  "realm": info, "memory": memory or {}, "voting": voting or {"voting_window": 604800}})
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


def test_agora_init_creates_only_the_departments_that_do_not_exist(monkeypatch):
    """It runs again on every install: a department's name is its key, and the realm refuses a second one."""
    existing(monkeypatch, space_of())
    assert updated(economy()) == []
    made = [{"id": "Administration"}, {"id": "Parliament"}]
    monkeypatch.setitem(READS, "department_list", {"departments": made, "next": None})
    _, effects = run("agora", "init", name="Porto")
    assert [a["department"] for op, a in effects if op == "department_create"] == ["Government", "Economy", "Justice"]


def test_agora_beta_bills_members_but_not_admins_and_starts_the_payroll():
    result, effects = run("agora", "on_stage_change", {"stage": "beta"})
    assert result == {"invoiced": 1}
    assert effects[-2:] == [["codex_task_schedule", {"hook": h, "every": 3600}] for h in ("pay_salaries", "collect_taxes")]
    assert run("agora", "on_stage_change", {"stage": "production"})[1] == [VOTES]


VOTES = ["department_set_policy", {"department": "Administration", "m": 2, "n": 2}]


@pytest.mark.parametrize("codex", ["agora", "syntropia"])
def test_what_the_whole_realm_decides_is_put_to_a_vote_from_the_launch_on(codex, monkeypatch):
    """Left at the 1 of 1 a realm starts with, any one member of Parliament would change the voting rules alone."""
    assert run(codex, "on_stage_change", {"stage": "alpha"})[1] == [VOTES]
    assert VOTES not in run(codex, "init", status="setup")[1]  # the founder still decides
    assert VOTES in run(codex, "init", status="alpha")[1]
    strict = {"department": {"policy": {"m": 1, "n": 1, "quorum": 5, "veto": []}}, "positions": []}
    monkeypatch.setitem(READS, "department_get", strict)
    assert run(codex, "on_stage_change", {"stage": "alpha"})[1] == []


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


RULES = {"voting_window": 604800, "voting_quorum": 20_000_000, "voting_threshold": 50_000_000}


def test_agora_sets_its_voting_rules_and_leaves_those_the_realm_voted():
    def set_by(**kw):
        return [a for op, a in run("agora", "init", **kw)[1] if op == "governance_update"]

    assert set_by() == [{"voting_quorum": 20_000_000, "voting_threshold": 50_000_000}]
    assert set_by(voting={"voting_window": 180, "voting_quorum": 30_000_000}) == [{"voting_threshold": 50_000_000}]
    older = {"voting": {**RULES, "voting_quorum": 10_000_000}}  # what the version before set
    assert set_by(memory=older, voting=older["voting"]) == [{"voting_quorum": 20_000_000}]
    assert set_by(memory=older, voting={**RULES, "voting_quorum": 15_000_000}) == []
    assert set_by(memory={"voting": RULES}, voting=RULES) == []


def existing(monkeypatch, space, change=lambda positions: None, policy=None, lacking=()):
    """A realm with Agora's departments as this version makes them, but for ``change`` to Economy's seats, its ``policy``
    and the permissions its seats are ``lacking``."""
    made = {d["name"]: d for d in space["DEPARTMENTS"]}

    def department(department):
        if department == "Administration":
            return READS_AT_START["department_get"]
        d = made[department]
        rows = [{"id": space["seat_of"](d["name"], p["title"]), "title": p["title"], "headcount": p["headcount"],
                 "salary": p["salary"] * 100_000_000, "status": "open", "filled": 1,
                 "profile": space["seat_of"](d["name"], p["title"])} for p in d["positions"]]
        rule = space["policy"](d)
        if department == "Economy":
            change(rows)
            rule = policy or rule
        return {"department": {"policy": rule}, "positions": rows}

    def profile(profile):
        d = next(d for d in made.values() if profile.startswith(d["name"].lower()))
        return {"allowed_to": [p for p in d["permissions"] if d["name"] != "Economy" or p not in lacking]}

    monkeypatch.setitem(READS, "department_list", {"departments": [{"id": n} for n in made], "next": None})
    monkeypatch.setitem(READS, "department_get", department)
    monkeypatch.setitem(READS, "profile_get", profile)


def economy(**changes):
    """What the version before remembers: this version's departments, with ``changes`` to Economy."""
    kept = [a for op, a in run("agora", "init")[1] if op == "codex_remember"][0]["memory"]["departments"]
    return {"departments": {**kept, "Economy": {**kept["Economy"], **changes}}, "voting": RULES}


def updated(memory):
    return [e for e in run("agora", "init", memory=memory, voting=RULES, name="Agora")[1]
            if e[0] != "codex_remember" and e != VOTES]


def space_of():
    from_sdk = hooks("agora")
    return {**from_sdk, "seat_of": sys.modules["ggg_sdk"].key}


def test_a_new_agora_gives_and_takes_the_permissions_it_changes_and_no_other(monkeypatch):
    now = next(d for d in space_of()["DEPARTMENTS"] if d["name"] == "Economy")["permissions"]
    same = economy()
    before = economy(permissions=[p for p in now if p != "tax.assess"] + ["old.power"])
    # The realm took land.assess away from Economy by a vote of its own: it stays away.
    existing(monkeypatch, space_of(), lacking=("tax.assess", "land.assess"))
    assert updated(same) == []
    effects = updated(before)
    assert [(op, a["profile"]) for op, a in effects] == [("profile_edit", "economy.treasurer"),
                                                         ("profile_edit", "economy.tax_officer")]
    assert set(effects[0][1]["allowed_to"]) == set(now) - {"land.assess"}
    assert set(updated({})[0][1]["allowed_to"]) == set(now)  # older than the memory: it gets all it lacks


def test_a_new_agora_changes_the_seats_that_the_realm_did_not(monkeypatch):
    seats = economy()["departments"]["Economy"]["seats"]
    fewer = {**seats, "tax_officer": {**seats["tax_officer"], "headcount": 2}}
    before = economy(seats=fewer)

    def two(rows):
        rows[1]["headcount"] = 2
    existing(monkeypatch, space_of(), two, {"m": 2, "n": 3})
    assert updated(before) == [["position_edit", {"position": "economy.tax_officer", "headcount": 4}],
                               ["department_set_policy", {"department": "Economy", "quorum": 0, "veto": [], "m": 3, "n": 5}]]

    def three(rows):
        rows[1]["headcount"] = 3
    existing(monkeypatch, space_of(), three, {"m": 3, "n": 4})
    assert updated(before) == []  # the realm voted three
    gone = economy(seats={**seats, "clerk": {"headcount": 1, "salary": 1}})
    existing(monkeypatch, space_of(), lambda rows: rows.append({**rows[0], "id": "economy.clerk", "headcount": 1, "filled": 0}),
             {"m": 4, "n": 6})
    assert [op for op, _ in updated(gone)] == ["position_close", "department_set_policy"]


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
