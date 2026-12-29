"""How many of a department's seats must agree."""

# More seats need more votes: a majority is of all the seats there are, and in Spain and Germany too it moves with the size
# of the chamber (CE Art. 99, GG Art. 121).
#
# Two rules that come from no country, so that a few people cannot come to decide by taking seats away:
# - fewer seats do not lower the majority: that takes a vote of its own (`department_set_policy`). Until then, a department
#   with too few people for its majority decides nothing, and the one above it does;
# - it is never one person. A realm takes 1 of 1 for no vote at all, so a department of a single seat has to get two votes,
#   which it cannot, and the one above it decides.
#
# A department that ``decides`` nothing, such as judges who only work on cases, has to get one vote more than it has seats:
# the one above it decides on its seats and its money.

from ggg_sdk import hook, key, realm

from .departments import DEPARTMENTS


def policy(department, seats=None):
    """More than half of the ``seats`` (at first, those the department starts with), or all of them where it says so."""
    n = max(2, seats or sum(p["headcount"] for p in department["positions"]))
    if not department.get("decides", True):
        return {"m": n + 1, "n": n + 1}
    return {"m": n if department.get("unanimous") else n // 2 + 1, "n": n}


def key_of(department, position):
    """The name of a seat, and of the profile with its permissions."""
    return key(department["name"], position["title"])


def seats_of(rule, department):
    """How many seats ``rule`` was made for."""
    return (rule.get("n") or 0) - (not department.get("decides", True))


def ours(rule, department, seats):
    """Whether ``rule`` is the majority the codex sets for the ``seats`` the department has or, some of them taken away,
    had. A department that voted a rule of its own keeps it."""
    n = seats_of(rule, department)
    return n > 0 and n >= seats and rule["m"] == policy(department, n)["m"] and rule.get("threshold_of") != "cast"


def ask_for_majority(department, seats, rule):
    """Ask for a majority of ``seats`` in place of ``rule``, whose quorum and vetoes stay."""
    wanted = policy(department, seats)
    if wanted != {"m": rule.get("m"), "n": rule.get("n")}:
        realm.effect("department_set_policy", department=department["name"], quorum=rule.get("quorum", 0),
                     veto=rule.get("veto", []), **wanted)


@hook
def on_seats_change(args):
    now = args["policy"]
    for d in DEPARTMENTS:
        if d["name"] == args["department"] and ours(now, d, args["before"]) and args["seats"] > seats_of(now, d):
            ask_for_majority(d, args["seats"], now)
    return {}
