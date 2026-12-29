# For agents working on the codices

- **Size:** max 110 files and 4,500 lines of code in the whole repo. Files are all files in git. Lines are code and tests, without blank lines, comments, lockfiles and generated files.

**The core of a realm is agnostic; the codex is where a realm chooses how it is governed.** The same core runs a direct
democracy, a parliament, a company or a dictatorship. So every rule about how a realm decides belongs here, not in GGG and
not in the core of Realms GOS:

- who holds which permission, and which body decides what;
- how votes are counted: majorities, quorums, ties, vetoes, a second vote, a second chamber;
- what budgets, contracts, courts, licences and tenders allow.

Where a codex says nothing, the realm uses the default codex, `src/realm_backend/default_codex` in realms-gos. A codex
replaces a part of it with a hook of the same name.

Do not:

- ask for a change of the core to get a rule of a codex: write the hook here;
- fix a bug in how a codex decides by adding a check to the core;
- write a rule without saying in a comment where it comes from, such as the countries that have it.
