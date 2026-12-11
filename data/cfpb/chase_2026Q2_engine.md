# Chase 2026 Q2 agreements against the card engine

Source: the 24 English Chase agreements in `chase_2026Q2/` (filed 2026 Q2). For each engine setting (card/DEFAULTS.md): what Chase's agreements say, with the passage it comes from, and whether it matches the engine's default. Then what the agreements contain that the engine has no setting for. First pass, 10 Dec 2026; quotes are word for word from the Markdown files.

Where every agreement says the same, it says "all 24". Codes are named where they differ.

## 1. Engine settings

### The card

| Setting | Engine default | Chase | From | Status |
|---|---|---|---|---|
| Rate | must be given | Purchase APR a range per product (lowest 16.74%, highest 28.24%); the account's own rate is on its statement | Rates table, Purchase APR | Per account; the range only bounds it |
| Day basis | 360 | **365**: "To get the daily interest rate for each type of transaction we divide the APR by 365" (all 24); the footnotes agree (29.99% → daily 0.08217%) | Interest Charges | **Differs: 365** |
| Compounding | daily | daily: "We take the beginning balance for each day and add - any interest charge from the prior day (known as compounding of interest)" (all 24) | Interest Charges | Matches |
| Statement and due dates | 25 days before the due date | "Your due date will be a minimum of 21 days after the close of each billing cycle" (all 24); the actual gap isn't stated | Paying Interest | Not stated; from the statements |
| Payment cut-off | 5 PM | "The monthly statement also explains when the payment must reach us"; later payments "credited on the next business day" (all 24) | Payment Due Date | Not stated; from the statement |
| Minimum interest charge | $0 | "None" (all 24) | Rates table | Matches |
| Credit cap | none | none stated; see Credit balances in section 2 | Credit Balances | Matches (no cap) |
| Grace: regained after | 1 statement paid in full | "You can regain the benefit of the interest-free period by paying your New Balance or Interest Saving Balance by the due date and time" (all 24) | Interest-Free Period | Matches (1); the trailing interest it describes is in section 2 |
| Grace by balance | cash and transfers none | "Balance Transfers, Checks and Cash Advances do not have an interest-free period" (22; COL00094 and 098 lack this bullet) | Interest-Free Period | Matches |
| Grace amount with plan balances | plan balances left out, their share of the minimum counted | "Interest Saving Balance": paid in full by the due date keeps purchases interest-free; "If your Interest Saving Balance for any billing cycle is less than your minimum payment due, your Interest Saving Balance amount will reflect your minimum payment due" (all 24). What it leaves out is named only through Flexible Financing Offers (My Chase Loan, Chase Pay Over Time): "you can pay those balances over time based on their offer terms and still avoid additional interest charges on new purchases" | Interest Saving Balance; Flexible Financing Offers | Same idea; the plans it applies to are not the engine's (section 2). Whether Amazon's promotional balances are left out of it isn't stated |

### The minimum

| Setting | Engine default | Chase | Status |
|---|---|---|---|
| Formula (all 24) | — | "(1) any past-due amounts; PLUS (2) any special payment obligations in connection with Flexible Financing Offers …; PLUS (3) the larger of: (a) $40 (or total amount you owe if less than $40); or (b) the sum of: (i) 1% of the new balance (excluding any Flexible Financing Offer balances …), PLUS (ii) any periodic interest charges and late fees we have billed you on the statement" | — |
| Floor | $35 | **$40** (23); $35 (COL00067, Amazon) | **Differs** |
| Percent | 1% | 1% (all 24) | Matches |
| Percent taken from | balance without this statement's interest and late fee | "1% of the new balance", then interest and late fees added: the **whole balance** (interest and late fee counted twice) | **Differs: whole balance** |
| Added in full | this statement's unpaid interest and late fee | "any periodic interest charges and late fees we have billed you on the statement" | Matches what is added; whether a paid late fee is still added isn't stated |
| Amount over the limit added | no | not in the formula; but "You also agree to pay amounts in excess of your credit access line when billed to your monthly statements or sooner if we ask" (18; the other 6 say "overlimit amounts") | Unclear: billed separately, not as part of the minimum |
| Rounding | to the cent | not stated | Not stated |
| Floor with plan balances | only on ordinary balances, plan shares on top | Flexible Financing balances excluded from the 1% and their payment obligations added on top; Amazon's Equal Pay installment "added to your minimum payment due each month" | Same shape; the plan share is a fixed installment, not a percent (section 2) |

### Payments

