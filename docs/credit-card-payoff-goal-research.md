# Credit card payoff goal: research and decisions

**Goal:** card-free by a date. The app shows what's realistic with what you can put toward your cards each month, and keeps you on track month by month. It's a tracker with good defaults: no bank connection, no lending, no new credit.

**Why cards first:** the most widely held consumer debt, the highest interest of the common debts, and the one with the shortest horizon. Card debt is also the only common debt that **keeps growing while you pay it**, so it needs a different model from the wedding, car and emergency fund goals.

## 1. How card debt actually works (mechanics that shape the app)

| Mechanic | What it means for the plan | Source |
|---|---|---|
| Interest is high | APR on accounts charged interest is 22.36% (Q3 2026). New general-purpose accounts averaged 27.5% in 2024 | [Fed G.19](https://www.federalreserve.gov/releases/G19/current/default.htm), [CFPB 2025 report](https://files.consumerfinance.gov/f/documents/cfpb_consumer-credit-card-market-report_2025-12.pdf) |
| The minimum shrinks with the balance | Usually 2–4% of the balance, or about 1% plus interest and fees, with a $25–35 floor. Paying only the minimum stretches the debt out for years | [Experian](https://www.experian.com/blogs/ask-experian/how-is-your-credit-card-minimum-payment-calculated) |
| Statements show the payoff time | By law, statements show how long minimum-only payments take, and the monthly payment that clears the balance in 36 months | [CreditCards.com on the CARD Act](https://www.creditcards.com/education/what-is-the-card-act-of-2009/) |
| Carrying a balance kills the grace period | New purchases start charging interest immediately. The grace period only returns once the balance is paid in full | [Bankrate](https://www.bankrate.com/credit-cards/advice/first-time-carrying-credit-card-balance) |
| How payments are applied | Anything above the minimum goes to the highest-APR balance on that card first. The issuer decides where the minimum goes | [CFPB](https://www.consumerfinance.gov/ask-cfpb/how-is-my-minimum-payment-calculated-en-51/), [NerdWallet](https://www.nerdwallet.com/credit-cards/learn/how-credit-card-payments-applied) |
| 0% promotions are common | 0% intro cards held $352B in balances in 2024. Deferred-interest offers charge interest back to the purchase date if the balance isn't cleared in time | [CFPB 2025 report](https://files.consumerfinance.gov/f/documents/cfpb_consumer-credit-card-market-report_2025-12.pdf), [NerdWallet](https://www.nerdwallet.com/credit-cards/learn/how-credit-card-payments-applied) |
| Rate changes are announced ahead | Significant changes, rate increases included, need 45 days' notice | [CreditCards.com](https://www.creditcards.com/education/what-is-the-card-act-of-2009/) |
| Many people have several cards | Nearly two-thirds of superprime cardholders have 3 or more cards | [CFPB 2025 report](https://files.consumerfinance.gov/f/documents/cfpb_consumer-credit-card-market-report_2025-12.pdf) |

## 2. The journey

| Stage | What happens | Money event | Certainty |
|---|---|---|---|
| 1. Decide | Debt feels normal until it doesn't: 49% call carrying card debt normal | None | Idea |
| 2. Take stock | Gather each card's statement balance, APR, minimum and due date | None | Known (statement) |
| 3. Commit an amount | Decide what can go to the cards each month, at least the sum of the minimums | Monthly amount | Chosen |
| 4. Choose an order | Highest APR first (least interest), smallest balance first (quick wins), or your own order | None | Chosen |
| 5. Monthly cycle, per card | Statement closes → minimum due by the due date → pay → interest added → any new charges | Payment out; interest and new charges in | Payment known; interest estimated; new charges unknown |
| 6. A card hits zero | Its payment rolls into the next card in the order; the grace period returns on that card | Freed amount moves to the next card | Known |
| 7. Changes along the way | Promo rate ends, rate rises (45-day notice), a fee, an emergency charge | Balance or rate changes | Announced or unexpected |
| 8. Card-free | All balances at zero. Keep paying in full so interest never starts again | Freed monthly amount | Known |
| After | Most card debt starts with emergencies, so the freed amount can build an emergency fund next | Next goal | Choice |

## 3. Priors (structure, no amounts)
- **Per card:** name, statement balance, APR, minimum payment, due day. Optional: promotional rate and its end month, credit limit.
- **Order choices:** highest APR first, smallest balance first, your own order. The person picks; the app shows what each costs in interest and time.
- **Monthly amount:** the person's own number, at least the total of the minimums.
- **Defaults derived from statements only:** future minimums are held at the current statement minimum (conservative). Interest is estimated monthly at APR ÷ 12 and corrected by each new statement.

## 4. Pain points

| Pain point | Evidence | What the app should do |
|---|---|---|
| Paying only the minimum | 15% of general-purpose cardholders pay only the minimum (CFPB); 26% of people with card debt (NerdWallet) | Show the date their amount gets them to; never default to minimums only |
| Debt that lasts | 60% of people with card debt have carried it over a year; 23% think they'll never be free (Bankrate) | A real date from the first screen, and visible progress each month |
| New charges undo progress | 47% expect their card debt to grow in 2026; 17% paid off and fell back in (NerdWallet) | Infer new charges from each statement and show them plainly, without blame |
| Emergencies cause the debt | 45% say an emergency caused it: urgent costs, car, medical, home repairs (Bankrate) | After card-free, offer the emergency fund goal with the freed amount |
| Interest on new purchases | Grace period lost while carrying a balance (Bankrate) | One plain line when new charges appear on a card with a balance |
| Promotions end | Deferred interest charged back if not cleared in time (NerdWallet) | Optional promo end month; plan around it and warn ahead |
| Several cards, unclear order | Two-thirds of superprime holders have 3+ cards (CFPB) | Order choice with interest and time compared side by side |
| High and rising rates | 22–25% APR (Fed, CFPB) | Rate change as an action; plan updates |

## 5. Customisation (setup)
1. Your cards: name, balance, APR, minimum (from the statement).
2. What you can put toward them each month.
3. Order: a comparison table (Order · Card-free by · Interest), then pick.

→ First answer: **Card-free by Mar 2028 · $2,140 in interest at $600 a month.**

Asked later, when it matters: due days (for reminders), promo end months, credit limits.

## 6. Actions
- Add a card, edit a card, mark a card paid off (and keep it open or note it's closed).
- Monthly check-in per card: new statement balance (the app infers interest and new charges), or "paid as planned".
- Record a rate change or a promo ending.
- Change the monthly amount or the order (Plan Settings).
- Fixes when the plan slips: pay more, accept a later date, or Something in between.
- After card-free: start the next goal with the freed amount.

## 7. Flow
Setup (3 steps) → first answer → Plan: block "Card-free by" with progress, Up next (this month's payments and check-in), Cards (in payoff order, each with balance and progress) → monthly check-in → card cleared → its amount rolls on → card-free → next goal.

## 8. What the app can and can't do
- **Can:** turn statements into a date; split one monthly amount across cards; show interest saved by order and by paying more; notice new charges from the balance; keep the date honest every month.
- **Can't:** see transactions or balances without the person entering them (no bank connection); know the exact minimum formula or daily interest (estimates, corrected by each statement); stop spending; lower an APR.
- **Outside the plan:** balance transfers and consolidation loans. They're new credit, so they get at most one neutral line ("Lower-rate options exist; this plan doesn't include them").

## 9. Open decisions
1. **Check-in:** enter each card's new statement balance (recommended; the app infers interest and new charges), or record payments only?
2. **New spending:** assume none and show what appears (recommended for v1), or let people plan a monthly amount they'll keep charging?
3. **Order:** let the person pick from a comparison (recommended), or suggest one?
4. **Promotions:** include an optional promo rate and end month in v1?
5. **Balance transfers and consolidation:** one neutral line, or nothing?
6. **After card-free:** offer the emergency fund goal with the freed amount?

## Sources
- [Federal Reserve G.19 Consumer Credit](https://www.federalreserve.gov/releases/G19/current/default.htm)
- [CFPB Consumer Credit Card Market Report 2025](https://files.consumerfinance.gov/f/documents/cfpb_consumer-credit-card-market-report_2025-12.pdf)
- [CFPB: How is my minimum payment calculated](https://www.consumerfinance.gov/ask-cfpb/how-is-my-minimum-payment-calculated-en-51/)
- [Experian: How minimum payments are calculated](https://www.experian.com/blogs/ask-experian/how-is-your-credit-card-minimum-payment-calculated)
- [NerdWallet: How payments are applied](https://www.nerdwallet.com/credit-cards/learn/how-credit-card-payments-applied)
- [NerdWallet: 2025 Household Credit Card Debt Study](https://www.nerdwallet.com/credit-cards/studies/average-credit-card-debt-household)
- [Bankrate: Carrying a balance and the grace period](https://www.bankrate.com/credit-cards/advice/first-time-carrying-credit-card-balance)
- [Bankrate survey via FOX: 1 in 4 card debtors expect never to be free](https://www.fox4news.com/news/credit-card-debt-survey-2025)
- [CreditCards.com: The CARD Act](https://www.creditcards.com/education/what-is-the-card-act-of-2009/)
- [Kellogg: smallest balance first and finishing](https://www.kellogg.northwestern.edu/news_articles/2012/snowball-approach.aspx)

## 10. Engine spec (draft, 15 Nov 2026)

**Objective.** Minimise total cost from now until card-free, given the person's monthly amount B: interest on carried balances + interest on new purchases while a card carries a balance (lost grace period) + late fees and penalty-rate interest when a minimum is missed + deferred interest charged back if a promo isn't cleared by its deadline. Tie-break: finish sooner, then clear more cards sooner.

**Rolling re-plan.** Start from the latest statements. Simulate forward, act only on this month's split, and re-run at every check-in with the real balances, which replace the forecast (model predictive control).

**Search.** A plan is a priority order of cards: minimums first, then the rest by order, with a cleared card's amount rolling on. With ≤6 cards, try every order (720) by simulation and keep the cheapest; above ~8, use local search from the highest-rate order. To be validated against a mixed-integer programme (scipy milp / HiGHS) on random cases. SLSQP rejected: the problem has on/off events (minimum met, balance at zero) and is linear otherwise.

**Rules decided.**
- **Minimums in the forecast:** held at the latest statement's amount. Tested on 400 cases: the date is at most 2 months late, this month's split is identical in 100% of cases, and the worst extra cost is $12. Each statement corrects it.
- **Interest:** APR ÷ 12 monthly (daily compounding differs by about $1–3 a month on $5,000; statements correct it).
- **New spending:** only what the person states per card ("still using · about $X a month", empty = none). Once a card is cleared it leaves the plan; nothing more is assumed on it.
- **Never pays off:** if the total balance doesn't fall in the first month (B ≤ new charges + interest), say so and show the threshold. No fixed horizon; a 50-year safety cap.
- **Short of minimums:** cover the largest minimums first. Tested on 500 cases with past-due amounts carrying forward, late fees ($30/$41 assumed) and a 29.99% penalty rate after 60 days (assumed). It had the lowest extra cost ($967 vs $2,318–4,891 for other rules) and the fewest late marks (14.6 vs 19–58). The ranking held without penalty rates. Never split across all cards, never ignore minimums. Later option: ask for the late fee and penalty APR from the statement's late-payment warning and try every subset.
- **0% / deferred-interest promos:** treated as a deadline, not a place in the order. Each month, pay what can't fit in the months left before a target month set before the deadline. Warn at setup and at any check-in if the deadline can't be met (27% of random cases).

**Monte Carlo results (first pass).** Shocks per month from the JPMorgan Chase Institute: income dip about once every 9 months, spending spike about once every 4 months, ±10% noise. Steady / typical / volatile scenarios.
- **Date:** the single forecast is optimistic. With typical volatility the real date lands a median +36% later (P80 +53%, P90 +65%) on a 23-month forecast.
- **Promo margin:** with typical volatility, finishing 1 month early misses the deadline 36% of the time; 3 months early is about the lowest expected cost (14% miss); promo first misses 9%.
- **Order:** the deterministic best order is also best in expectation in 100% of steady and typical cases (92% volatile). Order search can stay deterministic.

**Known weaknesses to fix next** (see the simulation plan): shock sizes relative to B are assumed; there are no positive shocks (refunds, bonuses); months are independent (no streaks of bad months, no seasonality); the date test used a static order rather than re-planning; shortfall costs aren't in the Monte Carlo; and the forecast's ranges haven't been checked for calibration.

## 11. Decisions for UI from the simulation study (18 Nov 2026)

Evidence: `credit-card-simulation-plan.md`, sections 9.16, 9.22 and 9.23.

1. **Strategy the app follows:** steady plan (new purchases + stated amount, more if the person would pay more), highest rate first, late cards first in short months, debit for everyday spending while carrying debt when cash comfortably covers the month, and a monthly confirm-or-change amount. It helped in every world and stress setting tested.
2. **Forecast shown:** "Card-free by [date]" (calibrated late end of an 80% range, met about 9 in 10) with "On pace for [date]" smaller.
3. **The first date is provisional** until a few check-ins have come in (people who overstate their amount are late 12–15% at setup, within target after check-ins).
4. **Say plainly when the honest range is very wide** instead of showing a date years out as precise. Width grows with few check-ins, uneven following, large balances and rough months.
5. **Check-in leads with what was paid:** "$500 for October · Check In". Payment is known at payment time.
6. **Statement balance is still entered** when the statement arrives (settles open decision 1): the forecast learns from how far the balance actually fell, and new charges can only be inferred from it.
7. **Re-borrowing (room spending) is shown after the statement, as the reason the date moved:** "New charges of $350 moved your date from Mar to May." Calm, no blame. It was the strongest single addition in the study (effect size assumed; measure in the product).
8. **Never show available credit as a positive figure;** show what's left to pay.
9. **Manual check-in first.** Connecting cards (an aggregator such as Plaid: statement balance, minimum, due date, APRs, last payment; daily refresh) is a later, optional upgrade that fills the same fields; manual stays as the fallback. Deferred: needs its own UI and data design, and US open-banking rules are in flux.
