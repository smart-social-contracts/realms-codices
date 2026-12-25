"""Agora: joining the realm, and the fees of its members. The whole realm votes on the fees."""

from ggg import Member, Realm, User
from realms.legislation import above


class Membership(above("membership")):
    uses = ["finances"]
    acts = ["invoice_create", "notification_send", "codex_remember", "codex_facts"]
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
        and remembers where it stopped. Who joined this month has paid the registration instead."""
        if event.args["hook"] != "membership.bill" or Realm.get("1").status not in ("beta", "production"):
            return
        month, done = self.local_day(self.now())[:7], self.realm_read("codex_facts").memory.membership or {}
        after = done.get("after") if done.get("month") == month else ""
        if after is None or self.monthly_fee <= 0:
            return
        looked = 0
        for member in Member.each():
            if after:
                after = "" if member.id == after else after
                continue
            looked += 1
            if member.status in ("active", "suspended") and self.local_day(member.joined_at)[:7] < month:
                if "admin" not in (User.get(member.id).profiles or []):
                    self._bill(member.id, self.monthly_fee, "membership")
                    self._notify(member.id, "Your membership fee is due",
                                 "Please pay this month's invoice in the *Invoices* section.", "billing")
            if looked == self.batch:
                self.ggg.codex_remember(part="membership", memory={"month": month, "after": member.id})
                return
        self.ggg.codex_remember(part="membership", memory={"month": month, "after": None})

    def _bill(self, user, hundredths, reason):
        realm = Realm.get("1")
        amount = hundredths * int("1" + "0" * realm.accounting_currency_decimals) // 100
        self.ggg.invoice_create(payer="User:" + user, amount=amount, items=[{"concept": reason, "amount": amount}],
                                symbol=realm.accounting_currency, reason=reason,
                                due_at=self.now() + self.legislation.finances.days_to_pay * 86400)

    def _notify(self, user, title, body, topic):
        self.ggg.notification_send(recipient="User:" + user, topic=topic, title=title, body=body,
                                   href="/extensions/member_dashboard")
