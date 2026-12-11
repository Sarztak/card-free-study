#!/usr/bin/env python3
"""Citi's store co-branded network cards (Best Buy Visa, Macy's Amex, ...): each filed as a card agreement ("Online
CMA") and an addendum (its "Credit Card Disclosures Pricing Information Table"). The text as printed, under the
documents' own headings, page by page.

The addendum (one page):
  - its form code ('76-0326') and title, kept as items
  - ruled tables: a row on a dark bar is a part's title ('Interest Rates and Interest Charges', 'Fees'); a row of a
    label and its text is one item; a label with bullet sub-labels ('Transaction Fees' / '• Balance Transfer') pairs
    each sub-label with the text on its line; the first row of a four-column table names its columns ('Details About
    Your Interest Rates | APR as of ... | Daily Periodic Rate | ...'); a row of one box under a table is a line across it
  - notes: a paragraph starting with a bold lead-in ending in ':' ('Variable APRs:') is that item; a paragraph without
    one is text under the notes
The agreement (one column, read top to bottom):
  - section titles: bold capitals, centred ('DEFINITIONS', 'PAYMENTS')
  - a heading: a bold lead-in ending in '.' that opens a paragraph ('Credit Limit.', 'Minimum Payment Due.')
  - a definition: a bold term and a dash opening a paragraph ('Late Payment — ...')
  - a sub-heading: a bold line ending in ':' ('Here's how we calculate each of your daily balances:')
Lines are rebuilt from the characters' positions: a space where there is a gap, no thin spaces inside a word
(the PDFs store 'APR' as 'A\\u2009P\\u2009R' and 'APR for' with no space).

Needs PyMuPDF (.venv). Usage:
  .venv/bin/python -I ref/cfpb_citi_store.py            # -> data/cfpb/citi_store_text_<quarter>.csv
  .venv/bin/python -I ref/cfpb_citi_store.py --check    # every word on every page against the output
  .venv/bin/python -I ref/cfpb_citi_store.py --markdown # one file per card in data/cfpb/citi_2026Q2/
"""
import argparse, collections, csv, glob, os, re, sys
import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfpb_sections import clean, is_bold, grid, group_raised, raised

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")
ISSUER = "CITIBANK_N.A."
# the 8 cards usable anywhere (data/cfpb/DECISIONS.md): agreement file stem, addendum file stem, card name
CARDS = [("Best_Buy_Visa_Online_CMA_0326_vf2", "BBY_Visa_Addendum_76_0326_vf", "Best Buy Visa"),
         ("Bloomingdales_Amex_Online_CMA_0625_vf", "Bloomingdales_Amex_Addendum_107_EN_0126_vf", "Bloomingdale's American Express"),
         ("Dillard's_MC_Online_CMA_0326_vf", "Dillard's_MC_Addendum_20_0326_vf", "Dillard's Mastercard"),
         ("LLBean_Online_CMA_0326_vf2", "LLB_MC_Addendum_97_0326_vf", "L.L.Bean Mastercard"),
         ("Macys_Amex_Online_CMA_EN_0625_vf", "Macys_Amex_Addendum_107_EN_0126_vf", "Macy's American Express"),
         ("Meijer_MC_Online_CMA_0326_vf2", "MJR_MC_Addendum_100_0326_vf", "Meijer Mastercard"),
         ("TSC_Visa_Credit_Card_Online_CMA_0326_vf3", "TSC_Visa_Card_Addendum_103_0326_vf2", "Tractor Supply Visa"),
         ("Wayfair_MC_Online_CMA_0226_vf", "WF_MC_Addendum_102_0226_vf", "Wayfair Mastercard")]


def file_of(quarter, stem):
    fs = [f for f in glob.glob(os.path.join(ROOT, ISSUER, quarter, glob.escape(stem) + "-*.pdf")) if "_1_068" not in f]
    return sorted(fs)[0]


