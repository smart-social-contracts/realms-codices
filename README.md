# realms-codices

The first-party codices of [Realms GOS](https://github.com/smart-social-contracts/realms-gos). A
codex is a realm's laws and settings as code; each realm runs exactly one.

| Codex | For |
|---|---|
| [`agora`](codices/agora) | A parliamentary democracy, for an existing public administration moving to Realms one-to-one |
| [`dominion`](codices/dominion) | A dictatorship: the Government decides everything, by a vote among its own members |
| [`syntropia`](codices/syntropia) | A direct democracy, for a new city: any citizen proposes and all decide, with no parliament or government |

```text
codices/<id>/
├── manifest.json     kind: codex, codex_api_version: 2, hooks, capabilities, configuration, seed
├── backend/hooks.py  the hooks, using ggg_sdk: the one file a realm takes
└── src/              the hooks in several files, joined by scripts/build_codex.py

codices/common/       what the codices share; a file of the same name in a codex's src/ takes its place
├── members.py        on_user_register: the welcome, and the invoice once the realm bills
├── billing.py        what starts at beta, and bill_beta: the fees
├── payroll.py        pay_salaries: the salaries, in batches, what is owed of earlier months first
├── debts.py          who does not pay: surcharge, suspension, and their end
├── updates.py        what a new version changes in a realm that runs an earlier one
├── seats.py          how many seats decide, also when their number changes
├── launch.py         the launch: the founder's powers end, and an invitation gives no role
└── settings.py       what the files share: names, fees, the three courts and what a judge may do
```

A change in `codices/common` changes every codex: build all three, and give each a new version.

## Documentation

In realms-gos, [`docs/codices/`](https://github.com/smart-social-contracts/realms-gos/tree/main/docs/codices):

- [What a codex is](https://github.com/smart-social-contracts/realms-gos/blob/main/docs/codices/README.md): hooks, capabilities, configuration, install
- [SDK](https://github.com/smart-social-contracts/realms-gos/blob/main/docs/codices/sdk.md): `ggg_sdk` reference
- [Build, test, publish](https://github.com/smart-social-contracts/realms-gos/blob/main/docs/codices/build-test-publish.md)

## Tests

```bash
REALM_BACKEND=<realms-gos>/src/realm_backend pytest tests
```

Runs every codex's hooks with the realm's SDK against canned reads. `REALM_BACKEND` defaults to the
realms-gos checkout this repository is a submodule of.

## End-to-end testing

`tests/e2e` runs a codex on the real realm wasm with a real token ledger, on PocketIC: a local Internet Computer, with
nothing deployed. Each codex goes from the launch to beta, by a vote of whoever decides there, and the tests check on the
ledger that the citizens are billed and the officers paid. They need a realms-gos checkout, which they build the wasm
from, and the PocketIC server that [test-codices.yml](.github/workflows/test-codices.yml) names; without `POCKET_IC_BIN`
they do not run.

```bash
pip install -r <realms-gos>/requirements.txt pytest pocket-ic==3.1.2 cryptography cbor2  # Python 3.10
POCKET_IC_BIN=<pocket-ic> REALM_BACKEND=<realms-gos>/src/realm_backend pytest tests/e2e
```

The journeys a codex must pass (join as admin or member, public visitor,
voting, vault, extension mount sweep, lifecycle phases) and the PASS/FAIL
report format are written down in [docs/e2e-journeys.md](docs/e2e-journeys.md).
The others are still to be built, as deterministic geister scenarios running the real realm
wasm and the codex on PocketIC.
