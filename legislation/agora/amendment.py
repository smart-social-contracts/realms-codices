"""Agora: who may change the realm's own laws. The chapters in force decide, never the ones proposed.

As a constitution against a law: what sets up the institutions takes more than what sets a number. In Spain a law needs
Parliament (CE Art. 81, 90) and a change of the constitution's core also a vote of all citizens (CE Art. 168); in Germany
Parliament cannot pass a law against the constitution, and changing it takes two thirds (GG Art. 79). Here the whole
realm votes on every chapter but the ones Parliament has.
"""

from realms.legislation import above, pct


class Amendment(above("amendment")):
    # By chapter: this realm's own by name, one from above by its full name, such as eu/data_protection.
    update_rules = {"finances": "by_parliament", "*/*": "from_above", "*": "by_everyone"}

    # What Parliament may set, and between which values. Spain has the surcharge's limit (Ley General Tributaria Art. 28.4)
    # and the salary's (Ley de Enjuiciamiento Civil Art. 607). The others are not taken from a country: at least 15 days to
    # pay (Spain gives 20 or more, Ley General Tributaria Art. 62.2), and at most ten years until a member is suspended.
    limits = {"days_to_pay": [15, 365], "surcharge": [0, pct("20")], "suspend_after_days": [0, 3650],
              "withhold": [0, pct("30")]}
    own = ["organization", "membership", "payroll", "debts", "finances", "amendment"]

    def by_everyone(self, change):
        return True if change.whole_realm else self.deny("this chapter takes a vote of the whole realm")

    def by_parliament(self, change):
        """All its numbers, each within its limits, and nothing else: no rule hides among them, and none is taken away, which
        would stop what reads it."""
        if change.whole_realm:
            return True
        if change.department != "Parliament":
            return self.deny("Parliament or the whole realm changes this chapter")
        for file in change.files:
            if file["change"] != "changed" or file["acts"]:
                return self.deny("Parliament changes its numbers, not the chapter")
            for member in file["members"]:
                limits = self.limits.get(member["name"])
                if member["kind"] != "setting" or limits is None or type(member["value"]) is not int:
                    return self.deny(member["name"] + " is not one of the numbers Parliament sets")
                if not limits[0] <= member["value"] <= limits[1]:
                    return self.deny(member["name"] + " is outside its limits")
            missing = [name for name in self.limits if name not in [m["name"] for m in file["members"]]]
            if missing:
                return self.deny("the chapter needs " + ", ".join(missing))
        return True

    def from_above(self, change):
        """Parliament brings in the legislation of the realms above, as each country's own passes the laws that an EU directive
        asks for (TFEU Art. 288). An EU regulation applies with no such law: not here, where nothing from above applies
        until this realm takes it. One that writes on a chapter of this realm's own takes the whole realm: the chapter
        could no longer act by itself."""
        if change.whole_realm:
            return True
        if change.department != "Parliament":
            return self.deny("Parliament or the whole realm brings in legislation from above")
        for file in change.files:
            if file["file"].rpartition("/")[2] in self.own:
                return self.deny(file["file"] + " writes on a chapter of this realm's own: the whole realm votes on it")
        return True
