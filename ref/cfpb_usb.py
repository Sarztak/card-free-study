#!/usr/bin/env python3
"""U.S. Bank card agreements (U.S. Bank National Association; all 6, three under its own name and three under
Elan Financial Services, its card issuer for partner institutions): the text as printed, under the document's own
headings, page by page. Each agreement covers a group of cards ('Visa® and Mastercard® Classic, Gold and Platinum
Accounts') and is named here by its form code ('03_USB_CLASSIC_GOLD_PLAT').

Layout (all 6):
  - page 1 on, a ruled table: the title (its first row), a paragraph ('This credit card program is issued ...'),
    'PRICING INFORMATION: Actual pricing will vary from one Cardmember to another.', then the pricing rows. A row of
    one box set in bold is a part of the table ('Annual Percentage Rates for Purchases', 'Transaction Fees'); a row
    whose left box is bold is a label and its text; a row whose left box is plain is text, read left then right
    ('This APR will vary with the Market based on the Prime Rate.' | 'Prime + 10.24% to ...'); bullet rows ('•
    Annual Fee') are under the label before them ('Set Up and Maintenance Fees', 'Account Fees'). Under the table,
    notes by their bold run-ins ('How We Will Calculate Your Balance:'), a footnote ('* U.S. Bank ExtendPay® Fees
    ...'), an address
  - then the "Cardmember Agreement", in two columns, left then right. Headings: bold capitals standing alone
    ('ACCOUNT FEATURES AND YOUR USE OF THE ACCOUNT'; on two lines, joined; a block of bold capitals ending in a full
    stop is text); a bold line in mixed case ending in ':' standing alone ('What to Do If You Find a Mistake on Your
    Statement:'). Paragraphs open with a number and a title ('1. Personal Use:') or a bold run-in ('Introductory
    and Promotional Rates:'), the sub-items. Bold capital terms inside the text ('INTEREST CHARGE') are text
  - the form code, alone at the end ('03_USB_CLASSIC_GOLD_PLAT')

Needs PyMuPDF (.venv). Usage:
  .venv/bin/python -I ref/cfpb_usb.py [--check | --markdown]
"""
import argparse, collections, csv, glob, os, re, sys
import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfpb_sections import clean, grid
from cfpb_capone import page_lines
from cfpb_amex import join_lines, lead_in, all_bold

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")
ISSUER = "U_S_BANK_NATIONAL_ASSOCIATION"
FORM = re.compile(r"z?\d{2}[_-][A-Z0-9][A-Z0-9_ -]+")


def files(quarter):
    return sorted(glob.glob(os.path.join(ROOT, ISSUER, quarter, "*.pdf")))


def form_code(pdf):
    d = pymupdf.open(pdf)
    for l in reversed(sorted(page_lines(d[-1]), key=lambda l: (l[0] > 300, l[1]))):
        if FORM.fullmatch(clean(l[4])):
            return clean(l[4])
    return os.path.basename(pdf)


