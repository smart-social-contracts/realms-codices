"""Agora: a parliamentary democracy, for an existing public administration moving its IT to Realms 1-to-1.

Parliament appoints the Government and the judges and can remove them, and the Government runs the realm's services with
Economy under it. ``init`` creates these departments, so that a founder creates none by hand.
Citizens are imported or join with a registration code and are members at once (no ZK passport).
Nothing is billed during the migration (alpha); money starts flowing at beta.

Agora does what most parliamentary democracies do today. Where a rule follows a country, a comment names the provision:
GG is Germany's constitution and CE is Spain's, both as read in December 2026.
"""

from ggg_sdk import hook

from .billing import bill_beta, enter
from .debts import check_appointment, collect_taxes, settle
from .launch import launch
from .members import on_user_register
from .payroll import pay_salaries
from .seats import on_seats_change
from .setup import init


@hook
def on_stage_change(args):
    launch()
    return enter(args.get("stage"))


@hook
def on_invoice_paid(args):
    return settle(args)
