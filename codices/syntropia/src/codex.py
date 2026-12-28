"""Syntropia: a direct democracy, for a new city built from scratch.

Any citizen proposes anything, and all citizens decide. There is no parliament, no government and, from the launch on, no
administrator. Registrars and judges, whom the city elects and removes, work on single cases. What is routine the codex does
by itself: fees, salaries, late payments and the taxes the city has voted.
Newcomers are invited by a registrar who has checked who they are, and vote once their deposit is paid.

Money works as in the other codices (codices/common), whose comments name the countries a rule follows.
"""

from ggg_sdk import hook

from .billing import bill_beta, enter
from .debts import check_appointment, collect_taxes, settle
from .growth import count_citizens
from .newcomers import DEPOSIT, admit, assign_quarter, on_user_register
from .payroll import pay_salaries
from .seats import on_seats_change
from .setup import hand_over, init
from .taxes import bill_taxes


@hook
def on_stage_change(args):
    if args.get("stage") == "alpha":
        hand_over()
    return enter(args.get("stage"))


@hook
def on_invoice_paid(args):
    return admit(args["payer"]) if args["reason"] == DEPOSIT else settle(args)
