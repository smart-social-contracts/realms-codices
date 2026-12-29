"""What the other files share."""

from ggg_sdk import realm

BILLING = ("beta", "production")
DASHBOARD = "/extensions/member_dashboard"
EVERY = 3600  # seconds between two runs of a scheduled function
DAY = 86400
PERCENT = 1_000_000  # a share is in hundred-millionths
ROOT = "Administration"  # the department every realm starts with, where the whole realm decides

# Three levels, named as the federal courts of the United States, whose constitution sets the Supreme Court and leaves
# the ones below it to Congress (Art. III, section 1). Appeals go from a court to its parent, which comes before it.
COURTS = [
    {"name": "Supreme Court", "level": "supreme", "jurisdiction": "Realm-wide", "scope": "capital"},
    {"name": "Court of Appeals", "level": "appellate", "jurisdiction": "Realm-wide — Appeals", "scope": "capital",
     "parent": "Supreme Court"},
    {"name": "District Court", "level": "first_instance", "jurisdiction": "General", "scope": "quarter",
     "parent": "Court of Appeals"},
]

# What a judge does alone, in the cases of the court where they sit.
JUDGE = ["dispute.view_all", "dispute.accept", "dispute.reject", "dispute.assign", "evidence.evaluate", "resolution.draft",
         "resolution.issue", "resolution.finalize", "resolution.query", "resolution.modify_terms",
         "resolution.link_contract", "appeal.allow", "fine.apply", "nft.freeze", "document.manage", "notification.send"]


def fee(name, otherwise=0):
    """A fee of the manifest, or 0 where it comes to nothing in the realm's currency, which bills no invoice of 0."""
    amount = realm.setting("fees." + name, otherwise)
    return amount if realm.units(amount) > 0 else 0


def price(amount):
    """``amount`` of the manifest as people write it: 0.0000005 ICP, and not 5e-07 ICP."""
    return "%s %s" % (("%.12f" % amount).rstrip("0").rstrip("."), realm.currency)


def remembered():
    """What the codex remembers when it is installed. After the launch, nothing of a realm that had only tried it in setup:
    the realm launched on another codex."""
    tried = realm.stage != "setup" and realm.memory.get("launched") is False
    return {} if tried else realm.memory


def older():
    """When the codex is installed: whether the realm launched without it, or with its version 1. Then it keeps what it had
    until it votes otherwise: what restricts rights does not reach back (CE Art. 9.3), and nobody voted here for what a new
    realm starts with."""
    return bool(remembered().get("older") or realm.stage != "setup" and not remembered().get("departments"))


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
    rule = realm.call("department_get", department=ROOT)["department"]["policy"] or {}
    if one_decides(rule):
        realm.effect("department_set_policy", department=ROOT, m=2, n=2)


def since_billing():
    """The date the realm started to bill, or today where it did before the realm kept that date."""
    stages = realm.info.get("stages") or {}
    return min([stages[s] for s in BILLING if s in stages] or [realm.today])
