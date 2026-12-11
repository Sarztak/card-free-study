# Citi 2026 Q2 agreements against the card engine

Source: Citi's 14 own cards in `citi_2026Q2/` (filed 2026 Q2), each a Pricing and Information Table and a Cardmember Agreement. For each engine setting (card/DEFAULTS.md): what Citi's documents say, with the passage it comes from, and whether it matches the engine's default. Then what they contain that the engine has no setting for. First pass, 10 Dec 2026; quotes are word for word from the Markdown files.

Where every card says the same, it says "all 14". Cards are named where they differ.

## 1. Engine settings

### The card

| Setting | Engine default | Citi | From | Status |
|---|---|---|---|---|
| Rate | must be given | Purchase APR a range per card (lowest 16.49%, highest 29.49%; Citi Secured 25.99%); the account's own rate is on its statement | Pricing table | Per account; the range only bounds it |
| Day basis | 360 | **365**: "We multiply each daily balance by its applicable daily periodic rates (each applicable APR divided by 365)" (all 14); the table agrees (penalty up to 29.99%, daily up to 0.08216%) | Interest Calculation | **Differs: 365** |
| Compounding | daily | daily: "including interest accrued on the previous day’s balance. This means that interest is compounded daily" (all 14) | Daily Balance | Matches |
| Statement and due dates | 25 days before the due date | "Your due date is at least 23 days after the close of each billing cycle" (all 14); "A Billing Period is usually 28 – 33 days" | Paying Interest; Definitions | Not stated exactly; from the statements |
| Payment cut-off | 5 PM | "we’ll credit the payment to your Account as of the day we receive it" (all 14); no time given | Payment Instructions | Not stated |
| Minimum interest charge | $0 | **$0.50**: "If you’re charged interest in a Billing Period, but the amount calculated is less than $0.50, we’ll add additional interest to the balance(s) of our choice" (all 14) | Daily Balance; pricing table | **Differs: $0.50** (existing setting) |
| Credit cap | none | none stated | — | Matches |
| Grace: regained after | 1 statement paid in full | **2**: "You also won’t have a grace period on Purchases again until you pay the Adjusted New Balance in full, plus any Citi Flex Plan Payment Amount, by the payment due date 2 Billing Periods in a row" (all 14) | Grace Period on Purchases | **Differs: 2** (existing option) |
| Grace by balance | cash and transfers none | "There’s no grace period on Balance Transfers, Cash Advances, and Citi Flex Loans" (all 14) | Grace Period on Purchases | Matches (Flex Loans: section 2) |
| Grace amount with plan balances | plan balances left out, their share of the minimum counted | "pay the Adjusted New Balance, including any Balance Transfers, plus any Citi Flex Plan Payment Amount, in full by the payment due date"; "Adjusted New Balance – Your New Balance less any Citi Flex Plan balance" (all 14) | Grace Period on Purchases; Definitions | Same idea; the plans are not the engine's (section 2) |

### The minimum

| Setting | Engine default | Citi | Status |
|---|---|---|---|
| Formula | — | "• Any amount past due; plus • Any Overlimit Amount; plus • Any Citi Flex Plan Payment Amount; plus • The greater of: 1. The Adjusted New Balance, if it’s less than $41; 2. $41 if the Adjusted New Balance is at least $41; or 3. 1% of the Adjusted New Balance (rounded to the nearest dollar), plus any billed interest or minimum interest charge, plus any late fee. The Minimum Payment Due is never more than the New Balance." (13); Citi Simplicity: $20, and no late fee | — |
| Floor | $35 | **$41** (13); **$20** (Citi Simplicity) | **Differs** |
| Percent | 1% | 1% (all 14) | Matches |
| Percent taken from | balance without this statement's interest and late fee | the Adjusted New Balance, then interest and late fee added: the **whole balance** less plan balances | **Differs: whole balance** (existing option) |
| Added in full | this statement's unpaid interest and late fee | "any billed interest or minimum interest charge, plus any late fee" | Same question as Chase: the late fee billed, or only its unpaid part |
| Amount over the limit added | no | **yes**: "Any Overlimit Amount" (all 14); "Overlimit Amount – The amount by which your Account balance exceeds your credit limit in any Billing Period" | **Differs: yes** (existing option) |
| Rounding | to the cent | the 1% part "rounded to the nearest dollar" (all 14) | **Differs**: no such option now |
| Floor with plan balances | only on ordinary balances, plan shares on top | Flex Plan balances left out of the Adjusted New Balance; "Any Citi Flex Plan Payment Amount" added on top | Same shape; the plan share is an installment (section 2) |

