"""Each codex's hooks, run with the realm's SDK against canned reads: no realm needed.

REALM_BACKEND points at realms-gos/src/realm_backend (default: the checkout this repo is a submodule of).
The realm's own tests (tests/ggg/test_codex.py) run the same hooks in its sandbox against a live world.
"""

import json
import os
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BACKEND = pathlib.Path(os.environ.get("REALM_BACKEND", ROOT.parent / "src" / "realm_backend"))
SDK = {}
exec((BACKEND / "core" / "sdk.py").read_text(), SDK)
USERS = [{"id": "alice", "status": "active", "profiles": ["member"]},
         {"id": "gone", "status": "inactive", "profiles": ["member"]},
         {"id": "founder", "status": "active", "profiles": ["member", "admin"]}]
READS = {"user_list": lambda count=100, **window: {"users": USERS[window.get("from", 1) - 1:], "next": None},
         "department_list": {"departments": [{"id": "Administration"}], "next": None},
         "department_get": {"department": {"policy": {"m": 1, "n": 1, "quorum": 0, "veto": []}}, "positions": []},
         "profile_get": {"id": "member", "allowed_to": ["proposal.create", "proposal.vote", "resolution.query"]}}


READS_AT_START = dict(READS)


def hooks(codex):
    """What the codex's ``hooks.py`` defines, loaded with the realm's SDK."""
    sdk = type(sys)("ggg_sdk")
    sdk.rpc = lambda op, **kw: {"ok": True, **(READS[op](**kw) if callable(READS[op]) else READS[op])}
    exec(SDK["SOURCE"], sdk.__dict__)
    sys.modules["ggg_sdk"] = sdk
    space = {}
    path = ROOT / "codices" / codex / "backend" / "hooks.py"
    exec(compile(path.read_text(), str(path), "exec"), space)
    return space


def manifest(codex):
    return json.loads((ROOT / "codices" / codex / "manifest.json").read_text())


def run(codex, fn, args=None, memory=None, voting=None, now=1_790_000_000, **realm):
    declared, space = manifest(codex), hooks(codex)
    info = {"name": "", "status": "alpha", "accounting_currency": "REALM", "accounting_currency_decimals": 8,
            "is_capital": True, "open_registration": False, **realm}
    out = space[fn](args or {}, {"config": declared, "now": now, "today": "2026-09-21",
                                  "realm": info, "memory": memory or {}, "voting": voting or {"voting_window": 604800}})
    assert out["ok"], out
    assert {op for op, _ in out["effects"]} <= set(declared["capabilities"])
    assert set(declared["hooks"]) <= set(space)
    return out["result"], out["effects"]


def ops(effects):
    return [op for op, _ in effects]


def test_agora_bills_nothing_during_migration_then_registration_at_beta():
    _, effects = run("agora", "on_user_register", {"user": "bob"})
    assert ops(effects) == ["notification_send"]
    result, effects = run("agora", "on_user_register", {"user": "bob"}, status="beta")
    (_, invoice), (_, kept), (_, notice) = effects
    assert result == {"invoice": "$eff:0:invoice"} and notice["recipient"] == "User:bob"
    assert kept == {"part": "billed", "memory": [["$eff:0:invoice", "$eff:0:invoice", 100_000_000]]}
    assert (invoice["payer"], invoice["amount"], invoice["symbol"]) == ("User:bob", 100_000_000, "REALM")


def test_agora_works_out_how_many_must_agree_from_the_seats():
    policy = hooks("agora")["policy"]
    assert [policy({"positions": [{"headcount": n}]})["m"] for n in (2, 5, 6, 200)] == [2, 3, 4, 101]
    assert policy({"positions": [{"headcount": 1}]}) == {"m": 2, "n": 2}  # 1 of 1 would be one person, with no vote
    assert policy({"unanimous": True, "positions": [{"headcount": 200}]}) == {"m": 200, "n": 200}


def test_agora_init_creates_only_the_departments_that_do_not_exist(monkeypatch):
    """It runs again on every install: a department's name is its key, and the realm refuses a second one."""
    existing(monkeypatch)
    assert updated(economy()) == []
    made = [{"id": "Administration"}, {"id": "Parliament"}]
    monkeypatch.setitem(READS, "department_list", {"departments": made, "next": None})
    _, effects = run("agora", "init", name="Porto")
    assert [a["department"] for op, a in effects if op == "department_create"] == ["Government", "Economy", "Justice"]


def members_list(*rows):
    """What ``user_list`` answers for ``rows``, each a place in the list and an id: pages by place, as the realm's."""
    def user_list(count=100, **window):
        there = [(place, who) for place, who in rows if place >= window.get("from", 1)]
        page, rest = there[:count], there[count:]
        return {"users": [{"id": who, "status": "active", "profiles": ["member"]} for _, who in page],
                "next": page[-1][0] + 1 if rest else None}
    return user_list