def page_lines(page):
    """Each line: (x0, y0, x1, y1, text, pieces, size), pieces = [(text, bold)] in order. The text is rebuilt from
    the characters: a space where the gap between two characters is wider than a fifth of the type size."""
    out = []
    for b in page.get_text("rawdict")["blocks"]:
        for l in b.get("lines", []):
            chars = []
            for s in l["spans"]:
                for c in s["chars"]:
                    chars.append((c["c"], c["bbox"], is_bold(s), s["size"], c["origin"][1]))
            if not "".join(c[0] for c in chars).strip():
                continue
            text, pieces, prev = "", [], None
            for ch, bb, bold, size, up in group_raised(chars):
                if ch in "  ":
                    continue  # thin spaces inside 'A P R'
                if up:  # raised text: an exponent or a footnote mark
                    r = raised(ch, at_start=not text.strip())
                    pieces.append((r, bold)); text += r; prev = (ch, bb)
                    continue
                gap = bb[0] - prev[1][2] if prev else 0
                sep = " " if prev and ch != " " and prev[0] != " " and gap > size * 0.2 else ""
                if pieces and pieces[-1][1] == bold:
                    pieces[-1] = (pieces[-1][0] + sep + ch, bold)
                else:
                    pieces.append((sep + ch, bold))
                text += sep + ch
                prev = (ch, bb)
            out.append((*l["bbox"], text.strip(), [(t, b) for t, b in pieces if t], max(c[3] for c in chars)))  # noqa
    return out


def dark_boxes(page):
    return [g["rect"] for g in page.get_drawings() if g.get("fill") and max(g["fill"]) < 0.3
            and g["rect"].width > 20 and g["rect"].height > 6]


def foot_mark(page, line):
    """The number opening a footnote ('¹We add ...'): a digit at the start of the line, set smaller and raised."""
    x0, y0, x1, y1 = line[:4]
    for b in page.get_text("rawdict")["blocks"]:
        for l in b.get("lines", []):
            if abs(l["bbox"][1] - y0) > 1 or abs(l["bbox"][0] - x0) > 1:
                continue
            chars = [(c["c"], s_["size"], c["bbox"]) for s_ in l["spans"] for c in s_["chars"] if c["c"].strip()]
            if len(chars) > 2 and chars[0][0].isdigit() and chars[0][1] < chars[1][1] - 1:
                return chars[0][0]
    return None