### Payments

| Setting | Engine default | Citi | Status |
|---|---|---|---|
| The minimum part goes to | lowest rate first | "The Minimum Payment Due is generally applied first to fees, interest and principal in the balance with the lowest APR, then to fees, interest and principal in the balance with the next lowest APR, and so on" (all 14) | Matches, including fees, then interest, then principal within a balance |
| Above the minimum | highest rate first (law) | "we’ll apply the amount over the Minimum Payment Due first to the balance with the highest APR, then to the balance with the next highest APR, and so on" (all 14) | Matches the law |
| Judged on | balances on the payment day | not stated | Not stated |
| Equal rates | in proportion | not stated | Not stated |
| More than everything owed | a credit, used by the next transaction | "We may reject a payment if it’s more than the outstanding Account balance" (all 14); a credit from a refund: "we’ll mail you a check for the amount of the credit balance" | Differs in part (section 2) |

### Fees and the penalty

| Setting | Engine default | Citi | Status |
|---|---|---|---|
| Late fee, first / repeat | $30 / $41 | "The late fee is $30 and, if you make another Late Payment within the next 6 Billing Periods the late fee will be $41" (13); none (Citi Simplicity) | Matches (13) |
| What counts as late | the minimum not paid by the deadline | "if you don’t pay at least an amount equal to the Minimum Payment Due minus any Overlimit Amount by the payment due date" (13) | **Differs**: the amount over the limit doesn't count toward lateness (section 2) |
| Late fee capped at the minimum | yes (law) | "The amount of your late fee will never be higher than your Minimum Payment Due" | Matches |
| Annual fee | $0 | None (8 incl. Costco, "with your paid Costco Membership"), $95 (Strata Premier), $99 (AAdvantage Platinum Select), $350 (AAdvantage Globe), $595 (AAdvantage Executive, Strata Elite, plus authorized user fees) | Per card |
| Cash advance fee | per balance, none by default | "Either $10 or 5% of the amount of each cash advance, whichever is greater" (all 14) | Per card |
| Transfer fee | $5 or 5% | "Either $5 or 5% …" (11); Double Cash, Strata, Strata Student: "Either $5 or 3% of the amount of each transfer, whichever is greater, introductory fee for transfers made within 4 months of account opening. After that, your fee will be either $5 or 5%" | Matches (11); the introductory fee is new (section 2) |
| Where a transaction fee goes | into its own balance | "We add a Balance Transfer fee to the Purchase balance"; "We add a Cash Advance fee to the Cash Advance balance"; "We’ll add any other fees to the balance of our choice" (all 14) | Cash fee matches; the transfer fee goes to the purchase balance |
| Penalty rate | 29.99% | "Up to 29.99%" (13); none (Citi Simplicity) | Matches the default |
| Penalty: when it reaches everything | more than 60 days late | "If we haven’t received your Minimum Payment Due within 60 days after its due date, we may apply the penalty APR to both the existing balances and new Transactions" (13) | Matches |
| Penalty: return | six on time, or a review | "If you make your next six consecutive Minimum Payments Due on time, we’ll stop applying the penalty APR to existing balances and new Transactions"; "We’ll review your Account from time to time" | Matches |
| Penalty on plan balances | applies | not stated | Not stated |

## 2. What the engine has no setting for

**Rates**
1. **Penalty rate on new transactions only, after one late payment.** "If you make a Late Payment and it’s less than 60 days late or you have a Returned Payment, the penalty APR only will apply to new Transactions" (13). Same as Chase.
2. **Variable rates.** "taking the U.S. Prime Rate from The Wall Street Journal (WSJ) two Business Days before the last day of each Billing Period"; "If the U.S. Prime Rate changes, we’ll apply the new variable APR starting from the first day of the Billing Period when we take the U.S. Prime Rate from the WSJ"; "these APRs will not exceed 29.99%". Margins are in the Details table (penalty up to 26.74%). Same idea as Chase, with a 29.99% cap.