def billed_in_turns(codex, places):
    """Run ``bill_beta`` until it says there is no more: who each run billed."""
    turns, memory, more = [], {"billing": places, "kept": 1}, True
    while more:
        result, effects = run(codex, "bill_beta", memory=memory, status="beta")
        more, memory = result["more"], next(a["memory"] for op, a in effects if op == "codex_remember")
        assert memory["kept"] == 1  # what else the codex remembers stays
        turns.append([a["payer"][len("User:"):] for op, a in effects if op == "invoice_create"])
        assert len(turns) < 50
    assert run(codex, "bill_beta", memory=memory, status="beta") == ({"more": False}, [])
    return turns


def test_agora_beta_starts_the_billing_the_payroll_and_the_follow_up():
    _, effects = run("agora", "on_stage_change", {"stage": "beta"}, memory={"voting": {}, "launched": True})
    assert ops(effects) == ["department_set_policy", "codex_remember"] + 3 * ["codex_task_schedule"]
    assert [a for op, a in effects if op == "codex_task_schedule"] == [
        {"hook": h, "every": 3600} for h in ("bill_beta", "pay_salaries", "collect_taxes")]
    assert run("agora", "on_stage_change", {"stage": "production"}, memory={"launched": True})[1] == [VOTES]


def test_agora_bills_members_but_not_admins():
    result, effects = run("agora", "bill_beta", memory={"billing": {"next": 1, "last": 3}}, status="beta")
    assert result == {"more": False}
    assert ops(effects) == ["invoice_create", "codex_remember", "notification_send"]
    assert effects[0][1]["payer"] == effects[2][1]["recipient"] == "User:alice"


@pytest.mark.parametrize("codex", ["agora", "dominion", "syntropia"])
def test_who_joins_after_beta_is_not_billed_for_it(codex, monkeypatch):
    """They got the invoice of who joins. Some of the places before them are of members who left."""
    before = [(place, "old%d" % place) for place in range(1, 181) if place % 3]
    monkeypatch.setitem(READS, "user_list", members_list(*before))
    _, effects = run(codex, "on_stage_change", {"stage": "beta"})
    places = next(a["memory"] for op, a in effects if a.get("part") == "billing")
    after = [(place, "new%d" % place) for place in range(181, 400)]
    monkeypatch.setitem(READS, "user_list", members_list(*before, *after))
    assert [who for turn in billed_in_turns(codex, places) for who in turn] == [who for _, who in before]


VOTES = ["department_set_policy", {"department": "Administration", "m": 2, "n": 2}]


@pytest.mark.parametrize("codex", ["agora", "dominion", "syntropia"])
def test_what_the_whole_realm_decides_is_put_to_a_vote_from_the_launch_on(codex, monkeypatch):
    """Left at the 1 of 1 a realm starts with, any one member of Parliament would change the voting rules alone."""
    assert VOTES in run(codex, "on_stage_change", {"stage": "alpha"})[1]
    assert VOTES not in run(codex, "init", status="setup")[1]  # the founder still decides
    assert VOTES in run(codex, "init", status="alpha")[1]
    strict = {"department": {"policy": {"m": 1, "n": 1, "quorum": 5, "veto": []}}, "positions": []}
    monkeypatch.setitem(READS, "department_get", strict)
    assert VOTES not in run(codex, "on_stage_change", {"stage": "alpha"})[1]


def test_agora_installed_in_a_realm_that_bills_starts_the_payroll():
    assert "codex_task_schedule" not in ops(run("agora", "init")[1])
    assert "codex_task_schedule" in ops(run("agora", "init", status="beta")[1])


DEPARTMENTS = {"departments": [{"id": d} for d in ("Administration", "Parliament", "Government", "Economy", "Justice")],
               "next": None}


def test_agora_pays_what_it_owes_of_each_month_the_oldest_first(monkeypatch):
    monkeypatch.setitem(READS, "department_list", DEPARTMENTS)
    result, effects = run("agora", "pay_salaries", status="beta", stages={"alpha": "2026-01-01", "beta": "2026-07-15"})
    assert result == {"months": ["2026-07", "2026-08", "2026-09"]}
    assert [a["department"] for _, a in effects[:4]] == ["Parliament", "Government", "Economy", "Justice"]
    assert [(a["period"], a["since"], a["until"]) for _, a in effects[::4]] == [
        ("2026-07", "2026-07-15", "2026-08-01"), ("2026-08", "2026-08-01", "2026-09-01"),
        ("2026-09", "2026-09-01", "2026-10-01")]
    assert all((op, a["limit"], a["withhold"]) == ("payroll_run", 50, 30_000_000) for op, a in effects)
    assert effects[0][1]["kinds"] == ["membership", "registration", "TaxDeclaration", "surcharge"]  # and no court's fine
    assert run("agora", "pay_salaries", status="alpha")[1] == []
    assert run("agora", "pay_salaries", status="beta")[0] == {"months": ["2026-09"]}  # no date kept: from now on


