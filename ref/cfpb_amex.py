#!/usr/bin/env python3
"""American Express card agreements (American Express National Bank): the text as printed, under the documents'
own headings, page by page. All the cards are American Express network cards (usable anywhere the network is
taken), credit and charge cards alike.

Layout A (25 cards, 'As of: 06/30/2026'): each PDF is several printed documents one after another, each with its
own form ID at the top and its own 'Page x of y' at the foot:
  - "Card Member Agreement: Part 1 of 3": the Rates and Fees Table (a ruled grid of label and text; 'Interest
    Rates' and 'Fees' on black bars; bullet sub-labels '• Balance Transfer' paired with the text on their line), a
    note under it, then "How Rates and Fees Work"; a page "This page intentionally left blank."
  - in some cards, a "Supplement to the Card Member Agreement" (the reward program)
  - "Card Member Agreement: Part 2 of 3" and, further on, "Part 3 of 3" and "Claims Resolution"
  One column of text. Headings, by how they are printed:
  - the document's title ('Card Member Agreement: Part 2 of 3', 'Supplement to the Card Member Agreement')
  - a larger bold line standing alone ('Rates and Fees Table', 'How Rates and Fees Work', 'How Your Reward
    Program Works', 'Claims Resolution'); a bold paragraph of the same size ending in a full stop is text
  - white text on a black bar ('About Payments')
  - a bold line alone ending in ':' ('How we may contact you:'): its sub-items follow, up to the next bar
  - a sub-item: a bold run-in ending in ':' opening a paragraph ('Late Payment:', 'Definitions:'); the stop may be
    in regular weight ('Your Card Member Agreement' + ':')
  Page furniture: 'Page x of y' left out; the form ID ('ID CLITE014', and the number printed beside it) kept as a
  form code; "This page intentionally left blank." kept as a page note.

Needs PyMuPDF (.venv). Usage:
  .venv/bin/python -I ref/cfpb_amex.py [--check | --markdown]
"""
import argparse, collections, csv, glob, os, re, sys
import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfpb_sections import clean, grid
from cfpb_capone import page_lines, dark_boxes

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")
ISSUER = "AMERICAN_EXPRESS_NATIONAL_BANK"
PAGE_NO = re.compile(r"Page \d+ of \d+")
LAYOUT_B = ("Blue_from_American_Express", "Morgan_Stanley_Credit_Card_")


def card_of(fname):
    return re.sub(r"\s*Card ?member Agreement-\d+\.pdf$", "", fname.replace("_", " "), flags=re.I).strip()


def files(quarter):
    return sorted(glob.glob(os.path.join(ROOT, ISSUER, quarter, "*.pdf")))


def join_lines(texts):
    """Lines of one passage joined with a space; a word broken at a line end after its hyphen is joined up
    ('person-to-' / 'person', 'non-' / 'binding', '1-800-778-' / '7879'), but not before 'and' / 'or' ('pre- and')."""
    out = ""
    for t in texts:
        t = t.strip()
        if not t:
            continue
        if re.search(r"[A-Za-z0-9]-$", out) and re.match(r"[A-Za-z0-9]", t) and not re.match(r"(?:and|or)\b", t):
            out += t
        else:
            out = (out + " " + t) if out else t
    return out


def lines_of(page, clip=None):
    """page_lines, with pieces of one printed line that the PDF stores apart joined, in order left to right: a bullet
    and its text ('•' at 48, 'your Account balance ...' at 66, the text stored first), on one baseline and close
    together. Raised TM set apart ('Amex Send (TM)'). Sorted top to bottom."""
    mid = lambda l: (l[1] + l[3]) / 2
    groups = []
    for l in sorted(page_lines(page, clip, marks_apart=True), key=lambda l: l[0]):
        g = next((g for g in groups if abs(mid(g[-1]) - mid(l)) < 3 and 0 <= l[0] - g[-1][2] + 1 < 30), None)
        if g:
            g.append(l)
        else:
            groups.append([l])
    out = []
    for g in groups:
        m = g[0]
        for l in g[1:]:
            m = (m[0], min(m[1], l[1]), l[2], max(m[3], l[3]), m[4] + " " + l[4],
                 m[5] + [(" ", m[5][-1][1] if m[5] else False)] + l[5], max(m[6], l[6]))
        out.append(m)
    return sorted(out, key=lambda l: (round(l[1]), l[0]))


