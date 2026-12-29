"""The departments, each in a file of its own.

The seats are what a small realm starts with; a vote changes them as it grows. More than half of a department's seats
must agree, or all of them where `unanimous` says so (see `policy`). A seat may do what `permissions` lists; whatever
the realm puts to a vote, one officer only proposes. A department with a `parent` stands under it, and the parent may
decide in its place: that is how Parliament appoints and removes the Government and the judges.
"""

from .parliament import PARLIAMENT
from .government import GOVERNMENT
from .economy import ECONOMY
from .justice import JUSTICE

DEPARTMENTS = [PARLIAMENT, GOVERNMENT, ECONOMY, JUSTICE]  # a parent comes before the departments under it
PAID = [d["name"] for d in DEPARTMENTS]  # those whose salaries the codex pays
HANDS_OVER = False  # the public administration that migrates keeps its administrators, who also invite (see common/launch.py)
