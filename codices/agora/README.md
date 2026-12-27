# Agora Codex

A **parliamentary democracy**, and the **incumbent migration** codex: an existing public administration replaces its entire IT infrastructure with Realms GOS in a **1-to-1 migration**. Onboarding is by **bulk import or manual entry by the Government, or an invitation from the realm's admin** — there is **no ZK passport** step (legitimacy is inherited from the existing administration). Imported citizens become active members immediately.

The realm follows the standard lifecycle (`alpha → beta → production → …`). During the **migration (alpha)** members **pay nothing**: the member dashboard shows their declaration and any *potential future* tax deadlines so they can prepare, and the codex describes for the public dashboard the **percentage of population migrated** and the **departments** coming online, which it does not show yet (see *Settings*). Quarters are **well-defined in advance**, each mapped to specific zones. A registration invoice is only issued once the realm is live (beta/production) and a fee is configured.

## The code

A realm takes one file, `backend/hooks.py`. It is built from `src/`: edit those files, then run
`python scripts/build_codex.py agora` in the repository's folder.

```text
src/
├── codex.py          where to start: the hooks
├── setup.py          init: creates the departments and courts
├── members.py        on_user_register: the welcome, and the invoice once the realm bills
├── billing.py        on_stage_change and bill_beta: what starts at beta
├── payroll.py        pay_salaries: the salaries, in batches, what is owed of earlier months first
├── debts.py          who does not pay: surcharge, suspension, and their end
├── updates.py        what a new version changes in a realm that runs an earlier one
├── seats.py          how many seats decide, also when their number changes
├── courts.py         the three courts
├── settings.py       names the files share
└── departments/      parliament.py, government.py, economy.py, justice.py: seats and powers of each
```

Comments name the countries a rule follows, with the provision.

## Hooks

| Hook | What it does |
|------|--------------|
| `init` | Enforces invite-only registration, names the realm if unnamed, sets the quorum, threshold and days of a vote of the whole realm, creates the departments, their seats and the courts that do not exist yet, and changes in the others what this version changes. What the realm voted for itself stays |
| `on_user_register` | Alpha: a welcome notice, nothing to pay. Beta/production: registration invoice + notice |
| `on_stage_change` | Entering beta: the start of the three functions below |
| `bill_beta` | Every hour from beta on, 100 members at a time until each who was one at beta had their turn: a membership invoice, except for administrators |
| `pay_salaries` | Every hour from beta on: each department pays up to 50 of the salaries it owes of each month, the oldest month first and at most a year back, as far as its fund goes. Up to 30 % of a salary pays the employee's own overdue taxes and fees, never a court's fine |
| `collect_taxes` | Every hour from beta on: asks the ledger about the invoices past their date, adds a surcharge of 5 % to a late tax or fee, and suspends the member 30 days later, once the ledger has said again that it is unpaid. An unpaid surcharge suspends too. Only what the codex billed itself suspends: not a tax, nor an invoice or surcharge of an officer |
| `on_invoice_paid` | Ends that suspension with the payment of the last fee or surcharge past its date |
| `check_appointment` | Refuses a new office to a member suspended for a debt |
| `on_seats_change` | A department with more seats needs more votes, unless it voted a rule of its own |

The launch puts the realm in `alpha`. Parliament then votes to enter `beta` and `production` (`realm_stage_set`), and
sets the days, surcharge and shares above (`codex_setting_set`).

## Departments

`init` creates them from `src/departments/`, so a founder creates none by hand. A department's name is
its key: `init` runs again on every install and changes in the ones that exist only what the new version changes.

```text
Administration        the root department, which every realm starts with: a vote of all members
└── Parliament        6 seats to start with, more than half must agree
    ├── Government    5 seats, more than half
    │   └── Economy   5 seats, more than half
    └── Justice       3 seats, all of them
```

A department may decide in the place of the ones under it. That is why the Government and Justice stand under Parliament:
it lets Parliament appoint and remove ministers and judges.

### How many seats

The numbers are a start for a small realm, not a rule: a realm of thousands may want 200 judges. The codex works out how
many must agree from the seats, so changing a `headcount` in `src/departments/` is enough before the departments exist.

Afterwards a vote changes them (`position_edit` with the new `headcount`), of the department or of one above it. How many
must agree then follows by these rules:

