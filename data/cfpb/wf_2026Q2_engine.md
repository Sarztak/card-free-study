# Wells Fargo 2026 Q2 agreements against the card engine

Source: the 13 English agreements in `wf_2026Q2/` (filed 2026 Q2), all Visa or Mastercard cards. For each engine setting (card/DEFAULTS.md): what the agreements say, with the passage it comes from, and whether it matches the engine's default. Then what they contain that the engine has no setting for. First pass, 11 Dec 2026; quotes are word for word from the Markdown files.

The agreement text is the same across the 13 cards except: the network named (Visa or Mastercard), the Purchase Plan (One Key, One Key+) and Split Pay (Attune) passages, and the pricing addendum's rates and fees.

## 1. Engine settings

### The card

| Setting | Engine default | Wells Fargo | Status |
|---|---|---|---|
| Day basis | 360 | **365**: "We calculate it by dividing each applicable APR by 365." | **Differs: 365** |
| Compounding | daily | "Add any new transactions and other charges, including interest that accrued on the previous day’s balance (interest compounds daily)." | Matches |
| A credit balance | not charged interest | "We treat any daily balance that has a credit as zero." | Matches |
| Statement and due dates | 25 days before the due date | "Your Payment Due Date is at least 25 days from the statement’s closing date." | From the statements |
| Payment cut-off | 5 PM | mailed: "The day we receive the payment" if received by 5:00 p.m., otherwise "The day after we receive the payment"; online: "The cutoff time that we share with you when you make your payment" | **Matches: 5 PM** for mailed payments; online cut-off not stated |
| Minimum interest charge | $0 | **$1.00**: "If you are charged interest, the charge will be no less than $1.00." (all 13) | **Differs: $1** (existing setting) |
| Grace: regained after | 1 | "You can avoid paying interest on new Purchases by paying your entire New Balance by the Payment Due Date on each Billing Cycle’s statement." No rule for getting it back | Taken as 1; not stated |
| Grace by balance | cash and transfers none | "However, you must always pay interest on Cash Advances and Balance Transfers." | Matches |
| Grace amount with plans | plan balances left out, their share counted | "Adjusted balance is defined as the New Balance, minus remaining balances left in Purchase Plan(s), plus the current cycle monthly payments for each Purchase Plan." (Split Pay the same) | Matches |
| When interest starts | the day of the transaction | "For most transactions: We charge interest beginning on the date you make the transaction on your Account. ◦ For fees: We charge interest beginning on the Billing Cycle’s first day after the previous Billing Cycle in which the fee posted to your Account." | Transactions match; **fees differ**: no interest in the cycle a fee posts (as Chase) |
| Late fee in the balance | from the day charged | "This beginning balance includes any unpaid fees from the previous Billing Cycle and any late fees that we charged you during the current Billing Cycle." | **Differs**: a late fee charged during a cycle counts from that cycle's first day |
| Where a transfer goes | its own balance | "Purchases and Balance Transfers: We add these amounts to the Purchase balance on the transaction date that your statement shows." | Same rate, so the same interest; transfers stay without grace |
| SUPERCHECKS | — | "SUPERCHECKS will post as a Balance Transfer. They will include transaction fees and interest." | Matches: a check is a balance transfer, with the transfer fee and rate |

### The minimum

"Your Minimum Payment includes any amount past due plus whichever of the following amounts are greater: ◦ 1% of the New Balance on your billing statement plus the total we bill you during the Billing Cycle for interest and any of these fees: • Annual • Late • Rush plastic We round your Minimum Payment amount up to the next highest whole dollar amount. ◦ $25.00 or the Account’s entire balance if the New Balance is less than $25.00 In addition, you must pay any amount that is over your Account’s Credit Limit. However, we do not include this amount in your Minimum Payment."

| Setting | Engine default | Wells Fargo | Status |
|---|---|---|---|
| Floor | $35 | $25 (or the whole balance if less) | Existing setting |
| Percent | 1% | 1% | Matches |
| Percent taken from | balance without this statement's interest and late fee | "1% of the New Balance": the whole balance, with interest and fees in it | **Differs: whole balance** (existing option) |
| Added in full | this statement's unpaid interest and late fee | interest and the annual, late and rush fees billed in the cycle | **Differs**: the annual fee is added in full too; the late fee billed, not its unpaid part |
| Rounding | to the cent | "up to the next highest whole dollar amount" | **Differs**: rounded up (as Discover) |
| Amount over the limit | not added (default) | must be paid, but "we do not include this amount in your Minimum Payment" | Matches the default; that it must still be paid is new (section 2) |
| Plans | plan shares on top | "Any Purchase Plan(s) monthly payments (which includes Purchase Plan(s) Fees) are then added to the above minimum payment." | Matches |
| Credits | do not count toward the minimum | "you cannot pay your Minimum Payment with credits, such as refunds for returned Purchases" | Matches |

### Payments

