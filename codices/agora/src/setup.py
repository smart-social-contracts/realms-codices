"""What the realm gets when the codex is installed: its departments and courts."""

from ggg_sdk import hook, realm

from .debts import start_collecting
from .launch import let_members
from .payroll import start_payroll
from .seats import ask_for_majority
from .settings import BILLING, name_and_registration, one_decides, remembered, vote_together
from .updates import create_departments, remember_version, set_voting_rules
from .words import NAME

OLDER = ["Congress", "Civil Registry", "Defense", "Social Security", "Infrastructure"]  # of version 1, and not of this one


@hook
def init(args):
    """Enforce the codex's registration policy, then set the voting rules, create the departments and
    courts that do not exist yet and bring the others up to this version. A realm that has launched puts what the whole
    realm decides to a vote now, and one that already bills starts to pay its salaries and to follow up its unpaid taxes."""
    name_and_registration(NAME)
    set_voting_rules()
    create_departments()
    update_older()
    remember_version()
    if realm.stage != "setup":
        vote_together()
        let_members("proposal.vote")
    if realm.stage in BILLING:
        start_payroll()
        start_collecting()
    return {"codex": "agora"}


def update_older():
    """No one decides alone in these either: version 1 did not say how many must agree. Once, as a realm that goes back to
    one person votes for it."""
    if remembered().get("departments"):
        return
    for d in realm.every("department_list", "departments"):
        if d["id"] in OLDER:
            found = realm.call("department_get", department=d["id"])
            seats = sum(p["headcount"] for p in found["positions"] if p["status"] != "closed")
            if one_decides(found["department"]["policy"] or {}):
                ask_for_majority({"name": d["id"]}, seats or 1, {})
