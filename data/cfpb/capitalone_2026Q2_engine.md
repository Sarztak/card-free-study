# Capital One and Discover 2026 Q2 agreements against the card engine

Source: the 19 agreements usable anywhere in `capitalone_2026Q2/` (filed 2026 Q2): 17 Capital One, N.A. (its own cards, Discover by Capital One, the two union cards and ten co-branded cards) and Discover Bank's Prime and Near Prime. For each engine setting (card/DEFAULTS.md): what the agreements say, with the passage it comes from, and whether it matches the engine's default. Then what they contain that the engine has no setting for. First pass, 11 Dec 2026; quotes are word for word from the Markdown files.

"Capital One" below means the 17 Capital One, N.A. agreements; the co-branded cards means BJ's, Kohl's Rewards, REI, T-Mobile and the four Key Rewards cards, whose wording differs in places. The No Preset Spending Limit card works differently and has its own part (section 3).

## 1. Capital One

### The card

| Setting | Engine default | Capital One | Status |
|---|---|---|---|
| Day basis | 360 | **365**: "multiply your Average Daily Balance by the daily periodic rate (APR divided by 365)" | **Differs: 365** |
| Compounding | daily | daily: "take the beginning balance and add in new transactions and the periodic interest charge on the previous day’s balance". An average daily balance times the days is the same as adding up each day's interest | Matches |
| Statement and due dates | 25 days before the due date | "Your due date is at least 25 days after the close of each billing cycle"; a Billing Cycle "may vary in length, but is approximately 30 days" | From the statements |
| Minimum interest charge | $0 | none in any pricing table; only "Due to rounding or a minimum interest charge, this calculation may vary" | Not stated |
| Grace: regained after | 1 | "We will not charge you interest on new purchases, provided you have paid your previous balance in full by the due date each month." The co-branded cards add the trailing interest: "interest will continue to accrue between the time that we calculate your “New Balance,” as reflected on your Statement, and when we receive your payment. This interest will post on your next Statement. That is why if you start accruing Interest Charges, you generally must pay your “New Balance” in full for two consecutive Billing Cycles before Interest Charges stop posting to your Statement." | Matches (1, with trailing interest, as the engine does) |
| Grace by balance | cash and transfers none | "We will begin charging interest on cash advances and transfers on the transaction date." | Matches |
| Grace amount | the whole statement | own cards: "the total balance across all Segments"; co-branded cards with promotional plans: "you must pay in full transactions that are posted to the standard purchase balance and any Cash Advance balance, plus at least the minimum payment amount for all other balances" (Key Rewards; BJ's, Kohl's, REI and T-Mobile also name Balance Transfer balances) | Matches (plan balances left out, their share counted) |
| When interest starts | the day of the transaction | own cards: "Interest Charges begin to accrue from the day a transaction occurs"; co-branded cards: "from the date of the transaction, date the transaction is processed or the first day of the Billing Cycle" | Own cards match; the co-branded cards leave the start to the bank (as Chase does for fees) |

### The minimum

| Setting | Capital One | Status |
|---|---|---|
| Formula | **not in the agreements**: "Your Statement will tell you: (1) the minimum payment due, (2) your new balance, (3) the payment due date". No floor, percent or base is given | **Unknown**: only the statement shows it |
| Credits after the statement | "Returns and other credits to your Account will reduce your Account balance, but they will not change your minimum payment amount." | Matches (the minimum is fixed at the statement) |
| Paid more last month | "you must still pay at least the minimum payment amount each month, even if you paid more than the minimum payment due on the previous Statement" | Matches |
| Charge-off | "If your Account is 180 days past due, is part of a bankruptcy proceeding or is otherwise charged off, the total balance is immediately due and payable." | Matches the engine's 180 days |

### Payments

