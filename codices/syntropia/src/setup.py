"""What the city gets when the codex is installed."""

from ggg_sdk import hook, realm

from .billing import start_billing
from .debts import start_collecting
from .growth import start_counting
from .launch import VOTING, let_members
from .newcomers import NAME
from .payroll import start_payroll
from .settings import BILLING, name_and_registration, older, remembered, vote_together
from .taxes import start_taxes
from .updates import create_departments, remember_version, set_voting_rules

TREASURY = "treasury.view"
OPENED = ("vault", "realm_settings")  # the treasury's page and the realm's settings, which start for administrators only


def open_pages():
    """Every citizen gets the pages of what all decide on. All may see what public money is spent on and ask those who spend
    it for an account (France, Declaration of the Rights of Man and of the Citizen of 1789, Art. 14 and 15). A page shows
    only what its reader's permissions show, and a change made there becomes a proposal. Given once: a city that takes
    it back later keeps its choice."""
    try:
        pages = realm.call("extension_list", count=500)["extensions"]
    except Exception:  # before Realms GOS 0.9.0 a codex does not see the pages: there the citizens vote on them
        return
    for page in pages:
        access = page["access"] or {}
        profiles, departments = access.get("profiles") or [], access.get("departments") or []
        open_to_all = not profiles and not departments
        if page["id"] in OPENED and not open_to_all and "member" not in profiles:
            profiles = [*profiles, "member"]
            realm.effect("extension_set_access", extension=page["id"], profiles=profiles, departments=departments)


def open_treasury(*more):
    """At the launch, which leaves no administrator: from then on only the citizens can propose what the money is for.
    Members get the view of the treasury and ``more`` in one edit, as it replaces the whole list."""
    has = realm.call("profile_get", profile="member")["allowed_to"]
    gets = [p for p in (TREASURY, *more) if p not in has]
    if gets:
        realm.effect("profile_edit", profile="member", allowed_to=[*has, *gets])
    open_pages()


@hook
def init(args):
    """In a new city, the voting rules and the helpers' seats. A city launched on version 1, with a Congress and
    departments, or on another codex keeps them until its citizens vote them away: the codex takes no office from anybody.
    It gets the citizens' vote where they had none, their view of the treasury, the monthly salaries and fees, the follow-up
    of late payments, and the deposit before the vote for who joins from now on."""
    launched, keeps = realm.stage != "setup", older()
    name_and_registration(NAME)
    if not keeps:
        set_voting_rules()
        create_departments()
    remember_version(older=keeps, open=True)
    if launched and not remembered().get("open"):
        open_treasury(*([] if remembered().get("departments") else ["resolution.query", *VOTING]))
    else:
        let_members("proposal.create", "proposal.vote")
    if launched:
        vote_together()
        start_counting()
        if not keeps:  # there, Economy bills the taxes
            start_taxes()
    if realm.stage in BILLING:
        start_billing()
        start_payroll()
        start_collecting()
    return {"codex": "syntropia"}
