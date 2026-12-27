# Agora, by chapters

The parliamentary democracy of [`codices/agora`](../../codices/agora/README.md) as chapters of a layered codex. A realm
**adopts** them as its own layer, so it can also follow the legislation of the realms above it: Spain can have Agora's
Parliament and the EU's data protection.

| Chapter | What it holds | Who changes it |
|---|---|---|
| `organization` | departments, courts, voting rules, how many of the seats must agree | the whole realm |
| `membership` | the welcome and the fees | the whole realm |
| `payroll` | the salaries | the whole realm |
| `debts` | surcharge, suspension, and the rights back | the whole realm |
| `finances` | the numbers of debts and salaries | Parliament, within limits |
| `amendment` | who may change each chapter | the whole realm |

In a realm that is a member of another, such as Spain in the EU, the Government decides Spain's word in the votes of the
member realms (`organization`). Parliament also brings in the legislation from above, unless it writes on one of these
chapters. A vote of the whole realm may change anything.

## How many must agree

More than half of a department's seats, and all of them in Justice, as in the
[single-file Agora](../../codices/agora/README.md#how-many-seats) and by the same rules:

- **More seats raise it; fewer seats do not lower it.** Otherwise a few people could take seats away, vote by vote, until
  one of them decided for all. To lower it takes a vote of its own (`department_set_policy`), or a new version of
  `organization`, which the whole realm votes on.
- **It is never one person,** unless the whole realm votes so, nor may one person decide for a department above. A
  department with a single seat, or with too few people for its majority, decides nothing: the one above it does, and for
  Parliament that is the whole realm. Parliament may still create other departments, where one person may decide.
  What counts is the seats: Parliament chooses who sits in them, which may also be an AI agent that a member supervises,
  and the agent's vote counts as one more.
- **A rule that the realm voted stays,** whatever happens to the seats and salaries, also in a new version.

## Who does not pay

A tax, fee or surcharge past its date is followed up every hour, a batch at a time, in the steps that
[`debts.py`](debts.py) lists with the countries they come from. Before it suspends a member the realm asks the ledger
whether they have paid, and it suspends nobody while the ledger does not answer. The rights come back at once when the
member has their payment checked (`invoice_check`). When the realm finds the payment by itself they come back in one of
the next runs, each of which looks at up to 100 members.

Only two kinds of debt suspend: the fees and surcharges the codex bills itself, which no officer may add to, and a tax
that its payer declared. What an officer bills or assesses, and what was billed before this chapter ran or while it did
not, suspends nobody. A tax still takes the surcharge and a part of a salary.

## Adopting it

```bash
realms legislation propose legislation --realm eu/es --adopt agora --replaces none --commit <commit> \
  --url https://.../agora.json --out agora.json
```

It writes a change list that sets `eu/es/organization`, `eu/es/debts` and the others with these files' bytes, and prints
the address and checksum to propose. From then on they are the realm's own law, and it changes them by its own votes. They
do not reach the realms that follow it unless it lists them in a release.

## Differences from the single-file Agora

- The membership fee is billed **every calendar month**; the single-file one bills it once, at beta. Who joins a realm
  that already bills pays the registration in that month, and no fee.
- No department can vote that one person is enough for its decisions, or for those of a department under it. The realm does
  not let the single-file one refuse that.
- An unpaid tax that its payer declared suspends them too; the single-file one cannot tell it from an assessed one.
- The fees are in hundredths of the currency, whole numbers: a chapter has no decimals.
- In a realm with quarters the institutions are created in the capital only. The fees and debts are handled in each quarter.

A realm runs a single-file codex or a layered one, never both. The setup wizard offers the single-file one.
