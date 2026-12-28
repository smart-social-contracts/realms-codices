"""What the city gets when the codex is installed, and what changes at its launch."""

from ggg_sdk import hook, realm

from .billing import PAGE, start_billing
from .debts import PAGES, start_collecting
from .growth import start_counting
from .newcomers import NAME
from .payroll import start_payroll
from .settings import BILLING, name_and_registration, vote_together
from .taxes import start_taxes
from .updates import create_departments, remember_version, set_voting_rules


@hook
def init(args):
    """In a new city, the voting rules and the helpers' seats. A city launched on version 1, with a Congress and
    departments, keeps them until its citizens vote them away: the codex takes no office from anybody. It gets the monthly
    salaries and fees, the follow-up of late payments, and the deposit before the vote for who joins from now on."""
    launched = realm.stage != "setup"
    older = bool(realm.memory.get("older") or launched and not realm.memory.get("departments"))
    name_and_registration(NAME)
    if not older:
        set_voting_rules()
        create_departments()
    remember_version(older=older)
    if launched:
        vote_together()
        start_counting()
        if not older:  # there, Economy bills the taxes
            start_taxes()
    if realm.stage in BILLING:
        start_billing()
        start_payroll()
        start_collecting()
    return {"codex": "syntropia"}


def hand_over():
    """The launch: nobody is above the citizens any more, the founder included."""
    place = 1
    for _ in range(PAGES):
        page = realm.call("user_list", count=PAGE, **{"from": place})
        for user in page["users"]:
            if "admin" in user.get("profiles", []):
                realm.effect("role_revoke", user=user["id"], profile="admin")
        place = page.get("next")
        if not place:
            break
    start_counting()
    start_taxes()
