"""Agora: the realm's departments, courts and voting rules.

Parliament appoints the Government and the judges and can remove them; the Government runs the services with Economy
under it. GG is Germany's constitution and CE is Spain's, both as read in December 2026.
"""

from ggg import Department, Position, Realm, UserProfile
from realms.legislation import above, pct


class Organization(above("organization")):
    # What this chapter does as the realm, instead of proposing it, and what it reads of it.
    acts = ["realm_configure", "governance_update", "proposal_create", "department_create", "department_edit",
            "department_set_policy", "fund_create", "profile_create", "profile_edit", "position_create",
            "position_edit", "position_close", "court_create", "codex_remember", "codex_facts", "department_get"]

    # A vote of the whole realm passes with more yes than no votes (Switzerland, Federal Constitution Art. 142(1)). Not
    # taken from a country: that it lasts a week, and that a fifth of the members must vote (Italy asks for half of them
    # in a vote to repeal a law, Costituzione Art. 75; Switzerland for none).
    voting_days = 7
    voting_quorum = pct("20")
    voting_threshold = pct("50")
    open_registration = False  # members are imported or join with a code: the population exists already

    # The seats are what a small realm starts with; a vote changes them as it grows. A seat may do what `permissions`
    # lists; whatever the realm puts to a vote, one officer only proposes. A department stands under its `parent`, which
    # may decide in its place, and a parent comes before those under it. Salaries are a month's, in whole units of the
    # realm's currency.
    #
    # Parliament. The Government answers to it:
    # - Germany: the Bundestag elects the Chancellor and can replace them (GG Art. 63, 67).
    # - Spain: the Congress votes the President of the Government in and can vote them out (CE Art. 99, 113).
    # In both, the head of government then picks the ministers (GG Art. 64, CE Art. 100). Here Parliament fills the seats
    # until the Government has enough ministers to vote on the rest itself. It has a say in who the judges are:
    # - Spain: the two chambers propose eight of the twelve constitutional judges (CE Art. 159).
    # - Germany: the two chambers elect the judges of the Constitutional Court (GG Art. 93(2)).
    # - United States: the President's judges need the Senate's consent (Constitution, Art. II, section 2).
    # It decides what a late taxpayer owes: taxes and their surcharges are set by law (CE Art. 133, GG Art. 105). It also
    # decides when the realm goes from one stage to the next, which is not taken from a country, as none has such stages.
    # `codex.install` is for the files the chapter `amendment` leaves to it.
    #
    # The Government. Applications, licences and identity checks are the work of the civil administration, which the
    # Government directs (CE Art. 97). `invite.manage` is left out on purpose: one minister could then add any number of
    # members without a vote.
    #
    # Economy. The Government drafts the budget and Parliament approves it (CE Art. 134; in Germany the budget is a law,
    # GG Art. 110). Parliament can do that here from above, but Economy can also adopt a budget for its own fund. Land is
    # valued for its taxes by a state office (Spain, the Catastro: Real Decreto Legislativo 1/2004, Art. 4).
    #
    # Justice. Judges are independent and bound only by the law (GG Art. 97, CE Art. 117). Suspending or banning a member
    # (`user.update_status`) takes a vote of all members, except that a rule suspends who does not pay their fees, or a tax
    # they declared, until they do (`debts`): elsewhere it takes a final judgment (Spain, Ley Orgánica 5/1985, Art. 3).
    # That all its seats must agree is not taken from a country: with a seat free the judges cannot pass a vote, so
    # Parliament fills it.
    departments = [
        {"name": "Parliament", "parent": None, "unanimous": False, "fund": "DEPT-PARLIAMENT",
         "description": "The members' representatives: they propose the realm's laws and taxes, decide on the budget, and "
                        "appoint and remove the Government and the judges.",
         "permissions": ["codex.install", "codex.revert", "governance.update", "tax.manage", "org.set_policy",
                         "org.appoint", "org.expel", "realm.set_stage", "proposal.manage", "treasury.view",
                         "document.manage"],
         "seats": [{"title": "speaker", "headcount": 1, "salary": 5000},
                   {"title": "representative", "headcount": 5, "salary": 4000}]},
        {"name": "Government", "parent": "Parliament", "unanimous": False, "fund": "DEPT-GOVERNMENT",
         "description": "Runs the realm's services: the population register, applications, licences, public works, land, "
                        "tenders and the enforcement of verdicts.",
         "permissions": ["org.appoint", "user.add", "user.view", "user.edit", "identity.review", "attribute.review",
                         "request.decide", "license.issue", "license.revoke", "tender.manage", "bid.evaluate", "nft.mint",
                         "enforcement.record", "enforcement.escalate", "treasury.view", "transfer.create",
                         "document.manage", "notification.send"],
         "seats": [{"title": "prime_minister", "headcount": 1, "salary": 5000},
                   {"title": "minister", "headcount": 4, "salary": 4500}]},
        {"name": "Economy", "parent": "Government", "unanimous": False, "fund": "DEPT-ECONOMY",
         "description": "The realm's money: treasury, budgets, taxes and their collection.",
         "permissions": ["treasury.view", "treasury.manage", "transfer.create", "transfer.delete", "tax.assess",
                         "land.assess", "invoice.refresh", "org.manage_budget", "document.manage"],
         "seats": [{"title": "treasurer", "headcount": 1, "salary": 4500},
                   {"title": "tax_officer", "headcount": 4, "salary": 2800}]},
        {"name": "Justice", "parent": "Parliament", "unanimous": True, "fund": "DEPT-JUSTICE",
         "description": "The courts: they resolve disputes and issue verdicts, apart from the Government.",
         "permissions": ["dispute.view_all", "dispute.accept", "dispute.reject", "dispute.assign", "evidence.evaluate",
                         "resolution.draft", "resolution.issue", "resolution.finalize", "resolution.query",
                         "resolution.modify_terms", "resolution.link_contract", "appeal.allow", "fine.apply",
                         "nft.freeze", "document.manage", "notification.send"],
         "seats": [{"title": "judge", "headcount": 3, "salary": 5000}]},
    ]

    # Three levels, named as the federal courts of the United States, whose constitution sets the Supreme Court and leaves
    # the ones below it to Congress (Art. III, section 1). Appeals go from a court to its parent, which comes before it.
    courts = [
        {"name": "Supreme Court", "level": "supreme", "jurisdiction": "Realm-wide", "parent": None},
        {"name": "Court of Appeals", "level": "appellate", "jurisdiction": "Realm-wide: appeals", "parent": "Supreme Court"},
        {"name": "District Court", "level": "first_instance", "jurisdiction": "General", "parent": "Court of Appeals"},
    ]

    def on_codex_activate(self, event):
        """Create what does not exist yet and bring the rest up to this version.

        The realm votes a new version as a whole, so what it changes takes effect and what it does not change stays as it
        is. What the realm voted for itself in the meantime also stays: a newer general law does not undo a particular
        decision (lex posterior generalis non derogat priori speciali, in Spain, Germany and the other civil law
        countries). For that the realm remembers what the last version set, and this one changes only what differs from
        it and still is as it was left."""
        facts = self.realm_read("codex_facts")
        if Realm.get("1").status != "setup":
            self._vote_together()
        left = facts.memory.organization or {}
        if Realm.get("1").open_registration != self.open_registration:
            self.ggg.realm_configure(open_registration=self.open_registration)
        self._voting_rules(facts.voting, left.get("voting") or {"voting_window": 7 * 86400})
        new_courts, majorities, kept = Department.get("Justice") is None, {}, facts.memory.majorities or {}
        for d in self.departments:
            if Department.get(d["name"]) is None:
                majorities[d["name"]] = self._create(d)
            else:
                before = (left.get("departments") or {}).get(d["name"])
                majorities[d["name"]] = self._update(d, before, kept.get(d["name"]))
        self.ggg.codex_remember(part="majorities", memory=majorities)
        if new_courts:
            made = {}
            for court in self.courts:
                made[court["name"]] = self.ggg.court_create(
                    name=court["name"], operator="Department:Justice", level=court["level"],
                    jurisdiction=court["jurisdiction"], parent=made[court["parent"]]["court"] if court["parent"] else "")
        self.ggg.codex_remember(part="organization", memory={
            "voting": self._rules(), "departments": {d["name"]: self._definition(d) for d in self.departments}})

    def on_setup_launch(self, event):
        self._vote_together()

    def _vote_together(self):
        """What the whole realm decides goes to a vote of its members. A realm starts with a root department that one
        person may decide for (1 of 1), as its founder does in setup; left so, whoever holds the permission, such as any
        one member of Parliament over the codex, would decide alone. The votes are counted by the realm's own rules. A
        people decides by voting (GG Art. 20, CE Art. 23). A stricter rule that the realm set stays."""
        for root in Department.each():
            if root.is_root:
                rule = root.policy or {}
                if (rule.get("n") or 1) <= 1 and not rule.get("quorum") and not rule.get("veto"):
                    self.ggg.department_set_policy(department=root.id, m=2, n=2)

    # Only the whole realm may let one person decide for one of these departments: with 4 of its 6 seats, Parliament could
    # otherwise vote that any one of them is enough, for itself or for the judges. The same holds for a department above one
    # of them, which decides in its place. This is not taken from a country.
    def check_department_set_policy(self, args):
        name = Department.get(args.department).id  # a call may also name it by its number
        alone = self._alone(args.m, args.n, args.quorum, args.threshold_of)
        if alone and self._above_ours(name) and not self._whole_realm():
            return self.deny("only the whole realm may let one person decide for " + name)

    def check_department_edit(self, args):
        if not args.parent or self._whole_realm() or not self._above_ours(Department.get(args.department).id):
            return
        for d in self._line(args.parent):
            rule = d.policy or {}
            if self._alone(rule.get("m") or 1, rule.get("n") or 1, rule.get("quorum"), rule.get("threshold_of")):
                return self.deny("one person decides for " + d.id + ": only the whole realm may put this department under it")

    def check_department_create(self, args):
        """A new department starts with one person deciding, so one of these does not come back that way."""
        if args.department in [d["name"] for d in self.departments] and not self._whole_realm():
            return self.deny("only the whole realm may create " + args.department + " again")

    def _alone(self, m, n, quorum, basis):
        """Whether one yes can pass such a rule. The realm turns ``m`` of ``n`` into a share, rounded down, so with a huge
        ``n`` two are as good as one. A department that counts the votes cast needs a quorum of more than one seat."""
        share = int(quorum or 0) if basis == "cast" else int(m) * pct("100") // int(n)
        return share * int(n) <= pct("100")

    def _whole_realm(self):
        return any([self.approved_by(d.id) for d in Department.each() if d.is_root])

    def _above_ours(self, name):
        """Whether the department is one of these or stands above one."""
        return any([d.id == name for own in self.departments for d in self._line(own["name"])])

    def _line(self, name):
        """The department and those above it, without the root."""
        line, d = [], Department.get(name)
        while d is not None and not d.is_root:
            line.append(d)
            d = Department.get(d.parent) if d.parent else None
        return line

    def compute_member_realm_report(self, realm, vote, action):
        """Who decides this realm's word in a vote of a realm it is a member of: the Government. In the EU's Council each
        country is represented by a minister who may commit its government (TEU Art. 16(2)). A change of the treaties
        also takes each country's ratification (TEU Art. 48(4)): not here, a realm has no such vote apart."""
        return "Government"

    def on_position_create(self, event):
        self._seats_changed(event.args["position"])

    def on_position_edit(self, event):
        self._seats_changed(event.args["position"])

    def _seats_changed(self, position):
        """More seats need more votes: a majority is of all the seats there are, and in Spain and Germany too it moves with
        the size of the chamber (CE Art. 99, GG Art. 121). Fewer seats do not lower it, or a few people could take seats
        away until they decide alone: that takes a vote of its own (`department_set_policy`). Until then a department with
        too few people decides nothing, and the one above it does. This is not taken from a country."""
        name = Position.get(position).department
        memory = self.realm_read("codex_facts").memory.majorities or {}
        kept = {department: memory[department] for department in memory}
        for d in self.departments:
            if d["name"] == name and kept.get(name):
                seats = self._count(self._open_seats(name))
                if seats > kept[name][1] and self._ours(d, seats, kept[name]):
                    kept[name] = self._set_majority(d, seats)
                    self.ggg.codex_remember(part="majorities", memory=kept)

    def _ours(self, d, seats, kept):
        """Whether the department decides by the majority this chapter set last (``kept``), or, where it has set none, by that
        of its ``seats`` or by one person because nobody said otherwise. One that voted a rule of its own keeps it."""
        rule = Department.get(d["name"]).policy or {}
        if rule.get("threshold_of") == "cast":
            return False
        now = self._rule(d)
        if kept:
            return now == list(kept)
        return now == self._majority(d, seats) or (now == [1, 1] and not rule.get("quorum") and not rule.get("veto"))

    def _rule(self, d):
        rule = Department.get(d["name"]).policy or {}
        return [rule.get("m") or 1, rule.get("n") or 1]

    def _set_majority(self, d, seats):
        rule, majority = Department.get(d["name"]).policy or {}, self._majority(d, seats)
        self.ggg.department_set_policy(department=d["name"], m=majority[0], n=majority[1],
                                       quorum=rule.get("quorum") or 0, veto=rule.get("veto") or [])
        return majority

    def _majority(self, d, seats):
        """How many must agree, of how many: more than half of the seats, or all of them where the department says so.
        Parliament's is stricter than for an ordinary law in Spain, where half of the members present is the bar (CE Art.
        79), or in Germany, where it is half of the votes cast (GG Art. 42). Never one person, which is not taken from a
        country: a realm takes 1 of 1 for no vote at all, so a department of a single seat has to get two votes, which it
        cannot, and the one above it decides."""
        n = max(seats, 2)
        return [n if d["unanimous"] else n // 2 + 1, n]

    def _open_seats(self, department):
        """The department's positions that are not closed, by id."""
        found = self.realm_read("department_get", department=department).positions
        return {p["id"]: p for p in found if p["status"] != "closed"}

    def _count(self, positions):
        return sum([int(p["headcount"]) for p in positions.values()])

    def _create(self, d):
        """The department, its fund, and each seat with a profile of the same name that carries the permissions. Returns its
        majority."""
        name, majority = d["name"], self._majority(d, sum([s["headcount"] for s in d["seats"]]))
        self.ggg.department_create(department=name, description=d["description"])
        self.ggg.department_set_policy(department=name, m=majority[0], n=majority[1])
        self.ggg.fund_create(fund=d["fund"], name=name, department=name)
        for seat in d["seats"]:
            self._open(d, seat)
        if d["parent"]:
            self.ggg.department_edit(department=name, parent=d["parent"])
        return majority

    def _open(self, d, seat):
        key = self._key(d, seat["title"])
        self.ggg.profile_create(profile=key, allowed_to=d["permissions"])
        self.ggg.position_create(department=d["name"], position=key, title=seat["title"], profile=key,
                                 headcount=seat["headcount"], salary=self._units(seat["salary"]))

    def _update(self, d, left, kept):
        """What this version changes in a department, compared with what the last one ``left`` (None when it left none: a
        department the realm made itself, which gets the permissions it lacks, and a majority where one person decided) and
        the majority it ``kept``. Returns the majority to keep."""
        there = self._open_seats(d["name"])
        before = seats = self._count(there)
        was = left or {"permissions": [], "seats": {}, "unanimous": d["unanimous"]}
        given = [p for p in d["permissions"] if p not in was["permissions"]]
        taken = [p for p in was["permissions"] if p not in d["permissions"]]
        for seat in d["seats"]:
            key, title = self._key(d, seat["title"]), seat["title"]
            now, then, salary = there.get(key), was["seats"].get(title), self._units(seat["salary"])
            if now is None:
                if then is None and Position.get(key) is None:
                    self._open(d, seat)
                    seats += seat["headcount"]
                continue
            profile = UserProfile.get(key)
            if now["profile"] == key and profile is not None:  # a seat the realm made for itself keeps its permissions
                has = list(profile.allowed_to)
                wants = [p for p in has if p not in taken] + [p for p in given if p not in has]
                if wants != has:
                    self.ggg.profile_edit(profile=key, allowed_to=wants)
            if then is None:
                continue
            change = {}
            if salary != then["salary"] and int(now["salary"]) == then["salary"]:
                change["salary"] = salary
            if seat["headcount"] != then["headcount"] and int(now["headcount"]) == then["headcount"]:
                if seat["headcount"] >= now["filled"]:  # nobody loses an office by it: a vote takes the seat away later
                    change["headcount"] = seat["headcount"]
                    seats += seat["headcount"] - then["headcount"]
            if change:
                self.ggg.position_edit(position=key, **change)
        for title in was["seats"]:
            now = there.get(self._key(d, title))
            if title not in [s["title"] for s in d["seats"]] and now is not None and not now["filled"]:
                self.ggg.position_close(position=now["id"])
                seats -= int(now["headcount"])
        if not self._ours(d, before, kept):
            return list(kept) if kept else None
        # The whole realm voted this version, so its seats may lower the majority too.
        if seats != before or d["unanimous"] != was["unanimous"] or self._rule(d) == [1, 1]:
            return self._set_majority(d, seats)
        return self._rule(d)

    def _definition(self, d):
        """What this version says of a department, as it is remembered."""
        return {"permissions": d["permissions"], "unanimous": d["unanimous"],
                "seats": {s["title"]: {"headcount": s["headcount"], "salary": self._units(s["salary"])} for s in d["seats"]}}

    def _rules(self):
        return {"voting_window": self.voting_days * 86400, "voting_quorum": self.voting_quorum,
                "voting_threshold": self.voting_threshold}

    def _voting_rules(self, now, left):
        """Set the rules that are as the last version ``left`` them, or, at first, that nobody has set. The founder's
        choice of Agora sets them in setup. After the launch they take a vote of their own, beside the one on the new
        version: the rules of a people's vote change by that vote."""
        rules = self._rules()
        change = {k: rules[k] for k in rules if now.get(k) == left.get(k) and rules[k] != left.get(k)}
        if change and Realm.get("1").status == "setup":
            self.ggg.governance_update(**change)
        elif change:
            self.ggg.proposal_create(title="How the votes of the whole realm are counted",
                                     description="What this version of Agora proposes for a vote of the whole realm. Until "
                                                 "the realm accepts it, the rules it has now stay.",
                                     action={"op": "governance_update", "args": change})

    def _key(self, d, title):
        return d["name"].lower() + "." + title

    def _units(self, amount):
        return amount * int("1" + "0" * Realm.get("1").accounting_currency_decimals)