def test_agora_pays_no_department_that_the_realm_deleted(monkeypatch):
    left = {"departments": [d for d in DEPARTMENTS["departments"] if d["id"] != "Economy"], "next": None}
    monkeypatch.setitem(READS, "department_list", left)
    assert [a["department"] for _, a in run("agora", "pay_salaries", status="beta")[1]] == ["Parliament", "Government", "Justice"]


def test_agora_looks_back_a_year_and_no_more():
    months = hooks("agora")["months_owed"]("2019-03-01", "2026-01-31")
    assert (months[0][0], months[-1], len(months)) == ("2025-01", ("2026-01", "2026-01-01", "2026-02-01"), 13)


NOW, DAY = 1_790_000_000, 86400


class Taxes:
    """The realm's invoices and members as Agora reads them, and the runs of ``collect_taxes`` over them."""

    def __init__(self, monkeypatch, **standing):
        self.rows, self.memory, self.standing, self.answers = [], {}, {"carl": "active", **standing}, True
        monkeypatch.setitem(READS, "invoice_due_list", self.due)
        monkeypatch.setitem(READS, "member_standing", lambda user: {
            "status": self.standing[user], "reason": "debt" if self.standing[user] == "suspended" else ""})

    def bill(self, late, user="carl", status="overdue", reason="membership", surcharged=True, billed=1000):
        """An invoice of 1000 due ``late`` days ago, for which Agora ``billed`` that much, or nothing; its id."""
        self.rows.append({"id": "INV-%d" % (len(self.rows) + 1), "payer": "User:" + user, "amount": "1000", "symbol": "REALM",
                          "status": status, "reason": reason, "due_at": NOW - late * DAY, "surcharged": surcharged})
        if billed:
            self.memory.setdefault("billed", []).append([len(self.rows), len(self.rows), billed])
        return self.rows[-1]["id"]

    def due(self, status, due_before, payer=None, kinds=None, surcharged=None, payer_status=None, count=100, **page):
        """As invoice_due_list: a page counts the rows it reads, not those that match."""
        start = page.get("from", 1)
        rows = [(n, r) for n, r in enumerate(self.rows, 1)
                if n >= start and (payer == r["payer"] if payer else r["status"] == status)][:count + 1]
        found = [r for _, r in rows[:count] if r["status"] == status and r["due_at"] < due_before
                 and (kinds is None or r["reason"].partition(":")[0] in kinds) and surcharged in (None, r["surcharged"])
                 and payer_status in (None, self.standing[r["payer"][5:]])]
        return {"invoices": found, "next": rows[count][0] if len(rows) > count else None}

    def collect(self, hours=0):
        """One run, ``hours`` from now: its effects, without the memory it keeps and the notices. The ledger ``answers`` or not."""
        effects = run("agora", "collect_taxes", status="beta", memory=self.memory, now=NOW + 3600 * hours)[1]
        for a in [a for op, a in effects if op == "codex_remember"]:
            kept = json.loads(re.sub(r"\$eff:\d+:checked", "1", json.dumps(a["memory"]))) if self.answers else a["memory"]
            self.memory = {**self.memory, a["part"]: kept} if a.get("part") else kept
        return [(op, a.get("invoice") or a["user"]) for op, a in effects if op not in ("codex_remember", "notification_send")]


def test_agora_follows_up_late_taxes_in_steps(monkeypatch):
    taxes = Taxes(monkeypatch)
    pending, fee = taxes.bill(0.1, status="pending"), taxes.bill(1, surcharged=False)
    assert taxes.collect() == [("invoice_surcharge", fee), ("invoice_refresh", pending)]
    effects = run("agora", "collect_taxes", status="beta")[1]
    (extra,) = [a for op, a in effects if op == "invoice_surcharge"]
    assert (extra["amount"], extra["due_at"]) == (50, NOW + 30 * DAY)
    assert run("agora", "collect_taxes", status="alpha")[1] == []


def test_agora_suspends_only_who_still_owes_after_the_ledger_was_asked(monkeypatch):
    """The realm learns of a payment when it asks: who has paid without telling it is not suspended."""
    taxes = Taxes(monkeypatch, erin="active")
    carls, erins = taxes.bill(31), taxes.bill(31, "erin")
    for taxes.answers in (False, False, True):  # nobody is suspended while it does not answer
        assert taxes.collect() == [("invoice_refresh", carls), ("invoice_refresh", erins)]
    taxes.rows[1]["status"] = "paid"  # what the ledger answered
    assert taxes.collect() == [("user_set_status", "carl")]
    taxes.standing["carl"] = "suspended"
    assert taxes.collect() == [("invoice_refresh", carls)]  # and again while they are suspended, to end it


