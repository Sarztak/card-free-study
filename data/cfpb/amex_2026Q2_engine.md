# American Express 2026 Q2 agreements against the card engine

Source: the 27 agreements in `amex_2026Q2/` (filed 2026 Q2): 18 credit cards in the current layout, 2 older agreements (Blue from American Express and the Morgan Stanley Credit Card, both 2021) and 7 charge cards (Platinum, Gold, Green, Centurion, and the Schwab, Goldman Sachs and Morgan Stanley Platinum cards). For each engine setting (card/DEFAULTS.md): what the agreements say, with the passage it comes from, and whether it matches the engine's default. Then what they contain that the engine has no setting for. First pass, 11 Dec 2026; quotes are word for word from the Markdown files.

Sections 1 to 3 cover the 20 credit cards. The charge cards have their own part (section 4): like Capital One's No Preset Spending Limit card, they are left out of the engine for now.

## 1. The credit cards

### The card

| Setting | Engine default | American Express | Status |
|---|---|---|---|
| Day basis | 360 | **365**, with the daily rate rounded: "A DPR is 1/365th of an APR, rounded to one ten-thousandth of a percentage point." | **Differs: 365**; the rounding of the daily rate is new (section 3) |
| Compounding | daily | "the beginning balance is the previous day's daily balance plus an amount of interest equal to the previous day's daily balance multiplied by the DPR for that balance. This method of figuring the beginning balance results in daily compounding of interest." | Matches |
| A balance below zero | — | "If the daily balance is negative, we treat it as zero."; "If there is a negative balance in any balance on the account at the end of a billing period, that excess credit will be redistributed to other balances in accordance with how we apply payments described above." | Matches (no interest on a credit; a credit moves to other balances) |
| Statement and due dates | 25 days before the due date | "Your Due Date is at least 25 days after the close of each billing period." | From the statements |
| Payment cut-off | 5 PM | "we will credit it to your Account as of the day we receive it, as long as we receive it by the time and in the manner disclosed in your billing statement. If we receive it after that time, we will credit the payment on the day after we receive it." | Same rule; the time is on the statement |
| Minimum interest charge | $0 | none in any table | Matches |
| Grace: regained after | 1 | "Your account enters an Interest Free Period when you pay your New Balance as shown on your statement by the Payment Due Date or your account had no previous balance."; "After you enter an Interest Free Period again, interest may appear on your next billing statement. This reflects interest charged from the beginning of that billing cycle through the date the payment was received." | Matches (1, with trailing interest) |
| Grace by balance | cash and transfers none | "Balance Transfers and Cash Advances will be charged interest from the date of the transaction and do not have an Interest Free Period." | Matches |
| Grace amount with plans | plan balances left out, their share counted | "If you have an active plan created through Plan It, you can enter an Interest Free Period by paying at least the Balance Adjusted for Plans (or Adjusted Balance) by the Payment Due Date." | Matches |

### The minimum

"To calculate the Minimum Payment Due for each billing statement, we start with the highest of: 1. Interest charged on the billing statement plus 1% of the New Balance (excluding any interest, penalty fees, overlimit amount, and plan balances); or 2. 2% of the New Balance (excluding any penalty fees, overlimit amount, and plan balances); or 3. $40. Then we add any penalty fees shown on the billing statement, up to 1/24th of any overlimit amount, any plan payment due, and any amount past due. Your Minimum Payment Due will not exceed your New Balance." (all 20; the older two word it the same)

| Setting | Engine default | American Express | Status |
|---|---|---|---|
| Shape | past due + the larger of (floor, percent × base + interest + late fee) | the largest of three: interest + 1% of the balance without interest, penalty fees, the amount over the limit and plans; 2% of the balance without penalty fees, the amount over the limit and plans; $40. Then penalty fees, past due and plan payments added on top | **Differs**: a largest-of-three, like Discover Prime (section 3) |
| Floor | $35 | $40 | Existing setting |
| Late fee | added in full (unpaid part) | "any penalty fees shown on the billing statement" added after the largest-of-three, not inside the 1% term; penalty fees include the returned payment fee | Same open question as Chase (billed or unpaid); placement differs |
| Amount over the limit | not added (default) | "up to 1/24th of any overlimit amount" | **New option**: a fraction of the amount over the limit |
| Rounding | to the cent | not stated; the example gives "$58.27" | Matches the example |
| Example | — | "Assume that your New Balance is $2,900, interest is $29.57, and you have no active plans, overlimit amount, penalty fees, or amounts past due. 1. $29.57 plus 1% multiplied by ($2,900 minus $29.57) equals $58.27 2. $58 (2% of $2,900) 3. $40 The highest of 1., 2., or 3. is $58.27." | A ready test case |

