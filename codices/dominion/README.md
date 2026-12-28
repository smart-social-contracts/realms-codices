# Dominion Codex

A **dictatorship**. One body, the Government, decides everything by a vote among its own members, and fills its own seats.
The citizens pay, apply for licences and bring disputes; they do not propose or vote.

## The code

A realm takes one file, `backend/hooks.py`, built from `src/` and from [`codices/common`](../common), which holds what the
codices share. Edit those files, then run `python scripts/build_codex.py dominion` in the repository's folder.

```text
src/
├── codex.py         where to start: the hooks
├── setup.py         init: creates the Government, the judges and the courts
├── rule.py          who votes: the Government, and nobody else
├── departments.py   the seats and the powers of each
└── words.py         the name and the welcome
```

## Who decides

```text
Administration       the root department, which every realm starts with: here, a vote of the Government's members
└── Government       a head and 4 ministers; more than half of the 5 seats must agree
    └── Justice      3 judges, who decide on cases and on nothing else
```

- **The Government** decides on taxes, money, members, laws, services and its own seats. A minister alone proposes, and does
  the everyday work the realm does not put to a vote: applications, licences, tax assessments, a citizen's details.
- **At once or a day later.** What concerns a department ends with the third yes. What concerns the whole realm (payments
  from the General fund, voting rules, taxes, codex installs, roles) stays open for the voting period, one day, and passes
  with more yes than no, however few ministers vote: the realm waits for the citizens too, who cannot vote.
- **The founder** heads the Government from the launch, unless somebody was seated in setup. Alone, the head seats the first
  ministers with a vote of the whole realm, a day each time; once three sit, their majority decides at once.
- **The judges** are named, paid and removed by the Government.
- **With nobody in the Government** nobody could decide ever again, so the citizens get their vote back until somebody
  sits there. The realm looks every hour.
- **Letting the citizens vote:** the Government can give them `proposal.create` and `proposal.vote` in the profile `member`,
  and the codex leaves that alone. Do it before replacing Dominion with another codex, which would find citizens without a
  vote.

## Money

In the currency that the founder chooses in setup. Nothing is billed in alpha. From beta on, which the Government enters by
its vote:

| Every hour | What it does |
|------------|--------------|
| `bill_beta` | Bills each citizen the monthly fee, `fees.monthly_membership` |
| `pay_salaries` | Pays the Government and the judges for each month, as far as the department's fund goes |
| `collect_taxes` | Adds a surcharge to a late fee, and suspends who still owes it 30 days later, until it is paid |

Who joins from then on pays `fees.registration`. The Government sets its taxes (`tax_policy_propose`) and assesses them
(`tax_assess`).

## Settings

`parameters` in `manifest.json` lists what the Government can change by its vote (`codex_setting_set`), with the range of
each. `governance` becomes the realm's voting rules when the codex is installed in setup.

## Realms on version 1

Version 1 was a direct democracy with no departments. A realm launched on it keeps its citizens' vote and its voting rules:
who voted for a new version did not vote to lose the vote. It gets the Government and the judges as departments with empty
seats, the monthly fee, the salaries and the follow-up of late payments. Version 1 billed in DOM whatever the realm's
currency was; version 2 bills in the realm's.

## Usage

On your machine, with the `realms` command
([getting started](https://github.com/smart-social-contracts/realms-gos/blob/main/docs/getting-started.md)), version 0.8.3 or
later. The extensions are the `dependencies` of `manifest.json`, from
[realms-extensions](https://github.com/smart-social-contracts/realms-extensions), with their pages built.

```bash
realms local start                                           # a local network with a realm in setup
realms local publish <realms-extensions>/extensions/<id> ... # each of the extensions
realms local publish codices/dominion
realms local setup --codex dominion                          # installs it and launches the realm
realms local status                                          # the address to open in a browser
```
