# Built from codices/syntropia/src and codices/common by scripts/build_codex.py: edit those files, not this one.
"""Syntropia: a direct democracy, for a new city built from scratch.

Any citizen proposes anything, and all citizens decide. There is no parliament, no government and, from the launch on, no
administrator. Registrars and judges, whom the city elects and removes, work on single cases. What is routine the codex does
by itself: fees, salaries, late payments and the taxes the city has voted.
Newcomers are invited by a registrar who has checked who they are, and vote once their deposit is paid.

Money works as in the other codices (codices/common), whose comments name the countries a rule follows.
"""

from ggg_sdk import hook, key, realm


# --- settings.py ---
# What the other files share.

BILLING = ("beta", "production")
DASHBOARD = "/extensions/member_dashboard"
EVERY = 3600  # seconds between two runs of a scheduled function
DAY = 86400
PERCENT = 1_000_000  # a share is in hundred-millionths
ROOT = "Administration"  # the department every realm starts with, where the whole realm decides

# Three levels, named as the federal courts of the United States, whose constitution sets the Supreme Court and leaves
# the ones below it to Congress (Art. III, section 1). Appeals go from a court to its parent, which comes before it.
COURTS = [
    {"name": "Supreme Court", "level": "supreme", "jurisdiction": "Realm-wide", "scope": "capital"},
    {"name": "Court of Appeals", "level": "appellate", "jurisdiction": "Realm-wide — Appeals", "scope": "capital",
     "parent": "Supreme Court"},
    {"name": "District Court", "level": "first_instance", "jurisdiction": "General", "scope": "quarter",
     "parent": "Court of Appeals"},
]

# What a judge does alone, in the cases of the court where they sit.
JUDGE = ["dispute.view_all", "dispute.accept", "dispute.reject", "dispute.assign", "evidence.evaluate", "resolution.draft",
         "resolution.issue", "resolution.finalize", "resolution.query", "resolution.modify_terms",
         "resolution.link_contract", "appeal.allow", "fine.apply", "nft.freeze", "document.manage", "notification.send"]


def fee(name, otherwise=0):
    """A fee of the manifest, or 0 where it comes to nothing in the realm's currency, which bills no invoice of 0."""
    amount = realm.setting("fees." + name, otherwise)
    return amount if realm.units(amount) > 0 else 0


def price(amount):
    """``amount`` of the manifest as people write it: 0.0000005 ICP, and not 5e-07 ICP."""
    return "%s %s" % (("%.12f" % amount).rstrip("0").rstrip("."), realm.currency)


def remembered():
    """What the codex remembers when it is installed. After the launch, nothing of a realm that had only tried it in setup:
    the realm launched on another codex."""
    tried = realm.stage != "setup" and realm.memory.get("launched") is False
    return {} if tried else realm.memory


def older():
    """When the codex is installed: whether the realm launched without it, or with its version 1. Then it keeps what it had
    until it votes otherwise: what restricts rights does not reach back (CE Art. 9.3), and nobody voted here for what a new
    realm starts with."""
    return bool(remembered().get("older") or realm.stage != "setup" and not remembered().get("departments"))


def name_and_registration(name):
    """The codex's registration policy, and a ``name`` for a realm that has none."""
    wanted = {"open_registration": realm.setting("onboarding.registration.open_registration", False)}
    if not realm.info.get("name"):
        wanted["name"] = name
    if any(realm.info.get(k) != v for k, v in wanted.items()):
        realm.configure(**wanted)


def one_decides(rule):
    """Whether the realm asks for no vote under ``rule``, a department's: what it takes where nobody set one."""
    return int(rule.get("n", 1)) <= 1 and not rule.get("quorum") and not rule.get("veto")


def vote_together():
    """What the whole realm decides goes to a vote of its members. A realm starts with a root department that one person
    may decide for (1 of 1), as its founder does in setup; left so, whoever holds the permission would decide alone.
    The votes are counted by the realm's own rules, not by this one. A people decides by voting (GG Art. 20, CE Art. 23). A stricter rule that the realm set stays."""
    rule = realm.call("department_get", department=ROOT)["department"]["policy"] or {}
    if one_decides(rule):
        realm.effect("department_set_policy", department=ROOT, m=2, n=2)


