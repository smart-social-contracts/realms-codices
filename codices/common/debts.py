"""Who does not pay their taxes and fees: a surcharge first, and for a fee then their rights as a member, until they pay."""

# In steps, so that nobody is punished for an oversight:
# 1. An invoice is due 30 days after it is sent (`membership.invoice_validity_days`).
# 2. Unpaid by then, it takes one surcharge of 5 % (Spain, Ley General Tributaria Art. 28.2, whose 10 and 20 % for later
#    payers are left out; Germany adds 1 % a month, Abgabenordnung § 240).
# 3. Unpaid 30 days later, the member is suspended: no vote in the realm's votes and no new office, until they pay. The
#    surcharge is part of the debt (Spain, Ley General Tributaria Art. 58.2), so one left unpaid does the same. A
#    penalty is not part of it (Art. 58.3, on tax penalties); a court's fine is the court's to enforce.
# 4. If the realm pays them a salary, part of it pays the debt (see payroll.py).
#
# Step 3 is for what this codex billed itself: its fees and its surcharges on them. It remembers those invoices and their
# amounts (`billed`), and its own bill starts the clock. It cannot read whether a tax was declared or assessed, so a tax
# takes steps 2 and 4 only: the realm may vote on the rest.
#
# Step 3 is not taken from a country. In Spain only a final judgment takes the vote away (Ley Orgánica 5/1985, Art. 3), and
# the United States forbid it for unpaid taxes in federal elections (Constitution, 24th Amendment). It is by rule, the same
# for everyone, and nobody decides it case by case. An officer keeps the seat they hold, but does not act or vote in it
# until they pay: the realm takes that from every suspended member.
#
# To dispute an invoice does not stop these steps, as an objection does not by itself in Germany (Abgabenordnung § 361).
#
# The body that `parameters` in the manifest names sets the number of each step, within limits: a surcharge of 20 % at most (Spain,
# Art. 28.4) and, not taken from a country, at least 15 days to pay (Spain gives 20 or more, Art. 62.2) and at most ten
# years until step 3; 0 days of it suspends nobody.

from ggg_sdk import hook, realm

from .settings import BILLING, DASHBOARD, DAY, EVERY

ROUND = 20  # payers a step looks for in a run and invoices it reads at a time; it acts on less than twice as many invoices
PAGES = 50  # times a step reads in a run: with more, a realm of many debts would pass the limit of one message
TAXES = ["membership", "registration", "TaxDeclaration"]
DEBTS = TAXES + ["surcharge"]
KEPT = 7000  # characters of what this codex billed, of the 16,000 it may remember in all
DEBT = "debt"  # the reason of a suspension that ends with the payment; another one is not this codex's to end
DEPOSIT = "deposit"  # the reason of the invoice, and of the wait that ends with its payment, where a codex asks for one
NO_OFFICE = {DEBT: "has fees or surcharges long overdue and takes no office until they are paid",
             DEPOSIT: "takes no office before the deposit is paid"}


def start_collecting():
    realm.schedule(collect_taxes, EVERY)


def bill(users, fee, reason):
    """An invoice of ``fee`` for each of ``users``. Returns all that is ``billed`` with them, to remember in this message."""
    days = realm.setting("membership.invoice_validity_days", 30)
    made = [realm.invoice(user, fee, reason, days)["invoice"] for user in users]
    return billed() + ([[made[0], made[-1], realm.units(fee)]] if made else [])


def billed():
    """What this codex billed and does not know to be paid, the oldest first: runs ``[first, last, amount]`` of invoices by
    their numbers. Past KEPT the shortest run goes, and suspends nobody any more."""
    runs = []
    for first, last, amount in realm.memory.get("billed") or []:
        first, last = place_of(first), place_of(last)
        if first and last and runs and runs[-1][1:] == [first - 1, amount]:
            runs[-1][1] = last
        elif first and last:
            runs.append([first, last, amount])
    while len(str(runs)) > KEPT:
        runs.remove(min(runs, key=lambda run: run[1] - run[0]))
    return runs


def place_of(invoice):
    """12 of ``INV-12``, and 0 of an invoice that the realm did not make."""
    digits = str(invoice).rpartition("-")[2]
    return int(digits) if digits.isdigit() else 0


def vouched(invoice, runs):
    """Whether ``invoice`` is one of ``runs`` and asks for no more than this codex billed. Found by halving."""
    place, low, high = place_of(invoice["id"]), 0, len(runs)
    while low < high:
        middle = (low + high) // 2
        low, high = (low, middle) if place <= runs[middle][1] else (middle + 1, high)
    return low < len(runs) and runs[low][0] <= place and int(invoice["amount"]) <= runs[low][2]


