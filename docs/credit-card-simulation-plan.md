# Credit card payoff: simulation and forecasting plan

Status (18 Nov 2026): **all layers rerun on the final model (section 9.22).** The app helps in every setting tested; the "card-free by" date is honest after the first check-ins. Next: UI design.

Status (15 Nov 2026):
- **E0 is done.**
- **The study is now built in four layers** (section 9), each checked against real figures before the next one is built.
- **Layer 1 (life, no cards) is frozen** as three worlds: Calm, Middle and Rough, plus a stress setting (section 9.2).
- **Layer 2 is frozen** (sections 9.4–9.7). Card behaviour fits. Known gaps: late payments by balance (about 1.7×) and cushions.
- **Layer 3 is done** (sections 9.8–9.10). Recommended strategy: the steady plan + debit when cash comfortably covers the month + a monthly confirm-or-change amount (9.11). It wins in every world and test, with people quitting (9.12) and across all fairness-test values. Layer 4 is done (sections 9.13–9.16). The forecast is honest in every world. Decision: "Card-free by" = late end of the 80% range, plus "On pace for" (median).
- **Forecasting principle agreed** (decision 11): the forecast is driven by the person's own check-ins and updated by Bayesian learning. The world only supplies the starting point.
- **Promo cards are left out** until the separate promo study.

## 1. What the app has to do

Every month, after the person's check-in, the app makes **three decisions** and shows **one forecast**:

| | What | Example |
|---|---|---|
| D1 | This month's split across cards | Visa $475 · Store card $25 · Mastercard $100 |
| D2 | How much to set aside for a 0% promo with a deadline | TV balance $120 this month |
| D3 | What to pay when the amount doesn't cover every minimum | Cover Mastercard and Visa minimums; Store card misses |
| F | The forecast | Card-free most likely Jun 2028 · possibly Oct 2028; each card's date; interest; promo safety |

Before any of that, it decides **what to ask the person (Q)**.

The simulations exist to choose how the app makes D1–D3, how it produces F, and which questions Q are worth asking.

## 2. The questions the simulations must answer

| # | Question | How we'll know |
|---|---|---|
| Q1 | How accurately can we forecast the card-free date, and how does accuracy improve as check-ins arrive? | Calibration and error of the forecast at months 0, 3, 6 and 12 (section 6) |
| Q2 | Does uncertainty change the best split (D1), or is the plain deterministic order good enough? | Regret: the extra expected cost of the deterministic order vs the best order under uncertainty |
| Q3 | Which promo rule (D2) keeps the chance of missing a deadline below a target at the lowest cost? | P(miss) and expected cost, by rule and by volatility |
| Q4 | Which shortfall rule (D3) costs least and causes the fewest late marks once months vary? | Expected cost and late marks |
| Q5 | Which inputs are worth asking for? | Improvement in forecasts and decisions with vs without each input |
| Q6 | Do the answers hold when our assumptions are wrong? | The same tests across a grid of world parameters, and against worlds built differently from the forecaster |

## 3. Approach: the world is separate from the app

1. **World model (the test bench).** It simulates a person's life and money whether or not they use any app. It's the ground truth, built in layers (section 9), and deliberately more detailed than anything the app uses.
2. **The app (planner and forecaster).** It sees only what a real user gives it: statement balances, APRs, minimums, late fee and penalty APR (from the statement), credit limits, the stated monthly amount, and check-ins.

Each forecaster and policy is judged by how it performs in the world model. It's also tested against worlds built *differently* from it (a misspecification test).

**Tools**
- **Exact card accounting:** deterministic, month by month.
- **Monte Carlo:** many simulated futures, to get distributions.
- **Search:** every payment order (n! ≤ 120). In short months, also every set of minimums to cover (2ⁿ ≤ 32) × every order.
- **Mixed-integer programming** (scipy milp / HiGHS): verification.
- **Bayesian updating:** learning the person's own pattern (postponed; a crude mix is used for now).
- **Proper scoring rules:** to grade forecasts.
- **Code:** Python with numpy, scipy and numba, running on 2 cores.

## 4. The maths

### 4.1 Card mechanics (deterministic, given the cash flows)

For card *i* in month *t*:
- **Interest:** charged on the month's average balance. The payment lands about 70% of the way through the cycle, so interest = rate/12 × (balance − 0.3 × payment).
- **Minimum:** max($25, interest + 1% of balance).
- **Amount due:** this month's minimum + anything past due.
- **Late payment:** if the payment is below the amount due, a late fee is charged ($30, or $41 if it happens again within 6 months) and the shortfall rolls forward as past due. After 2 late months in a row the penalty APR (29.99%) applies. It returns to normal after 6 on-time months.
- **Lost grace period:** while a card carries a balance, new spending is charged interest.
- **Promo:** a deferred-interest promo builds up shadow interest, which is charged in one lump if any balance is left at the deadline.
- **Cleared:** a card is cleared when its full statement balance is paid. The trailing interest is settled with that last payment and counted as cost.

### 4.2 Old monthly-amount model (replaced)

The first plan simulated the "money available for cards" directly (a planned amount B × noise − shocks). It was replaced by the layered world (section 9). That world simulates the household's income, spending and bank balance, and the money available for cards follows from them. This shift came after the first small tests (section 5a) showed that money from good months was disappearing.

### 4.3 Forecaster C: learning the person's own pattern (the app's forecaster; see decision 11)

- **What's observed:** each check-in shows the amount paid vs the plan, and new charges.
- **Planned method:** a Gamma–Poisson update for the rate of bad months, a Normal–Inverse-Gamma update for their size, and posterior draws feeding the Monte Carlo. After *n* months, the person's own data weighs about n/(n+k).
- **For now:** a crude bootstrap mix with weight k/(k+6).

### 4.4 Forecast output

Each forecast runs N futures (N = 1,000 gives about ±1 month of quantile error). It gives the distribution of the card-free month, each card's month, total interest, and P(promo cleared). The app shows the median and the upper end of the 90% interval.

### 4.5 Decision rules to compare

| Decision | Candidates |
|---|---|
| D1 split | (a) deterministic best order, re-planned monthly; (b) the order with the lowest expected cost over the Monte Carlo |
| D2 promo | (a) as late as possible, with a margin of k months; (b) chance-constrained: x(t) = max(0, R(t) − q_α(C)) |
| D3 shortfall | (a) largest minimums first; (b) **every set of minimums × every order, keep the cheapest** (now the default) |

## 5. Experiments

- **E0. Verification.** Done (section 5a).
- **Layered world.** Layers 1 → 4 (section 9). This replaces the old "Step 2 full study" grid.
- **Promo study (Q3).** Run separately, after layer 3, on the same lives. The rules compared and the α sweep (1, 2, 5, 10, 20%) are unchanged. The promo rate is a grid dimension (15–30%, 22% typical).
- **Robustness and inputs (Q5, Q6).** This is layer 4.

## 5a. Results so far

### E0 · Verification (15 Nov 2026): done

- **E0a · Hand-worked checks: 14 of 14 pass.** They cover:
  - a single card against the closed-form formula;
  - first-month interest;
  - two missed months (fees, past due, penalty rate);
  - a deferred promo missed and one cleared;
  - "never pays off" ($380 per month) vs paying off in 54 months ($450 per month);
  - the shortfall rule;
  - interest on new purchases while carrying a balance.
- **E0b · Best order vs any split (mixed-integer programme), 500 random steady cases, 497 solved.**
  - The best order costs a median $0.08 more than the best split, and at most $4.21 (≤ 0.13% of interest).
  - Searching orders is effectively optimal.
- **E0c · Which order wins.** Highest rate first wins in 93% of cases. The rest are near-ties, worth a median 13¢. Smallest balance first costs a median $108 more.
  - This is an **observation, not a rule**: the engine still tries every order.

### First small tests with the old world (15 Nov 2026): superseded, kept for the record

- **Setup:** $600 a month, 3 cards, debt = 24 × $600, no savings.
- **Missed minimums spiral.** Fees, then the penalty rate, then more misses. Almost no one with typical or volatile income finished.
- **Protecting the minimums** (savings first, then essentials on the lowest-rate card with room, within its limit) greatly reduced interest, fees and late marks.
- **"Gap":** the person states $S, but their real average spare money is S × (1 − gap). With minimums protected:

| Income | Gap | Paid off within 10 years | Median months | Plain forecast | Late per card-month |
|---|---|---|---|---|---|
| Stable | 0% | 98% | 41 | 31 | 1.4% |
| Stable | 25% | 90% | 54 | 33 | 5.0% |
| Stable | 50% | 85% | 63 | 31 | 6.1% |
| Typical | 0% | 56% | 77 | 32 | 5.5% |
| Volatile | 0% | 2% | — | 32 | 25.6% |

- **Life check vs JPMorgan Chase Institute.** The old world was calmer than reality, yet harsher in its outcomes. Its income variation was 0.10 across the population mix vs 0.38 in reality, and spending spikes came in 6% of months vs 25%.
- **Cause:** the old world had no bank balance carrying over, so money left over in good months vanished. It also had no predictable swings (paydays, refunds, December).
- **This led to the layered world.**

## 6. Scoring

**Forecasts:** coverage of the 90% interval; a PIT histogram; interval width; CRPS; and median absolute error in months.

**Decisions:** expected total cost, P(missed promo deadline), expected late marks, and P(never finishes).

## 7. Limits we accept

- No bank data: the app knows only what statements and check-ins tell it.
- The world is calibrated to public aggregates, not to card payers specifically. Where data is missing, a conclusion must hold across the tested range or it isn't adopted.
- Behaviour is uncertain. It's modelled with parameters and ranges, not predicted.

## 8. Decisions

1. **Forecast shown (revised 16 Nov):** the late end of a calibrated 80% range, i.e. a one-sided 90% date: "Card-free by [date]", met about 9 times in 10. Plus "On pace for [date]" (the median), in smaller type. No early end, no spread, and no "chance" wording. A short note ("Hard months could push this later") appears only when the long tail applies. Exact layout to be decided in UI design. (Originally a 90% interval, before layer 4 showed that honest 90% ranges are too wide.)
2. **Emergency savings: unknown, neither assumed nor asked.** In the world, the bank balance (layer 1) plays this role.
3. **Promo safety:** a sensitivity sweep over α, not a fixed 5%.
4. **Shock scale:** open until layer 4 (value of information).
5. **Highest rate first is an observation, not a rule.** The engine always searches: every order up to 8 cards, a swap search from highest rate first above 8. (The layer 3 simulations used highest rate first only as a shortcut to save run time; see 9.24.)
6. **Shortfall:** search every set of minimums × every order (not largest-first).
7. **The world is separate from the app.** We don't simulate "money for cards" directly.
8. **Promo cards are left out** of the first runs.
9. **Layer 1 choices (15 Nov):**
   - keep annual bills and the December extra;
   - λ is tested at 0.1, 0.25 and 0.5;
   - money above the usual balance is **not** sent to the debt in layer 1. Where extra money goes is a layer 3 strategy question.
11. **Forecasting principle (15 Nov).** The forecast is driven by the data as it arrives.
    - **Month 0:** the app knows only the population. The first range comes from a *mix* of all the worlds (Calm, Middle, Rough, plus the stress setting), so it's honestly wide.
    - **Each check-in:** the app sees what the person actually paid and any new charges, which is exactly what the forecast needs. Bayesian updating (section 4.3) shifts weight from the population to the person's own pattern, so the range narrows and moves toward their reality.
    - **Promise tested in layer 4:** the 90% range contains the real date about 90% of the time *in every world*, at months 0, 3, 6 and 12.
    - **If that fails at month 0 in a world:** the honest product answer is a wider first range, or "your date firms up after 3 check-ins".
