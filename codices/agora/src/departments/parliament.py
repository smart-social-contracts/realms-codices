"""Parliament: above the Government and Justice, so it can appoint and remove ministers and judges."""

# The Government answers to it:
# - Germany: the Bundestag elects the Chancellor and can replace them (GG Art. 63, 67).
# - Spain: the Congress votes the President of the Government in and can vote them out (CE Art. 99, 113).
# In both, the head of government then picks the ministers (GG Art. 64, CE Art. 100). Here Parliament fills the seats
# until the Government has enough ministers to vote on the rest itself.
#
# It has a say in who the judges are:
# - Spain: the two chambers propose eight of the twelve constitutional judges (CE Art. 159).
# - Germany: the two chambers elect the judges of the Constitutional Court (GG Art. 93(2)).
# - United States: the President's judges need the Senate's consent (Constitution, Art. II, section 2).
#
# It decides what a late taxpayer owes (see debts.py): taxes and their surcharges are set by law in both countries (Spain,
# CE Art. 133; Germany, GG Art. 105). It also decides when the realm goes from one stage to the next, as when money starts to
# flow (beta): not taken from a country, as none has such stages.
#
# More than half of all its seats must agree. That is stricter than an ordinary law in Spain, where half of the members
# present is the bar (CE Art. 79), or in Germany, where it is half of the votes cast (GG Art. 42).
#
# Not here yet, because the realm's software cannot do it: a Senate that may reject a law, and Parliament passing it all
# the same with two thirds of its seats. In Germany that takes two thirds if two thirds of the Bundesrat objected, else
# more than half of the members (GG Art. 77); in Spain more than half of the Congress is enough (CE Art. 90).
PARLIAMENT = {
    "name": "Parliament",
    "description": "The members' representatives: they propose the realm's laws and taxes, decide on the budget, "
                   "and appoint and remove the Government and the judges.",
    "fund": "DEPT-PARLIAMENT",
    "permissions": ["codex.revert", "governance.update", "tax.manage", "org.set_policy", "org.appoint",
                    "org.expel", "realm.set_stage", "codex.configure", "proposal.manage", "treasury.view", "document.manage"],
    "positions": [{"title": "speaker", "headcount": 1, "salary": 5000},
                  {"title": "representative", "headcount": 5, "salary": 4000}],
}
