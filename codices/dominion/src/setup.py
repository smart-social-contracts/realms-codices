"""What the realm gets when the codex is installed: the Government, the judges and the courts."""

from ggg_sdk import hook, realm

from .billing import start_billing
from .debts import start_collecting
from .launch import let_members
from .payroll import start_payroll
from .rule import watch_the_government
from .settings import BILLING, EVERY, name_and_registration, older, vote_together
from .updates import create_departments, remember_version, set_voting_rules
from .words import NAME


@hook
def init(args):
    """In a new realm, the voting rules and the departments. A realm launched on version 1, a direct democracy, or on
    another codex keeps its citizens' vote, its administrators and its voting rules: who voted for this version did not vote
    to lose the vote. It gets the Government as a department like any other. Taking the citizens' vote away would then need a
    vote in which they vote, to edit the profile `member`."""
    launched, keeps = realm.stage != "setup", older()
    if not keeps:
        name_and_registration(NAME)
        set_voting_rules()
    create_departments()
    remember_version(older=keeps)
    let_members()
    if launched:
        vote_together()
        realm.schedule(watch_the_government, EVERY)
    if realm.stage in BILLING:
        start_billing()
        start_payroll()
        start_collecting()
    return {"codex": "dominion"}
