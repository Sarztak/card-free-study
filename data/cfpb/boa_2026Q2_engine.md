# Bank of America 2026 Q2 agreements against the card engine

Source: the 21 English agreements in `boa_2026Q2/` (filed 2026 Q2), all Visa or Mastercard cards, four of them secured. For each engine setting (card/DEFAULTS.md): what the agreements say, with the passage it comes from, and whether it matches the engine's default. Then what they contain that the engine has no setting for. First pass, 11 Dec 2026; quotes are word for word from the Markdown files.

The agreement text is the same in all 21 cards except the annual fee sentence (7 cards) and the penalty rate (16 cards); the pricing tables differ in rates and fees.

## 1. Engine settings

### The card

| Setting | Engine default | Bank of America | Status |
|---|---|---|---|
| Day basis | 360 | **365**: "the APR is equal to the DPR multiplied by 365, and the DPR is equal to the APR divided by 365" | **Differs: 365** |
| Compounding | daily | "interest accrues daily and compounds daily on new transactions, and balances remaining from previous billing cycles" | Matches |
| When interest is posted | at the statement | "Interest is calculated and posted to the applicable Purchase, Balance Transfer or Cash Advance balance on the last day of the billing cycle after all other transactions have posted and payments have been allocated." | Matches |
| Statement and due dates | 25 days before the due date | "Your Payment Due Date will be at least 25 days from your statement Closing Date and will fall on the same calendar date each month." | From the statements; same calendar date each month |
| Payment cut-off | 5 PM | "We credit mailed payments as of the date received, if the payment is: (1) received by 5 p.m. local time"; "Payments received after 5 p.m. local time at the remittance address on any day including the Payment Due Date, but that otherwise meet the above requirements, will be credited as of the next day. Credit for any other payments may be delayed up to five days." | **Matches: 5 PM** for mailed payments; other payments may be credited up to five days late (new, section 2) |
| Minimum interest charge | $0 | none | Matches |
| Credit balance | a credit, used by the next transaction | "If you overpay or if there is a credit balance on your account, we will not pay interest on such amounts."; "We reserve the right to refuse any payment if that payment will create, or if the account already has, a credit balance as of the day we receive the payment." | Matches; refusal is new (as Citi and Capital One) |
| Grace: regained after | 1 | **2**: "you will not pay interest for an entire billing cycle on Purchases if you Paid in Full the two previous Grace Period Balances on your account by their respective Payment Due Dates; otherwise, each Purchase begins to accrue interest on its transaction date or the first day of the billing cycle, whichever date is later." | **Differs: 2** (existing option); interest from the later of the transaction date and the cycle's start |
| Paid in full | the statement balance paid by the due date | "“Pay in Full” or “Paid in Full” means payments and credits (excluding credits made in accordance with first-year fee limits or the Military Lending Act) in a billing cycle totaling at least your previous billing cycle's Grace Period Balance." | Payments and credits count, within the cycle |
| Grace by balance | cash and transfers none | "We will begin accruing interest on Balance Transfers and Cash Advances on the transaction date." | Matches |
| Grace amount with plans | plan balances left out, their share counted | "The Interest Saving Balance is your New Balance Total, minus any balances subject to a Custom Pay Plan plus any Custom Pay Plan Payment(s) due" | Matches |
| Promotional balances and grace | the grace amount includes them | "If you revolve your Grace Period Balance to take advantage of a Promotional or Introductory Offer, all transactions and balances, including Purchases (unless subject to a Custom Pay Plan), will be charged interest." | Matches (promotional balances are in the grace amount, so carrying them loses the grace period) |

### Balances subject to interest

Purchases use the average daily balance including new purchases. Transfers and cash advances use an "Average Balance Method" that also counts days before the cycle: "a “Pre-Cycle balance” is a Balance Transfer or a Cash Advance with a transaction date prior to the current billing cycle but with a posting date within the current billing cycle". The engine starts interest on the day a transaction happens, so a transfer or cash advance made at the end of one cycle and posted in the next is charged from its transaction date either way; Bank of America bills those days in the cycle in which it posts. The total is the same; which statement carries it differs (section 2).