def white(page, l):
    """The line is printed in white (as on a black bar)."""
    r = pymupdf.Rect(l[:4])
    for b in page.get_text("dict", flags=pymupdf.TEXT_IGNORE_ACTUALTEXT)["blocks"]:
        for ln in b.get("lines", []):
            for sp in ln["spans"]:
                if sp["text"].strip() and pymupdf.Rect(sp["bbox"]).intersects(r) and sp["color"] == 0xFFFFFF \
                        and clean(sp["text"]) in clean(l[4]):
                    return True
    return False


def all_bold(l):
    return all(b for t, b in l[5] if t.strip())


def lead_in(l):
    """A bold run opening the line, up to its first ':' (the ':' may be in regular weight right after the bold):
    (lead, the rest of the line), or None."""
    pieces = [(t, b) for t, b in l[5]]
    while pieces and not pieces[0][0].strip():
        pieces.pop(0)
    bold = ""
    for t, b in pieces:
        if not b and t.strip():
            break
        bold += t
    full = "".join(t for t, b in pieces)
    if not bold.strip():
        return None
    i = bold.find(":")
    if i < 0:
        rest = full[len(bold):]
        if rest.lstrip().startswith(":"):
            i = len(bold) + rest.index(":")
        else:
            return None
    lead = full[:i].strip()
    if not lead or len(lead) > 80 or lead.startswith("•"):
        return None
    return lead, full[i + 1:].strip()


class Out:
    def __init__(self):
        self.rows = []

    def add(self, page, part, heading, sub, text, new=False):
        text = clean(text if isinstance(text, str) else join_lines(text))
        if not text:
            return
        key = [part, heading, sub]
        if not new and self.rows and self.rows[-1][1:4] == key:
            self.rows[-1][4] = clean(join_lines([self.rows[-1][4], text]))
        else:
            self.rows.append([page] + key + [text])


