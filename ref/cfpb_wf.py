#!/usr/bin/env python3
"""Wells Fargo card agreements (Wells Fargo Bank, N.A., the 13 English agreements usable anywhere; see
data/cfpb/DECISIONS.md): the text as printed, under the document's own headings, page by page.

Each agreement is a web page printed to PDF (headed with the print date and the page's title, footed with its web
address and 'n/N'), one column:
  - the title, and under it 'Consumer Credit Card Customer Agreement & Disclosure Statement ...'
  - "Table of Contents": the Parts and, under each, its numbered questions (links)
  - "Notice to California Cardholders" (with lines in Spanish, Chinese, Korean, Vietnamese and Tagalog)
  - the agreement, in Parts ('Part 1: Using Your Account'), each a list of numbered questions ('1. What is this
    contract?'), each followed by its answer and a 'back to the top' link; smaller headings inside an answer
    ('Providing Personal Information about Authorized Users'). The headings are set in their own heading font
    (a Type 3 font in these PDFs): a Part or question at its main size, a smaller heading smaller. Ruled tables in
    the answers: the first row names the columns ('Transaction Type | Details'), each row after is a label and its
    text; a row with no label carries on the row above across a page break
  - the "Pricing Addendum" ('Important Terms of Your Credit Card Account / Pricing Addendum for ... / As of ...'): a
    ruled table, 'Interest Rates and Interest Charges' and 'Fees' between its rows; a label with nothing beside it
    heads the indented rows under it ('Transaction Fees' > '• Balance Transfers', 'Penalty Fees' > 'Late
    Payment'); notes under it by their bold headings ('How we will calculate your balance'); the 'Interest Rate
    Calculation' table; form codes ('QSR-06032026-7406654.1.1', 'LRC-0924')
Page furniture: the print date, the page's title and its web address recorded as printed at the head and foot of
the pages; 'n/N' and the 'back to the top' links left out.

Two ways the PDFs' text differs from the print, read as printed:
  - the heading font stores its 'fi' ligature as 'f' ('specifc' stored, 'specific' printed): read as 'fi'
  - in the Private Bank Visa Infinite agreement, the fonts store the digit 1 as a blank as wide as a digit ('$ ,000'
    stored, '$1,000' printed; ' 2.74% -' for '12.74% -'; ' . What is this contract?' for '1. What is ...'): read
    as 1 (blank_ones in cfpb_capone). The same fonts store the Vietnamese 'ý' as a blank, left as stored.

Needs PyMuPDF (.venv). Usage:
  .venv/bin/python -I ref/cfpb_wf.py [--check | --markdown]
"""
import argparse, collections, csv, glob, os, re, sys
import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfpb_sections import clean, grid
from cfpb_capone import page_lines
from cfpb_amex import join_lines

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")
ISSUER = "WELLS_FARGO_BANK_NATIONAL_ASSOCIATION"
LINK = 0x2C3F64
COUNTER = re.compile(r"\d+/\d+")
BACK = re.compile(r"back to (?:the )?top\s*▲?", re.I)  # 'back to the top'; 'Back to top ▲' in two
ONE_BLANK = {}  # documents whose fonts store the digit 1 as a blank (blank_ones in cfpb_capone)


def files(quarter):
    return sorted(f for f in glob.glob(os.path.join(ROOT, ISSUER, quarter, "*.pdf"))
                  if not os.path.basename(f).startswith("Tarjeta") and "Retail_Services_Private_Label" not in f)


def card_of(fname):
    """The card's name from the file's original name in the CFPB archive (the saved name drops a '+': 'One Key+
    Mastercard Account Agreement' saved as 'One_Key_Mastercard_Account_Agreement')."""
    man = {r["file"]: r for r in csv.DictReader(open(os.path.join(ROOT, "manifest.csv"), newline=""))}
    n = man[fname]["source_url"].rsplit("/", 1)[-1] if fname in man else fname.replace("_", " ")
    n = re.sub(r"-\d+\.pdf$", "", n)
    return re.sub(r"\s+(Credit Card Agreement|Account Agreement)$", "", n)


