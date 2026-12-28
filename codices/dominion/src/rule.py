"""Who votes: the Government, and nobody else."""

# The realm lets every member with `proposal.vote` vote on what the whole realm decides, so the citizens lose that right at
# the launch and the Government's seats have it. A vote of the whole realm then lasts its full window, as the realm waits
# for everyone it counts, and more yes than no pass it. What the Government decides as a department ends with its majority.
#
# Not taken from a country: with nobody in the Government, nobody could ever decide again, and the realm's money would be
# locked. The citizens then have their vote until somebody sits there. The same when the Government proposes nothing for a
# year, as the realm tells a codex how many seats are taken but not whether those who sit there are banned, or lost their
# keys. It ends with a proposal in the Government or one to seat somebody there.

from ggg_sdk import hook, realm

from .departments import GOVERNMENT
from .launch import VOTING
from .seats import key_of
from .settings import DAY, EVERY, older

HEAD = key_of(GOVERNMENT, GOVERNMENT["positions"][0])
SILENT = 365 * DAY


def take_over():
    """The launch: the founder heads the Government if nobody sits in it, and the citizens vote no more."""
    sits = seated()
    if not sits:
        members = [u for u in realm.call("user_list", count=100)["users"] if u.get("status") == "active"]
        first = [u for u in members if "admin" in u.get("profiles", [])] or members
        for user in first[:1]:
            realm.effect("appoint", position=HEAD, user=user["id"])
            sits = True
    citizens_vote(not sits)
    realm.schedule(watch_the_government, EVERY)


def seated():
    """Whether somebody sits in the Government. A vote may have deleted it."""
    if GOVERNMENT["name"] not in {d["id"] for d in realm.every("department_list", "departments")}:
        return False
    return any(int(p["filled"]) for p in realm.call("department_get", department=GOVERNMENT["name"])["positions"])


def acts():
    """Whether the Government did something in the last year: only its members propose, unless the citizens do for now."""
    a_year_ago = "%04d%s" % (int(realm.today[:4]) - 1, realm.today[4:])
    if max((realm.info.get("stages") or {"": realm.today}).values()) > a_year_ago:
        return True
    latest = realm.call("proposal_list", newest_first=True, count=50)["proposals"]
    return any(p["opens_at"] and int(p["opens_at"]) > realm.now - SILENT for p in latest
               if not realm.memory.get("lent") or p["department"] == GOVERNMENT["name"] or seats_a_minister(p))


def seats_a_minister(proposal):
    action = proposal.get("action") or {}
    return action.get("op") == "appoint" and action["args"]["position"] in [key_of(GOVERNMENT, p)
                                                                            for p in GOVERNMENT["positions"]]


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
    if realm.stage != "setup" and not older():
        citizens_vote(not (seated() and acts()))
    return {}
