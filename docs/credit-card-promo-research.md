# Credit card payoff: promotional balances (research, 3 Dec 2026)

Promo cards were left out of the card-free study on purpose (simulation plan, decision 8 and 9.23: "the only study not done is promo cards (D2)"). This doc collects what the earlier work already found, adds fresh research on how promos actually work, and sets out what adding them means for the engine, the study and the app.

## 1. What a promotional balance is

A promotional balance is part of a card's balance that is charged a lower rate (almost always 0%) for a set period. Two things make it different from an ordinary card:
- **It has a date.** The rate changes on a known day, and for one kind the cost changes all at once.
- **It shares a card with other balances.** One card can carry a promo balance, an ordinary purchase balance, a cash advance and several promo purchases at once, each at its own rate. The issuer, not the person, decides which one a payment reduces.

**How common:** at the end of 2024, $352B (52.8%) of general-purpose card balances in the Fed's Y-14 data were in an introductory promotion. Over 99% of offers in 2023–24 were 0% for 6 to 21 months. 79% of accounts whose promotion expired in 2024 still had a balance afterwards, and 45% revolved the month after. ([CFPB 2025 market report](https://files.consumerfinance.gov/f/documents/cfpb_consumer-credit-card-market-report_2025-12.pdf), pp. 50–58)

## 2. The types