### Payments

| Setting | Engine default | American Express | Status |
|---|---|---|---|
| The minimum part | lowest rate first | "We apply your payments, up to the Minimum Payment Due, first to any Plan amounts included in your Minimum Payment Due, then to the balance subject to the lowest interest rate, and then to balances subject to higher interest rates." | Matches, plan payments first |
| Above the minimum | highest rate first (law) | "After the Minimum Payment Due has been paid, we apply your payments to the balance subject to the highest interest rate, then to balances subject to lower interest rates, and then to any Plan balances." | Matches; plan balances last |
| Equal rates | in proportion | "We may apply payments and credits within balances, and among balances with the same interest rate, in any order we choose." | Not stated |
| Refunds | — | "In most cases, we apply a credit to the same balance as the related charge. For example, we apply a credit for a purchase to the purchase balance." | New: a refund goes to its charge's balance (section 3) |

### Fees and the penalty

| Setting | Engine default | American Express | Status |
|---|---|---|---|
| Late fee, first / repeat | $30 / $41 | "If we do not receive the Minimum Payment Due by its Payment Due Date, the fee is $29. If this happens again within the next 6 billing periods, the fee is $40. However, the late fee on a billing statement will not exceed the Minimum Payment Due on your prior billing statement." | **Differs: $29 / $40** (existing setting) |
| Annual fee | $0 | none (6 cards) up to $5,000; 13 different amounts | Per card |
| Where fees go | into purchases; a transaction fee into its own balance | "We add fees to a purchase balance, unless we tell you otherwise."; transfer fee: "We will add it to the same balance as the balance transfer."; cash fee: "We will add this fee to the Cash Advance balance." | Matches |
| Transfer fee | $5 or 5% | "Either $5 or 3% of the amount of each transfer, whichever is greater." (6 cards); the others offer no transfers | Existing setting |
| Cash advance fee | none | "Either $10 or 5% of the amount of each cash advance, whichever is greater." | Per card |
| Foreign transaction fee | none | "2.7% of each transaction after conversion to US dollars." (10 of the credit cards); none (10) | New setting (as Chase, Citi) |
| Over-limit | — | "None"; "We may approve charges that cause your Account balance to go over your Credit Limit. If we do this, we will not charge an overlimit fee. If we ask you to promptly pay the amount of your Account balance above your Credit Limit, you agree to do so." | No fee; the minimum adds 1/24th of the amount over |
| Penalty rate | 29.99%, on everything after 60 days late | Prime + 26.74%, capped: "Variable APRs will not exceed 29.99%." Trigger: "We have the right to apply the Penalty APR to new Transactions if: • you do not pay at least the Minimum Payment Due by the Payment Due Date; or • your payment is returned by your bank". No passage on existing balances | **Differs**: new transactions only, after one late payment (new setting, as Chase and Citi) |
| Penalty: return | six on time, or a review | "If the penalty APR is applied, it will apply for at least 6 months. We will review your Account every 6 months after the penalty APR is applied. The penalty APR will continue to apply until you have made timely payments with no returned payments during the 6 months being reviewed." | Same idea, worded as a six-month review |

### Rates

All variable: "Prime Rate means the highest U.S. Prime Rate published in the rates section of The Wall Street Journal on the Closing Date of the billing period."; "When the Prime Rate changes, the resulting changes to variable APRs take effect as of the first day of the billing period during which the Prime Rate has changed. Variable APRs will not exceed 29.99%." Purchase APR Prime + 12.74% to Prime + 21.74% (17 cards); cash Prime + 21.99%.

## 2. The two older agreements (Blue from American Express, Morgan Stanley Credit Card, 2021)