### The minimum

"The "Total Minimum Payment Due" is the sum of all past due amounts plus the Current Payment. The Current Payment for each billing cycle includes four amounts: (1) 1.00% of your New Balance Total, except for any new interest charges, any balances subject to a Custom Pay Plan, and any new Late Fee, (2) new interest charges, (3) any new Late Fee (the sum of (1) and (2) and (3) will be rounded down to the nearest dollar and will not be less than $35.00), and (4) any Custom Pay Plan Payment due."

| Setting | Engine default | Bank of America | Status |
|---|---|---|---|
| Floor | $35 | $35 | Matches |
| Percent | 1% | 1% | Matches |
| Percent taken from | balance without this statement's interest and late fee | "your New Balance Total, except for any new interest charges, any balances subject to a Custom Pay Plan, and any new Late Fee" | Matches |
| Added in full | this statement's unpaid interest and late fee | "new interest charges" and "any new Late Fee" | Same open question as Chase: the new late fee billed, or its unpaid part |
| Rounding | to the cent | **"rounded down to the nearest dollar"** | **Differs**: a new option (Citi rounds to the nearest dollar, Discover up) |
| Floor with plan balances | only on ordinary balances, plan shares on top | the floor applies to (1)+(2)+(3); "(4) any Custom Pay Plan Payment due" added after | Matches |
| A cap | the balance | "The Total Minimum Payment Due will not be greater than your New Balance Total" | Matches |
| Returned payments | — | "If a payment is credited to your account but is returned unpaid in a later billing cycle, we will recalculate the Total Minimum Payment Due, the New Balance Total, and the Interest Saving Balance for that billing cycle in which the payment was originally credited." | Returned payments are not modelled |
| Credits | do not count toward the minimum | "A credit is not a payment, and does not count toward the Total Minimum Payment Due each month." | Matches |

### Payments

| Setting | Engine default | Bank of America | Status |
|---|---|---|---|
| The minimum part | lowest rate first | "We will first allocate the amount of your payment equal to the Total Minimum Payment Due to any Custom Pay Plan Payment due, then to the lowest APR balances in turn." | Matches, plan payments first |
| Above the minimum | highest rate first (law) | "Payment amounts in excess of your Total Minimum Payment Due will be applied to balances with higher APRs before balances with lower APRs, and finally to any Custom Pay Plan balances." | Matches; plan balances last |
| Judged on | balances on the payment day | "Payments are allocated to posted balances." | Matches (posted balances on the day) |
| Refunds | — | "if we determine that the credit is associated with a specific transaction or specific balance type (Purchase, Balance Transfer, Cash Advance or Custom Pay Plan), we will apply that credit to the balance associated with that transaction, to the extent such balance equals or exceeds the amount of the credit. Otherwise, credits are applied in a manner similar to payment amounts in excess of the Total Minimum Payment Due each month" | New: a refund to its charge's balance (as American Express) |

### Fees and the penalty

| Setting | Engine default | Bank of America | Status |
|---|---|---|---|
| Late fee, first / repeat | $30 / $41 | "Up to $41" in every pricing table; "If a Late Fee was assessed any time in the prior six billing cycles, then the amount of the Late Fee will be [see the Pricing Information table for fee amount]." The first amount is not given | Repeat $41 within six cycles; first amount not stated |
| No late fee on a small balance | — | **"If your balance is $100 or less on the Payment Due Date, we will not assess a Late Fee."** | New option |
| Late fee capped | at the minimum (law) | "The Late Fee will not exceed the Total Minimum Payment Due immediately prior to assessment of the fee." | Matches |
| Annual fee | $0 | none (14 cards); $59 to $550 (7). "The Annual Fee will be assessed each [month of account opening] if your account is open or if you maintain an account balance, whether or not you have active charging privileges." | Per card |
| Where fees go | late and annual into purchases; a transaction fee into its own balance | "The following fees are assessed as Purchases"; "We will assess the following Transaction Fees to your account in the same category to which the transaction is posted" | Matches |
| Transfer fee | $5 or 5% | "4% to 5%" (10 cards) or "5%" (11), with no flat amount | Per account; no $5 minimum |
| Cash advance fee | none | 5% (ATM, over the counter, same-day online, cash equivalents, wire); 4% to 5% (check and direct deposit) | Per type |
| Foreign transaction fee | none | 3% (9 cards); none (12) | New setting (as Chase, Citi, American Express) |
| Penalty rate | 29.99%, everything after 60 days late | 16 cards: "Up to 29.99%, based on your creditworthiness. This APR will vary with the market based on the Prime Rate. This APR may be applied to new transactions on your account if you: • Make a late payment. How Long Will the Penalty APR apply?: If your APR is increased for this reason, the Penalty APR will apply indefinitely."; 5 cards: "None" | **Differs**: new transactions only, after one late payment, indefinitely (new setting) |