| Setting | Engine default | Capital One | Status |
|---|---|---|---|
| The minimum part | lowest rate first | "We generally apply credits and payments up to your minimum payment first to the balance with the lowest APR, and then to balances with higher APRs." | Matches |
| Above the minimum | highest rate first (law) | "We apply any part of your payment exceeding your minimum payment to the balance with the highest APR, and then to balances with lower APRs." | Matches |
| Judged on | balances on the payment day | not stated (the No Preset card: statement balances first, section 3) | Not stated |
| More than everything owed | a credit, used by the next transaction | "We may reject and return any payment that creates or adds to a credit balance on your Account. Any credit balance we allow will not be available until we confirm that your payment has cleared. We may reduce the amount of any credit balance by any new charges. You may write to the address provided on your Statement or call Customer Service to request a refund of any available credit balance." | Matches (used by new charges); refusal and the wait are new (section 4) |

### Fees and the penalty

| Setting | Engine default | Capital One | Status |
|---|---|---|---|
| Late fee | $30 / $41 | "Up to $40." (most); "Up to $38." (Teamster, Union Plus); "Up to $41." (Discover by Capital One). No first and repeat amounts given | First/repeat split not stated |
| Annual fee | $0 | "None." (15); "$395." (No Preset); "Between $0 and $395 annually." (Visa Signature and World Mastercard). First charged "either on the day you activate your Card or on the day when you use your Account, whichever occurs first"; "If it is a monthly Fee, we may charge it each Billing Cycle" | Per card; the start day and a monthly fee are new options |
| Cash advance fee | none | "Either $5 or 5% of the amount of each cash advance, whichever is greater." (most); $3 or 3% (Teamster, Union Plus); $10 or 5% (Discover by Capital One) | Per card |
| Transfer fee | $5 or 5% | **"None for balances transferred at the Transfer APR."** | **Differs: none** (promotional transfers may carry one, "details in the specific offer") |
| Where fees go | late and annual into purchases; a transaction fee into its own balance | "We will generally treat Fees as purchase transactions"; cash fee: "We will treat this Fee as a Cash Advance transaction"; transfer fee: "We will charge the Fee to the same Segment where we post the Transfer" | Matches |
| Foreign transaction fee | none | "We do not adjust the currency exchange rate or charge any currency conversion Fees." | Matches (none) |
| Penalty rate | 29.99% | no penalty APR in any Capital One pricing table | Existing option: none |

### Rates

All variable: "We calculate variable rates by adding a percentage to the Prime Rate published in The Wall Street Journal on the 25th day of December, March, June and September", taking effect "on the first day of your January, April, July and October billing periods" (own cards, union cards, Bass Pro, Cabela's) or "on the first day of your Billing Cycles which end in February, May, August, and November" (the co-branded cards). Purchase APR ranges from 14.40% (union cards) to 30.49% (Bass Pro, Cabela's other purchases); Secured 28.99%.

## 2. Discover Bank (Prime and Near Prime)

