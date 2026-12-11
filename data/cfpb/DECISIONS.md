# Decisions: card agreements from the CFPB database

What was decided about which agreements to read, newest first. Each entry: the decision, what it covers, and when to come back to it.

## 11 Dec 2026: Barclays: Barclaycard and Gap Cobrand read; Gap Private Label left out for now

**Files** (2026 Q2, from the bulk zip, folder "BARCLAYS BANK DELAWARE"): 9 documents, three products of three documents each, a Cardmember Agreement ("SCA"), its Pricing Supplement and its Addendum: Barclaycard (Barclays' standard agreement), Gap Cobrand, Gap Private Label.

**Read: Barclaycard and Gap Cobrand**, Visa or Mastercard cards usable anywhere the network is taken (the agreement converts foreign transactions "For Mastercard Cards" and "For Visa Cards"; cash advances and balance transfers priced). Each read as one product: agreement, pricing supplement, addendum.

**Left out for now: store only, 1.** Gap Private Label: its Pricing Supplement gives "Not Applicable" for balance transfers and cash advances and its documents name no card network. Downloaded, nothing extracted; to be read with the other banks' store-only cards.

## 11 Dec 2026: U.S. Bank: all 6 agreements read

**Files** (2026 Q2, from the bulk zip, folder "U.S. BANK NATIONAL ASSOCIATION"): 6 agreements, each covering a group of Visa and Mastercard cards rather than one card, named here by the form code printed at their end:
- U.S. Bank's own: 03_USB_CLASSIC_GOLD_PLAT (Visa and Mastercard Classic, Gold and Platinum), 04_USB_NO_PRESET_SPEND_LIMIT (Visa Signature and World Mastercard), 06_USB_LINE_OF_CREDIT (Visa Personal Line of Credit, an "Account Agreement")
- Elan Financial Services (U.S. Bank's card issuer for partner institutions): z01_ELAN_CLASSIC_GOLD_PLAT, z02_ELAN_NO_PRESET_SPEND_LIMIT (Visa Signature, Visa Infinite, World and World Elite Mastercard), z16-ELAN FIDELITY (Visa Signature and Visa Signature Elite)

**All read:** every one is a Visa or Mastercard card usable anywhere the network is taken; there is no store card and no Spanish version. The downloader's saved names ("FR006213482-255572.pdf") drop the archive's descriptive part ("FR006213482_03_USB_2Q2026"); the manifest keeps the full name in its source address.

## 11 Dec 2026: Wells Fargo: the 13 English cards usable anywhere read; the store card, the Spanish versions and a 2022 copy left out

**Files** (2026 Q2, from the bulk zip): Wells Fargo Bank, N.A., 28 agreements (14 in English, 14 Spanish versions, "Tarjeta ..."); Wells Fargo & Company, the "Wells Fargo Active Cash Card" agreement filed twice (identical copies, "-357807.pdf" and "-357807_1_0688200000086tCAAQ.pdf").

**Read: 13 English agreements of Wells Fargo Bank**, each a Visa or Mastercard card usable anywhere the network is taken: Active Cash, Autograph, Autograph Journey, Reflect, Attune World Elite, Choice Privileges, Choice Privileges Select, One Key, One Key+, The Private Bank By Invitation, Wells Fargo Advisors By Invitation, Premier Autograph Visa Infinite, Private Bank Visa Infinite.

**Left out for now: store only, 1.** "Wells Fargo Retail Services Private Label": purchases only (an APR for purchases, no cash advances or balance transfers, no card network named). Downloaded, nothing extracted; to be read with the other banks' store-only cards.

**Not read: the 14 Spanish versions**, as for Chase and Bank of America. Downloaded, nothing extracted.

**Not read: Wells Fargo & Company's Active Cash Card agreement** (decided 11 Dec): a web page printed on 12/31/22, filed again in 2026 Q2; Wells Fargo Bank files the current Active Cash agreement (printed 6/30/26), which is read. Downloaded, nothing extracted.

## 11 Dec 2026: Bank of America: the 21 English agreements read; the 10 Spanish versions not read

**Files** (2026 Q2, from the bulk zip, folder "BANK OF AMERICA, NATIONAL ASSOCIATION"): 31 agreements, 21 in English and 10 Spanish versions of English ones.

**Read: all 21 English agreements.** Every one is a Visa or Mastercard card, usable anywhere the network is taken (each cover page names its network: "Visa and Visa Signature are registered trademarks ...", "Mastercard and World Mastercard ..."), so none is left out; there is no store-only card. Four are secured cards (BankAmericard Secured; Customized Cash, Travel and Unlimited Cash Rewards Secured), with a security agreement for the deposit account before the credit card agreement.

**Not read: the 10 Spanish versions** (BankAmericard, BankAmericard Secured, Customized Cash Rewards and Secured, Premium Rewards, Premium Rewards Elite, Travel Rewards Secured and Travel Rewards, Unlimited Cash Rewards and Secured), as for Chase's Spanish agreements. Downloaded, nothing extracted.

## 11 Dec 2026: American Express: all 27 agreements read

**Files** (2026 Q2, from the bulk zip, folder "AMERICAN EXPRESS NATIONAL BANK"): 27 agreements.

**All read: every one is an American Express network card**, usable anywhere the network is taken, so the principle used for Citi and Capital One leaves none out. That includes the charge cards (Platinum, Gold, Green, Centurion, and the Platinum cards of Charles Schwab, Goldman Sachs and Morgan Stanley), which have Pay Over Time instead of a purchase APR. There is no store-only card.

**Two filed older agreements:** Blue from American Express ("As of: 12/31/2021") and the Morgan Stanley Credit Card ("As of: 09/30/2021") are older two-part agreements in a different layout, read as filed.

**Text under a black bar:** in the Centurion Card agreement, the line "Account Re-opening: $25 if your Account is cancelled, you ask us to re-open it, and we do so." is printed in black under the black bar "Cash Advance and P2P Limits", so it cannot be seen on the page. It is kept in `amex_text_2026_Q2.csv`, marked "(hidden under a bar)", and not shown in the card's Markdown.

## 11 Dec 2026: Capital One and Discover: cards usable anywhere are read; store-only cards left out for now

**Principle** (as for Citi). A card usable anywhere on a payment network is read; a card usable only at a store is left out for now and read later.

**Files** (2026 Q2, downloaded from the issuer pages): Capital One, N.A., 20 agreements; Discover Bank, 2 agreements ("Prime" and "Near Prime" Cardmember Agreements). Discover belongs to Capital One but files separately; Capital One also files a "Discover by Capital One" agreement.

**How each card was placed: by what its agreement says.** A Capital One network card's agreement defines a "Payment Card Network" ("Visa Inc., Mastercard International Incorporated, or any other network provider") and gives terms for cash advances and balance transfers. A store card's agreement has none of these. The Discover agreements give cash advance and balance transfer terms and refer to a payment network and to merchants that may refuse the card: Discover's own network, so Visa and Mastercard aren't named.

**Read: usable anywhere, 19 agreements.**
- Capital One's own cards, 5: Consumer Cards; Consumer No Preset Spending Limit Cards; Consumer Secured Cards; Visa Signature and World Mastercard Cards; Discover by Capital One.
- Union and affinity cards, 2: Teamster Privilege; Union Plus.
- Store and brand co-branded network cards, 10: BJ's Mastercard; Bass Pro Shops CLUB; Cabela's CLUB; Kohl's Rewards Visa; REI Co-op Mastercard; T-Mobile Visa; Key Rewards Visa, Pottery Barn Key Rewards Visa, West Elm Key Rewards Visa, Williams Sonoma Key Rewards Visa (these four are the same text word for word: one card program filed under four names).
- Discover Bank, 2: Prime; Near Prime. (Their file names say "Updates", but they are full agreements, about 4,300 words each, starting with the pricing schedule.)

Read 11 Dec 2026: `capitalone_2026Q2/<Card>.md`, `capone_text_2026_Q2.csv`. The No Preset Spending Limit agreement has no balance transfer terms; it is still a network card with cash advances, so it is in.

**Left out for now: store only, 3.** Kohl's (its one mention of a cash advance is a stock phrase in the promise to pay; no cash advance fee or rate, no network); Menards BIG; Neiman Marcus / Bergdorf Goodman. Downloaded, nothing extracted.

**When to come back:** with Citi's store-only cards, after the general-purpose cards of the other large issuers.

## 10 Dec 2026: Citi: cards usable anywhere are read; store-only cards left out for now

**Principle.** A card that can be used anywhere (on a card network: Visa, Mastercard, American Express) is read, whether it is Citi's own or co-branded with a store. A card that can only be used at a store or with participating merchants is left out for now and will be read later.

**How each card was placed: by what its agreement says, not by its name.** A network card's agreement defines "Transaction — A Balance Transfer, Cash Advance or Purchase" and has a Card Network convert purchases made in a foreign currency. A store-only card's agreement defines "Transaction — A Purchase" and names no card network. (Every agreement mentions ATMs, so that tells nothing.)

**Read: usable anywhere.**
- Citi's own cards, 14 (pricing table and Cardmember Agreement of each): read.
- Store co-branded network cards, 8, each an agreement ("Online CMA") and an addendum: Best Buy Visa, Bloomingdale's American Express, Dillard's Mastercard, L.L.Bean Mastercard (its agreement's file name doesn't say Mastercard; its text and its addendum "LLB_MC" do), Macy's American Express, Meijer Mastercard, Tractor Supply Visa, Wayfair Mastercard. Read 10 Dec 2026 (`citi_2026Q2/<Card>.md`, `citi_store_text_2026_Q2.csv`).

**Left out for now: store or merchant only (16 products).** Downloaded (`CITIBANK_N.A./2026_Q2/`), nothing extracted.
- Purchase-only agreements ("Transaction — A Purchase", no card network), 14: the store cards of Best Buy, Bloomingdale's, Dillard's, Macy's, Meijer, Home Depot, Tractor Supply and Wayfair; BrandSource, Electronics and Appliances, Home Furnishings, Jewelers Reserve and Volkswagen (cards for a network of dealers or merchants); Citi Pay (a credit line used at checkout).
- Purchases at the store, cash advances at ATMs, 2: Goodyear / Just Tires and Exxon Mobil ("Transaction — A Cash Advance or Purchase"; a card network only for cash advances in a foreign currency; no balance transfers; Exxon's files are named "PL", private label).

Copies among them: Best Buy (private label) filed in two versions ("vf", "vf2"); Goodyear / Just Tires under three filing numbers; Home Depot, Meijer (private label) and Tractor Supply Visa filed twice with identical copies. Also not read: the second, identical copy of the AAdvantage Platinum Select Cardmember Agreement (`..._1_068eq...pdf`).

**When to come back to the store-only cards:** after the general-purpose cards of the other large issuers (Capital One with Discover, American Express, Bank of America, Wells Fargo, U.S. Bank, Barclays).

## 10 Dec 2026: Chase's Spanish agreements not read

**Decision.** COL00035 and COL00036, the Spanish in-branch versions of Chase's Visa and Visa Signature or Infinite agreements, are downloaded but not read. Not needed (decided 10 Dec).

## 10 Dec 2026: Chase Bank USA's 2021 filings kept as history

**Decision.** The 25 agreements filed under Chase Bank USA, N.A. that are still in the 2026 bulk zips are 2021 agreements (Prime Rate as of 30 Sep 2021). The 2026 Q1 copies are downloaded and kept as history; they are not read.
