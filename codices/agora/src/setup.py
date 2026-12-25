"""What the realm gets when the codex is installed: its departments and courts."""

from ggg_sdk import hook, realm

from .courts import COURTS
from .departments import DEPARTMENTS
from .payroll import start_payroll
from .settings import BILLING, NAME


@hook
def init(args):
    """Enforce the codex's registration policy, then create the departments and courts that do not exist yet.
    A realm that already bills when this version is installed starts to pay its salaries now."""
    wanted = {"open_registration": realm.setting("onboarding.registration.open_registration", False)}
    if not realm.info.get("name"):
        wanted["name"] = NAME
    if any(realm.info.get(k) != v for k, v in wanted.items()):
        realm.configure(**wanted)
    create_departments()
    if realm.stage in BILLING:
        start_payroll()
    return {"codex": "agora"}


def policy(department):
    """How many of a department's seats must agree, worked out from the seats, so that it holds for 3 or for 200."""
    n = sum(p["headcount"] for p in department["positions"])
    return {"m": n if department.get("unanimous") else n // 2 + 1, "n": n}


def create_departments():
    """A department's name is its key: the realm refuses a second one of the same name. ``init`` runs again on every
    install, so it leaves alone the departments that exist, and the courts with Justice."""
    existing = {d["id"] for d in realm.every("department_list", "departments")}
    for d in DEPARTMENTS:
        if d["name"] not in existing:
            realm.seed_department({**d, "policy": policy(d)})
            if "parent" in d:
                realm.effect("department_edit", department=d["name"], parent=d["parent"])
    if "Justice" not in existing:
        realm.seed_courts(COURTS, "Department:Justice")
