#!/usr/bin/env python3
"""Citi Cardmember Agreements: the text as printed, under the agreement's own sections and headings, page by page.

The agreement is one column, read top to bottom. What it prints, and how it is read:
  - page 1, the "Card Agreement Guide": each numbered section with its one-line description
  - numbered sections ("3" / "ANNUAL PERCENTAGE RATES & INTEREST CHARGES"), headings under them ("Minimum Payment
    Due"), sub-headings under those ("Penalty APR", the titles of the shaded example boxes); the text under each,
    word for word
  - section 4's fees table (Fee | Amount | About the Fee): one item per fee, its amount and its explanation
  - left out as page furniture: the running header "Section N — ... (continued)", "continued on next page", page
    numbers; the white titles on the blue bars ("Card Agreement Guide", "Card Agreement") and the form code at the
    foot ("089 v26") are kept as their own items
Headings are told from text by how they are printed (larger, bold, blue): that only decides where one passage ends
and the next begins; every word is kept.

Needs PyMuPDF (.venv). Usage:
  .venv/bin/python -I ref/cfpb_citi_agreement.py            # read the 14 agreements -> data/cfpb/citi_agreement_text_<quarter>.csv
  .venv/bin/python -I ref/cfpb_citi_agreement.py --check    # every word on every page against the output
"""
import argparse, collections, csv, glob, os, re, sys
import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfpb_sections import clean, is_bold

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")
ISSUER = "CITIBANK_N.A."
BLUE, WHITE = 0x0c5cab, 0xffffff
FORM = re.compile(r"^\d{3}[A-Z]?(/\d{3}[A-Z]?)* v\d+$")


def lines_of(page):
    """(x0, y0, x1, y1, text, bold, size, colour) for every line with text."""
    out = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            sp = [s for s in l["spans"] if s["text"].strip()]
            if sp:
                out.append((*l["bbox"], "".join(s["text"] for s in l["spans"]).strip(),
                            all(is_bold(s) for s in sp), max(s["size"] for s in sp), sp[0]["color"]))
    return out


def furniture(l, page):
    """Page furniture: not agreement text."""
    x0, y0, x1, y1, t, bold, size, colour = l
    if re.match(r"^Section \d+\s*[—–-].*\(continued\)$", t) and y0 < 40:
        return "running header"
    if t.lower() == "continued on next page":
        return "continued"
    if t.isdigit() and colour == BLUE and y0 > page.rect.height - 40:
        return "page number"
    return None


def h_rules(page):
    return sorted({round(it[1].y, 1) for g in page.get_drawings() for it in g["items"]
                   if it[0] == "l" and abs(it[1].y - it[2].y) < 1 and abs(it[1].x - it[2].x) > 100})


def fees_table(page, lines):
    """Section 4's table: the header line ('Fee', 'Amount', 'About the Fee'), rows between the ruled lines below it
    up to the next heading. Returns (top, bottom, rows), rows = [(y, fee, amount, about)], or None."""
    head = [l for l in lines if l[5] and l[4] in ("Fee", "Amount", "About the Fee")]
    if len({l[4] for l in head}) < 3:
        return None
    hy = min(l[1] for l in head)
    xs = sorted(l[0] for l in head if abs(l[1] - hy) < 3)  # the three columns start here
    nxt = min([l[1] for l in lines if l[1] > hy + 5 and l[5] and l[6] >= 10.5] + [page.rect.height])
    rules = [y for y in h_rules(page) if hy < y < nxt + 1]
    rows = []
    for a, b in zip(rules, rules[1:]):
        cells = ["", "", ""]
        for l in sorted([l for l in lines if a < (l[1] + l[3]) / 2 < b], key=lambda l: (round(l[1]), l[0])):
            k = max(i for i, x in enumerate(xs) if l[0] >= x - 4)
            cells[k] += " " + l[4]
        if any(c.strip() for c in cells):
            rows.append((a, *[clean(c) for c in cells]))
    return hy - 2, (rules[-1] if rules else hy), rows