def test_agora_suspends_nobody_who_left_or_whom_a_court_suspended_in_between(monkeypatch):
    taxes = Taxes(monkeypatch)
    taxes.bill(31)
    taxes.collect()
    taxes.standing["carl"] = "inactive"
    assert taxes.collect() == []


def test_agora_suspends_for_a_surcharge_left_unpaid_too(monkeypatch):
    taxes = Taxes(monkeypatch)
    extra = taxes.bill(31, reason="surcharge:INV-9")
    assert taxes.collect() == [("invoice_refresh", extra)] and taxes.collect() == [("user_set_status", "carl")]
    fine = Taxes(monkeypatch)
    fine.bill(400, reason="Penalty:PEN-1", surcharged=False)  # a court's
    assert fine.collect() == fine.collect() == []


def test_old_debts_that_nobody_pays_do_not_hide_the_new_ones_from_agora(monkeypatch):
    taxes = Taxes(monkeypatch, frank="suspended")
    for _ in range(10_001):
        taxes.bill(400, "frank", billed=0)
    fee = taxes.bill(1, surcharged=False)
    done = [what for _ in range(12) for what in taxes.collect() if what[1] == fee]
    assert done == [("invoice_surcharge", fee)]
    taxes.rows[-1].update(surcharged=True, due_at=NOW - 31 * DAY)
    done = [what for _ in range(12) for what in taxes.collect() if what[1] in (fee, "carl")]
    assert done == [("invoice_refresh", fee), ("user_set_status", "carl")]


def test_agora_follows_up_every_member_however_many_bills_one_has(monkeypatch):
    taxes = Taxes(monkeypatch, erin="active", finn="active", hugo="suspended")
    for _ in range(300):
        taxes.bill(1, surcharged=False)
        taxes.bill(1, status="pending")
    late = [taxes.bill(1, "erin", surcharged=False), taxes.bill(1, "finn", status="pending"), taxes.bill(1, "hugo")]
    done = taxes.collect()
    assert {("invoice_surcharge", late[0]), ("invoice_refresh", late[1]), ("invoice_refresh", late[2])} < set(done)
    assert len(done) == 39 + 39 + 1  # what it bills and asks about in a run stays under twice 20 in each step


def test_agora_comes_to_each_of_the_many_bills_of_one_member(monkeypatch):
    taxes = Taxes(monkeypatch, gina="suspended", hugo="suspended")
    bills = {taxes.bill(1, user) for user in ["gina"] * 100 + ["hugo"] * 30}
    asked = [taxes.collect(hour) for hour in range(50)]
    assert {what for run in asked for _, what in run} == bills and {len(run) for run in asked} == {39}


def test_agora_reads_no_more_of_one_members_bills_than_it_looks_for(monkeypatch):
    taxes, pages = Taxes(monkeypatch, carl="suspended"), []
    for _ in range(60):
        taxes.bill(400)
    monkeypatch.setitem(READS, "invoice_due_list", lambda **asked: pages.append(asked) or taxes.due(**asked))
    paid = {"invoice": "INV-99", "payer": "User:carl", "reason": "membership"}
    assert run("agora", "on_invoice_paid", paid, memory=taxes.memory)[0] == {"still": "in debt"} and len(pages) == 1


def test_agora_gives_the_rights_back_only_for_a_debt_that_is_paid(monkeypatch):
    paid = {"invoice": "INV-9", "payer": "User:carl", "reason": "membership"}
    taxes = Taxes(monkeypatch, carl="suspended")
    back = ["user_set_status", {"user": "carl", "status": "active"}]
    assert run("agora", "on_invoice_paid", paid)[1][0] == back
    assert run("agora", "on_invoice_paid", {**paid, "payer": "Organization:x"})[1] == []
    taxes.bill(-1, status="pending", reason="surcharge:INV-9")  # not due yet
    taxes.bill(400, billed=0)  # somebody else's
    assert run("agora", "on_invoice_paid", paid, memory=taxes.memory)[1][0] == back
    for status in ("pending", "overdue"):  # late, whether or not the realm has called it so
        taxes.rows[0].update(status=status, due_at=NOW - DAY)
        assert run("agora", "on_invoice_paid", paid, memory=taxes.memory)[0] == {"still": "in debt"}
    taxes.rows.clear()
    monkeypatch.setitem(READS, "member_standing", {"status": "suspended", "reason": ""})  # by a vote or a judge
    assert run("agora", "on_invoice_paid", paid)[1] == []