- **More seats raise the majority** in the same vote: from 6 seats to 11, Parliament goes from 4 votes to 6. A department
  that voted a rule of its own (`department_set_policy`) keeps it.
- **Fewer seats do not lower it.** Parliament cut to 4 seats still needs 4 votes, until `department_set_policy` is voted
  too: whoever votes to take seats away does not also make the next decisions easier.
- **The codex never sets it to one person.** With a single seat a department needs 2 votes, which it cannot get. A
  department can still vote it for itself: see [below](#what-the-realm-does-not-hold-yet).
- **A department with too few people for its majority decides nothing:** the one above it does, and for Parliament that is
  the whole realm.

## Who decides

Who may do what follows what most parliamentary democracies do today.

- **Parliament** proposes the laws, voting rules and taxes, which the whole realm votes on. It appoints the Government
  while that has too few ministers to decide, and by a proposal of its own it can at any time remove a minister, appoint
  one or adopt the budget of Economy.
- **Parliament also appoints the judges.** Justice decides by all of its seats, so while one is free it can pass no
  vote and Parliament fills it. Being above Justice, Parliament can also remove a judge, change Justice's seats and voting
  rule, and decide its budget and payments, until the realm's software lets a codex rule that out. It has no part in a
  case: only a judge accepts a dispute, issues a verdict or freezes a parcel.
- **The Government** adds members (`user_add` or `user_import` with `"department": "Government"`), runs tenders, decides
  who joins its ranks, and can decide in the place of Economy. A minister alone answers applications, grants and revokes
  licences, verifies identities and scores bids.
- **Economy** collects taxes, values land for them, drafts budgets and makes the payments from its fund. Once a budget is
  adopted, the realm refuses a payment above its line.
- **Justice** takes in disputes and rules on them. To rule, a judge also needs a seat in a court (`judge_appoint`), which
  the whole realm votes on. One judge can freeze a parcel in dispute.
- **The whole realm** decides the rest, by a vote of all members under the realm's voting rules: payments from the
  General fund, codex and extension installs, the configuration, roles and profiles, suspending or banning a member, and
  who sits in Parliament while it
  has too few representatives to decide. It can also carry anything a department decides.
- **One officer** proposes, and changes nothing until enough of the department agree. Everyday work the realm does not
  put to a vote stays one officer's: applications, licences, cases, tax assessments, invoices, a member's details. Each
  department keeps its own documents. No seat hands out invitation codes, since one officer could then add members
  without a vote; whoever holds the founder's `admin` profile can still invite.
- **In setup** the founder decides what the root decides. Seat Parliament, and it appoints the Government and the judges:
  once more than half of it is seated, that is Parliament's vote and no longer the founder's.

### What the realm does not hold yet

Agora is meant to work like this, as most parliamentary democracies do, but the realm's software has no way to say it
today:

- **No department lets one person decide.** A department votes on its own rule and on those of the departments under it,
  and the realm does not ask the codex first. So 4 of the 6 seats of Parliament can vote that one of them is enough, for
  Parliament or for Justice.
- **The seats follow the number of members.** Someone has to put the change to a vote.
- **Two thirds of Parliament decide how many judges and representatives there are.** A department decides everything by
  one rule. A proposal can ask for two thirds of the seats (`threshold`), but nobody has to. With the 6 seats Parliament
  starts with, more than half is 4, which is two thirds already.
- **Only Parliament appoints judges.** A department decides on its own seats, so a full bench that is unanimous can add
  one and fill it. One judge against stops that, and Parliament can undo it.
- **Parliament passes laws, and members vote in elections only.** Voting rules, taxes, loans and codex installs are the
  root's decisions, so Parliament proposes them and all members vote. The same goes for payments from the General fund,
  which the Government is to make within the budget, and for a judge's seat in a court: Parliament appoints the judge to
  Justice, and all members vote on the court where they sit.
- **Two thirds of Parliament and two thirds of the Senate change the basic rules:** what each body may do, how its seats
  are filled, and this rule. Here Parliament cannot insist against the Senate.
- **Only Parliament approves the budget.** It can, but Economy can also adopt a budget for its own fund by itself.
- **Only a court suspends or bans a member.** Parliament may decide in the place of Justice, so if the judges could, a
  majority in Parliament could ban its opponents.
- **A judge is removed only for a cause, by a court.** Parliament's ordinary vote does it today, because Justice is
  under it. In Germany it takes a court's decision (Grundgesetz, Art. 97), and in Spain a cause the law names (Constitución,
  Art. 117).
