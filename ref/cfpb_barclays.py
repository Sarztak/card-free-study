#!/usr/bin/env python3
"""Barclays card agreements (Barclays Bank Delaware; the cards usable anywhere, data/cfpb/DECISIONS.md): the text as
printed, under the documents' own headings, page by page.

Each product is filed as three web pages printed to PDF (headed with the print date and the page's title, footed
with its web address and 'n/N', a 'GiveFeedback' tab printed sideways at the right edge): the Cardmember Agreement
('SCA', "Your Cardmember Agreement with Us"), its "Pricing Supplement to the Cardmember Agreement" and its "Addendum
to the Cardmember Agreement". Read in that order, each under its printed title. One column:
  - the title, bold and centred; an introduction set in bold (a bold paragraph is text)
  - headings: a short bold line standing alone ('Introduction.', 'Definitions.', 'Interest Rates and Interest
    Charges', 'OPTION 1:'); where two kinds follow each other ('OPTION 1:' over 'Daily Balance (Including New
    Transactions) Method.'), the kind met first in the document is the outer one
  - sub-items: a bold run-in ending in '.' or ':' that opens a paragraph ('Grace Period on Purchases.')
  - ruled tables (the pricing): a bold label and its text; a label with nothing beside it heads the dashed rows
    under it ('Transaction Fees:' > '- Balance Transfer'). The web page breaks words in the narrow label boxes with
    no hyphen ('Annual Percentage Rate (APR) Pu' / 'rchases'): a line filling its box and ending in a letter is joined
    to a next line starting in lower case, without a space
Page furniture: the print date and page title (head) and web address (foot) recorded; 'n/N' and the 'GiveFeedback'
tab left out.

Needs PyMuPDF (.venv). Usage:
  .venv/bin/python -I ref/cfpb_barclays.py [--check | --markdown]
"""
import argparse, collections, csv, glob, os, re, sys
import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfpb_sections import clean, grid
from cfpb_capone import page_lines
from cfpb_amex import join_lines, all_bold

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")
ISSUER = "BARCLAYS_BANK_DELAWARE"
PRODUCTS = [("Barclaycard", "Barclaycard"), ("GapCobrand", "Gap Cobrand")]
DOCS = ["SCA", "Pricing", "Addendum"]
COUNTER = re.compile(r"\d+/\d+")
EDGE = 730  # the 'GiveFeedback' tab, printed sideways past this


def files(quarter, stem):
    out = []
    for d in DOCS:
        fs = glob.glob(os.path.join(ROOT, ISSUER, quarter, "%s%s_*.pdf" % (stem, d)))
        assert len(fs) == 1, (stem, d, fs)
        out.append(fs[0])
    return out


def lines(page, clip=None):
    return sorted((l for l in page_lines(page, clip) if l[4].strip() and l[0] < EDGE),
                  key=lambda l: (round(l[1]), l[0]))


def boldish(l):
    """Set in bold, a closing ':' or '.' in regular weight aside (Gap Cobrand: 'How We Will Calculate Your
    Balance' + ':')."""
    pieces = [(t, b) for t, b in l[5] if t.strip()]
    while pieces and not pieces[-1][1] and re.fullmatch(r"\s*[:.]\s*", pieces[-1][0]):
        pieces.pop()
    return bool(pieces) and all(b for t, b in pieces)


VOCAB = set()  # the words of the product's three documents, for words broken in its table's text


def cell_text(ls, x1, text=False):
    """A table box's lines joined; a word the web page broke at the box's edge, with no hyphen, joined up. In a label
    ('Annual Percentage Rate (APR) Pu' / 'rchases'): a line filling the box, the next starting in lower case. In the
    text beside it, where whole words also wrap there ('... if' / 'you pay'), only when the two pieces make a word
    found elsewhere in the product's documents and the first piece is not one of its words ('the Pl' / 'an' ->
    'Plan'; 'chec' / 'ks'; 'Tran' / 'saction'); 'can' / 'not' stays apart."""
    out = ""
    for k, l in enumerate(ls):
        t = l[4].strip()
        a = re.search(r"([A-Za-z]+)$", out)
        b = re.match(r"([a-z]+)", t)
        broken = k and a and b and ls[k - 1][2] > x1 - 12
        if broken and text:
            broken = (a.group(1) + b.group(1)).lower() in VOCAB and a.group(1).lower() not in VOCAB
        if broken:
            out += t
        else:
            out = join_lines([out, t]) if out else t
    return out