def test_agora_suspends_for_what_it_billed_itself_and_for_no_more_than_that(monkeypatch):
    taxes = Taxes(monkeypatch, dora="suspended", erin="active", finn="active", gina="active")
    taxes.bill(400, "dora", billed=0)
    taxes.bill(400, "erin", billed=0)
    taxes.bill(400, "finn", billed=999)
    fee = taxes.bill(31, "gina")
    taxes.memory["debts"] = {"asked": {"User:erin": ["INV-2"], "User:finn": ["INV-3"]}}  # what 2.0.0 left
    assert taxes.collect() == [("user_set_status", "dora"), ("invoice_refresh", fee), ("invoice_refresh", "INV-1")]
    assert "asked" not in taxes.memory["debts"]
    taxes.standing["dora"] = "active"
    assert taxes.collect() == [("user_set_status", "gina")]


def test_agora_remembers_its_surcharge_only_on_what_it_billed(monkeypatch):
    taxes = Taxes(monkeypatch)
    for billed in (0, 1000):
        taxes.bill(1, surcharged=False, billed=billed)
    effects = run("agora", "collect_taxes", memory=taxes.memory, status="beta")[1]
    assert ops(effects)[:3] == ["invoice_surcharge", "invoice_surcharge", "codex_remember"]
    assert effects[2][1]["memory"]["billed"] == [[2, 2, 1000], ["$eff:1:surcharge", "$eff:1:surcharge", 50]]
    assert [("suspended" in a["body"]) for op, a in effects if op == "notification_send"] == [False, True]


def test_what_agora_billed_is_kept_in_runs_that_fit_its_memory(monkeypatch):
    who, taxes = "x" * 63, Taxes(monkeypatch, bob="active")

    def billed(rows, hook="on_user_register", args={"user": "bob"}):
        effects = run("agora", hook, args, memory={"billed": rows}, status="beta")[1]
        return [a["memory"] for op, a in effects if op == "codex_remember"][0]

    new = ["$eff:0:invoice", "$eff:0:invoice", 100_000_000]
    assert billed([["INV-1", "INV-100", 5], ["INV-101", "INV-101", 5], [102, 102, 6], ["$eff:0:invoice", "INV-9", 5]]) == [
        [1, 101, 5], [102, 102, 6], new]
    paid = {"invoice": "INV-102", "payer": "User:bob", "reason": "registration"}
    assert billed([[1, 101, 5], [102, 102, 6]], "on_invoice_paid", paid) == [[1, 101, 5]]
    single = [[n, n, 10**18] for n in range(1_000_000, 1_002_000, 2)]
    kept = billed([[1, 5000, 10**18], *single])
    assert kept[0] == [1, 5000, 10**18] and kept[-2:] == [single[-1], new] and len(kept) > 150

    for n in range(19):  # the most a run asks about and surcharges, each of another member
        taxes.bill(31, who + str(n), surcharged=False)
        taxes.standing[who + str(n)] = "active"
    taxes.memory = {**run("agora", "init", status="setup")[1][-1][1]["memory"], "billed": taxes.memory["billed"] + single}
    taxes.answers = False
    taxes.collect()
    assert len(taxes.memory["debts"]["answered"]) == 19 and len(json.dumps(taxes.memory)) < 13_000  # of 16,000, for 20 more


def test_agora_refuses_an_office_only_to_who_is_suspended_for_a_debt():
    asked = {"user": "carl", "position": "economy.treasurer", "status": "suspended", "reason": "debt"}
    assert "until they are paid" in run("agora", "check_appointment", asked)[0]["refuse"]
    assert run("agora", "check_appointment", {**asked, "reason": ""})[0] == {}


def seats_change(department, before, seats, policy):
    """The policy after a vote gives ``department`` that many ``seats``."""
    asked = {"department": department, "before": before, "seats": seats, "policy": policy}
    effects = run("agora", "on_seats_change", asked)[1]
    return effects[0][1] if effects else policy


def test_agora_majorities_grow_with_the_seats_unless_the_department_voted_its_own():
    asked = {"m": 4, "n": 6, "quorum": 5, "veto": ["x"]}
    assert seats_change("Parliament", 6, 11, asked) == {"department": "Parliament", "quorum": 5, "veto": ["x"], "m": 6, "n": 11}
    assert seats_change("Justice", 3, 5, {"m": 3, "n": 3})["m"] == 5
    for own in ({"m": 5, "n": 6}, {"m": 2, "n": 3}, {"m": 4, "n": 6, "threshold_of": "cast"}):
        assert seats_change("Parliament", 6, 11, own) == own
    assert seats_change("Parks", 6, 11, asked) == asked


