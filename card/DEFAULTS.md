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
| Starting balance | any amount; above the limit is allowed, below $0 is a credit | $0 | — | — |

## Choices built into level 0 (not parameters yet)
- **Whole cents:** interest is worked out exactly each day; whole cents are added to the balance and the part below a cent is carried to the next day, so nothing is lost or invented. Real issuers round the cycle's interest when the statement closes; that comes with level 1.
- **Interest is added daily** because level 0 has no statement. From level 1 it is added when the statement closes.
- **A payment clears unpaid interest first.** No rule sets this: 12 CFR 1026.53 only covers how a payment is split between balances with different rates. With compounding the order changes nothing. Without compounding (real cards exist, e.g. HCU's Visa: the daily balance subtracts "unpaid finance charges"), clearing borrowed money first would leave the interest owed for ever at no cost, so the simulation clears interest first. Not confirmed from card agreements.
- **Paying more than is owed is allowed, with no cap**, and leaves a credit (balance below $0). The law expects such payments to be credited to the account ([12 CFR 1026.11](https://www.consumerfinance.gov/rules-policy/regulations/1026/11/)); issuers may check very large ones for fraud, which isn't modelled. A credit earns no interest. What can be borrowed is the limit plus the credit; the limit doesn't change ([Capital One](https://www.capitalone.com/learn-grow/money-management/overpay-credit-card/)). Getting the credit back as money (within 7 business days of a written request; a good-faith refund after 6 months) needs business days and is left for the timing layer.
- **A shop refund** creates a credit balance in the same way (1026.11: "amounts otherwise owed to or held for the benefit of the consumer"). As its own action and row it belongs to level 1, where it differs from a payment (it doesn't count toward the minimum).