def lines(page, clip=None):
    """The page's lines, top to bottom; a bullet stored apart from its line (set a little lower than 'ExtendPay
    Plans provide ...') joined to the text on its line."""
    ls = [l for l in page_lines(page, clip) if l[4].strip()]
    mid = lambda l: (l[1] + l[3]) / 2
    for m in sorted([l for l in ls if l[4].strip() in ("•", "●")], key=lambda l: -l[0]):
        nxt = [l for l in ls if l is not m and abs(mid(l) - mid(m)) < 3 and 0 <= l[0] - m[2] + 1 < 30]
        if nxt:
            l = min(nxt, key=lambda l: l[0])
            ls.remove(l)
            ls[ls.index(m)] = (m[0], min(m[1], l[1]), l[2], max(m[3], l[3]), m[4].strip() + " " + l[4],
                               m[5] + [(" ", False)] + l[5], max(m[6], l[6]))
    return sorted(ls, key=lambda l: (round(l[1]), l[0]))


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
    def __init__(self):
        self.out = Out()
        self.part, self.h1, self.h2, self.sub = "", "", "", ""
        self.group = ""  # the pricing table's label over its bullet rows
        self.agreement = False
        self.pending = False  # a numbered title waiting for the heading under it

    def heading(self):
        return " > ".join(x for x in (self.h1, self.h2) if x)

    def add(self, pno, text, sub=None, new=False):
        if clean(text if isinstance(text, str) else join_lines(text)):
            self.pending = False
        self.out.add(pno, self.part, self.heading(), self.sub if sub is None else sub, text, new=new)

    # -- the pricing table ----------------------------------------------------------------------------------------
    def table(self, page, pno, rows):
        for y0, y1, cells in rows:
            cl = [lines(page, clip=(a, y0, b, y1)) for a, b in cells]
            if len(cells) == 1 or not any(cl[1:]):
                ls = cl[0]
                if not ls:
                    continue
                t = clean(join_lines([l[4] for l in ls]))
                if not self.out.rows and pno == 1:
                    self.out.add(pno, "(title)", "", "", t)  # the first row: the title
                    continue
                m = re.match(r"(PRICING INFORMATION):\s*(.*)$", t)
                if m:
                    self.part, self.h1, self.h2, self.sub, self.group = m.group(1), "", "", "", ""
                    self.add(pno, m.group(2), new=True)
                    continue
                if all(all_bold(l) for l in ls):
                    if len(cells) == 1:
                        self.h1, self.h2, self.sub, self.group = t, "", "", ""  # a part of the table
                    else:
                        self.h1, self.h2, self.group = "", "", t  # a label with nothing beside it: 'Account Fees'
                    continue
                self.add(pno, t, sub="", new=True)  # a line across the table
                continue
            lab, val = cl[0], [l for c in cl[1:] for l in c]
            label = clean(join_lines([l[4] for l in lab]))
            bullet = label.startswith("•")
            if bullet:
                name = re.sub(r"^•\s*", "", label)
                self.add(pno, [l[4] for l in val], sub=(self.group + " > " if self.group else "") + name, new=True)
            elif lab and all(all_bold(l) for l in lab):
                # a label stands at the table's level: the part above ('Annual Percentage Rates for Cash Advances')
                # is closed; its bullet rows follow ('Set Up and Maintenance Fees' > '• Annual Fee')
                self.h1, self.h2 = "", ""
                self.group = label
                self.add(pno, [l[4] for l in val], sub=label, new=True)
            elif not lab:
                # an empty left box: the row above carries on (the line of credit's purchase APR: '(DPR) 0.037671%'
                # ruled off under 'Prime + 7.00% (APR) 13.75%')
                self.add(pno, [l[4] for l in val], sub=self.out.rows[-1][3] if self.out.rows else "")
            else:
                self.add(pno, [l[4] for l in lab] + [l[4] for l in val], sub="", new=True)  # text, left then right

    def notes(self, pno, ls):
        """Under the table, before the agreement: a paragraph each (a bold run-in opens a note; the footnote '* U.S.
        Bank ExtendPay® Fees ...' and the address are their own)."""
        prev = None
        for l in ls:
            para = prev is None or l[1] - prev[1] > l[6] * 1.45
            ld = lead_in(l) if para else None
            if ld and ld[1]:
                self.sub = clean(ld[0])
                self.add(pno, ld[1], new=True)
            elif para:
                self.sub = ""
                self.add(pno, l[4], new=True)
            else:
                self.add(pno, l[4])
            prev = l

    # -- running text ------------------------------------------------------------------------------------------
    def flow(self, pno, ls):
        prev, i = None, 0
        while i < len(ls):
            l = ls[i]
            t = clean(l[4])
            nxt = ls[i + 1] if i + 1 < len(ls) else None
            if FORM.fullmatch(t):
                self.out.add(pno, "(form code)", "", "", t, new=True)
                i += 1
                continue
            if re.fullmatch(r"(?:Cardmember|Account) Agreement", t) and all_bold(l):  # 'Account Agreement': the line of credit
                self.part, self.h1, self.h2, self.sub, self.agreement = t, "", "", "", True
                prev = None; i += 1
                continue
            para = prev is None or l[1] - prev[1] > l[6] * 1.45 or l[1] < prev[1] \
                or re.search(r"[.:;]$", clean(prev[4]))
            caps = all_bold(l) and not re.search(r"[a-z]", t) and re.search(r"[A-Z]{3}", t)
            if self.agreement and caps and para:
                # bold capitals: a heading, on one line or more; a block ending in a full stop is text
                block = [l]
                while nxt is not None and all_bold(nxt) and not re.search(r"[a-z]", nxt[4]) \
                        and nxt[1] - block[-1][1] < l[6] * 1.6 and nxt[1] > block[-1][1] \
                        and not re.search(r"\.\s*$", clean(block[-1][4])):
                    i += 1; block.append(nxt); nxt = ls[i + 1] if i + 1 < len(ls) else None
                text = clean(join_lines([b[4] for b in block]))
                if text.endswith("."):
                    self.add(pno, text)
                elif self.pending:
                    # right under a numbered title with no text yet: that title heads it ('46. Arbitration
                    # Provision:' over 'RESOLUTION OF DISPUTES BY ARBITRATION')
                    self.h1, self.h2, self.sub, self.pending = self.sub, text, "", False
                else:
                    self.h1, self.h2, self.sub = text, "", ""
                prev = block[-1]; i += 1
                continue
            if self.agreement and para and all_bold(l) and t.endswith(":") and len(t) < 90:
                self.h2, self.sub = t.rstrip(":"), ""  # 'What to Do If You Find a Mistake on Your Statement:'
                prev = l; i += 1
                continue
            m = re.match(r"^(\d{1,2})\.\s+([^:]{2,80}?):\s*(.*)$", t) if para else None
            ld = lead_in(l) if para and not m else None
            if m and not m.group(3):
                # a numbered title alone on its line, its text on the next ('15. Account Fees:')
                self.sub, self.pending = "%s. %s" % (m.group(1), m.group(2)), True
            elif m:
                self.sub = "%s. %s" % (m.group(1), m.group(2))  # '1. Personal Use'
                self.add(pno, m.group(3), new=True)
            elif ld and ld[1]:
                self.sub = clean(ld[0])  # 'How We Will Calculate Your Balance', 'Introductory and Promotional Rates'
                self.add(pno, ld[1], new=True)
            else:
                self.add(pno, l[4])
            prev = l; i += 1

    def read_page(self, page, pno):
        w = page.rect.width
        rows = [r for r in grid(page) if r[1] - r[0] > 4]
        ls = lines(page)
        if rows:
            top, bottom = rows[0][0], rows[-1][1]
            inside = lambda l: top - 1 <= (l[1] + l[3]) / 2 <= bottom + 1 and l[0] >= rows[0][2][0][0] - 2
            above = [l for l in ls if (l[1] + l[3]) / 2 < top - 1]
            self.flow(pno, above)
            self.table(page, pno, rows)
            ls = [l for l in ls if not inside(l) and (l[1] + l[3]) / 2 > top - 1]
            if ls and not self.agreement:
                self.h1, self.h2, self.sub = "Under the table", "", ""  # the notes after the table's end
        elif ls and not self.agreement and self.part:
            self.h1, self.h2, self.sub = "Under the table", "", ""  # the table ended on the page before
        if not self.agreement:
            title = [l for l in ls if re.fullmatch(r"(?:Cardmember|Account) Agreement", clean(l[4]))]
            cut = title[0][1] if title else 1e9
            above = sorted([l for l in ls if l[1] < cut - 1], key=lambda l: (round(l[1]), l[0]))
            self.notes(pno, above)  # the notes under the table: one column, top to bottom
            ls = [l for l in ls if l[1] >= cut - 1]
        mid = w / 2
        across = [l for l in ls if l[0] < mid - 10 and l[2] > mid + 10]
        left = [l for l in ls if l not in across and l[0] < mid - 10]
        right = [l for l in ls if l not in across and l[0] >= mid - 10]
        self.flow(pno, across + left + right)


