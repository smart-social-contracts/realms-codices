"""What a new version of the codex changes in a realm that already runs an earlier one."""

# The realm votes a new version as a whole, so what it changes takes effect, and what it does not change stays as it is.
# What the realm voted for itself in the meantime also stays: a newer general law does not undo a particular decision
# (lex posterior generalis non derogat priori speciali, in Spain, Germany and the other civil law countries).
#
# For that, the codex remembers what its last version set, and changes only what differs from it and still is as it was left.
# A realm whose codex is older than that memory gets the permissions it lacks, and a majority where nobody had set how many
# must agree, which leaves one person to decide.

from ggg_sdk import key, realm

from .departments import DEPARTMENTS
from .seats import ask_for_majority, key_of, ours, policy
from .settings import COURTS, DAY, PERCENT, ROOT, one_decides, remembered


def create_departments():
    """A department's name is its key: the realm refuses a second one of the same name. ``init`` runs again on every
    install, so those that exist only take what this version changes, and the courts come with Justice."""
    existing = {d["id"]: d for d in realm.every("department_list", "departments")}
    for d in DEPARTMENTS:
        if realm.stage == "setup" and existing.get(d["name"], d).get("description") != d["description"]:
            take_department(d)
        elif d["name"] in existing:
            update_department(d)
        else:
            realm.seed_department({**d, "policy": policy(d)})
            if "parent" in d:
                realm.effect("department_edit", department=d["name"], parent=d["parent"])
    if "Justice" not in existing:
        realm.seed_courts(COURTS, "Department:Justice")


def take_department(d):
    """In setup, make a department that the founder or another codex left under this name what this version says, as nobody
    has voted for the other. Its seats that this version does not have give nothing and pay nothing, and the launch
    closes those with nobody in them: until then the founder can go back to the codex that had them."""
    name = d["name"]
    realm.effect("department_edit", department=name, description=d["description"], parent=d.get("parent", ROOT))
    realm.effect("department_set_policy", department=name, **policy(d))
    there = {p["id"]: p for p in realm.call("department_get", department=name)["positions"] if p["status"] != "closed"}
    for p in d["positions"]:
        seat, now = {"headcount": p["headcount"], "salary": realm.units(p["salary"])}, there.pop(key_of(d, p), None)
        if now is None:
            realm.effect("profile_create", profile=key_of(d, p), allowed_to=d["permissions"])
            realm.effect("position_create", department=name, position=key_of(d, p), title=p["title"],
                         profile=key_of(d, p), **seat)
        else:
            realm.effect("profile_edit", profile=now["id"], allowed_to=d["permissions"])
            seat["headcount"] = max(seat["headcount"], int(now["filled"]))
            realm.effect("position_edit", position=now["id"], profile=now["id"], status="open", **seat)
    for seat in there:
        realm.effect("position_edit", position=seat, profile="member", salary=0, status="frozen")


def definition(d):
    """What this version says of a department, as it is remembered."""
    return {"permissions": d["permissions"], "unanimous": d.get("unanimous", False),
            **({} if d.get("decides", True) else {"decides": False}),
            "seats": {p["title"]: {"headcount": p["headcount"], "salary": realm.units(p["salary"])} for p in d["positions"]}}


def update_department(d):
    old, new = (remembered().get("departments") or {}).get(d["name"]), definition(d)
    found = realm.call("department_get", department=d["name"])
    there = {p["id"]: p for p in found["positions"]}
    before = after = sum(p["headcount"] for p in there.values() if p["status"] != "closed")
    was = old or {**new, "permissions": [], "seats": {}}
    given, taken = set(new["permissions"]) - set(was["permissions"]), set(was["permissions"]) - set(new["permissions"])
    for title in new["seats"]:  # a seat the realm made for itself keeps the permissions it chose
        profile = key(d["name"], title)
        gives = there.get(profile, {}).get("profile")
        if old is None and gives == "member" and there[profile]["status"] != "closed":  # another codex took its powers
            realm.effect("position_edit", position=profile, profile=profile)
        elif gives != profile:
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
    resized = after != before or new["unanimous"] != was["unanimous"]
    if after and (resized and ours(rule, was, before) or old is None and one_decides(rule)):
        ask_for_majority(d, after, rule)


def voting_rules():
    """The rules of a vote of the whole realm (`governance` in the manifest), as the realm keeps them."""
    return {"voting_window": int(realm.setting("governance.voting_window_days", 7) * DAY),
            "voting_quorum": int(realm.setting("governance.quorum_percent", 20) * PERCENT),
            "voting_threshold": int(realm.setting("governance.approval_threshold", 0.5) * 100 * PERCENT)}


def set_voting_rules():
    """Set the rules that are as the last version left them, or, at first, that nobody has set. The founder's choice of
    codex sets them in setup. After the launch they take a vote of their own, beside the one on the new version: the rules
    of a people's vote change by that vote."""
    left = remembered().get("voting") or {"voting_window": 7 * DAY}  # a realm starts with a week and no other rule
    change = {k: v for k, v in voting_rules().items() if realm.voting.get(k) == left.get(k) != v}
    if change and realm.stage == "setup":
        realm.effect("governance_update", **change)
    elif change:
        realm.effect("proposal_create", title="How the votes of the whole realm are counted",
                     description="What this version of the codex proposes for a vote of the whole realm. Until the realm "
                                 "accepts it, the rules it has now stay.",
                     action={"op": "governance_update", "args": change})


def remember_version(**more):
    realm.remember({**remembered(), **more, "launched": realm.stage != "setup", "departments": {d["name"]: definition(d) for d in DEPARTMENTS},
                    "voting": voting_rules(), "verdicts": True})