- **Justice strikes down laws.** A verdict binds the parties to a case; undoing a law takes a vote of all members.
- **A Senate stands beside Parliament,** with the same number of seats for every quarter. A law needs both chambers; if
  the Senate rejects it, Parliament can still pass it with two thirds of its seats. In Germany that takes two thirds or
  more than half of the members, depending on how many objected (Grundgesetz, Art. 77); in Spain more than half of the
  Congress (Constitución, Art. 90). A proposal goes to one body only, and
  only members of the capital can sit in its departments, not those of a quarter.
- **Members elect Parliament every four years, voting for parties in a secret ballot.** An organization can be a party
  (`kind`), but a ballot only takes yes, no or abstain, members see who voted what, no hook runs on a date, and members
  cannot register an organization. Once more than half of its seats are filled, Parliament decides who fills its other
  seats. Members can still appoint or remove a representative by a realm-wide proposal. A seat has no term.

## Settings

- **From the launch on, what the whole realm decides goes to a vote.** A realm starts with a root department one person may
  decide for, as the founder does in setup. Agora ends that at the launch; otherwise any one member of Parliament could
  change the voting rules or revert the codex alone.
- `init` makes `governance` the realm's voting rules: `voting_window_days`, `quorum_percent` and `approval_threshold`.
  In a realm that has launched it proposes them instead, and the whole realm votes.
  A rule that the founder or a vote has set already stays, and the founder may change them before the launch. The realm
  does not read `governance` by itself, nor the policy that `seed` declares for Administration, the root department.
- The hooks read `onboarding.registration.open_registration`, `fees`, `governance`, `taxes` and
  `membership.invoice_validity_days`.
- `dashboard.public` and `lifecycle.population_target` are meant for the public dashboard, which does not show them
  yet: it asks the realm_settings extension for them, whose backend the realm does not install. Nothing holds the
  realm to that target.
- `parameters` lists what a founder is meant to tune, with the ranges this codex advises. No setup wizard reads it
  yet, and the realm accepts any value `governance_update` accepts.

## Territory mode

`incumbent` (`manifest.json → onboarding.territory_mode`). Informational: the realm does not read it.

## Dependencies (extensions)

Declared in `manifest.json` (`access_manager`, `member_manager`, `justice_litigation`, `land_registry`, …). No passport verification step.

## Realms on an earlier version

Version 2 replaces the departments of version 1 for new realms. A realm that upgrades keeps the ones it has, Congress
and the others, where they are, and gains the Parliament and the Government it lacks, with no one in them. It moves or
deletes departments by its own votes. In Justice and Economy, which both versions have, the seats of version 2 gain the
permissions they lack, and the number of seats, the salaries and the majority stay. Version 1 did not say how many must
agree in Congress, Civil Registry, Justice, Defense, Social Security and Infrastructure, so one person decides there. The
upgrade asks for more than half of their seats, all of them in Justice, unless a vote had set a rule. Departments the
realm created itself stay as they are, also those where one person decides.

From version 2 on, the codex remembers what it set. A later version changes the permissions, seats, salaries and
majorities that differ from the version before, except those the realm has changed by a vote. Other voting rules take a
vote of their own, which the codex opens when the version is installed. Nobody loses an
office by it: a seat with more people in it than the new version gives it keeps its places, and one that is dropped but
taken stays open. That is decided when the version is installed: later, a vote takes them away.

From 2.0.1 on, the codex remembers the invoices it makes, and suspends for no other. Those of an earlier version still
take the surcharge and a part of a salary, but suspend nobody: whoever it had suspended for them gets their rights back in
the hours after the upgrade.

## Usage

On your machine, with the `realms` command
([getting started](https://github.com/smart-social-contracts/realms-gos/blob/main/docs/getting-started.md)). The extensions are the
`dependencies` of `manifest.json`, from
[realms-extensions](https://github.com/smart-social-contracts/realms-extensions), with their pages built.

```bash
realms local start                                           # a local network with a realm in setup
realms local publish <realms-extensions>/extensions/<id> ... # each of the extensions
realms local publish codices/agora
realms local setup --codex agora                             # installs it and launches the realm
realms local status                                          # the address to open in a browser
```