def spans(page):
    return [(pymupdf.Rect(s["bbox"]), s["font"], s["size"], s["color"], s["text"])
            for b in page.get_text("dict", flags=pymupdf.TEXT_IGNORE_ACTUALTEXT)["blocks"]
            for l in b.get("lines", []) for s in l["spans"] if s["text"].strip()]


class Line:
    """A printed line: text from the characters (page_lines), style from the spans in it."""

    def __init__(self, l, sp):
        self.x0, self.y0, self.x1, self.y1, self.text, self.pieces, self.size = l
        self.text = self.text.strip()
        mine = [s for s in sp if pymupdf.Rect(self.x0 - 1, self.y0 - 1, self.x1 + 1, self.y1 + 1).contains(
            pymupdf.Point((s[0].x0 + s[0].x1) / 2, (s[0].y0 + s[0].y1) / 2))]
        self.head = [s for s in mine if "Type3" in s[1]]  # set in the heading font
        self.head_size = max([s[2] for s in self.head] + [0])
        self.link = bool(mine) and all(s[3] == LINK for s in mine)
        self.strong = bool(mine) and all("SemiBold" in s[1] or "Bold" in s[1] for s in mine if s[4].strip())
        # bold apart from a list number in regular weight before it ('1.' + 'How can you get Cash Advances ...')
        rest = [s for s in mine if s[4].strip() and not re.fullmatch(r"\s*\d*\s*\.\s*", s[4])]
        self.strong_rest = bool(rest) and all("SemiBold" in s[1] or "Bold" in s[1] for s in rest)


def bullets(page):
    """The list bullets, drawn as small shapes, not stored as text: an outlined circle '◦', a filled circle '•', a
    filled square '▪'. [(x0, y0, x1, y1, mark)]"""
    out = []
    for g in page.get_drawings():
        r = g["rect"]
        if 1.5 < r.width < 6 and abs(r.width - r.height) < 0.5:
            kinds = {it[0] for it in g["items"]}
            if kinds == {"c"}:
                out.append((r.x0, r.y0, r.x1, r.y1, "•" if g.get("fill") is not None else "◦"))
            elif kinds == {"re"} and g.get("fill") is not None:
                out.append((r.x0, r.y0, r.x1, r.y1, "▪"))
    return out


