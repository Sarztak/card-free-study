# Barclays 2026 Q2 agreements against the card engine

Source: Barclays' 2 products usable anywhere in `barclays_2026Q2/` (filed 2026 Q2): Barclaycard (Barclays' standard agreement) and Gap Cobrand, each a Cardmember Agreement, a Pricing Supplement and an Addendum. For each engine setting (card/DEFAULTS.md): what the documents say, with the passage it comes from, and whether it matches the engine's default. Then what they contain that the engine has no setting for. First pass, 11 Dec 2026; quotes are word for word from the Markdown files.

The two agreements are the same except for the pricing, Gap's arbitration terms naming The Gap, Inc., and one printed difference: Barclaycard says the daily rate is "1/165th" of the APR, Gap "1/365th" (see the day basis). Residents of Iowa at account opening get other terms: a monthly rate on an average daily balance (OPTION 2 of the Addendum) and lower late and returned payment fees.

## 1. Engine settings

### The card

| Setting | Engine default | Barclays | Status |
|---|---|---|---|
| Day basis | 360 | **365**: "“Daily Periodic Rate” or “DPR” means the applicable APR divided by 365." Barclaycard's rate section prints "The applicable DPRs/MPRs on your Account equal 1/165th (or 1/12th for residents of Iowa at the time of Account opening)"; Gap's has "1/365th", and Barclaycard's own rates agree with 365 ("Prime Rate plus a margin from 10.74%" with "a current DPR of 0.0479%": 17.49% / 365) | **Differs: 365**; "1/165th" is a misprint |
| Compounding | daily | "We add any interest calculated on the previous day’s balance. (This means interest is compounded daily)." | Matches (Iowa: section 2) |
| A credit balance | not charged interest | "A credit balance is treated as a balance of zero."; "If you overpay or if there is a credit balance on your Account, we will not pay interest on such amounts." | Matches |
| Statement and due dates | 25 days before the due date | "Your due date is at least 23 days after the close of each billing cycle." | From the statements |
| A statement | every cycle | "At the end of each monthly billing cycle a statement will be mailed or delivered to you if your Account has a debit or credit balance of more than $1.00 or if interest or a fee has been imposed." | **New**: no statement, so no minimum, for a balance of $1 or less with no interest or fee |
| Payment cut-off | 5 PM | "Payments that comply with the requirements specified on or with your monthly billing statement, including the time of receipt, will be credited as of the business day they are received." The time is on the statement | Not stated |
| Minimum interest charge | $0 | "If you are charged interest, the charge will be no less than $0.50 - $1.00" (Barclaycard); "$2.00" (Gap) | **Differs** (existing setting) |
| Grace: regained after | 1 | "You won’t pay interest on Purchases that are subject to interest (excluding Barclays Easy Pay Offers) if you pay those Purchases plus any monthly Barclays Easy Pay Payment Amount in full by the Payment Due Date shown on your statement each and every billing cycle (“Grace Period”)." Trailing interest: "When Purchases (excluding Barclays Easy Pay Offers) that were charged interest in a billing cycle are paid in full in the next billing cycle, the interest charges for that second billing cycle will include interest charged from the beginning of that billing cycle to the date the payment was received." | Matches: back after 1, with trailing interest |
| Grace by balance | cash and transfers none | "There is no Grace Period on Balance Transfers and Cash Advances. This means you will pay interest on Balance Transfers and Cash Advances from the transaction date." | Matches |
| Grace amount with plans | plan balances left out, their share counted | "balances that are subject to promotional 0% APR Balance Transfer offers in the next billing cycle, balances that are subject to promotional 0% APR Purchase offers in the next billing cycle, Deferred Financing Purchase balances that do not expire in the next or the following billing cycle, and Barclays Easy Pay Offers are excluded from the amount you must pay in full each month to get a Grace Period on Purchases"; "you must still pay by the Payment Due Date any part of these balances that is included in the Minimum Payment Due" | Matches for plans; promotional and deferred balances are left out too (as Citi's store cards) |
| When interest starts | the day of the transaction | purchases "from the date they’re posted to your Account"; transfers and cash advances "from the transaction date. For Balance Transfers, the transaction date is generally the day we send the Balance Transfer to the payee." | Matches for transfers and cash; purchases from the posting date (the engine has no posting delay) |
| Where fees go | late and annual into purchases; a transaction fee into its own balance | "“Balance Transfer” includes the Transaction Fees associated with any Balance Transfer."; "“Cash Advance” includes the Transaction Fees associated with any Cash Advance or any Cash Equivalent."; "Foreign Transactions and the Transaction Fees associated with any Foreign Transaction are considered Purchases for interest calculation purposes."; "Purchases include Foreign Transactions, Account Fees and any adjustments associated with any Purchase." | Matches |
| Cash equivalents | — | "Cash Equivalents and the Transaction Fees associated with any Cash Equivalent are considered Cash Advances for interest calculation purposes." | A cash advance (an input) |
| Checks | — | "Balance Transfer Checks and Cash Advance Checks are subject to the same rate and other terms under this Agreement as Balance Transfers and Cash Advances, respectively."; the same fees: "Balance Transfer Checks and Cash Advance Checks are subject to the same Transaction Fee as Balance Transfers and Cash Advances, respectively." | Matches: a check is a transfer or a cash advance |
| Rates | — | Barclaycard purchases and transfers "17.49% to 34.99% APR", cash "29.74% to 34.99% APR"; Gap "33.24% APR" for all three | Per account |

### The minimum

"(1) If the Statement Balance is less than $29-$30, the Minimum Payment Due equals the Statement Balance shown on your monthly statement. (2) If the Statement Balance is $29-$30 or more, the Minimum Payment Due equals the greater of $29-$30 or the total of: 1% of the Principal Balance (defined below), Any interest charges billed on the monthly statement (excluding any interest charges that accrued on a deferred interest balance that ended during the billing cycle covered by the statement), Any Minimum Interest Charge, Any Returned Payment Fee, and Any Late Payment Fee." "The “Principal Balance” equals the Statement Balance on your monthly statement minus any Barclays Easy Pay Balances and minus any interest charges, Minimum Interest Charge, Returned Payment Fee, and Late Payment Fee that is incurred during the current billing cycle." (Barclaycard; Gap: "$30")

| Setting | Engine default | Barclays | Status |
|---|---|---|---|
| Floor | $35 | "$29-$30" (Barclaycard, the amount per account); "$30" (Gap) | Existing setting |
| Percent | 1% | 1% | Matches |
| Percent taken from | balance without this statement's interest and late fee | the Principal Balance: without this cycle's interest, minimum interest charge, returned payment fee and late fee, and without plan balances | Matches the default (the returned payment fee too, which the engine doesn't charge) |
| Added in full | this statement's unpaid interest and late fee | interest billed, the minimum interest charge, the returned payment fee and the late fee; not the interest from a deferred interest balance that ended in the cycle | Matches for what the engine charges; the deferred interest exception is new |
| Past due | added | "If we so elect, your Minimum Payment Due may also include any amount that, at the time of billing, is past due and/or over your credit line." | Differs: at the bank's choice |
| Amount over the limit added | no | at the bank's choice, as above; on accounts with no preset spending limit always: "If we authorize these charges, you must pay, with your Minimum Payment Due, the amount by which your balance exceeds your revolving credit line" | Existing option (yes) for the no-preset accounts; otherwise not stated |
| Plans | plan shares on top | "your Minimum Payment Due will include: Any Barclays Easy Pay Payment Amount(s) for that cycle, and Any past due Barclays Easy Pay Payment Amount(s)." | Matches |
| Rounding | to the cent | not stated for the minimum; plan payments "are rounded up to the next cent" | Not stated |
| Below the floor | the whole balance | "If the Statement Balance is less than $29-$30, the Minimum Payment Due equals the Statement Balance" | Matches |

### Payments

| Setting | Engine default | Barclays | Status |
|---|---|---|---|
| The minimum part | lowest rate first | "Payments up to the minimum payment will be applied at our discretion, including to lower APR balances first." Plan payments first: "that portion of your minimum payment attributable to your monthly Barclays Easy Pay Payment Amount will be applied first to your Barclays Easy Pay Balances" | Matches the default (the bank may choose otherwise); plans first |
| Plans in the order | — | "If more than one Barclays Easy Pay Plan is on the Account, payments will first be allocated to the first Barclays Easy Pay Plan created on the Account." | New: the oldest plan first |
| Above the minimum | highest rate first (law) | "we will allocate any amount over your minimum payment to the highest APR balances first" | Matches |
| Payments not as instructed | — | "There may be a delay of up to five (5) days in crediting payments that are not made in accordance with those instructions." | As Wells Fargo (section 2) |
| Returned payments | — | "For each such amount we create a new transaction at the then current applicable rate for Purchases, Cash Advances, and Balance Transfers, respectively, and add that transaction to your account as of the date the original payment was first credited to your Account." | Returned payments are on the to-come list |
| Credit held after a payment | — | "your available credit may not be immediately increased by the amount of the payment for up to seven (7) days after the payment posts to the account" | Not part of planning yet (to come) |

### Fees and the penalty

| Setting | Engine default | Barclays | Status |
|---|---|---|---|
| Late fee, first / repeat | $30 / $41 | "this fee will not exceed $41. If you have not been assessed a late fee in the 6 preceding billing cycles, this fee will not exceed $30." Iowa: "the fee generally will be the amount of the applicable Minimum Payment Due or $30, whichever is less" | **Matches: $30 / $41** |
| Late fee capped at the minimum | yes (law) | "the fee generally will not exceed the amount of the applicable Minimum Payment Due" | Matches |
| Annual fee | $0 | "$0 to $1,199" (Barclaycard); "$0" (Gap). "If your account has an Annual Fee, generally it will be billed at account opening and every twelve months thereafter." | Per account; timing matches |
| Transfer fee | $5 or 5% | "Either $5 - $10 or 3% - 5% of the amount of each transfer, whichever is greater." (Barclaycard); "Either $5 or 5%" (Gap) | Matches Gap; Barclaycard per account |
| Cash advance fee | none | "Either $10 or 5% of the amount of each cash advance, whichever is greater" | Per card |
| Foreign transaction fee | none | "0% - 3% of each transaction in U.S. dollars." (Barclaycard); "3%" (Gap) | New setting (as other banks) |
| Penalty rate | 29.99% | none in either Pricing Supplement | Existing option: none |

### Rates

"The “Prime Rate” used in determining the APRs in each billing cycle will be the highest rate published in the Money Rates column of The Wall Street Journal on the last business day of each month. An increase or decrease in the Prime Rate will cause a corresponding increase or decrease to your variable rates on the first day of the billing cycle that begins in the same month in which the applicable Prime Rate is published." "(Maximum APR 34.99%)".

## 2. What the engine has no setting for

1. **Iowa residents' method** (OPTION 2): "We then multiply each average daily balance by the applicable MPR. This gives us the interest for that Balance Type that billing cycle. This amount is added to the applicable Type of Balance on the last day of the billing cycle." A monthly rate (APR / 12) on the average daily balance: interest does not compound within the cycle and does not depend on the cycle's length.
2. **No statement for small balances:** none when the balance is $1 or less and no interest or fee was charged.
3. **Interest on purchases from the posting date,** not the transaction date.
4. **Deferred interest left out of the minimum** in the cycle a deferred interest balance ends.
5. **Past due and over-limit amounts in the minimum at the bank's choice** ("If we so elect"); always for the amount over the revolving credit line on accounts with no preset spending limit.
6. **Barclays Easy Pay plans:** "Required Plan payments during the Plan term are designed to pay the Plan balance in full at the end of the Plan term if all of the scheduled payments are made on-time." Two kinds:
   - a promotional APR, its payment worked out with "the amount of projected interest that would accrue on the Plan Purchase Balance during the Plan term at the applicable promotional APR";
   - a monthly fixed fee of up to 1.72% of the purchase, fixed when the plan starts.

   Each plan's balance is "divided by the number of months in the Plan repayment period and are rounded up to the next cent". A plan is taken out of the purchase balance from the first day of the cycle it is enrolled in, or from the purchase date if bought and enrolled in the same cycle. Plan payments are paid first, oldest plan first. The plan is left out of the grace amount. This is the fixed-installment setting needed for the other banks.
7. **Variable rates:** Prime on the last business day of each month, effective from the first day of the cycle that begins in that month; capped at 34.99%.
8. **Foreign transaction fee** (up to 3%).
9. **A cash advance limit:** "We may designate that only a portion of your credit line is available for Cash Advances."
10. **Skip or reduced payments:** "From time to time, we may let you skip or reduce one or more monthly payments during a year (interest will continue to accrue) or offer you other special features." As U.S. Bank.
11. **Payments credited late** when not made as instructed: up to five days.

## 3. Can the engine represent these cards?

**With existing settings:** day basis 365; daily compounding; a minimum interest charge; grace regained after 1 with trailing interest; no grace on cash advances and transfers; plans left out of the grace amount; a $29-$30 floor, 1% of the balance without this cycle's interest and fees, interest and fees added in full, the whole balance below the floor; plan payments in the minimum and paid first; highest rate first above the minimum; late fee $30 / $41 capped at the minimum; fees into the right balances; transfer fee $5 or 5% (Gap); cash fee $10 or 5%; no penalty rate.

**New options:** no statement for a balance of $1 or less; interest on purchases from the posting date; deferred interest left out of the minimum when its balance ends; the oldest plan paid first; promotional and deferred balances left out of the grace amount (shared with Citi's store cards).

**New settings:** Easy Pay as a fixed-installment plan, with a promotional rate or a fixed monthly fee (shared); variable rates; foreign transaction fee; cash advance limit; skip payment offers (shared with U.S. Bank); the Iowa method (a monthly rate on the average daily balance).

**Unknown:** the payment cut-off time (on the statement); how the minimum is rounded; whether the bank adds past due amounts to the minimum.

**Not part of planning** (card/DEFAULTS.md): returned payments (to come); credit held after a payment (to come).