def since_billing():
    """The date the realm started to bill, or today where it did before the realm kept that date."""
    stages = realm.info.get("stages") or {}
    return min([stages[s] for s in BILLING if s in stages] or [realm.today])


# --- debts.py ---
# Who does not pay their taxes and fees: a surcharge first, and for a fee then their rights as a member, until they pay.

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



ROUND = 20  # invoices a step looks for in a run and reads at a time, so it acts on less than twice as many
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
    new ones."""
    found, cursor = [], places.get(step) or 1
    for _ in range(PAGES):
        page = realm.call("invoice_due_list", **dict(filters, status=status, due_before=before, count=ROUND, **{"from": cursor}))
        found += [i for i in page["invoices"] if runs is None or vouched(i, runs)]
        cursor = page.get("next")
        if not cursor or len(found) >= ROUND:
            break
    places[step] = cursor
    return found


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


# --- departments.py ---
# The city's helpers: registrars and judges. They work on single cases and decide nothing for the city.
#
# There is no parliament and no government: every decision is a vote of all citizens, on what any of them proposes. Swiss
# cantons decide this way in the Landsgemeinde (Glarus, Kantonsverfassung Art. 61; Appenzell Innerrhoden), and so did Athens,
# whose officers carried out what the assembly had voted.
#
# The realm keeps the helpers' seats in two departments. Neither ``decides``, so who sits there, their pay and their number
# are for the whole city, which can remove a helper at any time.

REGISTRY = {
    "name": "Registry",
    "description": "The registrars: they check who somebody is, invite them and keep the register of citizens.",
    "fund": "DEPT-REGISTRY",
    "decides": False,
    # An invitation lets nobody vote before they pay the deposit (see newcomers.py), and carries no seat.
    "permissions": ["invite.manage", "user.view", "user.edit", "identity.review", "attribute.review", "request.decide",
                    "document.manage", "notification.send"],
    "positions": [{"title": "registrar", "headcount": 3, "salary": 3000}],
}
JUSTICE = {
    "name": "Justice",
    "description": "The judges: they rule on disputes between citizens. The city elects and removes them.",
    "fund": "DEPT-JUSTICE",
    "decides": False,
    "permissions": JUDGE,
    "positions": [{"title": "judge", "headcount": 3, "salary": 5000}],
}

DEPARTMENTS = [REGISTRY, JUSTICE]
PAID = [d["name"] for d in DEPARTMENTS] + [  # and those of version 1, which an older city keeps until it votes them away
    "Congress", "Citizenship & Identity", "Defense", "Social Security", "Infrastructure", "Economy"]
HANDS_OVER = True  # at the launch nobody is above the citizens any more, the founder included (see common/launch.py)


# --- payroll.py ---
# The salaries: paid once a month, a batch at a time.

# Everyone is paid at least once a month (Spain, Estatuto de los Trabajadores Art. 29.1). The month is the calendar's, in
# the realm's time zone, and its salaries are paid from its first day, in advance, as Germany pays its officials and judges
# (Bundesbesoldungsgesetz § 3(4)).
#
# A department pays those it has money for and the others as soon as it has more, what is owed of an earlier month
# first. A salary can be claimed for a year (Spain, Estatuto de los Trabajadores Art. 59), so after a year the realm stops
# trying.
#
# Not taken from a country: who starts or leaves in the middle of a month is paid the whole month, and an old month is
# paid at today's salary, the only one the realm keeps.
#
# Part of a salary may pay the employee's own overdue debts to the realm. A share always stays with them (Spain, Ley de
# Enjuiciamiento Civil Art. 607, which takes 30 % of the first part above the minimum wage and nothing below it; the realm
# knows no minimum wage, so the 30 % is of the whole salary).



BATCH = 50  # salaries a department pays at a time, so that thousands do not have to fit in one run
MONTHS = 12  # besides the current one


def start_payroll():
    realm.schedule(pay_salaries, EVERY)


@hook
def pay_salaries(args):
    """Every department pays the next batch of each month it owes: the realm skips those already paid. A vote may have deleted
    a department."""
    if realm.stage not in BILLING:
        return {"skipped": realm.stage}
    months = months_owed(since_billing(), realm.today)
    there = {d["id"] for d in realm.every("department_list", "departments")}
    for month, since, until in months:
        for name in PAID:
            if name in there:
                realm.effect("payroll_run", department=name, period=month, limit=BATCH, since=since, until=until,
                             withhold=int(realm.setting("taxes.withhold_percent", 30) * PERCENT), kinds=DEBTS)
    return {"months": [m[0] for m in months]}


def months_owed(start, today):
    """``(month, since, until)`` of each month from the date ``start`` to ``today``, the oldest first. The first one counts
    from ``start``: whoever left before the realm paid salaries is owed none."""
    first, last = number(start), number(today)
    return [(date(m)[:7], start if m == first else date(m), date(m + 1))
            for m in range(max(first, last - MONTHS), last + 1)]


def number(day):
    return int(day[:4]) * 12 + int(day[5:7]) - 1


def date(month):
    return "%04d-%02d-01" % (month // 12, month % 12 + 1)


# --- billing.py ---
# What happens when the realm starts to bill.

# Everyone who is a member at beta gets their invoice and a notice of it. The realm does it a page of members at a time, a
# message each: one message does not bear a few hundred members, and the vote to enter beta would be undone with it.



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
                     + " Please settle your membership invoice (`%s`) in the *Invoices* section."
                     % price(due_each), "billing", DASHBOARD)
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


# --- growth.py ---
# Critical mass: with enough citizens, the city is asked whether to enter beta, where money starts to flow.

# Not taken from a country, as none has such stages. The codex only asks: any citizen can propose the same before that.



COUNTED = 10  # pages in a run: a big city is counted over several


def start_counting():
    realm.schedule(count_citizens, EVERY)


@hook
def count_citizens(args):
    kept, wanted = realm.memory.get("growth") or {}, realm.setting("lifecycle.critical_mass", 0)
    if realm.stage != "alpha" or kept.get("asked") or wanted <= 0:
        return {}
    place, count = kept.get("from") or 1, kept.get("count") or 0
    for _ in range(COUNTED):
        page = realm.call("user_list", count=PAGE, **{"from": place})
        count += sum(u.get("status") == "active" for u in page["users"])
        place = page.get("next")
        if not place:
            break
    asked = count >= wanted
    if asked:
        realm.effect("proposal_create", title="Enter beta: the city has reached its critical mass",
                     description="The city has %d citizens. In beta the monthly fee, the salaries of its helpers and the "
                                 "taxes it has voted begin." % count,
                     action={"op": "realm_stage_set", "args": {"stage": "beta"}})
    realm.effect("codex_remember", part="growth",
                 memory={"from": place, "count": count if place else 0, "asked": asked})
    return {"citizens": count, "asked": asked}


# --- seats.py ---
# How many of a department's seats must agree.

# More seats need more votes: a majority is of all the seats there are, and in Spain and Germany too it moves with the size
# of the chamber (CE Art. 99, GG Art. 121).
#
# Two rules that come from no country, so that a few people cannot come to decide by taking seats away:
# - fewer seats do not lower the majority: that takes a vote of its own (`department_set_policy`). Until then, a department
#   with too few people for its majority decides nothing, and the one above it does;
# - it is never one person. A realm takes 1 of 1 for no vote at all, so a department of a single seat has to get two votes,
#   which it cannot, and the one above it decides.
#
# A department that ``decides`` nothing, such as judges who only work on cases, has to get one vote more than it has seats:
# the one above it decides on its seats and its money.




def policy(department, seats=None):
    """More than half of the ``seats`` (at first, those the department starts with), or all of them where it says so."""
    n = max(2, seats or sum(p["headcount"] for p in department["positions"]))
    if not department.get("decides", True):
        return {"m": n + 1, "n": n + 1}
    return {"m": n if department.get("unanimous") else n // 2 + 1, "n": n}


def key_of(department, position):
    """The name of a seat, and of the profile with its permissions."""
    return key(department["name"], position["title"])


def seats_of(rule, department):
    """How many seats ``rule`` was made for."""
    return (rule.get("n") or 0) - (not department.get("decides", True))


def ours(rule, department, seats):
    """Whether ``rule`` is the majority the codex sets for the ``seats`` the department has or, some of them taken away,
    had. A department that voted a rule of its own keeps it."""
    n = seats_of(rule, department)
    return n > 0 and n >= seats and rule["m"] == policy(department, n)["m"] and rule.get("threshold_of") != "cast"


def ask_for_majority(department, seats, rule):
    """Ask for a majority of ``seats`` in place of ``rule``, whose quorum and vetoes stay."""
    wanted = policy(department, seats)
    if wanted != {"m": rule.get("m"), "n": rule.get("n")}:
        realm.effect("department_set_policy", department=department["name"], quorum=rule.get("quorum", 0),
                     veto=rule.get("veto", []), **wanted)


@hook
def on_seats_change(args):
    now = args["policy"]
    for d in DEPARTMENTS:
        if d["name"] == args["department"] and ours(now, d, args["before"]) and args["seats"] > seats_of(now, d):
            ask_for_majority(d, args["seats"], now)
    return {}


# --- launch.py ---
# The launch: what the founder decided alone ends, and powers come from the codex's seats only.

# In setup the founder decides alone, gives any role and may try one codex after another. Where a codex hands over
# (HANDS_OVER in its departments):
# - nobody is an administrator any more, the founder included, and a seat gives what the codex says, or nothing if it is
#   not the codex's. Whoever decides from then on can give powers by a vote;
# - an invitation makes a member and gives no role, whatever its maker holds or the founder wrote in it before the launch.
#   One gets an office from the body that appoints to it, as everyone has equal access to it (GG Art. 33.2, CE Art. 23.2).
#
# An invitation to a seat is not of these: the body that appoints to that seat decides on it.



VOTING = ["proposal.create", "proposal.vote", "federal_vote.propose"]  # what a citizen needs to propose and to vote


def launch():
    """What happens once, in the first stage after the setup. Returns whether this is that stage."""
    if realm.memory.get("older") or realm.memory.get("launched"):
        return False
    realm.effect("codex_remember", part="launched", memory=True)
    for user in first_members() if HANDS_OVER else []:
        only_a_member(user)
    named = [d["name"] for d in DEPARTMENTS]
    ours = {key_of(d, p): d["permissions"] for d in DEPARTMENTS for p in d["positions"]}
    for department in realm.every("department_list", "departments"):
        for seat in realm.call("department_get", department=department["id"])["positions"]:
            if department["id"] in named and seat["id"] not in ours and seat["status"] == "frozen" and not seat["filled"]:
                realm.effect("position_close", position=seat["id"])  # of a codex the founder tried before (see updates.py)
            elif HANDS_OVER and seat["status"] != "closed":
                gives_only(seat, ours.get(seat["id"]))
    return True


def first_members():
    """The first 5,000: with more, the launch would pass the limit of one message. The founder is among them."""
    place = 1
    for _ in range(PAGES):
        page = realm.call("user_list", count=PAGE, **{"from": place})
        yield from page["users"]
        place = page.get("next")
        if not place:
            break


def gives_only(seat, permissions):
    """Make ``seat`` give ``permissions``, those of the codex, or nothing where it is not the codex's."""
    profile = seat["id"] if permissions else "member"
    if permissions and set(realm.call("profile_get", profile=profile)["allowed_to"]) != set(permissions):
        realm.effect("profile_edit", profile=profile, allowed_to=permissions)
    if seat["profile"] != profile:
        realm.effect("position_edit", position=seat["id"], profile=profile)