class Out:
    def __init__(self):
        self.rows = []

    def add(self, page, part, heading, sub, text, new=False):
        text = clean(text if isinstance(text, str) else join_lines(text))
        if not text:
            return
        key = [part, heading, sub]
        # the passage before, past the page head and foot recorded between (a sentence running onto the next page
        # is one passage, its pages '4-5')
        last = next((r for r in reversed(self.rows) if not r[1].startswith("(")), None) \
            if not part.startswith("(") else (self.rows[-1] if self.rows else None)
        if not new and last is not None and last[1:4] == key:
            last[4] = clean(join_lines([last[4], text]))
            first = str(last[0]).split("-")[0]
            if str(page) != first:
                last[0] = "%s-%s" % (first, page)
        else:
            self.rows.append([page] + key + [text])


class Reader:
    def __init__(self, out, doc):
        self.out, self.doc = out, doc
        self.part, self.sub = "", ""
        self.styles, self.stack = [], []
        self.group = ""
        self.after_table = False  # the pricing's notes after its table
        self.fresh = False  # the next passage starts anew

    def heading(self):
        return " > ".join(x for x in self.stack if x)

    def add(self, pno, text, sub=None, new=False):
        new, self.fresh = new or self.fresh, False
        self.out.add(pno, self.part, self.heading(), self.sub if sub is None else sub, text, new=new)

    def set_heading(self, t):
        """Headings of two kinds, ending in ':' or not ('OPTION 1:' / 'Daily Balance ... Method.'): the kind met first
        in the document is the outer one."""
        kind = t.endswith(":")
        if kind not in self.styles:
            self.styles.append(kind)
        k = self.styles.index(kind)
        self.stack = self.stack[:k] + [clean(t.rstrip(":") if kind else t)]
        self.sub, self.group = "", ""

    def table(self, page, pno, rows):
        for y0, y1, cells in rows:
            cells = [c for c in cells if c[0] < EDGE]
            cl = [lines(page, clip=(a, y0, b, y1)) for a, b in cells]
            if not any(cl):
                continue
            label = clean(cell_text(cl[0], cells[0][1]))
            val = [cell_text(c, cells[k + 1][1], text=True) for k, c in enumerate(cl[1:]) if c]
            if label and not val:
                self.group = label.rstrip(":")  # 'Transaction Fees:', 'Additional Check Related Fees'
                continue
            if re.match(r"^[-•]\s", label) and self.group:
                name = self.group + " > " + re.sub(r"^[-•]\s*", "", label)
            else:
                name, self.group = label, ""
            self.add(pno, val, sub=name, new=True)

    def flow(self, pno, ls):
        prev, i = None, 0
        while i < len(ls):
            l = ls[i]
            t = clean(l[4])
            nxt = ls[i + 1] if i + 1 < len(ls) else None
            para = prev is None or l[1] - prev[1] > l[6] * 1.45 or re.search(r"[.:;]$", clean(prev[4]))
            gap_before = prev is None or l[1] - prev[1] > l[6] * 1.45
            gap_after = nxt is None or nxt[1] - l[1] > l[6] * 1.45
            # a bold line standing alone: no bold line right before or after it (a bold paragraph above, after a
            # paragraph's gap, doesn't count: 'Introduction.' under the bold introduction)
            alone = boldish(l) and (gap_before or not boldish(prev)) and (gap_after or not boldish(nxt))
            # or a short bold line opening a paragraph, a bold sentence under it running much wider from the same
            # margin ('Credit Information.' over 'You agree that we may request ...'; 'ARBITRATION.' over 'THIS
            # ARBITRATION PROVISION DOES NOT APPLY ...'; Gap's 'Termination/We May Suspend Or Close Your Account.')
            if not alone and boldish(l) and (gap_before or not boldish(prev)) and nxt is not None and boldish(nxt) \
                    and abs(nxt[0] - l[0]) < 3 and nxt[2] > l[2] + 150 and l[2] - l[0] < 300:
                alone = True
            # short, or longer without a closing stop ('Average Daily Balance (Including New Transactions) Method
            # (For Residents of Iowa at the Time of Account Opening)')
            if alone and para and (len(t) < 70 or (len(t) < 130 and not t.endswith("."))):
                if t.endswith(":") and nxt is not None and not boldish(nxt):
                    # a paragraph's title on its own line, its text on the next ('How We Will Calculate Your
                    # Balance:'); 'OPTION 1:' has a heading under it and stays a heading
                    if self.after_table:
                        self.stack, self.after_table = ["Under the table"], False
                    self.sub = t.rstrip(":")
                else:
                    self.set_heading(t)
                prev = l; i += 1
                continue
            lead = ""
            if para and l[5] and l[5][0][1] and not all_bold(l):
                b = l[5][0][0].strip()
                rest = l[4][len(l[5][0][0]):].strip() if l[4].startswith(l[5][0][0]) else ""
                if rest[:1] in (":", ".") and not re.search(r"[.:]$", b):
                    b, rest = b + rest[0], rest[1:].strip()  # the stop in regular weight
                if re.search(r"[.:]$", b) and len(b) < 70:  # a title ('Grace Period on Purchases.'), not a sentence
                    lead = b
            if lead:
                self.sub = clean(lead.rstrip(":."))  # 'Grace Period on Purchases.'
                self.add(pno, l[4][l[4].find(lead.rstrip(":.")) + len(lead.rstrip(":.")):].lstrip(" :."), new=True)
            else:
                self.add(pno, l[4])
            prev = l; i += 1

    def read_page(self, page, pno, first):
        h = page.rect.height
        ls = []
        for l in lines(page):
            t = clean(l[4])
            if l[1] < 25:
                self.out.add(pno, "(page header)", "", "", t, new=True)
            elif l[1] > h - 30:
                if not COUNTER.fullmatch(t):
                    self.out.add(pno, "(footer)", "", "", t, new=True)
            else:
                ls.append(l)
        if first:
            # the title: bold and centred, on one line or two ('Pricing Supplement to the' / 'Cardmember Agreement')
            # (a centred line ending the paragraph above it, 'Spanish and other languages.', is not the title)
            title = []
            for k, l in enumerate(ls):
                centred = l[0] > page.rect.width * 0.3 and all_bold(l)
                starts = k == 0 or l[1] - ls[k - 1][1] > l[6] * 1.6
                if centred and ((not title and starts) or (title and l[1] - title[-1][1] < l[6] * 1.6)):
                    title.append(l)
                elif title:
                    break
            self.part = clean(join_lines([l[4] for l in title]))
            self.out.add(pno, "(document)", "", "", self.part, new=True)
            # what is printed above the title ('Communications from us are generally available only in English ...')
            # is a passage of its own, apart from the introduction under the title
            if title:
                above = [l for l in ls if l[1] < title[0][1]]
                self.flow(pno, above)
                self.fresh = True
                ls = [l for l in ls if l not in title and l not in above]
        rows = [r for r in grid(page) if r[1] - r[0] > 4]
        inside = lambda l: any(r[0] <= (l[1] + l[3]) / 2 <= r[1] and r[2][0][0] - 2 <= l[0] for r in rows)
        events = [("line", l[1], l) for l in ls if not inside(l)] + [("rows", r[0], r) for r in rows]
        run = []
        for kind, y, x in sorted(events, key=lambda e: e[1]):
            if kind == "line":
                run.append(x)
                continue
            if run:
                self.flow(pno, run); run = []
            self.table(page, pno, [x])
            self.after_table = "Pricing" in self.doc
        if run:
            self.flow(pno, run)


