# Syntropia Codex

A **direct democracy**, for a new city built from scratch. Any citizen proposes anything, and all citizens decide. There is
no parliament, no government and, from the launch on, no administrator: the founder is a citizen like the others.

## The code

A realm takes one file, `backend/hooks.py`, built from `src/` and from [`codices/common`](../common), which holds what the
codices share. Edit those files, then run `python scripts/build_codex.py syntropia` in the repository's folder.

```text
src/
├── codex.py         where to start: the hooks
├── setup.py         init: the voting rules and the helpers' seats
├── newcomers.py     on_user_register: the deposit, and the vote once it is paid; assign_quarter: where they live
├── growth.py        count_citizens: at critical mass, the city is asked whether to enter beta
├── taxes.py         bill_taxes: bills the taxes the city voted
└── departments.py   the registrars and the judges
```

## Who decides

- **All citizens, on everything.** A proposal can carry any act of the realm: a tax, a payment, a law, a new department, who
  is a registrar. It stays open for a week, or until all have voted, and passes with more yes than no votes and the quorum in
  `governance`.
- **Every citizen sees what it is about.** From the launch on, citizens see the treasury and its page, where they propose a
  payment, and the page of the realm's settings. Before Realms GOS 0.9.0 they open the two pages by a vote
  (`extension_set_access`).
- **Helpers work on single cases, and decide nothing for the city.** The city elects them, pays them and removes them:
  - 3 **registrars** (Registry) check who somebody is, invite them and keep the register;
  - 3 **judges** (Justice) rule on disputes between citizens. Each needs a seat in Justice (`appoint`) and then one in a
    court (`judge_appoint`), both by a vote of the city. Every citizen who is not suspended can read the verdicts.
- **The codex does what is routine:** it bills the fees and the taxes the city voted, pays the helpers and follows up late
  payments. No officer assesses a tax.

The realm keeps the helpers' seats in two departments. Each asks for more votes than it has seats, so neither can decide
anything, not even on its own seats.

## Becoming a citizen

1. A registrar checks who you are and gives you an invitation. Without that check, whoever pays more deposits would have
   more votes.
2. You join with it, and wait: you can read, pay and bring a dispute, but not vote, propose or hold a seat.
3. You pay the deposit (*a house in a zone*, `fees.deposit`), and vote from the next proposal on. With the deposit set to 0,
   or while the city has named no currency, the invitation is enough.

From the launch on an invitation makes a citizen and gives no role, whoever made it, so no registrar can make another; a
citizen who uses another one loses any role a vote gave them. An invitation to a seat takes a vote of the city, except those
the founder made in setup, which stay valid until revoked. Citizens whom the
city adds by a vote (`user_add`, `user_import`) pay no deposit.

In setup the founder invites, and should seat the first registrars before the launch. A city launched without one elects one
by a vote. A ZK passport is optional: a city that wants it installs the `passport_verification` extension.

## The stages

- **alpha:** the city grows, and nobody pays more than the deposit. At `lifecycle.critical_mass` citizens the codex puts the
  step to beta to a vote. Any citizen can propose it before.
- **beta and production:** the monthly fee (`fees.monthly_membership`), the helpers' salaries and the voted taxes begin. Who
  joins later pays the fee from the next month on.

A tax policy that a vote adopts is billed for the current period (`taxes.period_months`) to who is a citizen then, and a
later one from the next period on. If the city changes how long a period is, the first one that no bill covers yet is billed next. One that the founder adopts in setup is billed only once the citizens have voted on a tax policy.

## Settings

`parameters` in `manifest.json` lists what the city can change by a vote (`codex_setting_set`), with the range of each.
`governance` becomes the realm's voting rules when the codex is installed in setup, and later changes by a vote of its own
(`governance_update`). `quarter.max_population` (0: no limit) only decides which quarter the realm suggests to a newcomer. `dashboard.public` and `go_live_target` are meant for the public dashboard, which does not show them yet.

## Another codex before this one

- **In setup** the founder can try several codices. At the launch the helpers' seats give what this codex says, and all
  others, of another codex or made by the founder, give nothing. The city can give powers by a vote.
- **After the launch**, a city that ran version 1, with its Congress and six departments, or another codex keeps its
  departments, their powers and its administrators until its citizens vote them away, and gets no new ones: the codex takes
  no office from anybody. Where the citizens had no vote, as in Dominion, they get it, and with it the view of the treasury. The
  city gets the monthly fees, the follow-up of late payments and, for who joins from then on, the deposit before the
  vote. The codex pays the salaries of version 1's departments, and there the department Economy goes on assessing the taxes.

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
