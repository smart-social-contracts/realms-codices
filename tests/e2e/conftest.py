"""A codex on the real realm wasm and a real token ledger, both on PocketIC: nothing here is a stand-in for the realm.

The tools that drive the wasm are realms-gos's own (tests/deployed/pic.py, scripts/token_ledger.py), read from the
checkout REALM_BACKEND points into. POCKET_IC_BIN names the PocketIC server; without it these tests are skipped.
REALMS_GOS names the release of Realms GOS whose wasm runs, such as v0.8.3; without it the checkout's is built.
"""

import gzip
import hashlib
import json
import os
import pathlib
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BACKEND = pathlib.Path(os.environ.get("REALM_BACKEND", ROOT.parent / "src" / "realm_backend")).resolve()
REALMS_GOS = BACKEND.parents[1]

FILMS = os.path.abspath(os.environ["FILMS"]) if os.environ.get("FILMS") else ""  # the folder for the films of test_browser.py; without it that file is skipped
if os.environ.get("POCKET_IC_BIN"):
    collect_ignore_glob = [] if FILMS else ["test_browser.py"]
    sys.path[:0] = [str(REALMS_GOS / "tests" / "deployed"), str(REALMS_GOS / "scripts")]
    sys.path.append(str(REALMS_GOS / "tests"))  # its fixtures, last: no name of theirs hides another
else:
    collect_ignore_glob = ["test_[!be]*.py"] if FILMS else ["test_*.py"]


UNIT = 10**8  # one token: the currency has 8 decimals
FEE = 10_000  # what the ledger takes for every transfer


def principal(name):
    from ic.principal import Principal

    return Principal.self_authenticating(hashlib.sha256(name.encode()).digest()).to_str()


def package(codex):
    """What a realm installs of ``codex``, as it is in this checkout."""
    folder = ROOT / "codices" / codex
    return {"manifest": json.loads((folder / "manifest.json").read_text(encoding="utf-8")),
            "source": (folder / "backend" / "hooks.py").read_text(encoding="utf-8")}


class Ledger:
    """ic-python-token, the ledger realms use, in the test mode that lets anyone mint."""

    def __init__(self, pic, wasm):
        from ic.candid import Types, encode
        from pic import Canister

        subaccount = Types.Opt(Types.Vec(Types.Nat8))
        self.account_type = Types.Record({"owner": Types.Principal, "subaccount": subaccount})
        self.mint_type = Types.Record({"to": self.account_type, "amount": Types.Nat})
        init = Types.Record({"name": Types.Text, "symbol": Types.Text, "decimals": Types.Nat8, "total_supply": Types.Nat,
                             "fee": Types.Nat, "test": Types.Opt(Types.Bool)})
        value = {"name": "Test", "symbol": "TEST", "decimals": 8, "total_supply": 0, "fee": FEE, "test": [True]}
        self.canister = Canister(wasm, pic=pic, arg=encode([{"type": init, "value": value}]))
        self.id = self.canister.id.to_str()

    @staticmethod
    def account(owner, subaccount=None):
        from ic.principal import Principal

        return {"owner": Principal.from_str(owner).bytes, "subaccount": [subaccount] if subaccount else []}

    def balance(self, owner, subaccount=None):
        from ic.candid import decode, encode

        arg = encode([{"type": self.account_type, "value": self.account(owner, subaccount)}])
        reply = self.canister.pic.query_call(self.canister.id, "icrc1_balance_of", arg)
        return decode(bytes(reply))[0]["value"]

    def mint(self, owner, amount, subaccount=None):
        from ic.candid import encode

        arg = encode([{"type": self.mint_type, "value": {"to": self.account(owner, subaccount), "amount": amount}}])
        before = self.balance(owner, subaccount)
        self.canister.pic.update_call(self.canister.id, "mint", arg)
        assert self.balance(owner, subaccount) == before + amount