def lines(page, clip=None, sp=None):
    """The page's lines, top to bottom, each list item opening with its drawn bullet."""
    sp = spans(page) if sp is None else sp
    ls = sorted((Line(l, sp) for l in page_lines(page, clip, fi_ligature=True, one_blank=ONE_BLANK.get(id(page.parent), False)) if l[4].strip()),
                key=lambda l: (round(l.y0), l.x0))
    for x0, y0, x1, y1, mark in bullets(page):
        if clip and not (clip[0] <= x0 and x1 <= clip[2] and clip[1] <= y0 and y1 <= clip[3]):
            continue
        cy = (y0 + y1) / 2
        right = [l for l in ls if l.y0 - 1 <= cy <= l.y1 + 1 and 0 <= l.x0 - x1 < 20]
        if right:
            l = min(right, key=lambda l: l.x0)
            l.text = mark + " " + l.text
    return ls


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
    def __init__(self, doc):
        self.out = Out()
        self.part, self.q, self.h2, self.sub = "", "", "", ""
        self.styles, self.stack = [], []
        self.body = False  # past the table of contents
        self.qn = 0  # questions so far in this Part
        self.group, self.group_x = "", 0  # the addendum's open label
        sizes = collections.Counter(round(s[2], 1) for p in doc for s in spans(p) if "Type3" in s[1])
        self.main = sizes.most_common(1)[0][0]  # a Part's or question's size

    def heading(self):
        return " > ".join(x for x in (self.q, self.h2) if x)

    def small(self, style, text):
        text = re.sub(r"^[◦•▪]\s+", "", text)  # a heading printed as a bulleted item: its name without the bullet
        # a gap after the Vietnamese 'ậ' reads as a space ('Xác Nhậ n Về Người Thông Dịch' stored, 'Xác Nhận Về
        # Người Thông Dịch' printed); stored decomposed ('a' + two combining marks), matched either way, kept so
        text = re.sub("Nh(ậ|a\u0323\u0302|a\u0302\u0323) n", r"Nh\1n", text)
        """A smaller heading inside a question. Two styles are used, the heading font set small and a bold line in
        the text face, and neither always ranks above the other: within a question, the style met first is the
        outer heading ('Introductory and Promotional Rates' (bold) > 'Introductory Rates' (heading font);
        'Disputing Reported Information' (heading font) > 'By Mail' (bold))."""
        if style not in self.styles:
            self.styles.append(style)
        k = self.styles.index(style)
        self.stack = self.stack[:k] + [text]
        self.h2, self.sub = " > ".join(x for x in self.stack if x), ""

    def add(self, pno, text, sub=None, new=False):
        self.out.add(pno, self.part, self.heading(), self.sub if sub is None else sub, text, new=new)

    def read_page(self, page, pno, last):
        sp = spans(page)
        h = page.rect.height
        ls = []
        for l in lines(page, sp=sp):
            if l.y0 < 24:
                self.out.add(pno, "(page header)", "", "", l.text, new=True)
            elif l.y0 > h - 30:
                if not COUNTER.fullmatch(l.text):
                    self.out.add(pno, "(footer)", "", "", l.text, new=True)
            elif BACK.fullmatch(clean(l.text)):
                continue  # a link back to the table of contents
            else:
                ls.append(l)
        if not ls:
            return
        rows = grid(page)
        # the Pricing Addendum: from its title to the end
        # the addendum's title, bold and centred (the same words in the list of the contract's parts on page 3 are
        # text: 'Important Terms of Your Credit Card Account (Pricing Addendum)')
        if any(re.match(r"Important Terms of Your Credit Card Account", clean(l.text)) and l.strong
               and l.x0 > page.rect.width * 0.2 for l in ls):
            self.addm, self.body = True, True
        if getattr(self, "addm", False):
            return self.addendum(page, pno, ls, rows, sp)
        self.flow(page, pno, ls, rows, sp)

    # -- the agreement ------------------------------------------------------------------------------------------
    def flow(self, page, pno, ls, rows, sp):
        in_table = lambda l: any(r[0] <= (l.y0 + l.y1) / 2 <= r[1] and r[2][0][0] <= l.x0 for r in rows)
        done_rows = set()
        i = 0
        while i < len(ls):
            l = ls[i]
            t = clean(l.text)
            row = next((r for r in rows if r[0] <= (l.y0 + l.y1) / 2 <= r[1] and r[2][0][0] - 2 <= l.x0), None)
            if row is not None:
                if id(row) not in done_rows:
                    done_rows.add(id(row))
                    self.table_row(page, pno, row, sp)
                i += 1
                continue
            if pno == 1 and not self.part and t != "Table of Contents":  # above the table of contents: the title
                self.out.add(pno, "(title)", "", "", l.text)
                i += 1
                continue
            if l.head and not self.part:
                self.out.add(pno, "(title)", "", "", l.text)  # 'Consumer Credit Card Customer Agreement & ...'
                i += 1
                continue
            if t == "Table of Contents":
                self.part, self.q, self.h2, self.sub = "Table of Contents", "", "", ""
                i += 1
                continue
            if not l.head and l.strong_rest and self.body and re.match(r"\d+\.\s", t) and not in_table(l):
                # a question set in the bold text face, not the heading font (Choice Privileges, One Key: '1. How
                # can you get Cash Advances from ATMs?'): read as the questions in the heading font
                l.head, l.head_size = [None], self.main
            if l.head:
                # a heading on two lines joins up ('8. When do we apply specific transactions, fees, and' / ...)
                block = [l]
                while i + 1 < len(ls) and ls[i + 1].head and abs(ls[i + 1].head_size - l.head_size) < 0.2 \
                        and ls[i + 1].y0 - block[-1].y0 < l.size * 1.7 \
                        and not re.match(r"\s*(?:\d+)?\s*\.\s|Part \d+:", ls[i + 1].text) and not in_table(ls[i + 1]):
                    i += 1; block.append(ls[i])
                text = clean(join_lines([b.text for b in block]))
                nxt = next((m for m in ls[i + 1:] if m.head), None)
                self.heading_line(pno, text, l, nxt, page)
                i += 1
                continue
            prv = ls[i - 1] if i else None
            nxt = ls[i + 1] if i + 1 < len(ls) else None
            if self.body and l.strong and not l.head and len(t) < 70 and not in_table(l) \
                    and (prv is None or not prv.strong or prv.head) \
                    and (nxt is None or not nxt.strong or nxt.head or l.size > nxt.size * 1.015):
                # (or set a little larger than the bold paragraph after it: 'Certificación de Intérprete',
                # 'Sertipikasyon ng Tagapagsaling-wika' over their bold first sentences)
                # a bold line standing alone, set in the bold text face: a smaller heading ('Third-Party Fees',
                # 'Making Payments that Do Not Follow Our Instructions', 'Step 1: Calculate the daily balance.',
                # 'Certificación de Intérprete'); a bold paragraph's lines follow one another and stay text
                self.small("bold", t)
                i += 1
                continue
            self.add(pno, l.text)
            i += 1

    def heading_line(self, pno, text, l, nxt, page):
        main = abs(l.head_size - self.main) < 0.5  # '9. Interpreter Certification' set at 10.0 beside 10.35
        m = re.match(r"^(\d*)\s*\.\s+(.*)$", text)
        if main and re.match(r"Part \d+:", text):
            if self.body or (nxt is not None and re.match(r"\s*\d*\s*\.\s", nxt.text) and not nxt.link):
                self.body = True
                self.part, self.q, self.h2, self.sub, self.qn = text, "", "", "", 0
                self.styles, self.stack = [], []
            else:
                self.q, self.h2, self.sub = text, "", ""  # a Part's name in the table of contents
            return
        if main and m and self.body:
            self.qn += 1
            num = m.group(1)
            if int(num) != self.qn:
                print("  numbering: %s p%d %r after %d questions" % (self.name, pno, text[:40], self.qn - 1), file=sys.stderr)
            self.q, self.h2, self.sub = "%s. %s" % (num, m.group(2)), "", ""
            self.styles, self.stack = [], []
            return
        if main and not self.body:
            # 'Notice to California Cardholders', between the table of contents and Part 1
            self.part, self.q, self.h2, self.sub = text, "", "", ""
            self.styles, self.stack = [], []
            return
        self.small("head %.1f" % l.head_size, text)  # a smaller heading, or one inside an answer ('Transactions')

    def table_row(self, page, pno, row, sp):
        y0, y1, cells = row
        cl = [lines(page, clip=(x0, y0, x1, y1), sp=sp) for x0, x1 in cells]
        texts = [join_lines([l.text for l in c]) for c in cl]
        if all(c and all(l.strong for l in c) for c in cl) and len(cells) > 1:
            # the header row: it names the columns
            self.add(pno, " | ".join(clean(t) for t in texts), sub="(table header)", new=True)
            self.label = ""
            return
        if not clean(texts[0]) and getattr(self, "label", ""):
            self.add(pno, " | ".join(t for t in texts[1:] if t.strip()), sub=self.label)  # carried on
            return
        self.label = clean(texts[0])
        self.add(pno, " | ".join(t for t in texts[1:] if t.strip()), sub=self.label, new=True)

    # -- the pricing addendum -----------------------------------------------------------------------------------
    def addendum(self, page, pno, ls, rows, sp):
        rows = [r for r in rows if any(r[0] <= (l.y0 + l.y1) / 2 <= r[1] for l in ls)]
        inside = lambda l: any(r[0] - 1 <= (l.y0 + l.y1) / 2 <= r[1] + 1 and r[2][0][0] - 2 <= l.x0 <= r[2][-1][1] for r in rows)
        events = [("line", l.y0, l) for l in ls if not inside(l)] + [("row", r[0], r) for r in rows]
        for kind, y, x in sorted(events, key=lambda e: e[1]):
            if kind == "line":
                l, t = x, clean(x.text)
                m = re.match(r"(Important Terms of Your Credit Card Account)\s*(.*)$", t)
                if re.fullmatch(r"[A-Z]{2,4}-[0-9A-Z.\-]+", t):
                    self.out.add(pno, "(form code)", "", "", t, new=True)
                elif m:
                    # the addendum's title; the lines under it ('Pricing Addendum for ... Card', 'As of June 23,
                    # 2026') are its text (in four agreements the first of them is stored on the title's line)
                    self.part, self.q, self.h2, self.sub, self.group = m.group(1), "", "", "", ""
                    self.title_lines = True
                    if m.group(2):
                        self.add(pno, m.group(2), new=True)
                elif getattr(self, "title_lines", False) and l.strong:
                    self.add(pno, l.text, new=not re.search(r"[A-Za-z]$", self.out.rows[-1][4]))
                elif t in ("Interest Rates and Interest Charges", "Fees") and not l.strong:
                    self.q, self.h2, self.sub, self.group, self.title_lines = t, "", "", "", False  # a bar
                elif l.strong and not t.endswith(".") and len(t) < 80:
                    self.q, self.h2, self.sub, self.group, self.title_lines = t, "", "", "", False  # a note's heading
                else:
                    self.title_lines = False
                    self.add(pno, l.text)
                continue
            y0, y1, cells = x
            cl = [lines(page, clip=(a, y0, b, y1), sp=sp) for a, b in cells]
            if len(cells) == 1:
                t = join_lines([l.text for l in cl[0]])
                if t.strip():
                    self.q, self.h2, self.sub, self.group = clean(t), "", "", ""  # 'Interest Rate Calculation'
                continue
            lab, val = cl[0], [l for c in cl[1:] for l in c]
            name = clean(join_lines([l.text for l in lab]))
            if not name and not val:
                continue
            lx = min([l.x0 for l in lab] + [1e9])
            if name and not val:
                self.group, self.group_x = name, lx  # 'Transaction Fees', 'Penalty Fees'
                continue
            if self.group and lx > self.group_x + 0.5:
                name = self.group + " > " + re.sub(r"^•\s*", "", name)
            else:
                self.group = ""
            self.add(pno, [l.text for l in val], sub=name, new=True)


