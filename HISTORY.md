# Card-free study: history and record (14 Nov – 4 Dec 2026)

This repository is the record of the credit card payoff ("card-free") goal: the research, the simulation study, the app prototype and the decisions. It was kept in a temporary work folder and pushed here on 4 Dec 2026 so nothing is lost. **Work from here on starts from a new card engine (see `docs/card-engine-audit.md`); this branch is the reference to go back to.**

## Where to look

| What | Where |
|---|---|
| Research: how card debt works, the journey, pain points, the engine spec, UI decisions from the study | `docs/credit-card-payoff-goal-research.md` |
| The simulation plan and every result, section by section, dated (1–9.24) | `docs/credit-card-simulation-plan.md` (the older 15 Nov copy is in `doc/`) |
| UI decisions for the app | `docs/card-free-ui-spec.md` |
| Promotional balances: types, quirks, the explicit card rules (section 7), open decisions | `docs/credit-card-promo-research.md` |
| How the simulations were built, how many card engines exist and how they disagree, the plan for one engine | `docs/card-engine-audit.md` |
| Running the study on a PC | `README_PC.md`, `run_pc.sh`, `run_pc.log` |
| The study code | `ref/` (layers 1–4, fits, sweeps), top level (early experiments) |
| Tests | `tests/` (run with `tests/run_tests.sh`) |
| Real card terms: CFPB Credit Card Agreement Database fetcher; manifest of fetched agreements (PDFs and text are re-creatable, not tracked) | `ref/cfpb_fetch.py`, `data/cfpb/manifest.csv` |
| The app prototype | `prototype/card-free.html` (published at https://claude.ai/artifact/KB6t2YYYWbDyYDZrUip67H); JavaScript forecaster and its parity check against Python in `prototype/` |

## Timeline

Dates are when the work was done; section numbers point to `docs/credit-card-simulation-plan.md` unless said otherwise.

| Date | Work | Outcome |
|---|---|---|
| 14 Nov | Goal research (research doc sections 1–9) | Card mechanics, journey, pain points, open decisions |
| 15 Nov | Engine spec (research doc 10); reference engine `ref/engine.py` | Monthly engine: order search, shortfall rule, deferred promo as its own balance |
| 15 Nov | E0 verification: hand checks (`ref/test_engine.py`), best order vs any split (`ref/e0_milp.py`), which order wins | 14/14 checks; order search within 8¢ of any split; highest rate first wins 93% (an observation, not a rule: decision 5) |
| 15 Nov | Experiments: minimums held fixed (`minexp.py`), shortfall rule (`shortfall*.py`), deferred promo (`promo.py`, `promo2.py`), Monte Carlo (`mc.py`, `exp_mc.py`) | Rules in research doc 10; promo results in the promo doc section 4 |
| 15 Nov | Early world models `ref/world.py`, `ref/world2.py`, `ref/study1.py` | Superseded by the layered world |
| 15 Nov | Simulation plan written; layer 1 (life, no cards) built and frozen as three worlds: Calm (SIPP), Middle (JPMC), Rough (Financial Diaries) | 9.1–9.2 |
| 15 Nov | Layer 2 (cards, no app): spec, fit to card data, refit, late-payment fixes, freeze | 9.3–9.7 |
| 16 Nov | Layer 3 (the app): first run, fixes and fairness tests, debit when comfortable, the monthly question, giving up | 9.8–9.12 |
| 16 Nov | Layer 4 (forecast honesty): forecaster C, personal noise, calibration, the "card-free by" decision; robustness sweep | 9.13–9.17 |
| 17 Nov | Independent code review, bug fixes, test suite; leakage review; what the fixes invalidate; common-sense behaviours; late payments and money that vanished. **Git history starts here** (`checkpoint-fits`) | 9.18–9.22 |
| 17–18 Nov | Full run on an 8-core PC (9.5 hours) | Tag `results-18nov`; answers in 9.22 |
| 18 Nov | Hand-off to UI (9.23); UI spec; prototype v1 with the forecaster ported to JavaScript and parity-checked | Tag `model-frozen` |
| 19–27 Nov | Prototype v12–v16: design rules, notification pills, sheet heights, desktop layout | Tags `card-free-v12` … `card-free-v16` |
| 28 Nov | Found that the prototype had dropped the order search (copied the study's shortcut). Restored: every order up to 8 cards, swap search above | 9.24; tag `card-free-v18` |
| 3 Dec | Promo research: types, quirks, earlier results re-run | `docs/credit-card-promo-research.md` |
| 3–4 Dec | Plaid's card data assessed (no promo end dates; store cards without Liabilities); the card rules written out explicitly (promo doc section 7) | — |
| 4 Dec | Audit of how the simulations were built; decision to build a card engine modelled like a game (state, rules, actions, clock, behaviour as parameters) | `docs/card-engine-audit.md` |
| 10 Dec | CFPB agreement database as the first source of real card terms. Fetcher for one issuer: latest quarter from the issuer page, any quarter 2011 Q3–2026 Q2 from the bulk zips by range request. Chase Q2 2026 (26) and Q1 2026 (51) fetched; all have text (no OCR). Older filings under CHASE BANK USA, N.A. name the product per COL code | `ref/cfpb_fetch.py`, `data/cfpb/manifest.csv` |

## Tags
- `checkpoint-fits`: before unpaid bills come back (all targets fit).
- `model-frozen`: the model of 9.22.
- `results-18nov`: the PC run's results and the stress-script fix.
- `card-free-v12` … `card-free-v18`: prototype versions.

Tags could not be pushed (the session's proxy allows branch pushes only). Their commits:

| Tag | Commit |
|---|---|
| `card-free-record-2026-12-04` | `215fe67` Record: history, latest research/plan/promo/audit docs, run outputs and logs |
| `card-free-v12` | `bda8473` Card-free prototype v12: You pay tile, centred amounts, empty history as text, fixes order and date change, setup card line. |
| `card-free-v13` | `fd4e74f` Card-free v13: every sheet opens at the same height as Plan Settings |
| `card-free-v14` | `bb3f757` Card-free v14: notification pills one size, text centred; shorter messages |
| `card-free-v15` | `fa12272` Card-free v15: desktop layout (sidebar, centred columns, three-panel Cards, Up Next side panel, centred forms) |
| `card-free-v16` | `20cd36d` Card-free v16: no divider above Save on desktop forms |
| `card-free-v18` | `4459a53` Card-free v18: order search restored (every order up to 8 cards, swap search above); desktop panels; statement heading month |
| `checkpoint-fits` | `41724f3` Checkpoint: cover_q refit (all six targets + late-again fit in Calm/Middle). Known limit: unpaid bills vanish next month. |
| `model-frozen` | `c204f48` Adopt bills-come-back (#41-44): refit from q=0.85 start fits every target within 10% (Calm err 0.001, Middle 0.018). Revolving test
| `results-18nov` | `4b7f5be` Rerun streaky/partial stress settings with the fixed script; staleness tests pass. |

## Not in the repository
- **Large result files (`*.pkl`, 328 MB):** layer 4 futures and calibration sets. They are regenerated by `run_pc.sh`; the summaries they produced are in `ref/*.json`, `ref/rf_*.txt`, `ref/rr_*.txt` and the plan doc.
- **14–16 Nov step-by-step history:** the first commit is a snapshot. Earlier versions survive as copies in `ref/` (`*_pre_*.py`, `*_backup.py`).

## What carries forward
- **Data targets** (Philadelphia Fed, SCF, JPMC, SHED, CFPB) and the **findings** (strategy ranking, forecast honesty, order search, shortfall rule) carry over and become regression checks for the new engine.
- **Fitted values** belong to the monthly engine here and will be refitted.
- **Known simplifications retired by the new engine:** monthly time step, interest ≈ rate × (balance − 0.3 × payment), $25 minimum floor, one balance per card, no grace period before 17 Nov, no promos in the layered world.