def test_agora_seats_taken_away_do_not_lower_the_majority():
    """Else four of six could take seats away, vote by vote, until one person decided for Parliament."""
    policy = {"m": 4, "n": 6}
    for before, seats in ((6, 4), (4, 3), (3, 2), (2, 1), (1, 3), (3, 6)):
        policy = seats_change("Parliament", before, seats, policy)
        assert policy == {"m": 4, "n": 6}
    assert seats_change("Parliament", 6, 9, policy)["m"] == 5  # it goes on from there
    assert seats_change("Justice", 3, 1, {"m": 3, "n": 3}) == {"m": 3, "n": 3}


RULES = {"voting_window": 604800, "voting_quorum": 20_000_000, "voting_threshold": 50_000_000}


def test_agora_sets_its_voting_rules_and_leaves_those_the_realm_voted():
    def set_by(status="setup", **kw):
        effects = run("agora", "init", status=status, **kw)[1]
        after = [a["action"]["args"] for op, a in effects if op == "proposal_create"]
        now = [a for op, a in effects if op == "governance_update"]
        assert not (now if status != "setup" else after)  # after the launch only a vote changes them
        return now + after

    assert set_by() == set_by(status="alpha")
    assert set_by() == [{"voting_quorum": 20_000_000, "voting_threshold": 50_000_000}]
    assert set_by(voting={"voting_window": 180, "voting_quorum": 30_000_000}) == [{"voting_threshold": 50_000_000}]
    older = {"voting": {**RULES, "voting_quorum": 10_000_000}}  # what the version before set
    assert set_by(memory=older, voting=older["voting"]) == [{"voting_quorum": 20_000_000}]
    assert set_by(memory=older, voting={**RULES, "voting_quorum": 15_000_000}) == []
    assert set_by(memory={"voting": RULES}, voting=RULES) == []


def existing(monkeypatch, change=lambda positions: None, policy=None, lacking=()):
    """A realm with Agora's departments as this version makes them, but for ``change`` to Economy's seats, its ``policy``
    and the permissions its seats are ``lacking``."""
    space = hooks("agora")
    made = {d["name"]: d for d in space["DEPARTMENTS"]}

    def department(department):
        if department == "Administration":
            return READS_AT_START["department_get"]
        d = made[department]
        rows = [{"id": space["key"](d["name"], p["title"]), "title": p["title"], "headcount": p["headcount"],
                 "salary": p["salary"] * 100_000_000, "status": "open", "filled": 1,
                 "profile": space["key"](d["name"], p["title"])} for p in d["positions"]]
        rule = space["policy"](d)
        if department == "Economy":
            change(rows)
            rule = policy or rule
        return {"department": {"policy": rule}, "positions": rows}

    def profile(profile):
        if profile == "member":
            return READS_AT_START["profile_get"]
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


def test_a_new_agora_gives_and_takes_the_permissions_it_changes_and_no_other(monkeypatch):
    now = next(d for d in hooks("agora")["DEPARTMENTS"] if d["name"] == "Economy")["permissions"]
    same = economy()
    before = economy(permissions=[p for p in now if p != "tax.assess"] + ["old.power"])
    # The realm took land.assess away from Economy by a vote of its own: it stays away.
    existing(monkeypatch, lacking=("tax.assess", "land.assess"))
    assert updated(same) == []
    effects = updated(before)
    assert [(op, a["profile"]) for op, a in effects] == [("profile_edit", "economy.treasurer"),
                                                         ("profile_edit", "economy.tax_officer")]
    assert set(effects[0][1]["allowed_to"]) == set(now) - {"land.assess"}
    assert set(updated({})[0][1]["allowed_to"]) == set(now)  # older than the memory: it gets all it lacks
    existing(monkeypatch, lambda rows: rows[1].update(profile="realm.auditor"), lacking=("tax.assess",))
    assert [a["profile"] for _, a in updated(before)] == ["economy.treasurer"]  # the realm gave the other seat its own


FOUR_OFFICERS = [["position_edit", {"position": "economy.tax_officer", "headcount": 4}],
                 ["department_set_policy", {"department": "Economy", "quorum": 0, "veto": [], "m": 3, "n": 5}]]


@pytest.mark.parametrize("before, now, filled, rule, changes", [
    (2, 2, 1, {"m": 2, "n": 3}, FOUR_OFFICERS),
    (2, 3, 1, {"m": 3, "n": 4}, []),  # the realm voted three
    (6, 6, 4, {"m": 4, "n": 7}, FOUR_OFFICERS),
    (6, 6, 5, {"m": 4, "n": 7}, []),  # nobody loses an office by it
])
def test_a_new_agora_changes_the_seats_that_the_realm_did_not(monkeypatch, before, now, filled, rule, changes):
    seats = economy()["departments"]["Economy"]["seats"]
    was = economy(seats={**seats, "tax_officer": {**seats["tax_officer"], "headcount": before}})
    existing(monkeypatch, lambda rows: rows[1].update(headcount=now, filled=filled), rule)
    assert updated(was) == changes


