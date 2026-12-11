#!/usr/bin/env python3
"""Bank of America card agreements (Bank of America, N.A., the English agreements; the Spanish versions are not
read, as for Chase): the text as printed, under the document's own headings, page by page.

Layout (all 21):
  - page 1, a cover: the title in large bold ('Example of Credit Card Agreement for BankAmericard® Credit Card
    accounts') and a note at the foot about the issuer and trademarks
  - pages 2-3, "PRICING INFORMATION": a ruled table under a black bar (the bar's second line, 'Actual pricing will
    vary from one cardholder to another', is text). A row is a bold label and its text; the label's box may hold an
    indented note ('These APRs will vary with the market ...'), read before the text beside it, or indented
    sub-labels, each paired with the short amount on its line ('Balance Transfer % of Transaction' | '4% to 5%'); a
    bold label with nothing beside it heads the rows under it ('Account Fees'), and the table carries on over the page
    ('Foreign Transaction % of Transaction'). Under the table, notes by their bold run-ins ('How We Will Calculate
    Your Balance:')
  - from page 4, the "CREDIT CARD AGREEMENT" in two columns, read left then right. Headings, by how they are printed:
    bold capitals set large ('YOUR CONTRACT WITH US', 14-16 pt); bold capitals at text size ('FOREIGN TRANSACTIONS',
    one or two lines); a bold line in mixed case with no stop at its end, underlined or followed by plain text ('Keep
    This Document For Future Use', 'Process Arbitrator Appointment'). A bold sentence ending in a stop is text. A
    bold run-in ending in ':' that opens a paragraph is a sub-item ('Communication Revocation:')
  - page furniture: the page number left out; the copyright line kept as printed at the foot
Bold means set in a bold face. Lines are rebuilt from the characters (the printed letters, not hidden text).

Needs PyMuPDF (.venv). Usage:
  .venv/bin/python -I ref/cfpb_boa.py [--check | --markdown]
"""
import argparse, collections, csv, glob, os, re, sys
import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfpb_sections import clean, grid
from cfpb_capone import page_lines, dark_boxes, copyright_lines
from cfpb_amex import join_lines, lead_in, all_bold

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")
ISSUER = "BANK_OF_AMERICA_NATIONAL_ASSOCIATION"
PAGE_NO = re.compile(r"\d{1,2}")


def files(quarter):
    return sorted(f for f in glob.glob(os.path.join(ROOT, ISSUER, quarter, "*.pdf")) if "_English-" in f)


def card_of(fname):
    return re.sub(r"_English-\d+\.pdf$", "", fname).replace("_", " ")


def lines(page, clip=None):
    """page_lines, top to bottom; a list number or letter stored apart from its item ('2.' set a little lower than
    'Check Cash Advance: by an access check ...') joined to the text on its line."""
    ls = list(page_lines(page, clip))
    mid = lambda l: (l[1] + l[3]) / 2
    for m in sorted([l for l in ls if re.fullmatch(r"(?:\d{1,2}|[a-z])\.|[•●]", l[4].strip())], key=lambda l: -l[0]):
        nxt = [l for l in ls if l is not m and abs(mid(l) - mid(m)) < 3 and 0 <= l[0] - m[2] + 1 < 30]
        if not nxt:
            continue
        l = min(nxt, key=lambda l: l[0])
        ls.remove(l)
        ls[ls.index(m)] = (m[0], min(m[1], l[1]), l[2], max(m[3], l[3]), m[4] + " " + l[4],
                           m[5] + [(" ", False)] + l[5], max(m[6], l[6]))
    return sorted(ls, key=lambda l: (round(l[1]), l[0]))


def underlined(page, l):
    """A rule drawn just under the line, along most of it."""
    for g in page.get_drawings():
        for it in g["items"]:
            if it[0] == "l" and abs(it[1].y - it[2].y) < 1:
                y, a, b = it[1].y, min(it[1].x, it[2].x), max(it[1].x, it[2].x)
            elif it[0] == "re" and it[1].height < 1.5:
                y, a, b = it[1].y1, it[1].x0, it[1].x1
            else:
                continue
            if l[3] - 4 <= y <= l[3] + 2 and a <= l[0] + 3 and b >= l[0] + (l[2] - l[0]) * 0.8:
                return True
    return False


