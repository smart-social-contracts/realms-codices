"""What each codex must do on a release of Realms GOS, whoever decides in it: a court case, a licence, the stages up to
production with more citizens than the codex bills at once, late payers, and an upgrade of the realm and of the codex.

The tests of a codex are one story, in order. The other files have what only one codex does.
"""

import json
import subprocess
import time

import pytest
from conftest import FEE, ROOT, UNIT, package

DAY = 86400
CROWD = [f"citizen {i}" for i in range(192)]  # 201 with the others: the codex bills 100 at once
MEMBERS = ["ana", "ben", "sara", "rosa", "raul", "rita", "paula", "julia"]
# Who decides ("" is the whole realm), and the seats the founder fills in setup. The judge first: a department with
# enough members decides on the seats under it from then on.
CODICES = {
    "agora": ("Parliament", {"julia": "justice.judge", "paula": "government.prime_minister", "sara": "parliament.speaker",
                             **dict.fromkeys(["rosa", "raul", "rita"], "parliament.representative")}),
    "dominion": ("Government", {"julia": "justice.judge", "sara": "government.head_of_government",
                                **dict.fromkeys(["rosa", "paula"], "government.minister")}),
    "syntropia": ("", {"julia": "justice.judge", "paula": "registry.registrar"}),
}


def old_release(codex):
    """The package of ``codex`` in v0.1.0, the release before Dominion and Syntropia became what they are."""
    def git(*args):
        return subprocess.run(["git", "-C", ROOT, *args], check=True, capture_output=True, text=True).stdout

    return {"manifest": json.loads(git("show", f"v0.1.0:codices/{codex}/manifest.json")),
            "source": git("show", f"v0.1.0:codices/{codex}/backend/hooks.py")}


def join(realm):
    """In setup the founder, an administrator as on gos.earth, invites the members."""
    realm.call("role_assign", "ctl", user=realm.who("founder"), profile="admin")
    code = realm.ok("invite_create", "founder", max_uses=len(MEMBERS))["invite"]["code"]
    for name in MEMBERS:
        realm.ok("realm_join", name, code=code)
        for bill in realm.invoices(name):  # Syntropia's deposit
            realm.pay(name, bill)


def settle(realm, seats):
    """The members join and take their seats, the judge's in a court too."""
    join(realm)
    for name, seat in seats.items():
        realm.ok("appoint", "founder", position=seat, user=realm.who(name))
    realm.court = next(c["id"] for c in realm.read("court_list")["courts"] if c["level"] == "first_instance")
    realm.judge = realm.ok("judge_appoint", "founder", court=realm.court, user=realm.who("julia"))["judge"]


def everybody(realm, op, *more, **args):
    """The members, and ``more``, vote that the whole realm does ``op``: at once when nobody is left, or a week later."""
    asked = realm.ok("proposal_create", "ana", title=op, action={"op": op, "args": args})["proposal"]
    status = lambda: realm.read("proposal_get", proposal=asked)["proposal"]["status"]  # noqa: E731
    for name in [*MEMBERS, "founder", *more]:
        if status() == "voting":
            realm.ok("proposal_vote", name, proposal=asked, choice="yes")
    if status() == "voting":
        realm.canister.wait(7 * DAY)
        realm.hours(1)
    assert status() == "executed", realm.read("proposal_get", proposal=asked)["proposal"]


def govern(realm, op, *more, **args):
    """Who decides in this codex votes for ``op``."""
    decides, seats = CODICES[realm.codex]
    if not decides:
        return everybody(realm, op, *more, **args)
    voters = [name for name, seat in seats.items() if seat.startswith(decides.lower())]
    return realm.vote(decides, voters, op, department=decides, **args)


def billed(realm):
    """How many monthly fees each citizen has been sent."""
    printed = realm.canister.shell("import json\nfrom ggg import Invoice\nfound = {}\nfor i in Invoice.instances():\n"
                                   "    if i.reason == 'membership':\n        found[i.payer] = found.get(i.payer, 0) + 1\n"
                                   "print(json.dumps(found))")
    return {payer.removeprefix("User:"): count for payer, count in json.loads(printed).items()}


def month(realm):
    year, number, *_ = time.gmtime(realm.canister.now())
    return 12 * year + number


def rights(realm, name):
    return realm.read("member_standing", user=realm.who(name))["status"]


@pytest.fixture(scope="module", params=CODICES)
def realm(request, new_realm):
    out = new_realm(request.param, lambda realm: settle(realm, CODICES[request.param][1]))
    out.codex = request.param
    out.canister.wait(60)  # who joins in the second of a proposal does not vote on it
    return out


def test_it_launches_with_everybody_in_their_seat(realm):
    assert realm.stage() == "alpha" and realm.healthy() and realm.installed["init"]["ok"]
    seated = [p["filled"] for d in realm.read("department_list")["departments"]
              for p in realm.read("department_get", department=d["id"])["positions"]]
    assert sum(map(int, seated)) == len(CODICES[realm.codex][1])
    assert not realm.call("realm_join", "stranger")["ok"]  # without an invitation
    courts = {c["level"]: c for c in realm.read("court_list")["courts"]}
    assert [courts[level]["parent"] for level in ("first_instance", "appellate")] == [courts["appellate"]["id"], courts["supreme"]["id"]]


