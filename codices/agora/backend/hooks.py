# Built from codices/agora/src by scripts/build_codex.py: edit those files, not this one.
"""Agora: a parliamentary democracy, for an existing public administration moving its IT to Realms 1-to-1.

Parliament appoints the Government and the judges and can remove them, and the Government runs the realm's services with
Economy under it. ``init`` creates these departments, so that a founder creates none by hand.
Citizens are imported or join with a registration code and are members at once (no ZK passport).
Nothing is billed during the migration (alpha); money starts flowing at beta.

Agora does what most parliamentary democracies do today. Where a rule follows a country, a comment names the provision:
GG is Germany's constitution and CE is Spain's, both as read in December 2026.
"""

from ggg_sdk import hook, realm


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
# - Germany: the two chambers elect the judges of the Constitutional Court (GG Art. 93).
# - United States: the President's judges need the Senate's consent (Constitution, Art. II, section 2).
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
                    "org.expel", "proposal.manage", "treasury.view", "document.manage"],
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
# Not here yet: suspending or banning a member (`user.update_status`), which stays with a vote of all members. In Spain
# it takes a final judgment to lose the vote (Ley Orgánica 5/1985, Art. 3), in Germany a conviction to lose the right to
# hold office (Strafgesetzbuch § 45). But Parliament stands above Justice and may decide in its place, so a majority in
# Parliament could ban its opponents.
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
    "permissions": ["dispute.view_all", "dispute.accept", "dispute.reject", "dispute.assign", "evidence.evaluate",
                    "resolution.draft", "resolution.issue", "resolution.finalize", "resolution.query",
                    "resolution.modify_terms", "resolution.link_contract", "appeal.allow", "fine.apply",
                    "nft.freeze", "document.manage", "notification.send"],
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


# --- settings.py ---
# What the other files share.

NAME = "Agora"
BILLING = ("beta", "production")
DASHBOARD = "/extensions/member_dashboard"


# --- payroll.py ---
# The salaries: paid once a month, a batch at a time.

# Everyone is paid at least once a month (Spain, Estatuto de los Trabajadores Art. 29.1). The month is the calendar's, in
# the realm's time zone, and its salaries are paid from its first day.
#
# Not taken from a country: a department pays those it has money for and the others as soon as it has more, so a month
# may end with someone unpaid. The next month starts anew: what was not paid of the month before is not paid by itself.



EVERY = 3600  # seconds between two batches
BATCH = 100  # salaries a department pays at a time, so that thousands do not have to fit in one run


def start_payroll():
    realm.schedule(pay_salaries, EVERY)


@hook
def pay_salaries(args):
    """Every department pays this month's next batch: the realm skips those already paid."""
    if realm.stage not in BILLING:
        return {"skipped": realm.stage}
    month = realm.today[:7]
    for d in DEPARTMENTS:
        realm.effect("payroll_run", department=d["name"], period=month, limit=BATCH)
    return {"month": month}


# --- billing.py ---
# What happens when the realm starts to bill.

@hook
def on_stage_change(args):
    """Entering beta: every citizen gets a membership invoice and payroll starts."""
    if args.get("stage") != "beta":
        return {"skipped": args.get("stage")}
    fee = realm.setting("fees.monthly_membership") or realm.setting("fees.registration", 0)
    billed = 0
    if fee > 0:
        billed = realm.bill_members(fee, "membership", "Tax / membership fee due",
                                    "The realm has entered **beta**: taxes and fees are now active. Please settle "
                                    "your membership invoice (`%s %s`) in the *Invoices* section."
                                    % (fee, realm.currency))
    start_payroll()
    return {"invoiced": billed}


# --- members.py ---
# What happens when someone joins.

@hook
def on_user_register(args):
    """A registration invoice once the realm bills; before that, a welcome that says nothing is due."""
    user, fee, stage = args["user"], realm.setting("fees.registration", 0), realm.stage
    if stage in BILLING and fee > 0:
        invoice = realm.invoice(user, fee, "registration", realm.setting("membership.invoice_validity_days", 30))
        realm.notify(user, "Welcome to " + NAME,
                     "Your account has been migrated into **%s**. Please settle your registration invoice "
                     "(`%s %s`) in the *Invoices* section. The **AI Assistant** can help you at any time."
                     % (NAME, fee, realm.currency), "welcome", DASHBOARD)
        return {"invoice": invoice["invoice"]}
    realm.notify(user, "Welcome to " + NAME,
                 "Your account has been migrated into **%s** during the **%s** phase. **Nothing to pay for now.** "
                 "Your member dashboard shows your declaration and any *potential future* tax deadlines so you "
                 "can prepare ahead of the beta transition. Questions? Ask the **AI Assistant**." % (NAME, stage),
                 "welcome", DASHBOARD)
    return {"stage": stage}


# --- courts.py ---
# The courts.

# Three levels, named as the federal courts of the United States, whose constitution sets the Supreme Court and leaves
# the ones below it to Congress (Art. III, section 1). Appeals go from a court to its parent, which comes before it.
COURTS = [
    {"name": "Supreme Court", "level": "supreme", "jurisdiction": "Realm-wide", "scope": "capital"},
    {"name": "Court of Appeals", "level": "appellate", "jurisdiction": "Realm-wide — Appeals", "scope": "capital",
     "parent": "Supreme Court"},
    {"name": "District Court", "level": "first_instance", "jurisdiction": "General", "scope": "quarter",
     "parent": "Court of Appeals"},
]


# --- setup.py ---
# What the realm gets when the codex is installed: its departments and courts.

@hook
def init(args):
    """Enforce the codex's registration policy, then create the departments and courts that do not exist yet.
    A realm that already bills when this version is installed starts to pay its salaries now."""
    wanted = {"open_registration": realm.setting("onboarding.registration.open_registration", False)}
    if not realm.info.get("name"):
        wanted["name"] = NAME
    if any(realm.info.get(k) != v for k, v in wanted.items()):
        realm.configure(**wanted)
    create_departments()
    if realm.stage in BILLING:
        start_payroll()
    return {"codex": "agora"}


def policy(department):
    """How many of a department's seats must agree, worked out from the seats, so that it holds for 3 or for 200."""
    n = sum(p["headcount"] for p in department["positions"])
    return {"m": n if department.get("unanimous") else n // 2 + 1, "n": n}


def create_departments():
    """A department's name is its key: the realm refuses a second one of the same name. ``init`` runs again on every
    install, so it leaves alone the departments that exist, and the courts with Justice."""
    existing = {d["id"] for d in realm.every("department_list", "departments")}
    for d in DEPARTMENTS:
        if d["name"] not in existing:
            realm.seed_department({**d, "policy": policy(d)})
            if "parent" in d:
                realm.effect("department_edit", department=d["name"], parent=d["parent"])
    if "Justice" not in existing:
        realm.seed_courts(COURTS, "Department:Justice")
