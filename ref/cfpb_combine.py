#!/usr/bin/env python3
"""One table for one issuer and quarter: a row per agreement, the same columns for every agreement.

Pages 1-2 (the rates and fees table): every box of the table and every note and footnote under it, word for word
(data/cfpb/table_text_<issuer>_<quarter>.csv, ref/cfpb_sections.py tables), in the order printed. After them, numbers
a script read from that printed text (APR low and high, fee $ and %; data/cfpb/table_long.csv, ref/cfpb_table.py),
marked "Number from p1-2"; the printed text is always beside them.
Page 3 on (the agreement text): every section, heading and column the agreement prints, with its text word for word
(data/cfpb/sections_<issuer>_<quarter>.csv, ref/cfpb_sections.py), in the order printed. No list of terms is decided
in advance; an item that only some agreements print still gets a column.

A blank is never left ambiguous; each reads one of:
  "none: not in this agreement"                   the line, heading or section isn't in this agreement
  "NOT FOUND: extraction failed, check the PDF"   a line every rates and fees table has, which the script couldn't read

Usage:
  python3 -I ref/cfpb_combine.py --quarter 2026_Q2 --issuer JPMORGAN_CHASE_BANK_NATIONAL_ASSOCIATION --out chase_2026Q2

Output:
  data/cfpb/<out>.csv          one row per agreement, one column per item (values)
  data/cfpb/<out>_quotes.csv   one row per agreement and item: value, the words it comes from, page
"""
import argparse, csv, os, re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")

# pages 1-2, in the order they appear on the page
TABLE = [
    ("purchase_apr_low", "Purchase APR, low"),
    ("purchase_apr_high", "Purchase APR, high"),
    ("my_chase_loan_apr_low", "My Chase Loan APR, low"),
    ("my_chase_loan_apr_high", "My Chase Loan APR, high"),
    ("transfer_apr_low", "Balance transfer APR, low"),
    ("transfer_apr_high", "Balance transfer APR, high"),
    ("cash_apr", "Cash advance APR"),
    ("penalty_apr_max", "Penalty APR (up to)"),
    ("due_days_after_close_min", "Due date: at least this many days after the cycle closes"),
    ("minimum_interest_charge", "Minimum interest charge ($)"),
    ("annual_fee", "Annual membership fee ($)"),
    ("pay_over_time_fee_max_percent", "Chase Pay Over Time fee, monthly, up to (%)"),
    ("transfer_fee_flat", "Balance transfer fee, at least ($)"),
    ("transfer_fee_percent", "Balance transfer fee (%)"),
    ("cash_fee_flat", "Cash advance fee, at least ($)"),
    ("cash_fee_percent", "Cash advance fee (%)"),
    ("foreign_fee_percent", "Foreign transaction fee (%)"),
    ("late_fee_max", "Late payment fee, up to ($)"),
    ("return_payment_fee_max", "Return payment fee, up to ($)"),
    ("return_check_fee", "Return check fee ($)"),
    ("over_limit_fee", "Over-the-credit-limit fee ($)"),
    ("late_fee_first", "Penalty fee, first time, at most ($)"),
    ("repeat_fee_window_periods", "Higher fee if repeated within (billing periods)"),
    ("prime_rate", "Prime Rate (%)"),
    ("prime_rate_date", "Prime Rate as of"),
    ("purchase_margin_low", "Purchase APR margin over Prime, low"),
    ("purchase_margin_high", "Purchase APR margin over Prime, high"),
    ("cash_margin", "Cash advance APR margin over Prime"),
    ("penalty_margin_max", "Penalty APR margin over Prime, up to"),
    ("max_apr", "Maximum APR"),
    ("max_apr_daily_rate", "Maximum APR: daily periodic rate (%)"),
]

# table lines only some agreements print: their absence means the agreement has no such item
OPTIONAL_TABLE = {"intro_apr_note", "annual_fee_authorized_user", "promo_programs", "over_limit_fee",
                  "pay_over_time_fee_max_percent", "my_chase_loan_apr"}
NONE_HERE = "none: not in this agreement"
FAILED = "NOT FOUND: extraction failed, check the PDF"
VERBATIM = {"minimum_formula", "grace_rule", "intro_apr_note"}


def table_value(name, value):
    if value in (None, "", "not stated", "no row in table"):
        return NONE_HERE if name in OPTIONAL_TABLE else FAILED
    # a list is joined with " | ", never ";": spreadsheets may read ";" as a column separator
    return value if name in VERBATIM else value.replace("; ", " | ")


SMALL = {"and", "or", "of", "the", "to", "for", "a", "an", "in", "on", "at", "by", "with"}