| Setting | Engine default | Chase | Status |
|---|---|---|---|
| The minimum part goes to | lowest rate first | "we apply your minimum payment first to (a) the monthly obligation for any Flexible Financing Offer balances … and then to (b) the balance on your monthly statement with the lowest APR" (all 24; COL00040 without "generally") | Matches, after the plan obligations (section 2) |
| Above the minimum | highest rate first (law) | "would generally then be applied to the balance on your monthly statement with the highest APR first" (all 24) | Matches the law |
| Judged on | balances on the payment day | **"We apply payments to balances on your monthly statement before being applied to new transactions posted to your account after the statement date"** (all 24) | **Differs: the statement's balances first** (the engine's other option) |
| Equal rates | in proportion | not stated ("We may combine different transaction types that have the same daily interest rates" is about computing interest) | Not stated |
| More than everything owed | a credit, used by the next transaction | "we will apply any credit balance to new charges on your Account" (all 24) | Matches; the refund rules are in section 2 |

### Fees and the penalty

| Setting | Engine default | Chase | Status |
|---|---|---|---|
| Late fee, first / repeat | $30 / $41 | "A single violation of each type will not exceed $29. However, if another violation of the same type occurs within six monthly billing periods we will charge up to the maximum fee": **$29 / $40** (22); $28 / $39 (COL00067); none (COL00058) | **Differs** |
| Late fee capped at the minimum | yes (law) | "The Late Payment and Return Payment fees will not exceed the related minimum payment that was due" | Matches |
| Annual fee | $0 | $0 (8), $95 (5), $550 (1), ranges up to $795 (5); "added to your purchase balance" (all 24) | Per product; placement matches (into A) |
| Cash advance fee | per balance, none by default | "Either $10 or 5% of the amount of each transaction, whichever is greater" (22); 4% (COL00067); none (COL00058) | Per product |
| Transfer fee | $5 or 5% | "Either $5 or 5% …" (23); 4% (COL00067) | Matches (except COL00067) |
| Where a transaction fee goes | into its own balance | not stated; fees join "the daily balance for each type of transaction" without saying which type | Not stated |
| Penalty rate | 29.99% | "Up to 29.99%" (23); none (COL00058) | Matches the default |
| Penalty: when it reaches everything | more than 60 days late | "If we do not receive the Minimum Payment within 60 days of the date and time that it is due … the Penalty APR will apply to all existing balances on your account and new transactions" (all 24) | Matches |
| Penalty: return | six on time, or a review | "If you make six consecutive minimum payments when due beginning with your first payment due after we apply the Penalty APR, then the Penalty APR will no longer apply"; "we will review your account from time to time" | Matches |
| Penalty on plan balances | applies | not stated for Amazon's promotions or the Flexible Financing plans | Not stated |

## 2. What the engine has no setting for

**Rates**
1. **Penalty rate on new transactions only, after one late payment.** "If you fail to make a Minimum Payment … but you make the payment within 60 days of that due date, we may apply the Penalty APR. We also may apply the Penalty APR if you make a payment to us that is returned unpaid. In either instance, the Penalty APR will apply to new transactions." The engine leaves this out (DEFAULTS: "bank-chosen triggers would plug in here"); Chase states the trigger. The law adds 45 days' notice and protects what was owed before (1026.9(g), 1026.55(b)(3)).
2. **Variable rates.** "a margin to the highest U.S. Prime Rate published … two business days … before the closing date"; "Any new rate will be applied as of the first day of your billing cycle during which the Prime Rate has changed." Margins are in the footnotes (purchase 12.49%–20.99%, cash 21.74%, penalty up to 26.99%; maximum 29.99%).

**Plans the engine doesn't have**
3. **Fixed-installment plans** (Flexible Financing Offers):
   - Chase Pay Over Time: equal monthly payments over a set period; "subject to either interest not to exceed the Purchase APR … or a fixed monthly Chase Pay Over Time Fee, but not both". A fixed monthly fee instead of interest is new.
   - My Chase Loan: cash deposited to a bank account, at its own APR, repaid over a set number of billing periods; "not Cash Advances or Balance Transfers".
   - Amazon Equal Pay: 0% "divided equally over" 6 to 48 "billing cycles and added to your minimum payment due each month".

   Common to all three: the monthly obligation is part of the minimum and is paid first; the balance is left out of the 1% and of the Interest Saving Balance. The engine's plans (deferred, promotional, transfer) are paid by a percent, not a fixed installment.
4. **Promotional plans longer than the engine allows.** Amazon Special Financing: "0% APR on Amazon.com purchases for 6 … 48 months. After that, your standard Purchase APR … will apply." This is the engine's promotional plan (waived, not deferred: "any remaining amount after the promotion ends will accrue interest at your standard Purchase APR"), but the engine's plan length is 6 to 24 months. Also: not on purchases under $50. Disney: 0% for 6 months on qualifying packages, "Provided that no payment on your account is past due at the time of purchase".

