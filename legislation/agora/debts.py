"""Agora: who does not pay their taxes and fees. A surcharge first, then their rights as a member, until they pay."""

# In steps, so that nobody is punished for an oversight. Parliament sets the number of each (``finances``):
# 1. An invoice is due ``days_to_pay`` after it is sent.
# 2. Unpaid by then, it takes one surcharge (Spain, Ley General Tributaria Art. 28.2, whose 10 and 20 % for later payers
#    are left out; Germany adds 1 % a month, Abgabenordnung § 240).
# 3. Unpaid ``suspend_after_days`` later, the member is suspended: no vote in the realm's votes and no new office, until
#    they pay. The surcharge is part of the debt (Spain, Ley General Tributaria Art. 58.2), so one left unpaid does the
#    same. A penalty is not part of it (Art. 58.3, on tax penalties); a court's fine is the court's to enforce.
# 4. If the realm pays them a salary, part of it pays the debt (see ``payroll``).
#
# Step 3 is for what this codex billed itself: its fees, which only it may bill or raise (the guards below), and the
# surcharges it remembers. It is also for a tax that its payer declared, under the policy the realm voted. An assessed tax
# takes steps 2 and 4 only.
#
# Step 3 is not taken from a country. In Spain only a final judgment takes the vote away (Ley Orgánica 5/1985, Art. 3), and
# the United States forbid it for unpaid taxes in federal elections (Constitution, 24th Amendment). It is by rule, the same
# for everyone, and nobody decides it case by case. An officer keeps the seat they hold, but does not act or vote in it
# until they pay: the realm takes that from every suspended member.
#
# To dispute an invoice does not stop these steps, as an objection does not by itself in Germany (Abgabenordnung § 361).

from ggg import Invoice, Member, Realm, TaxDeclaration, TaxPolicy
from realms.legislation import above


