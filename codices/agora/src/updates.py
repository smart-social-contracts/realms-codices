"""What a new version of Agora changes in a realm that already runs an earlier one."""

# The realm votes a new version as a whole, so what it changes takes effect, and what it does not change stays as it is.
# What the realm voted for itself in the meantime also stays: a newer general law does not undo a particular decision
# (lex posterior generalis non derogat priori speciali, in Spain, Germany and the other civil law countries).
#
# For that, Agora remembers what its last version set, and changes only what differs from it and still is as it was left.
# A realm whose Agora is older than that memory gets the permissions it lacks and nothing else.

from ggg_sdk import key, realm

from .departments import DEPARTMENTS
from .seats import policy
from .settings import DAY, PERCENT


def definition(d):
    """What this version says of a department, as it is remembered."""
    return {"permissions": d["permissions"], "unanimous": d.get("unanimous", False),
            "seats": {p["title"]: {"headcount": p["headcount"], "salary": realm.units(p["salary"])} for p in d["positions"]}}


def update_department(d):
    old, new = (realm.memory.get("departments") or {}).get(d["name"]), definition(d)
    found = realm.call("department_get", department=d["name"])
    there = {p["id"]: p for p in found["positions"]}
    before = after = sum(p["headcount"] for p in there.values() if p["status"] != "closed")
    was = old or {"permissions": [], "seats": {}, "unanimous": new["unanimous"]}
    given, taken = set(new["permissions"]) - set(was["permissions"]), set(was["permissions"]) - set(new["permissions"])
    for title in new["seats"]:  # a seat the realm made for itself keeps the permissions it chose
        profile = key(d["name"], title)
        if there.get(profile, {}).get("profile") != profile:
            continue
        has = set(realm.call("profile_get", profile=profile)["allowed_to"])
        if (has | given) - taken != has:
            realm.effect("profile_edit", profile=profile, allowed_to=sorted((has | given) - taken))
    for title, seat in new["seats"].items():
        name, then = key(d["name"], title), was["seats"].get(title)
        now = there.get(name)
        if now is None and then is None:
            realm.effect("profile_create", profile=name, allowed_to=new["permissions"])
            realm.effect("position_create", department=d["name"], position=name, title=title, profile=name, **seat)
            after += seat["headcount"]
        elif now is not None and then is not None and now["status"] != "closed":
            change = {f: seat[f] for f in seat if seat[f] != then[f] and int(now[f]) == then[f]}
            if change.get("headcount", now["filled"]) < now["filled"]:
                del change["headcount"]  # nobody loses an office by it: the realm lowers it when a seat is free
            if change:
                realm.effect("position_edit", position=name, **change)
                after += change.get("headcount", now["headcount"]) - now["headcount"]
    for title in was["seats"]:
        now = there.get(key(d["name"], title))
        if title not in new["seats"] and now is not None and now["status"] != "closed" and not now["filled"]:
            realm.effect("position_close", position=now["id"])
            after -= now["headcount"]
    rule = found["department"]["policy"] or {}
    left = policy(was, before) if before else {}
    if after and (rule.get("m"), rule.get("n")) == (left.get("m"), left.get("n")) and policy(d, after) != left:
        realm.effect("department_set_policy", department=d["name"], quorum=rule.get("quorum", 0),
                     veto=rule.get("veto", []), **policy(d, after))


def voting_rules():
    """The rules of a vote of the whole realm (`governance` in the manifest), as the realm keeps them."""
    return {"voting_window": int(realm.setting("governance.voting_window_days", 7) * DAY),
            "voting_quorum": int(realm.setting("governance.quorum_percent", 20) * PERCENT),
            "voting_threshold": int(realm.setting("governance.approval_threshold", 0.5) * 100 * PERCENT)}


def set_voting_rules():
    """Set the rules that are as the last version left them, or, at first, that nobody has set."""
    left = realm.memory.get("voting") or {"voting_window": 7 * DAY}  # a realm starts with a week and no other rule
    change = {k: v for k, v in voting_rules().items() if realm.voting.get(k) == left.get(k) != v}
    if change:
        realm.effect("governance_update", **change)


def remember_version():
    realm.remember({"departments": {d["name"]: definition(d) for d in DEPARTMENTS}, "voting": voting_rules()})
