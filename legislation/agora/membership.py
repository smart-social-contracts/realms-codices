"""Agora: joining the realm, and the fees of its members. The whole realm votes on the fees.

A fee for being a member is not taken from a country, which taxes incomes and sales instead.
"""

from ggg import Invoice, Member, Realm
from realms.legislation import above


class Membership(above("membership")):
    uses = ["finances"]
    acts = ["invoice_create", "notification_send", "codex_remember", "codex_facts", "user_list"]
    schedules = {"bill": 3600}

    registration_fee = 100  # in hundredths of the realm's currency; 0 bills nothing
    monthly_fee = 100
    batch = 100  # members looked at in each run, so that thousands do not have to fit in one

    def on_realm_join(self, event):
        """A registration invoice once the realm bills; before that, a welcome that says nothing is due."""
        user, realm = event.user, Realm.get("1")
        if realm.status in ("beta", "production") and self.registration_fee > 0:
            self._bill(user, self.registration_fee, "registration")
            body = "Your account is open. Please pay your registration invoice in the *Invoices* section."
        else:
            body = "Your account is open. **Nothing to pay for now**: the realm does not bill yet."
        self._notify(user, "Welcome to " + realm.name, body, "welcome")

    def on_codex_task_run(self, event):
        """The membership fee, once each calendar month from the day the realm bills. A run takes the next batch of members
        and remembers where to go on. Who was billed for the registration this month is not billed for the fee too."""
        if event.args["hook"] != "membership.bill" or Realm.get("1").status not in ("beta", "production"):
            return
        month, done = self.local_day(self.now())[:7], self.realm_read("codex_facts").memory.membership or {}
        start = done.get("next") if done.get("month") == month else 1
        if start is None or self.monthly_fee <= 0:
            return
        page = self.realm_read("user_list", count=self.batch, **{"from": start})
        # First, so that nobody is billed twice if a bill fails and stops the run.
        self.ggg.codex_remember(part="membership", memory={"month": month, "next": page.next})
        for user in page.users:
            if user["status"] in ("active", "suspended") and "admin" not in user["profiles"]:
                if not self._registered(user["id"], month):
                    self._bill(user["id"], self.monthly_fee, "membership")
                    self._notify(user["id"], "Your membership fee is due",
                                 "Please pay this month's invoice in the *Invoices* section.", "billing")

    def _registered(self, user, month):
        """Whether ``user`` joined this ``month`` and got the registration invoice, as who joins a realm that bills does."""
        if self.local_day(Member.get(user).joined_at)[:7] < month:
            return False
        return "registration" in [i.reason for i in Invoice.find("payer", "User:" + user)]

    def _bill(self, user, hundredths, reason):
        realm = Realm.get("1")
        amount = hundredths * int("1" + "0" * realm.accounting_currency_decimals) // 100
        self.ggg.invoice_create(payer="User:" + user, amount=amount, items=[{"concept": reason, "amount": amount}],
                                symbol=realm.accounting_currency, reason=reason,
                                due_at=self.now() + self.legislation.finances.days_to_pay * 86400)

    def _notify(self, user, title, body, topic):
        self.ggg.notification_send(recipient="User:" + user, topic=topic, title=title, body=body,
                                   href="/extensions/member_dashboard")