def only_a_member(user):
    """Take every role from ``user``, a row of the list of members, but that of a member."""
    for profile in user.get("profiles", []):
        if profile != "member":
            realm.effect("role_revoke", user=user["id"], profile=profile)


def arrives(user):
    """Whether ``user``, who used an invitation, is new here: a member can use one too, which owes nothing again. After the
    launch, a codex that hands over leaves neither any role, as it cannot tell one that came with it from another."""
    def row(users):
        return next((u for u in users if u["id"] == user), None)

    newest = realm.call("user_list", count=PAGE, **{"from": max(1, last_member() - PAGE + 1)})["users"]
    found = row(newest) or row(realm.every("user_list", "users", count=500)) or {"id": user}
    if HANDS_OVER and realm.stage != "setup":
        only_a_member(found)
    return found.get("joined_at", realm.now) >= realm.now


def let_members(*rights):
    """What members may do besides what a realm lets them at first: read the verdicts, as a judgment is pronounced in public
    (European Convention on Human Rights, Art. 6.1). Given once: a realm that takes it back later keeps its choice.

    And vote, in a realm that launched on another codex and whose members lack one of ``rights``, as Dominion leaves them: in
    this codex the whole realm decides. Only when the realm changes to this codex."""
    has = realm.call("profile_get", profile="member")["allowed_to"]
    gets = [] if remembered().get("verdicts") else ["resolution.query"]
    if realm.stage != "setup" and not remembered().get("departments") and not set(rights) <= set(has):
        gets += VOTING
    if not set(gets) <= set(has):
        realm.effect("profile_edit", profile="member", allowed_to=has + [p for p in gets if p not in has])


