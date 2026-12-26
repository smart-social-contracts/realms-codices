# Dominion Codex

A demo codex for a direct democracy with taxation, in its own currency (`DOM`).

## Hooks (`backend/hooks.py`)

| Hook | What it does |
|------|--------------|
| `init` | Names the realm if unnamed |
| `on_user_register` | Registration invoice in DOM and a welcome notice (pay; a ZK passport only where the realm offers one) |

The codex sets no tax. A Dominion realm adopts its taxes by a realm-wide vote (`tax_policy_propose`), for example
progressive brackets on income (10% ≤ 10,000, 20% ≤ 50,000, 30% above), and the realm assesses them (`tax_assess`);
proposals and votes are the realm's own operations.

## Who decides

Every call the realm governs is a vote of all citizens under the realm's voting rules (`seed` declares this policy for
Administration, the root department): payments from the realm's funds, the voting rules, the configuration, codex and
extension installs, roles, profiles and members added by the realm. In setup the founder decides these alone; from the
launch each is a proposal. With one citizen, that citizen's yes decides at once; with a few, a proposal passes when all
have voted, or at the end of its window with the quorum met and more yes than no. Dominion seeds no departments.

## Settings

- The realm applies `governance` when the codex is installed in setup: `voting_window_days`, `quorum_percent` and
  `approval_threshold` become the realm's voting rules, which the founder may still change before the launch.
- The hooks read `fees.registration` and `membership.invoice_validity_days`.
- `currency` names the realm's own currency, DOM. The realm uses the currency its founder sets in setup;
  `realms mundus` sets it from this block.

## Usage

On your machine, with the `realms` command
([getting started](https://github.com/smart-social-contracts/realms-gos/blob/main/docs/getting-started.md)).

```bash
realms local start                                           # a local network with a realm in setup
realms local publish codices/dominion
realms local setup --codex dominion                          # installs it and launches the realm
realms local status                                          # the address to open in a browser
```