### Rates

All variable: "This index is the highest U.S. Prime Rate as published in the “Money Rates” section of The Wall Street Journal on the last publication day of each month. An increase or decrease in the index will cause a corresponding increase or decrease in your variable rates on the first day of your billing cycle that begins in the same month in which the index is published." The penalty rate "will not exceed 29.99%". Two cash advance rates: one for direct deposit and check cash advances, one for bank cash advances.

"When an interest rate change for new transactions is applied to your account, any existing balances of that type will be identified as Protected Balances on your statement. These Protected Balances generally are kept at their current APR until the balances are paid in full."

## 2. What the engine has no setting for

1. **Rounding the minimum down to the dollar.**
2. **No late fee on a small balance**: none when the balance is $100 or less on the due date.
3. **Penalty rate on new transactions after one late payment, indefinitely** (as Chase, Citi and American Express): with 45 days' notice, "An increased Penalty APR will remain in effect indefinitely." Existing balances keep their rate as Protected Balances.
4. **Interest from the later of the transaction date and the cycle's start** when the grace period is lost (as Discover).
5. **Transfers and cash advances charged in the cycle in which they post**, including days before it ("Pre-Cycle balance").
6. **Custom Pay Plan**: a purchase moved into a plan with a fixed monthly fee ("equal to 1.72% of the initial balance assigned to the Plan"), repaid in equal parts ("a prorated portion of your Plan balance"); its payment is in the minimum and paid first, its balance paid last; left out of the grace amount; "Once created, a Plan cannot be cancelled." The fixed-installment setting needed for the other banks.
7. **Two cash advance rates and a cash credit line**: "The “Cash Credit Line” is that amount you have available for Bank Cash Advances."
8. **Variable rates**: Prime on the last publication day of each month, in effect from the first cycle beginning that month.
9. **Foreign transaction fee**: 3%.
10. **Refunds to the related balance** (as American Express).
11. **Payments other than mailed ones credited up to five days late**; overpayments may be refused (as Citi and Capital One).
12. **Reduced or skipped payments** offered by the bank, for example after a disaster ("MODIFICATIONS TO REQUIRED MINIMUM MONTHLY PAYMENTS"). Not a rule the engine needs; it changes the minimum only when the bank offers it.

## 3. Can the engine represent these cards?

**With existing settings:** day basis 365; daily compounding; interest posted at the statement; no minimum interest charge; 5 PM cut-off; grace regained after 2; no grace on cash advances and transfers; plans left out of the grace amount; a $35 floor and 1% of the balance without new interest and the new late fee, with interest and the late fee added; payments lowest rate first up to the minimum, highest first above it; late fee $41 on a repeat within six cycles, capped at the minimum; fees into the right balances; no penalty rate (5 cards).

**New options:** rounding the minimum down to the dollar; no late fee at or below $100; interest from the later of the transaction date and the cycle's start; refunds to the related balance.

**New settings:** penalty on new transactions after one late payment (16 cards); Custom Pay Plan; variable rates; foreign transaction fee; a cash credit line with its own rates; transactions billed in the cycle they post.

**Unknown:** the first late fee (only "Up to $41"); equal rates; the cut-off for payments other than mail.

**Outside what the engine models:** returned payments and the recalculated minimum; the secured cards' deposit; overdraft protection transfers.
