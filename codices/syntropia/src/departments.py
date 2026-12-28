"""The city's helpers: registrars and judges. They work on single cases and decide nothing for the city.

There is no parliament and no government: every decision is a vote of all citizens, on what any of them proposes. Swiss
cantons decide this way in the Landsgemeinde (Glarus, Kantonsverfassung Art. 61; Appenzell Innerrhoden), and so did Athens,
whose officers carried out what the assembly had voted.

The realm keeps the helpers' seats in two departments. Neither ``decides``, so who sits there, their pay and their number
are for the whole city, which can remove a helper at any time.
"""

from .settings import JUDGE

REGISTRY = {
    "name": "Registry",
    "description": "The registrars: they check who somebody is, invite them and keep the register of citizens.",
    "fund": "DEPT-REGISTRY",
    "decides": False,
    # An invitation lets nobody vote before they pay the deposit (see newcomers.py), and carries no seat.
    "permissions": ["invite.manage", "user.view", "user.edit", "identity.review", "attribute.review", "request.decide",
                    "document.manage", "notification.send"],
    "positions": [{"title": "registrar", "headcount": 3, "salary": 3000}],
}
JUSTICE = {
    "name": "Justice",
    "description": "The judges: they rule on disputes between citizens. The city elects and removes them.",
    "fund": "DEPT-JUSTICE",
    "decides": False,
    "permissions": JUDGE,
    "positions": [{"title": "judge", "headcount": 3, "salary": 5000}],
}

DEPARTMENTS = [REGISTRY, JUSTICE]
PAID = [d["name"] for d in DEPARTMENTS] + [  # and those of version 1, which an older city keeps until it votes them away
    "Congress", "Citizenship & Identity", "Defense", "Social Security", "Infrastructure", "Economy"]
HANDS_OVER = True  # at the launch nobody is above the citizens any more, the founder included (see common/launch.py)
