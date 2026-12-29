"""The Government, which holds every power, and the judges it names.

A dictatorship has one body that nobody outside it can stop or replace. Here the Government makes the laws, taxes, spends,
admits and expels members, and fills its own seats, as a junta or a ruling council does. Its members vote among
themselves: more than half of its seats must agree.

The judges work on cases and decide nothing else. The Government names, pays and removes them.
"""

from .settings import JUDGE

GOVERNMENT = {
    "name": "Government",
    "description": "Holds every power of the realm: laws, taxes, money, members, services and its own seats.",
    "fund": "DEPT-GOVERNMENT",
    # A minister invites on their own: citizens decide nothing, and an invitation gives no role (see launch.py).
    "permissions": ["proposal.create", "proposal.vote", "proposal.manage", "federal_vote.propose", "governance.update",
                    "realm.configure", "realm.set_stage", "codex.install", "codex.revert", "codex.configure",
                    "extension.install", "extension.uninstall", "org.create", "org.appoint", "org.expel", "org.set_policy",
                    "org.manage_members", "org.manage_budget", "invite.manage", "user.add", "user.view", "user.edit", "user.update_status",
                    "identity.review", "attribute.review", "request.decide", "license.issue", "license.revoke",
                    "tender.manage", "bid.evaluate", "nft.mint", "land.assess", "enforcement.record",
                    "enforcement.escalate", "tax.manage", "tax.assess", "treasury.view", "treasury.manage",
                    "transfer.create", "transfer.delete", "invoice.refresh", "document.manage", "notification.send"],
    "positions": [{"title": "head_of_government", "headcount": 1, "salary": 5000},
                  {"title": "minister", "headcount": 4, "salary": 4500}],
}
JUSTICE = {
    "name": "Justice",
    "parent": "Government",
    "description": "The judges: they rule on disputes. The Government names and removes them.",
    "fund": "DEPT-JUSTICE",
    "decides": False,
    "permissions": JUDGE,
    "positions": [{"title": "judge", "headcount": 3, "salary": 5000}],
}

DEPARTMENTS = [GOVERNMENT, JUSTICE]
PAID = [d["name"] for d in DEPARTMENTS]
HANDS_OVER = True  # at the launch nobody is above the Government any more, the founder included (see common/launch.py)
