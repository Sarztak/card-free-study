# Card engine

One engine for every card that lends money, built one level of rules at a time. A kind of card (general, store, medical, charge, secured) is a set of terms and programs on this engine, not a separate engine.

| Folder / file | What it is |
|---|---|
| `model/calendar.ml` | Months, dates, day-of-month rules, bank holidays and business days (copied from the Money Life world model) |
| `model/card.ml` | What exists: terms, statement, state, row, each a private type built only through its maker, which refuses invalid values |
| `model/rules.ml` | How things happen: one small function per rule |
| `model/invariants.ml` | Second check over a whole run: what one value can't show (balance adds up over the rows, statements match the rows and follow on) |
| `model/tests/` | Tests for each rule, hand-worked examples, scripted stories (a chain of triggers with an expected result at each step), invariants on good and broken data, a shared scenario, and random play: 300 random stories (random terms, five years each, purchases into every kind of balance, payer profiles that switch: random lateness, pays in full, pays the grace amount, minimum only, revolver, late streaks, gone). Every day the rules and each trigger's expected consequences are checked. Replay one story in plain lines: `STORY=<seed>` on the random-play program |
| `DEFAULTS.md` | Which value to assume when the real one isn't known, and why |
| `game/engine.js` | The same rules in JavaScript for the game; checked against the model by the shared scenario |
| `game/index.html` | The card game: pick a starting point, borrow and pay, see the rows |

Run the tests: `sh model/tests/run_tests.sh` (needs `ocamlc` and `node`). Random play runs 40 stories by default (about 3 minutes); `RUNS=300 sh model/tests/run_tests.sh` for the full set (about 20 minutes).

## Levels
| Level | Adds | Status |
|---|---|---|
| 0 | A limit, one yearly rate, interest every day (compounded, using the limit), borrow up to what's available, pay any amount (extra stays as a credit) | **Built** |
| 1 | The monthly rhythm: statement, interest charged on it, due date, the minimum, late fee, penalty rate after 60 days late, charge-off at 180 days | **Built** |
| 2 | Grace period: a statement paid in full by its due date means its purchases are charged no interest | **Built** |
| 3 | Several balances on one card, each with its own rate; where a payment goes; then the kinds (cash advances, transfers) and the protected balance | **Built**: several balances (the game: up to three), a fee on each transaction, a cash advance preset |
| 4 | Programs on a balance: 0 % for a period, deferred interest, fixed-payment plans, hardship | **Built**: a promotional rate on any balance (from opening); deferred interest, promotional-rate purchases and a balance transfer offer (each its own balance); transfers at any time. Fixed-payment and hardship plans left out |

## Level 4, step 3 in words
- **Promotional purchases:** each purchase under the plan is its own balance at a promotional rate (e.g. 0 %) for its months, then at the rate after. Nothing is charged back.

## Level 4, step 2 in words
- **Deferred interest:** each purchase under the plan is its own balance with its own end date. Interest builds up and is held: paid to $0 by the end date, it is dropped; otherwise all of it is charged. Payments above the minimum treat it as 0 % except in its last two statement periods, when it is paid first. Being more than 60 days late charges what is held.

## Level 4, step 1 in words
- **A promotional rate** on any balance for at least 6 months from opening, then its own rate. The 60-day penalty replaces it while the penalty lasts; if the penalty ends before the offer's months are up, the offer's rate comes back. Nothing special happens at the end: the leftover is a carried balance.

## Level 3, step 1 in words
- **Two balances**, each with its own rate, grace yes/no and optional cap, sharing one limit, statement, due date and minimum. Interest per balance, charged as its own row; the statement shows each.
- **The minimum:** each balance's own percent of it (default 1 %), added up, plus interest and fees; floor and rounding on the total.
- **A payment:** what meets the minimum still due goes per a setting (lowest rate first by default, or in proportion, or highest first), the rest to the highest rate (law), equal rates in proportion; judged on the payment day (default) or on the statement's balances first. More than is owed is a credit on the card. Card fees go into the lowest-rate balance. The penalty rate applies per balance (default all), each paying the higher of its own rate and the penalty.

