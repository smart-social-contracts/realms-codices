"""Who votes: the Government, and nobody else."""

# The realm lets every member with `proposal.vote` vote on what the whole realm decides, so the citizens lose that right at
# the launch and the Government's seats have it. A vote of the whole realm then lasts its full window, as the realm waits
# for everyone it counts, and more yes than no pass it. What the Government decides as a department ends with its majority.
#
# Not taken from a country: with nobody in the Government, nobody could ever decide again, and the realm's money would be
# locked. The citizens then have their vote back until somebody sits there.

from ggg_sdk import hook, key, realm

from .settings import EVERY

RIGHTS = ["proposal.create", "proposal.vote", "federal_vote.propose"]
HEAD = key("Government", "head_of_government")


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
    """Whether somebody sits in the Government."""
    if "Government" not in {d["id"] for d in realm.every("department_list", "departments")}:
        return False
    return any(int(p["filled"]) for p in realm.call("department_get", department="Government")["positions"])


def citizens_vote(yes):
    """Give the citizens their vote or take it, once: if the Government itself lets them vote later, that stays."""
    if realm.memory.get("citizens_vote") == yes:
        return
    realm.effect("codex_remember", part="citizens_vote", memory=yes)
    has = realm.call("profile_get", profile="member")["allowed_to"]
    wanted = [p for p in has if p not in RIGHTS] + (RIGHTS if yes else [])
    if set(wanted) != set(has):
        realm.effect("profile_edit", profile="member", allowed_to=wanted)


@hook
def watch_the_government(args):
    if realm.stage != "setup" and not realm.memory.get("citizens_decide"):
        citizens_vote(not seated())
    return {}