# --- newcomers.py ---
# How somebody becomes a citizen, and where they live.

# 1. A registrar checks who they are, in person or by their documents, and gives them an invitation. The city elects the
#    registrars. One person, one vote: without the check, whoever pays more deposits would have more votes.
# 2. They join with it, and wait: they can read, pay and bring a dispute, but not vote, propose or hold a seat.
# 3. They pay the deposit (a house in a zone), and vote from the next proposal on.
#
# Not taken from a country: a new city has no population, so it asks for a commitment. Switzerland and most countries let
# nobody pay for the vote; a city that agrees sets the deposit to 0, and an invitation is then enough.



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
                 "One step is left to become a citizen of **%s**: **pay your deposit** (%s), `%s`, in the *Invoices* "
                 "section. From then on you vote and propose like everybody else. The **AI Assistant** can guide you."
                 % (NAME, realm.setting("lifecycle.deposit_label", "a house in a zone"), price(deposit)),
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


# --- taxes.py ---
# The taxes the city has voted, billed by the codex: no officer assesses them.

# A tax is voted, never set by an office: Switzerland, Federal Constitution Art. 127 (its basis is in the law). So the codex
# bills only what a proposal adopted, from the first vote on. A later policy starts with the next period, as a tax reaches
# back to none that is over (Germany's Constitutional Court, BVerfGE 13, 261).
#
# A tax that citizens declare themselves is billed as they declare it, by the realm.



