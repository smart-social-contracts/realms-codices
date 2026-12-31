# Built from codices/agora/src and codices/common by scripts/build_codex.py: edit those files, not this one.
"""Agora: a parliamentary democracy, for an existing public administration moving its IT to Realms 1-to-1.

Parliament appoints the Government and the judges and can remove them, and the Government runs the realm's services with
Economy under it. ``init`` creates these departments, so that a founder creates none by hand.
Citizens are imported or join with a registration code and are members at once (no ZK passport).
Nothing is billed during the migration (alpha); money starts flowing at beta.

Agora does what most parliamentary democracies do today. Where a rule follows a country, a comment names the provision:
GG is Germany's constitution and CE is Spain's, both as read in December 2026.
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


# --- departments/parliament.py ---
# Parliament: above the Government and Justice, so it can appoint and remove ministers and judges.

# The Government answers to it:
# - Germany: the Bundestag elects the Chancellor and can replace them (GG Art. 63, 67).
# - Spain: the Congress votes the President of the Government in and can vote them out (CE Art. 99, 113).
# In both, the head of government then picks the ministers (GG Art. 64, CE Art. 100). Here Parliament fills the seats
# until the Government has enough ministers to vote on the rest itself.
#
# It has a say in who the judges are:
# - Spain: the two chambers propose eight of the twelve constitutional judges (CE Art. 159).
# - Germany: the two chambers elect the judges of the Constitutional Court (GG Art. 93(2)).
# - United States: the President's judges need the Senate's consent (Constitution, Art. II, section 2).
#
# It decides what a late taxpayer owes (see debts.py): taxes and their surcharges are set by law in both countries (Spain,
# CE Art. 133; Germany, GG Art. 105). It also decides when the realm goes from one stage to the next, as when money starts to
# flow (beta): not taken from a country, as none has such stages.
#
# More than half of all its seats must agree. That is stricter than an ordinary law in Spain, where half of the members
# present is the bar (CE Art. 79), or in Germany, where it is half of the votes cast (GG Art. 42).
#
# Not here yet, because the realm's software cannot do it: a Senate that may reject a law, and Parliament passing it all
# the same with two thirds of its seats. In Germany that takes two thirds if two thirds of the Bundesrat objected, else
# more than half of the members (GG Art. 77); in Spain more than half of the Congress is enough (CE Art. 90).
PARLIAMENT = {
    "name": "Parliament",
    "description": "The members' representatives: they propose the realm's laws and taxes, decide on the budget, "
                   "and appoint and remove the Government and the judges.",
    "fund": "DEPT-PARLIAMENT",
    "permissions": ["codex.revert", "governance.update", "tax.manage", "org.set_policy", "org.appoint",
                    "org.expel", "realm.set_stage", "codex.configure", "proposal.manage", "treasury.view", "document.manage"],
    "positions": [{"title": "speaker", "headcount": 1, "salary": 5000},
                  {"title": "representative", "headcount": 5, "salary": 4000}],
}


# --- departments/government.py ---
# The Government: runs the realm's services, and answers the members' applications.

# Applications, licences and identity checks are the work of the civil administration, which the Government directs
# (Spain, CE Art. 97). `invite.manage` is left out on purpose: one minister could then add any number of members without
# a vote.
GOVERNMENT = {
    "name": "Government",
    "parent": "Parliament",
    "description": "Runs the realm's services: the population register, applications, licences, public works, "
                   "land, tenders and the enforcement of verdicts.",
    "fund": "DEPT-GOVERNMENT",
    "permissions": ["org.appoint", "user.add", "user.view", "user.edit", "identity.review", "attribute.review",
                    "request.decide", "license.issue", "license.revoke", "tender.manage", "bid.evaluate",
                    "nft.mint", "enforcement.record", "enforcement.escalate", "treasury.view", "transfer.create",
                    "document.manage", "notification.send"],
    "positions": [{"title": "prime_minister", "headcount": 1, "salary": 5000},
                  {"title": "minister", "headcount": 4, "salary": 4500}],
}


# --- departments/economy.py ---
# Economy: the realm's money, under the Government.

# The Government drafts the budget and Parliament approves it (Spain, CE Art. 134); in Germany the budget is a law
# (GG Art. 110). Parliament can do that here from above, but Economy can also adopt a budget for its own fund.
# Land is valued for its taxes by a state office (Spain, the Catastro: Real Decreto Legislativo 1/2004, Art. 4).
ECONOMY = {
    "name": "Economy",
    "parent": "Government",
    "description": "The realm's money: treasury, budgets, taxes and their collection.",
    "fund": "DEPT-ECONOMY",
    "permissions": ["treasury.view", "treasury.manage", "transfer.create", "transfer.delete", "tax.assess",
                    "land.assess", "invoice.refresh", "org.manage_budget", "document.manage"],
    "positions": [{"title": "treasurer", "headcount": 1, "salary": 4500},
                  {"title": "tax_officer", "headcount": 4, "salary": 2800}],
}


# --- departments/justice.py ---
# Justice: the judges, apart from the Government.

# Judges are independent and bound only by the law (Germany, GG Art. 97; Spain, CE Art. 117).
#
# Not here yet: suspending or banning a member (`user.update_status`), which takes a vote of all members, except that a rule
# suspends who does not pay the realm's fees until they do (see debts.py). In Spain it takes a final judgment to lose the vote
# (Ley Orgánica 5/1985, Art. 3), in Germany a conviction to lose the right to hold office (Strafgesetzbuch § 45). But
# Parliament stands above Justice and may decide in its place, so a majority in Parliament could ban its opponents.
#
# Nor is a judge harder to remove than to appoint, for the same reason: Parliament's ordinary vote does both. Elsewhere
# it takes more. Germany: only a court's decision (GG Art. 97). Spain: only for a cause the law names (CE Art. 117).
# United States: impeachment, with two thirds of the Senate (Constitution, Art. I, section 3). United Kingdom: both
# Houses, for a senior judge (Senior Courts Act 1981, section 11).

JUSTICE = {
    "name": "Justice",
    "parent": "Parliament",
    "description": "The courts: they resolve disputes and issue verdicts, apart from the Government.",
    "fund": "DEPT-JUSTICE",
    # Not taken from a country: with a seat free the judges cannot pass a vote, so Parliament fills it.
    "unanimous": True,
    "permissions": JUDGE,
    "positions": [{"title": "judge", "headcount": 3, "salary": 5000}],
}


# --- departments/__init__.py ---
# The departments, each in a file of its own.
#
# The seats are what a small realm starts with; a vote changes them as it grows. More than half of a department's seats
# must agree, or all of them where `unanimous` says so (see `policy`). A seat may do what `permissions` lists; whatever
# the realm puts to a vote, one officer only proposes. A department with a `parent` stands under it, and the parent may
# decide in its place: that is how Parliament appoints and removes the Government and the judges.

DEPARTMENTS = [PARLIAMENT, GOVERNMENT, ECONOMY, JUSTICE]  # a parent comes before the departments under it
PAID = [d["name"] for d in DEPARTMENTS]  # those whose salaries the codex pays
HANDS_OVER = False  # the public administration that migrates keeps its administrators, who also invite (see common/launch.py)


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


# --- words.py ---
# What Agora calls itself, and how it welcomes who joins.

NAME = "Agora"
BILLED = "Your account has been migrated into **Agora**."
WELCOME = ("Your account has been migrated into **Agora**. **Nothing to pay for now.** Your member dashboard shows your "
           "declaration and any *potential future* tax deadlines so you can prepare ahead of the beta transition.")


# --- members.py ---
# What happens when someone joins.

@hook
def on_user_register(args):
    """A registration invoice once the realm bills; before that, a welcome that says nothing is due."""
    user, due, stage = args["user"], fee("registration"), realm.stage
    if not arrives(user):
        return {"stage": stage}
    if stage in BILLING and due > 0:
        runs = bill([user], due, "registration")
        realm.effect("codex_remember", part="billed", memory=runs)
        realm.notify(user, "Welcome to " + NAME, BILLED + " Please settle your registration invoice (`%s`) in the "
                     "*Invoices* section. The **AI Assistant** can help you at any time." % price(due),
                     "welcome", DASHBOARD)
        return {"invoice": runs[-1][0]}
    realm.notify(user, "Welcome to " + NAME, WELCOME + " Questions? Ask the **AI Assistant**.", "welcome", DASHBOARD)
    return {"stage": stage}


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
# What the realm gets when the codex is installed: its departments and courts.

OLDER = ["Congress", "Civil Registry", "Defense", "Social Security", "Infrastructure"]  # of version 1, and not of this one


@hook
def init(args):
    """Enforce the codex's registration policy, then set the voting rules, create the departments and
    courts that do not exist yet and bring the others up to this version. A realm that has launched puts what the whole
    realm decides to a vote now, and one that already bills starts to pay its salaries and to follow up its unpaid taxes."""
    name_and_registration(NAME)
    set_voting_rules()
    create_departments()
    update_older()
    remember_version()
    let_members("proposal.vote")
    if realm.stage != "setup":
        vote_together()
    if realm.stage in BILLING:
        start_payroll()
        start_collecting()
    return {"codex": "agora"}


def update_older():
    """No one decides alone in these either: version 1 did not say how many must agree. Once, as a realm that goes back to
    one person votes for it."""
    if remembered().get("departments"):
        return
    for d in realm.every("department_list", "departments"):
        if d["id"] in OLDER:
            found = realm.call("department_get", department=d["id"])
            seats = sum(p["headcount"] for p in found["positions"] if p["status"] != "closed")
            if one_decides(found["department"]["policy"] or {}):
                ask_for_majority({"name": d["id"]}, seats or 1, {})


# --- codex.py ---
# Agora: a parliamentary democracy, for an existing public administration moving its IT to Realms 1-to-1.
#
# Parliament appoints the Government and the judges and can remove them, and the Government runs the realm's services with
# Economy under it. ``init`` creates these departments, so that a founder creates none by hand.
# Citizens are imported or join with a registration code and are members at once (no ZK passport).
# Nothing is billed during the migration (alpha); money starts flowing at beta.
#
# Agora does what most parliamentary democracies do today. Where a rule follows a country, a comment names the provision:
# GG is Germany's constitution and CE is Spain's, both as read in December 2026.

@hook
def on_stage_change(args):
    launch()
    return enter(args.get("stage"))


@hook
def on_invoice_paid(args):
    return settle(args)