12. **The world is a range, not a single truth (15 Nov).** The benchmarks agree on the ordinary pattern but not on overall variation (section 9.2). So:
    - a strategy rule is adopted only if it wins in all three worlds and the stress setting;
    - the forecast must stay calibrated in each of them.
13. **Spending-spike and cash checks moved to layer 2.** JPMC counts card purchases as spending, and real households near $0 bridge gaps with cards. A world without cards can't match those figures.
10. **Dropped:**
    - the income–spending correlation of 0.24. The balance rule creates co-movement on its own.
    - the Kuchler & Pagel calibration and the "optimism" variable.

## 9. Layered world (agreed 15 Nov 2026)

Each layer is built, checked against real figures and frozen before the next is built.

| Layer | What | Checked against | Status |
|---|---|---|---|
| 1 · Life | A household's income, spending and bank balance, with no cards | Income swings: SIPP, JPMC and the US Financial Diaries (one world each) | **Frozen (9.2)** |
| 2 · Card behaviour without the app | What people with card debt do on their own: minimums, some extra, partial payments, misses. Also spending spikes, the $400 question and cash buffers (moved from layer 1) | Philadelphia Fed (minimum-only payers, full payers, 30+ days past due 3.3%); Bankrate (60% carry debt more than a year); JPMC (spending spikes 1 in 4 months; 48/46/65% lack buffers); SHED (63% cover $400 from cash) | Not started |
| 3 · The same lives with the app | The app's strategy: search, protect minimums, stated vs real spare money (the gap); later, where extra money goes and promos | Compared with layer 2: interest, fees, months, late marks | Not started |
| 4 · Confidence | 90% coverage of the date range, learning from check-ins, and sensitivity to every assumed parameter | — | Not started |

**Rules**
1. Every parameter is either **Data** (with its source), **Fitted** (tuned to one named figure, which then can't be used as a check) or **Assumed** (with the range it's tested over).
2. Each layer has a checkpoint. Its numbers are shown against the real figures before anything is built on it.
3. New findings go into the layer they belong to, and that layer is re-checked.
4. This document tracks the status.

### 9.1 Layer 1 specification: life, no cards

**What it is.** One household's money, month by month, for 10 years, with no cards and no app. Each month it produces income, spending, the amount set aside, the bank balance and anything left unpaid.

**Population.** All households, because the real figures (JPMC, SHED) cover all households. Layer 2 picks out the people carrying card debt.

**Bank balance.** This is the money in the household's checking account plus easy-to-reach savings. Whatever is left at the end of a month carries into the next one, so a good month's extra money stays in the account and can cover a later bad month.

**Each month**
1. **Income arrives:** the usual pay, times that month's number of paydays, plus noise, a dip, job loss or a tax refund.
2. **Spending:** regular costs with noise, plus predictable spikes (December, annual bills) and surprise bills.
3. **Spending adjusts to the balance:** spending moves by λ × (balance − usual balance), up to a 10% cut. This is the buffer-stock pattern (Carroll, 1997).
4. **The planned amount s × Y leaves the account if the money is there.** In layer 2 it becomes card payments.
5. **The balance carries over.** If it would go below $0, the set-aside is cut first, and anything still missing is recorded as unpaid.

**Drawn once per household**

| # | Parameter | Value or distribution | Status and source |
|---|---|---|---|
| 1 | Take-home income Y | Log-normal: median $6,340/month, spread 0.75 | Data: Census 2025 median household income after taxes and credits, $76,060/year. The spread is assumed (tested 0.6–0.9) |
| 2 | Pay schedule | Weekly 27%, every two weeks 43%, twice a month 20%, monthly 10% | Data: BLS, Feb 2023 (these are shares of employers, not workers). Every two weeks gives 2 months a year with 3 paycheques; weekly gives 4 months with 5 |
| 3 | Income type | Steady 70%, varies sometimes 22%, varies often 8% | Data: Fed SHED 2025 (30% have income that varies) |
| 4 | Spare share s (real) | Tested at 5, 10, 15 and 25% of Y, not drawn | Assumed grid |
| 5 | Usual balance B* (in weeks of income) | Log-normal | Fitted: the median to SHED (63% would cover $400 from cash) and the spread to JPMC (65% lack the buffer for a dip and a spike in the same month) |
| 6 | Annual bills | 2 a year, in months fixed per household, 10% of Y each | Assumed, tested 0–25% |

**Each month**

| # | Parameter | Value or distribution | Status and source |
|---|---|---|---|
| 7 | Earnings noise by type | About 0.03 / 0.15 / 0.30 of Y | Fitted: JPMC median income variation (12-month CV) 0.38 |
| 8 | Income dips | 12% of months lose 10–30%, 3% lose 30–60%; the chance is scaled ×0.25 / ×1 / ×2 by type | Data: JPMC (hourly workers). The scaling by type is assumed |
| 9 | Job loss | 0.5% a month. 75% of spells are short (45% a month find work), 25% are long (8% a month). Income while out of work is 45% of Y | Data: BLS layoffs and spell lengths; unemployment insurance replaces about 40–50% of pay |
| 10 | Tax refund | 73% of households, February to April, average $3,676, scaled to income; spread 0.5 | Data: IRS 2026. The scaling and spread are assumed |
| 11 | Regular spending | Set so the average leftover is exactly s × Y | Follows from the other parameters |
| 12 | Everyday spending noise | One value for everyone | Fitted: JPMC spending variation is 15% lower than income variation (about 0.32) |
| 13 | December extra | 0.20 × Y | Data: NRF 2025, $890 per person, × about 1.5 adults per household relative to the median income. The household multiplier is assumed (1–2) |
| 14 | Large surprise bills | 3.8% of months; median $1,520 at median income, scaled to income; spread 0.8 | Data: JPMC (37% of families a year, median $1,520). The scaling is assumed (tested: fixed dollars) |
| 15 | Small surprise bills | 25% of months, median 8% of Y, spread 0.6 | Assumed, tested at half and double |

**Behaviour**

| # | Parameter | Value | Status |
|---|---|---|---|
| 16 | Spend-down rate λ | Spending moves by λ × (balance − B*), with a cut of at most 10% of regular spending | Assumed: λ ∈ {0.1, 0.25, 0.5}; maximum cut 0–20% |
| 17 | Order of payment | Essentials and bills, then the set-aside. A shortfall cuts the set-aside first, and the rest is unpaid | Rule |

