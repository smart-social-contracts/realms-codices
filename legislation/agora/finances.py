"""Agora: the numbers of the debts and salaries that Parliament alone may change (see ``amendment``)."""

# Taxes and their surcharges are set by law: Spain, CE Art. 133; Germany, GG Art. 105. This file holds only settings.

from realms.legislation import above, pct


class Finances(above("finances")):
    days_to_pay = 30  # from an invoice to its due date
    surcharge = pct("5")  # Spain, Ley General Tributaria Art. 28.2; Germany adds 1 % a month, Abgabenordnung § 240
    suspend_after_days = 30  # from the due date of what is still unpaid to losing the vote; 0 suspends nobody
    withhold = pct("30")  # of a salary, for its holder's own overdue debts; Spain, Ley de Enjuiciamiento Civil Art. 607
