"""The salaries: paid once a month, a batch at a time."""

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

from ggg_sdk import hook, realm

from .debts import DEBTS
from .departments import DEPARTMENTS
from .settings import BILLING, EVERY, PERCENT, since_billing

BATCH = 100  # salaries a department pays at a time, so that thousands do not have to fit in one run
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
        for d in DEPARTMENTS:
            if d["name"] in there:
                realm.effect("payroll_run", department=d["name"], period=month, limit=BATCH, since=since, until=until,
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
