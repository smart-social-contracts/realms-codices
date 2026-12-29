"""Spain with Agora as its own layer and the EU's legislation above it, on the real wasm and a real ledger: Parliament
brings in the EU's law and changes the numbers it may change, and in beta the members are billed and the officers paid.

The tests are one story, in order. tests/realm runs the same chapters in process.
"""

import json

import pytest
from conftest import FEE, ROOT, UNIT, Ledger, principal

TREE = ROOT / "legislation"
EU, SPAIN = "eu", "eu/es"
RECORD = "https://legislation.example.test/eu/record.json"
AGORA = {f"{SPAIN}/{p.stem}": p.read_bytes() for p in sorted((TREE / "agora").glob("*.py"))}
PARLIAMENT = ["sara", "rosa", "raul", "rita"]  # four of the six seats: enough to decide
CITIZENS = [*PARLIAMENT, "carl", "tina", "nora"]  # nora holds no office; the founder is an administrator, who is not billed
DAY = 86400


class Spain:
    """The realm, and what its people do in it."""

    def __init__(self, wasm, ledger_wasm):
        from network import Network
        from pic import CONTROLLER
        from test_installs import Site

        self.net = Network(wasm, {"installer": principal("installer"), "founder": principal("founder"), "ctl": CONTROLLER,
                                  **{name: principal(name) for name in CITIZENS}})
        self.site = Site(self.net.web)
        self.realm = realm = self.net.realm("Spain", launch=False)
        self.ledger = Ledger(self.net.pic, ledger_wasm)
        realm.ok("setup_step", "founder", step="tokens", accounting_currency="TEST", accounting_currency_decimals=8,
                 token_canister_id=self.ledger.id)
        self.installs(AGORA, lambda args: realm.ok("codex_install", "founder", **args))
        realm.ok("department_set_policy", "founder", department="Administration", m=2, n=2)  # the launch asks for it
        # Refused from Realms GOS 0.9.0 on, where the founder is one already.
        realm.call("role_assign", {"user": self.net.people["founder"], "profile": "admin"}, sender=CONTROLLER)
        realm.ok("setup_launch", "founder")
        realm.ok("invite_create", "ctl", max_uses=20, code="CENSUS")
        for name in CITIZENS:
            realm.ok("realm_join", name, code="CENSUS")

    def status(self):
        return self.realm.ok("codex_status", "founder", query=True)

    def installs(self, chapters, ask, **change):
        """``ask`` for the install of a change list of ``chapters``, run to its end: the job's error, "" when done."""
        from test_installs import active_id, settled

        ask(self.site.change_list(chapters, realm=SPAIN, replaces=active_id(self.realm), **change))
        job = settled(self.net, self.realm)
        self.net.wait(1)  # the hooks and schedules start in the message after the switch
        assert self.status()["failures"] == {}, self.status()["failures"]
        return job["error"]

    def vote(self, voters, op, **args):
        """``voters`` vote for ``op``: a department's vote when ``args`` name it, else one of the whole realm."""
        realm = self.realm
        if "department" in args:
            proposal = realm.ok(op, voters[0], **args)["proposal"]
        else:
            proposal = realm.ok("proposal_create", voters[0], title=op, action={"op": op, "args": args})["proposal"]
        for name in voters:
            if realm.proposal(proposal)["status"] == "voting":
                realm.ok("proposal_vote", name, proposal=proposal, choice="yes")
        out = realm.proposal(proposal)
        assert out["status"] == "executed", out
        return out

    def parliament(self, op, **args):
        return self.vote(PARLIAMENT, op, department="Parliament", **args)

    def everyone(self, op, **args):
        return self.vote([*CITIZENS, "founder"], op, **args)

    def hours(self, count):
        for _ in range(count):
            self.net.wait(3600, rounds=40)
        assert self.status()["failures"] == {}, self.status()["failures"]

    def invoices(self, name, reason):
        return [i for i in self.realm.ok("my_invoices", name, query=True)["invoices"] if i["reason"] == reason]

    def policy(self, department):
        policy = self.realm.ok("department_get", "ctl", query=True, department=department)["department"]["policy"]
        return policy["m"], policy["n"]


@pytest.fixture(scope="module")
def spain(realm_wasm, ledger_wasm):
    return Spain(realm_wasm, ledger_wasm)


def test_spain_launches_with_agoras_institutions(spain):
    assert [spain.policy(d) for d in ("Parliament", "Government", "Economy", "Justice")] == [(4, 6), (3, 5), (3, 5), (3, 3)]
    spain.everyone("appoint", user=spain.net.people["sara"], position="parliament.speaker")
    for name in PARLIAMENT[1:]:
        spain.everyone("appoint", user=spain.net.people[name], position="parliament.representative")
    spain.everyone("appoint", user=spain.net.people["tina"], position="economy.treasurer")
    asked = spain.realm.ok("governance_update", "sara", voting_window=3600)["proposal"]
    assert spain.realm.proposal(asked)["status"] == "voting"  # nobody decides alone for the realm