class Debts(above("debts")):
    uses = ["finances"]
    acts = ["invoice_refresh", "invoice_surcharge", "user_set_status", "notification_send", "invoice_due_list",
            "user_list", "codex_remember", "codex_facts"]
    schedules = {"collect": 3600}

    taxes = ["membership", "registration", "TaxDeclaration"]
    kinds = ["membership", "registration", "TaxDeclaration", "surcharge"]  # what a member may be suspended for
    reason = "debt"  # of a suspension that ends with the payment; another one is not this chapter's to end
    batch = 10  # invoices or members a step looks for and reads at a time, so it acts on less than twice as many
    pages = 10  # times a step reads in a run: with more, a realm of many debts would pass the limit of one run

    def on_codex_task_run(self, event):
        """The next batch of each step. The realm learns of a payment only when it asks the ledger, so it asks before it
        calls an invoice overdue, before it suspends a member (they are suspended in the run after) and, while they are,
        again."""
        if event.args["hook"] != "debts.collect":
            return
        numbers, now, memory = self.legislation.finances, self.now(), self.realm_read("codex_facts").memory.debts or {}
        places = {step: memory.get(step) for step in ("surcharge", "late", "due", "suspended", "restored")}
        # The guards hold while this chapter is in force: what was billed before its first run, or in a time without runs,
        # suspends nobody. ``gaps`` are those invoices, from one number to another; the oldest ones become one.
        newest = self._last_invoice()
        gaps, surcharges = list(memory.get("gaps") or [[1, newest]]), list(memory.get("surcharges") or [])
        if now - (memory.get("at") or now) > 7200 and newest > memory.newest:
            gaps.append([memory.newest + 1, newest])
        if len(gaps) > 20:
            gaps = [[1, gaps[1][1]]] + gaps[2:]
        places.update({"at": now, "newest": newest, "gaps": gaps, "surcharges": surcharges})
        if Realm.get("1").status not in ("beta", "production"):
            self.ggg.codex_remember(part="debts", memory=places)
            return
        to_suspend, to_surcharge, late = [], [], []
        if numbers.surcharge > 0:
            to_surcharge = self._batch(places, "surcharge", "overdue", now, kinds=self.taxes, surcharged=False)
        if numbers.suspend_after_days > 0:
            limit = now - numbers.suspend_after_days * 86400
            to_suspend = self._still_owe(memory.get("asked") or [], limit, places)
            late = self._batch(places, "late", "overdue", limit, kinds=self.kinds, payer_status="active")
            late = [i["id"] for i in late if i["payer"] not in to_suspend]
        due = self._batch(places, "due", "pending", now)
        due += self._batch(places, "suspended", "overdue", now, kinds=self.kinds, payer_status="suspended")
        to_restore = self._to_restore(places)
        self.ggg.codex_remember(part="debts", memory=places)
        for user in to_restore:
            self._restore_if_paid(user, places)
        for payer in to_suspend:
            self._suspend(payer[len("User:"):])
        made = [self.ggg.invoice_surcharge(invoice=i["id"], amount=max(1, int(i["amount"]) * numbers.surcharge // 100_000_000),
                                           due_at=now + numbers.days_to_pay * 86400)["surcharge"] for i in to_surcharge]
        if made:  # one after the other, so that their numbers make one run
            places["surcharges"] = (surcharges + [[made[0], made[-1]]])[-200:]  # the ones billed longest ago go
            self.ggg.codex_remember(part="debts", memory=places)
        for i in to_surcharge:
            self._warn(i, self._counts(i["id"], places, self.taxes))
        for i in late:
            self.ggg.invoice_refresh(invoice=i)
        # What fails stops the run: when the ledger does not answer, the realm has not asked, and suspends nobody for it.
        self.ggg.codex_remember(part="debts", memory={**places, "asked": late})
        for i in due:
            self.ggg.invoice_refresh(invoice=i["id"])

    def _batch(self, places, step, status, before, **filters):
        """The next unpaid invoices due before ``before``, for ``late`` only those that count. ``step`` goes on from where
        it stopped in the last run, and after the last invoice from the first one again: old debts nobody pays do not hide
        the new ones."""
        found, cursor = [], places[step] or 1
        for _ in range(self.pages):
            page = self.realm_read("invoice_due_list", status=status, due_before=before, count=self.batch,
                                   **{"from": cursor}, **filters)
            found += [i for i in page.invoices if step != "late" or self._counts(i["id"], places, self.kinds)]
            cursor = page.next
            if not cursor or len(found) >= self.batch:
                break
        places[step] = cursor
        return found

    def check_invoice_create(self, args):
        if str(args.reason or "").partition(":")[0] in self.kinds:
            return self.deny("only the codex and the tax policy bill a " + args.reason)

    def check_invoice_item_add(self, args):
        if int(args.item["amount"]) > 0 and self._counts(args.invoice, {"surcharges": [[1, 1_000_000_000]]}, self.kinds):
            return self.deny("only the codex raises " + args.invoice)

    def _counts(self, id, places, kinds):
        """Whether a member may be suspended for this invoice: one of ``kinds`` billed in none of the ``gaps``. Of the
        taxes, those that the realm only ever had declared by their payer; of the surcharges, this chapter's own, on what
        counts."""
        invoice = Invoice.get(id)
        if invoice is None or self._among(id, places.get("gaps")):
            return False
        kind, _, about = invoice.reason.partition(":")
        if kind == "surcharge" and kind in kinds:
            return self._among(id, places.get("surcharges")) and self._counts(about, places, self.taxes)
        if kind == "TaxDeclaration":
            declaration, policies = TaxDeclaration.get(about), [p for p in TaxPolicy.each() if p.adopted_at]
            found = [t["subject"] for p in policies for t in p.taxes if declaration and t["code"] == declaration.base]
            return "Declaration" in found and len(set(found)) == 1
        return kind in kinds

    def _among(self, id, runs):
        return len([1 for first, last in runs or [] if self._number(first) <= self._number(id) <= self._number(last)]) > 0

    def _number(self, id):
        return int(str(id).rpartition("-")[2])

    def _last_invoice(self):
        """The number of the newest invoice, found by halving: to read them all takes too long."""
        low, high = 0, 1
        while Invoice.get("INV-" + str(high)) is not None:
            low, high = high, high * 2
        while high - low > 1:
            middle = (low + high) // 2
            low, high = (low, middle) if Invoice.get("INV-" + str(middle)) is None else (middle, high)
        return low

    def _still_owe(self, asked, limit, places):
        """The members in good standing who have not paid one of the invoices ``asked`` about in the last run."""
        invoices = [Invoice.get(i) for i in asked if self._counts(i, places, self.kinds)]
        payers = sorted(set([i.payer for i in invoices if i.status == "overdue" and i.due_at < limit]))
        members = {payer: Member.get(payer[len("User:"):]) for payer in payers}
        return [payer for payer in payers if members[payer] is not None and members[payer].status == "active"]

    def on_invoice_refresh(self, event):
        """The rights come back with the payment of the last late invoice, at once when someone has the realm look for it."""
        invoices = event.result["invoices"]
        self._restore_payers([i for i in invoices if invoices[i] == "paid"])

    def on_invoice_check(self, event):
        if event.result["status"] == "paid":
            self._restore_payers([event.result["invoice"]])

    def _restore_payers(self, invoices):
        debts = self.realm_read("codex_facts").memory.debts or {}
        for payer in sorted(set([Invoice.get(i).payer for i in invoices])):
            if payer.startswith("User:"):
                self._restore_if_paid(payer[len("User:"):], debts)

    def check_appoint(self, args):
        return self._no_office(args)

    def check_appoint_acting(self, args):
        return self._no_office(args)

    def _no_office(self, args):
        member = Member.get(args.user)
        if member is not None and member.status == "suspended" and member.status_reason == self.reason:
            return self.deny("this member has taxes or fees long overdue and takes no office until they are paid")

    def _warn(self, invoice, suspends):
        if invoice["payer"].startswith("User:"):
            self._notify(invoice["payer"][len("User:"):], "A payment is late",
                         "Invoice " + invoice["id"] + " is past its due date and takes a surcharge." + (
                             " If it stays unpaid your membership may be suspended: no vote and no office until you pay."
                             if suspends else ""))

    def _suspend(self, user):
        self.ggg.user_set_status(user=user, status="suspended", reason=self.reason)
        self._notify(user, "Your membership is suspended",
                     "You have taxes or fees long overdue. You cannot vote, take a new office or act in the one you hold "
                     "until you pay them; your rights come back by themselves when you do.")

    def _to_restore(self, places):
        """The next suspended members to look at: no chapter is told of what the realm does itself, such as a payment that it
        finds in a run or takes from a salary."""
        found, cursor = [], places["restored"] or 1
        for _ in range(self.pages):
            page = self.realm_read("user_list", count=self.batch, **{"from": cursor})
            found += [user["id"] for user in page.users if user["status"] == "suspended"]
            cursor = page.next
            if not cursor or len(found) >= self.batch:
                break
        places["restored"] = cursor
        return found

    def _restore_if_paid(self, user, places):
        member = Member.get(user)
        if member is None or member.status != "suspended" or member.status_reason != self.reason:
            return
        for i in Invoice.find("payer", "User:" + user):
            if i.status in ("pending", "overdue") and i.due_at and i.due_at < self.now():  # late, called overdue yet or not
                if self._counts(i.id, places, self.kinds):
                    return
        self.ggg.user_set_status(user=user, status="active")
        self._notify(user, "Your membership is active again", "No late tax or fee suspends it any more.")

    def _notify(self, user, title, body):
        self.ggg.notification_send(recipient="User:" + user, topic="billing", title=title, body=body,
                                   href="/extensions/member_dashboard")
