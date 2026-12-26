"""Economy: the realm's money, under the Government."""

# The Government drafts the budget and Parliament approves it (Spain, CE Art. 134); in Germany the budget is a law
# (GG Art. 110). Parliament can do that here from above, but Economy can also adopt a budget for its own fund.
# Land is valued for its taxes by a state office (Spain, the Catastro: Real Decreto Legislativo 1/2004, Art. 4).
ECONOMY = {
    "name": "Economy",
    "parent": "Government",
    "description": "The realm's money: treasury, budgets, taxes and their collection.",
    "fund": "DEPT-ECONOMY",
    "permissions": ["treasury.view", "treasury.manage", "transfer.create", "transfer.delete", "tax.assess",
                    "land.assess", "invoice.refresh", "org.manage_budget", "document.manage"],
    "positions": [{"title": "treasurer", "headcount": 1, "salary": 4500},
                  {"title": "tax_officer", "headcount": 4, "salary": 2800}],
}
