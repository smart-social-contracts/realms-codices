"""Justice: the judges, apart from the Government."""

# Judges are independent and bound only by the law (Germany, GG Art. 97; Spain, CE Art. 117).
#
# Not here yet: suspending or banning a member (`user.update_status`), which stays with a vote of all members. In Spain
# it takes a final judgment to lose the vote (Ley Orgánica 5/1985, Art. 3), in Germany a conviction to lose the right to
# hold office (Strafgesetzbuch § 45). But Parliament stands above Justice and may decide in its place, so a majority in
# Parliament could ban its opponents.
JUSTICE = {
    "name": "Justice",
    "parent": "Parliament",
    "description": "The courts: they resolve disputes and issue verdicts, apart from the Government.",
    "fund": "DEPT-JUSTICE",
    # Not taken from a country: with a seat free the judges cannot pass a vote, so Parliament fills it.
    "unanimous": True,
    "permissions": ["dispute.view_all", "dispute.accept", "dispute.reject", "dispute.assign", "evidence.evaluate",
                    "resolution.draft", "resolution.issue", "resolution.finalize", "resolution.query",
                    "resolution.modify_terms", "resolution.link_contract", "appeal.allow", "fine.apply",
                    "nft.freeze", "document.manage", "notification.send"],
    "positions": [{"title": "judge", "headcount": 3, "salary": 5000}],
}
