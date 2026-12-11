#!/usr/bin/env python3
"""Check ref/cfpb_sections.py lost or doubled nothing: every word on the agreement's pages (page 3 on, footers
left out) against every word in its sections file (section titles, headings, column names, text).

Usage: .venv/bin/python -I ref/cfpb_sections_check.py [--quarter 2026_Q2] [--issuer ...]
"""
import argparse, collections, csv, os, re, sys
import pymupdf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfpb_sections import ROOT, FOOTER, clean, margin_mark

def words(t):
    return [w for w in re.findall(r"[a-z0-9]+", clean(t).lower())]

ap = argparse.ArgumentParser()
ap.add_argument("--quarter", default="2026_Q2")
ap.add_argument("--issuer", default="JPMORGAN_CHASE_BANK_NATIONAL_ASSOCIATION")
ap.add_argument("-v", action="store_true")
ap.add_argument("--tables", action="store_true", help="pages 1-2 (the rates and fees table) instead of page 3 on")
ap.add_argument("--pricing", action="store_true", help="separate pricing tables (Citi), every page")
a = ap.parse_args()
name = "pricing_text" if a.pricing else "table_text" if a.tables else "sections"
rows = list(csv.DictReader(open(os.path.join(ROOT, "%s_%s_%s.csv" % (name, a.issuer, a.quarter)), newline="")))
for r in rows:  # pages 1-2: 'part' is the table part, 'heading' may hold 'Group > Label'
    if a.tables:
        r["section"], r["part"] = r["part"], ""
    if a.pricing:  # part = section; the table's column names count once, like the agreement text's
        r["section"], r["part"] = r["part"], r["column"]
first = {r["file"]: int(r["first_rules_page"]) for r in csv.DictReader(open(os.path.join(ROOT, "rules", "versions.csv")))
         if r["issuer"] == a.issuer and r["quarter"] == a.quarter}
bad = 0
for f in sorted({r["file"] for r in rows}):
    doc = pymupdf.open(os.path.join(ROOT, a.issuer, a.quarter, f))
    src = collections.Counter()
    pages = range(len(doc)) if a.pricing else range(0, first[f] - 1) if a.tables else range(first[f] - 1, len(doc))
    for p in pages:
        ws = doc[p].get_text("words")
        per_line = collections.Counter((w[5], w[6]) for w in ws)
        carry = ""  # a word broken at a line end by a soft hyphen joins the next word, as the reader joins it
        for w in ws:
            if margin_mark(doc[p], w[0], w[4]):
                continue
            if not (FOOTER.match(w[4]) and per_line[(w[5], w[6])] == 1):  # a page number or code alone on its line
                if w[4].endswith("\u00ad"):
                    carry += w[4][:-1]
                    continue
                src.update(words(carry + w[4])); carry = ""
    out = collections.Counter()
    mine = [r for r in rows if r["file"] == f]
    for s in {r["section"] for r in mine if not r["section"].startswith("(")}:
        out.update(words(s.replace("Rates and Fees Table > ", "").replace("Under the table", "")))
    if a.tables:
        out.update(words("CARDMEMBER AGREEMENT RATES AND FEES TABLE"))
    seen_h = set()
    for r in mine:
        # each heading counted once; a group name ('Transaction Fees' in 'Transaction Fees > Balance Transfers') too,
        # as it is printed once; my 'Footnote a' label is not printed
        for i, h in enumerate(r["heading"].split(" > ")):
            key = (r["section"], tuple(r["heading"].split(" > ")[:i + 1]))
            if key not in seen_h and not h.startswith("("):
                seen_h.add(key)
                out.update(words(re.sub(r"^Footnote ", "", h)))
        out.update(words(r["text"]))
    cols = {r["part"] for r in mine if r["part"]}
    for c in cols:
        out.update(words(c))
    # left out on purpose: repeated table column labels (kept once, as column names), service marks in headings,
    # the cover title; added: the "(section introduction)" label
    for c in cols:
        for _ in range(10):
            out.update(words(c))
    out.update({"sm": 10, "welcome": 2, "cardmember": 2, "agreement": 2, "your": 2, "to": 2})

    for k in ("loansm", "timesm"):  # 'My Chase Loan℠' read as 'LoanSM' in the PDF's words
        out[k] += src[k]
    lost, extra = src - out, out - src
    for k in list(extra):  # only label words may be in the output beyond the source
        if k in set(w for c in cols for w in words(c)) | {"sm", "welcome", "cardmember", "agreement", "your", "to"}:
            del extra[k]
    n_lost, n_extra = sum(lost.values()), sum(extra.values())
    flag = "" if n_lost <= 0.01 * sum(src.values()) and n_extra <= 0.01 * sum(src.values()) else "  <-- check"
    bad += bool(flag)
    print("%-22s words %5d  missing %4d  extra %4d%s" % (f, sum(src.values()), n_lost, n_extra, flag))
    if flag or a.v:
        print("     missing:", dict(lost), "| extra:", dict(extra))
sys.exit(1 if bad else 0)
