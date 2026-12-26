# Syntropia Codex

The **greenfield** codex: a brand-new sovereign smart city built from scratch, onboarding citizens who did not previously exist as a population.

Because legitimacy is **earned** (not inherited from an existing administration), Syntropia onboards new citizens with strong identity and commitment:

1. **Deposit** — each citizen pays a deposit (*a house in a zone*) to secure their place.
2. **Know-Your-Citizen (KYC)** — real citizen data, entered on the member's *Account* page and shared with the
   *Citizenship & Identity* department, which reviews it before the city goes live.

A **ZK passport** (one person = one citizenship) is optional: a realm that wants it installs the
`passport_verification` extension once a verifier it trusts is reachable. Until 1.1.0 it was a dependency, so every
Syntropia realm sent its citizens to a single outside service as their first step; when that service's domain stopped
resolving (November 2026) the step became a dead end for everyone.

**What the realm enforces.** Citizens join by invitation: `init` keeps registration closed, and an admin hands out
invitation links or codes (*Role Manager* → *Invitations* → *Generate Invitation*, or `invite_create`). The realm makes a citizen an
active member when they join, and an active member votes on every realm-wide proposal from the next one that opens; it
does not hold membership or the vote back until the deposit is paid and the Know-Your-Citizen data is in.
`onboarding.identity_requirements` in `manifest.json` describes what the city asks of its citizens; nothing in the
realm reads it as a gate. Earlier versions listed `passport_zk` and `passport_verified` there, which suggested a
passport gate that never existed, and opened registration to anyone (until 1.2.0).

The codex describes a **go-live countdown**, a **live citizen counter** and progress toward **critical mass** for the
public dashboard, which does not show them yet (see *Settings*).
**Member voting is open from the launch**, in every phase.

## Hooks (`backend/hooks.py`)

| Hook | What it does |
|------|--------------|
| `init` | Keeps registration by invitation, names the realm if unnamed, seeds departments, positions and courts |
| `on_user_register` | Deposit invoice (a house in a zone) and the three steps to citizenship |
| `on_stage_change` | Entering beta: the payroll, and the start of `bill_beta` |
| `bill_beta` | Every hour from beta on, 100 citizens at a time until each who was one at beta had their turn: a membership invoice, and a request to submit their real identity |
| `assign_quarter` | Home quarter of a joiner: the preferred one if it has room, else the least populated |

Identity submission and review are realm operations (`identity_submit`, `identity_review`); invoice
accounting is done by the realm's treasury. `on_stage_change` acts at `beta`, which no operation of the realm reaches
yet: only the launch changes the stage, to `alpha`.

## Who decides

- **The whole realm.** Administration, the root department, decides by a vote of all citizens under the realm's
  voting rules: payments from the General fund, the voting rules, the realm's configuration, codex and extension
  installs, roles and profiles, members added by the realm, and the seats of a department with too few officers to
  decide. In setup the founder decides these alone; from the launch each is a proposal.
- **Each department** decides by more than one of its seats, as `seed.departments[].policy` in `manifest.json`
  declares: payments from its fund, payroll, its tenders, who sits in it and its own policy. An officer alone files a
  proposal there and changes nothing until enough of the department agree. While a department has fewer officers than
  its policy needs, the realm votes on its seats, and a realm-wide proposal (`proposal_create` with no department) can
  carry anything else it decides.
- **One officer** does the everyday work, which the realm does not put to a vote: identity reviews, cases and
  verdicts, enforcement records, tax assessments, invoices, a citizen's details.
- **A small city.** With one citizen, that citizen's yes decides at once. With a few, a proposal passes when all have
  voted, or at the end of its window with more yes than no.

## Settings

- `init` creates the departments, policies, seats and courts of `seed`.
- **Nothing applies `governance` yet**, neither the realm nor a hook: `quorum_percent` and `approval_threshold` are what the
  city would like. A vote of the whole city lasts a week and passes with more yes than no votes, however few vote. The
  founder before the launch, or a vote after it, sets a quorum with `governance_update`.
- The hooks read `onboarding.registration.open_registration`, `fees`, `lifecycle.deposit_amount` and `deposit_label`,
  `membership.invoice_validity_days` and `quarter.max_population`.
- `dashboard.public`, `lifecycle.critical_mass` and `go_live_target` are meant for the public dashboard, which does
  not show them yet: it asks the realm_settings extension for them, whose backend the realm does not install. Nothing
  moves the city to beta at critical mass, nor live at that date.
- `parameters` lists what a founder is meant to tune, with the ranges this codex advises. No setup wizard reads it
  yet, and the realm accepts any value `governance_update` accepts.

## Territory mode

`greenfield` (`manifest.json → onboarding.territory_mode`). Informational: the realm does not read it.

## Dependencies (extensions)

The shared civic stack declared in `manifest.json` (`access_manager`, `member_manager`, `justice_litigation`,
`land_registry`, …). Optional: `passport_verification`, for ZK passport proofs (see above).

## Reference data

`manifest.json → seed`: departments (permissions, fund, policy, salaried positions) and the court hierarchy of the Justice department.

## Quarters

Syntropia uses **predefined quarters/zones** for now. Placement is the `assign_quarter` hook; capacity is `quarter.max_population` in the manifest (0 = unlimited). Scaling out is the realm's own job.

## Usage

On your machine, with the `realms` command
([getting started](https://github.com/smart-social-contracts/realms-gos/blob/main/docs/getting-started.md)). The extensions are the
`dependencies` of `manifest.json`, from
[realms-extensions](https://github.com/smart-social-contracts/realms-extensions), with their pages built.

```bash
realms local start                                           # a local network with a realm in setup
realms local publish <realms-extensions>/extensions/<id> ... # each of the extensions
realms local publish codices/syntropia
realms local setup --codex syntropia                         # installs it and launches the realm
realms local status                                          # the address to open in a browser
```
