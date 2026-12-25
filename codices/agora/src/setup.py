"""What the realm gets when the codex is installed: its departments and courts."""

from ggg_sdk import hook, realm

from .courts import COURTS
from .departments import DEPARTMENTS
from .debts import start_collecting
from .payroll import start_payroll
from .seats import policy
from .settings import BILLING, NAME, vote_together
from .updates import OLDER, remember_version, set_voting_rules, update_department, update_older


@hook
def init(args):
    """Enforce the codex's registration policy, then set the voting rules, create the departments and
    courts that do not exist yet and bring the others up to this version. A realm that has launched puts what the whole
    realm decides to a vote now, and one that already bills starts to pay its salaries and to follow up its unpaid taxes."""
    wanted = {"open_registration": realm.setting("onboarding.registration.open_registration", False)}
    if not realm.info.get("name"):
        wanted["name"] = NAME
    if any(realm.info.get(k) != v for k, v in wanted.items()):
        realm.configure(**wanted)
    set_voting_rules()
    create_departments()
    remember_version()
    if realm.stage != "setup":
        vote_together()
    if realm.stage in BILLING:
        start_payroll()
        start_collecting()
    return {"codex": "agora"}


def create_departments():
    """A department's name is its key: the realm refuses a second one of the same name. ``init`` runs again on every
    install, so those that exist only take what this version changes, and the courts come with Justice."""
    existing = {d["id"] for d in realm.every("department_list", "departments")}
    for d in DEPARTMENTS:
        if d["name"] in existing:
            update_department(d)
        else:
            realm.seed_department({**d, "policy": policy(d)})
            if "parent" in d:
                realm.effect("department_edit", department=d["name"], parent=d["parent"])
    if not realm.memory.get("departments"):
        for name in OLDER:
            if name in existing:
                update_older(name)
    if "Justice" not in existing:
        realm.seed_courts(COURTS, "Department:Justice")
