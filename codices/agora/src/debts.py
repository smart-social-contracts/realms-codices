"""Who does not pay their taxes and fees: a surcharge first, then their rights as a member, until they pay."""

# In steps, so that nobody is punished for an oversight:
# 1. An invoice is due 30 days after it is sent (`membership.invoice_validity_days`).
# 2. Unpaid by then, it takes one surcharge of 5 % (Spain, Ley General Tributaria Art. 28.2, whose 10 and 20 % for later
#    payers are left out; Germany adds 1 % a month, Abgabenordnung § 240).
# 3. Unpaid 30 days later, the member is suspended: no vote in the realm's votes and no new office, until they pay.
# 4. If the realm pays them a salary, part of it pays the debt (see payroll.py).
#
# Step 3 is not taken from a country. In Spain only a final judgment takes the vote away (Ley Orgánica 5/1985, Art. 3), and
# the United States forbid it for unpaid taxes in federal elections (Constitution, 24th Amendment). It is by rule, the same
# for everyone, and nobody decides it case by case. An officer keeps the office they hold, and their vote in it.
#
# Parliament sets the number of each step (`parameters` in the manifest); 0 days of step 3 suspends nobody.

from ggg_sdk import hook, realm

from .settings import BILLING, DASHBOARD, EVERY

ROUND = 20  # invoices of each step in a round
PAGES = 20  # pages of invoices a step reads in a round
DAY = 86400
TAXES = ["membership", "registration", "TaxDeclaration"]  # a court's fine is the court's to enforce
DEBT = "debt"  # the reason of a suspension that ends with the payment; another one is not this codex's to end


def start_collecting():
    realm.schedule(collect_taxes, EVERY)


@hook
def collect_taxes(args):
    """The next batch of each step."""
    if realm.stage not in BILLING:
        return {"skipped": realm.stage}
    # The realm learns of a payment when it asks the ledger, and only then calls an invoice overdue.
    for i in due("pending", realm.now):
        realm.effect("invoice_refresh", invoice=i["id"])
    percent = realm.setting("taxes.surcharge_percent", 5)
    if percent > 0:
        for i in due("overdue", realm.now, kinds=TAXES, surcharged=False):
            surcharge(i, percent)
    days = realm.setting("taxes.suspend_after_days", 30)
    if days > 0:
        late = due("overdue", realm.now - days * DAY, kinds=TAXES, payer_status="active")
        for payer in sorted({i["payer"] for i in late}):
            suspend(payer[len("User:"):])
    return {}


def due(status, before, **filters):
    """Up to a batch of the unpaid invoices due before ``before``."""
    found, cursor = [], 1
    for _ in range(PAGES):
        page = realm.call("invoice_due_list", **dict(filters, status=status, due_before=before, count=500, **{"from": cursor}))
        found += page["invoices"]
        cursor = page.get("next")
        if not cursor or len(found) >= ROUND:
            break
    return found[:ROUND]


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
    """The rights come back with the last overdue payment."""
    kind, _, user = args["payer"].partition(":")
    if kind != "User" or args["reason"].partition(":")[0] not in TAXES + ["surcharge"]:
        return {}
    standing = realm.call("member_standing", user=user)
    if (standing["status"], standing["reason"]) != ("suspended", DEBT):
        return {}
    if any(True for _ in realm.every("invoice_due_list", "invoices", payer=args["payer"], status="overdue",
                                     due_before=realm.now, kinds=TAXES + ["surcharge"])):
        return {"still": "in debt"}
    realm.effect("user_set_status", user=user, status="active")
    realm.notify(user, "Your membership is active again", "Thank you: your payment has arrived.", "billing", DASHBOARD)
    return {"restored": user}


@hook
def check_appointment(args):
    if args["status"] == "suspended" and args["reason"] == DEBT:
        return {"refuse": "%s has taxes or fees long overdue and takes no office until they are paid" % args["user"]}
    return {}