def read_addendum(pdf):
    """[page, part, heading, column, text]"""
    doc = pymupdf.open(pdf)
    out = []

    def add(part, heading, col, text, pno):
        text = clean(text)
        if not text:
            return
        if out and out[-1][1:4] == [part, heading, col]:
            out[-1][4] = clean(out[-1][4] + " " + text)  # joined, then cleaned: a hyphen at a line end joins up
        else:
            out.append([pno, part, heading, col, text])

    for pi, page in enumerate(doc):
        pno = pi + 1
        lines = page_lines(page)
        rows = grid(page)
        boxes = dark_boxes(page)
        inside = lambda l: any(r[0] <= (l[1] + l[3]) / 2 <= r[1] and r[2][0][0] <= (l[0] + l[2]) / 2 <= r[2][-1][1] for r in rows)
        top = rows[0][0] if rows else page.rect.height
        part, columns, prev_n = "", None, None
        events = [(r[0], "row", r) for r in rows] + [(l[1], "line", l) for l in lines if not inside(l)]
        note = {"head": None, "y1": None}
        for y, kind, obj in sorted(events, key=lambda e: (e[0], e[1] == "line")):
            if kind == "row":
                y0, y1, cells = obj
                cl = [sorted([l for l in lines if y0 <= (l[1] + l[3]) / 2 <= y1 and x0 <= (l[0] + l[2]) / 2 <= x1],
                             key=lambda l: (round(l[1]), l[0])) for x0, x1 in cells]
                texts = [" ".join(l[4] for l in c) for c in cl]
                n = len(cells)
                dark = any(b.y0 - 1 <= (y0 + y1) / 2 <= b.y1 + 1 and b.x0 - 1 <= (cells[0][0] + cells[0][1]) / 2 <= b.x1 + 1
                           for b in boxes)
                if n == 1:
                    if dark:
                        part, columns = clean(texts[0]), None
                    else:
                        add(part, "(line across the table)", "", texts[0], pno)
                elif n > 2 and n != prev_n:  # the first row of a wider table names its columns
                    part, columns = clean(texts[0]), [clean(t) for t in texts]
                elif n == 2:
                    # a label with bullet sub-labels: each sub-label with the text on its line
                    lab = cl[0]
                    subs = []  # [first line's y, text]: a bullet starts a sub-label; a line without one continues it
                    group = []
                    for l in lab:
                        if l[4].lstrip().startswith("•"):
                            subs.append([l[1], l[4].lstrip("• ").strip()])
                        elif subs:
                            subs[-1][1] += " " + l[4]  # 'Foreign Purchase' / 'Transaction'
                        else:
                            group.append(l[4])
                    if subs:
                        group = clean(" ".join(group))
                        for i, (sy, st_) in enumerate(subs):
                            ny = subs[i + 1][0] if i + 1 < len(subs) else 1e9
                            t = " ".join(l[4] for l in cl[1] if sy - 3 <= l[1] < ny - 3)
                            add(part, group + " > " + clean(st_), "", t, pno)
                    else:
                        add(part, clean(texts[0]), "", texts[1], pno)
                else:
                    for k in range(1, n):
                        add(part, clean(texts[0]), columns[k] if columns and len(columns) == n else "", texts[k], pno)
                prev_n = n
                continue
            # a line outside the tables
            x0, y0, x1, y1, t, pieces, size = obj
            if y0 < top:  # above the tables: the form code, then the title
                add("(title)" if size > 12 else "(form code)", "", "", t, pno)
                continue
            lead = pieces[0][0].strip() if pieces and pieces[0][1] else ""
            fn = foot_mark(page, obj)
            if fn:
                note["head"] = "Footnote " + fn
                add("Notes", note["head"], "", t, pno)  # the text as printed, its number included
                note["y1"] = y1
                continue
            # a new paragraph: lines within one sit about 11 pt apart (each starts ~3 pt above the last one's bottom);
            # a new paragraph starts ~14 pt down (at or below the last one's bottom)
            gap = note["y1"] is not None and y0 - note["y1"] > -1.0
            if lead.endswith(":") and len(lead) < 80:
                note["head"] = clean(lead.rstrip(":"))
                add("Notes", note["head"], "", t[len(pieces[0][0].strip()):] if t.startswith(pieces[0][0].strip()) else t, pno)
            else:
                if gap or note["head"] is None:
                    note["head"] = "(text)"
                add("Notes", note["head"], "", t, pno)
            note["y1"] = y1
    return out


def copyright_lines(lines):
    """A line opening with '©' and the lines printed directly under it ('© 2026 Citibank, N.A.' / '100-BBY-CB-US
    0326'): foot-of-page text, wherever it sits."""
    ls = sorted(lines, key=lambda l: (l[1], l[0]))
    out = []
    for i, l in enumerate(ls):
        if l[4].startswith("©"):
            block = [l]
            for m in ls[i + 1:]:
                if 0 <= m[1] - block[-1][1] <= block[-1][6] * 1.6 and m[0] < block[-1][2] + 60 and m[2] > block[-1][0] - 60:
                    block.append(m)
                elif m[1] > block[-1][1] + block[-1][6] * 1.6:
                    break
            out += [b for b in block if b not in out]
    return out