class Realm:
    """A realm with ``codex``, launched as its founder does it, whose currency is on a ledger of its own."""

    def __init__(self, codex, realm_wasm, ledger_wasm, in_setup=lambda realm: None):
        """``codex`` is one of this checkout's, or the package of another; the founder does ``in_setup`` before the launch."""
        from pic import CONTROLLER, Canister

        self.people = {"ctl": CONTROLLER}
        self.canister = Canister(realm_wasm, installer=self.who("installer"))
        self.id = self.canister.id.to_str()
        self.ledger = Ledger(self.canister.pic, ledger_wasm)
        self.ok("setup_step", "installer", step="install", network="local", founder=self.who("founder"))
        self.ok("setup_step", "founder", step="trust_policy", require_marketplace_approval=False)
        self.ok("setup_step", "founder", step="tokens", accounting_currency="TEST", accounting_currency_decimals=8,
                token_canister_id=self.ledger.id)
        self.installed = self.ok("codex_install", "founder", **(package(codex) if isinstance(codex, str) else codex))
        in_setup(self)
        self.ok("setup_launch", "founder")

    def who(self, name):
        return self.people.setdefault(name, principal(name))

    def call(self, op, who, query=False, **args):
        return self.canister.call(op, args, sender=self.who(who), query=query)

    def ok(self, op, who, query=False, **args):
        out = self.call(op, who, query, **args)
        assert out["ok"], (op, out)
        return out

    def read(self, op, who="ctl", **args):
        return self.ok(op, who, query=True, **args)

    def stage(self):
        return self.read("realm_info")["realm"]["status"]

    def funds(self):
        """What the realm's books say each fund holds."""
        return {f: int(held.get("TEST", 0)) for f, held in self.read("treasury_view")["funds"].items()}

    def purse(self, name):
        """What ``name`` holds on the ledger."""
        return self.ledger.balance(self.who(name))

    def pay(self, name, invoice):
        """``name`` pays ``invoice``: the money arrives at the account it names, and the realm finds it there."""
        self.ledger.mint(self.id, int(invoice["amount"]), bytes.fromhex(invoice["pay_to"]["subaccount"]))
        assert self.ok("invoice_check", name, invoice=invoice["id"])["status"] == "paid"

    def invoices(self, name, reason=None):
        rows = self.read("my_invoices", name)["invoices"]
        return [i for i in rows if reason is None or i["reason"] == reason]

    def give(self, fund, amount):
        """Put ``amount`` in ``fund``, in the books and on the ledger."""
        self.ledger.mint(self.id, amount)
        printed = self.canister.shell(f"from ggg import Fund\nf = Fund[{fund!r}]\n"
                                      f"f.balances = {{**f.balances, 'TEST': f.balances.get('TEST', 0) + {amount}}}")
        assert "Traceback" not in printed, printed

    def hours(self, count):
        """Let ``count`` hours pass, one at a time: in each the realm runs the payroll, whose payments call the ledger."""
        for _ in range(count):
            self.canister.wait(3600)
            for _ in range(60):
                self.canister.pic.tick()

    def healthy(self):
        out = self.read("codex_status")
        assert out["healthy"], out.get("problem")
        return True

    def vote(self, decides, voters, op, **args):
        """The first of ``voters`` calls ``op``, which the department ``decides`` puts to a vote, and they vote until it is decided; ``""`` is the whole realm."""
        proposal = self.ok(op, voters[0], **args)["proposal"]
        for name in voters:
            if self.read("proposal_get", proposal=proposal)["proposal"]["status"] != "voting":
                break
            self.ok("proposal_vote", name, proposal=proposal, choice="yes")
        out = self.read("proposal_get", proposal=proposal)["proposal"]
        assert out["status"] == "executed" and decides in ("", out["department"]), str(out["result"])
        return out


@pytest.fixture(scope="session")
def realm_wasm(tmp_path_factory):
    path = tmp_path_factory.mktemp("realm") / "realm_backend.wasm"
    if release := os.environ.get("REALMS_GOS"):
        from realms.cli.commands.local import fetch_release  # it checks the release's checksums

        path.write_bytes(gzip.decompress(fetch_release(release)["realm_backend"].read_bytes()))
        return path
    from pack_realm_backend import pack

    return shutil.copy(pack(), path)


@pytest.fixture(scope="session")
def ledger_wasm():
    import token_ledger

    path = REALMS_GOS / token_ledger.LEDGER_WASM
    token_ledger.fetch_ledger_wasm(path)  # downloads it once, and checks its sha256
    return path


@pytest.fixture(scope="session")
def new_realm(realm_wasm, ledger_wasm):
    return lambda codex, *in_setup: Realm(codex, realm_wasm, ledger_wasm, *in_setup)
