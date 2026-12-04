# Card engine: how the simulations were built, and a plan to rebuild them as one engine (4 Dec 2026)

## 1. Where the history is

| Work | Where | History |
|---|---|---|
| Card-free study (layers 1–4, experiments, tests, prototype) | `cc/` git repo inside a temporary session folder | **15 commits, 17–28 Nov.** The first commit (17 Nov) is a snapshot of everything up to then. Work from 14–16 Nov (E0, layers 1–3 first runs, layer 4) has **no step-by-step history**: earlier versions survive only as hand-made copies (`layer2b_pre_owed.py`, `_prefix_backup.py` and so on). **The repo has no remote: it exists only in this session's temporary folder** and would be lost with it |
| Reasoning and decisions | Project docs: `credit-card-simulation-plan.md` (sections 1–9.24), `credit-card-payoff-goal-research.md`, `credit-card-promo-research.md` | Written as it went, dated per section |
| Plaid data checks, world model, Money Life game | GitHub `Sarztak/credit-card-payment-rules` | Pushed; last commit 4 Dec |

## 2. How many card engines exist today

Eight separate pieces of code each implement card rules. They disagree.

| # | Code | Time step | What it's for | Card rules it has | Missing or different |
|---|---|---|---|---|---|
| 1 | `cc/ref/engine.py` (E0) | Month | Hand-checked reference; order search, shortfall rule, deferred promo | Interest = rate × (balance − 0.3 × payment); min held fixed; late fee $30/$41; penalty after 2 misses; deferred promo as its own balance | No grace period, no balances within a card, no transactions |
| 2 | `cc/mc.py`, `promo.py`, `promo2.py`, `shortfall*.py`, `minexp.py` | Month | One-off experiments | Each has its own few lines of card maths | Copies, not shared |
| 3 | `cc/ref/world.py`, `world2.py`, `study1.py` | Month | First world model (superseded) | Own card maths | Retired |
| 4 | `cc/ref/layer2b.py` | Month, all 20,000 households at once (arrays) | **The main study**: behaviour without the app, the app's strategies, all fits and results | Min = max($25, interest + 1%); interest on the month; penalty after 2 misses, back after 6; charge-off at 6; grace period added 17 Nov; new cards, closures, limits | No days, no statements as records, no transactions; payments and spending are monthly totals; one balance per card |
| 5 | `cc/ref/layer4*.py` | Month | Forecaster C | No card rules: a paydown ratio model | — |
| 6 | Card-free prototype (JS) | Month | The app: plan, order search, forecast | APR ÷ 12 interest; statement minimum held | No grace, no allocation within a card |
| 7 | Money Life `game/engine.js` | **Day** | The game | Rows for every movement; statement on closing day; grace kept / lost / trailing interest per Reg Z 1026.54; min = max($40, interest + 1%) + fees + past due; late fee $32/$43; penalty after 60 days, back after 6; reported at 30-day steps; charge-off at 180 days | One card, one APR, no promos |
| 8 | `world/*.ml` (typed model) + Python sims in the rules repo (`integrity_sim`, `card_tx_sim`, `checking_sim`, `person_sim`, `tx_sim`) | **Day** | The reference model for the Plaid work: holdings, starting state, replay, invariants, Plaid view | Card account maker checks the 21-day rule; statement adds up; interest only when the last statement wasn't paid in full | One APR per card product; no promos, no penalty, no allocation; the Python sims generate card histories for Plaid tests with their own simpler rules |

**So the same rule is written differently in different places.** Examples: the minimum floor is $25 in the study and $40 in the game; interest is a monthly approximation in the study and daily balances in the game; the grace period exists in the game but not in the prototype; promos exist only in the E0 engine and the throwaway experiments.

## 3. How the study simulations worked (layers 1–4)

- **Population first, not a person.** Each run made 20,000 households at once as arrays, stepped **one month at a time** for 10 years.
- **Life (layer 1):** income, spending and a bank balance per month, drawn from distributions fitted to SIPP, JPMorgan Chase Institute and the Financial Diaries (three worlds).
- **Cards (layer 2):** a behaviour model (pay a share f of the balance, switch between paying in full and revolving, cover a missing minimum with chance q, put a share of spending on cards…) whose parameters were **fitted** so the population matched card statistics (45–47% revolving, 10% minimum-only, 1.66% late…).
- **The app (layer 3):** the same lives, with the payment decision replaced by the app's strategy; compared on cost, late marks, card-free share.
- **The forecast (layer 4):** forecaster C scored on how often people finished later than the date it promised.
- **No transactions.** Everything was monthly totals; nothing produced rows like a bank or Plaid would show.