def read_agreement(pdf):
    """[page, section, heading, subheading, text]"""
    doc = pymupdf.open(pdf)
    out = []
    st = {"section": "", "heading": "", "sub": ""}

    def add(text, pno):
        text = clean(text)
        if not text:
            return
        key = [st["section"], st["heading"], st["sub"]]
        if out and out[-1][1:4] == key:
            out[-1][4] = clean(out[-1][4] + " " + text)  # joined, then cleaned: a hyphen at a line end joins up
        else:
            out.append([pno] + key + [text])

    prev = None  # (text, kind) of the line before
    for pi, page in enumerate(doc):
        pno = pi + 1
        w = page.rect.width
        pl = page_lines(page)
        cop = copyright_lines(pl)
        for l in sorted(cop, key=lambda l: (round(l[1]), l[0])):
            out.append([pno, "(footer)", "", "", l[4]])
        # the agreement's form code, alone at the foot of the last page ('100-BBY-CB-US 0326', 'BLMBA922TCSL-0625')
        code = [l for l in pl if l[1] > page.rect.height - 60 and re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)+(?: \d{4})?", l[4])
                and re.search(r"\d", l[4])]
        for l in code:
            out.append([pno, "(form code)", "", "", l[4]])
        cop = cop + code
        for l in sorted([l for l in pl if l not in cop], key=lambda l: (round(l[1]), l[0])):
            x0, y0, x1, y1, t, pieces, size = l
            all_bold = all(b for tx, b in pieces if tx.strip())
            letters = re.sub(r"[^A-Za-z]", "", t)
            # a paragraph starts after a section, a heading, or a line ending a sentence (a closing quote counts:
            # '... a "credit reporting agency."')
            starts = prev is None or prev[1] != "text" or re.search(r"[.:?)][”\"’']?$", prev[0].rstrip()) is not None
            if all_bold and letters and letters.isupper() and abs((x0 + x1) / 2 - w / 2) < 80:
                if prev and prev[1] == "section":
                    st["section"] = clean(st["section"] + " " + t)  # a title on two lines
                else:
                    st.update(section=clean(t), heading="", sub="")
                prev = (t, "section")
                continue
            # a sub-heading: one bold line ending in ':', not a bold sentence running into a list ('... You must pay
            # us for all amounts due on your Account, including:')
            if all_bold and t.rstrip().endswith(":") and len(t) < 160 and starts and not re.search(r"[.?!]\s", t):
                st["sub"] = clean(t.rstrip(":"))
                prev = (t, "sub")
                continue
            lead = pieces[0][0] if pieces and pieces[0][1] else ""
            rest = t[len(lead):].strip() if t.startswith(lead) else ""
            if lead and not lead.strip().endswith(".") and rest.startswith(". "):
                # the full stop after a bold heading may be in regular weight ('Deferred Interest Promotion' + '. Under')
                lead, rest = lead.strip() + ".", rest[1:].strip()
            if starts and lead and rest:
                m = re.match(r"^(.{1,80}?)\s*[—–]\s*$", lead.strip())  # a definition: 'Late Payment —'
                if m and st["section"].upper().startswith("DEFINITIONS"):
                    st.update(heading=clean(m.group(1)), sub="")
                    add(rest, pno)
                    prev = (t, "text")
                    continue
                if lead.strip().endswith(".") and len(lead.strip()) < 90:  # a heading run into its paragraph
                    st.update(heading=clean(lead.strip().rstrip(".")), sub="")
                    add(rest, pno)
                    prev = (t, "text")
                    continue
            if starts and st["section"].upper().startswith("DEFINITIONS") and re.match(r"^[^—–]{1,80}\s[—–]\s", t) and lead:
                term, _, rest2 = re.split(r"\s([—–])\s", t, maxsplit=1)
                st.update(heading=clean(term), sub="")
                add(rest2, pno)
                prev = (t, "text")
                continue
            add(t, pno)
            prev = (t, "text")
    return out