class Reader:
    """Reads one PDF's pages in order, keeping the current headings."""

    def __init__(self):
        self.out = Out()
        self.part, self.h1, self.bar, self.group, self.sub = "", "", "", "", ""

    def heading(self):
        return " > ".join(h for h in (self.h1, self.bar, self.group) if h)

    def set_part(self, t):
        self.part, self.h1, self.bar, self.group, self.sub = clean(t), "", "", "", ""

    def set_h1(self, t):
        self.h1, self.bar, self.group, self.sub = clean(t), "", "", ""

    def set_bar(self, t):
        self.bar, self.group, self.sub = clean(t), "", ""

    def flow(self, pno, ls, body, bars):
        """Lines of running text, top to bottom."""
        prev = None
        i = 0
        while i < len(ls):
            l = ls[i]
            t = l[4]
            on_bar = any(b.y0 - 1 <= (l[1] + l[3]) / 2 <= b.y1 + 1 and b.x0 - 2 <= l[0] for b in bars)
            if on_bar and not white(self.page, l):
                # dark text under a black bar cannot be seen on the page (Centurion: 'Account Re-opening: $25 ...'
                # under 'Cash Advance and P2P Limits'): kept, marked, not read as the bar's title
                self.out.add(pno, "(hidden under a bar)", "", "", t, new=True)
                prev = None; i += 1
                continue
            if on_bar:
                self.set_bar(t)
                prev = None; i += 1
                continue
            if re.fullmatch(r"Card Member Agreement: Part \d of \d|Supplement to the Card Member Agreement", clean(t)):
                self.set_part(t)
                prev = None; i += 1
                continue
            nxt = ls[i + 1] if i + 1 < len(ls) else None
            if all_bold(l) and not re.search(r"[.:]$", t.strip()) and nxt is not None and any(
                    b.y0 - 1 <= (nxt[1] + nxt[3]) / 2 <= b.y1 + 1 for b in bars) and l[3] <= nxt[1] + 4:
                # a bold line alone right above a black bar, set no larger than the text: a heading (Charles Schwab
                # Platinum: 'How Your Reward Program Works' over the card's bar)
                self.set_h1(t)
                prev = None; i += 1
                continue
            if all_bold(l) and l[6] >= body + 0.9:
                # a block of larger bold lines: a heading, unless it is a paragraph ending in a full stop
                block = [l]
                while i + 1 < len(ls) and all_bold(ls[i + 1]) and abs(ls[i + 1][6] - l[6]) < 0.2 \
                        and ls[i + 1][1] - block[-1][1] < l[6] * 1.6:
                    i += 1; block.append(ls[i])
                text = " ".join(b[4] for b in block)
                if text.rstrip().endswith("."):
                    self.sub = ""
                    self.out.add(pno, self.part, self.heading(), "(text)", text, new=True)
                else:
                    self.set_h1(text)
                prev = None; i += 1
                continue
            para = prev is None or l[1] - prev[1] > l[6] * 1.3
            ld = lead_in(l) if para else None
            if ld and not ld[1] and all_bold(l):
                self.group, self.sub = clean(ld[0]), ""  # 'How we may contact you:'
            elif ld:
                self.sub = clean(ld[0])
                self.out.add(pno, self.part, self.heading(), self.sub, ld[1], new=True)
            else:
                self.out.add(pno, self.part, self.heading(), self.sub, t)
            prev = l; i += 1

    def table(self, pno, rows):
        """The Rates and Fees Table's rows: label and text; bullet sub-labels paired with the text on their line."""
        for y0, y1, cells in rows:
            if len(cells) < 2:
                continue
            cl = [lines_of(self.page, clip=(x0, y0, x1, y1)) for x0, x1 in cells]
            lab, txt = cl[0], [l for c in cl[1:] for l in c]
            subs, name = [], []
            for l in lab:
                if l[4].lstrip().startswith("•"):
                    subs.append([l[1], l[4].lstrip("• ").strip()])
                elif subs:
                    subs[-1][1] += " " + l[4]
                else:
                    name.append(l[4])
            name = clean(" ".join(name))
            if subs:
                for k, (sy, st) in enumerate(subs):
                    ny = subs[k + 1][0] if k + 1 < len(subs) else 1e9
                    self.out.add(pno, self.part, self.heading(), name + " > " + clean(st),
                                 [l[4] for l in txt if sy - 3 <= l[1] < ny - 3], new=True)
            else:
                self.out.add(pno, self.part, self.heading(), name, [l[4] for l in txt], new=True)

    def read_page(self, page, pno):
        self.page = page
        ls = lines_of(page)
        h = page.rect.height
        keep = []
        for l in ls:
            t = l[4]
            if PAGE_NO.fullmatch(clean(t)) and l[1] > h - 80:
                continue  # page number
            if l[1] < 40 and (re.fullmatch(r"ID [A-Z0-9_]+", t) or re.fullmatch(r"\d{5,}", t)):
                self.out.add(pno, "(form code)", "", "", t, new=True)
                continue
            if clean(t) == "This page intentionally left blank.":
                self.out.add(pno, "(page note)", "", "", t, new=True)
                continue
            keep.append(l)
        if not keep:
            return
        body = collections.Counter(round(l[6]) for l in keep).most_common(1)[0][0]
        bars = dark_boxes(page)
        rows = [r for r in grid(page) if len(r[2]) >= 2]
        if not rows:
            self.flow(pno, keep, body, bars)
            return
        # the Rates and Fees Table page: the title lines above, the table (its black bars between its rows), the
        # note under it
        inside = lambda l: any(r[0] <= (l[1] + l[3]) / 2 <= r[1] for r in rows)
        top = min([r[0] for r in rows] + [b.y0 for b in bars])
        bottom = rows[-1][1]
        above = [l for l in keep if (l[1] + l[3]) / 2 < top - 1]
        for l in above:
            if re.fullmatch(r"Card Member Agreement: Part \d of \d", clean(l[4])):
                self.set_part(l[4])
            elif all_bold(l) and l[6] >= body + 1.5:
                self.set_h1(l[4])
            else:
                # the lines under the title ('As of: 06/30/2026', 'Issuer: ...', the card's name): one item each
                self.out.add(pno, self.part, self.heading(), "", l[4], new=True)
        events = [(b.y0, "bar", b) for b in bars if top - 1 <= b.y0 <= bottom] + [(r[0], "row", r) for r in rows]
        for y, kind, x in sorted(events, key=lambda e: e[0]):
            if kind == "bar":
                on = [l for l in keep if x.y0 - 1 <= (l[1] + l[3]) / 2 <= x.y1 + 1]
                for l in on:
                    if not white(page, l):
                        self.out.add(pno, "(hidden under a bar)", "", "", l[4], new=True)
                self.set_bar(" ".join(l[4] for l in on if white(page, l)))
            else:
                self.table(pno, [x])
        self.bar, self.group, self.sub = "", "", ""
        below = [l for l in keep if (l[1] + l[3]) / 2 > bottom and not inside(l)]
        self.flow(pno, below, body, [])


