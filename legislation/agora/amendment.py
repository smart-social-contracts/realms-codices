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

    # What Parliament may set, and between which values. Parliament cannot take a member's whole salary, nor give them a
    # day to pay. Not taken from a country, but for the salary (Spain, Ley de Enjuiciamiento Civil Art. 607).
    limits = {"days_to_pay": [15, 365], "surcharge": [0, pct("20")], "suspend_after_days": [0, 3650],
              "withhold": [0, pct("30")]}
    own = ["organization", "membership", "payroll", "debts", "finances", "amendment"]

    def by_everyone(self, change):
        return True if change.whole_realm else self.deny("this chapter takes a vote of the whole realm")

    def by_parliament(self, change):
        """Numbers within their limits, and nothing else: no rule hides among them."""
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
        return True

    def from_above(self, change):
        """Parliament brings in the legislation of the realms above, as it transposes EU law in Spain and Germany (CE
        Art. 93, GG Art. 23). One that writes on a chapter of this realm's own takes the whole realm: the chapter could
        no longer act by itself."""
        if change.whole_realm:
            return True
        if change.department != "Parliament":
            return self.deny("Parliament or the whole realm brings in legislation from above")
        for file in change.files:
            if file["file"].rpartition("/")[2] in self.own:
                return self.deny(file["file"] + " writes on a chapter of this realm's own: the whole realm votes on it")
        return True
