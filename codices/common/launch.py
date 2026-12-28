"""The launch: what the founder decided alone ends, and powers come from the codex's seats only."""

# In setup the founder decides alone, gives any role and may try one codex after another. Where a codex hands over:
# - nobody is an administrator any more, the founder included, and no seat of a department that is not the codex's gives a
#   power. Whoever decides from then on can give one back by a vote;
# - an invitation makes a member and gives no role, whatever its maker holds or the founder wrote in it before the launch.
#   One gets an office from the body that appoints to it, as everyone has equal access to it (GG Art. 33.2, CE Art. 23.2).
#
# An invitation to a seat is not of these: the body that appoints to that seat decides on it.

from ggg_sdk import realm

from .billing import PAGE, last_member
from .debts import PAGES
from .departments import DEPARTMENTS
from .seats import key_of
from .settings import older

VOTING = ["proposal.create", "proposal.vote", "federal_vote.propose"]  # what a citizen needs to propose and to vote
LATELY = 60  # seconds


def launch(hand_over=False):
    """What happens once, in the first stage after the setup. Returns whether this is that stage."""
    if older() or realm.memory.get("launched"):
        return False
    realm.effect("codex_remember", part="launched", memory={"handed_over": hand_over})
    if hand_over:
        place = 1
        for _ in range(PAGES):
            page = realm.call("user_list", count=PAGE, **{"from": place})
            for user in page["users"]:
                only_a_member(user)
            place = page.get("next")
            if not place:
                break
    ours = {d["name"]: [key_of(d, p) for p in d["positions"]] for d in DEPARTMENTS}
    for department in realm.every("department_list", "departments"):
        name = department["id"]
        for p in realm.call("department_get", department=name)["positions"] if name in ours or hand_over else []:
            if name in ours and p["status"] == "frozen" and not p["filled"] and p["id"] not in ours[name]:
                realm.effect("position_close", position=p["id"])  # of a codex the founder tried before (see updates.py)
            elif name not in ours and p["status"] != "closed" and p["profile"] not in (None, "", "member"):
                realm.effect("position_edit", position=p["id"], profile="member")
    return True


def only_a_member(user):
    """Take every role from ``user``, a row of the list of members, but that of a member."""
    for profile in user.get("profiles", []):
        if profile != "member":
            realm.effect("role_revoke", user=user["id"], profile=profile)


def arrives(user):
    """Whether ``user``, who used an invitation, is new here: a member can use one too, which owes nothing again. After a
    launch that handed over, neither keeps a role that came with it."""
    def row(users):
        return next((u for u in users if u["id"] == user), None)

    newest = realm.call("user_list", count=PAGE, **{"from": max(1, last_member() - PAGE + 1)})["users"]
    found = row(newest) or row(realm.every("user_list", "users", count=500)) or {"id": user}
    if (realm.memory.get("launched") or {}).get("handed_over"):
        only_a_member(found)
    return found.get("joined_at", realm.now) >= realm.now - LATELY


def let_members_vote():
    """In a realm that launched on another codex, and whose members can neither propose nor vote, as Dominion leaves them:
    in this codex the whole realm decides, so they can again. Only once, when the realm changes to this codex."""
    if realm.memory.get("departments"):
        return
    has = realm.call("profile_get", profile="member")["allowed_to"]
    if not set(VOTING) & set(has):
        realm.effect("profile_edit", profile="member", allowed_to=has + VOTING)