TAXPAYERS = 50  # billed in a run


def start_taxes():
    realm.schedule(bill_taxes, EVERY)


def period_of(day):
    """The tax period of the date ``day``: its name, which is its year or the first month of as many as
    `taxes.period_months` says, the date it starts and the date the next one does."""
    months, january = int(realm.setting("taxes.period_months", 12)), int(day[:4]) * 12
    start = january + (number(day) - january) // months * months
    return date(start)[:4 if months >= 12 else 7], date(start), date(min(start + months, january + 12))


@hook
def bill_taxes(args):
    kept = realm.memory.get("taxes") or {}
    if not kept.get("voted"):
        latest = realm.call("proposal_list", status="executed", newest_first=True, count=50)["proposals"]
        if not any((p.get("action") or {}).get("op") == "tax_policy_propose" for p in latest):
            return {"voted": False}
        kept = {"voted": True}
        realm.effect("codex_remember", part="taxes", memory=kept)
    (period, start, until), last = period_of(realm.today), kept.get("period")
    if last and start < kept["until"]:  # billed already, at least in part, where the city changed how long a period is
        period, until = last, kept["until"]
    # What the realm answered in the last run, as text: with no number in ``next`` that page was the last one or, with none
    # in ``count`` either, it failed. Then the period starts again: the realm skips whoever is billed for it already.
    going_on = last == period
    after, answered = (str(kept.get(k)).isdigit() and going_on for k in ("next", "count"))
    if realm.stage not in BILLING or answered and not after:
        return {"billed": last}
    billed = realm.effect("tax_assess", period=period, count=TAXPAYERS, **{"from": int(kept["next"]) if after else 1})
    realm.effect("codex_remember", part="taxes",
                 memory={"voted": True, "period": period, "until": until, "next": billed["next"],
                         "count": billed["count"]})
    return {"period": period}