def check(quarter):
    rows = list(csv.DictReader(open(os.path.join(ROOT, "citi_store_text_%s.csv" % quarter), newline="")))
    words = lambda t: re.findall(r"[a-z0-9]+", clean(t).lower())
    bad = 0
    for cma, add_, name in CARDS:
        for doc_kind, stem in (("addendum", add_), ("agreement", cma)):
            f = file_of(quarter, stem)
            src = collections.Counter()
            for page in pymupdf.open(f):
                for l in page_lines(page):
                    src.update(words(l[4]))
            mine = [r for r in rows if r["file"] == os.path.basename(f)]
            out, seen = collections.Counter(), set()
            for r in mine:
                bits = [("p", r["part"])] + [("h", r["part"], h) for h in [" > ".join(r["heading"].split(" > ")[:i + 1])
                                                                          for i in range(len(r["heading"].split(" > ")))]]
                bits += [("s", r["part"], r["heading"], r["subheading"])] if r["subheading"] else []
                for b in bits:
                    v = b[-1].split(" > ")[-1]
                    if b in seen or not v or v.startswith("(") or v == "Notes" or v.startswith("Footnote "):
                        continue
                    seen.add(b)
                    out.update(words(v))
                out.update(words(r["text"]))
            for c in {r["column"] for r in mine if r["column"]}:
                out.update(words(c))
            lost, extra = src - out, out - src
            flag = "" if not lost and not extra else "  <-- check"
            bad += bool(flag)
            print("%-30s %-9s words %5d  missing %3d  extra %3d%s" % (name[:30], doc_kind, sum(src.values()),
                                                                      sum(lost.values()), sum(extra.values()), flag))
            if flag:
                print("     missing:", dict(list(lost.items())[:12]), "| extra:", dict(list(extra.items())[:12]))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quarter", default="2026_Q2")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--markdown", action="store_true", help="write one Markdown file per card")
    a = ap.parse_args()
    if a.check:
        sys.exit(1 if check(a.quarter) else 0)
    if a.markdown:
        return markdown(a.quarter)
    rows = []
    for cma, add_, name in CARDS:
        fa = file_of(a.quarter, add_)
        for pg, part, h, col, t in read_addendum(fa):
            rows.append(dict(card=name, file=os.path.basename(fa), document="addendum", page=pg, part=part,
                             heading=h, subheading="", column=col, text=t))
        fc = file_of(a.quarter, cma)
        for pg, sec, h, sub, t in read_agreement(fc):
            rows.append(dict(card=name, file=os.path.basename(fc), document="agreement", page=pg, part=sec,
                             heading=h, subheading=sub, column="", text=t))
    out = os.path.join(ROOT, "citi_store_text_%s.csv" % a.quarter)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL)
        w.writeheader(); w.writerows(rows)
    print("%d passages from %d cards -> %s" % (len(rows), len(CARDS), os.path.relpath(out)))