def read_a(pdf):
    r = Reader()
    for pi, page in enumerate(pymupdf.open(pdf)):
        r.read_page(page, pi + 1)
    return r.out.rows


# ---- layout B ------------------------------------------------------------------------------------------------
B_CODE = re.compile(r"(?:Version|FDR|Doc) \d+|CMA[A-Z0-9]+")


def inner_head(l, prev, width):
    """A bold line standing alone inside running text ('Interest', 'ADB', 'Mediation', 'Initiating Arbitration'): all
    bold, short of the column's width, no stop at its end, opening a paragraph."""
    t = l[4].strip()
    return (all_bold(l) and l[2] - l[0] < width * 0.75 and not re.search(r"[.,;:]$", t) and len(t) < 70
            and not t.startswith(("●", "•")) and (prev is None or re.search(r"[.:;)]$", prev[4].strip())))


def lines_b(page, clip=None):
    """page_lines, top to bottom. Two text columns sit close together here, so only these pieces of one printed line
    stored apart are joined: a lone bullet and the text after it ('●' / 'Cash Advance'); a bold run-in ending in ':'
    and its sentence ('How we calculate interest:' / 'We use the Average Daily Balance ...')."""
    ls = list(page_lines(page, clip, marks_apart=True))
    mid = lambda l: (l[1] + l[3]) / 2
    starts = [l for l in ls if l[4].strip() in ("●", "•") or (all_bold(l) and l[4].rstrip().endswith(":"))]
    for m in sorted(starts, key=lambda l: l[0], reverse=True):
        if m not in ls:
            continue
        nxt = [l for l in ls if l is not m and abs(mid(l) - mid(m)) < 3 and 0 <= l[0] - m[2] + 1 < 30]
        if not nxt:
            continue
        l = min(nxt, key=lambda l: l[0])
        ls.remove(l)
        ls[ls.index(m)] = (m[0], min(m[1], l[1]), l[2], max(m[3], l[3]), m[4] + " " + l[4],
                           m[5] + [(" ", m[5][-1][1] if m[5] else False)] + l[5], max(m[6], l[6]))
    return sorted(ls, key=lambda l: (round(l[1]), l[0]))