class Out:
    def __init__(self):
        self.rows = []

    def add(self, page, part, heading, sub, text, new=False, empty=False):
        text = clean(text if isinstance(text, str) else join_lines(text))
        if not text and not empty:
            return
        key = [part, heading, sub]
        if not new and self.rows and self.rows[-1][1:4] == key:
            self.rows[-1][4] = clean(join_lines([self.rows[-1][4], text]))
        else:
            self.rows.append([page] + key + [text])


class Reader:
    def __init__(self):
        self.out = Out()
        self.part, self.h = "", ["", "", ""]  # headings: large capitals, capitals, mixed case
        self.sub, self.list_only = "", False
        self.group, self.label = "", ""  # the pricing table's open label group and last label

    def heading(self):
        return " > ".join(x for x in self.h if x)

    def set_h(self, level, t):
        self.h = self.h[:level] + [clean(t)] + [""] * (2 - level)
        self.sub, self.list_only = "", False

    def add(self, pno, text, sub=None, new=False):
        self.out.add(pno, self.part, self.heading(), self.sub if sub is None else sub, text, new=new)

    # -- page 1 ------------------------------------------------------------------------------------------------
    def cover(self, pno, ls):
        big = max(l[6] for l in ls)
        for l in ls:
            if all_bold(l) and l[6] >= big - 0.1:
                self.out.add(pno, "(title)", "", "", l[4])
            else:
                self.out.add(pno, "Cover page", "", "", l[4])

    # -- pricing pages -----------------------------------------------------------------------------------------
    def pricing(self, page, pno, ls, rows):
        self.part = "Pricing Information"
        bars = dark_boxes(page)
        top, bottom = rows[0][0], rows[-1][1]
        for y0, y1, cells in rows:
            cl = [lines(page, clip=(x0, y0, x1, y1)) for x0, x1 in cells]
            if len(cells) == 1 or any(b.y0 - 1 <= (y0 + y1) / 2 <= b.y1 + 1 for b in bars):
                # the black bar: its first line the title, the next its text
                t = cl[0]
                if t:
                    self.set_h(0, t[0][4])
                    self.add(pno, [l[4] for l in t[1:]], sub="", new=True)
                self.group, self.label = "", ""
                continue
            lab, val = cl[0], [l for c in cl[1:] for l in c]
            x_lab = min([l[0] for l in lab] + [1e9])
            name = [l for l in lab if all_bold(l) and l[0] <= x_lab + 6]
            rest = [l for l in lab if l not in name]
            label = clean(join_lines([l[4] for l in name]))
            if label and not val and not rest:
                # a bold label with nothing beside it and nothing under it in its box ('Account Fees' where there is
                # no annual fee): kept as a label with no text; the next box has its own label ('Transaction Fees')
                self.out.add(pno, self.part, self.heading(), label, "", new=True, empty=True)
                self.group, self.label = "", ""
                continue
            if label:
                self.group = ""  # a box with its own label is not under the one before
            if label and name and rest and all(len(clean(l[4])) <= 12 for l in val):
                # indented sub-labels, each with the short amount on its line ('Transaction Fees' > ...)
                group = (self.group + " > " if self.group else "") + label
                self.pairs(pno, group, rest, val)
                self.label = group
                continue
            if not label and rest and all(len(clean(l[4])) <= 12 for l in val):
                self.pairs(pno, self.label or self.group, rest, val)  # carried on from the page before
                continue
            full = (self.group + " > " if self.group else "") + label if label else self.label
            self.add(pno, [l[4] for l in rest] + [l[4] for l in val], sub=full, new=True)
            self.label = full
        # under the table: notes by their bold run-ins
        below = [l for l in ls if (l[1] + l[3]) / 2 > bottom + 1]
        if below:
            self.h = [self.h[0], "Under the table", ""]
            self.flow(pno, below, page)

    def pairs(self, pno, group, labs, vals):
        subs = []
        for l in labs:
            if any(abs(v[1] - l[1]) < 3 for v in vals) or not subs:
                subs.append([l[1], [l[4]]])
            else:
                subs[-1][1].append(l[4])  # a sub-label on two lines
        for k, (y, ts) in enumerate(subs):
            ny = subs[k + 1][0] if k + 1 < len(subs) else 1e9
            self.add(pno, [v[4] for v in vals if y - 3 <= v[1] < ny - 3],
                     sub=(group + " > " if group else "") + clean(join_lines(ts)), new=True)

    # -- running text ------------------------------------------------------------------------------------------
    def flow(self, pno, ls, page):
        body = collections.Counter(round(l[6]) for l in ls).most_common(1)[0][0]
        prev, i = None, 0
        while i < len(ls):
            l = ls[i]
            t = clean(l[4])
            nxt = ls[i + 1] if i + 1 < len(ls) else None
            if re.fullmatch(r"CREDIT CARD AGREEMENT", t) and all_bold(l):
                self.part, self.h, self.sub = "Credit Card Agreement", ["", "", ""], ""
                prev = None; i += 1
                continue
            caps = all_bold(l) and not re.search(r"[a-z]", t) and re.search(r"[A-Z]{2}", t)
            if caps:
                # bold capitals: large, a heading; at text size, the heading under it; on two lines, joined
                block = [l]
                while nxt is not None and all_bold(nxt) and not re.search(r"[a-z]", nxt[4]) \
                        and abs(nxt[6] - l[6]) < 0.3 and nxt[1] - block[-1][1] < l[6] * 1.6:
                    i += 1; block.append(nxt); nxt = ls[i + 1] if i + 1 < len(ls) else None
                self.set_h(0 if l[6] >= body + 3 else 1, join_lines([b[4] for b in block]))
                prev = None; i += 1
                continue
            para = prev is None or l[1] - prev[1] > l[6] * 1.45 or re.search(r"[.:;]$", prev[4].strip())
            if para and all_bold(l) and nxt is not None and nxt[1] - l[1] < l[6] * 1.6 and lead_in(nxt) \
                    and not re.search(r"[.:;,]$", t):
                # a bold run-in on two lines ('Average Balance Method (including new Balance Transfers' / 'and new
                # Cash Advances): We calculate ...'): one sub-item
                ld = lead_in(nxt)
                self.sub = clean(join_lines([l[4], ld[0]]))
                self.list_only = not ld[1]
                self.add(pno, ld[1], new=True)
                prev = nxt; i += 2
                continue
            if all_bold(l) and para and not re.search(r"[.:;,]$", t) and len(t) < 80 \
                    and (underlined(page, l) or (nxt is not None and not all_bold(nxt))):
                # 'Keep This Document For Future Use', 'Process Arbitrator Appointment'; on two lines ('Your Rights If
                # You Are Dissatisfied With Your Credit Card' / 'Purchases'), joined
                block = [l]
                while nxt is not None and all_bold(nxt) and nxt[1] - block[-1][1] < l[6] * 1.6 \
                        and not re.search(r"[.:;,]$", nxt[4].strip()) and (underlined(page, nxt) or (
                            i + 2 < len(ls) and not all_bold(ls[i + 2]))):
                    i += 1; block.append(nxt); nxt = ls[i + 1] if i + 1 < len(ls) else None
                self.set_h(2, join_lines([b[4] for b in block]))
                prev = None; i += 1
                continue
            edge = min(m[0] for m in ls if (m[0] < page.rect.width / 2 - 10) == (l[0] < page.rect.width / 2 - 10))
            if self.list_only and l[0] < edge + 4 and not re.match(r"(?:[•●]|\d{1,2}\.|[a-z]\.)\s", t):
                # a run-in that is a whole sentence ending in ':' ('The reasons we may amend this Agreement include
                # the following:') covers only the list after it, its items and their lines indented; the first
                # line back at the column's edge ('"We", "us", and "our" mean ...') is under the heading again
                self.sub, self.list_only = "", False
            ld = lead_in(l) if para else None
            if ld and ld[1]:
                self.sub, self.list_only = clean(ld[0]), False
                self.add(pno, ld[1], new=True)
            elif ld:
                self.sub, self.list_only = clean(ld[0]), True
            else:
                self.add(pno, l[4])
            prev = l; i += 1

    def read_page(self, page, pno):
        h, w = page.rect.height, page.rect.width
        cop = copyright_lines(page)
        ls = []
        for l in lines(page):
            if PAGE_NO.fullmatch(l[4].strip()) and l[1] > h - 40:
                continue  # page number
            if l in cop:
                self.out.add(pno, "(footer)", "", "", l[4], new=True)
                continue
            ls.append(l)
        if not ls:
            return
        if pno == 1:
            return self.cover(pno, ls)
        rows = [r for r in grid(page) if r[0] < h - 60]
        if rows and pno <= 3:
            return self.pricing(page, pno, ls, rows)
        # two columns, left then right; a line across both (the agreement's title) first
        mid = w / 2
        across = [l for l in ls if l[0] < mid - 10 and l[2] > mid + 10]
        cols = [[l for l in ls if l not in across and l[0] < mid - 10], [l for l in ls if l not in across and l[0] >= mid - 10]]
        self.flow(pno, across + cols[0] + cols[1], page)


