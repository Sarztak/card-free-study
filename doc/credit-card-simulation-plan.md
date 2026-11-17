# Credit card payoff: simulation and forecasting plan

Status (15 Nov 2026):
- **E0 is done.**
- **The study is now built in four layers** (section 9), each checked against real figures before the next one is built.
- **Layer 1 (life, no cards) is specified and agreed.** It's being built next.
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

### 4.3 Forecaster C: learning the person's own pattern (postponed)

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

1. **Interval shown: 90%.** We'll revisit if a 95% interval adds only a week or two.
2. **Emergency savings: unknown, neither assumed nor asked.** In the world, the bank balance (layer 1) plays this role.
3. **Promo safety:** a sensitivity sweep over α, not a fixed 5%.
4. **Shock scale:** open until layer 4 (value of information).
5. **Highest rate first is an observation, not a rule.** The engine always searches.
6. **Shortfall:** search every set of minimums × every order (not largest-first).
7. **The world is separate from the app.** We don't simulate "money for cards" directly.
8. **Promo cards are left out** of the first runs.
9. **Layer 1 choices (15 Nov):**
   - keep annual bills and the December extra;
   - λ is tested at 0.1, 0.25 and 0.5;
   - money above the usual balance is **not** sent to the debt in layer 1. Where extra money goes is a layer 3 strategy question.
10. **Dropped:**
    - the income–spending correlation of 0.24. The balance rule creates co-movement on its own.
    - the Kuchler & Pagel calibration and the "optimism" variable.

## 9. Layered world (agreed 15 Nov 2026)

Each layer is built, checked against real figures and frozen before the next is built.

| Layer | What | Checked against | Status |
|---|---|---|---|
| 1 · Life | A household's income, spending and bank balance, with no cards | JPMorgan Chase Institute (volatility, dips, spikes, cash buffers); Fed SHED ($400) | **Specified (9.1); building** |
| 2 · Card behaviour without the app | What people with card debt do on their own: minimums, some extra, partial payments, misses | Philadelphia Fed (minimum-only payers, full payers, 30+ days past due 3.3%); Bankrate (60% carry debt more than a year) | Not started |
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