**Interest timing**
5. **Trailing interest when grace comes back.** "After you enter an interest-free period again, interest charges on purchases may still appear on your next billing statement. This reflects interest charged from the beginning of that billing cycle through the date that your payment for the prior billing statement was received." (22; missing in COL00094 and 098.) To check against how the engine's grace window settles.
6. **When charges start earning interest.** Purchases, transfers, cash advances and My Chase Loans from "the date of the transaction"; cash advance and transfer checks from "the date the payee deposits the check"; fees "either on the date of a related transaction, the date they are posted to your account, or the last day of the billing cycle, whichever we may choose". The engine starts everything on the day it happens.

**Payments and credit**
7. **Available credit after a payment.** "it may take up to 15 days to restore available credit on your account."
8. **Credit balance refunds.** "If a credit balance remains on your account for 6 months and the amount is $1 or more, we will automatically refund it to you. If your credit balance is less than $1, it will be removed from your account but we will send the credit balance to you if you ask us to do so."

**Fees**
9. **Foreign transaction fee:** none (16), up to 3% (5), 3% (3); "a percentage of the U.S. Dollar amount of the transaction".
10. **Return Payment fee** (up to $40; on the future list) and **Return Check fee** (none in all 24 tables).
11. **Over-the-credit-limit fee:** only in the six "Credit Limit" agreements, and "None" in all six.

## 3. Can the engine represent a Chase card?

The question is not whether Chase uses the engine's defaults, but whether a card under these agreements can be set up in the engine, within what the engine models (not delinquency beyond the penalty and charge-off, not returned payments, not changes to the terms).

**Set up with the existing settings and options** (a different value or option, nothing new):
- day basis 365; daily compounding; minimum interest charge $0;
- statement and due dates, cut-off: the setting, with the values from the account's statements;
- grace regained after 1 statement; no grace on cash advances and transfers;
- minimum: floor $40 or $35 ("or total amount you owe if less" is the engine's rule), 1%, taken from the whole balance, interest added in full, past due added, no amount over the limit;
- payments: the minimum part to the lowest rate, the rest to the highest, judged on the statement's balances first;
- credits used on new charges;
- late fee $29 / $40 (or $28 / $39, or none), repeat within six periods, capped at the minimum;
- annual fee into the purchase balance; cash advance and transfer fees as per-balance fees;
- penalty rate 29.99% (or none) after 60 days, ending after six on time or a review;
- Amazon Special Financing as a promotional plan (0% then the purchase rate, nothing charged back);
- trailing interest: the engine already charges interest from the cycle's start to the payment day when grace comes back, and none on new purchases after it (to confirm with a test).

**Needs a new option in an existing setting:**
- **Promotional plan length:** Amazon offers up to 48 months; the engine allows 6 to 24.
- **Late fee added to the minimum:** Chase adds "late fees we have billed you on the statement"; the engine adds only the part still unpaid (decided 9 Dec, from Bank of America's wording). A Chase card whose late fee was paid before the statement may still have it added. Needs an option: the unpaid part, or every late fee charged in the period. (Not certain: the wording allows either reading.)

**Needs a new setting:**
- **Penalty rate on new transactions after one late payment** (or a returned payment), with what was owed before kept at the old rate.
- **Fixed-installment plans** (Chase Pay Over Time, My Chase Loan, Amazon Equal Pay): a balance repaid in a fixed number of equal monthly payments, its monthly obligation added to the minimum and paid first, left out of the 1% and of the amount that keeps grace; charged interest at its own rate, or a fixed monthly fee instead of interest.
- **Variable rates:** each rate as Prime plus a margin, a change applying from the first day of the cycle in which Prime changed.
- **When a fee starts earning interest:** the transaction date, the posting date, or the last day of the cycle (Chase: "whichever we may choose"); the engine starts it on the day charged.
- **Available credit after a payment:** restored up to 15 days later; the engine restores it at once.
- **Credit balance refunds:** refunded after 6 months if $1 or more; under $1, removed but sent on request.
- **Foreign transaction fee:** a percent on transactions in another currency (needs transactions marked as foreign).

**Unknown from the agreements, so the setting stays a guess:** where a transaction fee goes; equal rates; rounding; how the penalty and the Interest Saving Balance treat plan balances; whether an amount over the limit is part of the minimum.

**Outside what the engine models:** default and its consequences, returned payments and their fees, the over-limit fee (None where printed), offer eligibility (Amazon's $50 minimum, Disney's no-past-due condition: whether a purchase gets the plan is an input, not a rule).
