"""How many of a department's seats must agree."""

from ggg_sdk import hook, realm

from .departments import DEPARTMENTS


def policy(department, seats=None):
    """More than half of the ``seats`` (at first, those the department starts with), or all of them where it says so."""
    n = seats or sum(p["headcount"] for p in department["positions"])
    return {"m": n if department.get("unanimous") else n // 2 + 1, "n": n}


@hook
def on_seats_change(args):
    """A department with more or fewer seats needs more or fewer votes: a majority is of all the seats there are. In
    Spain and Germany too it moves with the size of the chamber (CE Art. 99, GG Art. 121). A department that voted a
    rule of its own keeps it."""
    now = args["policy"]
    for d in DEPARTMENTS:
        if d["name"] == args["department"] and args["seats"] > 0:
            before = policy(d, args["before"])
            if (now.get("m"), now.get("n")) == (before["m"], before["n"]) and now.get("threshold_of") != "cast":
                realm.effect("department_set_policy", department=d["name"], quorum=now.get("quorum", 0),
                             veto=now.get("veto", []), **policy(d, args["seats"]))
    return {}
