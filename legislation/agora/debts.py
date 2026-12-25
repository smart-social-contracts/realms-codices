"""Agora: who does not pay their taxes and fees. A surcharge first, then their rights as a member, until they pay."""

# In steps, so that nobody is punished for an oversight. Parliament sets the number of each (``finances``):
# 1. An invoice is due ``days_to_pay`` after it is sent.
# 2. Unpaid by then, it takes one surcharge (Spain, Ley General Tributaria Art. 28.2, whose 10 and 20 % for later payers
#    are left out; Germany adds 1 % a month, Abgabenordnung § 240).
# 3. Unpaid ``suspend_after_days`` later, the member is suspended: no vote in the realm's votes and no new office, until
#    they pay.
# 4. If the realm pays them a salary, part of it pays the debt (see ``payroll``).
#
# Step 3 is not taken from a country. In Spain only a final judgment takes the vote away (Ley Orgánica 5/1985, Art. 3), and
# the United States forbid it for unpaid taxes in federal elections (Constitution, 24th Amendment). It is by rule, the same
# for everyone, and nobody decides it case by case. An officer keeps the office they hold, and their vote in it.

from ggg import Invoice, Member, Realm
from realms.legislation import above


class Debts(above("debts")):
    uses = ["finances"]
    acts = ["invoice_refresh", "invoice_surcharge", "user_set_status", "notification_send", "invoice_due_list"]
    schedules = {"collect": 3600}

    taxes = ["membership", "registration", "TaxDeclaration"]  # a court's fine is the court's to enforce
    reason = "debt"  # of a suspension that ends with the payment; another one is not this chapter's to end
    batch = 20  # invoices or members of each step in a run
    pages = 20  # pages of invoices a step reads in a run

    def on_codex_task_run(self, event):
        """The next batch of each step."""
        if event.args["hook"] != "debts.collect" or Realm.get("1").status not in ("beta", "production"):
            return
        numbers, now = self.legislation.finances, self.now()
        self._restore()
        # The realm learns of a payment when it asks the ledger, and only then calls an invoice overdue.
        for i in self._due("pending", now):
            self.ggg.invoice_refresh(invoice=i["id"])
        if numbers.surcharge > 0:
            for i in self._due("overdue", now, kinds=self.taxes, surcharged=False):
                self._surcharge(i, numbers)
        if numbers.suspend_after_days > 0:
            late = self._due("overdue", now - numbers.suspend_after_days * 86400, kinds=self.taxes, payer_status="active")
            for payer in sorted(set([i["payer"] for i in late])):
                self._suspend(payer[len("User:"):])

    def on_invoice_refresh(self, event):
        """The rights come back with the last overdue payment: at once when someone asks for it to be looked at, else in
        the next run."""
        payer = Invoice.get(event.args["invoice"]).payer
        if event.result.get("status") == "paid" and payer.startswith("User:"):
            self._restore_if_paid(payer[len("User:"):])

    def check_appoint(self, args):
        return self._no_office(args)

    def check_appoint_acting(self, args):
        return self._no_office(args)

    def _no_office(self, args):
        member = Member.get(args.user)
        if member is not None and member.status == "suspended" and member.status_reason == self.reason:
            return self.deny("this member has taxes or fees long overdue and takes no office until they are paid")

    def _due(self, status, before, **filters):
        """Up to a batch of the unpaid invoices due before ``before``."""
        found, cursor = [], 1
        for _ in range(self.pages):
            page = self.realm_read("invoice_due_list", status=status, due_before=before, count=500, **{"from": cursor}, **filters)
            found += list(page.invoices)
            cursor = page.next
            if not cursor or len(found) >= self.batch:
                break
        return found[:self.batch]

    def _surcharge(self, invoice, numbers):
        self.ggg.invoice_surcharge(invoice=invoice["id"], amount=max(1, int(invoice["amount"]) * numbers.surcharge // 100_000_000),
                                   due_at=self.now() + numbers.days_to_pay * 86400)
        if invoice["payer"].startswith("User:"):
            self._notify(invoice["payer"][len("User:"):], "A payment is late",
                         "Invoice " + invoice["id"] + " is past its due date and takes a surcharge. If it stays unpaid your "
                         "membership may be suspended: no vote and no new office until you pay.")

    def _suspend(self, user):
        self.ggg.user_set_status(user=user, status="suspended", reason=self.reason)
        self._notify(user, "Your membership is suspended",
                     "You have taxes or fees long overdue. You cannot vote or take a new office until you pay them; your "
                     "rights come back by themselves when you do.")

    def _restore(self):
        """Those suspended for a debt who have paid since."""
        for member in Member.find("status", "suspended"):
            if member.status_reason == self.reason:
                self._restore_if_paid(member.id)

    def _restore_if_paid(self, user):
        member = Member.get(user)
        if member is None or member.status != "suspended" or member.status_reason != self.reason:
            return
        for i in Invoice.find("payer", "User:" + user):
            if i.status == "overdue" and i.reason.partition(":")[0] in list(self.taxes) + ["surcharge"]:
                return
        self.ggg.user_set_status(user=user, status="active")
        self._notify(user, "Your membership is active again", "Thank you: your payment has arrived.")

    def _notify(self, user, title, body):
        self.ggg.notification_send(recipient="User:" + user, topic="billing", title=title, body=body,
                                   href="/extensions/member_dashboard")