| Setting | Engine default | Discover | Status |
|---|---|---|---|
| Day basis | 360 | **365**: "To get a daily periodic rate, we divide the APR that applies to the Transaction Category by 365." | **Differs: 365** |
| Compounding | daily | "We add any interest charges accrued on the previous day’s daily balance and any new transactions and fees." | Matches |
| When interest starts | the day of the transaction | "We add any new transactions or fees as of the later of the Transaction Date or the first day of the billing period in which the transaction or fee posted to your Account." | Same, except a transaction that posts in a later period than it happened |
| Statement and due dates | 25 days before | "Your due date is at least 25 days after the close of each billing period." | From the statements |
| Minimum interest charge | $0 | "If you are charged interest, the charge will be no less than $0.50." | Existing setting: $0.50 |
| Grace | regained after 1 | "If you pay the New Balance on your current billing statement by the Payment Due Date shown on that billing statement, we will not impose interest charges on New Purchases."; "Interest will continue to accrue each day on Purchases that appeared on previous billing statements until you pay the New Balance in full and will be billed in the next billing cycle." | Matches (1, with trailing interest) |
| Grace by balance | cash and transfers none | "you cannot avoid paying interest on Balance Transfers or Cash Advances" | Matches |
| The minimum part | lowest rate first | "We apply payments and credits at our discretion, including in a manner most favorable or convenient for us." | Not stated |
| Above the minimum | highest rate first (law), judged on the payment day | "we will generally apply amounts you pay that exceed the Minimum Payment Due to balances with higher APRs before balances with lower APRs as of the date we credit your payment" | Matches, including the payment day |
| Where fees go | late and annual into purchases; a transaction fee into its own balance | "We add Balance Transfer Fees to the applicable Balance Transfer Transaction Category. We add Cash Advance Fees to the applicable Cash Advance Transaction Category. We add all other fees to the standard Purchase Transaction Category." | Matches |
| Transfer fee | $5 or 5% | "5% of the amount of each transfer." | **Differs**: no $5 minimum |
| Cash advance fee | none | "Either $10 or 5% of the amount of each cash advance, whichever is greater." | Per card |
| Late fee | $30 / $41, repeat within six periods | **"None the first time you pay late. After that, up to $41"**; "This fee will never exceed the Minimum Payment Due that was due immediately prior to the date on which the fee was assessed." | First $0 is an existing value; the repeat fee has no six-period window (new option) |
| Annual fee | $0 | "None" | Matches |
| Penalty rate | 29.99% | "None" | Existing option: none |
| Foreign transaction fee | none | none in the pricing table; only the conversion rate | Matches |
| Rates | — | Prime 17.49%–26.49%, Near Prime 26.49%, cash 28.49%; "Your variable APRs will never be less than zero or higher than 29.99%." Prime is "the highest rate of interest listed as the U.S. Prime rate in the Money Rates section of the online Wall Street Journal (www.wsj.com) on the last business day of the month"; "The APR change will take effect on the first day of the billing period that begins during the same calendar month that the Prime Rate changes." | Variable rates (section 4) |

### The minimum

- **Prime:** "The Minimum Payment Due will be any amount past due plus the greater of: • $35; or • 2% of the New Balance shown on your billing statement; or • • $20, plus any of the following charges as shown on your billing statement: fees for any debt protection product that you enrolled in on or after 2/1/2015; Interest Charges; and Late Fees."
- **Near Prime:** "The Minimum Payment Due will be any amount past due plus the greater of: • $20; or • any past due amount plus the greater of: – 3% of the New Balance shown on your billing statement (excluding any Interest Charges and Late Fee shown on your billing statement); or – $15, plus any of the following charges as shown on your billing statement: fees for any debt protection product that you enrolled in on or after 2/1/2015; Interest Charges, and Late Fees (not to exceed 4% of the New Balance)."
- Both: "The Minimum Payment Due may also include amounts by which you exceed your Account credit line."; "When we calculate the Minimum Payment Due, we may subtract from the New Balance certain fees added to your Account during the billing period."; "The Minimum Payment Due is rounded up to the nearest dollar."

The engine's formula is past due + the larger of (floor, percent × base + interest + late fee). Discover's is a different shape:
- Prime: the largest of a floor, a percent of the balance alone (nothing added), and a smaller fixed amount plus interest and late fees.
- Near Prime: the larger of the percent (of the balance without interest and late fee) and a fixed amount plus interest and late fees, that second term capped at 4% of the balance, with a $20 floor over both. As printed, the past due amount appears twice (before "the greater of" and again inside its second branch); whether it is added twice is unclear.
- "may subtract … certain fees": which fees is not stated.

## 3. The No Preset Spending Limit card

A different kind of account: each purchase goes to a "Pay in Full" balance or a "Pay Over Time" balance.
- "“Pay in Full” means the portion of your total balance that must be paid in full each month and is not subject to interest."
- "“Pay Over Time” means the portion of your total balance that is not required to be paid in full each month, plus applicable interest charges and fees."
- "The Pay Over Time Limit applies to purchase amounts or portions of purchase amounts that are allocated to your Pay Over Time balance."; "We allocate Cash Advances to your Pay in Full balance and not to your Pay Over Time balance."
- "all Interest Charges and late payment Fees must be paid in full each Billing Cycle"
- Interest: "Average Daily Balance (excluding new purchases)"; "Interest Charges begin to accrue from the first day of the Billing Cycle"
- Payments: "We generally apply payments up to your minimum payment first to the Pay in Full balance shown on your Statement then to your Pay Over Time balance with the lowest APR"; "We apply payments to billed balances before applying them to new transactions posted after the Statement closing date."
- $395 annual fee.