What this means for the new engine: the **data targets** (the statistics) and the **findings** (the ranking of strategies, the forecast's honesty) are reusable. The **fitted values** belong to the old monthly engine and will need refitting on the new one.

## 4. The proposal: one engine, built like the game

The same structure as Money Life and `world/`:

| Part | What it is | Card examples |
|---|---|---|
| **Things that exist** (types with makers that refuse invalid values) | Card product (issuer's terms), card account (limit, statement day, due day), promo offer | APR 0–36%; due ≥ 21 days after the statement; promo ≥ 6 months; fee 0–5% |
| **State** | What is true on a day | Balances by kind (purchases, transfer, cash, promo purchase, plan) with their rates and promo dates; this cycle's daily balances per balance; last statement; grace on/off; past due; days late; deferred counter |
| **Actions** (anything a person may do; the engine refuses what the rules don't allow) | Swipe, transfer, cash advance, pay (any amount, any day), ask the issuer to direct a payment, autopay on/off | "Pay $450 on Apr 10" |
| **Clock events** | Things that happen on dates | Statement closes; due date passes; promo ends; 60 days late; 180 days late |
| **Rules** (law, then issuer terms) | Small functions, each tested on its own, each citing its source | Payment allocation (1026.53); grace and trailing interest (1026.54); penalty only after 60 days (1026.55); minimum formula; deferred lump |
| **Output** | Transaction rows and statements, exactly what a bank shows | "Interest charge $11.84", "Late fee $32", "Payment, thank you" |
| **Observer** | What the app sees: Plaid's fields and transactions, with their delays and gaps | Statement balance, minimum, due date, APRs with balance subject to each |
| **Behaviour** (parameters, not rules) | Policies that choose actions; a player can choose instead | Pays the minimum / a share / in full; how often late; card share of spending; responds to the app's plan |
| **Invariants** | Checked every day | Statement adds up; balances sum to the card's total; interest only when the rules allow; payments allocated legally; no row over the limit |

**Playing one card** is then just: create a card, take actions day by day, read the rows and statements. That is also the best test: a hand trace (as in `trace/trace_person1.md`) must give the same rows as the engine.

**The population study** becomes: draw many people (behaviour parameters from the fitted ranges), run the same engine, score the outcomes. The app sees only the observer's view, so the planner is tested on what it would really have.

## 5. What carries over and what gets redone

| Item | Fate |
|---|---|
| Legal rules already sourced (game, world, promo doc section 7) | Carry over; become the engine's rule functions |
| Data targets (Philadelphia Fed, SCF, JPMC, SHED, CFPB) | Carry over unchanged |
| Behaviour model (layer 2) | Carries over as **behaviour policies**; parameters **refitted** on the new engine |
| Findings (strategy ranking, forecast honesty, order search, shortfall rule) | **Re-run as regression checks.** If a finding changes, it's investigated, not assumed |
| E0 hand checks, test suite ideas (invariants, leakage, staleness) | Carry over; rewritten against the new engine |
| Monthly approximations (0.3 × payment, $25 floor, one balance per card) | Retired |

## 6. Order of work (proposed)

1. **Save the history:** push `cc/` to GitHub (it has no remote today).
2. **Building blocks:** card product, card account, promo offer, card state, with the valid range of every field and the source of every rule. Built **here**, card-only, as its own small engine (not inside `world/` or the rules repo; those are a different project, Money Life, and are only a reference for the approach). Money Life's game engine is being worked on in another session; once the card engine is settled here it can be ported there.
3. **The card engine:** the day's steps in order (promo doc section 7), emitting rows and statements, with invariants.
4. **Play one card:** a harness (or the Money Life game) where a person or a script takes actions and sees the rows; hand traces as tests.
5. **Promos and multiple balances** on top.
6. **Behaviour policies** from layer 2; refit to the same targets; then re-run layer 3 and 4 findings as regression checks.
7. Only then the promo study (D2).

## 7. Decisions needed (revised 4 Dec, after discussion)
The rules repo and `world/` are Money Life, a broader project; they are a reference for the approach only, nothing is copied from them. Open question: build the card rules first in Money Life and bring them here, or build a card-only engine here (summary state, no transaction rows) and port it to Money Life later. Either way, the two engines are kept consistent by the same hand-worked test cases, not by shared code. Also: push `cc/` to GitHub (no remote today).
