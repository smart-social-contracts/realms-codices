"""What happens when the realm starts to bill."""

# Everyone who is a member at beta gets their invoice and a notice of it. The realm does it a page of members at a time, a
# message each: one message does not bear a few hundred members, and the vote to enter beta would be undone with it.

from ggg_sdk import hook, realm

from .debts import bill, start_collecting
from .payroll import start_payroll
from .settings import BILLING, DASHBOARD, EVERY, fee, since_billing, vote_together

PAGE = 100  # members billed in a run


def membership_fee():
    return fee("monthly_membership", realm.setting("fees.registration", 0))


def enter(stage):
    """From the launch on, the whole realm decides by a vote. Entering beta: every citizen gets a membership invoice and
    salaries and the follow-up of late payments start."""
    vote_together()
    if stage != "beta":
        return {"skipped": stage}
    if membership_fee() > 0 or every_month():  # a fee that is 0 now may be raised later
        realm.effect("codex_remember", part="billing", memory=first_page())
        start_billing()
    start_payroll()
    start_collecting()
    return {}


def start_billing():
    realm.schedule(bill_beta, EVERY)


def every_month():
    """Whether the codex bills the fee every month (`fees.every_month` in its manifest), or only once, at beta."""
    return realm.setting("fees.every_month", False)


def first_page():
    places = {"next": 1, "last": last_member()}
    return {**places, "month": realm.today[:7]} if every_month() else places


@hook
def bill_beta(args):
    """The membership invoice of the next page of those who were members at beta or, where the fee is for every month, when
    the month began. Whoever joins later has the invoice of who joins instead."""
    places, due_each, start = realm.memory.get("billing") or {}, membership_fee(), since_billing()[:7]
    if realm.stage not in BILLING:
        return {"more": False}
    if due_each > 0 and every_month() and not places.get("next") and places.get("month", start) != realm.today[:7]:
        places = first_page()
    if not places.get("next"):
        return {"more": False}
    members, after = next_members(places)
    due = [u["id"] for u in members if due_each > 0 and u.get("status") == "active" and "admin" not in u.get("profiles", [])]
    # In the message that bills them: a run the realm cannot finish leaves neither, and the next one bills the same page.
    # The invoices come first, one after the other, so that their numbers make one run.
    realm.remember({**realm.memory, "billed": bill(due, due_each, "membership"), "billing": {**places, "next": after}})
    for user in due:
        realm.notify(user, "Tax / membership fee due",
                     ("The realm has entered **beta**: taxes and fees are now active." if places.get("month", start) == start
                      else "This is the membership fee of a new month.")
                     + " Please settle your membership invoice (`%s %s`) in the *Invoices* section."
                     % (due_each, realm.currency), "billing", DASHBOARD)
    return {"more": bool(after)}


def next_members(places):
    """The members of the next page, and where the one after it starts, or None after the ``last`` one."""
    page = realm.call("user_list", count=PAGE, **{"from": places["next"]})
    after, end = page.get("next"), places["last"] + 1
    if after and after <= places["last"]:
        return page["users"], after
    late = {u["id"] for u in realm.call("user_list", count=PAGE, **{"from": end})["users"]}  # they joined after beta
    return [u for u in page["users"] if u["id"] not in late], None


def last_member():
    """The place of the newest member in the list of members, found by halving: to read them all takes too long."""
    def any_from(place):
        return bool(realm.call("user_list", count=1, **{"from": place})["users"])

    low, high = 0, 1  # a member at ``low`` or after it, none from ``high`` on
    while any_from(high):
        low, high = high, high * 2
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if any_from(middle) else (low, middle)
    return low