class ReaderB(Reader):
    """Blue from American Express and the Morgan Stanley Credit Card ('As of: 12/31/2021', 09/30/2021):
      - Part 1 of 2: ruled tables (Rates and Fees Table; How Rates and Fees Work), a row with one cell is a part's
        title ('Interest Rates', 'Rates', 'Fees') or a line across the table; a text cell may hold two columns, read
        left then right; notes under the table by their bold lead-ins ('How we calculate interest:')
      - Part 2 of 2 (and the Supplement): rows between rules drawn from the left margin; the row's label in the left
        column (9 pt) is the sub-item; its text in one or two columns (8 pt), left then right; a bold line alone in
        the text ('Interest', 'ADB') is a sub-item of the row; section titles bold 11 pt ('About your payments'),
        larger bold lines are headings ('How Your American Express Account Works', 'Claims Resolution')
      - Claims Resolution: free text in three columns, read column by column; a bold line alone is a sub-item
      - page furniture: 'Page x of y' left out; 'Version 1122744', 'FDR 1122744', 'Doc 28549', 'CMAEUAOT0000025'
        kept as form codes"""

    def read_page(self, page, pno):
        self.page = page
        h = page.rect.height
        keep = []
        for l in lines_b(page):
            t = clean(l[4])
            if PAGE_NO.fullmatch(t) and l[1] > h - 80:
                continue
            if (l[1] < 45 or l[1] > h - 60) and B_CODE.fullmatch(t):
                self.out.add(pno, "(form code)", "", "", t, new=True)
                continue
            keep.append(l)
        if not keep:
            return
        body = collections.Counter(round(l[6]) for l in keep).most_common(1)[0][0]
        rows = grid(page)
        if rows:
            return self.table_page(page, pno, keep, rows, body)
        self.ruled_page(page, pno, keep, body)

    def title(self, l, body):
        """A title line: sets the part, heading or section; False if the line is not one."""
        t = clean(l[4])
        if re.fullmatch(r"Cardmember Agreement: Part \d of \d|Supplement to the Cardmember Agreement", t):
            self.set_part(t); return True
        if all_bold(l) and l[6] >= 11.6 and not t.endswith("."):
            self.set_h1(t); return True
        if all_bold(l) and l[6] >= 10.5 and l[6] >= body + 1.5 and not t.endswith("."):
            self.set_bar(t); return True
        return False

    def table_page(self, page, pno, keep, rows, body):
        top, bottom = rows[0][0], rows[-1][1]
        for l in [l for l in keep if (l[1] + l[3]) / 2 < top - 1]:
            if not self.title(l, body):
                self.out.add(pno, self.part, self.heading(), "", l[4], new=True)
        group, last = "", ""
        for y0, y1, cells in rows:
            cl = [lines_b(page, clip=(x0, y0, x1, y1)) for x0, x1 in cells]
            if len(cells) > 1 and not any(cl[1:]) and cl[0] and all(all_bold(l) for l in cl[0]):
                # a label with nothing beside it, its bullet sub-labels in the rows under it ('Penalty Fees' /
                # '● Late Payment')
                group = clean(" ".join(l[4] for l in cl[0]))
                continue
            if len(cells) == 1 or not any(cl[1:]):
                t = join_lines([l[4] for l in cl[0]])
                group = ""
                if cl[0] and all(all_bold(l) for l in cl[0]):
                    self.set_bar(t)
                else:
                    self.out.add(pno, self.part, self.heading(), "(line across the table)", t, new=True)
                continue
            lab = cl[0]
            x0, x1 = cells[1][0], cells[-1][1]
            txt = [l for c in cl[1:] for l in c]
            # two columns in the cell: lines starting in its right half are the right column
            split = x0 + (x1 - x0) * 0.45
            txt = sorted(txt, key=lambda l: (l[0] >= split, round(l[1]), l[0]))
            subs, name = [], []
            for l in lab:
                if l[4].lstrip().startswith(("•", "●")):
                    subs.append([l[1], l[4].lstrip("•● ").strip()])
                elif subs:
                    subs[-1][1] += " " + l[4]
                else:
                    name.append(l[4])
            name = clean(" ".join(name))
            if name:
                group = ""
            if not name and not subs and not group and last:
                # the label's box runs down beside several ruled text boxes (Blue: 'Penalty APR and When it Applies'
                # beside 'Prime Rate + 26.74% ... if you:', the list '1) make one or more late payments; ...', 'How
                # Long Will the Penalty APR Apply? ...'): the text carries on the row above
                self.out.add(pno, self.part, self.heading(), last, [l[4] for l in txt])
                continue
            last = name if not subs else ""
            if subs:
                for k, (sy, st) in enumerate(subs):
                    ny = subs[k + 1][0] if k + 1 < len(subs) else 1e9
                    self.out.add(pno, self.part, self.heading(), (name or group) + " > " + clean(st),
                                 [l[4] for l in txt if sy - 3 <= l[1] < ny - 3], new=True)
            else:
                # a table cell's text as printed: no sub-items inside it
                self.out.add(pno, self.part, self.heading(), name, [l[4] for l in txt], new=True)
        self.bar, self.group, self.sub = "", "", ""
        below = [l for l in keep if (l[1] + l[3]) / 2 > bottom + 1]
        self.flow(pno, below, body, [])

    def text(self, pno, label, ls, width):
        """A row's text: the label is the sub-item; a bold line alone in it a sub-item under the label."""
        self.sub = label or self.sub
        base = self.sub.split(" > ")[0]
        prev, first = None, bool(label)
        for l in ls:
            if inner_head(l, prev, width / (2 if any(m[0] - ls[0][0] > 150 for m in ls) else 1)):
                self.sub = base + " > " + clean(l[4]) if base else clean(l[4])
                first = True
            else:
                self.out.add(pno, self.part, self.heading(), self.sub, l[4], new=first)
                first = False
            prev = l

    def ruled_page(self, page, pno, keep, body):
        w = page.rect.width
        # row rules: horizontal lines drawn from the left margin
        rules = sorted({round(it[1].y, 1) for g in page.get_drawings() for it in g["items"]
                        if it[0] == "l" and abs(it[1].y - it[2].y) < 1 and min(it[1].x, it[2].x) < 45
                        and abs(it[1].x - it[2].x) > 60})
        titles = [l for l in keep if all_bold(l) and l[6] >= 10.5 and not l[4].strip().endswith(".")]
        cuts = sorted(set(rules + [l[1] - 0.5 for l in titles] + [l[3] + 0.5 for l in titles]))
        bands = list(zip([0] + cuts, cuts + [page.rect.height]))
        for a, b in bands:
            band = [l for l in keep if a <= (l[1] + l[3]) / 2 < b]
            if not band:
                continue
            ts = [l for l in band if l in titles]
            if ts:
                # a title on two lines ('How we calculate your' / ...) is one
                for l in ts:
                    self.title(l, body)
                band = [l for l in band if l not in ts]
                if not band:
                    continue
            # the row's label: the left column, set larger than the text, or (the Supplement, all one size) ending
            # before the text column, which starts by 200 (Claims Resolution's second column starts at 227)
            left = [l for l in band if l[0] < 160]
            right = [l for l in band if l[0] >= 160]
            labels = [l for l in left if l[6] >= body + 0.6]
            if not labels and left and right and max(l[2] for l in left) < min(l[0] for l in right) - 2 \
                    and min(l[0] for l in right) <= 200:
                labels = left
            flowing = [l for l in band if l[0] < 160 and l not in labels]
            if flowing and not labels:
                self.columns(pno, band)
                continue
            text = [l for l in band if l not in labels]
            tx = min([l[0] for l in text] + [w])
            text = sorted(text, key=lambda l: (l[0] - tx > 150, round(l[1]), l[0]))
            label = clean(" ".join(l[4] for l in labels))
            self.text(pno, label, text, w - tx)

    def columns(self, pno, band):
        """Free text in columns (Claims Resolution): columns by where the lines start, read one after another."""
        xs = sorted({round(l[0]) for l in band})
        cols = []
        for x in xs:
            if cols and x - cols[-1][-1] < 100:
                cols[-1].append(x)
            else:
                cols.append([x])
        starts = [c[0] for c in cols]
        col = lambda l: max(i for i, x in enumerate(starts) if l[0] >= x - 1)
        width = (starts[1] - starts[0]) if len(starts) > 1 else 200
        prev, first = None, False
        for l in sorted(band, key=lambda l: (col(l), round(l[1]), l[0])):
            if inner_head(l, prev, width):
                self.sub = clean(l[4]); first = True
            else:
                self.out.add(pno, self.part, self.heading(), self.sub, l[4], new=first)
                first = False
            prev = l