# --- updates.py ---
# What a new version of the codex changes in a realm that already runs an earlier one.

# The realm votes a new version as a whole, so what it changes takes effect, and what it does not change stays as it is.
# What the realm voted for itself in the meantime also stays: a newer general law does not undo a particular decision
# (lex posterior generalis non derogat priori speciali, in Spain, Germany and the other civil law countries).
#
# For that, the codex remembers what its last version set, and changes only what differs from it and still is as it was left.
# A realm whose codex is older than that memory gets the permissions it lacks, and a majority where nobody had set how many
# must agree, which leaves one person to decide.




def create_departments():
    """A department's name is its key: the realm refuses a second one of the same name. ``init`` runs again on every
    install, so those that exist only take what this version changes, and the courts come with Justice."""
    existing = {d["id"]: d for d in realm.every("department_list", "departments")}
    for d in DEPARTMENTS:
        if realm.stage == "setup" and existing.get(d["name"], d).get("description") != d["description"]:
            take_department(d)
        elif d["name"] in existing:
            update_department(d)
        else:
            realm.seed_department({**d, "policy": policy(d)})
            if "parent" in d:
                realm.effect("department_edit", department=d["name"], parent=d["parent"])
    if "Justice" not in existing:
        realm.seed_courts(COURTS, "Department:Justice")


def take_department(d):
    """In setup, make a department that the founder or another codex left under this name what this version says, as nobody
    has voted for the other. Its seats that this version does not have give nothing and pay nothing, and the launch
    closes those with nobody in them: until then the founder can go back to the codex that had them."""
    name = d["name"]
    realm.effect("department_edit", department=name, description=d["description"], parent=d.get("parent", ROOT))
    realm.effect("department_set_policy", department=name, **policy(d))
    there = {p["id"]: p for p in realm.call("department_get", department=name)["positions"] if p["status"] != "closed"}
    for p in d["positions"]:
        seat, now = {"headcount": p["headcount"], "salary": realm.units(p["salary"])}, there.pop(key_of(d, p), None)
        if now is None:
            realm.effect("profile_create", profile=key_of(d, p), allowed_to=d["permissions"])
            realm.effect("position_create", department=name, position=key_of(d, p), title=p["title"],
                         profile=key_of(d, p), **seat)
        else:
            realm.effect("profile_edit", profile=now["id"], allowed_to=d["permissions"])
            seat["headcount"] = max(seat["headcount"], int(now["filled"]))
            realm.effect("position_edit", position=now["id"], profile=now["id"], status="open", **seat)
    for seat in there:
        realm.effect("position_edit", position=seat, profile="member", salary=0, status="frozen")


def definition(d):
    """What this version says of a department, as it is remembered."""
    return {"permissions": d["permissions"], "unanimous": d.get("unanimous", False),
            **({} if d.get("decides", True) else {"decides": False}),
            "seats": {p["title"]: {"headcount": p["headcount"], "salary": realm.units(p["salary"])} for p in d["positions"]}}


