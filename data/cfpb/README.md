# Card agreements from the CFPB database

What each card agreement in the [CFPB Credit Card Agreement Database](https://www.consumerfinance.gov/credit-cards/agreements/) says, taken from the PDF as printed. Nothing is chosen in advance: every box of the rates and fees table, every note and footnote under it, and every section and heading of the agreement text becomes an item, its text word for word.

Which agreements are read, and which are left out for later: `DECISIONS.md`.

## What's here (Chase, 2026 Q2)

| File | What's in it |
|---|---|
| `chase_2026Q2/` | One Markdown file per agreement (24): pages 1-2 and page 3 on word for word under the agreement's own headings, then the numbers read from pages 1-2. Only what can set or change how balances, interest, fees, the minimum, payments, dates or rates work; rights, procedures, disputes, legal terms and after-default steps are left out here, matched by exact text against the reviewed passages in `rules/dropped_passages.csv` (a new or changed passage is kept and marked "Not reviewed yet"; the full text is in the quotes table) |
| `chase_2026Q2.csv` | A row per agreement, the same 161 columns for each: 33 printed on pages 1-2 ("Table p1-2: Part > Box or note"), 30 numbers read from them ("Number from p1-2: ..."), 98 from page 3 on ("Text p3+: Section > Heading > Column") |
| `chase_2026Q2_engine.md` | The agreements against the card engine: each setting, what Chase says (quoted), whether it matches the engine's default; then what the engine has no setting for |
| `citi_2026Q2_engine.md` | The same for Citi's 14 own cards and 8 store co-branded cards |
| `capitalone_2026Q2_engine.md` | The same for Capital One's 17 and Discover's 2 agreements usable anywhere |
| `amex_2026Q2_engine.md` | The same for American Express's 27 agreements (the 7 charge cards described, left out of the engine) |
| `boa_2026Q2_engine.md` | The same for Bank of America's 21 English agreements |
| `wf_2026Q2_engine.md` | The same for Wells Fargo's 13 English agreements |
| `usb_2026Q2_engine.md` | The same for U.S. Bank's 6 agreements (three U.S. Bank, three Elan Financial Services) |
| `barclays_2026Q2_engine.md` | The same for Barclays' 2 products usable anywhere (Barclaycard, Gap Cobrand) |
| `chase_2026Q2_quotes.csv` | Every value with the words it comes from and its page |

An item with no value reads one of:
- **none: not in this agreement**: the line, heading or section isn't in this agreement (e.g. no introductory APR line, no "Credit Limit" heading). As far as this agreement says, the card has no such item; an offer made separately (by mail, online) wouldn't show here.
- **NOT FOUND: extraction failed, check the PDF**: a number that should be in a printed line and that the script couldn't read (number columns only; the printed text is always kept). None for Chase 2026 Q2.

**The number columns** are the only values not copied as printed: a script reads them from the printed text with patterns written for Chase's wording (e.g. "Either $5 or 5%" gives 5 and 5; "None" gives 0). Use them for comparing cards; check them against the printed text beside them. Another bank's wording would need its own patterns; its printed text is read the same way regardless.

**Footnotes** are lettered in order of use, so a letter means different things in different agreements; they are filed by subject ("Footnote: We add … to the Prime Rate to determine the Penalty APR"), with the letter kept at the start of the text.

## How it is made

| Step | Script | Writes |
|---|---|---|
| 1. Fetch the PDFs and their text | `ref/cfpb_fetch.py` (latest quarter from the issuer page; `--quarter 2025_Q4` from the archive's bulk zip) | `<ISSUER>/<quarter>/*.pdf`, `*.txt` (not tracked), `manifest.csv` |
| 2. Pages 1-2 as printed: each box of the table (a grid of ruled boxes: label, text), each note under it (by its bold lead-in, e.g. "Minimum Payment:"), each footnote | `ref/cfpb_sections.py tables` (PyMuPDF) | `table_text_<issuer>_<quarter>.csv` |
| 2b. Numbers from that printed text | `ref/cfpb_table.py` (patterns written for Chase's wording) | `table_long.csv` (value, words, page), `table_wide.csv` |
| 3. Where the agreement text starts | `ref/cfpb_rules_versions.py` (also groups agreements whose text is identical; `--diff V1 V2`) | `rules/versions.csv` |
| 4. Page 3 on: section, heading, column, text, page | `ref/cfpb_sections.py` (needs PyMuPDF: `.venv/bin/python`) | `sections_<issuer>_<quarter>.csv` |
| 5. Check steps 2 and 4 lost or doubled nothing | `ref/cfpb_sections_check.py` (`--tables` for pages 1-2) | every word on the pages against every word in the output |
| 6. One table, and one Markdown file per agreement | `ref/cfpb_combine.py`, `ref/cfpb_markdown.py` | the files above |

**Step 4, how the layout is read.** The agreement's tables are drawn as grids of ruled lines; each word goes to the cell it sits in. The first column is the heading ("Minimum Payment"), the header row names the other columns ("What it means to you", "Our responsibility"). A table drawn without rules ("About our relationship") is read from its header row's positions. Text outside tables (Interest Charges, Billing Rights, Arbitration) is read in order, a bold or italic line starting a new heading. Where one agreement prints a heading in plain type that the others print as a heading, the text is split at those printed words, so it lines up in the same column (4 places, marked in the sections file).

**Left out by content (10 Dec).** `rules/dropped_passages.csv` lists each passage reviewed and left out of the Markdown, with a one-line reason and a key of its text (spaces aside). A passage is left out only if its exact words were reviewed, whatever heading it sits under; any other passage is kept, and one whose heading matches a reviewed passage but whose words differ is marked "Not reviewed yet". Another issuer's passages are reviewed and added to the same file.

**Clean-ups in reading (10 Dec).** A word broken at a line end with a soft hyphen ("unwill" + "ing", "pay" + "ment") is joined; a one- or two-digit number alone in the right margin (a "2" beside Flexible Financing Offers in 14 agreements, an "8" in one) is a layout mark and is left out; the step 5 check reads the PDF the same way. Where the two layouts title a section differently (Your Billing Rights, Arbitration Agreement), the column keeps the short title and the section introduction starts with the printed one, "(Title as printed: ...)". The My Chase Loan APR range is read as low and high, like the other APRs.

**What has been checked.**
- Step 5: for all 24 agreements, every word on pages 1-2 and on pages 3 on is in the output, apart from table column labels (kept once, as column names) and "SM" marks. This shows nothing is lost; it can't show words are in the right order or under the right heading.
- Pages 1-2: all values of COL00094 compared with its text; the annual fee of COL00072 and the rates of COL00067 with the rendered page.
- Page 3 on: Hyatt (COL00072) page 10 compared with the rendered page, word for word.
- Not yet: a check of every agreement against its rendered pages by a person.

## Chase (2026 Q2)

**Files.** 26 agreements (JPMorgan Chase Bank, N.A.): 24 English and 2 Spanish (COL00035, COL00036: not included). The 2026 Q1 bulk zip also holds 25 agreements under Chase Bank USA, N.A., with the Prime Rate as of 30 Sep 2021: 2021 agreements still on file, kept as history. Newer files carry only a code (COL00072); the 2021 files name the product, which gives the names by code. COL00096, COL00097 and COL00100 have no name in the filings.

**Where the agreement text differs** (everything else is the same in all 24):
- "Credit Limit" (COL00040, 079, 086, 093, 095, 099) instead of "Credit Access Line" (the other 18), with different wording; the same six have an "Over-the-Credit-Limit Fee" row.
- "Promotional Financing" (Disney vacation packages): COL00040, 062 only.
- COL00094 and 098: the interest-free period text lacks three bullets the others have (trailing interest; transfers, checks and cash advances have no interest-free period; not paying them loses it), and repeats "You can regain..." instead.

## Citi (2026 Q2): Pricing and Information Tables

Citi files each card as two PDFs, a Cardmember Agreement and a "Pricing and Information Table" (its rates and fees table), with the same filing number. Store cards (Best Buy, Home Depot, Macy's, ...) and addenda are left out for now. Read: both documents of Citi's 14 own cards.

| File | What's in it |
|---|---|
| `citi_2026Q2/<Card>.md` | One file per card, standing alone: its pricing table, then its Cardmember Agreement, each word for word under its own headings in the order printed, page after each passage. Passages are left out only by the reviewed list (`rules/dropped_passages.csv`); none of Citi's is reviewed yet, so nothing is left out |
| `citi_agreement_text_2026_Q2.csv` | The agreements as read: file, page, section, heading, sub-heading, column (fees table), text |
| `citi_2026Q2_pricing.csv` | A row per product, the same 36 columns for each (title and form code, then 31 items as printed) |
| `citi_2026Q2_pricing_quotes.csv` | Every value with its printed label and page |
| `pricing_text_CITIBANK_N.A._2026_Q2.csv` | What the reader read: part, heading, column, text, page |

Made with `.venv/bin/python -I ref/cfpb_sections.py pricing` (reader), `python3 -I ref/cfpb_pricing_out.py` (outputs), checked with `.venv/bin/python -I ref/cfpb_sections_check.py --pricing --issuer CITIBANK_N.A.` (every word on every page in the output: 14 of 14, none missing or extra).

How the table is read: the black title bars ("Interest Rates and Interest Charges", "Fees") start a part; in the ruled tables, a row whose first box is black is a header row naming the columns ("Details About Your Interest Rates | Daily Periodic Rate | For Variable Rates: U.S. Prime Rate Plus"); a box of bullets with bold lead-ins gives one item per bullet ("Transaction Fees > Balance Transfer"); under the tables, a paragraph starts at a bold lead-in ending in ":" or ".". The title above the tables ("Fact Sheet / Pricing Information Table") and the form code at the foot ("089 v28") are kept as their own items. Labels are compared without case ("When It Applies" / "When it Applies"); the printed label is in the quotes file.

The agreements (`.venv/bin/python -I ref/cfpb_citi_agreement.py`, check with `--check`): one column, read top to bottom; the agreement's numbered sections 1-14, the headings under them and the sub-headings under those; page 1's Card Agreement Guide (each section's one-line description); section 4's fees table (Fee | Amount | About the Fee) one item per fee; the page-2 paragraph before section 1 under its title bar "Card Agreement". Left out as page furniture: the running header "Section N — ... (continued)", "continued on next page", page numbers. The bar titles and the form code are kept as items. Check: for all 14, every word on every page is in the output, none missing or extra.

The store co-branded cards usable anywhere (8; see `DECISIONS.md`) are read with `.venv/bin/python -I ref/cfpb_citi_store.py` (`--check`, `--markdown`). Each is an agreement ("Online CMA") and an addendum ("Credit Card Disclosures Pricing Information Table"), laid out differently from Citi's own cards, so they have their own reader. The addendum: dark title bars, label and text rows, bullet sub-labels paired with the text on their line, the four-column Details table named by its first row, notes by their bold lead-ins, footnotes by their raised number, printed paragraph breaks kept. The agreement: centred capital section titles, bold run-in headings opening a paragraph ("Credit Limit."), definitions by their bold term and dash, bold lines ending in ":" as sub-headings. Lines are rebuilt from the characters' positions (these PDFs store "APR" with thin spaces and "APR for" with no space). Check: every word of all 16 documents in the output, none missing or extra. One file per card in `citi_2026Q2/`, next to the own cards'; `citi_store_text_2026_Q2.csv` holds what was read.

## Capital One and Discover (2026 Q2)

The 19 agreements usable anywhere (`DECISIONS.md`), read with `.venv/bin/python -I ref/cfpb_capone.py` (`--check`, `--markdown`); one file per card in `capitalone_2026Q2/`, what was read in `capone_text_2026_Q2.csv`. Each is one PDF with two layouts:
- Capital One (17, "Discover by Capital One" included): page 1 "Capital One Pricing Information" (a ruled table under a dark bar, or under two bars "Annual Percentage Rate" and "Fees" in 8 cards; notes led by bold questions, "THINGS YOU SHOULD KNOW ABOUT THIS CARD" grouping some); page 2 on, the "Customer Agreement" in two columns, headings by size (bold and larger than the body), a Glossary of quoted terms.
- Discover Bank (2): page 1 "Pricing Schedule" (ruled tables under grey bars, notes, footnotes); page 2 on, the "Cardmember Agreement" in rows between full-width rules: section titles (bold, larger than the row labels), row labels at the left, text in one to three columns read left to right, sub-items by bold lead-ins and quoted terms. A section title printed again at the top of the next page is kept as a marked item and not shown twice.
Lines are rebuilt from the characters' positions, and a line stored across two table boxes is split at the box's edge. Bold means a bold or semibold face (italic defined terms are text). Check: every word of all 19 in the output, none missing or extra.


## American Express (2026 Q2)

All 27 agreements (`DECISIONS.md`), read with `.venv/bin/python -I ref/cfpb_amex.py` (`--check`, `--markdown`); one file per card in `amex_2026Q2/`, what was read in `amex_text_2026_Q2.csv`. Each PDF is several printed documents one after another, each with its own form ID and its own "Page x of y". Two layouts:
- 25 cards ("As of: 06/30/2026"): "Card Member Agreement: Part 1 of 3" (the Rates and Fees Table, a ruled grid with "Interest Rates" and "Fees" on black bars and bullet sub-labels paired with the text on their line; a note under it; "How Rates and Fees Work"), in some cards a reward "Supplement to the Card Member Agreement", then Parts 2 and 3 and "Claims Resolution". One column. Headings: the document's title; a larger bold line alone; white text on a black bar; a bold line alone ending in ":" ("How we may contact you:"), kept until the next bar; sub-items by a bold run-in ending in ":" that opens a paragraph.
- 2 older agreements, Blue from American Express and the Morgan Stanley Credit Card ("Cardmember Agreement: Part 1 of 2"): Part 1 in ruled tables (a text cell may hold two columns, read left then right); Part 2 and the Supplement in rows between rules drawn from the left margin, the row's label at the left, its text in one or two columns read left then right, a bold line alone in the text a sub-item; Claims Resolution in three columns read one after another.
Page furniture: "Page x of y" left out; form IDs ("ID CLITE014", "Version 1122744", "CMAEUAOT0000025") kept as form codes; "This page intentionally left blank." kept as a page note. Check: every word of all 27 in the output, none missing or extra.


## Bank of America (2026 Q2)

The 21 English agreements (`DECISIONS.md`), read with `.venv/bin/python -I ref/cfpb_boa.py` (`--check`, `--markdown`); one file per card in `boa_2026Q2/`, what was read in `boa_text_2026_Q2.csv`. One layout:
- page 1, a cover: the title ("Example of Credit Card Agreement for BankAmericard® Credit Card accounts") and a note on the issuer and the card network's trademarks
- pages 2-3, "PRICING INFORMATION", a ruled table under a black bar: a bold label and its text; an indented note in the label's box ("These APRs will vary with the market ...") read before the text beside it; indented sub-labels each paired with the amount on its line ("Balance Transfer % of Transaction" | "5%"), carried over the page; "Account Fees" heads only its own box (its "Annual" fee, or nothing: then kept as a label with no text). Under the table, notes by their bold run-ins
- from page 4 (page 5 in the secured cards, after the deposit account's security agreement), the "CREDIT CARD AGREEMENT" in two columns, left then right. Headings: bold capitals set large ("YOUR CONTRACT WITH US"); bold capitals at text size ("FOREIGN TRANSACTIONS", one or two lines); a bold line in mixed case with no stop, underlined or followed by plain text ("Keep This Document For Future Use", "Process Arbitrator Appointment"). Sub-items by a bold run-in ending in ":" that opens a paragraph, also over two lines ("Average Balance Method (including new Balance Transfers and new Cash Advances):"). List numbers stored apart from their items are joined to them
- page numbers left out; the copyright line kept as printed at the foot
Check: every word of all 21 in the output, none missing or extra.


## Wells Fargo (2026 Q2)

The 13 English agreements usable anywhere (`DECISIONS.md`), read with `.venv/bin/python -I ref/cfpb_wf.py` (`--check`, `--markdown`); one file per card in `wf_2026Q2/`, what was read in `wf_text_2026_Q2.csv`. Each is a web page printed to PDF, one column, at one of three print scales (headings sized against each file's own):
- the title, then "Table of Contents" (the Parts and their numbered questions) and "Notice to California Cardholders" (with lines in five languages)
- the agreement in Parts ("Part 1: Using Your Account"), each a list of numbered questions ("1. What is this contract?"), each with its answer. Headings are set in their own heading font (a Part or question at its main size; smaller headings smaller); a few questions and smaller headings are set in the bold text face instead, and are read the same way. Two styles of smaller heading are used and neither always ranks above the other: within a question the one met first is the outer ("Introductory and Promotional Rates" > "Introductory Rates"; "Disputing Reported Information" > "By Mail"). Ruled tables: the first row names the columns ("Transaction Type | Details", kept as "(table header)"), each row after is a label and its text; a row with no label carries on the one above across a page break
- the pricing addendum under its title "Important Terms of Your Credit Card Account" (the lines under it, "Pricing Addendum for ... Card" and "As of June 23, 2026", its text): a ruled table, "Interest Rates and Interest Charges" and "Fees" between its rows, a label with nothing beside it heading the indented rows under it ("Transaction Fees" > "Balance Transfers"); notes by their bold headings; the "Interest Rate Calculation" table; form codes ("QSR-06032026-7406654.1.1", "LRC-0924", "DT1-...")
- page furniture: the print date and the page's title (head) and its web address (foot) recorded as printed; the page counter "n/N" and the "back to the top" links left out
Read as printed where the PDF's text differs: the heading font's "fi" ligature is stored as "f" ("specifc" for "specific", 26 places); in the Private Bank Visa Infinite agreement the fonts store the digit 1 as a blank as wide as a digit ("$ ,000" for "$1,000", " 2.74% -" for "12.74% -", "P.O. Box  0347" for "P.O. Box 10347"), read as 1 by its width and the characters around it. The same fonts store the Vietnamese "ý" as a blank (Private Bank and Premier Autograph Visa Infinite, in the Vietnamese interpreter notice), left as stored. Check: every word of all 13 in the output, none missing or extra (the check reads the PDFs the same way).


## U.S. Bank (2026 Q2)

All 6 agreements (`DECISIONS.md`), read with `.venv/bin/python -I ref/cfpb_usb.py` (`--check`, `--markdown`); one file per agreement in `usb_2026Q2/`, named by its form code, what was read in `usb_text_2026_Q2.csv`. One layout:
- page 1 on, a ruled table: the title (its first row), a paragraph, "PRICING INFORMATION: Actual pricing will vary from one Cardmember to another.", then the pricing rows. A row of one box set in bold is a part of the table ("Annual Percentage Rates for Purchases", "Transaction Fees"); a row whose left box is bold is a label and its text, at the table's level; a row whose left box is plain is text, left then right ("This APR will vary with the Market based on the Prime Rate." | "Prime + 10.24% to ..."); bullet rows ("• Annual Fee") are under the label before them ("Set Up and Maintenance Fees", "Account Fees"). Under the table (on the same page or the next): notes by their bold run-ins, a footnote, the issuer's address
- the "Cardmember Agreement" ("Account Agreement" for the line of credit) in two columns, left then right. Headings: bold capitals standing alone (a block of bold capitals ending in a full stop is text); a bold line in mixed case ending in ":" (Your Billing Rights). Sub-items: numbered paragraph titles ("1. Personal Use:"; alone on their line, "15. Account Fees:", their text on the next) and bold run-ins ("Introductory and Promotional Rates:"). A numbered title with a capitals heading right under it heads it ("46. Arbitration Provision" > "RESOLUTION OF DISPUTES BY ARBITRATION")
- the form code alone at the end
Check: every word of all 6 in the output, none missing or extra.


## Barclays (2026 Q2)

Barclaycard and Gap Cobrand (`DECISIONS.md`), read with `.venv/bin/python -I ref/cfpb_barclays.py` (`--check`, `--markdown`); one file per product in `barclays_2026Q2/`, its three documents in order (Cardmember Agreement, Pricing Supplement, Addendum), what was read in `barclays_text_2026_Q2.csv`. Each document is a web page printed to PDF, one column, landscape:
- the title, bold and centred (a centred line ending the paragraph above it is not the title); what is printed above it is a passage of its own; the introduction set in bold is text
- headings: a short bold line standing alone ("Introduction.", "Interest Rates and Interest Charges", "OPTION 1:"; longer without a closing stop); where two kinds follow each other ("OPTION 1:" over "Daily Balance (Including New Transactions) Method."), the kind met first is the outer one. A bold line ending in ":" with plain text under it is that paragraph's title ("How We Will Calculate Your Balance:", its ":" in regular weight in Gap Cobrand); after the pricing table such notes are "Under the table". Sub-items: a short bold run-in ending in "." or ":" ("Grace Period on Purchases."); a bold opening sentence is text
- ruled tables: a bold label and its text; a label with nothing beside it heads the dashed rows under it ("Transaction Fees:" > "- Balance Transfer"); the web page breaks words in the narrow label boxes with no hyphen ("Annual Percentage Rate (APR) Pu" / "rchases"), joined
- page furniture: the print date and page title (head), the web address (foot) recorded; "n/N" and the "GiveFeedback" tab printed sideways at the right edge left out
Check: every word of all 6 documents in the output, none missing or extra (a word broken at a box's edge counted joined).

Shared clean-up fixed 11 Dec 2026: the rule joining letter-spaced words ("W e" -> "We") joined any capital standing alone with the next word ("Where B is" -> "Bis", "Regulation Z require" -> "Zrequire"). It now joins only the letter-spaced words seen ("W e", "T he", "W hile", "W ithin", "D escription", "A ny"). Rebuilt: Citi's own-card agreements (the Flex Plan formula, 14 cards: "B x", "B is", "D is", "N is" restored); nothing else changed.