def test_a_judge_takes_a_case_from_the_dispute_to_the_fine(realm):
    dispute = realm.ok("dispute_file", "ana", respondent=realm.who("ben"), title="The fence")["dispute"]
    for name in ("sara", "paula"):  # not even who governs
        assert "needs dispute.accept" in realm.call("dispute_accept", name, dispute=dispute, court=realm.court)["error"]
    case = realm.ok("dispute_accept", "julia", dispute=dispute, court=realm.court)["case"]
    realm.ok("case_assign", "julia", case=case, judge=realm.judge)
    verdict = realm.ok("verdict_draft", "julia", case=case, decision="Ben moves the fence.", penalties=[
        {"kind": "fine", "target": realm.who("ben"), "amount": 3 * UNIT, "symbol": "TEST"}])["verdict"]
    realm.ok("verdict_issue", "julia", verdict=verdict)
    assert [v["decision"] for v in realm.read("resolution_query", "ana")["verdicts"]] == ["Ben moves the fence."]
    assert "can be appealed" in realm.call("verdict_finalize", "julia", verdict=verdict)["error"]
    realm.canister.wait(14 * DAY)
    realm.ok("verdict_finalize", "julia", verdict=verdict)
    realm.ok("penalty_execute", "julia", penalty="PEN-1")
    (fine,) = [i for i in realm.invoices("ben") if i["status"] == "pending"]
    before = realm.funds()["ROOT"]
    realm.pay("ben", fine)
    assert int(fine["amount"]) == 3 * UNIT and realm.funds()["ROOT"] == before + 3 * UNIT - FEE


def test_a_citizen_gets_a_licence_from_who_governs(realm):
    asked = realm.ok("entitlement_apply", "ana", kind="shop", department={"syntropia": "Registry"}.get(realm.codex, "Government"))
    decision = {"entitlement": asked["entitlement"], "approve": True}
    assert "needs license.issue" in realm.call("entitlement_decide", "ben", **decision)["error"]
    if realm.codex == "syntropia":  # no office grants one: the city votes
        assert "needs license.issue" in realm.call("entitlement_decide", "paula", **decision)["error"]
        everybody(realm, "entitlement_decide", **decision)
    else:
        realm.ok("entitlement_decide", "paula", **decision)
    (held,) = realm.read("license_list", "ana")["licenses"]
    assert held["status"] == "active"


def test_every_citizen_is_billed_once_a_month_up_to_production(realm):
    crowd = [{"user": realm.who(name)} for name in CROWD]
    (everybody if realm.codex == "agora" else govern)(realm, "user_import", users=crowd)
    voters = CROWD[:45]  # in Syntropia a fifth of the citizens must vote
    govern(realm, "realm_stage_set", *voters, stage="beta")
    realm.hours(3)
    unbilled = {"founder"} if realm.codex == "agora" else set()  # an administrator, whom Agora does not bill
    assert billed(realm) == {realm.who(name): 1 for name in {*CROWD, *MEMBERS, "founder"} - unbilled}
    realm.beta = month(realm)
    govern(realm, "realm_stage_set", *voters, stage="production")
    assert realm.stage() == "production" and realm.healthy()


def test_it_goes_on_after_an_upgrade_of_the_realm(realm):
    realm.canister.upgrade()
    assert realm.stage() == "production" and realm.healthy()
    realm.canister.wait(31 * DAY)
    realm.hours(3)
    months = 1 if realm.codex == "agora" else month(realm) - realm.beta + 1  # Agora bills its fee once, at beta
    assert set(billed(realm).values()) == {months}


def test_who_does_not_pay_loses_their_rights_until_they_do(realm):
    def pay(name):
        for bill in realm.invoices(name):
            if bill["status"] in ("pending", "overdue"):
                realm.pay(name, bill)

    pay("ben")
    realm.canister.wait(31 * DAY)
    realm.hours(3)
    assert (rights(realm, "ana"), rights(realm, "ben")) == ("suspended", "active")
    pay("ana")
    assert rights(realm, "ana") == "active" and realm.healthy()


@pytest.mark.parametrize("codex", CODICES)
def test_a_realm_of_the_old_release_votes_for_this_one(codex, new_realm):
    """It keeps its departments, and its citizens their vote, in Dominion too."""
    realm = new_realm(old_release(codex), join)
    realm.canister.wait(60)
    departments = lambda: {d["id"] for d in realm.read("department_list")["departments"]}  # noqa: E731
    before = departments()
    everybody(realm, "codex_install", **package(codex))
    assert realm.read("codex_status")["codex"]["version"] == package(codex)["manifest"]["version"] and realm.healthy()
    assert before <= departments() and {"dominion": "Government"}.get(codex, "Justice") in departments()
    assert realm.read("resolution_query", "ana")["verdicts"] == []  # a member may read them now
    everybody(realm, "realm_stage_set", stage="beta")
    realm.hours(3)
    assert billed(realm) == {realm.who(name): 1 for name in MEMBERS} and realm.healthy()
