"""What the city gets when the codex is installed."""

from ggg_sdk import hook, realm

from .billing import start_billing
from .debts import start_collecting
from .growth import start_counting
from .launch import let_members
from .newcomers import NAME
from .payroll import start_payroll
from .settings import BILLING, name_and_registration, older, vote_together
from .taxes import start_taxes
from .updates import create_departments, remember_version, set_voting_rules


@hook
def init(args):
    """In a new city, the voting rules and the helpers' seats. A city launched on version 1, with a Congress and
    departments, or on another codex keeps them until its citizens vote them away: the codex takes no office from anybody.
    It gets the citizens' vote where they had none, the monthly salaries and fees, the follow-up of late payments, and the
    deposit before the vote for who joins from now on."""
    launched, keeps = realm.stage != "setup", older()
    name_and_registration(NAME)
    if not keeps:
        set_voting_rules()
        create_departments()
    remember_version(older=keeps)
    if launched:
        vote_together()
        let_members("proposal.create", "proposal.vote")
        start_counting()
        if not keeps:  # there, Economy bills the taxes
            start_taxes()
    if realm.stage in BILLING:
        start_billing()
        start_payroll()
        start_collecting()
    return {"codex": "syntropia"}