def footnote_subject(text):
    """Footnotes are lettered in order of use, so a letter means different things in different agreements ('c' is the
    Penalty APR in most, the Cash Advance APR in the Disney cards). A footnote is filed by its subject: its opening
    words, numbers left out ('We add ... to the Prime Rate to determine the Penalty APR')."""
    t = re.sub(r"\d[\d.,]*%?", "…", text)
    t = re.sub(r"… to …", "…", t)
    return re.split(r"\(|\. ", t)[0].strip(" .")[:100]


def section_key(s):
    """The same section printed with different titles in the two page layouts:
    'YOUR BILLING RIGHTS: KEEP THIS DOCUMENT FOR FUTURE USE' / 'Your Billing Rights';
    'ARBITRATION AGREEMENT PLEASE REVIEW -- IMPORTANT -- AFFECTS YOUR LEGAL RIGHTS' / 'Arbitration Agreement'."""
    s = re.sub(r"[^a-z0-9: ]+", " ", s.lower())
    s = re.sub(r": keep this document for future use.*$", "", s)
    s = re.sub(r" please review.*$", "", s)
    return re.sub(r"\s+", " ", s).strip(" :")


def nice(t):
    """A heading for display: printed capitals become title case ('PAYING US BACK' -> 'Paying Us Back')."""
    t = t.strip("“”\"' ")
    if not t.isupper():
        return t
    ws = t.title().split(" ")
    return " ".join(w.lower() if i and w.lower() in SMALL else w for i, w in enumerate(ws))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quarter", default="2026_Q2")
    ap.add_argument("--issuer", default="JPMORGAN_CHASE_BANK_NATIONAL_ASSOCIATION")
    ap.add_argument("--out", default="chase_2026Q2")
    a = ap.parse_args()

    with open(os.path.join(ROOT, "table_wide.csv"), newline="") as f:
        ids = [r for r in csv.DictReader(f) if r["quarter"] == a.quarter and r["issuer"] == a.issuer and r["language"] == "en"]
    files = {r["file"] for r in ids}
    with open(os.path.join(ROOT, "table_long.csv"), newline="") as f:
        table = {(r["file"], r["setting"]): r for r in csv.DictReader(f)
                 if r["quarter"] == a.quarter and r["issuer"] == a.issuer and r["file"] in files}
    with open(os.path.join(ROOT, "sections_%s_%s.csv" % (a.issuer, a.quarter)), newline="") as f:
        secs = [r for r in csv.DictReader(f) if r["file"] in files]
    with open(os.path.join(ROOT, "table_text_%s_%s.csv" % (a.issuer, a.quarter)), newline="") as f:
        ttext = [r for r in csv.DictReader(f) if r["file"] in files]
    t_cols, t_vals, t_pos = [], {}, {}
    for r in ttext:
        m = re.match(r"Footnote ([a-z])$", r["heading"])
        if m:
            r["heading"], r["text"] = "Footnote: " + footnote_subject(r["text"]), "(%s) %s" % (m.group(1), r["text"])
    for r in ttext:
        part = " > ".join(nice(x) for x in r["part"].split(" > "))
        key = (part, r["heading"])
        if key not in t_cols:
            t_cols.append(key)
        v = t_vals.setdefault((r["file"], key), {"text": [], "pages": []})
        v["text"].append(r["text"]); v["pages"].append(r["page"])
    seqs = {}
    for r in ttext:
        part = " > ".join(nice(x) for x in r["part"].split(" > "))
        sq = seqs.setdefault(r["file"], [])
        if (part, r["heading"]) not in sq:
            sq.append((part, r["heading"]))
    for f, sq in seqs.items():
        for i, k in enumerate(sq):
            t_pos.setdefault(k, []).append(i / max(1, len(sq) - 1))
    t_cols.sort(key=lambda k: sorted(t_pos[k])[len(t_pos[k]) // 2])

    # page 3 on: one column per (section, heading, part), in the order printed; the label uses the wording most
    # agreements print
    # foot-of-page text ('Copyright ©2024 JPMorgan Chase & Co. ...') is not a passage: its own column
    foot = {}
    for r in secs:
        if r["section"] == "(footer)":
            foot.setdefault(r["file"], [])
            if r["text"] not in foot[r["file"]]:
                foot[r["file"]].append(r["text"])
    secs = [r for r in secs if r["section"] != "(footer)"]
    text_cols, labels, vals = [], {}, {}
    pos, seq = {}, {}  # each column's place in each agreement's reading order (0 = first, 1 = last)
    for r in secs:
        key = (section_key(r["section"]), r["heading"].lower(), r["part"].lower())
        seq.setdefault(r["file"], [])
        if key not in seq[r["file"]]:
            seq[r["file"]].append(key)
    for f, ks in seq.items():
        for i, k in enumerate(ks):
            pos.setdefault(k, []).append(i / max(1, len(ks) - 1))
    for r in secs:
        key = (section_key(r["section"]), r["heading"].lower(), r["part"].lower())
        labels.setdefault(key, []).append((nice(r["section"]), r["heading"], nice(r["part"]) if r["part"] else ""))
        if key not in text_cols:
            text_cols.append(key)
        v = vals.setdefault((r["file"], key), {"text": [], "pages": [], "split": ""})
        v["text"].append(r["text"]); v["pages"].append(r["page"])
        v["split"] = v["split"] or r.get("split", "")
    # columns in the usual order: by the median place across the agreements; a heading's parts stay together, in the
    # order the page prints them (left column first)
    med = {k: sorted(v)[len(v) // 2] for k, v in pos.items()}
    head_pos = {}
    for k in med:
        head_pos[k[:2]] = min(head_pos.get(k[:2], 2), med[k])
    part_rank = lambda p: 0 if p in ("", "what it means to you", "what to do", "action") else 1
    text_cols = sorted(set(text_cols) | set(med), key=lambda k: (head_pos[k[:2]], part_rank(k[2]), k[2]))
    label = {}
    for key, ls in labels.items():
        _, head, part = max(set(ls), key=ls.count)
        sec = min(sorted({l[0] for l in ls}), key=len)  # the shorter title where the layouts word it differently
        label[key] = "Text p3+: " + " > ".join(x for x in (sec, head, part) if x)
    # a section whose printed title is longer than the column's (the layouts word it differently) keeps its printed
    # title at the start of its introduction, so no printed words are lost
    short = {key[0]: min(sorted({l[0] for l in ls}), key=len) for key, ls in labels.items()}
    titled = set()
    for r in secs:
        sk = section_key(r["section"])
        wordsof = lambda t: re.findall(r"[a-z0-9]+", (t or "").lower())
        if (r["file"], sk) in titled or wordsof(r["section"]) == wordsof(short.get(sk)):
            continue
        titled.add((r["file"], sk))
        v = vals.get((r["file"], (sk, "(section introduction)", "")))
        if v:
            v["text"][0] = "(Title as printed: %s) %s" % (r["section"], v["text"][0])

    wide, long_rows = [], []
    for r in sorted(ids, key=lambda r: r["col_code"]):
        row = {"Code": r["col_code"], "Product": r["product"] or "(no name in the filings)", "File": r["file"],
               "Printed at the foot of the pages": " / ".join(foot.get(r["file"], []))}
        for key in t_cols:
            v = t_vals.get((r["file"], key))
            lab = "Table p1-2: " + " > ".join(x for x in key if x)
            text = " ".join(v["text"]) if v else NONE_HERE
            row[lab] = text
            long_rows.append({"Code": r["col_code"], "Product": row["Product"], "Part": "Rates and fees table (pages 1-2)",
                              "Item": lab.split(": ", 1)[1], "Value": text, "Words in the agreement": text if v else "",
                              "Page": ",".join(sorted(set(v["pages"]))) if v else ""})
        for name, lab in TABLE:
            v = table.get((r["file"], name))
            row["Number from p1-2: " + lab] = table_value(name, v["value"] if v else None)
            long_rows.append({"Code": r["col_code"], "Product": row["Product"], "Part": "Numbers read from pages 1-2",
                              "Item": lab, "Value": row["Number from p1-2: " + lab],
                              "Words in the agreement": v["quote"] if v else "", "Page": v["page"] if v else ""})
        for key in text_cols:
            v = vals.get((r["file"], key))
            text = " ".join(v["text"]) if v else NONE_HERE
            pages = "-".join(sorted(set(v["pages"]), key=int)) if v else ""
            pages = pages if not pages or "-" not in pages else pages.split("-")[0] + "-" + pages.split("-")[-1]
            row[label[key]] = text
            long_rows.append({"Code": r["col_code"], "Product": row["Product"], "Part": "Agreement text (page 3 on)",
                              "Item": label[key].split(": ", 1)[1], "Value": text,
                              "Words in the agreement": text if v else "", "Page": pages})
        wide.append(row)
    head = ["Code", "Product", "File", "Printed at the foot of the pages"] + ["Table p1-2: " + " > ".join(x for x in k if x) for k in t_cols] + \
        ["Number from p1-2: " + lab for _, lab in TABLE] + [label[k] for k in text_cols]
    with open(os.path.join(ROOT, a.out + ".csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=head, quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(wide)
    with open(os.path.join(ROOT, a.out + "_quotes.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(long_rows[0]), quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(long_rows)
    print("%d agreements x %d columns (%d printed on pages 1-2, %d numbers read from them, %d from page 3 on) -> "
          "data/cfpb/%s.csv (+ _quotes.csv)" % (len(wide), len(head), len(t_cols), len(TABLE), len(text_cols), a.out))


if __name__ == "__main__":
    main()
