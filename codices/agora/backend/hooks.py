"""Agora: a parliamentary democracy, for an existing public administration moving its IT to Realms 1-to-1.

Parliament appoints the Government and can remove it, the Government runs the realm's services with Economy under it,
and Justice stands apart. ``init`` creates these departments, so that a founder creates none by hand.
Citizens are imported or join with a registration code and are members at once (no ZK passport).
Nothing is billed during the migration (alpha); money starts flowing at beta.
"""

from ggg_sdk import hook, realm

NAME = "Agora"
BILLING = ("beta", "production")
DASHBOARD = "/extensions/member_dashboard"

# Each department decides by m of the n seats it has. A seat may do what `permissions` lists; whatever the realm puts to
# a vote, one officer only proposes. A department with a `parent` stands under it, and the parent may decide in its
# place: that is how Parliament appoints and removes the Government. A parent comes before the departments under it.
DEPARTMENTS = [
    {
        "name": "Parliament",
        "description": "The members' representatives: they propose the realm's laws and taxes, decide on the budget, "
                       "and appoint and remove the Government.",
        "fund": "DEPT-PARLIAMENT",
        "policy": {"m": 4, "n": 6},
        "permissions": ["codex.revert", "governance.update", "tax.manage", "org.set_policy", "org.appoint",
                        "org.expel", "proposal.manage", "treasury.view"],
        "positions": [{"title": "speaker", "headcount": 1, "salary": 5000},
                      {"title": "representative", "headcount": 5, "salary": 4000}],
    },
    {
        "name": "Government",
        "parent": "Parliament",
        "description": "Runs the realm's services: the population register, public works, land, tenders and the "
                       "enforcement of verdicts.",
        "fund": "DEPT-GOVERNMENT",
        "policy": {"m": 3, "n": 5},
        "permissions": ["org.appoint", "user.add", "user.view", "user.edit", "tender.manage", "nft.mint",
                        "enforcement.record", "enforcement.escalate", "treasury.view", "transfer.create"],
        "positions": [{"title": "prime_minister", "headcount": 1, "salary": 5000},
                      {"title": "minister", "headcount": 4, "salary": 4500}],
    },
    {
        "name": "Economy",
        "parent": "Government",
        "description": "The realm's money: treasury, budgets, taxes and their collection.",
        "fund": "DEPT-ECONOMY",
        "policy": {"m": 2, "n": 5},
        "permissions": ["treasury.view", "treasury.manage", "transfer.create", "tax.assess", "org.manage_budget"],
        "positions": [{"title": "treasurer", "headcount": 1, "salary": 4500},
                      {"title": "tax_officer", "headcount": 4, "salary": 2800}],
    },
    {
        "name": "Justice",
        "description": "The courts: they resolve disputes and issue verdicts, apart from Parliament and Government.",
        "fund": "DEPT-JUSTICE",
        "policy": {"m": 2, "n": 3},
        "permissions": ["dispute.view_all", "dispute.accept", "dispute.reject", "dispute.assign", "evidence.evaluate",
                        "resolution.draft", "resolution.issue", "resolution.finalize", "resolution.query",
                        "appeal.allow", "fine.apply"],
        "positions": [{"title": "judge", "headcount": 3, "salary": 5000}],
    },
]

# Appeals go from a court to its parent, which comes before it.
COURTS = [
    {"name": "Supreme Court", "level": "supreme", "jurisdiction": "Realm-wide", "scope": "capital"},
    {"name": "Court of Appeals", "level": "appellate", "jurisdiction": "Realm-wide — Appeals", "scope": "capital",
     "parent": "Supreme Court"},
    {"name": "District Court", "level": "first_instance", "jurisdiction": "General", "scope": "quarter",
     "parent": "Court of Appeals"},
]


@hook
def init(args):
    """Enforce the codex's registration policy, then create the departments and courts that do not exist yet."""
    wanted = {"open_registration": realm.setting("onboarding.registration.open_registration", False)}
    if not realm.info.get("name"):
        wanted["name"] = NAME
    if any(realm.info.get(k) != v for k, v in wanted.items()):
        realm.configure(**wanted)
    create_departments()
    return {"codex": "agora"}


def create_departments():
    """A department's name is its key: the realm refuses a second one of the same name. ``init`` runs again on every
    install, so it leaves alone the departments that exist, and the courts with Justice."""
    existing = {d["id"] for d in realm.every("department_list", "departments")}
    for d in DEPARTMENTS:
        if d["name"] not in existing:
            realm.seed_department(d)
            if "parent" in d:
                realm.effect("department_edit", department=d["name"], parent=d["parent"])
    if "Justice" not in existing:
        realm.seed_courts(COURTS, "Department:Justice")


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
    for d in DEPARTMENTS:
        realm.effect("payroll_run", department=d["name"], period="beta")
    return {"invoiced": billed}