| Type | Where you find it | During the promo | At the end, if a balance is left | Example wording |
|---|---|---|---|---|
| **0% intro APR on purchases** (waived interest) | General-purpose cards, new accounts | No interest on purchases | The card's regular rate applies to what's left, **from the end date only**. Nothing retroactive | "0% intro APR on purchases for 15 months" |
| **0% balance transfer** (waived interest) | General-purpose cards | No interest on the transferred amount. A fee is added when the transfer posts, usually the greater of $5 or 3% (some 2%, some 5% after a window). The transfer must post within a window (45 days to 4 months) | Regular rate from the end date | "0% intro APR on balance transfers for 18 months, 3% fee" |
| **Deferred interest** ("no interest if paid in full") | Store cards (only usable at one retailer, e.g. Amazon Store Card, Lowe's) and medical cards (CareCredit, for health, dental and vet costs), mostly issued by Synchrony. Only the item financed at checkout gets the promo | Interest is **counted from the purchase date** but not charged | **All the interest counted since the purchase is added in one lump**, even if only $1 is left | "No interest if paid in full within 12 months" |
| **Reduced-rate promo** | Existing cardholders (transfer and cheque offers) | A low rate, e.g. 2.99% | Regular rate going forward | "1.99% on balance transfers for 12 months" |
| **Reduced APR with fixed payments** | Store and medical cards (CareCredit: 24–60 months, purchases of $1,000+) | A lower rate charged from the purchase date, with a fixed monthly payment set as a share of the purchase (e.g. 3.6605% a month for 36 months) | Paid off by the schedule; no lump | "Reduced APR, 36 fixed monthly payments" |
| **Pay-over-time plans** (a feature of a normal card, not a card) | Amex Plan It, My Chase Plan, Citi Flex Pay | You pick a past purchase in the card's app and turn it into 3–18 fixed monthly payments with a fixed monthly fee instead of interest. It becomes a separate "plan balance" on the same card, and its monthly payment is added to the card's minimum | Ends when the instalments end | "Split this $600 purchase into 6 payments, $5 fee a month" |

Sources: [CFPB: understanding promotional financing](https://www.consumerfinance.gov/about-us/blog/how-understand-special-promotional-financing-offers-credit-cards/); [Experian: balance transfer cards](https://www.experian.com/blogs/ask-experian/best-balance-transfer-credit-cards/); [Experian: what happens when 0% ends](https://www.experian.com/blogs/ask-experian/what-happens-when-your-0-introductory-apr-ends/); [Synchrony: deferred interest](https://www.synchrony.com/deferred-interest); [Experian: pay-over-time plans](https://www.experian.com/blogs/ask-experian/how-do-pay-over-time-plans-work/).

**The one distinction that matters most for planning:** a waived 0% promo has a **soft** end (a rate change), a deferred-interest promo has a **cliff** (a lump). CFPB's own example, a $400 TV paid at $25 a month with $100 left at the end: zero-interest owes $100 afterwards; deferred interest owes $165.

## 3. Quirks (each one changes the maths or the advice)

| # | Quirk | Rule and source | What it means for the plan |
|---|---|---|---|
| 1 | **The issuer decides where a payment goes on a card** | Anything above the minimum must go to the highest-rate balance first (Reg Z [1026.53(a)](https://www.consumerfinance.gov/rules-policy/regulations/1026/53)). Where the minimum goes is up to the issuer (usually the lowest rate) | On a card with a 0% promo and a 24% purchase balance, extra money goes to the 24% balance first. The app **can't** aim extra at the promo balance by default. The engine has to model payments per card and apply the issuer's allocation inside the card |
| 2 | **Deferred interest gets the payments in the last two cycles** | In the two billing cycles before a deferred-interest promo expires, excess goes to that balance first ([1026.53(b)(1)(i)](https://www.consumerfinance.gov/rules-policy/regulations/1026/53)) | Money for a deferred promo on a mixed card only lands on it in the last 2 months, unless the person asks |
| 3 | **The person can ask the issuer to direct a payment** | Issuers *may* apply excess as the consumer requests ([1026.53(b)(1)(ii)](https://www.consumerfinance.gov/rules-policy/regulations/1026/53)); CFPB and Synchrony both tell people to call and ask | A possible action: "Ask Synchrony to put this $300 on the sofa promo." Optional for the issuer, so the plan can't depend on it |
| 4 | **Minimums don't clear a deferred promo** | "Minimum payments are NOT guaranteed to pay the promotional balance within the promotional period" (Synchrony). Their example: $1,200 at 26.99% for 6 months, minimums only → $982 left plus $152 of interest at the end | The plan must schedule more than the minimum on deferred balances |
| 5 | **Several promos on one card, each with its own date** | Store-card statements list each promo purchase with its own amount, balance and expiry (Synchrony's Promotional Purchase Summary) | A card can have more than one deadline; "a card" is not the right unit for a promo |
| 6 | **Carrying a promo balance switches off the interest-free period on ordinary purchases** | A purchase is interest-free only if the whole statement balance is paid by the due date (the grace period). A promo balance is part of the statement balance, so while it's carried, ordinary purchases on that card are charged interest from the day they're made: "you will have to pay interest on new purchases from the date you make them" ([CFPB](https://www.consumerfinance.gov/about-us/blog/you-could-still-end-up-paying-interest-on-a-zero-percent-interest-credit-card-offer/)). Some issuers carve out plan balances (Chase's "Interest Saving Balance") | The strongest case for the debit rule and the room warning: spending on a 0% transfer card isn't 0% |
| 7 | **Being 60 days late on the card's minimum can end the promo** | At any time during the promo, an issuer may raise the rate when a minimum payment isn't received within 60 days of its due date (about two missed payments in a row) ([1026.55(b)(4)](https://www.consumerfinance.gov/rules-policy/regulations/1026/55/)); a penalty APR "will probably" end a 0% rate ([NerdWallet](https://www.nerdwallet.com/credit-cards/learn/penalty-apr-what-it-is-how-to-avoid-it)). CFPB: minimums "usually must also be made on time to keep the promotion" | In short months, a promo card's minimum is worth more than its size suggests. The shortfall rule (late cards first) needs the cost of losing a promo |
| 8 | **A promo lasts at least 6 months and can't be cut short** | Temporary rates must run 6 months or longer and be disclosed ([1026.55(b)(1)](https://www.consumerfinance.gov/rules-policy/regulations/1026/55/)) | The end date is known and fixed from the start; it's on the statement |
| 9 | **The fee is paid up front** | Balance transfer fees were the largest "other" fee category in 2024, $2.1B (CFPB 2025 report, p. 66) | A transfer adds 3–5% to the debt on day one. Worth it only if the interest saved before the end is larger |
| 10 | **Promos go with bigger, longer debts** | Balances on promo cards were 4× higher at 3 months and still 69% higher at 36 months than on cards without promos (CFPB 2025, p. 57). Private-label payment rate 12% vs 37% general purpose; CFPB suggests deferred interest encourages paying less than the balance (p. 69) | Expect more re-borrowing and lower payments on promo cards in the world model |
| 11 | **Who gets caught by deferred interest** | About 75% of people using deferred-interest promos paid in time. Superprime ~90%; prime ~70%; deep subprime under 60% (over 40% charged). (CFPB 2015 report, cited in [NCLC, *Deceptive Bargain*](https://www.nclc.org/images/pdf/pr-reports/report-deferred-interest.pdf)) | Calibration targets for the world model, by credit tier |

## 4. What the earlier work already found

| When | Experiment | Result |
|---|---|---|
| 15 Nov | **Experiment C** (`cc/promo.py`), 400 random cases, deferred promo + 2–4 cards, every order searched for each rule. Re-run 3 Dec | Steady months: **"as late as possible"** (pay each month only what can't fit in the months left) costs on average **$5 more than the best plan**; a 30% safety margin $16; the promo as a 0% card in the order $36; an equal share each month $47; **promo first $84**. With one bad month: $8 / $13 / $32 / $38 / $72. **27% of cases couldn't clear the deadline with any rule** (36% with one bad month) |
| 15 Nov | **Monte Carlo, first pass** (typical volatility) | Aiming to finish **1 month early missed the deadline 36%** of the time; **3 months early had about the lowest expected cost (14% missed)**; promo first missed 9% |
| 15 Nov | **Decision in the engine spec** | A deferred promo is a **deadline, not a place in the order**: each month, pay what can't fit in the months left before a target month set before the deadline. Warn at setup and at any check-in if the deadline can't be met |
| 15–18 Nov | Simulation plan Q3 / D2 | Rules to compare: (a) as late as possible with a margin of k months; (b) chance-constrained (keep the chance of missing below α, α = 1–20%). **Never run in the layered world** |

**What those experiments left out** (from the quirks above): the promo was a stand-alone balance, not one balance on a card with others (quirks 1–3); only deferred promos, no waived 0% or transfers; no fee; no loss of the promo when late (7); no new purchases on the promo card (6); one promo per person (5); and the old, calmer world.

## 5. What adding promos means

### 5.1 The engine
1. **A card holds balances.** Each balance has an amount, a rate, and optionally a promo: type (waived or deferred), end date, and for deferred the interest counted so far (it's on the statement). The ordinary balance is the rest of the statement balance.
2. **Payments are per card, applied the issuer's way.** Minimum: the issuer's choice (usually the lowest rate; planned conservatively, see 7.4), excess to the highest rate, and for a deferred promo the last two cycles go to it first. Asking the issuer to direct a payment is a separate, optional action.
3. **Rates change on dates.** A waived promo is just a rate that switches from 0% to the regular rate on its end date. The order search already simulates month by month, so it handles this with no new logic: it will naturally leave a 0% balance until it is about to switch.
4. **A deferred promo is a constraint, not a cost to minimise around.** The plan must clear it by a target month before the deadline (margin to be decided by the study). If it can't, the plan says so at once, and the cost of missing (the lump) is included in every comparison.
5. **Late by 60 days can switch the promo off.** The shortfall rule needs this cost, so a promo card's minimum is protected ahead of a plain card of the same size.
6. **The forecast gets a second promise.** As well as "Card-free by", each deferred promo gets "Cleared by [deadline]", with the chance of missing it from the same futures.

### 5.2 The study (D2 / Q3, in the layered world)
- **World:** give layer 2 households promos at realistic rates (52.8% of general-purpose balances in an intro period; 6–21 months; deferred promos on store cards), with fees, the issuer's allocation, grace-period loss and 60-day revocation. Calibrate deferred-interest outcomes to CFPB's ~75% paid in time, by tier (fitted or checked, to be decided).
- **Rules to compare for deferred promos:** as late as possible with a margin of 0–4 months; chance-constrained using forecaster C (α = 1–20%); equal share; promo first. Plus: planning around the issuer's allocation vs assuming the person can direct payments.
- **Waived promos:** confirm the order search with time-varying rates is enough, against treating the promo as a 0% card forever.
- **Score:** total cost including any lump, chance of missing a deadline, late marks; in all worlds and the stress setting, as before.

### 5.3 The app
- Setup and card editor: "Has a promotional balance" → amount, type in plain words ("No interest if paid in full by…" vs "0% until…"), end date. Several per card for store cards.
- Plan and card screens: a deadline line for deferred promos ("Clear $840 by Jun 2027 to avoid $310 in back interest"), and the monthly amount needed.
- Up next: in the month the plan needs extra on a mixed card, the payment card says how much and, if needed, to ask the issuer to apply it to the promo.
- Warnings: spending on a promo card; a minimum at risk on a promo card; a deadline that can't be met (offer the fixes as today: pay more, or accept the back interest).
- Unchanged: balance transfers are new credit. The app still doesn't suggest them (one neutral line at most); it only plans around ones the person already has.

## 7. The rules, explicitly (the engine's state and monthly step)

Written so the engine can compute the next state of any card, however many balances it carries. **Law** = Regulation Z, the same for every issuer. **Issuer** = varies by card; read from the card agreement, the statement or Plaid, or assumed and tested over a range.

### 7.1 The state of a card
| Field | Meaning | Where it comes from |
|---|---|---|
| Balances (segments) | A list. Each has: kind (purchases, cash advance, transfer, promo purchase, plan), amount, rate now, and if it's a promo: type (waived / deferred / reduced-with-fixed-payment / plan), end date, go-to rate, and for deferred the interest counted so far | Statement; Plaid gives each rate with "balance subject to APR" but no end dates |
| Grace | Whether ordinary purchases are currently interest-free | Paid the last statement balance in full by its due date (law: issuer may set conditions; most say "your entire balance") |
| Minimum due, due date | One minimum for the whole card | Statement or Plaid |
| Past due, months late in a row, on-time streak | For fees, the 60-day rule and the 6-month cure | Payment history |
| Penalty rate | If the card has one, and whether it's in force | Card agreement |

### 7.2 Each billing cycle, in order
1. **Payments arrive.** Each payment is split in two:
   - **The minimum part:** goes wherever the issuer chooses (*issuer*, comment 53-1). Usually the lowest-rate balance first.
   - **Everything above the minimum:** to the highest-rate balance first, then the next highest, and so on (*law*, 1026.53(a)). **Two exceptions:** in the last two billing cycles before a deferred promo ends, the excess goes to that deferred balance first (*law*, 1026.53(b)(1)(i)); and the issuer *may* follow the person's request to direct the excess to a deferred balance at any time (*law allows, issuer decides*).
   - No contradiction with the earlier example: there the $50 minimum went to the 0% balance (the issuer's choice) and the $400 above it went to the 24% balance (the law).
2. **New activity posts.** Swipes go to the purchase balance (or, on a 0%-purchase card during its intro period, to the promo purchase balance). Transfers go to the transfer balance, and the transfer fee is added on the day it posts. A store card's financed item goes to its own promo segment with its own end date.
3. **Interest is worked out per balance** on its average daily balance × its rate ÷ 365 × days:
   - **Ordinary purchases:** zero if grace is on (the previous statement was paid in full). If grace is off, interest from the day each purchase posts. By law the issuer can't charge interest for days in earlier cycles, nor on any part of a balance repaid within the grace period (1026.54(a)(1)).
   - **Cash advances:** always from the day taken; no grace.
   - **Waived promo:** at its promo rate (usually 0) until the end date.
   - **Deferred promo:** nothing is charged; the interest at the go-to rate is *added to the counter* instead.
   - **Reduced-rate promo:** at its reduced rate, from the purchase date.
   - **Plan balance:** no interest; the fixed monthly fee is charged instead.
4. **Promos that end this cycle:**
   - **Waived:** the remaining amount moves to its go-to rate from the end date. Nothing back-charged.
   - **Deferred:** if anything at all is left, the whole counter is added as interest, and the rest moves to the go-to rate. If it's fully paid, the counter is dropped.
   - **Plan:** ends when its last instalment is paid.
5. **Late payment check** (on the minimum due last cycle):
   - Less than the minimum by the due date: a late fee (*issuer*, capped by law), and the shortfall is carried as past due.
   - Minimum not received within **60 days of its due date**: the issuer may apply the penalty rate to existing balances, promos included, after 45 days' notice (*law*, 1026.55(b)(4)). Six on-time minimums in a row must bring the old rates back for those balances (*law*).
   - Six months unpaid: charged off.
6. **The statement closes.**
   - Grace for next cycle: on only if this statement's entire balance, promo balances included, is paid by its due date (*issuer*; the usual wording is "pay your entire balance by the due date each month"). Getting it back can take one or more paid-in-full cycles (*issuer*).
   - The minimum is set by the issuer's formula (*issuer*), typically the greater of a floor ($25–41) or 1% of the balance plus interest and fees, plus any plan instalments and any past due. **It's one number for the whole card and isn't designed to clear any balance**, including a promo before its deadline.
   - The due date is at least 21 days after the statement (*law*).

### 7.3 What the issuer decides (engine parameters)
| Parameter | Default in the engine | Test range |
|---|---|---|
| Where the minimum goes | Not to a deferred promo (the safe side for deadlines) | Lowest rate first / pro rata |
| Minimum formula | Greater of $25 or 1% + interest + fees (+ plans, past due) | 2–4% of balance |
| Promo balances needed for grace | Yes | No (carve-out) |
| Cycles to get grace back | 1 | 2 |
| Penalty rate | 29.99% if the card has one | None |
| Late fee | $30, then $41 | — |
| Honours a request to direct payments | No (not relied on) | Yes |

### 7.4 Where uncertainty is structural, not a forecast
Only the minimum's destination is unknown, and only until the first statement: the drop in each balance against the payment shows the issuer's rule, after which it's known. With Plaid, "balance subject to APR" shows the split every month.

## 6. Open decisions

1. **Scope for v1:** waived 0% (purchase and transfer) and deferred interest; reduced-rate promos come free (they're a dated rate); **pay-over-time plans later** (fixed fee, not interest, and their own schedule). *Recommended.*
2. **Several balances per card in the engine,** with the issuer's allocation. *Recommended:* without it the plan can promise to clear a deferred promo with money the issuer will send elsewhere.
3. **Asking the issuer to direct payments:** plan around the default allocation, and suggest asking only when the deadline depends on it. *Recommended.*
4. **Recording a balance transfer the person makes** (balance moves, fee added, new promo): allow it as an action, without suggesting transfers. *Recommended.*
5. **Run the D2 study in the layered world before designing the promo screens.** *Recommended*, since every earlier result left out the allocation and revocation quirks.

## Sources
- [CFPB, Consumer Credit Card Market Report, Dec 2025](https://files.consumerfinance.gov/f/documents/cfpb_consumer-credit-card-market-report_2025-12.pdf)
- [Regulation Z § 1026.53, allocation of payments](https://www.consumerfinance.gov/rules-policy/regulations/1026/53)
- [Regulation Z § 1026.55, limits on rate increases](https://www.consumerfinance.gov/rules-policy/regulations/1026/55/)
- [CFPB: understanding special promotional financing offers](https://www.consumerfinance.gov/about-us/blog/how-understand-special-promotional-financing-offers-credit-cards/)
- [CFPB: you could still pay interest on a 0% offer](https://www.consumerfinance.gov/about-us/blog/you-could-still-end-up-paying-interest-on-a-zero-percent-interest-credit-card-offer/)
- [CFPB: encouraging more transparent retail promotions (2017)](https://www.consumerfinance.gov/about-us/newsroom/consumer-financial-protection-bureau-encourages-retail-credit-card-companies-consider-more-transparent-promotions/)
- [NCLC, *Deceptive Bargain* (2015), citing CFPB 2015](https://www.nclc.org/images/pdf/pr-reports/report-deferred-interest.pdf)
- [Synchrony: deferred interest](https://www.synchrony.com/deferred-interest)
- [Experian: best balance transfer cards](https://www.experian.com/blogs/ask-experian/best-balance-transfer-credit-cards/)
- [Experian: when a 0% intro APR ends](https://www.experian.com/blogs/ask-experian/what-happens-when-your-0-introductory-apr-ends/)
- [Experian: pay-over-time plans](https://www.experian.com/blogs/ask-experian/how-do-pay-over-time-plans-work/)
- [NerdWallet: penalty APR](https://www.nerdwallet.com/credit-cards/learn/penalty-apr-what-it-is-how-to-avoid-it)
- [Regulation Z § 1026.53 commentary (minimum allocation, worked examples)](https://www.consumerfinance.gov/rules-policy/regulations/1026/interp-53/)
- [Regulation Z § 1026.54 (grace periods)](https://www.consumerfinance.gov/rules-policy/regulations/1026/54/) and [commentary](https://www.consumerfinance.gov/rules-policy/regulations/1026/interp-54/)
- [CFPB: what is a grace period](https://www.consumerfinance.gov/ask-cfpb/what-is-a-grace-period-en-47/)
- [Chase: Pay Over Time plans and the minimum](https://www.chase.com/personal/credit-cards/chasepayovertime/faqs/after-purchase); [Chase: Interest Saving Balance](https://www.chase.com/personal/credit-cards/education/basics/chase-interest-saving-balance)
- [CareCredit: promotional financing types](https://www.carecredit.com/well-u/financial-health/understanding-promotional-financing)
