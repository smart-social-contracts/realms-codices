"""The Government: runs the realm's services, and answers the members' applications."""

# Applications, licences and identity checks are the work of the civil administration, which the Government directs
# (Spain, CE Art. 97). `invite.manage` is left out on purpose: one minister could then add any number of members without
# a vote.
GOVERNMENT = {
    "name": "Government",
    "parent": "Parliament",
    "description": "Runs the realm's services: the population register, applications, licences, public works, "
                   "land, tenders and the enforcement of verdicts.",
    "fund": "DEPT-GOVERNMENT",
    "permissions": ["org.appoint", "user.add", "user.view", "user.edit", "identity.review", "attribute.review",
                    "request.decide", "license.issue", "license.revoke", "tender.manage", "bid.evaluate",
                    "nft.mint", "enforcement.record", "enforcement.escalate", "treasury.view", "transfer.create",
                    "document.manage", "notification.send"],
    "positions": [{"title": "prime_minister", "headcount": 1, "salary": 5000},
                  {"title": "minister", "headcount": 4, "salary": 4500}],
}