def read(pdf):
    r = Reader()
    for pi, page in enumerate(pymupdf.open(pdf)):
        r.read_page(page, pi + 1)
    return r.out.rows


def build(quarter):
    rows = []
    for f in files(quarter):
        name = os.path.basename(f)
        for pg, part, h, sub, t in read(f):
            rows.append(dict(card=card_of(name), issuer=ISSUER, file=name, page=pg, part=part, heading=h,
                             subheading=sub, text=t))
    out = os.path.join(ROOT, "boa_text_%s.csv" % quarter)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL)
        w.writeheader(); w.writerows(rows)
    print("%d passages from %d agreements -> %s" % (len(rows), len(files(quarter)), os.path.relpath(out)))


def check(quarter):
    """Every word printed on every page is in the output, none missing or extra (page numbers left out)."""
    rows = list(csv.DictReader(open(os.path.join(ROOT, "boa_text_%s.csv" % quarter), newline="")))
    words = lambda t: re.findall(r"[a-z0-9]+", clean(t).lower())
    bad = 0
    for f in files(quarter):
        name = os.path.basename(f)
        src = collections.Counter()
        for page in pymupdf.open(f):
            for l in page_lines(page):
                if not (PAGE_NO.fullmatch(l[4].strip()) and l[1] > page.rect.height - 40):
                    src.update(words(l[4]))
        out, seen, last = collections.Counter(), set(), None
        for r in (r for r in rows if r["file"] == name):
            if not r["part"].startswith("(") and r["part"] not in ("Cover page", "Credit Card Agreement",
                                                                     "Pricing Information") and ("p", r["part"]) not in seen:
                seen.add(("p", r["part"])); out.update(words(r["part"]))
            if r["part"] == "Credit Card Agreement" and ("p", r["part"]) not in seen:
                seen.add(("p", r["part"])); out.update(words(r["part"]))
            path = r["heading"].split(" > ") if r["heading"] else []
            for i, step in enumerate(path):
                k = ("h", r["part"], tuple(path[:i + 1]))
                if k not in seen and step != "Under the table":
                    seen.add(k); out.update(words(step))
            # a sub-item's title where it starts, not again where its text carries on after a page break
            subs = r["subheading"].split(" > ") if r["subheading"] and not r["subheading"].startswith("(") else []
            key = (r["part"], r["heading"], r["subheading"])
            if not r["part"].startswith("("):
                prev_subs = last[2].split(" > ") if last and last[:2] == key[:2] and last[2] else []
                for i, step in enumerate(subs):
                    if not (i < len(prev_subs) and prev_subs[:i + 1] == subs[:i + 1]):
                        out.update(words(step))
                last = key
            out.update(words(r["text"]))
        lost, extra = src - out, out - src
        flag = "" if not lost and not extra else "  <-- check"
        bad += bool(flag)
        print("%-55s words %5d  missing %3d  extra %3d%s" % (card_of(name)[:55], sum(src.values()),
              sum(lost.values()), sum(extra.values()), flag))
        if flag:
            print("     missing:", dict(list(lost.items())[:12]), "| extra:", dict(list(extra.items())[:12]))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quarter", default="2026_Q2")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args()
    if a.check:
        sys.exit(1 if check(a.quarter) else 0)
    if a.markdown:
        return markdown(a.quarter)
    build(a.quarter)


