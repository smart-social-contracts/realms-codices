"""What the other files share."""

from ggg_sdk import realm

BILLING = ("beta", "production")
DASHBOARD = "/extensions/member_dashboard"
EVERY = 3600  # seconds between two runs of a scheduled function
DAY = 86400
PERCENT = 1_000_000  # a share is in hundred-millionths


def name_and_registration(name):
    """The codex's registration policy, and a ``name`` for a realm that has none."""
    wanted = {"open_registration": realm.setting("onboarding.registration.open_registration", False)}
    if not realm.info.get("name"):
        wanted["name"] = name
    if any(realm.info.get(k) != v for k, v in wanted.items()):
        realm.configure(**wanted)


def one_decides(rule):
    """Whether the realm asks for no vote under ``rule``, a department's: what it takes where nobody set one."""
    return int(rule.get("n", 1)) <= 1 and not rule.get("quorum") and not rule.get("veto")


def vote_together():
    """What the whole realm decides goes to a vote of its members. A realm starts with a root department that one person
    may decide for (1 of 1), as its founder does in setup; left so, whoever holds the permission would decide alone.
    The votes are counted by the realm's own rules, not by this one. A people decides by voting (GG Art. 20, CE Art. 23). A stricter rule that the realm set stays."""
    rule = realm.call("department_get", department="Administration")["department"]["policy"] or {}
    if one_decides(rule):
        realm.effect("department_set_policy", department="Administration", m=2, n=2)


def since_billing():
    """The date the realm started to bill, or today where it did before the realm kept that date."""
    stages = realm.info.get("stages") or {}
    return min([stages[s] for s in BILLING if s in stages] or [realm.today])
