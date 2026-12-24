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

## Settings

- The realm applies `governance` when the codex is installed in setup: `voting_window_days`, `quorum_percent` and
  `approval_threshold` become the realm's voting rules, which the founder may still change before the launch.
- The hooks read `fees.registration` and `membership.invoice_validity_days`.
- `currency` names the realm's own currency, DOM. The realm uses the currency its founder sets in setup;
  `realms mundus` sets it from this block.

## Usage

```bash
realms realm create --template dominion
```
