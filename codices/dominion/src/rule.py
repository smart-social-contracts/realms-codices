"""Who votes: the Government, and nobody else."""

# The realm lets every member with `proposal.vote` vote on what the whole realm decides, so the citizens lose that right at
# the launch and the Government's seats have it. A vote of the whole realm then lasts its full window, as the realm waits
# for everyone it counts, and more yes than no pass it. What the Government decides as a department ends with its majority.
#
# Not taken from a country: with nobody in the Government, nobody could ever decide again, and the realm's money would be
# locked. The citizens then have their vote until somebody sits there. The same when the Government votes on nothing for a
# year, as the realm tells a codex how many seats are taken but not whether those who sit there are banned, or lost their
# keys. It ends when a minister votes in the Government again, or when the realm seats a new one.

from ggg_sdk import hook, realm

from .departments import GOVERNMENT
from .launch import VOTING
from .seats import key_of
from .settings import DAY, EVERY

SEATS = [key_of(GOVERNMENT, p) for p in GOVERNMENT["positions"]]  # its head first
SILENT = 365 * DAY


def take_over():
    """The launch: the founder heads the Government if nobody sits in it, and the citizens vote no more."""
    sits = seated()
    if not sits:
        members = [u for u in realm.call("user_list", count=100)["users"] if u.get("status") == "active"]
        first = [u for u in members if "admin" in u.get("profiles", [])] or members
        for user in first[:1]:
            realm.effect("appoint", position=SEATS[0], user=user["id"])
            sits = True
    citizens_vote(not sits)
    realm.schedule(watch_the_government, EVERY)


def seated():
    """Whether somebody sits in the Government, in a seat of this codex: another gives no vote. A vote may have deleted it."""
    if GOVERNMENT["name"] not in {d["id"] for d in realm.every("department_list", "departments")}:
        return False
    return any(int(p["filled"]) for p in realm.call("department_get", department=GOVERNMENT["name"])["positions"]
               if p["id"] in SEATS)


def acts():
    """Whether the Government did something in the last year, the first after the launch aside."""
    a_year_ago = "%04d%s" % (int(realm.today[:4]) - 1, realm.today[4:])
    if min((realm.info.get("stages") or {"": realm.today}).values()) > a_year_ago:
        return True
    return any(shows_a_minister(p) for p in proposals_of_the_year())


def proposals_of_the_year():
    """The newest first, and all of them: whoever files many does not hide the others."""
    place = {}
    while place is not None:
        page = realm.call("proposal_list", newest_first=True, count=100, **place)
        for p in page["proposals"]:
            if p["opens_at"] and int(p["opens_at"]) < realm.now - SILENT:
                return
            yield p
        place = {"from": page["next"]} if page.get("next") else None


def shows_a_minister(proposal):
    """Whether it was voted by the Government or, while the citizens vote too, voted inside it or seated somebody there."""
    action, tally = proposal.get("action") or {}, proposal.get("tally") or {}
    if any(int(tally.get(k) or 0) for k in ("yes", "no", "abstain")) and (
            not realm.memory.get("lent") or proposal["department"] == GOVERNMENT["name"]):
        return True
    return proposal["status"] == "executed" and action.get("op") == "appoint" and action["args"]["position"] in SEATS


def citizens_vote(yes):
    """Take the citizens' vote at the launch, and later lend it to them or take back what was lent: what the Government
    itself lets them do stays."""
    lent = realm.memory.get("lent")
    if lent is not None and bool(lent) == yes:
        return
    has = realm.call("profile_get", profile="member")["allowed_to"]
    now = [p for p in VOTING if lent is None or p not in has] if yes else []
    wanted = [p for p in has if p not in (VOTING if lent is None else lent)] + now
    if set(wanted) != set(has):
        realm.effect("profile_edit", profile="member", allowed_to=wanted)
    realm.effect("codex_remember", part="lent", memory=now)


@hook
def watch_the_government(args):
    if realm.stage != "setup" and not realm.memory.get("older"):
        citizens_vote(not (seated() and acts()))
    return {}
