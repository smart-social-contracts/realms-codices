"""What happens when the realm starts to bill."""

from ggg_sdk import hook, realm

from .debts import start_collecting
from .payroll import start_payroll


@hook
def on_stage_change(args):
    """Entering beta: every citizen gets a membership invoice and salaries and the follow-up of late payments start."""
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
    start_collecting()
    return {"invoiced": billed}
