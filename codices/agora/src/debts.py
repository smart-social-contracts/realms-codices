"""Who does not pay their taxes and fees: a surcharge first, then their rights as a member, until they pay."""

# In steps, so that nobody is punished for an oversight:
# 1. An invoice is due 30 days after it is sent (`membership.invoice_validity_days`).
# 2. Unpaid by then, it takes one surcharge of 5 % (Spain, Ley General Tributaria Art. 28.2, whose 10 and 20 % for later
#    payers are left out; Germany adds 1 % a month, Abgabenordnung § 240).
# 3. Unpaid 30 days later, the member is suspended: no vote in the realm's votes and no new office, until they pay. The
#    surcharge is part of the debt (Spain, Ley General Tributaria Art. 58.2), so one left unpaid does the same. A
#    penalty is not part of it (Art. 58.3, on tax penalties); a court's fine is the court's to enforce.
# 4. If the realm pays them a salary, part of it pays the debt (see payroll.py).
#
# Step 3 is not taken from a country. In Spain only a final judgment takes the vote away (Ley Orgánica 5/1985, Art. 3), and
# the United States forbid it for unpaid taxes in federal elections (Constitution, 24th Amendment). It is by rule, the same
# for everyone, and nobody decides it case by case. An officer keeps the office they hold, and their vote in it.
#
# To dispute an invoice does not stop these steps, as an objection does not by itself in Germany (Abgabenordnung § 361).
#
# Parliament sets the number of each step (`parameters` in the manifest), within limits: a surcharge of 20 % at most (Spain,
# Art. 28.4) and, not taken from a country, at least 15 days to pay (Spain gives 20 or more, Art. 62.2) and at most ten
# years until step 3; 0 days of it suspends nobody.

from ggg_sdk import hook, realm

from .settings import BILLING, DASHBOARD, DAY, EVERY

ROUND = 20  # invoices a step looks for in a run and reads at a time, so it acts on less than twice as many
PAGES = 50  # times a step reads in a run: with more, a realm of many debts would pass the limit of one message
TAXES = ["membership", "registration", "TaxDeclaration"]
DEBTS = TAXES + ["surcharge"]
DEBT = "debt"  # the reason of a suspension that ends with the payment; another one is not this codex's to end


def start_collecting():
    realm.schedule(collect_taxes, EVERY)


@hook
def collect_taxes(args):
    """The next batch of each step. The realm learns of a payment only when it asks the ledger, so it asks before it calls an
    invoice overdue, before it suspends a member (they are suspended in the run after) and, while they are, again."""
    if realm.stage not in BILLING:
        return {"skipped": realm.stage}
    places = dict(realm.memory.get("debts") or {})
    days, percent = realm.setting("taxes.suspend_after_days", 30), realm.setting("taxes.surcharge_percent", 5)
    limit = realm.now - days * DAY
    asked = places.get("asked") or {} if days > 0 else {}
    to_suspend = [payer for payer in sorted(asked) if still_owes(payer, asked[payer], limit)]
    to_surcharge = batch(places, "surcharge", "overdue", realm.now, kinds=TAXES, surcharged=False) if percent > 0 else []
    late = batch(places, "late", "overdue", limit, kinds=DEBTS, payer_status="active") if days > 0 else []
    late = [i for i in late if i["payer"] not in to_suspend]
    places["asked"] = {i["payer"]: [j["id"] for j in late if j["payer"] == i["payer"]] for i in late}
    to_ask = (late + batch(places, "due", "pending", realm.now)
              + batch(places, "suspended", "overdue", realm.now, kinds=DEBTS, payer_status="suspended"))
    realm.remember({**realm.memory, "debts": places})
    for payer in to_suspend:
        suspend(payer[len("User:"):])
    for i in to_surcharge:
        surcharge(i, percent)
    for i in to_ask:
        realm.effect("invoice_refresh", invoice=i["id"])
    return {}


def batch(places, step, status, before, **filters):
    """The next unpaid invoices due before ``before``. ``step`` goes on from where it stopped in the last run, and after the
    last invoice from the first one again: old debts nobody pays do not hide the new ones."""
    found, cursor = [], places.get(step) or 1
    for _ in range(PAGES):
        page = realm.call("invoice_due_list", **dict(filters, status=status, due_before=before, count=ROUND, **{"from": cursor}))
        found += page["invoices"]
        cursor = page.get("next")
        if not cursor or len(found) >= ROUND:
            break
    places[step] = cursor
    return found


def debts_of(payer, status, before):
    return [i["id"] for i in realm.every("invoice_due_list", "invoices", payer=payer, status=status, due_before=before,
                                         kinds=DEBTS)]


def still_owes(payer, asked, limit):
    """Whether one of the invoices ``asked`` about in the last run is unpaid and its payer a member in good standing."""
    return (bool(set(asked) & set(debts_of(payer, "overdue", limit)))
            and realm.call("member_standing", user=payer[len("User:"):])["status"] == "active")


def surcharge(invoice, percent):
    amount = max(1, int(int(invoice["amount"]) * percent / 100))
    realm.effect("invoice_surcharge", invoice=invoice["id"], amount=amount,
                 due_at=realm.now + int(realm.setting("membership.invoice_validity_days", 30) * DAY))
    if invoice["payer"].startswith("User:"):
        realm.notify(invoice["payer"][len("User:"):], "A payment is late",
                     "Invoice %s is past its due date and takes a surcharge of %s %%. If it stays unpaid your membership "
                     "may be suspended: no vote and no new office until you pay." % (invoice["id"], percent),
                     "billing", DASHBOARD)


def suspend(user):
    realm.effect("user_set_status", user=user, status="suspended", reason=DEBT)
    realm.notify(user, "Your membership is suspended",
                 "You have taxes or fees long overdue. You cannot vote or take a new office until you pay them; your "
                 "rights come back by themselves when you do.", "billing", DASHBOARD)


@hook
def on_invoice_paid(args):
    """The rights come back with the payment of the last late invoice."""
    kind, _, user = args["payer"].partition(":")
    if kind != "User" or args["reason"].partition(":")[0] not in DEBTS:
        return {}
    standing = realm.call("member_standing", user=user)
    if (standing["status"], standing["reason"]) != ("suspended", DEBT):
        return {}
    # One past its date is late, whether the realm has called it overdue yet or not.
    if debts_of(args["payer"], "overdue", realm.now) or debts_of(args["payer"], "pending", realm.now):
        return {"still": "in debt"}
    realm.effect("user_set_status", user=user, status="active")
    realm.notify(user, "Your membership is active again", "Thank you: your payment has arrived.", "billing", DASHBOARD)
    return {"restored": user}


@hook
def check_appointment(args):
    if args["status"] == "suspended" and args["reason"] == DEBT:
        return {"refuse": "%s has taxes or fees long overdue and takes no office until they are paid" % args["user"]}
    return {}