def read_b(pdf):
    r = ReaderB()
    for pi, page in enumerate(pymupdf.open(pdf)):
        r.read_page(page, pi + 1)
    return r.out.rows


def build(quarter):
    rows = []
    for f in files(quarter):
        name = os.path.basename(f)
        reader = read_b if name.startswith(LAYOUT_B) else read_a
        for pg, part, h, sub, t in reader(f):
            rows.append(dict(card=card_of(name), issuer=ISSUER, file=name, page=pg, part=part, heading=h,
                             subheading=sub, text=t))
    out = os.path.join(ROOT, "amex_text_%s.csv" % quarter)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL)
        w.writeheader(); w.writerows(rows)
    print("%d passages from %d agreements -> %s" % (len(rows), len(files(quarter)), os.path.relpath(out)))


def check(quarter):
    """Every word printed on every page is in the output, none missing or extra ('Page x of y' left out)."""
    rows = list(csv.DictReader(open(os.path.join(ROOT, "amex_text_%s.csv" % quarter), newline="")))
    words = lambda t: re.findall(r"[a-z0-9]+", clean(t).lower())
    bad = 0
    for f in files(quarter):
        name = os.path.basename(f)
        src = collections.Counter()
        for page in pymupdf.open(f):
            for l in page_lines(page, marks_apart=True):
                if not (PAGE_NO.fullmatch(clean(l[4])) and l[1] > page.rect.height - 80):
                    src.update(words(l[4]))
        out, seen, last = collections.Counter(), set(), None
        for r in (r for r in rows if r["file"] == name):
            # each title counted once where it is printed: the part, each step of the heading path, the sub-item
            if not r["part"].startswith("(") and ("p", r["part"]) not in seen:
                seen.add(("p", r["part"])); out.update(words(r["part"]))
            path = r["heading"].split(" > ") if r["heading"] else []
            for i, step in enumerate(path):
                k = ("h", r["part"], tuple(path[:i + 1]))
                if k not in seen:
                    seen.add(k); out.update(words(step))
            # a sub-item's title where it starts: not again where its text carries on after a page break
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