def markdown(quarter, name="boa_2026Q2"):
    """One file per card, standing alone: the cover, the pricing table and its notes, the agreement, each in the
    order printed under its own headings, the page after each passage. Passages are left out only by their reviewed
    text (data/cfpb/rules/dropped_passages.csv), as for the other banks."""
    from cfpb_markdown import text_key, REVIEWED_TEXT
    rows = list(csv.DictReader(open(os.path.join(ROOT, "boa_text_%s.csv" % quarter), newline="")))
    man = {r["file"]: r for r in csv.DictReader(open(os.path.join(ROOT, "manifest.csv"), newline=""))}
    out = os.path.join(ROOT, name)
    os.makedirs(out, exist_ok=True)
    cards = list(dict.fromkeys(r["card"] for r in rows))
    for card in cards:
        mine = [r for r in rows if r["card"] == card]
        f = mine[0]["file"]
        m = man.get(f, {})
        left = lambda r: bool(r["text"]) and text_key(r["text"]) in REVIEWED_TEXT
        n_left = sum(left(r) for r in mine if not r["part"].startswith("("))
        body = [r for r in mine if not r["part"].startswith("(") and not left(r)]
        lines = ["# %s" % card, "",
                 "| | |", "|---|---|",
                 "| Issuer | %s |" % ISSUER.replace("_", " "),
                 "| Filed in | %s |" % quarter.replace("_", " "),
                 "| File | %s |" % f,
                 "| Source | %s |" % m.get("source_url", ""),
                 "| Pages | %s |" % m.get("pages", ""),
                 "| Title as printed | %s |" % " ".join(r["text"] for r in mine if r["part"] == "(title)"),
                 "| Printed at the foot of the pages | %s |" % " / ".join(dict.fromkeys(
                     r["text"] for r in mine if r["part"] == "(footer)")), "",
                 "A Visa or Mastercard card, usable anywhere the network is taken (data/cfpb/DECISIONS.md). The text "
                 "word for word, under the document's own headings, in the order printed, with the page after each "
                 "passage.", "",
                 ("Left out here: %d passages, each read: not part of planning, or nothing to set (each listed with its reason in "
                  "data/cfpb/rules/dropped_passages.csv; the full text is in boa_text_%s.csv)." % (n_left, quarter))
                 if n_left else
                 "Left out here: nothing. No passage of this card has been reviewed for leaving out yet.", ""]
        cur = [None, None, None]
        for r in body:
            part, hd, sub = r["part"], r["heading"], r["subheading"]
            if part != cur[0]:
                lines += ["## " + part, ""]
                cur = [part, None, None]
            if hd != cur[1]:
                bits = hd.split(" > ") if hd else []
                old = cur[1].split(" > ") if cur[1] else []
                for i, b in enumerate(bits):
                    if i < len(old) and old[:i + 1] == bits[:i + 1]:
                        continue
                    lines += ["#" * min(3 + i, 6) + " " + b, ""]
                cur[1], cur[2] = hd, None
            if sub != cur[2]:
                bits = sub.split(" > ") if sub else []
                old = cur[2].split(" > ") if cur[2] else []
                for i, b in enumerate(bits):
                    if i < len(old) and old[:i + 1] == bits[:i + 1]:
                        continue
                    lines += [("**%s**" if i == 0 else "***%s***") % b, ""]
                cur[2] = sub
            if r["text"]:
                lines += ["%s (page %s)" % (r["text"], r["page"]), ""]
        fname = re.sub(r"[^A-Za-z0-9]+", "_", card).strip("_") + ".md"
        with open(os.path.join(out, fname), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
    print("%d Markdown files in data/cfpb/%s/" % (len(cards), name))


if __name__ == "__main__":
    main()