def read(quarter, stem):
    VOCAB.clear()
    for f in files(quarter, stem):
        for page in pymupdf.open(f):
            for l in page_lines(page):
                # words inside a line only: a line's first or last word may be a broken piece ('Pl', 'an')
                VOCAB.update(w.lower() for w in re.findall(r"[A-Za-z]+", l[4])[1:-1])
    out = Out()
    for f in files(quarter, stem):
        d = pymupdf.open(f)
        r = Reader(out, os.path.basename(f))
        for pi, page in enumerate(d):
            start = len(out.rows)
            r.read_page(page, pi + 1, pi == 0)
            for row in out.rows[start:]:
                row.append(os.path.basename(f))
    return out.rows


def build(quarter):
    rows = []
    for stem, card in PRODUCTS:
        for pg, part, h, sub, t, f in read(quarter, stem):
            rows.append(dict(card=card, issuer=ISSUER, file=f, page=pg, part=part, heading=h, subheading=sub,
                             text=t))
    out = os.path.join(ROOT, "barclays_text_%s.csv" % quarter)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL)
        w.writeheader(); w.writerows(rows)
    print("%d passages from %d products -> %s" % (len(rows), len(PRODUCTS), os.path.relpath(out)))


def check(quarter):
    """Every word printed on every page is in the output, none missing or extra ('n/N' and the 'GiveFeedback' tab
    left out; a word broken at a box's edge counted joined)."""
    rows = list(csv.DictReader(open(os.path.join(ROOT, "barclays_text_%s.csv" % quarter), newline="")))
    words = lambda t: re.findall(r"[a-z0-9]+", clean(t).lower())
    bad = 0
    for stem, card in PRODUCTS:
        for f in files(quarter, stem):
            name = os.path.basename(f)
            src = collections.Counter()
            for page in pymupdf.open(f):
                for l in lines(page):
                    if not (COUNTER.fullmatch(clean(l[4])) and l[1] > page.rect.height - 30):
                        src.update(words(l[4]))
            out, seen, last = collections.Counter(), set(), None
            for r in (r for r in rows if r["file"] == name):
                path = r["heading"].split(" > ") if r["heading"] else []
                for i, step in enumerate(path):
                    k = ("h", r["part"], tuple(path[:i + 1]))
                    if k not in seen and step != "Under the table":
                        seen.add(k); out.update(words(step))
                subs = r["subheading"].split(" > ") if r["subheading"] else []
                key = (r["part"], r["heading"], r["subheading"])
                if not r["part"].startswith("("):
                    prev_subs = last[2].split(" > ") if last and last[:2] == key[:2] and last[2] else []
                    for i, step in enumerate(subs):
                        if not (i < len(prev_subs) and prev_subs[:i + 1] == subs[:i + 1]):
                            out.update(words(step))
                    last = key
                out.update(words(r["text"]))
            lost, extra = src - out, out - src
            # a word broken at a box's edge: two pieces in the PDF, one word read
            for w in list(extra):
                for k in range(1, len(w)):
                    if lost[w[:k]] and lost[w[k:]] and extra[w]:
                        n = min(lost[w[:k]], lost[w[k:]], extra[w])
                        lost[w[:k]] -= n; lost[w[k:]] -= n; extra[w] -= n
            lost, extra = +lost, +extra
            flag = "" if not lost and not extra else "  <-- check"
            bad += bool(flag)
            print("%-14s %-42s words %5d  missing %3d  extra %3d%s" % (card, name[:42], sum(src.values()),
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


def markdown(quarter, name="barclays_2026Q2"):
    """One file per product, standing alone: its Cardmember Agreement, Pricing Supplement and Addendum, each under its
    printed title and its own headings, in the order printed, the page after each passage. Passages are left out only
    by their reviewed text (data/cfpb/rules/dropped_passages.csv), as for the other banks."""
    from cfpb_markdown import text_key, REVIEWED_TEXT
    rows = list(csv.DictReader(open(os.path.join(ROOT, "barclays_text_%s.csv" % quarter), newline="")))
    man = {r["file"]: r for r in csv.DictReader(open(os.path.join(ROOT, "manifest.csv"), newline=""))}
    out = os.path.join(ROOT, name)
    os.makedirs(out, exist_ok=True)
    for stem, card in PRODUCTS:
        mine = [r for r in rows if r["card"] == card]
        fs = list(dict.fromkeys(r["file"] for r in mine))
        left = lambda r: text_key(r["text"]) in REVIEWED_TEXT
        n_left = sum(left(r) for r in mine if not r["part"].startswith("("))
        body = [r for r in mine if not r["part"].startswith("(") and not left(r)]
        meta = lambda part: " / ".join(dict.fromkeys(r["text"] for r in mine if r["part"] == part))
        lines = ["# %s" % card, "",
                 "| | |", "|---|---|",
                 "| Issuer | %s |" % ISSUER.replace("_", " "),
                 "| Filed in | %s |" % quarter.replace("_", " ")]
        for f in fs:
            m = man.get(f, {})
            lines.append("| File | %s (%s pages; %s) |" % (f, m.get("pages", ""), m.get("source_url", "")))
        lines += ["| Documents as titled | %s |" % meta("(document)"),
                  "| Printed at the head of the pages | %s |" % meta("(page header)"),
                  "| Printed at the foot of the pages | %s |" % meta("(footer)"), "",
                  "A Visa or Mastercard card, usable anywhere the network is taken (data/cfpb/DECISIONS.md). Three "
                  "web pages printed to PDF: the text word for word, under the documents' own headings, in the order "
                  "printed, with the page after each passage.", "",
                  ("Left out here: %d passages, each read: not part of planning, or nothing to set (each listed with its reason in "
                   "data/cfpb/rules/dropped_passages.csv; the full text is in barclays_text_%s.csv)." % (n_left, quarter))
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
            lines += ["%s (%s %s of %s)" % (r["text"], "pages" if "-" in r["page"] else "page", r["page"],
                                             re.sub(r"_\d+-\d+\.pdf$", "", r["file"])), ""]
        fname = re.sub(r"[^A-Za-z0-9]+", "_", card).strip("_") + ".md"
        with open(os.path.join(out, fname), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
    print("%d Markdown files in data/cfpb/%s/" % (len(PRODUCTS), name))


if __name__ == "__main__":
    main()