| Setting | Engine default | Wells Fargo | Status |
|---|---|---|---|
| The minimum part | lowest rate first | "Generally, we process your Minimum Payment in the following order: a. Lower APR balances (such as Purchases) b. Higher APR balances (such as Cash Advances)" | Matches |
| Above the minimum | highest rate first (law) | "we apply the excess first to the higher APR balances and then to lower ones" | Matches |
| Judged on | balances on the payment day | **"We do so based on the balances in your last billing statement."** | **Differs**: the statement's balances (existing option) |
| Plans in the order | — | not stated | Not stated |
| Payments not as instructed | — | "We may credit your payment up to five days after we receive it if you do not follow our instructions for how to make a payment. Please note: We may choose to hold some of your available Credit Limit until we honor your payment." | Delays and held credit are new (section 2) |

### Fees and the penalty

| Setting | Engine default | Wells Fargo | Status |
|---|---|---|---|
| Late fee | $30 / $41 | "The fee will be either $40 or the amount of your Minimum Payment, whichever is lower." (12 cards); "None" (Attune) | **Differs**: one amount, $40, no repeat step (existing setting: both $40) |
| Annual fee | $0 | none (8); $95 (4); $99 (One Key+). "We will add this fee to your monthly billing statement once per year, whether or not you use this Account, starting the month after your Account is opened." | Per card |
| Where fees go | late and annual into purchases; a transaction fee into its own balance | "We add all fees to your Purchases balance, except Cash Advance fees. We add those fees to your Account’s Cash Advance balance." | Matches (transfers are in the purchase balance) |
| Transfer fee | $5 or 5% | "Up to 5% for each balance transfer, with a minimum of $5." (12); Attune: "Introductory fee of either $5 or 3% of the amount of each Balance Transfer, whichever is greater, for 120 days from account opening." | Matches; Attune's introductory fee as Citi's (new option) |
| Cash advance fee | none | "Either $10 or 5% of the amount of each advance, whichever is greater." | Per card |
| Foreign transaction fee | none | "3% of each transaction converted to U.S. dollars." (3 cards); none (10). No fee when the merchant converts: "We then do not charge you a foreign currency conversion/foreign transaction fee." | New setting (as other banks) |
| Penalty rate | 29.99% | none in any of the 13 | Existing option: none |

### Rates

"Each Billing Cycle, we use the U.S. Prime Rate that the Wall Street Journal publishes in its Money Rates section three business days before your billing statement’s closing date. When more than one U.S Prime Rates exist, we use an average."; "If the U.S. Prime Rate changes and affects your APR, the new APR will apply to both existing and future balances on the first day of your Billing Cycle." The addendum: "The Maximum APR is 29.99%." Cash advances and overdraft advances share one rate.

## 2. What the engine has no setting for

1. **Fees free of interest in the cycle they post** (as Chase): interest on a fee starts on the first day of the next cycle.
2. **A late fee counted from the cycle's first day**: "any late fees that we charged you during the current Billing Cycle" are in the beginning balance.
3. **The minimum's added part**: interest plus the annual, late and rush fees billed in the cycle, the 1% taken from the whole balance; the minimum rounded up to the next dollar.
4. **An over-limit amount that must be paid but is not in the minimum.** Whether missing it is a late payment is not said.
5. **A single late fee** ($40), no first and repeat amounts.
6. **Purchase Plan (One Key) and Split Pay (Attune)**: fixed monthly payments for a set term, a fixed monthly fee ("Monthly fee of $0 for eligible Expedia transactions" on One Key), left out of the daily balance and the grace amount, payments added to the minimum; "Purchase Plans cannot be cancelled after they have been created. You can choose to pay them early by paying the New Balance shown on your most recent billing statement in full." The fixed-installment setting needed for the other banks.
7. **Variable rates**: Prime three business days before the closing date, for existing and future balances from the cycle's first day, capped at 29.99%.
8. **Foreign transaction fee** (3%), not charged when the merchant converts.
9. **A cash advance limit**: "If you have a Cash Advance limit, it will be on your monthly statement."
10. **Payments credited late and credit held**: up to five days for payments not made as instructed.
11. **Introductory transfer fee** (Attune: 3% for 120 days), as Citi.

## 3. Can the engine represent these cards?

**With existing settings:** day basis 365; daily compounding; $1 minimum interest charge; 5 PM cut-off for mailed payments; grace regained after 1 (not stated); no grace on cash advances and transfers; plans left out of the grace amount; a $25 floor, 1% of the whole balance; payments lowest rate first up to the minimum, highest first above it, judged on the statement's balances; fees into the right balances; transfer fee $5 or 5%; cash fee $10 or 5%; no penalty rate; late fee $40 for both amounts.

**New options:** fee interest from the next cycle (shared with Chase); a late fee counted from the cycle's start; the annual fee added in full to the minimum; rounding the minimum up (shared with Discover); an over-limit amount due outside the minimum; an introductory transfer fee (shared with Citi).

**New settings:** Purchase Plan and Split Pay (shared); variable rates; foreign transaction fee; cash advance limit.

**Unknown:** how payments are applied to plan balances; the cut-off for online payments; whether the grace period takes one or two statements to return; equal rates.

**Outside what the engine models:** overdraft protection advances; returned payments.