def update_department(d):
    old, new = (remembered().get("departments") or {}).get(d["name"]), definition(d)
    found = realm.call("department_get", department=d["name"])
    there = {p["id"]: p for p in found["positions"]}
    before = after = sum(p["headcount"] for p in there.values() if p["status"] != "closed")
    was = old or {**new, "permissions": [], "seats": {}}
    given, taken = set(new["permissions"]) - set(was["permissions"]), set(was["permissions"]) - set(new["permissions"])
    for title in new["seats"]:  # a seat the realm made for itself keeps the permissions it chose
        profile = key(d["name"], title)
        gives = there.get(profile, {}).get("profile")
        if old is None and gives == "member" and there[profile]["status"] != "closed":  # another codex took its powers
            realm.effect("position_edit", position=profile, profile=profile)
        elif gives != profile:
            continue
        has = set(realm.call("profile_get", profile=profile)["allowed_to"])
        if (has | given) - taken != has:
            realm.effect("profile_edit", profile=profile, allowed_to=sorted((has | given) - taken))
    for title, seat in new["seats"].items():
        name, then = key(d["name"], title), was["seats"].get(title)
        now = there.get(name)
        if now is None and then is None:
            realm.effect("profile_create", profile=name, allowed_to=new["permissions"])
            realm.effect("position_create", department=d["name"], position=name, title=title, profile=name, **seat)
            after += seat["headcount"]
        elif now is not None and then is not None and now["status"] != "closed":
            change = {f: seat[f] for f in seat if seat[f] != then[f] and int(now[f]) == then[f]}
            if change.get("headcount", now["filled"]) < now["filled"]:
                del change["headcount"]  # nobody loses an office by it: the realm lowers it when a seat is free
            if change:
                realm.effect("position_edit", position=name, **change)
                after += change.get("headcount", now["headcount"]) - now["headcount"]
    for title in was["seats"]:
        now = there.get(key(d["name"], title))
        if title not in new["seats"] and now is not None and now["status"] != "closed" and not now["filled"]:
            realm.effect("position_close", position=now["id"])
            after -= now["headcount"]
    rule = found["department"]["policy"] or {}
    resized = after != before or new["unanimous"] != was["unanimous"]
    if after and (resized and ours(rule, was, before) or old is None and one_decides(rule)):
        ask_for_majority(d, after, rule)


def voting_rules():
    """The rules of a vote of the whole realm (`governance` in the manifest), as the realm keeps them."""
    return {"voting_window": int(realm.setting("governance.voting_window_days", 7) * DAY),
            "voting_quorum": int(realm.setting("governance.quorum_percent", 20) * PERCENT),
            "voting_threshold": int(realm.setting("governance.approval_threshold", 0.5) * 100 * PERCENT)}


def set_voting_rules():
    """Set the rules that are as the last version left them, or, at first, that nobody has set. The founder's choice of
    codex sets them in setup. After the launch they take a vote of their own, beside the one on the new version: the rules
    of a people's vote change by that vote."""
    left = remembered().get("voting") or {"voting_window": 7 * DAY}  # a realm starts with a week and no other rule
    change = {k: v for k, v in voting_rules().items() if realm.voting.get(k) == left.get(k) != v}
    if change and realm.stage == "setup":
        realm.effect("governance_update", **change)
    elif change:
        realm.effect("proposal_create", title="How the votes of the whole realm are counted",
                     description="What this version of the codex proposes for a vote of the whole realm. Until the realm "
                                 "accepts it, the rules it has now stay.",
                     action={"op": "governance_update", "args": change})


def remember_version(**more):
    realm.remember({**remembered(), **more, "launched": realm.stage != "setup", "departments": {d["name"]: definition(d) for d in DEPARTMENTS},
                    "voting": voting_rules(), "verdicts": True})


# --- setup.py ---
# What the city gets when the codex is installed.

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


# --- codex.py ---
# Syntropia: a direct democracy, for a new city built from scratch.
#
# Any citizen proposes anything, and all citizens decide. There is no parliament, no government and, from the launch on, no
# administrator. Registrars and judges, whom the city elects and removes, work on single cases. What is routine the codex does
# by itself: fees, salaries, late payments and the taxes the city has voted.
# Newcomers are invited by a registrar who has checked who they are, and vote once their deposit is paid.
#
# Money works as in the other codices (codices/common), whose comments name the countries a rule follows.

@hook
def on_stage_change(args):
    if launch():
        open_treasury()
        start_counting()
        start_taxes()
    return enter(args.get("stage"))


@hook
def on_invoice_paid(args):
    return admit(args["payer"]) if args["reason"] == DEPOSIT else settle(args)
