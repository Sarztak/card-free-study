# Card defaults

The model (`model/`) works with whatever terms it's given. This file records which value to assume when the real one isn't known, and why. Each default also sits in the maker as an optional argument (`Card.Terms.make`), so the code and this file must agree.

**Rule for choosing a default:** when the person can't know a value and Plaid doesn't report it, assume the one that costs the person more. The app then never shows less interest than the card really charges.

## Level 0

| Term | Allowed values | Default | Why | Source |
|---|---|---|---|---|
| Limit | more than $0 | none: must be given | Plaid reports it for most cards | — |
| Rate (per year) | 0 % or more, no upper limit | none: must be given | There is no general federal cap; a bank follows the law of its home state | [CRS IF12861, Mar 2026](https://www.everycrsreport.com/files/2026-03-10_IF12861_5df7ae29ff4e4691d85bfb03e856420de68e254d.html) |
| Day basis | 360 or 365 | **360** | Issuers use either; 360 gives the larger daily rate. Not shown by Plaid, rarely known by the person | [CFPB: daily periodic rate](https://www.consumerfinance.gov/askcfpb/46/what-is-a-daily-periodic-rate.html) |
| Compounding | daily, or not compounded | **daily** | Daily compounding is the standard for cards and costs more | [Experian](https://www.experian.com/blogs/ask-experian/is-credit-card-interest-compounded-daily/); [CFPB contract definitions](https://www.consumerfinance.gov/data-research/credit-card-data/know-you-owe-credit-cards/credit-card-contract-definitions/) |
| Due day | 1-28, or the last day of the month | none: must be given | Same date every month ([12 CFR 1026.7(b)(11)](https://www.consumerfinance.gov/rules-policy/regulations/1026/7/); [comment 7(b)(11)-6](https://www.consumerfinance.gov/rules-policy/regulations/1026/interp-7/) allows "the last day of each month"); 29-31 don't exist in every month | — |
| Statement rule | n days before the due date (n >= 21), or a fixed day (1-28 or last) checked for 21 days in every month | **25 days before the due date** | Issuers differ: Chase keeps a fixed day "even if it falls on a weekend" ([Chase](https://www.chase.com/personal/credit-cards/education/basics/what-is-a-closing-date-on-a-credit-card.html)); U.S. Bank moves it off weekends and holidays ([U.S. Bank](https://www.usbank.com/customer-service/knowledge-base/KB0202591.html)); American Express reportedly counts back 25 days from the due date ([myFICO forum, unofficial](https://ficoforums.myfico.com/t5/Credit-Cards/Amex-variable-closing-date/m-p/5919550)). Counting back is valid by construction; its statement date moves at most 3 days, within the 4 days of comment 2(a)(4)-3. 21 is the legal floor (1026.5(b)(2)(ii)); the examples found are 25 and 27 | see Why |
| Minimum interest charge | $0 or more | **$0** | An issuer term: when any interest is charged on a statement, at least this much. Citi's agreements: "no less than $2" (Home Depot, Best Buy cards). Citi is one example, not a rule | Citi card agreements (attached 5 Dec) |
| Credit cap | none, or $0 or more | **none** | The law sets no cap (12 CFR 1026.11). An issuer may: Citi: "You may not maintain a credit balance in excess of your credit limit." $0 means no credit at all | Citi card agreements |
| Starting balance | any amount; above the limit is allowed, below $0 is a credit | $0 | — | — |

## Choices built in (not parameters yet)
- **Interest is worked out daily and charged once, on the statement,** rounded to the nearest cent (Citi: "You authorize us to round interest charges to the nearest cent"; one issuer's practice, used as the default). With several balances it is worked out per balance and rounded once, on the card's total (Citi: "we total all the daily interest amounts for all the daily balances and round to the nearest cent"); each balance is charged its whole cents, and the cents still missing from the rounded total go one each to the balances with the largest dropped fractions (equal fractions: the higher rate on the statement day, then the larger interest). Each balance stays within a cent of its exact interest and the parts add up to the total (decided 9 Dec; was: each balance rounded on its own). With daily compounding, each day's interest is on the balance plus the interest built up since the last statement.
- **The first statement period** runs from the opening day to the first statement date, so it can be shorter (comment 2(a)(4)-3 exempts the first cycle).
- **The statement on a fixed day moved off weekends and holidays** (U.S. Bank) needs a holiday calendar: left for the timing layer.
- **Paying the whole balance mid-period still leaves the interest built up so far** to be charged on the statement (it isn't in the balance yet). Interest charged onto a credit is covered by the credit.
- **Payment order within one balance: fees, then interest, then borrowed money.** Our assumption (decided 5 Dec), not a confirmed rule: the agreements read don't say. 12 CFR 1026.53 only covers splitting between balances with different rates (level 3); Citi applies payments up to the minimum "at our discretion". With daily compounding the order changes no amount, only how much of the borrowed money is shown as paid off. Without compounding, unpaid fees and unpaid interest earn no interest (HCU's disclosure subtracts "non-accruing fees, and unpaid finance charges"), so interest is worked out on the borrowed part only. The engine tracks unpaid interest now; unpaid fees join when fees arrive (level 1, step 3).
- **Paying more than is owed is allowed, with no cap**, and leaves a credit (balance below $0). The law expects such payments to be credited to the account ([12 CFR 1026.11](https://www.consumerfinance.gov/rules-policy/regulations/1026/11/)); issuers may check very large ones for fraud, which isn't modelled. A credit earns no interest. What can be borrowed is the limit plus the credit; the limit doesn't change ([Capital One](https://www.capitalone.com/learn-grow/money-management/overpay-credit-card/)). Getting the credit back as money (within 7 business days of a written request; a good-faith refund after 6 months) needs business days and is left for the timing layer.
- **A shop refund** creates a credit balance in the same way (1026.11: "amounts otherwise owed to or held for the benefit of the consumer"). As its own action and row it belongs to level 1, where it differs from a payment (it doesn't count toward the minimum).

## Level 1, step 2: minimum payment (decided 5 Dec; all defaults, not rules)

**Formula (issuer settings below).** minimum = past due + the larger of (floor, percent x base + this statement's interest + late fee), to the cent.

**Check that always holds (not a setting, not a law):** what is due can never be more than what is owed. So the minimum is never more than the statement's closing balance, and is $0 when the statement closes at $0 or in credit. Enforced by the statement and state makers (card.ml); the rules cap the new part of the minimum so the makers are never violated. Issuers say the same (e.g. Citi), but they are not its source.

| Setting | Values | Default | Source |
|---|---|---|---|
| Floor | dollars | **$35** | Chase, Amex, Discover $35; Wells Fargo, Bank of America $25; U.S. Bank $30; Citi $27 (AllCards summary of agreements; Citi from its agreement) |
| Percent | % | **1 %** | Most issuers; Discover 2 % (AllCards) |
| What the percent is taken from (two methods) | **whole balance** (this statement's interest and late fee included, then added again: they are counted twice) or **balance without this statement's interest and late fee** (each dollar counted once) | **without** | Whole balance: Citi ("1% of the Adjusted New Balance ... plus any billed interest or minimum interest charge, plus any late fee"; Adjusted New Balance is the New Balance, all fees in it). Without: Bank of America ("your New Balance Total except for any new interest charges and any new Late Fee") |
| Added in full | the part of this statement's interest and of this period's late fee still unpaid at the statement, always (not a setting); the same part is what the "without" base leaves out. A fee or interest already paid (or covered by a credit) is neither left out nor added again (decided 9 Dec) | | Citi and Bank of America add exactly these two. The annual fee and transaction fees are not added: they stay in the balance and count through the percent (decided 9 Dec; was: the annual fee also added in full, with no source, so a $100 fee alone made a $100 minimum) |
| Rounding | none: every amount is in cents and the minimum is rounded once, to the cent (not a setting) | | Chase states no rounding ("1% of the new balance, plus any periodic interest charges and late fees"). Decided 9 Dec: to the cent everywhere. Was a setting, default up to the dollar, citing Citi and U.S. Bank; Citi actually rounds only the 1% part "to the nearest dollar", U.S. Bank couldn't be confirmed, and Bank of America rounds the whole payment down |
| Amount over the limit added | yes / no | **no** | Adds it: Citi (an agreement in the CFPB database: "We then add any amount in excess of your credit limit", beside a percent of the whole New Balance); U.S. Bank (not re-checked). Chase's and Bank of America's formulas don't mention it. As written, whatever makes up the amount over (this statement's interest and late fee, transaction fees, older balance) is counted twice: once in the formula, once in full on top. Off by default (decided 9 Dec) |

**Fees in the engine (default):** late fee and annual fee. Other fees (returned payment, over-limit, cash advance, balance transfer, foreign transaction) are left out.

**What a payment counts toward.**
- The money: the balance falls by the payment; within the balance it clears fees, then interest, then borrowed money (see above).
- What's due: a payment made after a statement closes counts toward that statement's minimum, oldest unpaid amount first. A payment made before a statement closes doesn't count toward it (the minimum doesn't exist yet, and the payment already lowered the balance it is worked out from; Capital One: "you'll also need to make at least the minimum payment ... on your new bill").
- What's left unpaid of a minimum becomes past due on the next statement.

**The deadline (decided 5 Dec).**
- **Cut-off time:** a card setting, any time from 5 p.m. on (12 CFR 1026.10(b)(2)(ii): not earlier than 5 p.m.; the terms maker refuses earlier). Default **5 p.m.**, the earliest allowed (the costlier assumption). A payment made before the cut-off counts that day; at or after it, the next day (it posts at the start of the next day). The engine still moves one day at a time; the time is a detail of the payment, to the minute. All times are taken in the issuer's time zone (time zones: timing layer).
- **Due date not a business day:** the due date itself never moves; a payment received the next business day is on time (12 CFR 1026.10(d)). Business days and bank holidays are copied from the Money Life world model's calendar (the 11 Federal Reserve holidays; a Sunday holiday closes the Monday after; Juneteenth from 2021). Each amount due carries its deadline; the due maker refuses a deadline that isn't the next business day on or after the due date.
- Whether a payment at exactly the cut-off counts that day isn't settled; the engine counts it the next day.

Not yet settled: shop refunds and credits; how long a payment takes to arrive (bank transfers); time zones.

## Level 1, step 3: fees (decided 5 Dec)

| Setting | Range | Default | Source |
|---|---|---|---|
| Late fee (first) | $0 to the safe harbor, $30 | **$30** | Safe harbor 12 CFR 1026.52(b)(1)(ii); the 2024 $8 rule was vacated 15 Apr 2025 ([Holland & Knight](https://www.hklaw.com/en/insights/publications/2025/04/cfpb-credit-card-late-fees-rule-vacated-by-texas-district-court)); $30/$41 are the last confirmed figures ([Husch Blackwell](https://www.huschblackwell.com/newsandinsights/cfpb-drastically-cuts-credit-card-late-fee-safe-harbor-amount)); a 2026 adjustment is not yet checked |
| Late fee (repeat: a late fee in this statement period or one of the six before) | $0 to $41 | **$41** | Same. The repeat fee may be lower than the first; the law sets only each ceiling |
| Annual fee | $0 or more, at most 25 % of the credit limit | **$0** | 12 CFR 1026.52(a) (first-year fees); fee cards run "$95 to $895" ([Experian](https://www.experian.com/blogs/ask-experian/what-is-an-annual-fee-on-a-credit-card/)) |

Defaults are the costlier value except the annual fee: most cards charge none.

**Checks that always hold (law, in the makers and rules):** a late fee is never above the safe harbor (terms maker) and never more than the minimum of the statement whose deadline was missed, its whole minimum including past due (12 CFR 1026.52(b)(2)(i)(A): "the required minimum periodic payment due immediately prior"); one late fee per missed minimum.

**Built-in choices:** the late fee is charged the day after the deadline (a payment made after the cut-off on the deadline day is late); the annual fee is charged on the opening day and each anniversary (a Feb 29 opening: Feb 28 in common years) (Experian: "usually charged shortly after you open your account", then "every 12 months on your account anniversary"). Fees are added to the balance, earn interest with compounding, are cleared first by payments. The late fee still unpaid at the statement is added in full to the minimum (and left out of the 1 % with the default base); the annual fee counts through the 1 %.

## Level 1, step 4: penalty rate (decided 5 Dec)

| Setting | Range | Default | Source |
|---|---|---|---|
| Penalty rate | none, or at least the card's rate | **29.99 %**; none when the card's rate is already 29.99 % or more | Bankrate: penalty rates are often "a whopping 29.99 percent"; some cards have none (BankAmericard, Citi Simplicity, Discover it) ([Bankrate](https://www.bankrate.com/finance/credit-cards/what-is-penalty-apr/)) |

**Rules (law):**
- **Trigger:** a minimum not received within 60 days after its due date (12 CFR 1026.55(b)(4)); the engine checks each day, in the normal stage only, for an amount due still unpaid more than 60 days after its due date.
- **Notice:** 45 days before the increase (12 CFR 1026.9(g)); the engine records the notice that day and the penalty rate starts 45 days later. No letter is modelled, only the date.
- **Return, path 1 (law):** six consecutive minimums received on or before their due dates, counted from the first one due after the increase (1026.55(b)(4)(ii)). The rate returns from the first day of the next statement period (comment 55(b)(4)-3 lets the issuer wait until then). Missing one of the six closes this path; the law doesn't restart it.
- **Return, path 2 (law sets the timing, the outcome is our assumption):** the issuer must review the increase at least every six months and lower it "as appropriate" within 45 days (12 CFR 1026.59). The outcome depends on the issuer's own risk factors, which we can't know, so the engine assumes: a review lowers the rate if no minimum went more than 60 days late since the last review; otherwise the next review is six months later. Reviews based on other factors (credit score and so on) are not modelled.
- **A statement with a $0 minimum counts as on time toward the six (our reading):** the law says "six consecutive required minimum periodic payments received on or before the payment due date" (12 CFR 1026.55(b)(4)(ii)) and doesn't say what happens in a period with nothing owed. Our reading: the required minimum was $0 and it was met on time. So paying everything off doesn't hold up the six, and "consecutive" means six statements in a row with no late minimum, with no gaps. A statement counts as missed if anything required by its deadline (its minimum, which includes past due) is still unpaid.
- **When the rate comes down after a clean review (setting, default: from the next statement period):** the law sets only the latest day, 45 days after the review (12 CFR 1026.59(b)(2)); the day itself is the issuer's choice. Default: the next statement period, the same as path 1, so a statement period has one rate. A statement period is at most about 31 days, so this is always within the 45 days. The setting can instead be any day from 0 to 45 after the review; the rate applies per day to the whole balance, so any day works. A real agreement (Citibank, [agreement 9339](https://files.consumerfinance.gov/a/assets/credit-card-agreements/txt/creditcardagreement_9339.txt)) says that without the six payments the penalty rate "may continue to apply ... indefinitely"; the review path is what the law sets against that.
- The returned rate is the card's normal rate (for a variable rate it would be today's index plus the old margin, comment 55(b)(4)-3.ii; variable rates aren't built yet).
- **One balance:** the penalty applies to the whole balance. The law protects purchases made more than 14 days after the notice differently, and lets issuers raise the rate on new purchases after one late payment with notice; both need balances at different rates (level 3) and are left out.

**State, not history:** the rate stage is always one of normal; notice given (with the day the penalty starts); penalty (on-time count 0-5, whether the six-payment path is still open, the next review, whether the period since the last review is clean, and the return day once decided). A second hike follows the same path from the normal stage.

## Level 1, step 5: charge-off (decided 6 Dec)
Not consumer law: bank regulator policy, the [Uniform Retail Credit Classification and Account Management Policy](https://www.federalreserve.gov/frrs/guidance/uniform-retail-credit-classification-and-account-management-policy.htm) (FFIEC, 2000). It binds banks and credit unions; other lenders write off under their own accounting.

| What | Value | Where it comes from |
|---|---|---|
| When | The last day of the month in which the oldest unpaid amount reaches 180 days past its due date | Policy: open-end credit "past due 180 cumulative days from the contractual due date" is charged off "by the end of the month" |
| Days counted from | The due date, not the deadline (the next business day) | Policy: "contractual due date" |
| Partial payments | Added up: payments clear amounts due oldest first, so a part payment moves the clock only once the oldest amount is fully paid | Policy allows two methods (this one, or treating 90 % of a payment as full); this one matches how payments already count |
| Last day | A payment before the cut-off on the last day counts; after it, it posts the next day, too late (it still lowers what is owed) | Our cut-off rule |
| After | The card ends: no borrowing, payments, statements, interest or fees. The balance is still owed | The debt goes to collection outside the card (FDCPA, Regulation F); what a collector or debt buyer adds is not the card's rules |

**Not modelled, on purpose:**
- **Re-aging** (the bank marks an overdue account current after at least three on-time minimums; at most once in 12 months, twice in five years, account at least 9 months old): the same policy limits it, but whether to offer it is the bank's choice. It belongs with hardship programs (level 4).
- **Freezing or closing the card earlier:** real agreements make one missed minimum a default and let the bank close or suspend the card "at any time for any reason ... without prior notice" (Citibank: The Home Depot and My Best Buy agreements). There is no fixed number of misses, so no rule here; at most a later "the bank closes the card" event.

**Not modelled yet, to come (from the Chase agreements, decided 10 Dec):**
- **Returned payments and their fees:** a payment that comes back unpaid (Chase's Return Payment fee, up to $40; a returned payment is also one of Chase's penalty rate triggers). How the engine should undo a payment is to be decided.
- **Military Lending Act:** a 36 % cap on the rate for service members and their dependents; a possible setting.
- **Variable rates:** Chase's APRs follow the Prime Rate, a new rate applying from the first day of the billing cycle in which Prime changed; the engine's rates are fixed.
- **Available credit after a payment, and holds:** Chase may take up to 15 days to restore it; Bank of America may hold it "for a period of time". A merchant's temporary authorization can be larger than the purchase and lower the available credit for several days (Wells Fargo). Neither changes what is owed.

**Not modelled, decided 10 Dec:** what the bank may do after a breach (the agreements call it "default": a missed minimum, going over the limit, a returned payment; the bank may then close the card, demand the whole balance, add collection costs and cancel plans), and changes to the agreement's terms during the card's life (the law requires notice for significant changes, 12 CFR 1026.9(c)).

**Not part of planning, decided 11 Dec** (from reading every left-out passage of the Chase, Citi, Capital One, Discover, American Express, Bank of America and Wells Fargo agreements; each such passage's reason in `data/cfpb/rules/dropped_passages.csv` names its topic):
- **Closing the account,** by the person or the bank. The balance is still owed on the same terms, and later postings are still charged; the payoff runs the same as on an open card that is no longer used. (Amex refunds the annual fee on closing within 30 days of its statement, and may charge $25 to reopen.)
- **Disputes, errors and unauthorized charges** (12 CFR 1026.13): while a dispute is open the amount stays on the balance with interest running, is not required in the minimum and uses up the limit; it then comes off with its interest, or is owed with a new due date.
- **Rewards,** including reward credits and how they count (earning, forfeiting, statement credits, the fee to reinstate lost points).
- **Overdraft protection:** advances from the card to cover a checking account at the same bank.
- **Secured card deposits:** the deposit sets the limit and is used against the balance only on a breach or on closing.
- **The exchange rate:** the engine gets amounts in dollars; the foreign transaction fee is kept.
- **Eligibility** (who may get a plan, a transfer or an offer): a transaction that is entered is assumed allowed; the credit limit is still checked.
- **Check handling:** stop payments (Amex: $29), postdated checks, checks the bank refuses. Which balance a check goes into, its fee and its interest are terms of the card (Amex's older agreements, Wells Fargo's SUPERCHECKS).
- **Additional cards:** the current settings handle them, because their transactions land on the same account. On some cards (Amex) each additional card has a fee, so the account's annual fee may be higher.
- **Legal liability:** joint holders, death, sale of the account, damages for unlawful use.
- **Optional services the person asks for:** an expedited payment taken by an agent (12 CFR 1026.10(e) allows a fee only for that; the usual ways to pay are free and credited the day they arrive by the cut-off), copies of statements, cards sent by express (Barclays: "our reasonable charges for such services").

## Level 2: grace period (decided 6 Dec)
**Law** ([12 CFR 1026.54](https://www.consumerfinance.gov/rules-policy/regulations/1026/54/) and its commentary): no card has to offer a grace period. If one does: the statement goes out at least 21 days before it ends (1026.5(b)(2)(ii)(A)(2)); when it is lost, no interest for days in billing cycles before the most recent one (54(a)(1)(i)), and none on any part of the statement repaid by the due date (54(a)(1)(ii)); the official example charges interest only on the part left unpaid, and on new purchases from their date (comment 54(a)(1)-6).

**How the engine runs it** (worked out together; the law describes the result, this is how it is reached day by day):
- **In grace**, purchases build up no interest during their period.
- **From a statement's close to its deadline**, nobody knows yet whether it will be paid in full, so the interest that depends on it is worked out daily and **held**: on that statement (if it was in grace) and on anything added since the close.
- **On the deadline** (the due date, or the next business day; after the day's payments): paid in full, the held interest is dropped; not, it is kept, the statement's part recalculated on what was left unpaid, and the grace period is lost. Kept interest joins the interest building up and is charged on the next statement, as all interest is.
- **Out of grace**, interest builds up from the day of each purchase (level 1); paying a statement in full still leaves trailing interest from its close until the payment.

| Setting | Default | Range | Source |
|---|---|---|---|
| Grace period | On, back after **1** statement paid in full | None, 1 or 2 | Discover: purchases interest-free when the previous statement was paid in full (1); Citi Best Buy: same wording (1); Capital One Walmart and Citi Home Depot: 2 in a row. Default 1: the general-purpose card's rule, and how comment 54(a)(1)-1.i.A describes eligibility |
| Starting point | A new card at $0 starts in grace; one that starts with a balance starts out of grace | | That balance wasn't paid off on any statement |

**Our choices:**
- Payments count toward the statement first, then toward what was added since (comment 54(a)(1)-5 gives this as compliant).
- Fees added after a close are treated like purchases (held with them).
- **Limit of this build:** with a grace period, each due date's deadline must come on or before the next statement day (checked 2024-2035), so each statement is settled before the next one closes. Real cards' due dates always come before the next statement; with 26-28 days before the due date, a weekend in February can break it, and those terms are refused with a grace period (allowed without one).

## Level 3, step 1: two balances (decided 6 Dec)
A card can carry several balances, each with its own rate; they share one limit, one statement, one due date and one minimum. A balance's "type" (purchases, cash advance, transfer) is only a set of rules on it and the uses that go into it, so the engine works with balances in general. Built with two; the code takes any number.

| Rule | What the engine does | Source |
|---|---|---|
| Limit | One limit on the total; a balance may have a cap inside it (default none) | Citi: "Part of this credit limit may be available for Cash Advances" |
| Which balance a transaction goes into | Decided by how the card is used (each use goes to one balance), not chosen by the person | Agreements route by transaction type |
| Interest | Per balance, at its rate, charged to it as its own row | 12 CFR 1026.7(b)(4), (b)(6): interest and rates shown by balance |
| Statement: year to date | Each statement carries the interest and the fees charged in the calendar year so far, this statement's included; statements count by the year of their closing date. Fees are kept by type (late, annual, transaction) | Law: 1026.7(b)(6) ("Total Interest" and "Fees" for the period and the calendar year to date, fees itemized by type) |
| Minimum | One minimum for the card: the sum of each balance's percent × that balance, plus this statement's unpaid interest and late fee; floor and the amount over the limit on the total. Each balance has its own percent (default 1 %); all at the same percent gives the general-purpose formula | General-purpose cards: one percent on the whole new balance (Chase: "1% of the new balance ... PLUS ... any periodic interest charges and late fees"). Store cards: an amount per plan, summed (Comenity: 1 % on ordinary balances, 3.5 % or 1 % on deferred plans). Per balance since 7 Dec |
| Payment up to what is still due of the minimum | A card setting: **lowest rate first** (default), in proportion, or highest rate first | Issuer's choice (comment 53-1); the default is what Chase, Citi and Capital One write; a setting since 7 Dec |
| Payment above it | Highest rate first | Law: 12 CFR 1026.53(a) |
| Which balances and rates count | A card setting: **as on the day the payment is credited** (default), or the statement's balances first, then what was added after | Issuer's choice (comment 53-2); Citi and Discover word the default; a setting since 7 Dec |
| Equal rates | A card setting, for the minimum part and the excess: **in proportion** to what each owes (default; whole cents, a leftover cent to the first listed), or the soonest end date first (a promotional rate's end; no end date last, in proportion) | Issuer's choice (comment 53-4: "as a single balance or separate balances"); no agreement found says either; a setting since 7 Dec |
| "The minimum part" over several payments | What is left of this period's minimum: $20 then $115 lands the same as $135 at once | Our choice |
| More than everything owed | A credit on the card, used by the next transaction of any kind | Our choice |
| The credit and interest | The credit belongs to the account, not to a balance (1026.11), so it offsets no balance's daily interest: interest built up since the statement keeps compounding until the statement. A charge that posts (a purchase, a fee) uses the credit first. At the statement, the interest charged on several balances is paid from the credit highest rate first, by each balance's rate on the statement day (the rate it carries from then; comment 53-2 ranks payments by the rates on the day); equal rates by the equal-rates setting. Held deferred interest is not owed and is never paid from the credit unless that statement posts it (decided 9 Dec; was: the credit offset built-up interest A first) | Citi: daily balance adds "interest accrued on the previous day's balance"; "We'll choose how to apply the credit" |
| Inside a balance | Fees, then interest, then borrowed (as before) | Our assumption |
| Card fees (late, annual) and the minimum interest top-up | Always into A, the purchase balance every card has; never into a cash-advance, transfer or plan balance, whatever its rate. Changed 8 Dec from "the lowest-rate balance", which put fees into a 0 % transfer or a cheap cash-advance balance | Citi: late fee "to the regular purchase balance"; other fees "generally" there; the minimum interest charge "to the regular purchase balance or allocate[d] among ... balances that accrue interest" |
| Grace period | Per balance: gets it or not (agreements commonly give none to cash advances and transfers; a setting here). One status for the card; paid in full = the whole statement (no exception for offer balances: an earlier proposal to leave them out was a bank's practice and was dropped 7 Dec). Not paid in full: each grace balance keeps interest on its own unpaid part, from the statement date | 1026.54; Chase agreement |
| Penalty rate (60 days late) | A setting per balance: **applies** (default) or not. Where it applies, the balance pays the higher of its own rate and the penalty rate. The terms refuse only a penalty rate below every balance's rate (it could raise nothing); the default 29.99 % becomes none when a balance is already at 29.99 % or more | Law: 1026.55(b)(4) allows, does not require. The default is the common agreement wording ("will apply to all existing balances"). Changed 7 Dec: a penalty below one balance's rate is allowed, that balance keeps its own |

**Not used, on purpose (decided 7 Dec): the rate increase on new transactions only.** The law lets a bank raise the rate on new transactions for any reason, with 45 days' notice, not in the first year, keeping what was owed before (and anything up to 14 days after the notice) at the old rate as a protected balance with its own repayment rules (12 CFR 1026.55(b)(3), (c); 1026.9(g)). Every trigger for it is the bank's own choice (Chase and Citi: one late payment; others: credit score, repricing), and in this model lateness already has the stronger rule: at 60 days the penalty rate applies to everything owed and to new transactions (1026.55(b)(4)). Without a bank's trigger nothing would start it, so it is left out; bank-chosen triggers would plug in here. The payment order already handles the extra balances it would create (checked: four balances, $535 paid with a $35 minimum).

## Level 3, step 2: a fee on each transaction (cash advances; decided 7 Dec)
A balance may charge a fee on each transaction into it. A cash advance is not a separate type: it is a balance with its own rate, no grace period, an optional cap and this fee.

| Rule | What the engine does | Source |
|---|---|---|
| Fee | The greater of a flat amount and a percent of the transaction; per balance; default none | Chase and Citi: "Either $10 or 5% of the amount of each [cash advance], whichever is greater" |
| Added how | On top: you get the full amount; the fee is added to the balance as its own row | Citi: "We add a Cash Advance fee to the Cash Advance balance" |
| Where | A setting per balance: **into the same balance** (default) or into balance A; as a fee (cleared first inside it) | Default: Citi; Capital One posts it "as a Cash Advance transaction"; some agreements post fees with purchases, so a setting since 7 Dec |
| Interest on it | From the day it is charged, like the rest of that balance | Chase: from "the date of a related transaction"; Citi: from "the day a charge is added to that balance" |
| Limit | The transaction must fit what is available; its fee may take the card over the limit | Citi: "We may authorize Transactions that cause your balance to exceed your credit limit"; our level-0 rule (borrowing can't pass the limit, charges can) |
| Minimum | Inside the 1 % (part of the new balance), not added on top like late fees | Chase's formula adds only interest and late fees |
| Grace | Stays a free setting on every balance: the law neither requires nor forbids it, so a fee balance with grace is allowed (no real card offers it) | 1026.54; decided 7 Dec |

**Presets (kinds):** the game can fill a balance in as a real kind; the engine itself stays general, and every value can be changed after.

| Kind | Rate | Grace | Fee | Source |
|---|---|---|---|---|
| Cash advance | 28.49 % | No | $10 or 5 % | Chase pricing ("Cash Advances ... Either $10 or 5%"; cash APR 28.49 %); Citi the same fee |

Cash advance is the only preset (changed 8 Dec; there was a Balance transfer preset). A transfer without an offer is an ordinary revolving balance with no end date: its own rate, usually no grace period, a fee on each transfer. It is the transfer offer set to "No offer" (decided 9 Dec; it was a custom extra balance for a day, but that balance also took purchases, so it was not a transfer balance). Transfers people make to get an offer are the transfer offer (T1, T2, ...), level 4 step 4.

**Equal rates and the minimum (confirmed 7 Dec):** when the lowest rate is shared, the part of a payment that meets the minimum is split in proportion too, the same rule as for the excess. The law leaves the minimum to the issuer (comment 53-1).

## Bank practice moved into settings (7 Dec)
An audit for one bank's practice written in as a rule found five; each is now a setting whose default is the common practice, labelled as such above: where the minimum part goes, which balances a payment is judged on, whether the penalty applies to a balance, where a transaction fee goes, and (dropped, not a setting) leaving offer balances out of "paid in full". The only refusals left are the law's and arithmetic's.

## Level 4, step 1: a promotional rate (decided 7 Dec)
| Rule | What the engine does | Source |
|---|---|---|
| Offer | Per balance (A included): a rate and a number of months from the opening day | Agreements state an intro APR and its length |
| Length | At least 6 months; the terms refuse less | Law: 12 CFR 1026.55(b)(1) |
| Rate | The offer's rate before the end date, the balance's own rate from it; looked up by date, so interest each day uses that day's rate | 1026.55(b)(1): after the period, the rate disclosed in advance |
| Penalty | Replaces the offer while it lasts. When the penalty ends (six on-time minimums or a review), the balance returns to the rate it would have now: the offer's rate if its months are not up, its own rate if they are | Law, not a setting: 1026.55(b)(4)(ii) and comment 55(b)(4)-3.iv.B–C (return to the rate before the increase; a scheduled rise still happens on its date). Corrected 7 Dec: first written as "does not come back" |
| Ending it any other way | Not possible: no late payment under 60 days, no other event ends it on what is owed | Law: an increase "contingent on a particular event" is not allowed under the temporary rate exception (comment 55(b)(1)-4); only 1026.55(b)(4) (more than 60 days late) can raise it early. Agreements saying one late payment ends an offer can only reach new transactions, through 1026.55(b)(3) (after the first year, 45 days' notice), which is left out (level 3) |
| At the end | Nothing special: what is left is a carried balance at the new rate; the whole-statement grace rule decides interest as for any balance | Our reading; no extra rule |
| Minimum | Unchanged (1 % + interest + fees, $35 floor) | Agreements: same formula during an intro period |

## Level 4, step 2: deferred interest (decided 7 Dec)
"No interest if paid in full within N months." Interest builds up at the full rate and is held; it is dropped if the balance is paid in full by the end date, otherwise all of it is charged.

| Rule | What the engine does | Source |
|---|---|---|
| Plan | A card setting: none (default) or N months (at least 6), and a percent in the minimum (default 1 %; above 0 %: every plan requires a payment, decided 7 Dec) | 1026.55(b)(1) (at least 6 months); Comenity (a plan's own minimum: 1 % or 3.5 % of its balance) |
| Plan rate | A setting, default A's rate | Citi (Best Buy, Sears): "at the APR for regular purchases from the date of purchase" |
| Its rate during the penalty | A setting: the penalty rate (default) or its own rate. The penalty itself (held interest charged, interest charged until it ends) happens either way | As for every balance (level 3) |
| Each purchase | Its own balance (D1, D2, ...), ending N months after its purchase day; it must fit the limit | Synchrony statements list each promotional purchase with its own purchase date, balance and expiration date; interest "from the purchase date" |
| Interest | Daily on the balance's own amount only, at the plan's rate (held interest earns no interest itself, with or without compounding, and nothing builds at $0; changed 9 Dec from compounding on what is held); held, never charged while it runs; no grace period while it runs | Synchrony: interest "accrues (adds up) on your account from the purchase date" |
| End date | Paid to $0 by then (inclusive; a payment after the cut-off counts the next day, too late): the held interest is dropped. Otherwise all of it is charged, on the next statement (with daily compounding it builds interest from the end date, as if posted then). After it, an ordinary balance at the plan's rate, in the ordinary part of the minimum, with no deadline to pay it off. No grace period on it, during the plan or after: the leftover is a carried balance, charged daily from the day after its end date until paid (decided 8 Dec; no source either way) | Comment 55(b)(1)-3.ii.A–B; Synchrony: "added to your account as a lump sum at the end of the promotional period"; Citi: "After the promotion period, any such remaining promotional balance will be included in the Calculated New Balance" |
| Held interest in the minimum | When held interest posts (end date, penalty), the part that built up in earlier periods counts as balance (the percent applies to it); what built up in this statement period (the held part and any interest after the end date) counts as "the interest charged on this statement". Not a setting: one reading of the formula, used everywhere held interest posts. Two other readings are possible and left out on purpose: (1) all the held interest counts as this statement's interest; (3) only interest charged after the end date does (a plan ending on a statement date then adds none) | Decided 7 Dec; Citi words it the same way: "we subtract interest charges that accrued during prior billing cycles on a deferred interest balance that ended" |
| Grace period on purchases | A card-wide setting for every plan balance (deferred or promotional): a deferred balance whose end date is not before the due date is left out of the amount to pay in full, though its own share of the minimum (worked out as in the minimum: its percent of its base, plus that period's interest on it during the penalty) must still be paid (default), or included | No law (comment 54(a)(1)-2.i only says a deferred plan isn't a grace period); default: Citi's "excluded balance" |
| The minimum's floor | A card-wide setting for every plan balance (deferred or promotional): only on the ordinary balances, each running deferred balance's share (its percent, plus any interest charged on it) added on top (default); or on the whole card. Only deferred balances: just their percent | Default: Citi's "Calculated New Balance" leaves promotional balances out; decided 7 Dec (a third option, no floor only when nothing ordinary is owed, was not kept) |
| Payments above the minimum | It counts as 0 % (so other balances first), except from the start of its last two statement periods to its end date, when it is paid first. The last two periods: the one holding the last due date on or before the end date, and the one before it | Law: 1026.53(b)(1)(i); comments 53-4, 53(b)-2 |
| The minimum part | A card setting: it counts as 0 % (default) or at its own rate, for "where the minimum part goes" | The law leaves the minimum to the issuer (comment 53-1); agreements: "any method we choose" |
| Several deferred balances at the same rank | The equal-rates setting (in proportion by default, or the soonest end date first) | Comment 53-4 |
| More than 60 days late | When the penalty starts (after the 45-day notice), the held interest is charged on the next statement and interest is charged from then. When the penalty ends, interest is held again from that day: what was charged stays; paid in full by the end date, nothing held after that is charged. Under 60 days late, nothing changes | Comment 55(b)(1)-3.ii.A, ii.C |
| During the penalty | The deferred balance stays a deferred balance until its end date (outside the floor; left out of the grace amount, per the settings). Only three things change: its interest is charged, not held; it ranks at its real rate (not 0 %) for the minimum part and the excess, without the last-two-periods rule; its share of the minimum is its percent plus that period's interest, like any balance charged interest. Defaults with no alternative setting, not law | Decided 8 Dec. The plan isn't over: when the penalty ends it holds interest again (comment 55(b)(1)-3.ii.C); Citi's "excluded balance" and "Calculated New Balance" turn on being subject to a promotion that hasn't ended |
| Statements | Each statement carries, for each running deferred balance, the date to pay it in full by (in the model's statement since 9 Dec; before, only in the game) | Law: 1026.7(b)(14) |
| Card fees (late, annual, the minimum interest top-up) | Always into A (decided 8 Dec, level 3 row); never into a deferred balance | Decided 7 Dec. Citi (Best Buy, Sears agreements): late fee "to the regular purchase balance"; other fees "generally" there too |
| Bank options left out | Applying payments as the person asks (53(b)(1)(ii)): a bank-only option | Decided 7 Dec |

## Level 4, step 3: promotional purchases (decided 8 Dec)
"0 % for N months on this purchase", with nothing charged back. Citi calls these "reduced rate credit plans", Comenity "waived interest" plans.

| Rule | What the engine does | Source |
|---|---|---|
| Plan | A card setting: none (default), or months (at least 6) from each purchase, a promotional rate, a rate after (default A's), a percent in the minimum (above 0 %), penalty applies yes/no (default yes) | 1026.55(b)(1): at least 6 months, the rate after disclosed in advance |
| Each purchase | Its own balance (P1, P2, ...), at the promotional rate until its end date; nothing held | As for deferred purchases |
| Its minimum | Its percent of its balance plus that period's interest (none at 0 %); outside the floor by default (the card-wide floor setting) | Citi: the "Calculated New Balance" leaves out "balances subject to a reduced rate credit plan" |
| Payments | At its real rate (0 % comes last for the excess); no last-two-periods rule (that is deferred interest only); ties by the equal-rates setting | 1026.53(a), (b)(1) |
| Grace period on purchases | The card-wide setting: left out until its end date, its share of the minimum counted (default) | Citi: a "reduced rate credit plan balance" is an "excluded balance" |
| The penalty | Replaces its promotional rate while it lasts (unless its setting is no); when it ends, back to the rate it would have that day; it stays a plan balance until its end date | 1026.55(b)(4); comment 55(b)(4)-3 |
| Card fees | Never into it (at 0 % the lowest-rate rule would put every fee there); into A, B, C | As for deferred balances; Citi: fees to the regular purchase balance |
| End date | From the next day an ordinary balance at the rate after, joining the floor and the grace amount; no grace period on it; nothing charged back; no deadline | Decided 8 Dec |

## Level 4, step 4: balance transfers after opening (decided 8 Dec)
| Rule | What the engine does | Source |
|---|---|---|
| Without an offer | The transfer offer's "No offer" choice: each transfer is its own balance (T1, T2, ...) at the rate after (the card's transfer rate; default A's) from the transfer day, no end date: ordinary from the start (no grace; in the floor and the grace amount). Same fee and fee setting. Takes transfers only | Banks accept transfer requests at any time; fee $5 or 5 % (Chase, Citi); Chase's transfer APR range is its purchase APR range |
| Transfer offer | A card-wide offer, separate from the promotional-purchase plan: none (default), or months (at least 6) from each transfer, an offer rate, a rate after (default A's), a percent in the minimum (above 0 %), its rate during the penalty | 1026.55(b)(1) |
| Each transfer | Its own balance (T1, T2, ...); it must fit the limit | As for promotional purchases |
| Its fee | The greater of a flat amount and a percent (default $5 or 5 %), on top; into the transfer's own balance (default) or into A; may pass the limit | Chase and Citi: "$5 or 5%"; default: Citi adds a transaction fee to the balance it belongs to |
| Everything else | The same as a promotional purchase: outside the floor, its share in the grace amount, no grace period, card fees never into it, the penalty sets its rate, ordinary after its end date | Decided 8 Dec |

## Several plans of each kind (decided 8 Dec)
A card may run several deferred plans, promotional plans and transfer offers side by side (a store card's 6, 12 and 24 months), each with its own terms. Each purchase or transfer names its plan; every balance under it keeps that plan's rate, end date, percent in the minimum and rate during the penalty. The card-wide settings (floor, grace amount, deferred rank, equal rates) cover all of them. In the game, up to three plans of each kind.

**Left out of level 4 on purpose (8 Dec):** fixed-payment plans, hardship plans.

## Statement: repayment disclosures (decided 9 Dec; built 9 Dec)

What the box near the minimum must show ([12 CFR 1026.7(b)(12)](https://www.consumerfinance.gov/rules-policy/regulations/1026/7/)), and how the engine will work it out ([Appendix M1](https://www.consumerfinance.gov/rules-policy/regulations/1026/m1/)).

| What | Rule | Law or choice |
|---|---|---|
| The warning | "Minimum Payment Warning: If you make only the minimum payment each period, you will pay more in interest and it will take you longer to pay off your balance." | Law: 1026.7(b)(12)(i)(A) |
| How long, paying only the minimum | In months if under 2 years; otherwise in years, rounded to the nearest whole year | Law: 1026.7(b)(12)(i)(B) |
| Total paid that way | The balance plus all the interest and fees paid until it reaches $0 | Law: 1026.7(b)(12)(i)(C); M1(c) |
| The 3-year row | The fixed monthly payment that clears the balance in 36 months, its total cost, and its savings against paying only the minimum. Left out when paying only the minimum clears it in 3 years or less, or when that payment is less than this statement's minimum | Law: 1026.7(b)(12)(i)(F); M1(d)-(f) |
| Never paid off | When paying only the minimum never clears the balance: "we estimate you will never pay off the balance shown on this statement", with the 3-year payment | Law: 1026.7(b)(12)(ii) |
| No box | After two statement periods in a row paid in full (or with $0 or a credit owed), or when this minimum pays the whole balance | Law: 1026.7(b)(12)(v)(B), (C) |
| Rounding | To the cent, like every other amount | Law lets the issuer choose the dollar or the cent; cent chosen to match the rest of the engine |
| How the figures are worked out | The engine itself runs forward from the statement under the card's actual terms (M1 allows them instead of its simplified assumptions): no new purchases or transfers; the minimum due paid on each due date, before the cut-off; payments placed by the card's own settings; a deferred balance's end date and held interest; a penalty rate already running ends as the rules say (six on time), and paying on time never starts one | Choice (M1(b)(4): the assumptions or the actual terms). The simplified formula could disagree with what the engine charges; plan balances, the floor and the payment order make the cards too complex for it |
| Future annual fees | Charged in the run on each anniversary | Choice: the card's actual terms, and the costlier figure. M1 assumes "no additional extensions of credit" but doesn't say whether the card's own recurring fee is one |
| Deciding "never" | For 12 payments in a row, the balance does not fall from one payment to the next (a minimum of only the interest); or not paid off within 100 years (a large annual fee that adds more each year than the minimums pay off) | Choice. Was (same day): first, not lower than 12 payments before, once; then, that 12 payments in a row. Both called a deferred balance being paid down "never": the held interest charged at its end date lifts the balance once, and a slow fall after it stays above the year before for a while |
| The 3-year payment | The smallest fixed amount, to the cent, that brings the balance to $0 within 36 payments made on the due dates; any month whose minimum is higher is paid the minimum | Choice (M1(d): equal payments; a month's minimum can rise, for example when a deferred plan ends) |
| Credit counseling number | Left out: the engine has no real organisations to list | Left out (1026.7(b)(12)(i)(E), (iv)) |
| Where it lives | Rules.repayment (model) and repayment (game engine), from the card just after a statement closes; the two are compared on ten cards (tests/repay.ml, game/repay.js). The game works it out when a statement is shown | |

## Statement: balance subject to each rate (decided 9 Dec)

| What | Rule | Law or choice |
|---|---|---|
| The figure | For each balance and each annual rate applied to it in the period: the amounts the rate was applied to each day, summed and divided by the period's days (the average daily balance), to the cent. Rows at $0 are left out | Law: 1026.7(b)(5); comment 7(b)(5)-3 (each balance its own), 7(b)(5)-4 (average daily balance with daily rates) |
| The rate shown | The balance's actual rate on those days, never 0 % for grace: a grace period is not a rate | Law: 1026.7(b)(4) |
| Each balance's rate | The statement also keeps each balance's rate on the statement day, so a balance with nothing subject to interest (grace, a held deferred balance) still shows its rate | Law: 1026.7(b)(4) (comment 7(b)(4)-1.i: each rate, even with no balance) |
| Days in grace | Count $0: no rate was applied on them. A statement paid in full under grace shows $0 | Choice (the law is silent); the same idea as the law's rule for deferred balances |
| Grace lost on the deadline | The held days count once the interest on them is charged: the statement still unpaid on each held day, and what was added since the close | Follows from the rule above |
| A deferred balance | Left out while its interest is held; its held days in this period count in the period the held interest is charged (end date or penalty) | Law: comment 7(b)-1.ii |
| A rate that changes partway through | One row per rate, each averaging only its own days over the whole period | Law: comment 7(b)(4)-1.ii (every rate in effect), 7(b)(5)-4.ii.C (one average daily balance per rate) |
| Checks | Balance subject × rate × days ≈ the interest charged (independent check S8, unit tests for grace kept and lost) | |