@hook
def collect_taxes(args):
    """The next batch of each step. The realm learns of a payment only when it asks the ledger, so it asks before it calls an
    invoice overdue, before it suspends a member (they are suspended in the run after) and, while they are, again."""
    if realm.stage not in BILLING:
        return {"skipped": realm.stage}
    places = dict(realm.memory.get("debts") or {})
    answered = places.pop("answered", None) or {}
    places.pop("asked", None)  # as 2.0.0 kept it
    days, percent = realm.setting("taxes.suspend_after_days", 30), realm.setting("taxes.surcharge_percent", 5)
    limit, runs = realm.now - days * DAY, billed()
    to_suspend = [payer for payer in sorted(answered) if days > 0 and still_owes(payer, answered[payer], limit, runs)]
    to_surcharge = batch(places, "surcharge", "overdue", realm.now, kinds=TAXES, surcharged=False) if percent > 0 else []
    late = batch(places, "late", "overdue", limit, runs, kinds=DEBTS, payer_status="active") if days > 0 else []
    late = [i for i in late if i["payer"] not in to_suspend]
    suspended = batch(places, "suspended", "overdue", realm.now, kinds=DEBTS, payer_status="suspended")
    due = batch(places, "due", "pending", realm.now) + suspended
    extra = [surcharge(i, percent) for i in to_surcharge]
    extra = [e for i, e in zip(to_surcharge, extra) if vouched(i, runs)]
    realm.remember({**realm.memory, "debts": places, "billed": runs + extra})
    for payer in to_suspend:
        suspend(payer[len("User:"):])
    for payer in sorted({i["payer"] for i in suspended}):
        restore(payer, runs)
    for i in to_surcharge:
        warn(i, percent, vouched(i, runs))
    # The next run suspends only for what the ledger answers in this one: a refresh that fails has no ``checked``.
    answered = {i["payer"]: {} for i in late}
    for i in late:
        answered[i["payer"]][i["id"]] = realm.effect("invoice_refresh", invoice=i["id"])["checked"]
    realm.effect("codex_remember", part="debts", memory={**places, "answered": answered})
    for i in due:
        realm.effect("invoice_refresh", invoice=i["id"])
    return {}


def batch(places, step, status, before, runs=None, **filters):
    """The next unpaid invoices due before ``before``, of ``runs`` only if it gets them. ``step`` goes on from where it
    stopped in the last run, and after the last invoice from the first one again: old debts nobody pays do not hide the
    new ones. It looks for ROUND payers, however many invoices each has, or for ROUND invoices where it asks for one payer."""
    found, counted, cursor = [], set(), places.get(step) or 1
    for _ in range(PAGES):
        page = realm.call("invoice_due_list", **dict(filters, status=status, due_before=before, count=ROUND, **{"from": cursor}))
        more = [i for i in page["invoices"] if runs is None or vouched(i, runs)]
        found += more
        counted.update(i["id" if "payer" in filters else "payer"] for i in more)
        cursor = page.get("next")
        if not cursor or len(counted) >= ROUND:
            break
    places[step] = cursor
    return found if len(found) < 2 * ROUND else shared(found)


def shared(invoices):
    """Fewer than twice ROUND of ``invoices``: one of each payer, then a second of each who has more, and so on. Which of a
    payer's comes first changes with the time of the run, so that each has its turn."""
    taken, ranked = {}, []
    for i in sorted(invoices, key=lambda i: (place_of(i["id"]) + realm.now) ** 2 % 9973):  # a prime, so in no pattern
        taken[i["payer"]] = taken.get(i["payer"], 0) + 1
        ranked.append((taken[i["payer"]], len(ranked), i))
    return [i for _, _, i in sorted(ranked)[:2 * ROUND - 1]]


def debts_of(payer, status, before, runs):
    places = {"payer": runs[0][0] if runs else 1}
    return [i["id"] for i in batch(places, "payer", status, before, runs, payer=payer, kinds=DEBTS)]


def still_owes(payer, answered, limit, runs):
    """Whether an invoice the ledger ``answered`` about in the last run is unpaid and its payer a member in good standing."""
    return (any(answered.get(i) == "1" for i in debts_of(payer, "overdue", limit, runs))
            and realm.call("member_standing", user=payer[len("User:"):])["status"] == "active")


def surcharge(invoice, percent):
    """Bill the surcharge. Returns the run of that one invoice."""
    amount = max(1, int(int(invoice["amount"]) * percent / 100))
    extra = realm.effect("invoice_surcharge", invoice=invoice["id"], amount=amount,
                         due_at=realm.now + int(realm.setting("membership.invoice_validity_days", 30) * DAY))["surcharge"]
    return [extra, extra, amount]


def warn(invoice, percent, suspends):
    if invoice["payer"].startswith("User:"):
        realm.notify(invoice["payer"][len("User:"):], "A payment is late",
                     "Invoice %s is past its due date and takes a surcharge of %s %%." % (invoice["id"], percent)
                     + (" If it stays unpaid your membership may be suspended: no vote and no office until you pay."
                        if suspends else ""), "billing", DASHBOARD)


def suspend(user):
    realm.effect("user_set_status", user=user, status="suspended", reason=DEBT)
    realm.notify(user, "Your membership is suspended",
                 "You have fees or surcharges long overdue. You cannot vote, take a new office or act in the one you hold "
                 "until you pay them; your rights come back by themselves when you do.", "billing", DASHBOARD)


def restore(payer, runs):
    """The rights come back once nothing is late of what this codex billed."""
    user = payer[len("User:"):]
    standing = realm.call("member_standing", user=user)
    if (standing["status"], standing["reason"]) != ("suspended", DEBT):
        return {}
    # One past its date is late, whether the realm has called it overdue yet or not.
    if debts_of(payer, "overdue", realm.now, runs) or debts_of(payer, "pending", realm.now, runs):
        return {"still": "in debt"}
    realm.effect("user_set_status", user=user, status="active")
    realm.notify(user, "Your membership is active again", "No late fee or surcharge suspends it any more.", "billing",
                 DASHBOARD)
    return {"restored": user}


def settle(args):
    """What a codex does when an invoice is paid. The rights come back with the payment of the last late invoice. What is paid is not remembered, but in a long run."""
    if not args["payer"].startswith("User:") or args["reason"].partition(":")[0] not in DEBTS:
        return {}
    place, before = place_of(args["invoice"]), billed()
    runs = [run for run in before if run[:2] != [place, place]]
    if runs != before:
        realm.effect("codex_remember", part="billed", memory=runs)
    return restore(args["payer"], runs)


@hook
def check_appointment(args):
    if args["status"] == "suspended" and args["reason"] in NO_OFFICE:
        return {"refuse": "%s %s" % (args["user"], NO_OFFICE[args["reason"]])}
    return {}
