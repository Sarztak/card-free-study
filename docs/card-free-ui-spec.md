# Card-free goal: design decisions (18 Nov 2026)

Builds on `credit-card-payoff-goal-research.md` (section 11) and `credit-card-simulation-plan.md` (9.22–9.23). Reuses the wedding and emergency fund patterns; follows the design-preferences skill.

## What it is
Turns your card statements into an honest card-free date and tells you what to pay on each card this month. Not a lender, not a spending tracker, no bank connection (v1), no credit score. Regular credit cards only: no 0% intro, deferred-interest or buy-now-pay-later.

## Rules the app follows (from the study)
- Order: the app decides (search over orders; effectively highest rate first). No user choice.
- Each card gets its minimum; the first card in the order gets the monthly amount minus the other minimums. Minimums not yet on a new statement use the last statement's.
- Short months: cover cards already late first, then the smallest minimums.
- Statement → payment: each card has two Up next items a month (Add Statement, then Check In by the due date).
- Adding a card reruns the plan and explains the date change.

## Navigation
Tab bar: **Plan · Cards**.

| Screen | Toolbar | Opens |
|---|---|---|
| Plan (root) | Sliders → Plan Settings | Up next items → sheets · See Fixes → Fixes · PAYMENT HISTORY › |
| Cards (root) | + → Add Card | Card row → Card screen |
| Card screen (pushed) | Back · pencil → Edit Card | STATEMENTS AND PAYMENTS › |
| Fixes (pushed) | Back · Apply | Quiet choice rows, result in a fixed line |
| Payment History (pushed) | Back | Grouped by month |

Sheets (Close left, text action right, no sheet on sheet): Add Statement · Check In · Add Card / Edit Card (Delete Card in red at the bottom, with an alert) · Plan Settings (monthly amount only).

Setup: Back + "Set Up Your Plan · Step N of 2". 1 Your cards ("Add your regular credit cards. Cards on a 0% or no-interest offer aren't supported yet." + Add Card). 2 Each month (at least the total of minimums, validated in place). → Plan.

## Content
**Plan**
1. Block (violet): Card-free by · **Mar 2028** · On pace for Nov 2027 · **$500 paid of $11,900** + thin bar (paid ÷ (paid + left); the total grows with new charges and interest). Fixed footnote line: "Early estimate · firms up after a few check-ins" or "Hard months could push this much later". Problem state: "$120 short this month" + **See Fixes** corner text.
2. Up next: one card + queue, date order. "Statement · Visa · Add your November balance · Add Statement"; "Payment due Nov 22 · $475 for Visa · Check In"; after a part payment "$175 left for Visa".
3. Your plan: Each month · $600 · covers $175 in minimums.
4. PAYMENT HISTORY › (2 rows).

**Cards:** your cards, soonest paid off first (row: name · rate; balance; "$475 by Nov 22"); Paid off group last. Per-card dates are a next feature (needs forecasting work and calibration).

**Card screen:** tiles Balance ($4,210 · Nov statement) and This month ($475 · by Nov 22); debit tip while it carries a balance; its Up next card when due; STATEMENTS AND PAYMENTS ›.

**Add Statement:** new balance (required); minimum, due date, rate pre-filled. Result line: "Card-free by stays Mar 2028" / "New charges of $350 · moves to May 2028". When new charges appear, optional "What were the new charges for?": Everyday spending (debit tip) · Something unexpected ("That happens. Your date has moved to include it.") · A planned purchase ("Planned costs are easier on debit or saved for ahead…").

**Check In:** large amount pre-filled with what's due. Below plan → optional "What happened?": The month ran short · Something unexpected · I'll pay the rest before the due date (part payment; the item stays open with the rest). Saved as is; a shortfall at the due date shows See Fixes on Plan.

**Never** show available credit as a positive figure.

## Visual
Palette: the shared system with **Violet**: accent #5B45B0, soft #ECE6FA, page #F1EEF6, block gradient #D9CFF5 → #EEE3F6. Status colours unchanged (ok #2A7349, warn #A04D0B, bad #C0352B). Lucide icons; iOS text styles; sliders icon for settings.

## Next features (not v1)
Per-card dates · connecting cards (aggregator, optional; manual stays) · promo cards (own study).

## Revision 1 (18 Nov 2026, from the prototype review)
Prototype: https://claude.ai/artifact/KB6t2YYYWbDyYDZrUip67H
- **Plan block:** label · date · on pace for · "$300 paid of $11,000" + bar · **one reserved line below the bar**: grey "Early estimate · firms up after a few check-ins", or the problem with its cause and **See Fixes** on the right ("$150 short in November · See Fixes"). Same rule for every goal (design-preferences).
- **"Card-free by" stays** (not "debt-free"): the app only plans cards.
- **When the "by" date passes 10 years:** label "On pace for", the on-pace date, line "Hard months could push this past 10 years".
- **Your plan:** two tiles, Each month (covers minimums) · Left to pay (across N cards ›, opens Cards).
- **Shortfalls wait for the due date by default:** a lower check-in leaves "$175 left for Visa · due Nov 22" in Up next; if it's still unpaid after the due date, the block shows "$175 short in November · See Fixes". Only "The month ran short" or "Something unexpected" shows the fix right away. The fix adds the shortfall to next month or keeps the plan (precedent: Apple Card shows the amount still due until the due date).
- **Cards list:** name alone on the first line (cut with …), "rate · $X by Nov 22" below; no box when every card is paid off, just a grey line.
- **Card screen:** a block like Plan's (name · Balance · rate and statement), then Up next only, the debit tip, and statements and payments (hidden until there's history). No repeated due lines.
- **Forms:** every field starts at the same point; no half dividers. **Due date** opens an inline calendar below the row (this month and next; past days off; day defaults to today). A due day past a month's end falls on its last day.
- **Reason choices** (new charges, paying less) are always tappable.
- **Setup:** the question is the largest text, no separate title; step 2 uses the plain underlined $ field.
- **Plan tab icon:** the grid icon used by the other goals. Sample cards are regular cards only (Discover, Visa, Mastercard).
- **No statement entered:** the payment still comes due on the due date, worked out from the last statement's minimum ("$90 for Visa · From your October statement"); one Add Statement item per card, not stacking; interest for the missed months is counted when the statement is added. Unpaid at the due date → short, with or without a statement.
- **Fixes, by situation:** short month → add the shortfall to next month / keep the plan, plus "If you can't cover every minimum": the order to pay (late cards first, then the smallest minimums), what missing the last one costs (late fee about $30, higher rate after two misses), and "Card companies can sometimes lower a payment or waive a fee if you call before the due date." Below minimums → raise each month to the total of minimums. Balance not falling → raise each month to the amount that clears today's balances within 10 years. The app never suggests borrowing, another card or letting bills slide to cover a minimum.
- **Late cards:** the card screen says "Late · paid first".
