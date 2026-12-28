# Syntropia Codex

A **direct democracy**, for a new city built from scratch. Any citizen proposes anything, and all citizens decide. There is
no parliament, no government and, from the launch on, no administrator: the founder is a citizen like the others.

## The code

A realm takes one file, `backend/hooks.py`, built from `src/` and from [`codices/common`](../common), which holds what the
codices share. Edit those files, then run `python scripts/build_codex.py syntropia` in the repository's folder.

```text
src/
├── codex.py         where to start: the hooks
├── setup.py         init, and the launch, where the founder's powers end
├── newcomers.py     on_user_register: the deposit, and the vote once it is paid; assign_quarter: where they live
├── growth.py        count_citizens: at critical mass, the city is asked whether to enter beta
├── taxes.py         bill_taxes: bills the taxes the city voted
└── departments.py   the registrars and the judges
```

## Who decides

- **All citizens, on everything.** A proposal can carry any act of the realm: a tax, a payment, a law, a new department, who
  is a registrar. It stays open for a week, or until all have voted, and passes with more yes than no votes and the quorum in
  `governance`.
- **Helpers work on single cases, and decide nothing for the city.** The city elects them, pays them and removes them:
  - 3 **registrars** (Registry) check who somebody is, invite them and keep the register;
  - 3 **judges** (Justice) rule on disputes between citizens.
- **The codex does what is routine:** it bills the fees and the taxes the city voted, pays the helpers and follows up late
  payments. No officer assesses a tax.

The realm keeps the helpers' seats in two departments. Each asks for more votes than it has seats, so neither can decide
anything, not even on its own seats.

## Becoming a citizen

1. A registrar checks who you are and gives you an invitation. Without that check, whoever pays more deposits would have
   more votes.
2. You join with it, and wait: you can read, pay and bring a dispute, but not vote, propose or hold a seat.
3. You pay the deposit (*a house in a zone*, `fees.deposit`), and vote from the next proposal on. With the deposit set to 0,
   the invitation is enough.

In setup the founder invites, and should seat the first registrars before the launch. A city launched without one elects one
by a vote. A ZK passport is optional: a city that wants it installs the `passport_verification` extension.

## The stages

- **alpha:** the city grows, and nobody pays more than the deposit. At `lifecycle.critical_mass` citizens the codex puts the
  step to beta to a vote. Any citizen can propose it before.
- **beta and production:** the monthly fee (`fees.monthly_membership`), the helpers' salaries and the voted taxes begin.

A tax policy that a vote adopts is billed for the current period (`taxes.period_months`), and a later one from the next
period on. One that the founder adopts in setup is billed only once the citizens have voted on a tax policy.

## Settings

`parameters` in `manifest.json` lists what the city can change by a vote (`codex_setting_set`), with the range of each.
`quarter.max_population` limits a quarter (0: no limit). `governance` becomes the realm's voting rules when the codex is
installed in setup. `dashboard.public` and `go_live_target` are meant for the public dashboard, which does not show them yet.

## Cities on version 1

Version 1 had a Congress and six departments. A city launched on it keeps them, and its administrators, until its citizens
vote them away: the codex takes no office from anybody. It gets the monthly fees and salaries, the follow-up of late
payments and, for who joins from then on, the deposit before the vote. There, the department Economy goes on assessing the
taxes.

## Usage

On your machine, with the `realms` command
([getting started](https://github.com/smart-social-contracts/realms-gos/blob/main/docs/getting-started.md)), version 0.8.3 or
later: with an earlier one the codex does not find the taxes that were voted, and bills none. The extensions are the
`dependencies` of `manifest.json`, from
[realms-extensions](https://github.com/smart-social-contracts/realms-extensions), with their pages built.

```bash
realms local start                                           # a local network with a realm in setup
realms local publish <realms-extensions>/extensions/<id> ... # each of the extensions
realms local publish codices/syntropia
realms local setup --codex syntropia                         # installs it and launches the realm
realms local status                                          # the address to open in a browser
```