def markdown(quarter, name="citi_2026Q2"):
    """One file per card, standing alone: its addendum (pricing table), then its agreement, each in the order printed
    under its own headings, the page after each passage. Passages are left out only by their reviewed text
    (data/cfpb/rules/dropped_passages.csv), as for the other cards."""
    from cfpb_markdown import text_key, REVIEWED_TEXT
    tidy = lambda t: re.sub(r"(?<=[a-z%])\.([1-3a-e])(?=\s|$)", r". (\1)", re.sub(r"•(\s*•)+", "•", t))
    rows = list(csv.DictReader(open(os.path.join(ROOT, "citi_store_text_%s.csv" % quarter), newline="")))
    man = {r["file"]: r for r in csv.DictReader(open(os.path.join(ROOT, "manifest.csv"), newline=""))}
    out = os.path.join(ROOT, name)
    os.makedirs(out, exist_ok=True)
    for cma, add_, card in CARDS:
        mine = [r for r in rows if r["card"] == card]
        n_left = sum(text_key(r["text"]) in REVIEWED_TEXT for r in mine)
        mine = [r for r in mine if text_key(r["text"]) not in REVIEWED_TEXT]
        fa, fc = os.path.basename(file_of(quarter, add_)), os.path.basename(file_of(quarter, cma))
        ma, mc = man.get(fa, {}), man.get(fc, {})
        meta = lambda doc, part: " ".join(r["text"] for r in rows if r["card"] == card and r["document"] == doc and r["part"] == part)
        lines = ["# %s" % card, "",
                 "| | Addendum (pricing table) | Card agreement |", "|---|---|---|",
                 "| Issuer | %s | %s |" % ((ISSUER.replace("_", " "),) * 2),
                 "| Filed in | %s | %s |" % ((quarter.replace("_", " "),) * 2),
                 "| File | %s | %s |" % (fa, fc),
                 "| Source | %s | %s |" % (ma.get("source_url", ""), mc.get("source_url", "")),
                 "| Pages | %s | %s |" % (ma.get("pages", ""), mc.get("pages", "")),
                 "| Title as printed | %s | |" % meta("addendum", "(title)"),
                 "| Form code | %s | %s |" % (meta("addendum", "(form code)"), meta("agreement", "(form code)")),
                 "| Printed at the foot of the pages | | %s |" % " / ".join(r["text"] for r in rows if r["card"] == card
                                                                   and r["document"] == "agreement" and r["part"] == "(footer)"), "",
                 "A store co-branded card usable anywhere on its card network (data/cfpb/DECISIONS.md). The text of both "
                 "documents word for word, under their own headings, in the order printed, with the page after each passage.", "",
                 ("Left out here: %d passages, each read: not part of planning, or nothing to set (each listed with its reason in "
                  "data/cfpb/rules/dropped_passages.csv; the full text is in the CSV files)." % n_left) if n_left else
                 "Left out here: nothing. No passage of this card has been reviewed for leaving out yet.", "",
                 "## Addendum: pricing table", ""]
        ad = [r for r in mine if r["document"] == "addendum" and not r["part"].startswith("(")]
        parts = []
        for r in ad:
            if r["part"] not in parts:
                parts.append(r["part"])
        for part in parts:
            items = [r for r in ad if r["part"] == part]
            lines += ["### " + part, ""]
            if any(r["column"] for r in items):
                cols, heads = [], []
                for r in items:
                    if r["column"] and r["column"] not in cols:
                        cols.append(r["column"])
                    if r["column"] and r["heading"] not in heads:
                        heads.append(r["heading"])
                lines += ["| | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
                for h in heads:
                    cells = [next((tidy(r["text"]) for r in items if r["heading"] == h and r["column"] == c), "") for c in cols]
                    lines.append("| **%s** | %s |" % (h, " | ".join(c.replace("|", "\\|") for c in cells)))
                lines += ["", "(page %s)" % ", ".join(sorted({r["page"] for r in items})), ""]
                for r in items:
                    if not r["column"]:
                        lines += ["%s (page %s)" % (tidy(r["text"]), r["page"]), ""]
                continue
            group = None
            for r in items:
                bits = r["heading"].split(" > ")
                if len(bits) > 1 and bits[0] != group:
                    lines += ["**%s**" % bits[0], ""]; group = bits[0]
                elif len(bits) == 1:
                    group = None
                if bits[-1].startswith("("):
                    lines += ["%s (page %s)" % (tidy(r["text"]), r["page"]), ""]
                elif len(bits) > 1:
                    lines += ["- **%s:** %s (page %s)" % (bits[-1], tidy(r["text"]), r["page"]), ""]
                else:
                    lines += ["**%s:** %s (page %s)" % (bits[-1], tidy(r["text"]), r["page"]), ""]
        lines += ["## Card agreement", ""]
        cur = [None, None, None]
        for r in [r for r in mine if r["document"] == "agreement" and r["part"] not in ("(footer)", "(form code)")]:
            sec, hd, sub = r["part"], r["heading"], r["subheading"]
            if sec != cur[0]:
                lines += ["### " + sec, ""]; cur = [sec, None, None]
            if hd != cur[1]:
                if hd:
                    lines += ["#### " + hd, ""]
                cur[1], cur[2] = hd, None
            if sub != cur[2]:
                if sub:
                    lines += ["**%s:**" % sub, ""]
                cur[2] = sub
            lines += ["%s (page %s)" % (tidy(r["text"]), r["page"]), ""]
        fname = re.sub(r"[^A-Za-z0-9]+", "_", card).strip("_") + ".md"
        with open(os.path.join(out, fname), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
    print("%d Markdown files in data/cfpb/%s/" % (len(CARDS), name))


if __name__ == "__main__":
    main()