def read(pdf):
    r = Reader()
    for pi, page in enumerate(pymupdf.open(pdf)):
        r.read_page(page, pi + 1)
    return r.out.rows


def title_of(rows):
    return " ".join(t for pg, part, h, sub, t in rows if part == "(title)")


def build(quarter):
    rows = []
    for f in files(quarter):
        name = os.path.basename(f)
        rr = read(f)
        card = form_code(f)
        for pg, part, h, sub, t in rr:
            rows.append(dict(card=card, issuer=ISSUER, file=name, page=pg, part=part, heading=h, subheading=sub,
                             text=t))
    out = os.path.join(ROOT, "usb_text_%s.csv" % quarter)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL)
        w.writeheader(); w.writerows(rows)
    print("%d passages from %d agreements -> %s" % (len(rows), len(files(quarter)), os.path.relpath(out)))


def check(quarter):
    """Every word printed on every page is in the output, none missing or extra."""
    rows = list(csv.DictReader(open(os.path.join(ROOT, "usb_text_%s.csv" % quarter), newline="")))
    words = lambda t: re.findall(r"[a-z0-9]+", clean(t).lower())
    bad = 0
    for f in files(quarter):
        name = os.path.basename(f)
        src = collections.Counter()
        for page in pymupdf.open(f):
            for l in page_lines(page):
                src.update(words(l[4]))
        out, seen, last = collections.Counter(), set(), None
        for r in (r for r in rows if r["file"] == name):
            if not r["part"].startswith("(") and ("p", r["part"]) not in seen:
                seen.add(("p", r["part"])); out.update(words(r["part"]))
            path = r["heading"].split(" > ") if r["heading"] else []
            for i, step in enumerate(path):
                k = ("h", r["part"], tuple(path[:i + 1]))
                if k not in seen and step != "Under the table":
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
        lost, extra = src - out, out - src
        flag = "" if not lost and not extra else "  <-- check"
        bad += bool(flag)
        print("%-40s words %5d  missing %3d  extra %3d%s" % (form_code(f), sum(src.values()),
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


def markdown(quarter, name="usb_2026Q2"):
    """One file per agreement, named by its form code, standing alone: the pricing table and its notes, then the
    agreement, each in the order printed under its own headings, the page after each passage. Passages are left out
    only by their reviewed text (data/cfpb/rules/dropped_passages.csv), as for the other banks."""
    from cfpb_markdown import text_key, REVIEWED_TEXT
    rows = list(csv.DictReader(open(os.path.join(ROOT, "usb_text_%s.csv" % quarter), newline="")))
    man = {r["file"]: r for r in csv.DictReader(open(os.path.join(ROOT, "manifest.csv"), newline=""))}
    out = os.path.join(ROOT, name)
    os.makedirs(out, exist_ok=True)
    for code in dict.fromkeys(r["card"] for r in rows):
        mine = [r for r in rows if r["card"] == code]
        f = mine[0]["file"]
        m = man.get(f, {})
        title = " ".join(r["text"] for r in mine if r["part"] == "(title)")
        left = lambda r: bool(r["text"]) and text_key(r["text"]) in REVIEWED_TEXT
        n_left = sum(left(r) for r in mine if not r["part"].startswith("("))
        body = [r for r in mine if not r["part"].startswith("(") and not left(r)]
        lines = ["# %s" % title, "",
                 "| | |", "|---|---|",
                 "| Issuer | %s |" % ISSUER.replace("_", " "),
                 "| Filed in | %s |" % quarter.replace("_", " "),
                 "| File | %s |" % f,
                 "| Source | %s |" % m.get("source_url", ""),
                 "| Pages | %s |" % m.get("pages", ""),
                 "| Form code | %s |" % " / ".join(r["text"] for r in mine if r["part"] == "(form code)"), "",
                 "One agreement for a group of Visa or Mastercard cards, usable anywhere the network is taken "
                 "(data/cfpb/DECISIONS.md). The text word for word, under the document's own headings, in the order "
                 "printed, with the page after each passage.", "",
                 ("Left out here: %d passages, each read: not part of planning, or nothing to set (each listed with its reason in "
                  "data/cfpb/rules/dropped_passages.csv; the full text is in usb_text_%s.csv)." % (n_left, quarter))
                 if n_left else
                 "Left out here: nothing. No passage of this agreement has been reviewed for leaving out yet.", ""]
        cur = [None, None, None]
        for r in body:
            part, hd, sub = r["part"], r["heading"], r["subheading"]
            if part != cur[0]:
                lines += ["## " + (part or "Introduction"), ""]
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
            lines += ["%s (page %s)" % (r["text"], r["page"]), ""]
        fname = re.sub(r"[^A-Za-z0-9]+", "_", code).strip("_") + ".md"
        with open(os.path.join(out, fname), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
    print("%d Markdown files in data/cfpb/%s/" % (len(set(r["card"] for r in rows)), name))


if __name__ == "__main__":
    main()