## Level 2 in words
- **Grace period** (setting: none, or back after 1 (default) or 2 statements paid in full): in grace, purchases build up no interest. From a statement's close to its deadline the interest that depends on it is held; on the deadline it is dropped if the statement was paid in full, or kept on only the part left unpaid (12 CFR 1026.54) and charged on the next statement.

## Level 1, step 5 in words
- **Charge-off:** on the last day of the month in which the oldest unpaid amount is 180 days past its due date, the card is charged off (bank regulator policy, not consumer law). The card ends there; what is owed is still owed, collected outside the card.

## Level 1, step 4 in words
- **Penalty rate:** when a minimum is more than 60 days past its due date, notice is given and the penalty rate (default 29.99 %) starts 45 days later, on the whole balance. It returns from the next statement period after six on-time minimums in a row (law; a $0 minimum counts as on time, our reading), or after a six-monthly review that finds no minimum more than 60 days late since the last review (law sets the reviews and the latest day, 45 days after; the outcome rule is our assumption). After a clean review the rate comes down from the next statement period (default) or 0-45 days after the review (setting).
- **Rate stage** in the state: normal, notice given, or penalty (with the count).

## Level 1, step 3 in words
- **Late fee:** the day after a deadline that passed with part of the minimum unpaid: $30 first, $41 if a late fee was charged in this or the six previous statement periods (settings, at most the safe harbor), never more than that statement's minimum.
- **Annual fee:** on the opening day and each anniversary (setting, default $0, at most 25 % of the limit).
- **Fees** are added to the balance, cleared first by payments, shown on the statement, and added to the next minimum.

## Level 1, step 2 in words
- **Each statement has a minimum:** past due + the larger of (floor, percent x base + this statement's interest), rounded, never more than the closing balance; 0 at $0 or in credit. Settings and defaults in DEFAULTS.md.
- **Amounts due:** each minimum leaves an amount due with its due date. Payments made after a statement closes count toward them, oldest first. What is left after its due date is past due and is part of the next statement's minimum.
- **Missing a minimum has no other effect yet:** late fee, penalty rate and charge-off are steps 3-5. The deadline: a payment counts that day if made before the card's cut-off (5 p.m. or later), else the next day; when the due date isn't a business day, the next business day is still on time.

## Level 1, step 1 in words
- **Terms added:** due day (1-28 or last day of the month); statement rule (n >= 21 days before the due date, default 25; or a fixed day checked for 21 days in every month).
- **Each day:** interest is worked out and built up; on the statement day it is rounded and charged as one row, and the statement closes (opening, purchases, payments, interest, closing, due date).
- **The due date has no effect yet:** there is no minimum, so nothing happens when it passes.

## Level 0 in words
- **Terms:** limit (more than $0), rate (0 % or more, no cap), day basis (360 or 365), compounding (daily or not).
- **State:** day, balance (interest included; below zero is a credit), the part of it that is unpaid interest, interest below a cent carried, interest so far.
- **Actions:** borrow an amount (up to what's available: the limit minus the balance, so a credit adds to it), pay any amount (more than owed leaves a credit, 12 CFR 1026.11).
- **Each day:** the actions in order, then interest = base × rate ÷ day basis; whole cents are added to the balance as a row.
- **Consequences:** interest uses the limit, so paying it frees limit. Interest can push the balance past the limit; borrowing can't. A credit earns no interest. Nothing makes the person pay: that's level 1.

## Recording a change

Every rule or setting change is written where it applies: DEFAULTS.md's tables and the settings tables and sections of
the Card Engine Reference (rule, range, default, basis). The reference's decisions log only adds when it was decided,
why, and what it was before; a change that is only in the log is not recorded.