def read(pdf):
    doc = pymupdf.open(pdf)
    ONE_BLANK[id(doc)] = "Private_Bank_Visa_Infinite" in os.path.basename(pdf)
    r = Reader(doc)
    r.name = os.path.basename(pdf)[:30]
    for pi, page in enumerate(doc):
        r.read_page(page, pi + 1, pi == len(doc) - 1)
    return r.out.rows


def build(quarter):
    rows = []
    for f in files(quarter):
        name = os.path.basename(f)
        for pg, part, h, sub, t in read(f):
            rows.append(dict(card=card_of(name), issuer=ISSUER, file=name, page=pg, part=part, heading=h,
                             subheading=sub, text=t))
    out = os.path.join(ROOT, "wf_text_%s.csv" % quarter)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL)
        w.writeheader(); w.writerows(rows)
    print("%d passages from %d agreements -> %s" % (len(rows), len(files(quarter)), os.path.relpath(out)))


def check(quarter):
    """Every word printed on every page is in the output, none missing or extra ('n/N' and the 'back to the top'
    links left out); the PDF read the same way as by the reader."""
    rows = list(csv.DictReader(open(os.path.join(ROOT, "wf_text_%s.csv" % quarter), newline="")))
    words = lambda t: re.findall(r"[a-z0-9]+", clean(t).lower())
    bad = 0
    for f in files(quarter):
        name = os.path.basename(f)
        src = collections.Counter()
        for page in pymupdf.open(f):
            for l in page_lines(page, fi_ligature=True, one_blank="Private_Bank_Visa_Infinite" in name):
                t = clean(l[4])
                if (COUNTER.fullmatch(t) and l[1] > page.rect.height - 30) or BACK.fullmatch(t):
                    continue
                src.update(words(t))
        out, seen, last = collections.Counter(), set(), None
        for r in (r for r in rows if r["file"] == name):
            if not r["part"].startswith("(") and ("p", r["part"]) not in seen:
                seen.add(("p", r["part"])); out.update(words(r["part"]))
            path = r["heading"].split(" > ") if r["heading"] else []
            for i, step in enumerate(path):
                k = ("h", r["part"], tuple(path[:i + 1]))
                if k not in seen:
                    seen.add(k); out.update(words(step))
            subs = r["subheading"].split(" > ") if r["subheading"] and not r["subheading"].startswith("(") else []
            key = (r["part"], r["heading"], r["subheading"])
            if not r["part"].startswith("("):
                prev_subs = last[2].split(" > ") if last and last[:2] == key[:2] and last[2] else []
                for i, step in enumerate(subs):
                    if not (i < len(prev_subs) and prev_subs[:i + 1] == subs[:i + 1]):
                        out.update(words(step))
                last = key
            out.update(words(r["text"]))
        out = +out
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