def read(pdf):
    """[page, section, heading, subheading, part, text]."""
    doc = pymupdf.open(pdf)
    out = []
    st = {"section": "", "heading": "", "sub": "", "num": ""}

    def add(page, part, text, section=None, heading=None, sub=None):
        text = clean(text)
        if not text:
            return
        key = [section if section is not None else st["section"], heading if heading is not None else st["heading"],
               sub if sub is not None else st["sub"], part]
        if out and out[-1][1:5] == key:
            out[-1][5] += " " + text
        else:
            out.append([page] + key + [text])

    for pi, page in enumerate(doc):
        pno = pi + 1
        ls = lines_of(page)
        # titles on the blue bars and the form code: kept as their own items
        for l in ls:
            if l[7] == WHITE:
                add(pno, "", l[4], "(title)", "", "")
                if pno > 1:  # the bar 'Card Agreement' heads the text before section 1
                    st.update(section=clean(l[4]), heading="", sub="")
            elif FORM.match(l[4]) and l[6] < 7:
                add(pno, "", l[4], "(form code)", "", "")
        body = [l for l in ls if l[7] != WHITE and not (FORM.match(l[4]) and l[6] < 7) and not furniture(l, page)]
        if pno == 1:
            # the guide: a blue number, a blue title, a description
            items, cur = [], None
            # a number and its title sit on one line, a fraction of a point apart: read by line, then left to right
            for l in sorted(body, key=lambda l: (round(l[1] / 4), l[0])):
                if l[7] == BLUE and l[4].isdigit():
                    cur = [l[4], "", ""]; items.append(cur)
                elif l[7] == BLUE and l[5] and cur is not None and not cur[2]:
                    cur[1] += " " + l[4]
                elif cur is not None:
                    cur[2] += " " + l[4]
                else:
                    add(pno, "", l[4], "Card Agreement Guide", "(introduction)", "")
            for n, title, desc in items:
                add(pno, "", desc, "Card Agreement Guide", "%s %s" % (n, clean(title)), "")
            continue
        table = fees_table(page, body)
        events = []
        if table:
            top, bottom, rows = table
            body = [l for l in body if not (top <= (l[1] + l[3]) / 2 <= bottom)]
            events.append((top, "table", rows))
        events += [(l[1], "line", l) for l in body]
        for y, kind, obj in sorted(events, key=lambda e: (round(e[0]), e[1] == "line", e[2][0] if e[1] == "line" else 0)):
            if kind == "table":
                for _, fee, amount, about in obj:
                    st["sub"] = ""
                    add(pno, "Amount", amount, heading="Fees table: " + fee, sub="")
                    add(pno, "About the Fee", about, heading="Fees table: " + fee, sub="")
                st["heading"] = "(after the fees table)"
                continue
            x0, y0, x1, y1, t, bold, size, colour = obj
            if colour == BLUE and size >= 13:  # a section: its number, then its title
                if t.isdigit():
                    st["num"] = t
                else:
                    title = clean(t)
                    if st["section"].startswith(st["num"] + " ") and st.get("section_page") == pno and not st["heading"]:
                        st["section"] += " " + title  # a title on two lines
                    else:
                        st["section"] = "%s %s" % (st["num"], title)
                    st["heading"], st["sub"], st["section_page"] = "", "", pno
                continue
            if bold and size >= 10.6:
                st["heading"], st["sub"] = clean(t), ""
                continue
            if bold and 9.4 <= size < 10.6:
                st["sub"] = clean(t)
                continue
            add(pno, "", t)
    return out


def files_of(quarter):
    fs = sorted(glob.glob(os.path.join(ROOT, ISSUER, quarter, "*_Cardmember_Agreement-*.pdf")))
    return [f for f in fs if "_1_068" not in f]  # second copies, identical to the first


def check(quarter):
    """Every word on every page (page furniture left out, as the reader leaves it out) against every word in the
    output: section titles, headings, sub-headings, column names, text."""
    rows = list(csv.DictReader(open(os.path.join(ROOT, "citi_agreement_text_%s.csv" % quarter), newline="")))
    words = lambda t: re.findall(r"[a-z0-9]+", clean(t).lower())
    bad = 0
    for f in files_of(quarter):
        name = os.path.basename(f)
        doc = pymupdf.open(f)
        src = collections.Counter()
        for page in doc:
            for l in lines_of(page):
                if not furniture(l, page):
                    src.update(words(l[4]))
        out = collections.Counter()
        mine = [r for r in rows if r["file"] == name]
        seen = set()
        for r in mine:
            # each title counted once where it is printed: a section once, a heading once in its section, a
            # sub-heading once under its heading; my own labels ('Card Agreement Guide' as the guide's section name,
            # '(title)', 'Fees table:') are not printed words
            for key, v in ((("s", r["section"]), r["section"]), (("h", r["section"], r["heading"]), r["heading"]),
                           (("u", r["section"], r["heading"], r["subheading"]), r["subheading"])):
                if key in seen or not v or v.startswith("(") or v in ("Card Agreement Guide", "Card Agreement"):
                    continue
                seen.add(key)
                out.update(words(re.sub(r"^Fees table: ", "", v)))
            out.update(words(r["text"]))
        out.update(words("Fee Amount About the Fee"))  # the fees table's header, printed once
        lost, extra = src - out, out - src
        flag = "" if not lost and not extra else "  <-- check"
        bad += bool(flag)
        print("%-62s words %5d  missing %3d  extra %3d%s" % (name[:62], sum(src.values()), sum(lost.values()), sum(extra.values()), flag))
        if flag:
            print("     missing:", dict(list(lost.items())[:15]), "| extra:", dict(list(extra.items())[:15]))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quarter", default="2026_Q2")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        sys.exit(1 if check(a.quarter) else 0)
    rows = []
    for f in files_of(a.quarter):
        for pg, s, h, sub, part, t in read(f):
            rows.append(dict(file=os.path.basename(f), page=pg, section=s, heading=h, subheading=sub, part=part, text=t))
    out = os.path.join(ROOT, "citi_agreement_text_%s.csv" % a.quarter)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL)
        w.writeheader(); w.writerows(rows)
    print("%d passages from %d agreements -> %s" % (len(rows), len({r["file"] for r in rows}), os.path.relpath(out)))


if __name__ == "__main__":
    main()
