"""What the realm gets when the codex is installed: the Government, the judges and the courts."""

from ggg_sdk import hook, realm

from .billing import start_billing
from .debts import start_collecting
from .payroll import start_payroll
from .rule import watch_the_government
from .settings import BILLING, EVERY, name_and_registration, vote_together
from .updates import create_departments, remember_version, set_voting_rules
from .words import NAME


@hook
def init(args):
    """In a new realm, the voting rules and the departments. A realm launched on version 1, a direct democracy, keeps its
    citizens' vote and its voting rules: who voted for a new version did not vote to lose the vote. It gets the Government as
    a department like any other, and takes the vote away, if it wants, by editing the profile `member`."""
    launched = realm.stage != "setup"
    older = realm.memory.get("citizens_decide") or launched and not realm.memory.get("departments")
    if not older:
        name_and_registration(NAME)
        set_voting_rules()
    create_departments()
    remember_version(citizens_decide=bool(older))
    if launched:
        vote_together()
        realm.schedule(watch_the_government, EVERY)
    if realm.stage in BILLING:
        start_billing()
        start_payroll()
        start_collecting()
    return {"codex": "dominion"}
