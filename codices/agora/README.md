# Agora Codex

The **incumbent migration** codex: an existing public administration replaces its entire IT infrastructure with Realms GOS in a **1-to-1 migration**. Onboarding is by **bulk import or manual entry by the Civil Registry, or an invitation from the realm's admin** — there is **no ZK passport** step (legitimacy is inherited from the existing administration). Imported citizens become active members immediately.

The realm follows the standard lifecycle (`alpha → beta → production → …`). During the **migration phases (alpha/beta)** members **pay nothing**: the member dashboard shows their declaration and any *potential future* tax deadlines so they can prepare, and the codex describes for the public dashboard the **percentage of population migrated** and the **departments** coming online, which it does not show yet (see *Settings*). Quarters are **well-defined in advance**, each mapped to specific zones. A registration invoice is only issued once the realm is live (beta/production) and a fee is configured.

## Hooks (`backend/hooks.py`)

| Hook | What it does |
|------|--------------|
| `init` | Enforces invite-only registration, names the realm if unnamed, seeds departments, positions and courts |
| `on_user_register` | Alpha: a welcome notice, nothing to pay. Beta/production: registration invoice + notice |
| `on_stage_change` | Entering beta: membership invoice for every non-admin member, payroll for each salaried department |

`on_stage_change` bills at `beta`, which no operation of the realm reaches yet: only the launch changes the stage,
to `alpha`.

## Who decides

- **The whole realm.** Administration, the root department, decides by a vote of all members under the realm's voting
  rules: payments from the General fund, the voting rules, the realm's configuration, codex and extension installs,
  roles and profiles, members added without naming a department, and the seats of a department with too few officers
  to decide. In setup the founder decides these alone; from the launch each is a proposal.
- **Each department** decides by more than one of its seats, as `seed.departments[].policy` in `manifest.json`
  declares: payments from its fund, payroll, its tenders, who sits in it and its own policy. An officer alone files a
  proposal there and changes nothing until enough of the department agree. While a department has fewer officers than
  its policy needs, the realm votes on its seats, and a realm-wide proposal (`proposal_create` with no department) can
  carry anything else it decides.
- **One officer** does the everyday work, which the realm does not put to a vote: cases and verdicts,
  enforcement records, tax assessments, invoices, a member's details.
- **Adding people.** The Civil Registry adds members with `user_add` or `user_import` naming the department
  (`"department": "Civil Registry"`): two of its officers approve each. Without the department, the realm votes. Its
  seats hand out no invitation codes, since the realm puts no invite without a seat to a vote; whoever holds the
  founder's `admin` profile can still invite.
- **A small realm.** With one member, that member's yes decides at once. With a few, a proposal passes when all have
  voted, or at the end of its window with the quorum met and more yes than no.

## Settings

- The realm applies `governance` when the codex is installed in setup: `voting_window_days`, `quorum_percent` and
  `approval_threshold` become the realm's voting rules, which the founder may still change before the launch. It also
  applies the departments, policies, seats and courts of `seed`.
- The hooks read `onboarding.registration.open_registration`, `fees` and `membership.invoice_validity_days`.
- `dashboard.public` and `lifecycle.population_target` are meant for the public dashboard, which does not show them
  yet: it asks the realm_settings extension for them, whose backend the realm does not install. Nothing holds the
  realm to that target.
- `parameters` lists what a founder is meant to tune, with the ranges this codex advises. No setup wizard reads it
  yet, and the realm accepts any value `governance_update` accepts.

## Territory mode

`incumbent` (`manifest.json → onboarding.territory_mode`). Informational: the realm does not read it.

## Dependencies (extensions)

Declared in `manifest.json` (`access_manager`, `member_manager`, `justice_litigation`, `land_registry`, …). No passport verification step.

## Reference data

`manifest.json → seed`: departments (permissions, fund, policy, salaried positions) and the court hierarchy of the Justice department.

## Usage

```bash
realms realm create --template agora
```
