# Card engine

One engine for every card that lends money, built one level of rules at a time. A kind of card (general, store, medical, charge, secured) is a set of terms and programs on this engine, not a separate engine.

| Folder / file | What it is |
|---|---|
| `model/card.ml` | What exists: terms, state, actions, rows, and the makers that refuse invalid values |
| `model/rules.ml` | How things happen: one small function per rule |
| `model/invariants.ml` | What must always hold, as identities |
| `model/tests/` | Tests for each rule, hand-worked examples, invariants on good and broken data, and a shared scenario |
| `DEFAULTS.md` | Which value to assume when the real one isn't known, and why |
| `game/engine.js` | The same rules in JavaScript for the game; checked against the model by the shared scenario |
| `game/index.html` | The card game: pick a starting point, borrow and pay, see the rows |

Run the tests: `sh model/tests/run_tests.sh` (needs `ocamlc` and `node`).

## Levels
| Level | Adds | Status |
|---|---|---|
| 0 | A limit, one yearly rate, interest every day (compounded, using the limit), borrow up to what's available, pay any amount (extra stays as a credit) | **Built** |
| 1 | The monthly rhythm: statement, minimum, due date, late fee, penalty rate after 60 days late, charge-off | — |
| 2 | Grace period | — |
| 3 | Different kinds of balance on one card (purchases, cash advances, balance transfers) and where a payment goes | — |
| 4 | Programs on a balance: 0 % for a period, deferred interest, fixed-payment plans, hardship | — |

## Level 0 in words
- **Terms:** limit (more than $0), rate (0 % or more, no cap), day basis (360 or 365), compounding (daily or not).
- **State:** day, balance (interest included; below zero is a credit), the part of it that is unpaid interest, interest below a cent carried, interest so far.
- **Actions:** borrow an amount (up to what's available: the limit minus the balance, so a credit adds to it), pay any amount (more than owed leaves a credit, 12 CFR 1026.11).
- **Each day:** the actions in order, then interest = base × rate ÷ day basis; whole cents are added to the balance as a row.
- **Consequences:** interest uses the limit, so paying it frees limit. Interest can push the balance past the limit; borrowing can't. A credit earns no interest. Nothing makes the person pay: that's level 1.
