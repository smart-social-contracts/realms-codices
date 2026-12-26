"""Syntropia: a greenfield smart city built from scratch.

New citizens pay a deposit (a house in a zone) and submit Know-Your-Citizen data before go-live, which the
Citizenship & Identity department reviews. Joiners are placed in the least populated quarter.

No step depends on an outside service: a ZK passport verifier is an extension a realm may add, not a door every
citizen must pass through. The realm itself does not gate membership on any of these steps; they are what the city
asks of its citizens.
"""

from ggg_sdk import hook, realm

NAME = "Syntropia"
DASHBOARD = "/extensions/member_dashboard"


@hook
def init(args):
    """Enforce the codex's registration policy, then seed departments, positions and courts (idempotent).

    Citizens join by invitation: the realm makes whoever joins an active member who votes at once, and it does not yet
    hold membership back for the deposit and the identity check, so an open registration would let anyone vote."""
    wanted = {"open_registration": realm.setting("onboarding.registration.open_registration", False)}
    if not realm.info.get("name"):
        wanted["name"] = NAME
    if any(realm.info.get(k) != v for k, v in wanted.items()):
        realm.configure(**wanted)
    realm.seed()
    if realm.stage != "setup":
        vote_together()
    return {"codex": "syntropia"}


def vote_together():
    """What the whole city decides goes to a vote of its citizens. A realm starts with a root department that one person
    may decide for (1 of 1), as its founder does in setup; left so, any one member of Congress would change the voting
    rules alone. The votes are counted by the realm's own rules. The people vote on the laws themselves, as in Switzerland
    (Federal Constitution Art. 136, 140 and 141). A stricter rule that the city set stays."""
    rule = realm.call("department_get", department="Administration")["department"]["policy"] or {}
    if int(rule.get("n", 1)) > 1 or rule.get("quorum") or rule.get("veto"):
        return
    realm.effect("department_set_policy", department="Administration", m=2, n=2)


@hook
def on_user_register(args):
    """The deposit invoice and the steps to citizenship."""
    user = args["user"]
    deposit = realm.setting("fees.deposit", realm.setting("lifecycle.deposit_amount", 0.01))
    label = realm.setting("lifecycle.deposit_label", "a house in a zone")
    invoice = realm.invoice(user, deposit, "deposit", realm.setting("membership.invoice_validity_days", 30))
    realm.notify(user, "Welcome to %s!" % NAME,
                 "Welcome to **%s**, a brand-new sovereign smart city. To become an active citizen, complete "
                 "two steps:\n\n1. **Pay your deposit** (%s): `%s %s` from the *Invoices* section\n2. **Submit "
                 "your Know-Your-Citizen data** before the city goes live: enter it on your *Account* page and "
                 "share it with the *Citizenship & Identity* department, which reviews it\n\nIf this city offers *Passport Verification*, "
                 "you can also prove your identity there with a ZK passport. The **AI Assistant** can guide you "
                 "through every step." % (NAME, label, deposit, realm.currency), "welcome", DASHBOARD)
    return {"invoice": invoice["invoice"]}


# Everyone who is a citizen at beta gets their invoice and is asked for their identity. The realm does it a page of citizens
# at a time, a message each: one message does not bear a few hundred, and the vote to enter beta would be undone with it.
PAGE = 100  # citizens in a run
BILLING = ("beta", "production")


@hook
def on_stage_change(args):
    """From the launch on, the whole city decides by a vote. Entering beta: membership invoices, payroll, and every citizen is asked for their real identity."""
    vote_together()
    if args.get("stage") != "beta":
        return {"skipped": args.get("stage")}
    realm.remember({**realm.memory, "billing": {"next": 1, "last": last_citizen()}})
    realm.schedule(bill_beta)
    realm.run_payroll("beta")  # last: a payment calls the ledger, which ends the message
    return {}


@hook
def bill_beta(args):
    """The membership invoice of the next page of those who were citizens at beta, and the request for their identity."""
    places = realm.memory.get("billing") or {}
    fee = realm.setting("fees.monthly_membership") or realm.setting("fees.registration", 0)
    if not places.get("next") or realm.stage not in BILLING:
        return {"more": False}
    citizens, after = next_citizens(places)
    # In the message that bills them: a run the realm cannot finish leaves neither, and the next one bills the same page.
    realm.remember({**realm.memory, "billing": {**places, "next": after}})
    for u in citizens:
        if u.get("status") != "active":
            continue
        if fee > 0 and "admin" not in u.get("profiles", []):
            realm.invoice(u["id"], fee, "membership", realm.setting("membership.invoice_validity_days", 30))
            realm.notify(u["id"], "Tax / membership fee due",
                         "The city has entered **beta**: taxes and fees are now active. Please settle your membership "
                         "invoice (`%s %s`) in the *Invoices* section." % (fee, realm.currency), "billing", DASHBOARD)
        realm.notify(u["id"], "Submit your identity",
                     "**%s** has entered **beta**. Citizens must now submit their actual identity (name and "
                     "document reference) to the *Citizenship & Identity* department, even if you proved it "
                     "anonymously with a ZK passport." % NAME, "identity", DASHBOARD)
    return {"more": bool(after)}


def next_citizens(places):
    """The citizens of the next page, and where the one after it starts, or None after the ``last`` one."""
    page = realm.call("user_list", count=PAGE, **{"from": places["next"]})
    after, end = page.get("next"), places["last"] + 1
    if after and after <= places["last"]:
        return page["users"], after
    late = {u["id"] for u in realm.call("user_list", count=PAGE, **{"from": end})["users"]}  # they joined after beta
    return [u for u in page["users"] if u["id"] not in late], None


def last_citizen():
    """The place of the newest citizen in the list of members, found by halving: to read them all takes too long."""
    def any_from(place):
        return bool(realm.call("user_list", count=1, **{"from": place})["users"])

    low, high = 0, 1  # a citizen at ``low`` or after it, none from ``high`` on
    while any_from(high):
        low, high = high, high * 2
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if any_from(middle) else (low, middle)
    return low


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
