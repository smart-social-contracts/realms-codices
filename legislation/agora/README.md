# Agora, by chapters

The parliamentary democracy of [`codices/agora`](../../codices/agora/README.md) as chapters of a layered codex. A realm
**adopts** them as its own layer, so it can also follow the legislation of the realms above it: Spain can have Agora's
Parliament and the EU's data protection.

| Chapter | What it holds | Who changes it |
|---|---|---|
| `organization` | departments, courts, voting rules, majorities that follow the seats | the whole realm |
| `membership` | the welcome and the fees | the whole realm |
| `payroll` | the salaries | the whole realm |
| `debts` | surcharge, suspension, and the rights back | the whole realm |
| `finances` | the numbers of debts and salaries | Parliament, within limits |
| `amendment` | who may change each chapter | the whole realm |

In a realm that is a member of another, such as Spain in the EU, the Government decides Spain's word in the votes of the
member realms (`organization`). Parliament also brings in the legislation from above, unless it writes on one of these chapters. A vote of the whole realm
may change anything.

## Adopting it

```bash
realms legislation propose legislation --realm eu/es --adopt agora --replaces none --commit <commit> \
  --url https://.../agora.json --out agora.json
```

It writes a change list that sets `eu/es/organization`, `eu/es/debts` and the others with these files' bytes, and prints
the address and checksum to propose. From then on they are the realm's own law, and it changes them by its own votes. They
do not reach the realms that follow it unless it lists them in a release.

## Differences from the single-file Agora

- The membership fee is billed **every calendar month**; the single-file one bills it once, at beta.
- The fees are in hundredths of the currency, whole numbers: a chapter has no decimals.
- In a realm with quarters the institutions are created in the capital only. The fees and debts are handled in each quarter.

A realm runs a single-file codex or a layered one, never both. The setup wizard offers the single-file one.
