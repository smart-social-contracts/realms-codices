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

## Do the codices work on a release of Realms GOS?

[test-codices.yml](.github/workflows/test-codices.yml) answers it for every change, for the release that `REALMS_GOS` names
there, and by hand for any other that is published, from v0.9.0-rc1 on: `gh workflow run test-codices.yml -f
realms_gos=v0.9.0`. The job `works` is green only if all others are. It runs Agora, Dominion and Syntropia one by one, twice:

1. **By script** (`tests/e2e`), on the release's own wasm and a real token ledger, on PocketIC: a local Internet Computer whose
   clock the tests move. [test_every_codex.py](tests/e2e/test_every_codex.py) has what every codex must do: a court case up to
   the fine, a licence, 201 citizens billed up to production (Agora once, the others every month), late payers, a reinstall
   of the realm's code over its data, and the step from the codex's version in v0.1.0. The other files have what only one
   codex does.
2. **In a browser** ([test_browser.py](tests/e2e/test_browser.py)), on a local network with the release's pages and
   extensions: somebody joins, proposes, votes, is refused a vote, pays, goes to court, and opens every page of their menu.
   Each run keeps a film of each codex: *Artifacts*, at the end of the run's page.

Not tried: the step from an earlier release of Realms GOS, signing in with Internet Identity (the tests sign in as gos.earth
does, with keys of their own), and the setup wizard, which Realms GOS tests.

```bash
pip install -r <realms-gos>/requirements.txt <realms-gos>/cli pytest pocket-ic==3.1.2 cryptography "cbor2<6" ic-py==1.0.1 \
  playwright && playwright install chromium                                                    # Python 3.10
export REALMS_GOS=v0.9.0-rc4 REALM_BACKEND=<realms-gos>/src/realm_backend
POCKET_IC_BIN=<pocket-ic> pytest tests/e2e/test_every_codex.py -k dominion                     # by script
FILMS=films pytest tests/e2e/test_browser.py -k dominion                                       # in a browser
```
