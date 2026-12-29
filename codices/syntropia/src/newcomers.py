"""How somebody becomes a citizen, and where they live."""

# 1. A registrar checks who they are, in person or by their documents, and gives them an invitation. The city elects the
#    registrars. One person, one vote: without the check, whoever pays more deposits would have more votes.
# 2. They join with it, and wait: they can read, pay and bring a dispute, but not vote, propose or hold a seat.
# 3. They pay the deposit (a house in a zone), and vote from the next proposal on.
#
# Not taken from a country: a new city has no population, so it asks for a commitment. Switzerland and most countries let
# nobody pay for the vote; a city that agrees sets the deposit to 0, and an invitation is then enough.

from ggg_sdk import hook, realm

from .debts import DEPOSIT
from .launch import arrives
from .settings import DASHBOARD, fee

NAME = "Syntropia"


@hook
def on_user_register(args):
    user, deposit = args["user"], fee("deposit")
    if not arrives(user):  # a citizen who used another invitation
        return {}
    if deposit <= 0 or not realm.currency:  # a city that has named no currency yet, as in setup: nobody waits for a bill
        realm.notify(user, "Welcome to " + NAME, "You are a citizen of **%s**: any citizen can propose, and all decide. The "
                     "**AI Assistant** can guide you." % NAME, "welcome", DASHBOARD)
        return {}
    invoice = realm.invoice(user, deposit, DEPOSIT, realm.setting("membership.invoice_validity_days", 30))
    realm.effect("user_set_status", user=user, status="suspended", reason=DEPOSIT)
    realm.notify(user, "Welcome to " + NAME,
                 "One step is left to become a citizen of **%s**: **pay your deposit** (%s), `%s %s`, in the *Invoices* "
                 "section. From then on you vote and propose like everybody else. The **AI Assistant** can guide you."
                 % (NAME, realm.setting("lifecycle.deposit_label", "a house in a zone"), deposit, realm.currency),
                 "welcome", DASHBOARD)
    return {"invoice": invoice["invoice"]}


def admit(payer):
    """The deposit is paid. Whom a judge or a vote suspended for something else stays suspended."""
    kind, _, user = payer.partition(":")
    standing = realm.call("member_standing", user=user) if kind == "User" else {}
    if (standing.get("status"), standing.get("reason")) != ("suspended", DEPOSIT):
        return {}
    realm.effect("user_set_status", user=user, status="active")
    realm.notify(user, "You are a citizen of " + NAME, "Your deposit has arrived. You can propose, and you vote from the "
                 "next proposal on.", "welcome", DASHBOARD)
    return {"admitted": user}


@hook
def assign_quarter(args):
    """The home quarter of a joiner: the preferred one if it has room, else the least populated one.

    args: {user, preferred, quarters: [{id, name, population}]}; `quarter.max_population` 0 means unlimited.
    """
    quarters, wanted, cap = args["quarters"], args.get("preferred"), realm.setting("quarter.max_population", 0)
    chosen = [q for q in quarters if wanted and wanted in (q["id"], q.get("name"))]
    if wanted and not chosen:
        raise ValueError("quarter '%s' is not among the active quarters" % wanted)
    q = chosen[0] if chosen else min(quarters, key=lambda q: q.get("population", 0))
    if cap and q.get("population", 0) >= cap:
        raise ValueError("quarter '%s' is full (%d/%d)" % (q.get("name") or q["id"], q["population"], cap))
    return {"quarter": q["id"]}