def test_parliament_brings_in_the_eus_legislation_above_its_own(spain):
    from test_installs import sha

    release = json.loads((TREE / EU / "releases.json").read_text())[-1]
    body = (TREE / EU / "data_protection.py").read_bytes()
    assert release["chapters"] == {"data_protection": "sha256:" + sha(body)}
    record = json.dumps({"source": EU, "releases": [{**release, "source": EU, "published": 1, "effective_from": 1}]}).encode()
    spain.net.web.serve(RECORD, record)
    spain.everyone("sync_source_add", source={"Record": {"url": RECORD, "checksum": "sha256:" + sha(record)}}, name="EU")
    own = (TREE / SPAIN / "data_protection.py").read_bytes()
    assert spain.installs({f"{EU}/data_protection": body}, lambda a: spain.parliament("codex_install", **a),
                          release={"source": EU, "version": release["version"]}) == ""
    assert spain.installs({f"{SPAIN}/data_protection": own}, lambda a: spain.everyone("codex_install", **a)) == ""
    codex = spain.status()["codex"]
    assert codex["layers"] == [EU, SPAIN]
    assert codex["layer_paths"]["data_protection"] == [EU, SPAIN] and codex["layer_paths"]["organization"] == [SPAIN]
    rules = spain.realm.ok("codex_update_rules", "ctl", query=True)
    decides = {f["file"]: f["decided_by"] for f in rules["files"]}
    assert (decides["finances"], decides["eu/data_protection"], decides["organization"]) == (
        "by_parliament", "from_above", "by_everyone")


def test_parliament_changes_its_numbers_and_not_the_institutions(spain):
    def edited(chapter, old, new):
        text = AGORA[f"{SPAIN}/{chapter}"].decode()
        assert text.count(old) == 1
        return {f"{SPAIN}/{chapter}": text.replace(old, new).encode()}

    def parliament(args):
        spain.parliament("codex_install", **args)

    assert spain.installs(edited("finances", 'pct("5")', 'pct("8")'), parliament) == ""
    assert "whole realm" in spain.installs(edited("organization", "voting_days = 7", "voting_days = 1"), parliament)
    more = edited("organization", '"headcount": 5, "salary": 4000', '"headcount": 7, "salary": 4000')
    assert spain.installs(more, lambda a: spain.everyone("codex_install", **a)) == ""
    assert spain.policy("Parliament") == (5, 8)


def test_in_beta_the_members_are_billed_each_month_and_the_officers_paid(spain):
    for fund in ("DEPT-PARLIAMENT", "DEPT-ECONOMY"):
        spain.ledger.mint(spain.realm.cid, 100_000 * UNIT)
        printed = spain.realm.shell(f"from ggg import Fund\nFund[{fund!r}].balances = {{'TEST': {100_000 * UNIT}}}")
        assert "Traceback" not in printed, printed
    spain.net.wait(32 * DAY)
    more = [*PARLIAMENT, "carl"]
    spain.everyone("appoint", user=spain.net.people["carl"], position="parliament.representative")
    spain.vote(more, "realm_stage_set", stage="beta", department="Parliament")
    spain.hours(2)
    assert [len(spain.invoices(n, "membership")) for n in CITIZENS] == [1] * len(CITIZENS)
    purse = {n: spain.ledger.balance(spain.net.people[n]) for n in CITIZENS}
    assert purse == {"nora": 0, "sara": 5000 * UNIT, "rosa": 4000 * UNIT, "raul": 4000 * UNIT, "rita": 4000 * UNIT,
                     "carl": 4000 * UNIT, "tina": 4500 * UNIT}
    spain.net.wait(31 * DAY)
    spain.hours(2)
    assert [len(spain.invoices(n, "membership")) for n in CITIZENS] == [2] * len(CITIZENS)
    assert spain.invoices("founder", "membership") == [] and spain.ledger.balance(spain.net.people["founder"]) == 0
    assert FEE > 0 and spain.ledger.balance(spain.net.people["rosa"]) > 7000 * UNIT


def test_who_does_not_pay_loses_the_vote_until_they_pay(spain):
    spain.net.wait(31 * DAY)
    spain.hours(3)
    member = "from ggg import Member\nprint(Member[%r].status)" % spain.net.people["nora"]
    assert spain.realm.shell(member).strip() == "suspended"
    for _ in range(3):
        for i in spain.realm.ok("my_invoices", "nora", query=True)["invoices"]:
            if i["status"] in ("pending", "overdue"):
                spain.ledger.mint(spain.realm.cid, int(i["amount"]), bytes.fromhex(i["pay_to"]["subaccount"]))
                spain.realm.ok("invoice_check", "nora", invoice=i["id"])
    spain.net.wait(1)  # the rights come back with the payment, not with the next run
    assert spain.realm.shell(member).strip() == "active"


def test_it_all_goes_on_after_an_upgrade_of_the_realm(spain):
    spain.net.wait(700)
    spain.realm.upgrade()
    before = spain.ledger.balance(spain.net.people["rosa"])
    spain.net.wait(31 * DAY)
    spain.hours(3)
    assert spain.ledger.balance(spain.net.people["rosa"]) > before
    assert spain.status()["codex"]["layers"] == [EU, SPAIN]
