"""Justice: the judges, apart from the Government."""

# Judges are independent and bound only by the law (Germany, GG Art. 97; Spain, CE Art. 117).
#
# Not here yet: suspending or banning a member (`user.update_status`), which takes a vote of all members, except that a rule
# suspends who does not pay the realm's fees until they do (see debts.py). In Spain it takes a final judgment to lose the vote
# (Ley Orgánica 5/1985, Art. 3), in Germany a conviction to lose the right to hold office (Strafgesetzbuch § 45). But
# Parliament stands above Justice and may decide in its place, so a majority in Parliament could ban its opponents.
#
# Nor is a judge harder to remove than to appoint, for the same reason: Parliament's ordinary vote does both. Elsewhere
# it takes more. Germany: only a court's decision (GG Art. 97). Spain: only for a cause the law names (CE Art. 117).
# United States: impeachment, with two thirds of the Senate (Constitution, Art. I, section 3). United Kingdom: both
# Houses, for a senior judge (Senior Courts Act 1981, section 11).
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
