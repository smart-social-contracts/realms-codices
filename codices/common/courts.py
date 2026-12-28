"""The courts."""

# Three levels, named as the federal courts of the United States, whose constitution sets the Supreme Court and leaves
# the ones below it to Congress (Art. III, section 1). Appeals go from a court to its parent, which comes before it.
COURTS = [
    {"name": "Supreme Court", "level": "supreme", "jurisdiction": "Realm-wide", "scope": "capital"},
    {"name": "Court of Appeals", "level": "appellate", "jurisdiction": "Realm-wide — Appeals", "scope": "capital",
     "parent": "Supreme Court"},
    {"name": "District Court", "level": "first_instance", "jurisdiction": "General", "scope": "quarter",
     "parent": "Court of Appeals"},
]

# What a judge does alone, in the cases of the court where they sit.
JUDGE = ["dispute.view_all", "dispute.accept", "dispute.reject", "dispute.assign", "evidence.evaluate", "resolution.draft",
         "resolution.issue", "resolution.finalize", "resolution.query", "resolution.modify_terms",
         "resolution.link_contract", "appeal.allow", "fine.apply", "nft.freeze", "document.manage", "notification.send"]