def markdown(quarter, name="wf_2026Q2"):
    """One file per card, standing alone: the table of contents, the notice, the agreement's Parts and questions and
    the pricing addendum, each in the order printed under its own headings, the page after each passage. Passages
    are left out only by their reviewed text (data/cfpb/rules/dropped_passages.csv), as for the other banks."""
    from cfpb_markdown import text_key, REVIEWED_TEXT
    rows = list(csv.DictReader(open(os.path.join(ROOT, "wf_text_%s.csv" % quarter), newline="")))
    man = {r["file"]: r for r in csv.DictReader(open(os.path.join(ROOT, "manifest.csv"), newline=""))}
    out = os.path.join(ROOT, name)
    os.makedirs(out, exist_ok=True)
    cards = list(dict.fromkeys((r["card"], r["file"]) for r in rows))
    for card, f in cards:
        mine = [r for r in rows if r["file"] == f]
        m = man.get(f, {})
        left = lambda r: bool(r["text"]) and text_key(r["text"]) in REVIEWED_TEXT
        n_left = sum(left(r) for r in mine if not r["part"].startswith("("))
        body = [r for r in mine if not r["part"].startswith("(") and not left(r)]
        meta = lambda part: " / ".join(dict.fromkeys(r["text"] for r in mine if r["part"] == part))
        lines = ["# %s" % card, "",
                 "| | |", "|---|---|",
                 "| Issuer | %s |" % ISSUER.replace("_", " "),
                 "| Filed in | %s |" % quarter.replace("_", " "),
                 "| File | %s |" % f,
                 "| Source | %s |" % m.get("source_url", ""),
                 "| Pages | %s |" % m.get("pages", ""),
                 "| Title as printed | %s |" % " ".join(r["text"] for r in mine if r["part"] == "(title)"),
                 "| Printed at the head of the pages | %s |" % meta("(page header)"),
                 "| Printed at the foot of the pages | %s |" % meta("(footer)"),
                 "| Form codes | %s |" % meta("(form code)")]
        lines += ["",
                  "A Visa or Mastercard card, usable anywhere the network is taken (data/cfpb/DECISIONS.md). A web "
                  "page printed to PDF: the text word for word, under the document's own headings, in the order "
                  "printed, with the page after each passage; the 'back to the top' links left out.", "",
                  ("Left out here: %d passages, each read: not part of planning, or nothing to set (each listed with its reason in "
                   "data/cfpb/rules/dropped_passages.csv; the full text is in wf_text_%s.csv)." % (n_left, quarter))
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
        fname = re.sub(r"[^A-Za-z0-9+]+", "_", card).strip("_")  # 'One_Key+_Mastercard' beside 'One_Key_Mastercard'
        if sum(1 for c, _ in cards if c == card) > 1:
            fname += "_" + re.search(r"-(\d+)\.pdf$", f).group(1)
        with open(os.path.join(out, fname + ".md"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
    print("%d Markdown files in data/cfpb/%s/" % (len(cards), name))


if __name__ == "__main__":
    main()