The engine has no such account. It would need: a part of the balance that must be paid in full each month (no interest, its own deadline); a limit on the part that may be carried; interest on an average daily balance that leaves out new purchases; interest and late fees that must always be paid. Left out for now: it is one product, and closer to a charge card than to the revolving cards the engine models.

## 4. What the engine has no setting for

1. **The minimum is not in Capital One's agreements.** Only the statement shows it. For a Capital One card, the engine's minimum settings stay a guess unless they are worked out from the account's statements.
2. **Discover's minimum formula** (section 2): a largest-of-three (Prime) or a capped term (Near Prime), the percent of the balance alone, rounded up to the dollar.
3. **Repeat late fee without a window** (Discover): none the first time, then up to $41, with no six-period limit stated.
4. **Variable rates** (as Chase and Citi), with two new timings: Capital One sets them quarterly (Prime on the 25th of the quarter's last month, in effect from the next quarter's first cycle); Discover takes Prime on the last business day of each month, with a 0%–29.99% range.
5. **When interest starts** as the bank chooses (the transaction date, the processing date or the cycle's first day: Capital One's co-branded cards), or from the period in which a transaction posts (Discover).
6. **Available credit after a payment:** Capital One "may delay the availability of credit until we confirm that your payment has cleared"; Discover "may delay increasing your available credit by the amount of any payment that we receive for up to 10 business days". (Chase: up to 15 days.)
7. **Overpayments refused**: Capital One "may reject and return any payment that creates or adds to a credit balance" (as Citi). Credit refunds only on request.
8. **A cash advance limit**: "you may have one credit limit for purchases and a different one for Cash Advances" (Capital One); "We may establish a lower credit line for Cash Advances" (Discover).
9. **A purchase rate by merchant**: Bass Pro Shops and Cabela's charge 9.99% on purchases at those stores and 19.49% to 30.49% on "Other Purchases and Transfers". The engine has one purchase rate.
10. **Promotional plans on the co-branded cards**: "1. Waived Interest Charge—With this offer there are no Interest Charges on your purchases for a specified period. 2. Reduced Rate—With this offer, you will receive a reduced Annual Percentage Rate (APR) on your purchase for a specified period." Both fit the engine's promotional-purchase plan. New: they "are conditioned on your timely payment of at least the required payment amount each Billing Cycle". What a late payment does to the plan isn't said; the law (1026.55) allows ending a promotional rate early only after 60 days late.
11. **Annual fee timing**: first charged on activation or first use; a monthly membership fee is possible.
12. **The No Preset Spending Limit card** (section 3).

## 5. Can the engine represent these cards?

**Capital One, with existing settings:** day basis 365; daily compounding; no minimum interest charge; due date from statements; grace regained after 1 with trailing interest; no grace on cash and transfers; payments lowest rate first up to the minimum, highest rate first above it; credits used by new charges; transfer fee $0; cash fee per card; late fee per card; no penalty rate; no foreign fee; fees into the right balances; charge-off at 180 days; promotional plans (waived interest or a reduced rate) on the co-branded cards. **But not the minimum**: the agreements don't give it.

**Discover, with existing settings:** day basis 365; daily compounding; $0.50 minimum interest; grace after 1; payments above the minimum to the highest rate as of the payment day; fees into the right balances; transfer fee 5% with no flat amount (the flat amount set to $0); cash fee $10 or 5%; first late fee $0; no penalty rate. **Needs a new option** for the minimum formula and for the repeat late fee without a window.

**Unknown:** Capital One's minimum formula and its late fee split; where the minimum part goes on Discover ("at our discretion"); which fees Discover subtracts before the minimum; whether Near Prime adds the past due amount twice; payment cut-off for both.