**Plans the engine doesn't have**
3. **Citi Flex Plans** (all 14), a fixed-installment plan:
   - Citi Flex Pay: eligible purchases moved into a plan. Interest "from the start of the Billing Period following the Billing Period when you created the Citi Flex Pay".
   - Citi Flex Loan: "Funds provided to you by check or by direct deposit", repaid in the plan, interest from the day posted, no grace.
   - Charged either an APR or a Plan Fee: "A monthly fee of up to 1.72% of each Transaction moved to a Citi Flex Plan".
   - Monthly payment: with an APR, an amortized amount ("Bx (IPAPR/12) / (1-(1+IPAPR/12)-N)"); with a Plan Fee, "dividing the initial Citi Flex Plan balance by the selected repayment period", plus the fee.
   - Left out of the Adjusted New Balance (the 1% and the grace amount); its payment added to the minimum.
   - Paid early by the rule above the minimum when its APR is the highest.
   - Cancelled after three unpaid minimums: "add the balance of any canceled Citi Flex Plan to the Purchase balance, retaining the Citi Flex Plan APR".

   Same new setting as Chase's plans, with two differences: the payment can be amortized with interest, and the plan can be cancelled.
4. **Introductory transfer fee:** 3% for transfers within 4 months of opening, then 5% (Double Cash, Strata, Strata Student). The engine's transfer fee is one value.

**Lateness**
5. **The amount over the limit doesn't count toward being late.** The minimum includes it, but a payment is late only below "the Minimum Payment Due minus any Overlimit Amount". The engine judges lateness (late fee, penalty, past due) on the whole minimum.

**Payments and credit**
6. **Payments larger than the balance may be refused**, and a credit left by a refund is mailed back as a check. The engine keeps every overpayment as a credit.
7. **A cash advance limit:** "Part of this credit limit may be available for Cash Advances, and there may be a limit on the amount of Cash Advances you can take in a given period." The amount is per account.

**Fees**
8. **Foreign transaction fee:** 3% (7 cards), none (7).
9. **Returned Payment fee** "Up to $41" ($30, then $41 within 6 periods; on the future list). No over-limit fee in any of the 14.

## 3. Can the engine represent a Citi card?

**Set up with the existing settings and options:**
- day basis 365; daily compounding; minimum interest charge $0.50;
- statement and due dates, cut-off: the setting, with the values from the account's statements;
- grace regained after 2 statements; no grace on cash advances and transfers;
- minimum: floor $41 (or $20), 1%, taken from the whole balance, interest and the late fee added, past due added, the amount over the limit added;
- payments: the minimum part to the lowest rate, the rest to the highest;
- late fee $30 / $41 (or none), repeat within six periods, capped at the minimum;
- annual fee per card; cash advance fee into the cash balance;
- penalty rate 29.99% (or none) after 60 days, ending after six on time or a review.

**Needs a new option in an existing setting:**
- **Rounding of the minimum:** the 1% part rounded to the nearest dollar.
- **Late fee added to the minimum:** "plus any late fee", the same open question as Chase.
- **Where the transfer fee goes:** the purchase balance (it is the transfer's own balance in the engine).
- **Transfer fee:** an introductory value for the first months after opening.
- **What counts as late:** the minimum less the amount over the limit.

**Needs a new setting** (the first four are the same as for Chase):
- **Penalty rate on new transactions after one late payment** (or a returned payment).
- **Fixed-installment plans** (Citi Flex Pay and Citi Flex Loan), with an amortized payment or a fixed fee, and cancellation after three unpaid minimums.
- **Variable rates**, with a cap (29.99%).
- **Foreign transaction fee.**
- **Overpayments refused, and refund credits mailed back.**
- **A cash advance limit.**

**Unknown from the agreements, so the setting stays a guess:** payment cut-off; whether payments are judged on the statement's balances or on the day; equal rates; which balance gets "other fees" and the minimum interest top-up ("of our choice"); which balance a refund reduces ("We’ll choose how to apply the credit"); the penalty on Flex Plan balances.

**Outside what the engine models:** default and its consequences, returned payments and their fee, authorized users and their fees, offer eligibility ("Balance Transfers and Flex Plans are made available at our discretion").
