"""Agora: the salaries, paid once a month, a batch at a time."""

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

from ggg import Department, Realm
from realms.legislation import above


class Payroll(above("payroll")):
    uses = ["finances", "organization", "debts"]
    acts = ["payroll_run", "codex_facts"]
    schedules = {"pay": 3600}

    batch = 100  # salaries a department pays at a time, so that thousands do not have to fit in one run
    months = 12  # besides the current one

    def on_codex_task_run(self, event):
        """Every department pays the next batch of each month it owes: the realm skips those already paid."""
        if event.args["hook"] != "payroll.pay" or Realm.get("1").status not in ("beta", "production"):
            return
        today = self.local_day(self.now())
        stages = self.realm_read("codex_facts").stages
        for month, since, until in self._owed(stages.beta or stages.production or today, today):
            for d in self.legislation.organization.departments:
                if Department.get(d["name"]) is not None:  # a quarter has none
                    self.ggg.payroll_run(department=d["name"], period=month, limit=self.batch, since=since, until=until,
                                         withhold=self.legislation.finances.withhold,
                                         kinds=list(self.legislation.debts.kinds))

    def _owed(self, start, today):
        """``(month, since, until)`` of each month from the date ``start`` to ``today``, the oldest first. The first one
        counts from ``start``: whoever left before the realm paid salaries is owed none."""
        first, last = self._number(start), self._number(today)
        return [(self._date(m)[:7], start if m == first else self._date(m), self._date(m + 1))
                for m in range(max(first, last - self.months), last + 1)]

    def _number(self, day):
        return int(day[:4]) * 12 + int(day[5:7]) - 1

    def _date(self, month):
        return "%04d-%02d-01" % (month // 12, month % 12 + 1)