def markdown(quarter, name="amex_2026Q2"):
    """One file per card, standing alone: its documents in the order printed, under their own headings, the page
    after each passage. Passages are left out only by their reviewed text (data/cfpb/rules/dropped_passages.csv), as
    for the other banks. Text under a black bar, which the page does not show, is in the CSV only."""
    from cfpb_markdown import text_key, REVIEWED_TEXT
    rows = list(csv.DictReader(open(os.path.join(ROOT, "amex_text_%s.csv" % quarter), newline="")))
    man = {r["file"]: r for r in csv.DictReader(open(os.path.join(ROOT, "manifest.csv"), newline=""))}
    out = os.path.join(ROOT, name)
    os.makedirs(out, exist_ok=True)
    cards = list(dict.fromkeys(r["card"] for r in rows))
    for card in cards:
        mine = [r for r in rows if r["card"] == card]
        f = mine[0]["file"]
        m = man.get(f, {})
        n_left = sum(text_key(r["text"]) in REVIEWED_TEXT for r in mine if not r["part"].startswith("("))
        body = [r for r in mine if not r["part"].startswith("(") and text_key(r["text"]) not in REVIEWED_TEXT]
        lines = ["# %s" % card, "",
                 "| | |", "|---|---|",
                 "| Issuer | %s |" % ISSUER.replace("_", " "),
                 "| Filed in | %s |" % quarter.replace("_", " "),
                 "| File | %s |" % f,
                 "| Source | %s |" % m.get("source_url", ""),
                 "| Pages | %s |" % m.get("pages", ""),
                 "| Form codes | %s |" % " / ".join(r["text"] for r in mine if r["part"] == "(form code)"),
                 "| Page notes | %s |" % " / ".join("%s (page %s)" % (r["text"], r["page"]) for r in mine
                                                   if r["part"] == "(page note)"), "",
                 "An American Express network card, usable anywhere the network is taken (data/cfpb/DECISIONS.md). "
                 "The text word for word, under the documents' own headings, in the order printed, with the page "
                 "after each passage.", "",
                 ("Left out here: %d passages, each read: not part of planning, or nothing to set (each listed with its reason in "
                  "data/cfpb/rules/dropped_passages.csv; the full text is in amex_text_%s.csv)." % (n_left, quarter))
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
                bits = sub.split(" > ") if sub and not sub.startswith("(") else []
                old = cur[2].split(" > ") if cur[2] and not cur[2].startswith("(") else []
                for i, b in enumerate(bits):
                    if i < len(old) and old[:i + 1] == bits[:i + 1]:
                        continue
                    lines += [("**%s**" if i == 0 else "***%s***") % b, ""]
                cur[2] = sub
            lines += ["%s (page %s)" % (r["text"], r["page"]), ""]
        fname = re.sub(r"[^A-Za-z0-9]+", "_", card).strip("_") + ".md"
        with open(os.path.join(out, fname), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
    print("%d Markdown files in data/cfpb/%s/" % (len(cards), name))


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


if __name__ == "__main__":
    main()