The same minimum, payments and interest as section 1, with one difference in the penalty: "If the penalty APR applies to a balance, it will apply to charges added to that balance 15 or more days after we send you notice." Their late fee is capped at "the Minimum Payment Due" (not the prior statement's). Prime is read "on the Closing Date of the billing period"; "The variable penalty APR will not exceed 29.99%."

They also set terms for convenience checks (not in the 18 current agreements): "If you use a convenience check, we will apply the: ● cash advance APR if you make it payable to cash, to you, or to a bank, brokerage or similar asset account, or to a mortgage or insurance provider. ● purchase APR if you make it payable to a merchant. ● balance transfer APR if you use it to transfer a balance from another creditor." The fee: "This fee is 3% of the transaction, with a minimum of $5." "We will add the fee to the same balance that we add the convenience check transaction to." Interest: "If you use a convenience check and we honor it, we will charge interest beginning as of the date we receive the check. You cannot avoid paying interest on convenience check transactions." The stop-payment fee ("We will charge $29 each time you ask us to stop payment on a convenience check") is check handling, not part of planning (card/DEFAULTS.md).

## 3. What the engine has no setting for

1. **The minimum as a largest-of-three**: interest plus 1% of the balance (without interest, penalty fees, the amount over the limit and plans), 2% of the balance, or $40; penalty fees, past due and plan payments added after. Discover Prime has the same shape with other numbers.
2. **A fraction of the amount over the limit** in the minimum: "up to 1/24th".
3. **A rounded daily rate**: "1/365th of an APR, rounded to one ten-thousandth of a percentage point". The engine divides exactly.
4. **Penalty rate on new transactions after one late or returned payment** (as Chase and Citi), at least 6 months, reviewed every 6 months. The older agreements apply it to charges 15 or more days after the notice.
5. **Plan It**: "When you set up a plan, the purchases or amount will be added to a plan balance and will be subject to a plan fee instead of the APR for purchases." A monthly fee "of up to 1.33%"; "Plans cannot be cancelled after they have been created but you can choose to pay them early by paying the New Balance shown on your most recent billing statement in full. If you pay a plan off early, you will not incur any future plan fees on that plan." Its payment is in the minimum and paid first; above the minimum it is paid last; it is left out of the grace amount. The fixed-installment setting needed for Chase, Citi and the Citi store cards, with a fixed monthly fee (as Chase Pay Over Time).
6. **Refunds to the related balance**: a credit goes to the balance of the charge it refunds, not by the payment order.
7. **Variable rates** (as the other banks): Prime on the statement's closing date, effective from the first day of the period in which Prime changed, capped at 29.99%.
8. **Foreign transaction fee** (as Chase and Citi): 2.7%.
9. **A cash advance limit**: "We may make part of your Credit Limit available for cash advances (Cash Advance Limit)."
10. **A person-to-person limit**: "Your person-to-person transactions may not exceed $2,000 within any 30-day period." Person-to-person transactions are purchases ("A purchase is a charge for goods, services, or person-to-person transactions."), so only the limit is new.
11. **Convenience checks** (the two older agreements, section 2): a check goes into the cash advance, purchase or transfer balance by its payee, with its own fee (3%, at least $5) into the same balance, and interest from the day the check is received, with no grace even when it counts as a purchase.

## 4. The charge cards (left out of the engine for now)

Platinum, Gold, Green, Centurion and the Schwab, Goldman Sachs and Morgan Stanley Platinum cards. Most charges must be paid in full each month; some go to a Pay Over Time balance with its own interest rate.
- "The amount you owe each month is the sum of the following on your billing statement: • The Pay In Full New Balance • Any Pay Over Time and/or Cash Advance Minimum Due • Any Plan Payment Due"
- The Pay Over Time minimum is the highest of $40, 2% of that balance, and a tiered percent plus interest: "a. 1% of the Amount from $0 through $20,000 b. 2% of the Amount from $20,000.01 through $35,000 c. 5% of the Amount from $35,000.01 through $50,000 d. 10% of the Amount above $50,000"
- "For charges or portions of charges that we automatically move from your Pay In Full balance to your Pay Over Time balance on your Closing Date, we charge interest from the day after they are added to your Pay Over Time balance until they are paid."
- Payments up to the minimum go "first to the Pay in Full New Balance"
- The penalty applies "to new transactions in a Pay Over Time balance"; the late fee is charged "If we do not receive the Amount Due (or Minimum Payment Due, if applicable) by the Payment Due Date".

The engine would need the same split as Capital One's No Preset card (a part paid in full each month, a part that may be carried, with its own limit), plus a tiered minimum. Left out for now.

## 5. Can the engine represent these cards?

**With existing settings:** day basis 365; daily compounding; no minimum interest charge; due date from statements; grace regained after 1 with trailing interest; no grace on cash advances and transfers; plans left out of the grace amount; a $40 floor; payments lowest rate first up to the minimum, highest first above it; late fee $29 / $40, capped at the prior minimum; fees into the right balances; transfer fee $5 or 3%; cash fee $10 or 5%; no over-limit fee.

**New options:** the minimum as a largest-of-three with penalty fees added after (shared with Discover Prime); a fraction of the amount over the limit in the minimum; the daily rate rounded to a ten-thousandth of a percent; refunds to the related balance.

**New settings:** penalty on new transactions after one late payment (shared with Chase and Citi); Plan It as a fixed-installment plan with a monthly fee (shared); variable rates; foreign transaction fee; cash advance limit; convenience checks (the older agreements): a fee of their own, and no grace as purchases.

**Unknown:** the payment cut-off time; whether a paid late fee is still added to the minimum ("penalty fees shown on the billing statement"); equal rates ("in any order we choose").

**Left out:** the 7 charge cards (section 4).
