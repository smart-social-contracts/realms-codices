"""Dominion: a dictatorship.

One body, the Government, decides everything, by a vote among its own members, and fills its own seats. The citizens pay,
apply and bring disputes, and do not vote. The founder heads the Government from the launch, unless somebody else sits in it,
and is no administrator any more.
Nothing is billed before beta.

Money works as in the other codices (codices/common), whose comments name the countries a rule follows.
"""

from ggg_sdk import hook

from .billing import bill_beta, enter
from .debts import check_appointment, collect_taxes, settle
from .launch import launch
from .members import on_user_register
from .payroll import pay_salaries
from .rule import take_over, watch_the_government
from .seats import on_seats_change
from .setup import init


@hook
def on_stage_change(args):
    if launch(hand_over=True):
        take_over()
    return enter(args.get("stage"))


@hook
def on_invoice_paid(args):
    return settle(args)