def test_a_new_agora_closes_the_seats_it_dropped_and_creates_those_it_adds(monkeypatch):
    now = economy()["departments"]["Economy"]
    gone = economy(seats={**now["seats"], "clerk": {"headcount": 1, "salary": 1}})
    existing(monkeypatch, lambda rows: rows.append({**rows[0], "id": "economy.clerk", "headcount": 1, "filled": 0}),
             {"m": 4, "n": 6})
    assert ops(updated(gone)) == ["position_close", "department_set_policy"]
    existing(monkeypatch, lambda rows: rows.pop(), {"m": 2, "n": 2})
    profile, position, rule = updated(economy(seats={"treasurer": now["seats"]["treasurer"]}))
    assert profile == ["profile_create", {"profile": "economy.tax_officer", "allowed_to": now["permissions"]}]
    assert position == ["position_create", {"department": "Economy", "position": "economy.tax_officer", "title": "tax_officer",
                                            "profile": "economy.tax_officer", **now["seats"]["tax_officer"]}]
    assert rule == FOUR_OFFICERS[1]


def version_1(monkeypatch, justice=None, registry=None):
    """What a realm on Agora 1.0.0 has of the departments version 2 looks at, each with the rule it left: none, but in Economy."""
    seats = {"Congress": [("speaker", 1), ("congress_member", 5)], "Civil Registry": [("registrar", 2), ("clerk", 5)],
             "Justice": [("judge", 2), ("court_clerk", 3)], "Economy": [("treasurer", 1), ("tax_officer", 4)], "Parks": [("gardener", 3)]}
    rules = {"Economy": {"m": 2, "n": 3}, "Justice": justice, "Civil Registry": registry}

    def department(department):
        rows = [{"id": f"{department.lower()}.{t}", "title": t, "headcount": n, "salary": 1, "status": "open", "filled": 0,
                 "profile": f"{department.lower()}.{t}"} for t, n in seats.get(department, [])]
        return {"department": {"policy": rules.get(department) or {"m": 1, "n": 1, "quorum": 0, "veto": []}}, "positions": rows}

    monkeypatch.setitem(READS, "department_list", {"departments": [{"id": n} for n in ["Administration", *seats]], "next": None})
    monkeypatch.setitem(READS, "department_get", department)
    monkeypatch.setitem(READS, "profile_get", {"allowed_to": []})


def rules_set(memory=None):
    effects = run("agora", "init", name="Porto", memory=memory)[1]
    new = {"Administration", "Parliament", "Government"}
    return {a["department"]: (a["m"], a["n"]) for op, a in effects if op == "department_set_policy" and a["department"] not in new}


def test_nobody_decides_alone_in_a_department_of_version_1_after_the_upgrade(monkeypatch):
    version_1(monkeypatch)
    assert rules_set() == {"Congress": (4, 6), "Civil Registry": (4, 7), "Justice": (5, 5)}  # Parks is the realm's own
    version_1(monkeypatch, justice={"m": 2, "n": 5}, registry={"m": 1, "n": 1, "quorum": 50_000_000})
    assert rules_set() == {"Congress": (4, 6)}  # what the realm voted stays
    left = {"Economy": {"permissions": [], "seats": {}, "unanimous": False}}
    assert rules_set(memory={"departments": left}) == {}  # a later upgrade: Congress voted 1 of 1 since


@pytest.mark.parametrize("before, after, billed", [
    (3, 1, ["2026-10", "2027-01", "2027-02"]), (6, 1, ["2026-07", "2027-01", "2027-02"]),
    (12, 1, ["2026", "2027-01", "2027-02"]), (1, 3, ["2026-10", "2027-01"]), (1, 12, ["2026-10", "2027"]),
    (3, 3, ["2026-10", "2027-01"]), (3, 5, ["2026-10", "2027-01"]),
    (4, 3, ["2026-09", "2027-01"]), (2, 5, ["2026-09", "2026-11", "2027-01"]), (5, 2, ["2026-06", "2026-11", "2027-01"]), (1, 1, ["2026-10", "2026-11", "2026-12", "2027-01", "2027-02"])])
