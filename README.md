# realms-codices

The first-party codices of [Realms GOS](https://github.com/smart-social-contracts/realms-gos). A
codex is a realm's laws and settings as code; each realm runs exactly one.

| Codex | For |
|---|---|
| [`agora`](codices/agora) | A parliamentary democracy, for an existing public administration moving to Realms one-to-one |
| [`dominion`](codices/dominion) | A direct democracy with taxation, in its own currency (DOM) |
| [`syntropia`](codices/syntropia) | A greenfield smart city: a deposit and Know-Your-Citizen data before go-live (ZK passport optional) |

```text
codices/<id>/
├── manifest.json     kind: codex, codex_api_version: 2, hooks, capabilities, configuration, seed
├── backend/hooks.py  the hooks, using ggg_sdk: the one file a realm takes
└── src/              optional (agora): the hooks in several files, joined by scripts/build_codex.py
```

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
nothing deployed. `test_agora_beta.py` takes Agora from alpha to beta and checks on the ledger that the citizens are
billed and the officers paid, month after month. It needs a realms-gos checkout, which it builds the wasm from, and the
PocketIC server that [test-codices.yml](.github/workflows/test-codices.yml) names; without `POCKET_IC_BIN` it does not
run.

```bash
pip install -r <realms-gos>/requirements.txt pytest pocket-ic==3.1.2 cryptography cbor2  # Python 3.10
POCKET_IC_BIN=<pocket-ic> REALM_BACKEND=<realms-gos>/src/realm_backend pytest tests/e2e
```

No operation of the realm moves it to beta yet, so the test sets the stage itself (`Realm.enter` in `conftest.py`).

The journeys a codex must pass (join as admin or member, public visitor,
voting, vault, extension mount sweep, lifecycle phases) and the PASS/FAIL
report format are written down in [docs/e2e-journeys.md](docs/e2e-journeys.md).
The others are still to be built, as deterministic geister scenarios running the real realm
wasm and the codex on PocketIC.
