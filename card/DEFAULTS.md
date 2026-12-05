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
| Starting balance | $0 or more (may be above the limit) | $0 | — | — |

## Choices built into level 0 (not parameters yet)
- **Whole cents:** interest is worked out exactly each day; whole cents are added to the balance and the part below a cent is carried to the next day, so nothing is lost or invented. Real issuers round the cycle's interest when the statement closes; that comes with level 1.
- **Interest is added daily** because level 0 has no statement. From level 1 it is added when the statement closes.
- **A payment clears unpaid interest first.** A rule, not a choice. With compounding the order changes nothing (interest is just balance). Without compounding, clearing borrowed money first would let unpaid interest sit for ever at no cost, a free loan of the interest; so interest first is the only order that makes sense.
- **No overpaying:** the most that can be paid is the balance. Real cards accept more and keep it as a credit; level 0 doesn't.
