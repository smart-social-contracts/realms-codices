"""The launch: what the founder decided alone ends, and powers come from the codex's seats only."""

# In setup the founder decides alone, gives any role and may try one codex after another. Where a codex hands over
# (HANDS_OVER in its departments):
# - nobody is an administrator any more, the founder included, and a seat gives what the codex says, or nothing if it is
#   not the codex's. Whoever decides from then on can give powers by a vote;
# - an invitation makes a member and gives no role, whatever its maker holds or the founder wrote in it before the launch.
#   One gets an office from the body that appoints to it, as everyone has equal access to it (GG Art. 33.2, CE Art. 23.2).
#
# An invitation to a seat is not of these: the body that appoints to that seat decides on it.

from ggg_sdk import realm

from .billing import PAGE, last_member
from .debts import PAGES
from .departments import DEPARTMENTS, HANDS_OVER
from .seats import key_of
from .settings import remembered

VOTING = ["proposal.create", "proposal.vote", "federal_vote.propose"]  # what a citizen needs to propose and to vote


def launch():
    """What happens once, in the first stage after the setup. Returns whether this is that stage."""
    if realm.memory.get("older") or realm.memory.get("launched"):
        return False
    realm.effect("codex_remember", part="launched", memory=True)
    for user in first_members() if HANDS_OVER else []:
        only_a_member(user)
    named = [d["name"] for d in DEPARTMENTS]
    ours = {key_of(d, p): d["permissions"] for d in DEPARTMENTS for p in d["positions"]}
    for department in realm.every("department_list", "departments"):
        for seat in realm.call("department_get", department=department["id"])["positions"]:
            if department["id"] in named and seat["id"] not in ours and seat["status"] == "frozen" and not seat["filled"]:
                realm.effect("position_close", position=seat["id"])  # of a codex the founder tried before (see updates.py)
            elif HANDS_OVER and seat["status"] != "closed":
                gives_only(seat, ours.get(seat["id"]))
    return True


def first_members():
    """The first 5,000: with more, the launch would pass the limit of one message. The founder is among them."""
    place = 1
    for _ in range(PAGES):
        page = realm.call("user_list", count=PAGE, **{"from": place})
        yield from page["users"]
        place = page.get("next")
        if not place:
            break


def gives_only(seat, permissions):
    """Make ``seat`` give ``permissions``, those of the codex, or nothing where it is not the codex's."""
    profile = seat["id"] if permissions else "member"
    if permissions and set(realm.call("profile_get", profile=profile)["allowed_to"]) != set(permissions):
        realm.effect("profile_edit", profile=profile, allowed_to=permissions)
    if seat["profile"] != profile:
        realm.effect("position_edit", position=seat["id"], profile=profile)


def only_a_member(user):
    """Take every role from ``user``, a row of the list of members, but that of a member."""
    for profile in user.get("profiles", []):
        if profile != "member":
            realm.effect("role_revoke", user=user["id"], profile=profile)


def arrives(user):
    """Whether ``user``, who used an invitation, is new here: a member can use one too, which owes nothing again. After the
    launch, a codex that hands over leaves neither any role, as it cannot tell one that came with it from another."""
    def row(users):
        return next((u for u in users if u["id"] == user), None)

    newest = realm.call("user_list", count=PAGE, **{"from": max(1, last_member() - PAGE + 1)})["users"]
    found = row(newest) or row(realm.every("user_list", "users", count=500)) or {"id": user}
    if HANDS_OVER and realm.stage != "setup":
        only_a_member(found)
    return found.get("joined_at", realm.now) >= realm.now


def let_members(*rights):
    """What members may do besides what a realm lets them at first: read the verdicts, as a judgment is pronounced in public
    (European Convention on Human Rights, Art. 6.1). Given once: a realm that takes it back later keeps its choice.

    And vote, in a realm that launched on another codex and whose members lack one of ``rights``, as Dominion leaves them: in
    this codex the whole realm decides. Only when the realm changes to this codex."""
    has = realm.call("profile_get", profile="member")["allowed_to"]
    gets = [] if remembered().get("verdicts") else ["resolution.query"]
    if realm.stage != "setup" and not remembered().get("departments") and not set(rights) <= set(has):
        gets += VOTING
    if not set(gets) <= set(has):
        realm.effect("profile_edit", profile="member", allowed_to=has + [p for p in gets if p not in has])
