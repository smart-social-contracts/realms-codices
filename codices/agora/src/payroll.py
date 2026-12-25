"""The salaries: paid once a month, a batch at a time."""

# Everyone is paid at least once a month (Spain, Estatuto de los Trabajadores Art. 29.1). The month is the calendar's, in
# the realm's time zone, and its salaries are paid from its first day.
#
# Not taken from a country: a department pays those it has money for and the others as soon as it has more, so a month
# may end with someone unpaid. The next month starts anew: what was not paid of the month before is not paid by itself.

from ggg_sdk import hook, realm

from .departments import DEPARTMENTS
from .settings import BILLING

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
