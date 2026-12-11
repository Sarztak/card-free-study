# U.S. Bank 2026 Q2 agreements against the card engine

Source: the 6 agreements in `usb_2026Q2/` (filed 2026 Q2), each covering a group of Visa and Mastercard cards and named by its form code. Three are U.S. Bank's own: 03 (Classic, Gold and Platinum), 04 (Visa Signature and World Mastercard, no preset spending limit) and 06 (the personal line of credit). Three are Elan Financial Services', the card issuer for partner institutions: z01 (Classic, Gold and Platinum), z02 (Visa Signature and World Elite, no preset spending limit) and z16 (Fidelity, no preset spending limit). For each engine setting (card/DEFAULTS.md): what the agreements say, with the passage it comes from, and whether it matches the engine's default. Then what they contain that the engine has no setting for. First pass, 11 Dec 2026; quotes are word for word from the Markdown files.

The agreement text is nearly the same across the six. The differences:
- The three no-preset cards (04, z02, z16) have a Revolve Limit in place of a Credit Limit.
- 03 and 04 have the Fixed Payment Programs (ExtendPay).
- 06, the line of credit, has no interest-free period, a $50 floor and its own default section.
- The pricing table's rates and fees differ.

## 1. Engine settings

### The card

| Setting | Engine default | U.S. Bank | Status |
|---|---|---|---|
| Day basis | 360 | **365**: "Your Variable DPR is equal to 1/365th of the corresponding APR." | **Differs: 365** |
| Compounding | daily | interest is added once a month: "Billed but unpaid interest on Purchases, Advances and Balance Transfers is added to the appropriate balances for those categories each month on the statement date."; "As described above, this Agreement provides for the compounding of interest on your Account." | **Differs: monthly**; interest builds no interest until the statement adds it (new option) |
| Interest formula | daily | "We calculate the periodic rate or interest portion of the INTEREST CHARGE by multiplying the applicable DPR by the ADB (including new transactions)". The number of days is not named | The same as daily interest with no daily compounding (an average daily balance times the daily rate times the days) |
| Statement and due dates | 25 days before the due date | "Your due date is 24 – 30 days after the close of each billing cycle." | From the statements |
| Payment cut-off | 5 PM | "the payment date is the day we receive your check or money order at the address specified on your monthly Account statement or the day we receive your electronic or phone payment"; no time given | Not stated |
| Minimum interest charge | $0 | "If you are charged interest, then the Minimum Interest Charge will be no less than $1.00." (5); "NONE" (06) | **Differs: $1** (existing setting) |
| Grace: regained after | 1 | **2**: "In order to have an interest-free period for Purchases, or Plan Adjusted Balance if you have any Fixed Payment Program balance(s) again, you must pay your New Balance in full for two consecutive statements." | **Differs: 2** (existing option) |
| Grace by balance | cash and transfers none | "There is no interest-free period for transactions that post to the Account as Advances or Balance Transfers except as provided in any Offer Materials."; the line of credit: "There is no interest-free period." | Matches; 06 has no grace at all (existing option) |
| Grace amount with plans | plan balances left out, their share counted | "It is the amount you owe that is not part of any Fixed Payment Program plus the total monthly payment obligation for your Fixed Payment Program(s), not including any disputed amounts." | Matches |
| When interest starts | the day of the transaction | "We add a Purchase, Advance or Balance Transfer to the appropriate balances for those categories on the later of the transaction date or the first day of the statement period." | Matches (a transaction dated in an earlier period counts from this period's first day, as Discover) |
| Fee interest | from the day charged | most fees from the day charged ("Any billed but unpaid fees on Purchases, credit insurance charges, and other charges are added to the Purchase balance of the Account on the date they are charged to the Account."); the annual fee from the next cycle: "such charges and/or fees are not included in the ADB calculation for Purchases until the first day of the billing cycle following the date the credit insurance charges, overlimit fees, Annual Fees, and/or Travel Membership Fees (as applicable) are charged to the Account." | **Differs for the annual fee**: interest from the next cycle (as Chase, Wells Fargo) |
| Where a transfer goes | its own balance | its own: "We determine the ADB separately for the Purchases, Advances and Balance Transfer categories."; or by the offer: "depending upon the offer, may post to the Account and be treated as a Purchase or an Advance" | Matches; the offer may say otherwise (an input) |
| Checks | — | "We will, in connection with any Convenience Check we provide, include Offer Materials that will explain whether the Convenience Check will post and be treated as an Advance or as a Balance Transfer."; the line of credit: "Access Checks are not subject to Advance fees." | Which balance is set by the offer (an input) |
| Rates | — | Purchases and transfers Prime + 6.74% to Prime + 21.74% by card; advances up to Prime + 23.74%; the line of credit "Prime + 7.00%" | Per account |

### The minimum

"first we determine the "Base Minimum Payment", which is the greater of $40.00 or 1.00% of your New Balance up to the Revolve Limit excluding any Fixed Payment Program balance(s) and not including items (1) and (2) below, which, if not a whole dollar amount, will be rounded to the next highest dollar. To the Base Minimum Payment, we may add one or more of the following items, as incurred on your Account: (1) any late, annual and/or any other Account related fee, (2) the INTEREST CHARGE, (3) if your Account is over the Revolve Limit, some or all of the balance amount over your Revolve Limit, and (4) your total monthly payment obligation on your Fixed Payment Program(s), if any. If the resulting Minimum Payment is greater than $40.00, the total, if not a whole dollar amount, is then rounded to the next highest dollar." (04; the other cards say Credit Limit)

| Setting | Engine default | U.S. Bank | Status |
|---|---|---|---|
| Floor | $35 | $40 (5); the line of credit $50: "the greater of $50.00 or 1% of your New Balance" | Existing setting |
| Percent | 1% | 1% | Matches |
| Percent taken from | balance without this statement's interest and late fee | the New Balance without all fees and the INTEREST CHARGE ("not including items (1) and (2) below"), and without plan balances; on the no-preset cards only "up to the Revolve Limit" | **Differs**: every fee is taken out, not only the late fee; the no-preset cards cap the base at the Revolve Limit (new option) |
| Added in full | this statement's unpaid interest and late fee | "any late, annual and/or any other Account related fee" and "the INTEREST CHARGE", which includes transaction fees: "Your total INTEREST CHARGE for any billing cycle will equal the amount of any (a) periodic rate INTEREST CHARGES … (b) Advance Transaction Fees; and (c) any other transaction fees that are considered INTEREST CHARGES." | **Differs**: the annual fee and transaction fees are added in full too |
| Past due | added | "you must pay at least the Minimum Payment and any past due Minimum Payment(s) by the Payment Due Date" | Matches |
| Rounding | to the cent | the base and the total "rounded to the next highest dollar" | **Differs**: rounded up (as Wells Fargo, Discover) |
| Amount over the limit added | no | "some or all of the balance amount over your Revolve Limit" (or Credit Limit); the line of credit: "it must be repaid in full with your next regular payment unless other arrangements are made with we at the time" | **Differs: added** (existing option); "some or all" leaves the share to the bank |
| Not above the balance | (always holds) | the line of credit: "not to exceed your New Balance" | Matches |
| Plans | plan shares on top | "(4) your total monthly payment obligation on your Fixed Payment Program(s), if any"; "In the event that you only owe Fixed Payment Program balances, your Minimum Payment is equal to your Fixed Payment Program(s) monthly payment obligation." | Matches |
| Credits | do not count toward the minimum | "Any statement credit that results from a promotional offer or rewards redemption, if applicable, will only be applied to the Account balance and not satisfy any portion of the Minimum Payment requirements for this Account." | Matches for these credits; refunds not stated |

### Payments

| Setting | Engine default | U.S. Bank | Status |
|---|---|---|---|
| The minimum part | lowest rate first | "the amount up to your Minimum Payment is applied first to the monthly payment obligation for ExtendPay Plans and ExtendPay Loans if any, and then to non-Fixed Payment Program balances in the order of the lowest to highest APR" (03, 04) | Matches, plan payments first; not stated in the other four |
| Above the minimum | highest rate first (law) | "Any amount over your Minimum Payment is applied to balances in the order of highest to lowest APR." (03, 04) | Matches |
| Judged on | balances on the payment day | not stated | Not stated |
| Returned payments | — | "we may post as an Advance transaction an amount equal to the credit previously given to you for such check or payment item and we may charge interest on this amount from the date your Account originally was credited for the payment" | Returned payments are on the to-come list |
| Credit held after a payment | — | "After a payment has been made, we reserve the right to withhold available credit in the amount of the payment for 7 business days." | Not part of planning yet (to come) |

### Fees and the penalty

| Setting | Engine default | U.S. Bank | Status |
|---|---|---|---|
| Late fee | $30 / $41 | "Up to $41" (5); "Up to $40" (06) | One amount, no repeat step (existing setting: both the same) |
| Late fee capped at the minimum | yes (law) | "In no circumstance will your Late Fee or Returned Payment Fee ever be greater than your Minimum Payment due." | Matches |
| Annual fee | $0 | "$0" (03, z01); "$0 to $450" (04); "$0 to $390" (z02); "NONE" (06, z16). "Each year, the Account may be subject to your payment in advance of an Annual Membership Fee INTEREST CHARGE" | Per card |
| Where fees go | late and annual into purchases; a transaction fee into its own balance | the late, annual and returned payment fees to "the Purchase balance"; "We may add an Advance Transaction Fee INTEREST CHARGE to the Advance balance"; "We may add a Convenience Check Fee INTEREST CHARGE to the Advance balance"; the transfer fee is said both ways: "We may add a Balance Transfer Fee INTEREST CHARGE to the Purchase balance of the Account except where Offer Materials specify otherwise." and "Billed but unpaid fees on Balance Transfers are added to the Balance Transfer balance of the Account on the date they are charged to the Account." | Matches, except the transfer fee: the agreement says both (purchase balance, or its own) |
| Transfer fee | $5 or 5% | "Either $5 to $10 or 3% to 5% of the Transfer or Advance amount, whichever is greater (maximum fee (No Maximum))." (ranges by card); "NONE" (06) | Per card |
| Cash advance fee | none | by kind: "Financial Institution Cash Advance Fee", "Cash Advance ATM Fee", "Cash Equivalent Advance Fee", "Convenience Check Advance Fee", "Cash Advance Overdraft Protection Fee", for example "Either $10 or 5% of the Advance amount, whichever is greater (maximum fee (No Maximum))." | Per card; one fee per kind of advance (section 2) |
| Foreign transaction fee | none | "Up to 3% of each foreign transaction amount." | New setting (as other banks) |
| Over-limit fee | none | "NONE"; "There is no Overlimit Fee on your Account." | Matches |
| Penalty rate | 29.99% | "There is no Penalty Rate for your Account." (all 6) | Existing option: none |

### Rates

"Your Variable APRs are calculated by adding a margin to the Index."; the Index is "the Prime Rate published in the "Money Rates" section of the Midwest Edition of The Wall Street Journal on the last publication day before the date on which the billing cycle closed". "Any variable rate adjustment based on a change to your Index will be effective as of the first day of the current billing cycle, and will apply to all new and outstanding Account balances and transactions subject to that variable rate." Promotional rates: "Unless the Offer Materials state otherwise, an introductory or promotional rate will remain in effect until the last day of the billing cycle in which the introductory or promotional rate expires."

## 2. What the engine has no setting for

1. **Monthly compounding:** interest is added to the balance on the statement date and builds no interest before then.
2. **The minimum's base without every fee:** 1% of the New Balance less all fees and the INTEREST CHARGE. On the no-preset cards the base is capped at the Revolve Limit.
3. **Transaction fees and the annual fee added in full to the minimum,** because the INTEREST CHARGE includes "Advance Transaction Fees".
4. **The minimum rounded up** to the next dollar, both the base and the total.
5. **The annual fee free of interest in the cycle it posts** (as Chase and Wells Fargo for fees).
6. **A fee for each kind of advance:** financial institution, ATM, cash equivalent, convenience check, overdraft protection. The engine has one cash advance fee per balance.
7. **Fixed Payment Programs** (03, 04): "ExtendPay Plans provide you the ability to designate eligible Purchases you have made and pay them off over a specified number of payments with a fixed monthly fee and no interest." The fee is "A monthly fee not to exceed 1.60% of the original principal amount", and "You will not have to pay any remaining monthly ExtendPay Fees for any ExtendPay Plan or ExtendPay Loan you have paid off in full." This is the fixed-installment setting needed for Chase, Citi, Amex and Wells Fargo. ExtendPay Loans are the same for cash sent to a deposit account.
8. **Variable rates:** Prime on the last publication day before the statement date, effective from the first day of the cycle.
9. **Foreign transaction fee** (up to 3%), including some transactions made in U.S. dollars: "If your foreign transaction is in or converted to U.S. Dollars prior to being processed by Visa, we will add a Foreign Transaction Fee INTEREST CHARGE of up to 3.00% of the Purchase transaction or up to 3.00% of the ATM transaction."
10. **An advance limit:** "Only a portion of the Credit Limit (defined below) is available for Advances and that portion may vary from time to time."
11. **No advances or transfers at the limit:** "You may not request or obtain additional Advances or Balance Transfers once you have reached your Credit Limit." The engine checks that each transaction fits the available credit.
12. **Skip payment offers:** "We may, at our option, occasionally offer you an opportunity to skip your obligation to make the Minimum Payment due."; "When you take advantage of a skip payment offer, the interest will continue to accrue on the entire unpaid balance of your Account." A month with no minimum, when the bank offers it.
13. **Fees charged before first use:** "Some of these set-up and maintenance fees will be assessed before you begin using your Card and based on your Credit Limit, your initial available credit will be less." The engine charges the annual fee on the opening day, which matches.

## 3. Can the engine represent these cards?

**With existing settings:** day basis 365; a $1 minimum interest charge (none on 06); grace regained after 2 statements; no grace on advances and transfers (none at all on 06); plans left out of the grace amount; a $40 floor ($50 on 06), 1%; the amount over the limit added; plan payments in the minimum; payments lowest rate first up to the minimum, highest first above it; late fee capped at the minimum; no over-limit fee; no penalty rate.

**New options:** monthly compounding; the minimum's base without every fee, capped at the Revolve Limit on the no-preset cards; the annual fee and transaction fees added in full; rounding the minimum up (shared with Wells Fargo and Discover); the annual fee free of interest in its cycle (shared with Chase and Wells Fargo).

**New settings:** Fixed Payment Programs as fixed-installment plans with a monthly fee (shared); variable rates; foreign transaction fee; an advance limit; a fee per kind of advance; skip payment offers.

**Unknown:** the payment cut-off time; whether payments are judged on the statement's balances; where the transfer fee goes (the agreement says both); how much of the amount over the limit is added ("some or all").

**Not part of planning** (card/DEFAULTS.md): returned payments (to come); credit held after a payment (to come); overdraft protection; the line of credit's breach remedies.