def test_syntropia_bills_no_month_twice_when_the_city_changes_the_tax_period(before, after, billed):
    config, hook = manifest("syntropia"), hooks("syntropia")["bill_taxes"]
    memory, seen = {"taxes": {"voted": True}}, []
    for months, today in ((before, "2026-10-05"), (after, "2026-10-20"), (after, "2026-11-05"), (after, "2026-12-05"),
                          (after, "2027-01-05"), (after, "2027-02-05")):
        out = hook({}, {"config": {**config, "taxes": {**config["taxes"], "period_months": months}}, "memory": memory,
                        "realm": {"status": "beta"}, "today": today, "now": 0})
        for op, args in out["effects"]:
            if op == "tax_assess":
                seen.append(args["period"])
            else:  # the realm answers that the page was the last one
                memory = {"taxes": {**args["memory"], "next": "", "count": "4"}}
    assert seen == billed


def test_syntropia_sends_a_citizen_to_their_quarter():
    quarters = [{"id": "north", "population": 5}, {"id": "south", "population": 2}]
    assert run("syntropia", "assign_quarter", {"user": "bob", "quarters": quarters})[0] == {"quarter": "south"}
    assert run("syntropia", "assign_quarter", {"user": "bob", "quarters": quarters, "preferred": "north"})[0] == {
        "quarter": "north"}


@pytest.mark.parametrize("preferred, why", [("west", "ValueError: quarter 'west' is not among the active quarters"),
                                            ("north", "ValueError: quarter 'north' is full (5/5)")])
def test_syntropia_refuses_a_quarter_that_is_full_or_not_there(preferred, why):
    asked = {"user": "bob", "quarters": [{"id": "north", "population": 5}], "preferred": preferred}
    out = hooks("syntropia")["assign_quarter"](asked, {"config": {"quarter": {"max_population": 5}}})
    assert out == {"ok": False, "error": why}


# Who decides in each codex, as its manifest and its hooks declare it.
CODICES = ("agora", "dominion", "syntropia")
# Permissions whose calls the realm does not put to a department's vote, so that one seat would act alone: an invite
# without a seat, and handing out profiles and roles.
ALONE = {"invite.manage", "permission.grant", "role.assign", "role.revoke"}


def departments(codex):
    """Those of the manifest's seed and those its hooks create."""
    space = hooks(codex)
    return manifest(codex)["seed"]["departments"] + [{**d, "policy": space["policy"](d)} for d in space["DEPARTMENTS"]]


def headcount(department):
    return sum(p["headcount"] for p in department.get("positions", []))


@pytest.mark.parametrize("codex", CODICES)
def test_the_root_decides_by_a_vote_of_the_whole_realm(codex):
    """Not one person's, even if a vote later takes its quorum away: the realm reads 1 of 1 with no quorum as direct."""
    (root,) = [d for d in departments(codex) if d["name"] == "Administration"]
    assert set(root) == {"name", "policy"}  # the realm makes its root department; the seed only sets its policy
    policy = root["policy"]
    assert 2 <= policy["m"] <= policy["n"] and policy["threshold_of"] == "cast"
    assert policy["quorum"] == manifest(codex)["governance"]["quorum_percent"] * 1_000_000


@pytest.mark.parametrize("codex", CODICES)
def test_a_department_decides_by_more_than_one_of_its_seats_or_not_at_all(codex):
    """One that decides nothing asks for more votes than it has seats: the department above it decides."""
    for d in departments(codex)[1:]:
        m, n = d["policy"]["m"], d["policy"]["n"]
        assert 2 <= m <= n == headcount(d) if d.get("decides", True) else m == n == headcount(d) + 1, d["name"]


@pytest.mark.parametrize("codex", CODICES)
def test_no_seat_holds_a_permission_its_department_cannot_put_to_a_vote(codex):
    for d in departments(codex):
        held = ALONE & set(d.get("permissions", []))
        # In Syntropia and Dominion an invitation gives no role: in the one, who joins does not vote before they pay the
        # deposit, and in the other never.
        invites = (codex, d["name"]) in (("syntropia", "Registry"), ("dominion", "Government"))
        assert held == ({"invite.manage"} if invites else set()), d["name"]


@pytest.mark.parametrize("codex", CODICES)
def test_the_voting_rules_lie_within_the_ranges_the_codex_advises(codex):
    m = manifest(codex)
    ranges = {p["path"].removeprefix("governance."): p for p in m.get("parameters", [])
              if p["path"].startswith("governance.")}
    for key, value in m["governance"].items():
        advised = ranges.get(key, {})
        assert advised.get("min", value) <= value <= advised.get("max", value), key
    assert 0.5 <= m["governance"]["approval_threshold"] < 1  # the realm refuses 1: no yes votes can exceed it


@pytest.mark.parametrize("codex", CODICES)
def test_init_seeds_each_department_with_its_policy(codex):
    _, effects = run(codex, "init", status="setup")
    seeded = {a["department"]: {k: v for k, v in a.items() if k != "department"}
              for op, a in effects if op == "department_set_policy"}
    assert seeded == {d["name"]: d["policy"] for d in departments(codex) if d["name"] != "Administration"}