**Fitted (these figures can't be used as checks)**
- JPMC income CV 0.38 → #7
- JPMC spending CV about 0.32 → #12
- SHED 63% cover $400 from cash → median of #5
- JPMC 65% lack the buffer for a dip and a spike together → spread of #5

**Checked (not used in fitting)**

| Check | Real figure | Source |
|---|---|---|
| Months with income more than 25% below the household's median for the previous 12 months | About 1 in 9 | JPMC |
| Months with income more than 25% above that median | About twice as often as dips | JPMC |
| Months with spending more than 25% above the household's median for the previous 12 months | About 1 in 4 | JPMC |
| An income dip and a spending spike in the same month | About 1 in 5.5 years | JPMC |
| Households lacking the buffer for their own typical income dip | 48% (median dip 2.8 weeks of income) | JPMC |
| Households lacking the buffer for their own typical spending spike | 46% (median spike 2.6 weeks) | JPMC |

Months with unpaid bills are reported but **not** used as a check, because survey "bills" include card payments.

**Measured the way JPMC measures.** Each household's CV covers the current month and the previous 11. Dips and spikes are measured against that household's median for the prior 12 months. A household's buffer is its median balance ÷ income, compared with the size of its own events. Results are medians across households, also shown by income type.

**How it's run.** 20,000 households, 12 warm-up months, then 120 months. The 4 fitted values come from a simple search. The output is a table of model vs real figures, plus sensitivity to the assumed parameters (#1 spread, #6, #10, #13–16).

**Not in layer 1:** cards, the app, the stated amount and the gap (layer 3), and where extra money goes (layer 3).

**Sources:**
- [JPMorgan Chase Institute, *Weathering Volatility 2.0*](https://www.jpmorganchase.com/institute/all-topics/household-financial-health/report-weathering-volatility-2-a-monthly-stress-test-to-guide-saving)
- [BLS, length of pay period](https://www.bls.gov/ces/publications/length-pay-period.htm)
- [Census, median household income 2025](https://www.census.gov/library/stories/2026/09/median-household-income.html)
- [NRF holiday survey 2025](https://nrf.com/media-center/press-releases/consumers-to-spend-second-highest-amount-on-record-according-to-nrf-holiday-survey)
- Fed SHED 2025; IRS filing statistics 2026; BLS JOLTS and CPS unemployment duration

### 9.2 Layer 1 results and freeze (15 Nov 2026)

**What happened**
1. **First run** (spec 9.1, with one "steady / sometimes / often" income type per household from SHED): income variation was 0.20, against 0.38 at JPMC. Fitting could not close the gap; turning up the noise made dips too frequent before the variation got there.
2. **Benchmarks compared.** Three sources measure income swings differently:

| | SIPP (Census) | JPMorgan Chase Institute | US Financial Diaries |
|---|---|---|---|
| Who | 30,316 adults aged 25–50, nationally representative, 2009–12 | Millions of Chase checking customers (at least 5 transactions and $400 income a month), 2013–18 | 235 low- and moderate-income households, 4 sites, not random, 1 year |
| How | Survey, income reported every 4 months | Deposits into the account | Every dollar recorded, cash included |
| Income variation (CV) | 0.23 average; 0.33 for incomes up to 2× poverty | 0.38 median | 0.33 above poverty; 0.55 below |
| Swings | 50% have at least one month more than 25% off their average in a year | About 22% spike months and 11% dip months | 2.5 spikes and 2.5 dips a year (below poverty: 3.6 and 3.4) |

   SIPP smooths over pay timing; JPMC counts every deposit, including transfers in; the Diaries sample is small.
3. **The original model matched SIPP** (average CV 0.23), so it became the Calm world.
4. **Headline variation can't be matched together with swing counts.** With JPMC's spike and dip frequencies and sizes matched, variation comes out at 0.27–0.29.
   - More movement in normal months reaches 0.38, but dips rise to 27% of months.
   - Heavier spike tails barely move the median family.
   - JPMC's own swing counts and sizes imply about 0.31; the Diaries' imply about 0.39 against a reported 0.55.
   - Both sources include variation we can't recover from their summaries (large deposits, transfers, timing within the month).

**Decision.** Match what matters for paying cards (how often income drops, by how much, and the dip-and-bill coincidence), report the variation gap, and stress-test bigger swings.

**Frozen worlds (income part)**

| World | Built from | Income model | Fitted values |
|---|---|---|---|
| Calm | SIPP | Spec 9.1: SHED types, noise and dips. Households under 2× poverty get their noise and dip chance multiplied | Multiplier 2.89 (fitted to SIPP lower-income CV 0.33) |
| Middle | JPMC (households below poverty use Rough) | Each month: spike (chance p_s, +30–80%), dip (chance p_d, −30–70%), or normal (±5%) | p_s = 0.090, p_d = 0.078 (fitted to 22% spike and 11% dip months) |
| Rough | Diaries, households below poverty, applied to everyone | Same form | p_s = 0.45, p_d = 0.24 (fitted to 3.6 spikes and 3.4 dips a year; spikes reach 3.4) |
| Stress | Rough, with swings 1.5× larger | Same form | — (layer 4) |

All worlds keep paydays (BLS schedules), tax refunds (IRS), job loss (BLS) and the spending parts of spec 9.1. The lumpy purchases' chance, and the usual balance B* (median and spread), are fitted in layer 2.

**Checks**

| World | Check | Model | Real |
|---|---|---|---|
| Calm | Average CV, all | 0.26 | 0.23 (SIPP) |
| Calm | Years with a dip month | 55% | 39% (SIPP) — too many |
| Calm | Five or more swing months | 21% | about 25% (SIPP) |
| Middle | Median CV | 0.28 | 0.38 (JPMC) — the gap above |
| Middle | Below poverty: CV / spikes / dips a year | 0.41 / 3.4 / 3.4 | 0.55 / 3.6 / 3.4 (Diaries) |
| Middle | Dip and spending spike in the same month | 1 in 9 years | 1 in 5.5 (JPMC) — re-checked in layer 2 |
| Rough | Average CV | 0.41 | 0.55 (Diaries) — the gap above |

**Sources:**
- [Urban Institute, SIPP 2008 panel](https://www.urban.org/sites/default/files/publication/90431/2001284-income-volatility-new-research-results-with-implications-for-income-tax-filing-and-liabilities_0.pdf)
- [US Financial Diaries (Hannagan & Morduch 2015)](https://www.financialaccess.org/assets/publications/2015/usfd.pdf)
- [JPMC, *Weathering Volatility 2.0*](https://www.jpmorganchase.com/institute/all-topics/household-financial-health/report-weathering-volatility-2-a-monthly-stress-test-to-guide-saving)

Code: `scratchpad/cc/ref/layer1c.py` (worlds), `fit3.py` / `fit4.py` / `fit5.py` (fitting attempts). The frozen values are listed above.

### 9.3 Layer 2 specification: cards, no app (v2, 15 Nov 2026)

**What it is.** The same households and lives as layer 1, in each world, now with credit cards. There's no app; people handle cards the way real people do. It runs for 10 years.

**Who.** Everyone. The real figures (Philadelphia Fed, JPMC, SHED) cover all cardholders. At month 0, 45% carry debt. The debt holders at month 0 are the people layer 3 later gives the app to, and their layer 2 results are the baseline.

**Each month**
1. Layer 1 runs: income, regular spending, bills, surprises.
2. **Everyday card use.** A share of regular spending is paid by card instead of from the account.
3. **Shortfall.** If the account would go below $0, part of the gap goes on a card with room, and the rest is unpaid.
4. **Payment.** Each person pays **their own share f of the statement balance**: at least the minimum, at most the cash in the account. Across cards, the payment is split in proportion to balances (balance-matching). If cash can't cover every minimum, minimums are covered card by card in random order until the money runs out.
5. **Card mechanics,** as in the engine: interest on the average balance, the minimum (max of $25 or interest + 1%), late fee $30 (or $41 if repeated), the penalty APR 29.99% after 2 misses (reverting after 6 on-time months), and **charge-off after 6 missed payments in a row** (180 days; the card is closed and the debt leaves the cards).
6. **Lumpy purchase:** paid from cash if the account allows; otherwise put on a card with room; otherwise it waits.
7. Whatever isn't paid stays in the account. The layer 1 rule (spending moves by λ × (balance − usual)) then applies.

**What replaced q.** The first draft had each household send a share q of its spare money to the cards. No data measures spare money, and the fit failed. The share f of the *balance* is measured directly (Keys & Wang). So the share of spare money reaching the cards is now an outcome, the real-world gap, not an input.

**Parameters**

| # | Parameter | Value or distribution | Status and source |
|---|---|---|---|
| 18 | Share of households carrying debt at month 0 | 45% | Data: Fed SCF 2025 |
| 19 | Who carries debt at month 0 | Weighted toward smaller cushions, rank correlation ρ | Assumed: ρ ∈ {0, 0.3, 0.6} |
| 20 | Debt at month 0 | Log-normal, median $3,100, mean $8,000 (spread 1.38) | Data: SCF 2025 (families with a balance). Independent of income is assumed; scaling with income is also tested |
| 21 | Cards (everyone has them) | 1–6 cards: 30/30/20/12/5/3% | Assumed |
| 22 | APR | Mean 24.0%, sd 4 points, 12–32% | Mean: Philadelphia Fed Q1 2026. Spread: assumed |
| 23 | Credit limit | Card balance ÷ utilization; utilization log-normal, median 50%. Households without debt get the same limits | Assumed, tested 30–80% |
| 24 | Minimum, fees, penalty APR, charge-off | max($25, interest + 1%); $30/$41; 29.99% after 2 misses; charge-off after 6 | Engine (E0); charge-off at 180 days is the federal standard |
| 25 | Split across cards | In proportion to balances | Data: Gathergood, Mahoney, Stewart & Weber (2019) |
| 26 | Minimum-payer type | Dropped: affordability alone produces about 16–20% minimum-only payments | — |
| 27 | Refund to debt φ | 30% | Survey intent 20–34%; tested 0–60% |
| 28 | Shortfall put on a card | 40% | Data: SHED (of those who can't cover $400 from cash, about 40% would use a card); tested 40–80% |
| 29 | Lumpy purchases | Chance 10% a month, median 30% of income; paid from cash, else card, else they wait | Assumed, chance tested 5–20% |
| 30 | **Share of the balance paid, f** | Per person, fixed: **Beta(0.19, 0.30)**. U-shaped: 43% of draws are under 10% of the balance, 22% are over 90% | Data: Keys & Wang (CFPB, 16 million account-months, 2008–12): mean 39%, sd 40% (median 9%; this Beta's median is 21%). Fixed per person: Keys & Wang find behaviour persistent. Layer 4 tests occasional redraws |
| 31 | **Everyday card use** | 34% of regular spending is paid by card | Data: Fed Diary of Consumer Payment Choice 2025, 16.1 of 47.3 payments a month by card (34% by number; share by value assumed equal). Tested 20–45% |
| 5 | Usual cushion B* | Log-normal | Fitted (below) |
| 4 | Spare share s | 5, 10, 15 and 25% of income | Assumed grid |

**Fitted (2 values per world)**
- Median of B* → JPMC: 48% lack the buffer for their usual income dip.
- Spread of B* → JPMC: 65% lack the buffer for a dip and a spike in the same month.

**Checked (not used in fitting)**

| Check | Real figure | Source |
|---|---|---|
| Households revolving, steady over time | About 45% | SCF 2025; Bankrate 47% |
| Accounts paying in full | 36.9% | Philadelphia Fed Q2 2026 |
| Accounts paying only the minimum | 10.15% | Philadelphia Fed Q2 2026 |
| Accounts 30+ days past due | 1.66% | Philadelphia Fed Q1 2026 |
| Balances 30+ days past due | 3.3% | Philadelphia Fed Q1 2026 |
| Lacking the buffer for their usual spending spike | 46% | JPMC |
| Dip and spending spike in the same month | 1 in 5.5 years | JPMC |
| Age of current debt: at least 1, 3, 5 years | 61%, 31%, 21% of debtors | Bankrate 2026 (cross-section; measured in years 8–10 of the run) |
| Could cover $400 from cash | 63% | SHED (loose: a hypothetical question vs the month-end balance) |
| Spending spikes | 1 in 4 months | JPMC (expected gap: lumpy purchases can't produce it; reported) |

**Baseline outputs (debt holders at month 0).** Share who clear within 10 years and when, interest, fees, late marks, charge-offs, and the share of spare money that actually reached the cards (the measured gap).

**Run.** Three worlds at s = 10% for the fit and checks, then the s grid; 20,000 households each.

**Sources:**
- [Keys & Wang](https://gflec.org/wp-content/uploads/2015/05/Keys-Minimum-payments-and-debt-paydown-5_15_GW_FED.pdf)
- [Fed Diary of Consumer Payment Choice 2026](https://www.frbservices.org/binaries/content/assets/crsocms/news/research/2026-diary-consumer-payments-choice.pdf)
- [Philadelphia Fed Q1 2026](https://www.philadelphiafed.org/surveys-and-data/2026-q1-large-bank)
- [FRED: minimum-payment share](https://fred.stlouisfed.org/series/RCCCBSHRMIN)
- [FRED: full-payment share](https://fred.stlouisfed.org/data/RCCCBSHRFULL)
- [FRED: 30+ days past due, accounts](https://fred.stlouisfed.org/series/RCCCBACTDPD30P)
- [Bankrate 2026](https://www.bankrate.com/f/102997/x/4984941a16/credit-card-debt-survey-2026-_-press-release.pdf)
- [Gathergood et al.](https://ore.exeter.ac.uk/repository/handle/10871/39142)
- [SCF 2025 (24/7 Wall St.)](https://247wallst.com/personal-finance/2026/11/02/average-credit-card-debt-hit-8000-the-median-is-just-3100/)

### 9.4 Layer 2 results (15 Nov 2026)

**Changes made while building (approved 15 Nov)**
- **q replaced by the two-mode model.** The single U-shaped f made 93% revolve, because nobody pays exactly 100%.
  - **Modes:** paying in full, or revolving. While revolving, people pay a share of the balance: Beta with mean 9%, spread κ = 4 (assumed).
  - **Switching:** a monthly chance e of starting to revolve. A chance of deciding to pay it off, at one of two speeds (half the households fast, half slow), after which they pay as much as cash allows until it's cleared.
- **Code fixes:**
  - Households paying in full hold back the cash for their card bill before the spend-down rule applies.
  - Extra payment is split by what's left on each card after its minimum (this removed rounding leftovers).
  - The layer 1 set-aside is restored: spare money first covers net paydown of the cards, and the rest leaves the account.
- **Cushion:** median fitted to JPMC 65% (dip and spike together), spread fixed at 1.0. The two JPMC buffer figures can't both be matched (see below).

**Fitted values**

| World | e (start revolving / month) | Return speed fast / slow | Cushion median (weeks) |
|---|---|---|---|
| Middle | 3.2% | 8.3% / 1.9% a month | 1.9 |
| Rough | 2.7% | 7.5% / 1.7% a month | 0.9 |
| Calm | 5.5% | 4.4% / 2.5% a month | 1.6 — **fit didn't converge (63% revolve); redo** |

**Checks, Middle world, s = 10%** (Rough is similar unless noted)

| Check | Model | Real | |
|---|---|---|---|
| Households revolving (fitted) | 48%, steady over 10 years | 45–47% | fit |
| Debt age ≥ 1 / ≥ 5 years (fitted) | 62% / 22% | 61% / 21% | fit |
| Debt age ≥ 3 years | 34% | 31% | ✓ |
| Accounts paid in full | 42% | 36.9% | ✓ close |
| Income dip and spending spike in the same month | 1 in 6 years (Rough: 1 in 2) | 1 in 5.5 | ✓ Middle |
| **Accounts paying only the minimum** | **25%** | 10.15% | ✗ 2.5× |
| **Accounts 30+ days past due** | **2.7%** (Rough 4.9%) | 1.66% | ✗ 1.6× |
| **Balances 30+ days past due** | **7.0%** (Rough 10.9%) | 3.3% | ✗ 2× |
| Lacking the buffer for the usual income dip | 19% | 48% | ✗ (can't fit both JPMC figures) |
| Lacking the buffer for the usual spending spike | 5% | 46% | ✗ structural: lumpy purchases are only made when cash or a card allows |
| Could cover $400 from cash | 87% | 63% | loose |
| Spending spike months | 15% | 25% | known gap |

**Baseline without the app (debt holders at month 0, Middle, s = 10%)**
- 95% clear their cards at some point; the median time to the first clearing is 16 months.
- Only 52% are debt-free at year 10 (people re-borrow).
- Interest over 10 years: median $7,257, mean $15,212. Fees: mean $361. Late marks: 10.7 on average.
- 16% have a card charged off.
- Net paydown is a median 6% of their spare money: most spare money doesn't reach the debt.

Code: `scratchpad/cc/ref/layer2b.py`, `fit_l2b.py`, `final_l2.py`; results in `final_l2_<world>_res.json`.

### 9.5 Layer 2 refit: revolvers' payment share fitted (15 Nov 2026)

**What changed.** The revolvers' average share of the balance paid is now fitted to the Philadelphia Fed's 10.15% minimum-only figure, instead of being assumed at 9%. It came out at **about 21% in every world**. All worlds were refitted, and Calm now converges.

**Fitted values**

| World | Share paid while revolving | Start revolving (per month) | Return fast / slow | Cushion median (weeks) |
|---|---|---|---|---|
| Calm | 20% | 2.8% | 8.0% / 1.8% | 1.5 |
| Middle | 21% | 2.8% | 6.9% / 1.5% | 1.9 |
| Rough | 21% | 2.1% | 5.2% / 1.3% | 0.8 |

**Checks at s = 10%** (fitted rows marked)

| Check | Real | Calm | Middle | Rough |
|---|---|---|---|---|
| Revolving *(fitted)* | 45–47% | 45% | 48% | 48% |
| Minimum only *(fitted)* | 10.15% | 9.9% | 9.5% | 9.2% |
| Debt ≥ 1 / ≥ 5 years *(fitted)* | 61% / 21% | 60 / 20% | 62 / 22% | 62 / 22% |
| Debt ≥ 3 years | 31% | 32% ✓ | 34% ✓ | 34% ✓ |
| Accounts paid in full | 36.9% | 46% | 43% | 41% ✓ |
| 30+ days late, by accounts | 1.66% | 2.1% ~ | 2.3% ~ | 4.5% ✗ |
| 30+ days late, by balances | 3.3% | 5.3% ✗ | 5.8% ✗ | 9.8% ✗ |
| Dip and spike in the same month | 1 in 5.5 years | 1 in 5.2 ✓ | 1 in 5.6 ✓ | 1 in 1.6 ✗ |
| Lacking a buffer: dip / spike | 48% / 46% | 15 / 8% ✗ | 18 / 4% ✗ | 4 / 1% ✗ |
| $400 from cash (loose) | 63% | 87% | 88% | 85% |

**Baseline without the app (debt holders at month 0, s = 10%)**

| | Calm | Middle | Rough |
|---|---|---|---|
| Ever clear their cards | 95% | 94% | 94% |
| Median months to first clearing | 15 | 16 | 17 |
| Debt-free at year 10 | 54% | 51% | 51% |
| 10-year interest, median / mean | $6,039 / $11,853 | $6,340 / $12,167 | $6,839 / $12,902 |
| Fees (mean) | $283 | $316 | $576 |
| Late marks (mean) | 8.3 | 9.4 | 17.1 |
| A card charged off | 13% | 13% | 14% |
| Net paydown as a share of spare money (median) | 6% | 6% | 7% |

### 9.6 Fixing late payments (15 Nov 2026)

**Debt scaled to income: no effect.** Late by balance stays 5.4% (Middle). Lateness isn't driven by starting debt.

**Cause.** A card payment is missed only when the account is empty. The model paid other bills first and card minimums from what was left.

**New parameter #32, minimum priority:** the share of a card-minimum shortfall covered by letting other bills slide (the gap is added to unpaid bills).
- Fitted to the Philadelphia Fed's 1.66% of accounts 30+ days past due, so that figure is now **fitted, not a check**.
- Fitted values: **Calm 0.34, Middle 0.49, Rough 0.99.** Even at 0.99, Rough only reaches 2.4%, and at 1.0 nobody is ever late.

| Check (s = 10%) | Real | Calm | Middle | Rough |
|---|---|---|---|---|
| Late by account *(fitted)* | 1.66% | 1.7% | 1.7% | 2.4% |
| Late by balance | 3.3% | 5.5% ✗ | 5.9% ✗ | 8.0% ✗ |
| Minimum only | 10.15% | 10.6% | 10.6% | 12.3% |
| Revolving | 45–47% | 46% | 49% | 49% |
| Debt ≥ 3 years | 31% | 32% | 34% | 35% |
| Households with a month of unpaid bills in a year | about 17% (SHED, loose) | 19% | 21% | 36% |

**Known gap: late accounts carry larger balances than in reality** (about 1.7×). Possible reasons:
- In the model, delinquent cards keep growing with the penalty rate and fees until charge-off.
- Real issuers cut limits and work out payment plans earlier.

The gap is recorded, not forced.

**Baseline without the app (debt holders at month 0, Middle, s = 10%)**
- 94% clear their cards at some point; 49% are debt-free at year 10.
- Median 10-year interest: $6,406.
- 6.6 late marks on average.
- 11% have a card charged off.

**Rough is a stress world,** not a description of the typical household. Even with card minimums protected almost every time, it is late 1.4× the real rate, and unpaid bills are twice SHED's figure.

### 9.7 Testing the late-payment theories, and the freeze (15 Nov 2026)

| Theory | Test | Late by balance (Middle) |
|---|---|---|
| Late cards keep taking new charges | Block charges on cards that are past due | 5.9% → 5.5% (**kept**: real issuers freeze late cards) |
| Too few balances overall | Card use 34% → 45% of spending | 5.5% → 5.3% (no real change; not kept) |
| Real lateness also comes from forgetting | A chance of missing for non-money reasons, fitted to the UK roll rate (15.5% of one-payment-late accounts go on to two payments late; FICO, 11 UK issuers, 2018), with minimum priority refitted | **Worse: 6.7%.** Minimum priority went to 0.997, so the broke households stopped being late but the forgetters were. **Rejected; not kept** |
| Starting debt independent of income | Debt scaled to income | No change |

**Diagnosis.** The model gets *how many* accounts are late right, but a late card carries about 3.3× the average balance, against about 2× in reality. Late households have typical incomes. The cause is the largest debts running out of cash, not low income. This is recorded as a **known gap**.

**What this means for the app study.** Late marks and fees per account are matched. The *size* of a delinquent balance is overstated, so the cost of falling behind may be somewhat overstated in all worlds equally.

**Frozen layer 2:** the fitted values in `fit_l2d_<world>.json` (section 9.6), with new charges blocked on late cards, and no forgetting.

Sources:
- [FICO, UK card roll rates](https://marketplace.fico.com/blogs/uk-card-delinquency-roll-rates-creep-higher)

### 9.8 Layer 3, first run (16 Nov 2026)

**Setup.** The debt holders at month 0 in each world, with identical lives and draws to layer 2. Only their card payments change. N = 20,000 households per world, over 10 years.

**How the strategies are built**
- **The app's split is highest rate first** (ties: smaller balance), instead of searching every order each month. E0 showed the difference is a median of 8¢, so strategies 1 and 4 merge.
- **Short months:** the app covers the smallest minimums first.
- **The plan is to pay this month's new purchases plus the stated amount** toward the old debt, at least the minimums, at most the cash in the account. A first version left out new purchases and looked worse than having no app; that was fixed.
- **Adherence** uses a separate random stream, so lives and layer 2 behaviour stay identical.

**Results: median 10-year interest, and the share debt-free at year 10** (stated amount accurate, plan followed every month)

| Strategy | Calm | Middle | Rough |
|---|---|---|---|
| 0 · No app | $5,982 · 53% | $6,249 · 49% | $6,865 · 48% |
| 1 · Same amounts, app's split | $5,925 · 53% | $6,161 · 49% | $6,637 · 49% |
| 2 · Steady plan | $3,775 · 81% | $3,913 · 80% | $4,683 · 70% |
| 3 · Plan + cash buffer (1 month of minimums) | $3,831 · 80% | $3,954 · 79% | $4,802 · 68% |
| 5 · Plan + no new purchases on cards carrying debt | **$2,397 · 83%** | **$2,506 · 82%** | **$2,908 · 75%** |
| 2 · Steady plan, followed 75% of months | $4,453 · 67% | $4,650 · 64% | $5,453 · 59% |

**Fees and late marks (mean per person)**

| Strategy | Middle | Rough |
|---|---|---|
| 0 | $223 · 6.7 | $295 · 9.1 |
| 2 | $158 · 4.6 | $234 · 6.9 |
| 5 | $202 · 5.9 | $295 · 8.7 |

**Cards charged off**

| Strategy | Calm | Middle | Rough |
|---|---|---|---|
| 0 | 13.3% | 11.7% | 4.2% |
| 1–5 | 12–14% | 12–13% | **11–12%** |

**Holds in all three worlds**
- **The steady plan beats no app** on median interest (−32 to −38%), fees (−21 to −29%), late marks and the share debt-free. It still does when followed only 75% of the time.
- **Stopping new purchases on cards that carry debt gives the largest interest cut** (−58 to −60%). It has more late marks than the plan alone, because cash now pays for everyday spending.
- **The split alone adds little** (1–3%).
- **The cash buffer doesn't help in any world** (slightly worse at every size: 0.5, 1 and 2 months of minimums). **Dropped.**
- **Overstating the amount by 25–50% didn't hurt here.** Payments are capped by cash and minimums are covered first, so overstating only draws the cushion down faster. Caveat: the model may understate the risk of draining the cushion.

**Flaws found in the app's strategy**
1. **Charge-offs rise with the app,** sharply in Rough (4% → 11%). In short months the app always skips the same card (the largest minimum), so that card misses 6 times in a row and is charged off. Without the app, misses spread randomly across cards. **Fix:** the short-month rule must include the risk of charge-off and penalty for consecutive misses, and avoid missing the same card repeatedly.
2. **Mean interest isn't improved, and is worse in Rough** ($16,907 vs $15,131). Households with large debts were paying more than the stated amount on their own (about 21% of the balance when cash allowed). The plan capped them at the stated amount. **Fix:** the plan is *at least* the stated amount, and more when cash is there; never below what the person would pay anyway.

Code: `scratchpad/cc/ref/layer2b.py` (app options), `layer3.py`; results in `layer3_<world>.json`.

### 9.9 Layer 3, second run: fixes and fairness tests (16 Nov 2026)

**Strategy fixes (v2)**
1. **Short months:** cover first the cards that are already late (closest to the penalty rate and charge-off), then the smallest minimums.
2. **Amount:** at least the stated amount (new purchases + stated amount toward old debt), and more if the person would have paid more anyway.

**Fairness tests.** Each applies to everyone, with and without the app; all values are assumed.
- **Payment after spending:** 50% of the month's spare money is gone before the due date.
- **Unpaid other bills carry over,** with a $35 late fee each month.
- **Limit cuts:** each month, each card has a 0.5% chance of being capped at its balance.
- **All three together.**

**Median total cost over 10 years** (interest + card fees + other-bill fees) **and share debt-free at year 10.** Plan followed every month; stated amount accurate.

| Test | Strategy | Calm | Middle | Rough |
|---|---|---|---|---|
| Base | No app | $6,163 · 53% | $6,411 · 49% | $7,089 · 48% |
| Base | Plan | $3,498 · 86% | $3,574 · 85% | $4,240 · 79% |
| Base | Plan + no new purchases | $2,326 · 86% | $2,368 · 86% | $2,821 · 82% |
| All tests | No app | $5,508 · 63% | $5,741 · 60% | $6,748 · 57% |
| All tests | Plan | $3,284 · 87% | $3,405 · 87% | $4,207 · 79% |
| All tests | Plan + no new purchases | $2,625 · 87% | $2,663 · 87% | $3,301 · 82% |

**Risk measures, Middle world** (late marks · cards charged off · other-bill fees)

| Test | No app | Plan | Plan + no new purchases |
|---|---|---|---|
| Base | 6.7 · 11.7% · — | 5.5 · 9.4% · — | 6.8 · 11.3% · — |
| All tests | 10.5 · 34% · $373 | 8.1 · 26% · $326 | 10.4 · 31% · $438 |

**Conclusions** (each holds in all three worlds and all five test settings)
1. **The steady plan beats no app on every measure:**
   - total cost −35 to −46% (median), and −25 to −50% (mean);
   - debt-free at 10 years: 77–89% vs 46–63%;
   - fewer late marks and fewer charge-offs, and lower other-bill fees.
2. **Overstating the amount by 50% never hurts,** even with payment after spending: a slightly lower cost and slightly more debt-free.
3. **The cash buffer never helps,** even with other-bill fees and limit cuts. A larger buffer is worse; at 4 months of minimums it is the worst. **Dropped.**
4. **No new purchases on cards carrying debt is a trade-off, not a free win.**
   - **Gain:** the lowest total cost everywhere (−20 to −35% vs the plan alone).
   - **Cost:** more late marks, unpaid other bills and other-bill fees than the plan alone, and about as many late marks as having no app. Cash now covers everyday spending, so shortfalls hit bills.
   - **App implication:** offer it as an option for people with a cushion; it isn't the default.
5. **The "other bills carry over" test changes the world itself.** Charge-offs roughly double with or without the app, so that world isn't calibrated. It's used only as a stress test.

**Remaining limits**
- Adherence is independent of how hard the plan is, so giving up is not modelled.
- Fairness test values are assumed.
- The split uses highest rate first, which E0 showed is near-identical to the search.

Code: `layer2b.py` (v2, pre_share, arrears, p_cut), `layer3v2.py`; results in `layer3v2_<world>.json`.

### 9.10 Middle path: debit only when cash comfortably covers the month (16 Nov 2026)

**Strategy 6:** the plan (v2), plus: while a card carries debt, everyday spending moves to cash, but only in months when cash after income covers the month's spending, the card bill and the usual cushion. Otherwise the card is used as normal.

**Median total cost (10 years) · late marks · charge-offs · debt-free at year 10**

| World / test | No app | Plan | Plan + stop card | **Plan + debit when comfortable** |
|---|---|---|---|---|
| Calm, base | $6,163 · 6.8 · 13.3% · 53% | $3,498 · 5.5 · 11.2% · 86% | $2,326 · 7.0 · 13.3% · 86% | **$2,545 · 4.9 · 10.6% · 88%** |
| Middle, base | $6,411 · 6.7 · 11.7% · 49% | $3,574 · 5.5 · 9.4% · 85% | $2,368 · 6.8 · 11.3% · 86% | **$2,635 · 4.8 · 8.8% · 88%** |
| Rough, base | $7,089 · 9.1 · 4.2% · 48% | $4,240 · 7.7 · 3.3% · 79% | $2,821 · 9.6 · 3.5% · 82% | **$3,006 · 6.8 · 3.1% · 82%** |
| Middle, all tests | $5,741 · 10.5 · 34% · 60% | $3,405 · 8.1 · 26% · 87% | $2,663 · 10.4 · 31% · 87% | **$2,706 · 7.3 · 24% · 89%** |
| Rough, all tests | $6,748 · 15.3 · 21% · 57% | $4,207 · 13.0 · 17% · 79% | $3,301 · 15.6 · 19% · 82% | **$3,255 · 11.8 · 16% · 82%** |

**Result: the middle path is best overall in every world and test.**
- It keeps most of the saving from stopping card use (median cost within $40–270 of "stop card", and lower under all tests in Calm and Rough).
- It has the **fewest late marks, the fewest charge-offs, the highest share debt-free, and the fewest months with unpaid bills** of all strategies.
- Stopping card use outright shifts trouble to other bills. Switching only when cash allows avoids that.

**Recommended app strategy (current):**
1. Steady plan: this month's new purchases + the stated amount toward the old debt, at least that, more if the person would pay more anyway.
2. Highest rate first.
3. In short months, cover the cards already late first, then the smallest minimums.
4. While carrying debt, use debit for everyday spending in months when cash comfortably covers it.

No cash-buffer rule.

### 9.11 Monthly confirm-or-change amount (16 Nov 2026)

**Strategy "ask."** Each month the app shows the plan amount pre-filled, and the person can raise it. In the simulation they raise it to cover new purchases plus whatever cash is above their usual cushion (if that's more than the plan). The amount is still capped by cash, and the split is as before.

**Median total cost (10 years) · mean total cost · debt-free at year 10**

| World / test | Plan + debit | **Plan + debit + ask** |
|---|---|---|
| Calm, base | $2,545 · $5,849 · 87.7% | **$2,438 · $5,367 · 88.7%** |
| Middle, base | $2,635 · $6,385 · 87.5% | **$2,536 · $5,935 · 88.7%** |
| Rough, base | $3,006 · $6,922 · 82.3% | **$2,803 · $6,160 · 85.2%** |
| Middle, all tests | $2,706 · $5,696 · 88.5% | **$2,596 · $5,264 · 89.4%** |
| Rough, all tests | $3,255 · $11,157 · 82.2% | **$3,081 · $10,296 · 84.7%** |

**Result.** Asking monthly helps in every world and test, with no added risk.
- Median cost falls 3–7% and mean cost 7–11%. Debt-free at year 10 rises 1–3 points.
- Late marks, charge-offs and unpaid bills are unchanged.
- The gain is largest where months swing most (Rough), and largest without the debit rule. For the plan alone in Rough, the median falls 11%.
- **Caveat:** an upper bound. It assumes that when asked, the person puts all cash above their usual cushion toward the cards.

**App implication.** Each month, at payment time, show "This month: $X (your plan) · Change", with the effect on the date and the interest shown live (precedent: Apple Card's payment wheel). The setup amount stays as the default and the starting forecast.

### 9.12 Giving up, and the fairness-test values (16 Nov 2026)

**A. Giving up**
- **Model:** each month, a person following the plan may quit and go back to their own habits. The quitting rate falls with time in the plan.
  - **Fitted** to Cambridge Credit Counseling's DMP pattern (enrolled in early 2008: 38% completed; dropouts front-loaded). It gives 62–64% still following at month 12 (real 65%) and 49–50% at month 24 (real 51%).
  - **Assumed:** quitting is (1 + k) times more likely after a month the plan couldn't be paid, with k = 0, 1, 3. A harsher variant doubles the quitting rate (closer to typical app churn).
  - **Variants:** quitting is permanent, or people return with a 5% or 15% monthly chance.
- Sources: [Cambridge transparency report](https://www.cambridge-credit.org/pdfs/Transparency8.pdf); [AFCC 2018](https://ghllc.com/wp-content/uploads/2020/05/2018.02.05-AFCC-Report-Consumers-in-Crisis.pdf) (20–25% complete; an industry-commissioned source).

**Middle world: median total cost (10 years) · debt-free at year 10 · still following at year 5**

| Setting | Plan | Plan + debit | Plan + debit + ask |
|---|---|---|---|
| No app | $6,411 · 49% | — | — |
| Nobody quits | $3,574 · 85% | $2,635 · 88% | $2,536 · 89% |
| Permanent quitting, DMP rate (k = 1) | $4,907 · 62% · 36% | $4,242 · 63% | $4,167 · 63% |
| Permanent, harder plans hit harder (k = 3) | $5,033 · 60% · 31% | $4,407 · 61% | $4,343 · 61% |
| Permanent, twice the DMP rate (k = 1) | $5,718 · 53% · 12% | $5,396 · 54% | $5,331 · 54% |
| Quit, 5% monthly return (k = 1) | $4,216 · 80% · 77% | $3,363 · 82% | $3,220 · 84% |
| Quit, 15% monthly return (k = 1) | $3,896 · 84% · 91% | $2,960 · 86% | $2,838 · 87% |

Calm and Rough show the same pattern. Rough at the DMP rate (k = 1): no app $7,089 · 48%; plan + debit $4,804 · 60%; with 5% return $3,830 · 77%.

**Findings (all three worlds)**
1. **The app still beats no app even when half the people quit for good.**
   - DMP rate: median cost −30 to −35%, and +10 to +15 points debt-free.
   - Twice the DMP rate: −15%, and +4 to +5 points.
2. **Winning people back is worth almost as much as keeping them.** A 5% monthly return recovers most of the loss: debt-free 77–83% vs 85–88% with nobody quitting. **App implication:** re-engagement after a lapse (a gentle check-in after a missed or skipped month) is a core feature, not an extra.
3. **The strategy ranking doesn't change with quitting:** plan + debit + ask > plan + debit > plan > no app.
4. **Overstating still doesn't hurt, even when hard months drive quitting (k = 3).** With stated amounts 25–50% too high, results change by under 1%. Months when cash can't cover the plan are rare and are driven by shocks, not by the stated amount. The cost of overstating is a wrong *date*, not a worse *outcome*; that's for layer 4.

**B. Fairness-test values.** One at a time, around the "all tests" setting:
- spare money gone before the due date: 25 / 50 / 75%;
- other-bill late fee: $15 / $35 / $75;
- limit cuts: 0.25 / 0.5 / 1% a month;
- plus all at their harshest (75%, $75, 1%).

**Result: the ranking holds in all 30 combinations (10 settings × 3 worlds).** Plan + debit + ask is cheapest, then plan + debit, then plan, then no app, with the same order for debt-free share and late marks. The gaps stay about the same size: plan + debit vs no app −50 to −55% median cost in Calm and Middle, −50 to −55% in Rough.
- **Limit cuts lower costs for everyone,** because cut cards stop accumulating new charges. A higher cut rate helps no-app households most, but never closes the gap.

**Conclusion.** The recommended strategy doesn't depend on the assumed fairness values, on people quitting, or on which world is true.

Code: `layer2b.py` (quit_a, quit_tau, quit_k, ret), `layer3v5.py`; results in `layer3v5_<world>.json` and `l3v5_summary.txt`.

### 9.13 Layer 4, first run: forecast honesty (16 Nov 2026)

**Setup**
- **App users:** strategy plan + debit + ask, in each world; 3,000 per world.
- **What's observed:** the balance after each payment, the APR and the stated amount S. Net paydown x_t = c_{t−1}(1 + APR/12) − c_t, and u = x/S.
- **The population library:** app users from all three worlds, pooled.
  - Typical u: median 1.84. App users pay down nearly twice their stated amount, because of the monthly question and their own good months.
  - Between-person spread τ = 1.08; month-to-month noise σ = 2.64 (robust: median and MAD).
- **A:** u = 1 every month.
- **B:** 500 futures, each a random library person's sequence.
- **C:** Bayesian normal–normal update on the person's typical u (their own median of observed months), with weight n/(n + σ²/τ²), about n/(n + 6). Futures are the posterior draw plus library residuals.
- **Scored at months 0, 3, 6, 12 and 24** for people still in debt; the true date comes from the simulation.

**Coverage of the 90% range / broken promises (true date later than the range) / median width in months**

| World | Month 3, B | Month 3, C | Month 12, B | Month 12, C | Month 24, B | Month 24, C |
|---|---|---|---|---|---|---|
| Calm | 94% / 0% / 129 | 88% / 6% / 17 | 95% / 0% / 128 | 90% / 3% / 37 | 95% / 0% / 125 | 86% / 5% / 54 |
| Middle | 95% / 0% / 127 | 89% / 7% / 15 | 94% / 0% / 127 | 85% / 6% / 35 | 92% / 0% / 125 | 80% / 8% / 33 |
| Rough | 96% / 0% / 128 | 91% / 5% / 23 | 96% / 0% / 126 | 84% / 7% / 33 | 94% / 0% / 94 | 76% / 15% / 39 |

**Findings**
1. **B is honest but useless.** Its ranges span about 10 years, because some library people never finish.
2. **C (learning) gives usable ranges** (15–55 months wide) **but is overconfident.**
   - Coverage is 76–91% (target 90%). Broken promises are 3–15% (target about 5%).
   - It's worst for long, hard cases (Rough at month 24: 15%).
   - The cause: C learns the person's *typical* paydown, but uses everyone's noise. Erratic people get ranges that are too narrow.
3. **A (plain calculator) is badly wrong for the hard cases.** For people still in debt at month 24, its median error is 50–88 months. App users pay well above the stated amount on average, but erratically.
   - **Overstating breaks A's promise:** in Calm, broken promises rise from 9% to 22% at month 6 with a 50% overstatement. C barely moves (coverage 84% → 87%), because it learns the real pace.
4. **Same people over time** (those still in debt at month 24):
   - Error falls for both B and C as the date nears (Middle C: 15 → 5 months; Rough C: 24 → 7).
   - **C beats B in Rough from month 3** (13 vs 19 months), but not clearly in Middle. Learning helps most where people differ most.
5. **Month 0 looks easy (median error 1 month) only because half of app users clear within about 3 months.** Debts are small. Hard cases at month 0 have a median error of 15–24 months.
6. **Skipped check-ins (25% of months):** barely matter.
7. **A world C has never seen (prior built without Rough):** slightly worse. Broken promises 17% at month 24 in Rough.

**Next (proposed)**
- **(a) Learn each person's own noise as well as their typical pace.** This is the Normal–Inverse-Gamma update in section 4.3. Erratic people would get wider ranges.
- **(b) Calibrate C's ranges on the library** (conformal calibration): pick the percentiles that actually deliver 90% coverage, separately by month and by how long the person has been in debt.
- **Then re-score.** The target is about 90% coverage and about 5% broken promises in every world, including the unseen-world test.

### 9.14 Layer 4, second run: personal noise and calibration (16 Nov 2026)

**Changes to C**
- **(a) Each person's own noise:** their month-to-month spread (MAD of observed paydown ratios) is shrunk toward the population's typical spread (s0 = 2.2 × S). The prior strength is estimated from how much people's spreads vary (ν0 = 2.2). Futures use standardized library residuals scaled to the person.
- **(b) Conformal calibration:** on a separate calibration set (a different seed, all three worlds), the quantile levels are chosen so that 5% of true dates fall below the range and 5% above, separately for each check-in month. For the never-seen test, calibration uses Calm + Middle only.
  - Levels found: month 0 [12%, 90%]; month 3 [6%, 99%]; month 6 [6%, 98%]; month 12 [7%, 96%]; month 24 [9%, 97%].
  - So the raw ranges were too narrow at the late end.

**Calibrated 90% range: coverage / broken promises / median width (months)**

| | Month 3 | Month 6 | Month 12 | Month 24 |
|---|---|---|---|---|
| Calm | 92% / 4% / 111 | 87% / 6% / 34 | 88% / 7% / 35 | 90% / 3% / 83 |
| Middle | 92% / 5% / 108 | 90% / 6% / 60 | 90% / 5% / 48 | 90% / 3% / 99 |
| Rough | 93% / 4% / 126 | 93% / 5% / 125 | 95% / 3% / 112 | 89% / 4% / 115 |
| Rough, never seen | 93% / 3% / 126 | 94% / 4% / 130 | 97% / 2% / 118 | 93% / 2% / 123 |
| Middle, overstating 50% | 94% / 3% / 125 | 91% / 5% / 86 | 89% / 6% / 41 | 88% / 5% / 81 |
| Middle, 25% of check-ins skipped | 94% / 3% / 123 | 89% / 6% / 94 | 88% / 5% / 61 | 88% / 5% / 92 |

**Result 1: honesty is achieved.** Coverage is 86–97% and broken promises 2–9%, in every world, with overstating, with skipped check-ins, and in the never-seen world. The typical error of the median date is 2–7 months.

**Result 2: an honest 90% range is often too wide to be useful** (35–130 months). Its late end often reaches the 10-year horizon. For a real share of people, a run of hard months can push the date out by years, and an honest 90% range has to include that.

**80% and 50% ranges** (levels calibrated on Middle, tested on Calm and Rough)

| Range | Calm: coverage / broken / width | Rough: coverage / broken / width |
|---|---|---|
| 80% | 80–89% / 6–11% / 3–28 months | 79–88% / 4–9% / 3–104 months |
| 50% | 49–68% / 20–29% / 1–8 months | 57–65% / 12–19% / 1–12 months |

**Implications for the forecast shown in the app (decision 1, to revisit)**
- A 90% "possibly as late as" date is honest but usually says "years"; it isn't useful as a headline.
- An 80% range is usable for most people (Calm and Middle: 14–28 months wide after a few check-ins), at the cost of more broken promises (about 10%).
- **Option:** show the most likely date plus an 80% "likely by" date. Add a plain note when the 90% end runs past about 10 years: "If hard months keep coming, it could take much longer."

Code: `layer4b.py`; calibration levels in `l4b_levels.json`; results in `l4b_R_*.pkl`.

### 9.15 Spread prior fitted properly (16 Nov 2026)

**Correction.** In 9.14, the prior strength ν0 was set by a shortcut with two errors in opposite directions:
- it used the variation of log-spread instead of log-variance;
- it didn't remove the part of that variation that comes purely from chance.

**Now fitted by empirical Bayes,** as in limma's moderated variance (Smyth 2004):
- **Model:** sᵢ² / s0² ~ F(dᵢ, ν0), fitted by maximum likelihood on library people with at least 6 in-debt months.
- **Effective degrees of freedom:** a MAD-based variance is treated as chi-square with d = 0.37(n − 1), since MAD's efficiency is 37%.
- **Result: ν0 = 2.43, s0 = 1.87** (rough version: 2.2 and 2.2).
- **The person's own spread now weighs:** 23% at 3 months, 43% at 6, 63% at 12, 78% at 24 (before: 69% at 6).
- **Posterior scale:** s² = (ν0 s0² + d sᵢ²) / (ν0 + d).

**Re-scored (calibrated 90% range: coverage / broken / width)**

| | Month 3 | Month 6 | Month 12 | Month 24 |
|---|---|---|---|---|
| Calm | 92% / 4% / 105 | 87% / 6% / 40 | 89% / 6% / 37 | 92% / 3% / 84 |
| Middle | 92% / 5% / 70 | 90% / 6% / 49 | 90% / 5% / 49 | 89% / 3% / 93 |
| Rough | 93% / 4% / 123 | 92% / 5% / 122 | 95% / 3% / 99 | 89% / 4% / 112 |
| Rough, never seen | 93% / 3% / 124 | 94% / 4% / 127 | 96% / 3% / 100 | 92% / 3% / 120 |

**Result: practically unchanged.**
- Honesty holds everywhere (87–96% coverage, 2–6% broken promises).
- The ranges are a little narrower in Middle at month 3 (70 vs 108 months).
- Calibration still does most of the work: the raw ranges remain overconfident by about the same amount.
- **Conclusion:** the width of honest ranges reflects real uncertainty (job losses, long hard spells), not a flaw in the noise estimate. Decision 1 is now settled; see 9.16.

### 9.16 Forecast decision: "by" date = late end of the 80% range (16 Nov 2026)

**What the app shows**
- **"Card-free by [date]":** the calibrated 90th percentile of the futures, i.e. the late end of an 80% range. It's met about 9 times in 10.
- **"On pace for [date]":** the median, in smaller type.
- **Why not "most likely":** that would mean the mode. It's unstable with 500 futures, and it's optimistic for right-skewed dates.
- **Why not "even chance by":** hard to interpret.

**Calibrated one-sided levels** (percentile of C's futures, by check-in month; calibration set: all worlds pooled)

| Month | 0 | 3 | 6 | 12 | 24 |
|---|---|---|---|---|---|
| Level | 84 | 97 | 96 | 92 | 95 |

**Share finishing later than the "by" date (target 10%) · median months from "on pace for" to "by"**

| | Month 0 | Month 3 | Month 6 | Month 12 | Month 24 |
|---|---|---|---|---|---|
| Calm | 6% · 2 | 9% · 11 | 11% · 10 | 14% · 8 | 6% · 19 |
| Middle | 6% · 2 | 10% · 9 | 11% · 11 | 12% · 10 | 7% · 19 |
| Rough | 10% · 2 | 7% · 16 | 8% · 24 | 7% · 14 | 7% · 27 |
| Rough, never seen | 10% · 2 | 8% · 16 | 6% · 30 | 7% · 13 | 7% · 39 |
| Middle, overstating 50% | 12% · 2 | 10% · 11 | 12% · 14 | 14% · 10 | 8% · 20 |
| Middle, 25% of check-ins skipped | 7% · 2 | 9% · 10 | 11% · 13 | 11% · 10 | 6% · 21 |

**Rejected alternative:** an "8 in 10 by" date (the 80th percentile).
- It has a tighter gap to "on pace for" (4–12 months), but 12–25% finish later (target 20%).
- With overstating, 31% finish later at setup.

**Known weakness:** month 12 runs slightly over target in Calm and Middle (12–14%). Per-month calibration could be refined with more calibration data.

Code: one-sided levels in `l4c_onesided_levels.json`; example person chart: `scratchpad/person_forecast.png` (`person_fig.py`).

### 9.17 Robustness sweep (16 Nov 2026)

**Added: the Stress world.** Rough with income spikes and dips 1.5× larger (dips capped at −95%). Its card behaviour is borrowed from Rough, not refitted. With no app: 48% revolving, 3.0% of accounts late, 11.1 late marks per debtor.

**Strategy sweep:** 304 runs, 20,000 households each, about 20 minutes. Strategies: no app / plan / plan + debit / plan + debit + ask, in Calm, Middle, Rough and Stress.
- **(a) Spare money:** 5, 10, 15 and 25% of income.
- **(b) Fourteen assumption settings, one at a time:**
  - spend-down rate λ: 0.1 and 0.5;
  - who carries debt ρ: 0 and 0.6;
  - everyday card use: 20% and 45%;
  - shortfall on card: 80%;
  - utilization: 30% and 80%;
  - debt scaled to income;
  - refund share: 0 and 60%;
  - lumpy purchases: 5% and 20% a month.
- **(c) Everything bad at once:**
  - 75% of spare money gone before the due date;
  - other bills carry over with a $75 fee;
  - 1% limit cuts a month;
  - quitting at twice the DMP rate, with k = 1;
  - 50% overstating.

**Result: the ranking held in all 76 combinations.** Checked on median total cost, the share debt-free at 10 years and late marks.
- **Spare money changes the size of the gains, not their order.** Plan + debit vs no app, median cost:
  - 5% spare: −54 to −55% in Calm and Middle, −52 to −54% in Rough and Stress;
  - 25% spare: −65%.
- **The monthly question matters most when spare money is small and lives are rough.**
  - 5% spare: the share debt-free rises from 76% to 85% in Stress, and cost falls a further 12%.
  - 25% spare: nearly no gain.
- **Everything bad at once:** the app still wins in every world, but by much less.
  - Median cost −12 to −17%; debt-free +3 to +4 points; late marks −1 to −1.3.
  - Doubled quitting dominates this.
- **Assumptions that move costs a lot but never the ranking:**
  - Utilization: tight limits at 30% mean higher no-app costs.
  - Everyday card use: more card use means higher costs for everyone.

**Forecast check (calibrated "by" date; target: about 10% finish later)**

| Setting | Month 0 | Month 3 | Month 6 | Month 12 | Month 24 |
|---|---|---|---|---|---|
| Middle, 5% spare | 4% | 12% | 13% | 7% | 5% |
| Middle, 25% spare | 10% | 3% | 6% | 10% | 4% |
| Rough, 5% spare | 5% | 6% | 5% | 6% | 2% |
| Rough, 25% spare | **15%** | 4% | 6% | 10% | 13% (n = 67) |
| Calm, 25% spare | 13% | 5% | 4% | 5% | 5% |
| Stress, never seen (10% spare) | 9% | 5% | 4% | 7% | 9% |

**Holds at 2–13% in nearly every cell.** The exception is **month 0 for people with a lot of spare money (25%): 10–15% finish later.** Their debts are often cleared within weeks, so a one-month slip already counts as late. Stress, a world the forecaster had never seen, stays at 4–9%.

**Still not done**
- Full cross-combinations beyond "everything bad".
- Refitting card behaviour for Stress.
- Promo cards.
- An independent code review and hand-checked cases for layers 2–3. These are recommended next, since bugs that produce plausible numbers would not show up in the results.

Code: `sweep.py` → `sweep.json`; `l4_sweep.py` → `l4_sweep.json`; Stress = `swing` 1.5 in `layer1c.py`.

### 9.18 Code review, bug fixes and the test suite (17 Nov 2026)

**Independent review** (a separate agent, which saw only the code and the spec) **plus hand-worked checks found:**

| # | Bug | Direction of bias | Fixed |
|---|---|---|---|
| 1 | Interest recorded on statements paid in full (no grace period) | Against the app (its users pay in full more often); about 40% of the app's reported interest was phantom | Yes: no interest when paid in full unless a balance was carried into the cycle (trailing interest) |
| 2 | "Debit when cash allows" used the current month's actual income and bills | For the app (look-ahead) | Yes: decided from start-of-month cash, usual income and usual spending |
| 3 | Limit cuts drawn from the app's random stream | Noise, not bias | Yes: separate stream |
| 4 | Purchases on a card charged off that month vanished | For no-app (more charge-offs) | Yes: paid from cash or left unpaid |
| 5 | Penalty APR started in the month of the 2nd miss; minimums ignored the penalty rate | Harsh on late payers | Yes |
| 6 | People unfinished at the end of the run were scored as if they finished at month 133 | Forecast error at month 24 | Yes: excluded from error measures |
| 7 | Prior built only from people with 6 or more months in debt | Possibly mis-sized early ranges | Not fixed (calibration covers it) |
| 8 | Paydown and new charges a month out of step in the gap measure | Cosmetic | Yes |

**Layer 2 after the fixes:** card-data matches unchanged (revolving 46–49%, accounts late 1.66–1.68% in Calm and Middle, debt ages on target); late by balance improved to 4.9–5.4%. No refit needed. All layer 3 and 4 studies are being re-run (old results kept in `prefix_results/`).

**Test suite:** `scratchpad/cc/tests/`, 165 tests, about 45 seconds. Run it with `run_tests.sh`. **It must pass before any study is run and after every code change.** The simulation code is loaded unmodified; a test hook is added in memory.
- **Hand-worked cases:**
  - revolving balances and interest timing;
  - the minimum formula and its floor;
  - fees $30 then $41, penalty from the month after the 2nd miss, charge-off at 6;
  - no interest for full payers, and trailing interest once for a revolver who pays off;
  - the app plan's closed-form payoff month;
  - highest rate first;
  - the short-month rule (late card first);
  - limits on new charges;
  - late cards blocked;
  - charges at charge-off not vanishing.
- **Invariants:** for all 4 worlds × 7 strategies, with and without the harsh settings:
  - finite and non-negative money;
  - payments never above what's owed;
  - identical lives across strategies (income, and households the app never touches);
  - no look-ahead (changing month-60 income leaves months before 60 unchanged);
  - zero interest in clean full-pay months.
- **Calibration guards:** the layer 2 baseline still matches card data, quitting matches the DMP pattern, and the app beats no app in Middle.
- **Layer 1:** shapes, determinism, non-negative balances, set-aside cap, paydays, the calendar, refunds only Feb–Apr, the December extra, and world volatility order.
- **Layer 4:**
  - projection closed form and the "never finishes" case;
  - the observed-paydown identity;
  - the prior recovering a known synthetic population;
  - posterior limits;
  - calibration of a well-specified case;
  - separate seeds.

**Two known issues in layer 1, found by the tests** (marked as expected failures until fixed)
1. **Look-ahead in how a household's regular spending is set.** It's solved from that household's realised 10-year path, so a household that will later lose its job spends less from day one.
2. **The spending solver doesn't fully converge.** Real spare money is 84–88% of the labelled s (with 2 iterations; 95% with 10).

Both affect every strategy equally, but they make shortfalls milder than they should be.
- **Proposed fix:** set regular spending from each household's *expected* income and bills (from an independent draw of the same household), not its realised path.
- This needs layer 2 refitted and layers 3–4 re-run.

### 9.19 Leakage review and fixes (17 Nov 2026)

**A second independent review checked for look-ahead and leakage** in person behaviour, app decisions, the forecaster, fitted values and evaluation.

| # | Finding | Fixed |
|---|---|---|
| 1 | All fits and results on disk predated the latest code | Re-running everything. Every result now carries a fingerprint (stamp) of the code and fit files that produced it; a test fails if any result is stale |
| 2 | The app's amount used end-of-month cash (which already included this month's income and bills) | The plan is set from start-of-month cash + usual income − usual spending; on the day, payment is limited by actual cash |
| 3 | "Debit when comfortable" used the person's hidden revolving mode | Uses the app's own planned payment |
| 4 | The stated amount equals exact spare money | Person behaviour (allowed); understatement (−30%) added to the forecast checks |
| 5 | Random-stream seeds shared between purposes | Every generator is now seeded [seed, purpose] |
| 6 | Charge-off counted as card-free or debt-free | Never counted; forecaster library sequences stop at a charge-off |
| 7 | Library, calibration and test from the same generator | Partly covered by the never-seen world, Stress and the sweeps; a mismatch test is still to add |
| 8 | Censored truths (not card-free within the run) labelled with an invented date | Scored as "later than the run's end"; their PIT is drawn above F(T − t) |
| 9 | The example chart labelled the 90th percentile "8 in 10" | To fix when the chart is redrawn |

**Also fixed before this review:** layer 1 regular spending R had been solved from each household's realised future. It's now the expected budget: R = mean over 4 alternative futures of (income − bills − lumpy purchases) − s·Y, with no solver and no look-ahead (a first attempt that solved R per alternative path was not identifiable and left households with 2.4 months of idle cash). R/Y is 0.80–0.95. Real spare money as a share of the plan: Calm 0.82–0.90, Middle 0.76–0.82, Rough 0.43–0.50; shocks only take away.

**New leakage tests:**
- the app's plan is blind to the same month's shocks;
- the debit decision is blind to them;
- a static check that the app code never reads hidden traits or actual-month life arrays;
- named seed streams;
- disjoint library, calibration and test populations;
- the forecast uses only past check-ins (future scrambled → identical forecast);
- a charge-off is never card-free;
- censored scoring;
- staleness.

**Suite: 181 tests.** Run order: refit layer 2 → tests (except staleness) → all layer 3/4 studies → full suite including staleness.

### 9.20 What the fixes invalidate (17 Nov 2026)

Fixes only travel downstream: E0 → layer 1 → layer 2 → layers 3 and 4.

- **E0 stands.** It's separate code with no everyday card spending (so no grace-period case) and only steady cases with no misses (so penalty timing doesn't apply).
  - **Requirement for the production engine:** no interest when the previous statement was paid in full (grace period). Trailing interest is due only when a carried balance is cleared. The penalty APR applies from the cycle after the 2nd consecutive miss, and minimums use the rate in force.
- **Layer 1 stands.** Its checks are about income, which the fixes didn't change. Re-confirmed with the new random streams (20,000 households):
  - Calm: SIPP mean CV 0.26, 55% with a dip year, 21% with 5+ swing months, lower-income CV 0.33.
  - Middle: 11.1% dip months, 21.9% spike months, CV 0.28.
  - Rough: Diaries below-poverty CV 0.41, 3.3 spikes and 3.4 dips a year.

  All identical to 9.2.
- **Layers 2–4 are being redone:** layer 2 refit, then all layer 3 and 4 studies.

### 9.21 Common-sense behaviours added to layer 2 (17 Nov 2026)

Behaviours real cardholders show that the model lacked. Each has a source or is a stated assumption with a stress range, and each has a test (tests/test_behaviours.py).

| # | Behaviour | Value | Source |
|---|---|---|---|
| 31 | Everyday card use is a share of **all** spending (bills included), lower for people who carry a balance | full payers 0.50, revolvers 0.12, person spread lognormal σ 0.5 | Atlanta Fed payment diary: ~21% of payment value on credit cards overall; revolvers < 20%, full payers about half |
| 32 | A favourite card gets most of the spending; overflow goes to the next card with room | weights 0.5 / 0.3 / 0.2 / 0.1 / … | PYMNTS 2025: $2,000 / $1,200 / $900 on 1st/2nd/3rd card |
| 33 | Unused room gets used (revolvers) | 1.1% of unused limit a month | Gross & Souleles: ~13% of new room becomes debt within a year |
| 34 | New cards open; fewer approvals after a late payment | apply 2.2%/month, approve 80% (40% after a late) | SHED 2025 (23%/yr apply); SCE rejection 13–22%; post-late rate assumed |
| 35 | The share paid varies month to month around the person's own | Beta around fr, concentration 10 | Assumed |
| 36 | Big purchases go on the favourite card they fit on | – | Follows from 32 |
| Stress | Streaky app use (good and bad runs), partial following, extra spending after paying a card off, consolidation into a 36-month loan with relapse | off in the main runs; on in stress runs | Relapse checked against TransUnion: utilisation 59% → 14% → 42% at 18 months |

**Checks against data not used in fitting:**
- card share of spending overall 0.22 (Fed 0.21);
- value-weighted: revolvers 0.12 (target < 0.20), full payers 0.28 (target about 0.5). **Gap:** full payers fall short because limits and big bills spill into cash; raising limits for debt-free households pushed the overall share to 0.26–0.30, so the overall figure was kept as the primary check;
- open cards grow from 2.5 to about 4 over the run (Experian average about 3.9); card closures are not modelled.

**Suite: 188 tests**, all passing before the refit. Then: refit layer 2 → tests → all layer 3 and 4 studies → full suite including staleness.

### 9.22 Late payments, money that vanished, and one-run plan (17 Nov 2026)

**What broke after 9.21, and when.** The refit traded "carry a balance" down to 0.40 to hold late payments at the target. Re-running the old and new code stage by stage (same households, same seed) showed the late rate jumped at the honest-budget fix (0.0166 → 0.0231), and the new behaviours added a little (0.0253, mostly from the month-to-month payment swing). Late months were small gaps (median 2% of income) in months with income below half of usual. The old rule covered a *fraction* of the gap, which can never save someone with one card.

**#37 Finding the money (replaces min_priority).** When cash is short of the card minimums, the person finds the whole gap with chance q (bills slide, family, selling, a small loan; SHED 2025), otherwise misses. Fitted q: Calm 0.67, Middle 0.68. Independent check (not fitted): accounts late again the next month, 0.16 against FICO UK 0.155 (the old rule gave 0.23). Payment-share swing concentration set to 20 (10 kept as stress).

**Refit with #37 (before the changes below):**

| | Target | Calm | Middle | Rough |
|---|---|---|---|---|
| Fit error | – | 0.0037 | 0.0017 | 0.029 |
| Carry a balance | 0.47 | 0.45 | 0.46 | 0.47 |
| Late (accounts) | 0.0166 | 0.0162 | 0.0163 | 0.0163 |
| Late again (not fitted) | 0.155 | 0.17 | 0.16 | 0.08 |

Rough only fits at extreme settings (every full payer starts revolving each month, revolvers never stop). It stays a stress world, not a fitted one.

**Where layer 3 changed, stage by stage (Middle, plan strategy, 20,000 households):**

| Stage | Typical cost | Average cost | Card-free by end | Late marks |
|---|---|---|---|---|
| A Before (15–16 Nov) | $3,574 | $8,012 | 0.85 | 5.5 |
| B + honest budget | $3,857 | $8,394 | 0.81 | 7.7 |
| C + layer 2 leakage-review fixes (grace period, charge-off ≠ card-free, penalty-rate minimums, app uses start-of-month cash) | $1,364 | $5,372 | 0.70 | 7.8 |
| D + new behaviours (9.21) | $1,426 | $6,537 | 0.68 | 13.5 |
| E + finding the whole gap (#37) | $1,250 | $12,755 | 0.74 | 9.1 |
| F + refit | $1,117 | $11,876 | 0.76 | 8.1 |

The jump in average cost at E: in D, 16% of households were charged off, and a charge-off stopped the cost clock. In E they keep paying interest. The cost measure hid this.

**#38 Still owed at the end.** Cost (interest + fees) is now reported with what is still owed at the end: carried card balances + charged-off balances not yet collected + bills behind.

**Forecast scoring check.** Households never card-free in the run are counted (late when the "by" date falls inside the run). Among finishers, 6–9% are late (target ≤ 10%). But of people still in debt at month 3, 39–63% get a "by" date beyond 10 years: honest, not useful. A UI question.

**Money that disappeared (audit of every place an amount is dropped):**

| # | What vanished | Fix | Source |
|---|---|---|---|
| 41 | Bills unpaid in a short month (about 20% of a year's income per household over 10 years) | Owed next month with a $35 fee (was a stress test only; now always) | – |
| 41 | Money found to pay a card minimum | 70% owed next month, 30% not (tested 50–100%) | Fed SHED 2025, $400 question: family 10%, bank loan 3%, payday/overdraft 2% (owed) vs sell something 7% |
| 42 | Charged-off debt: never paid again | 30% of the balance paid to collectors over 24 months, as a bill (tested 15–50%) | Capital One Q2 2022: recoveries 33% of gross card charge-offs |
| 43 | Credit damage lasted 12 months | New-card approval 15% for 7 years after a charge-off (odds assumed) | Charge-offs stay on credit reports 7 years |
| 44 | Limits never rose (only cuts) | 1.2% of cards in good standing a month get +25% (size assumed, tested 10–50%) | FRED RCCCBPCTCLINC: 3.2–4.0% of large-bank accounts a quarter |
| – | Wanted purchases while another waits are dropped | Kept (plausible postponement) | – |
| – | Layer 1 unpaid bills | Kept: layer 1's month loop only feeds layer 1's own checks, not layer 2 | – |

**Other changes:** #39 idle cards close (zero balance, not past due, never the last card; 1.2%/month, set so open cards stay level at about 2.6). #40 new app strategy: warn before spending into card room while in debt; assumed effect 50% (tested 25–75%). At debit with today's fit it cut average cost $10.5k → $8.5k: the first strategy that reaches the stuck tail. Full-payer card share gap (0.28 vs 0.5) kept as documented: it trades against the overall share, which matches the Fed.

**Checks against data not used in fitting:** revolving spells average 11 months, 13% last 2+ years (CFPB Data Point 2019: 10 months, 15%). Consolidation relapse: utilisation 79% → 20% → 49% at 18 months (TransUnion 59% → 14% → 42%; same rebound).

**Run plan.** All changes are made and tested on small samples first; then one refit and one full chain, run on an 8-core PC (`run_pc.sh`: refit → gate tests → layer 3 + 4, five jobs at once → sweep → scoring → full tests incl. staleness; about 2–2.5 hours).

**Final refit (PC run, 17–18 Nov; tag `results-18nov`).** Calm err 0.0002, Middle 0.018 (every target within 10%), Rough 0.21 (extreme settings again; stress world). Late again (not fitted) 0.13–0.14 vs 0.155. Months with a bill not paid in full 9% (Fed SHED 2025: 16% of adults): bills behind are not overstated.

**Answer 1: the app helps in every situation tested.** 76 sweep settings × 4 strategies, plus stress runs: no strategy is ever worse than no app on typical cost, average cost, owed at the end or card-free share. Smallest benefit: "everything bad", 4–8% lower average cost.

| Middle, base | Typical cost | Average cost | Owed at end (avg) | Card-free by end |
|---|---|---|---|---|
| No app | $3,994 | $22,172 | $13,556 | 52% |
| Plan | $1,406 | $17,507 | $11,564 | 75% |
| Debit + ask | $1,304 | $17,112 | $11,398 | 76% |
| Debit + ask + room warning (50%) | $1,253 | $14,154 | $9,054 | 77% |

The room warning is best wherever room spending exists (ties in the 8 fixed-card-share settings, where none happens). Warning effect 25% / 75%: $15,670 / $12,602. Stress (Middle, average cost, debit + ask + warning vs no app): streaky use $15,646 vs $22,172; partial following $14,614; spending after payoff $14,460; bigger payment swings $14,208; consolidation at 2 years $12,252 vs $19,732.

**Answer 2: the date is honest after the first check-ins.** Share finishing after "card-free by" (target ≤ 10%), months 0 / 3 / 6 / 12 / 24: Calm 6/10/8/5/5%, Middle 6/8/9/5/4%, Rough 11/8/7/3/4%, Rough unseen by calibration 13/9/6/4/3%. Person overstating by 50%: 12–15% at month 0, then ≤ 10%. Without learning from check-ins: 16–28% late. Range width ("on pace" to "by"): Middle 10–26 months, Rough 6–7 years.

**For the UI:** (1) the first date is provisional until a few check-ins; (2) say plainly when the honest range is very wide, instead of showing a date years out as precise; (3) the room warning is the strongest single feature after the plan itself.

**Run notes:** the PC run took 9.5 hours (estimate was 2–2.5; five parallel jobs ran 2–3× slower each than one job alone). A bug in the stress script dropped the streaky/partial settings; fixed and rerun. History is now in git: `checkpoint-fits`, `model-frozen`, `results-18nov`.

### 9.23 Hand-off to UI design: what holds, what drifted, how to resume (18 Nov 2026)

**Simulation work is closed for the UI phase.** Both questions are answered on the final model (9.22). The only study not done is promo cards (D2), which only affects the promo screens; run it before designing those.

**Card checks on the final model (Calm / Middle, 8,000 households, fresh seed) vs real, and vs the 15 Nov model:**

| Check | Real | Final | 15 Nov | Status |
|---|---|---|---|---|
| Revolving *(fitted)* | 0.45–0.47 | 0.46 / 0.42–0.44 | 0.46–0.49 | Middle at the 10% edge |
| Minimum only *(fitted)* | 0.10 | 0.10 / 0.11 | 0.10–0.11 | ✓ |
| Accounts 30+ late *(fitted)* | 0.0166 | 0.017 / 0.017 | 0.017 | ✓ |
| Debt ≥ 1 / ≥ 5 years *(fitted)* | 0.61 / 0.21 | 0.59–0.60 / 0.20 | 0.60–0.62 / 0.20–0.22 | ✓ |
| Lacking buffer, dip and spike *(fitted)* | 0.65 | 0.65 / 0.60 | 0.65 | ✓ |
| Debt ≥ 3 years | 0.31 | 0.31 / 0.32 | 0.32–0.34 | ✓ |
| Late again next month | 0.155 | 0.13 / 0.13 | – | ✓ close |
| Revolving spells: mean / 2+ years | 10 mo / 15% | 11 mo / 13% | – | ✓ |
| Relapse after consolidation (18 mo) | 14% → 42% | 20% → 49% | – | ✓ same rebound |
| Dip and spike in the same month | 1 in 5.5 yrs | 1 in 6.3 | 1 in 5.2–5.6 | ✓ |
| Lacking buffer: dip / spike | 0.48 / 0.46 | 0.35 / 0.23–0.28 | 0.15–0.19 / 0.04–0.08 | Gap, much smaller than before |
| $400 from cash (loose) | 0.63 | 0.78–0.80 | 0.87–0.88 | Gap, smaller |
| **Accounts paid in full** | 0.369 | **0.50–0.53** | 0.43–0.46 | **Drifted up** |
| **Balances 30+ late** | 0.033 | **0.080–0.084** | 0.049–0.054 | **Drifted up: late cards carry ~5× the average balance (real ~2×)** |
| Spending spike months | 0.25 | 0.15 | 0.15 | Known gap |
| Full payers' card share of spending | ~0.5 | 0.28 | – | Known gap |
| Bill not paid in full in a month | 16% of adults | 9% of household-months | – | Model may understate bills behind |

**What the drifts mean.** Too many full payers and too-large late balances make the *size* of costs (especially for people who fall behind) less exact. They don't change the answers: the ranking and the forecast's honesty held in every setting, including the stress runs. Rough is a stress world (fit error 0.21, extreme settings), not a calibrated one.

**Assumptions without data (each tested over a range; candidates for real-world measurement):** room-warning effect 50% (25–75%); collections 30% of charged-off balances over 24 months; new-card approval 15% for 7 years after a charge-off; limit increase size +25%; idle-card closure 1.2%/month; payment-share swing concentration 20; 70% of found money owed.

**Open items for a future simulation round (not needed for UI):**
1. Promo-card study (D2).
2. Late balances too large (5× vs 2×) and full payers too many (0.50 vs 0.37): likely one missing behaviour (issuers' hardship plans or earlier limit cuts on late cards; people paying in full less often than the model's mode switch implies).
3. Rough fit (extreme settings) — or accept it as a stress world permanently.
4. Spending spikes (0.15 vs 0.25) and buffer gaps.
5. Example chart label ("8 in 10" → "9 in 10").
6. Progress output in every script; measure job times on the target machine before estimating (the 8-core run took 9.5 h, not 2–2.5 h; Rough's refit alone 1.5 h).

**How to resume.** The code, tests, results and history are in the git repository (`cc/`), tags:
- `checkpoint-fits`: before bills come back (all targets fit; bills vanish);
- `model-frozen`: the model of 9.22;
- `results-18nov`: the PC run's results plus the stress fix.

Run order after any model change: `bash run_pc.sh 5` (refit → gate tests → layers 3/4 → sweep → layer 4 scoring → full tests including staleness). Every result carries a fingerprint of the code that made it, and the staleness test fails if any result is older than the code. Rule agreed 17 Nov: change and check on small samples first, freeze, then one run; a refit is accepted if every target is within 10%, otherwise revert and keep the change as a stress test.

**Needed by the production engine (from the study):** the grace-period and penalty rules in 9.20; the forecaster C with the fitted prior (9.15) and the calibrated one-sided levels in `l4c_onesided_levels.json` (recalibrate if the population changes); the forecast decision in 9.16; UI notes in 9.22.

### 9.24 Prototype drift: the order search restored (28 Nov 2026)

**What drifted.** Decision 5 says the engine always searches for the cheapest order. Layer 3 (9.8) used highest rate first as a shortcut to save run time (a median 8¢ difference), and the prototype (18 Nov) copied that shortcut into `planFor` instead of following decision 5. Nobody decided to drop the search; it was carried over from the study code.

**Restored in the prototype (card-free v18):**
- **Up to 8 cards:** every order is simulated (8! = 40,320, about 0.15 s) and the one with the least interest is kept; equal interest goes to the earlier finish.
- **Above 8:** a swap search starting from highest rate first: swap neighbouring cards, keep any swap that lowers interest, repeat until none helps.
- The simulation: interest at APR ÷ 12, every card's current minimum, the rest down the order, until all are cleared (600-month cap). It runs on the balances at the start of the month, so the order doesn't change mid-month as payments come in. Results are cached.
- The same order drives the monthly split, the Cards list's payoff order and the "next card" after one is paid off.

**Check:** 300 random cases (2–6 cards, rates 0–30%, amounts 1.1–2.6× the minimums): the search matched or beat highest rate first in every case; the orders tried were exactly n! (+1 for the starting order).

**Rule going forward:** a shortcut taken inside a study doesn't change a product decision. When code moves from the study to the product, check it against section 8.

