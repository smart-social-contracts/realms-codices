"""A realm with a codex of one file, on the realm's own code in process: from its setup to beta."""

import json
import pathlib

import kit
from api import codex as codices
from api import setup
from core import op, sandbox
from ggg import Department, Invoice, Member, Proposal, Realm, Token, User, UserProfile
from kit import later, ok, rows
from test_treasury import balance_reply, ledger_ok

CODICES = pathlib.Path(__file__).resolve().parents[2] / "codices"
DAY, UNIT, FOUNDER = 86400, 10**8, "frank"
BUILT = {path.read_text(): str(path) for path in CODICES.glob("*/backend/hooks.py")}
# The realm compiles a codex under a name of no file: with its file's, coverage counts what these tests run.
sandbox.compile = lambda source, name, mode: compile(source, BUILT.get(source, name), mode)
fire = getattr(kit, "fire_schedules", kit.fire_timers)  # newer cores give each run a message of its own


def package(name, **manifest):
    declared = json.loads((CODICES / name / "manifest.json").read_text())
    return {"manifest": {**declared, **manifest}, "source": (CODICES / name / "backend" / "hooks.py").read_text()}


def found(name, **manifest):
    """A realm in setup whose founder, its administrator, has installed the codex ``name``."""
    setup.start()
    Realm["1"].require_marketplace_approval, Realm["1"].open_registration = False, True  # which the codex closes
    Realm["1"].accounting_currency = "REALM"
    Token["REALM"] or Token(id="REALM", ledger="realm-ledger", indexer="realm-indexer", decimals=8, fee=10)
    ok("setup_step", "ctl", step="install", network="ic", founder=FOUNDER)
    User[FOUNDER].profiles = list(User[FOUNDER].profiles) + [UserProfile["admin"]]
    ok("setup_step", FOUNDER, step="realm", name=name.title())
    out = ok("codex_install", FOUNDER, **package(name, **manifest))
    assert out["init"]["ok"] and all(e["ok"] for e in out["init"]["effects"]), out
    balance_reply(0)
    ledger_ok()


def join(name, inviter=None):
    """``name`` joins with an invitation of ``inviter``."""
    code = ok("invite_create", inviter or FOUNDER, code=("CODE" + name.upper()).ljust(20, "0"))["invite"]["code"]
    return ok("realm_join", name, code=code)


def pay(name, reason):
    """``name`` pays what they owe for ``reason``: the ledger has the money, and the realm looks for it."""
    for bill in invoices(name, reason):
        if bill.status in ("pending", "overdue"):
            balance_reply(int(bill.amount) + 10)
            assert ok("invoice_check", name, invoice=bill.id)["status"] == "paid"
    balance_reply(0)


def invoices(name, reason=None):
    return [i for i in rows(Invoice) if i.payer == f"User:{name}" and reason in (None, i.reason.partition(":")[0])]


def vote(proposal, *voters, choice="yes"):
    """``voters`` vote until it is decided, then the rest of its window passes; the status it ends with."""
    for name in voters:
        if Proposal[proposal].status == "voting":
            ok("proposal_vote", name, proposal=proposal, choice=choice)
    if Proposal[proposal].status == "voting":
        later(8 * DAY)
        kit.fire_timers()
    return Proposal[proposal].status


def propose(name, *voters, op, **args):
    """``name`` proposes that the whole realm does ``op``, and ``voters`` vote yes."""
    return vote(ok("proposal_create", name, title=op, action={"op": op, "args": args})["proposal"], *voters)


def run(hook, times=1):
    """What the realm's timer does each hour with the codex's function ``hook``."""
    for _ in range(times):
        out = op.run(codices.hook(hook))
        assert out["ok"] and all(e["ok"] for e in out["effects"]), out
    return out["result"]


def give(fund, amount):
    from ggg import Fund

    Fund[fund].balances = {**Fund[fund].balances, "REALM": amount}


def holders(department):
    return {a.user for p in Department[department].positions for a in p.appointments if a.status == "active"}


def standing(name):
    return Member[name].status, Member[name].status_reason or ""


def healthy():
    return ok("codex_status", "ctl")["healthy"]
