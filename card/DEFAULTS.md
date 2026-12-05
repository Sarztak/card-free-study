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
| Starting balance | any amount; above the limit is allowed, below $0 is a credit | $0 | — | — |

## Choices built in (not parameters yet)
- **Interest is worked out daily and charged once, on the statement,** rounded to the nearest cent (whether issuers round to the nearest cent or down is not yet checked). With daily compounding, each day's interest is on the balance plus the interest built up since the last statement.
- **The first statement period** runs from the opening day to the first statement date, so it can be shorter (comment 2(a)(4)-3 exempts the first cycle).
- **The statement on a fixed day moved off weekends and holidays** (U.S. Bank) needs a holiday calendar: left for the timing layer.
- **Paying the whole balance mid-period still leaves the interest built up so far** to be charged on the statement (it isn't in the balance yet). Interest charged onto a credit is covered by the credit.
- **A payment clears unpaid interest first.** No rule sets this: 12 CFR 1026.53 only covers how a payment is split between balances with different rates. With compounding the order changes nothing. Without compounding (real cards exist, e.g. HCU's Visa: the daily balance subtracts "unpaid finance charges"), clearing borrowed money first would leave the interest owed for ever at no cost, so the simulation clears interest first. Not confirmed from card agreements.
- **Paying more than is owed is allowed, with no cap**, and leaves a credit (balance below $0). The law expects such payments to be credited to the account ([12 CFR 1026.11](https://www.consumerfinance.gov/rules-policy/regulations/1026/11/)); issuers may check very large ones for fraud, which isn't modelled. A credit earns no interest. What can be borrowed is the limit plus the credit; the limit doesn't change ([Capital One](https://www.capitalone.com/learn-grow/money-management/overpay-credit-card/)). Getting the credit back as money (within 7 business days of a written request; a good-faith refund after 6 months) needs business days and is left for the timing layer.
- **A shop refund** creates a credit balance in the same way (1026.11: "amounts otherwise owed to or held for the benefit of the consumer"). As its own action and row it belongs to level 1, where it differs from a payment (it doesn't count toward the minimum).
