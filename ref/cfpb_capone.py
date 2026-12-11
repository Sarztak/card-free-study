#!/usr/bin/env python3
"""Capital One and Discover card agreements (the 19 usable anywhere, data/cfpb/DECISIONS.md): the text as printed,
under the documents' own headings, page by page. Two layouts.

Capital One (17, Capital One, N.A., "Discover by Capital One" included):
  - page 1, "Capital One Pricing Information": the title, an introduction, a ruled table (a row on a dark bar is a
    part's title; a label and its text is one item; a label with bullet sub-labels, '• Transfer' / '• Cash Advance',
    pairs each with the text on its line); notes: a paragraph opening with a bold lead-in ending in '?' or ':'
    ('How Do You Calculate My Balance?') is that item, the paragraphs after it are its text; a centred bold line in
    capitals ('THINGS YOU SHOULD KNOW ABOUT THIS CARD') groups the notes after it
  - page 2 on, the "Customer Agreement" in two columns, read left column then right: a heading is a bold line set
    larger than the body ('Minimum Payment'; a heading on two lines joins up); in the Glossary each entry is a
    bullet and a quoted term ('•"Account" means ...')
  - the foot of each page: page number left out; copyright line and form codes kept as items
Discover Bank (2):
  - page 1, "Pricing Schedule": ruled tables (a row on a grey bar is a part's title; label and text rows); notes by
    their bold lead-ins; footnotes by their raised number
  - page 2 on, the "Cardmember Agreement": rows between full-width rules. A row holding a bold capitalised title
    alone is a section ('USING YOUR ACCOUNT'). In a row, the lines fall into columns by where they start; a bold
    label at the left margin with text beside it is that row's heading ('Credit Lines'); the text columns are read
    left to right. Inside a row, a bold lead-in at the start of a paragraph ('Agreement to Arbitrate:') or a bold
    quoted term ('"Account" means') starts a sub-item
  - the foot of each page: page number left out; copyright line and form code kept
Bold means set in a bold or semibold face; italic words in a sentence (defined terms) are text.

Needs PyMuPDF (.venv). Usage:
  .venv/bin/python -I ref/cfpb_capone.py [--check | --markdown]
"""
import argparse, collections, csv, glob, os, re, sys
import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfpb_sections import clean, grid, group_raised, raised

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")
C1, DB = "CAPITAL_ONE_NATIONAL_ASSOCIATION", "DISCOVER_BANK"
# the 19 (DECISIONS.md, 11 Dec 2026): issuer, file stem, card name
CARDS = [(C1, "Consumer-Cards-in", "Capital One Consumer Cards"),
         (C1, "Consumer-No-Preset-Spending-Limit-Cards", "Capital One Consumer No Preset Spending Limit Cards"),
         (C1, "Consumer-Secured-Cards", "Capital One Consumer Secured Cards"),
         (C1, "VISA-Signature-and-World-MasterCard-Cards", "Capital One Visa Signature and World Mastercard Cards"),
         (C1, "Discover-by-Capital-One", "Discover by Capital One"),
         (C1, "Teamster-Privilege-Cards", "Teamster Privilege Cards"),
         (C1, "Union-Plus-Cards", "Union Plus Cards"),
         (C1, "BJs-Mastercard-Cards", "BJ's Mastercard"),
         (C1, "Bass-Pro-Shops-CLUB-Cards", "Bass Pro Shops CLUB"),
         (C1, "Cabelas-CLUB-Cards", "Cabela's CLUB"),
         (C1, "Kohl's-Rewards-VISA", "Kohl's Rewards Visa"),
         (C1, "REI-Co-op-Mastercard-Card", "REI Co-op Mastercard"),
         (C1, "T-Mobile-Visa", "T-Mobile Visa"),
         (C1, "for-Key_Rewards_Visa", "Key Rewards Visa"),
         (C1, "Pottery_Barn_Key_Rewards_Visa", "Pottery Barn Key Rewards Visa"),
         (C1, "West_Elm_Key_Rewards_Visa", "West Elm Key Rewards Visa"),
         (C1, "Williams_Sonoma_Key_Rewards_Visa", "Williams Sonoma Key Rewards Visa"),
         (DB, "Prime_Cardmember_Agreement", "Discover Prime Cardmember Agreement"),
         (DB, "Near_Prime_Cardmember_Agreement", "Discover Near Prime Cardmember Agreement")]


def file_of(issuer, stem, quarter):
    fs = [f for f in glob.glob(os.path.join(ROOT, issuer, quarter, "*.pdf")) if stem in os.path.basename(f)]
    if stem == "Prime_Cardmember_Agreement":
        fs = [f for f in fs if not os.path.basename(f).startswith("Near_")]
    assert len(fs) == 1, (stem, fs)
    return fs[0]


def strong(span):
    f = span["font"]
    return bool(span["flags"] & 16) or any(w in f for w in ("Bold", "Semibold", "Black", "Heavy", "Demi"))


def blank_ones(spans):
    """Wells Fargo Private Bank Visa Infinite: its text and heading fonts store the digit 1 as a blank as wide as a
    digit ('$ ,000' stored, '$1,000' printed; ' 2.74% -' / '2 .74%' for '12.74% -' / '21.74%'; 'Procedure   (b)' for
    'Procedure 11(b)'). Such a blank is read as 1 when a digit (or a 1 just read) is right before it, or when the
    next character that is not an ordinary space is a digit, another such blank or one of $ % . , : - ( ). A letter
    right before it leaves it alone (the same fonts store the Vietnamese 'ý' that way: 'qu  khách', 'k ,')."""
    cs = [[c["c"], c, s] for s in spans for c in s["chars"]]
    wide = lambda k: cs[k][0] == " " and ("Times" in cs[k][2]["font"] or "Type3" in cs[k][2]["font"]) \
        and cs[k][1]["bbox"][2] - cs[k][1]["bbox"][0] > 0.42 * cs[k][2]["size"]
    for k in range(len(cs)):
        if not wide(k) or (k and cs[k - 1][0].isalpha()):
            continue
        if k and cs[k - 1][0].isdigit():
            cs[k][0] = "1"
            continue
        j = k + 1
        while j < len(cs) and cs[j][0] == " " and not wide(j):
            j += 1
        if j < len(cs) and (cs[j][0].isdigit() or wide(j) or cs[j][0] in "$%.,:-()"):
            cs[k][0] = "1"
    return [c[0] for c in cs]


def page_lines(page, clip=None, marks_apart=False, fi_ligature=False, one_blank=False):
    """Each line: (x0, y0, x1, y1, text, pieces, size), pieces = [(text, bold)]. The text is rebuilt from the
    characters: a space where the gap between two characters is wider than a fifth of the type size; thin spaces
    dropped. With clip (x0, y0, x1, y1), only the characters inside it: a line the PDF stores across two table boxes
    ('APR for Cash Advances Non-introductory rates ...') is split at the box's edge. The printed letters are read, not
    the hidden text some PDFs attach for screen readers."""
    out, spaced = [], set()
    # the printed letters, not the hidden text some Capital One PDFs attach for screen readers ('NC' printed,
    # 'North Carolina' hidden; 'APRs' printed, "A P R's (APRs)" hidden)
    for b in page.get_text("rawdict", flags=pymupdf.TEXTFLAGS_RAWDICT | pymupdf.TEXT_IGNORE_ACTUALTEXT)["blocks"]:
        for l in b.get("lines", []):
            # fi_ligature (Wells Fargo): the heading font stores its 'fi' ligature as 'f' ('specifc' stored,
            # 'specific' printed); an 'f' wider than 0.45 of the type size in that font is read as 'fi'
            if one_blank:
                for ch, c in zip(blank_ones(l["spans"]), [c for s in l["spans"] for c in s["chars"]]):
                    c["c"] = ch
            # (where the ligature is stored as 'f' + 'i', the 'i' is there already)
            chars = [("fi" if fi_ligature and c["c"] == "f" and "Type3" in s["font"]
                      and c["bbox"][2] - c["bbox"][0] > 0.45 * s["size"]
                      and (k + 1 >= len(s["chars"]) or s["chars"][k + 1]["c"] != "i") else c["c"],
                      c["bbox"], strong(s), s["size"], c["origin"][1]) for s in l["spans"] for k, c in enumerate(s["chars"])]
            if clip:
                chars = [c for c in chars if clip[0] <= (c[1][0] + c[1][2]) / 2 <= clip[2]
                         and clip[1] <= (c[1][1] + c[1][3]) / 2 <= clip[3]]
                if not chars:
                    continue
            if not "".join(c[0] for c in chars).strip():
                continue
            # a space the next letter starts on is not printed ('“ Card”', '1- 844- DFS-' stored; '“Card”',
            # '1-844-DFS-' printed): the next letter starts where the space starts (Discover: 0 % into it). A printed
            # space kerned under the next letter starts it further in ('away. You', American Express: 17 %)
            chars = [c for i, c in enumerate(chars) if not (
                c[0] == " " and i + 1 < len(chars) and chars[i + 1][0].strip()
                and chars[i + 1][1][0] <= c[1][0] + 0.05 * (c[1][2] - c[1][0]))]
            text, pieces, prev = "", [], None
            last = ""  # the last visible character
            for ch, bb, bold, size, up in group_raised(chars):
                if up:  # raised text: an exponent or a footnote mark
                    r = raised(ch, at_start=not text.strip())
                    if marks_apart and re.fullmatch(r"SM|TM", r):  # American Express: 'Amex Send (TM)'
                        r = " (%s)" % r
                    pieces.append((r, bold)); text += r; prev = (ch, bb)
                    continue
                if ch in "\u2009\u200a":  # thin spaces inside a word ("A\u2009P\u2009R")
                    continue
                # Discover prints a bullet as '•' followed by one or two invisible marks (\x07) that the clean-up
                # would read as more bullets ('• • •'); a mark right after a bullet is dropped (a mark alone, as in
                # '“\x07Card”', is the bullet and stays)
                if ch == "\u0007" and last in ("•", "\u0007"):
                    continue
                if ch.strip():
                    last = ch
                gap = bb[0] - prev[1][2] if prev else 0
                sep = " " if prev and ch != " " and prev[0] != " " and gap > size * 0.2 else ""
                if pieces and pieces[-1][1] == bold:
                    pieces[-1] = (pieces[-1][0] + sep + ch, bold)
                else:
                    pieces.append((sep + ch, bold))
                text += sep + ch
                prev = (ch, bb)
            sizes = [c[3] for c in chars if c[0].strip()]
            bbox = (min(c[1][0] for c in chars), l["bbox"][1], max(c[1][2] for c in chars), l["bbox"][3]) if clip else l["bbox"]
            out.append((*bbox, text.strip(), [(t, b) for t, b in pieces if t], max(sizes) if sizes else 0))
            if text != text.rstrip():
                spaced.add(out[-1][:5])
    # two pieces of one printed line stored as separate lines, on the same baseline and touching ('de' + 'clared
    # incapacity;'): joined, no space; a space if the first piece ends with one (Wells Fargo: '9. Interpreter ' +
    # 'Certification ')
    out.sort(key=lambda l: (round(l[3], 0), l[0]))
    merged = []
    for l in out:
        m = merged[-1] if merged else None
        if m and abs(m[3] - l[3]) < 1 and abs(m[1] - l[1]) < 1.5 and 0 <= l[0] - m[2] < 0.5 and l[4] and m[4]:
            sep = " " if m[:5] in spaced else ""
            merged[-1] = (m[0], min(m[1], l[1]), l[2], max(m[3], l[3]), m[4] + sep + l[4],
                          m[5] + ([(" ", m[5][-1][1])] if sep and m[5] else []) + l[5], max(m[6], l[6]))
            if l[:5] in spaced:
                spaced.add(merged[-1][:5])
        else:
            merged.append(l)
    return merged


def all_bold(l):
    return all(b for t, b in l[5] if t.strip())


def lead_of(l, ends):
    """A bold run opening the line and ending in one of `ends` ('?', ':', '.'), with text after it."""
    if not l[5] or not l[5][0][1]:
        return None
    lead = l[5][0][0].strip()
    rest = l[4][len(l[5][0][0].strip()):].strip() if l[4].startswith(lead) else ""
    if rest[:1] in ends and not lead.endswith(tuple(ends)):  # the stop after the bold run in regular weight
        lead, rest = lead + rest[0], rest[1:].strip()
    if lead.endswith(tuple(ends)) and len(lead) < 120:
        return lead, rest
    return None


class Out:
    def __init__(self):
        self.rows = []

    def add(self, page, part, heading, sub, column, text):
        text = clean(text)
        if not text:
            return
        key = [part, heading, sub, column]
        if self.rows and self.rows[-1][1:5] == key:
            self.rows[-1][5] = clean(self.rows[-1][5] + " " + text)  # joined, then cleaned: a hyphen at a line end joins up
        else:
            self.rows.append([page] + key + [text])


def dark_boxes(page, limit=0.9):
    return [g["rect"] for g in page.get_drawings() if g.get("fill") and max(g["fill"]) < limit
            and g["rect"].width > 20 and g["rect"].height > 6]


def pricing_page(page, pno, out, foot_y, cop=()):
    """A first page of pricing: a ruled table, with a title above and notes below."""
    lines = [l for l in page_lines(page) if l[1] < foot_y and l not in cop]
    boxes = dark_boxes(page)
    # the table starts at its first title bar; anything ruled above it is not the table (Discover's logo sits in a
    # small ruled frame, with the page title inside it)
    bars = [b.y0 for b in boxes if b.width > page.rect.width * 0.5]
    first_bar = min(bars) if bars else 0
    rows = [r for r in grid(page) if r[0] >= first_bar - 1 and any(r[0] <= (l[1] + l[3]) / 2 <= r[1] for l in lines)]
    inside = lambda l: any(r[0] <= (l[1] + l[3]) / 2 <= r[1] and r[2][0][0] <= (l[0] + l[2]) / 2 <= r[2][-1][1] for r in rows)
    top = rows[0][0] if rows else page.rect.height
    bottom = rows[-1][1] if rows else 0
    part, group, head = "", "", None
    above = sorted([l for l in lines if l[3] <= top + 1], key=lambda l: (round(l[1]), l[0]))
    big = max([l[6] for l in above] + [0])  # the title: the largest bold line above the table
    for l in above:
        if l[6] >= big - 0.1 and all_bold(l):
            out.add(pno, "(title)", "", "", "", l[4])
        else:
            out.add(pno, "(introduction)", "", "", "", l[4])
    for y0, y1, cells in rows:
        cl = [sorted(page_lines(page, clip=(x0, y0, x1, y1)), key=lambda l: (round(l[1]), l[0])) for x0, x1 in cells]
        texts = [" ".join(l[4] for l in c) for c in cl]
        if len(cells) == 1 or not any(texts[1:]):
            dark = any(b.y0 - 1 <= (y0 + y1) / 2 <= b.y1 + 1 for b in boxes)
            if texts[0].strip() and (dark or all(all_bold(l) for l in cl[0])) and not any(texts[1:]):
                part = clean(texts[0])
                group = ""
                if not dark and len(cells) > 1:
                    group, part = clean(texts[0]), part  # a bold label with nothing beside it: 'Transaction Fees'
                    part = out.rows[-1][1] if out.rows else part
                continue
            out.add(pno, part, "(line across the table)", "", "", " ".join(texts))
            continue
        lab = cl[0]
        subs, labs = [], []
        for l in lab:
            if l[4].lstrip().startswith("•"):
                subs.append([l[1], l[4].lstrip("• ").strip()])
            elif subs:
                subs[-1][1] += " " + l[4]
            else:
                labs.append(l[4])
        name = clean(" ".join(labs))
        if subs:
            g = name or group
            for i, (sy, st) in enumerate(subs):
                ny = subs[i + 1][0] if i + 1 < len(subs) else 1e9
                out.add(pno, part, g + " > " + clean(st), "", "", " ".join(l[4] for l in cl[1] if sy - 3 <= l[1] < ny - 3))
        else:
            out.add(pno, part, (group + " > " + name) if group and not all(all_bold(l) for l in lab) else name, "", "", texts[1])
    # notes under the table
    notes = sorted([l for l in lines if not inside(l) and l[1] >= bottom - 1], key=lambda l: (round(l[1]), l[0]))
    w = page.rect.width
    group = ""
    for l in notes:
        x0, y0, x1, y1, t, pieces, size = l
        if all_bold(l) and re.sub(r"[^A-Za-z]", "", t).isupper() and abs((x0 + x1) / 2 - w / 2) < 80:
            group, head = clean(t), None
            continue
        fn = re.match(r"^\((\d)\) ", t)  # a footnote: its raised number read as '(1) '
        if fn and size and pieces:
            head = "Footnote " + fn.group(1)
            out.add(pno, "Notes", (group + " > " if group else "") + head, "", "", t)
            continue
        ld = lead_of(l, ("?", ":"))
        if ld:
            head = clean(ld[0].rstrip(":"))
            out.add(pno, "Notes", (group + " > " if group else "") + head, "", "", ld[1])
            continue
        out.add(pno, "Notes", (group + " > " if group else "") + (head or "(text)"), "", "", t)


def copyright_lines(page):
    """The copyright block: a line opening with '©' and the lines printed directly under it ('©2026 Capital One.
    Capital One is a federally registered service mark. ...'; '© 2014 Capital One' / '... service mark.' / 'All
    rights reserved.'), wherever on the page it sits."""
    ls = sorted(page_lines(page), key=lambda l: (l[1], l[0]))
    out = []
    for i, l in enumerate(ls):
        if l[4].startswith("©"):
            block = [l]
            for m in ls[i + 1:]:
                if 0 <= m[1] - block[-1][1] <= block[-1][6] * 1.6 and m[0] < block[-1][2] and m[2] > block[-1][0] - 60:
                    block.append(m)
                elif m[1] > block[-1][1] + block[-1][6] * 1.6:
                    break
            out += [b for b in block if b not in out]
    return out


def foot_items(page, pno, out, issuer):
    """The foot of the page: copyright block, form codes, page number (left out). Returns (the y above which the
    page's text runs, the copyright lines, wherever they sit)."""
    ls = page_lines(page)
    h = page.rect.height
    cop = copyright_lines(page)
    body = collections.Counter(round(l[6]) for l in ls).most_common(1)[0][0] if ls else 10
    foot = [l for l in ls if l[1] > h - 60 and (l[6] < body - 0.5 or re.fullmatch(r"[-–\s]*\d+[-–\s]*", l[4]))]
    top = min(l[1] for l in foot) if foot else h
    for l in sorted(cop + [l for l in ls if l[1] >= top - 1 and l not in cop], key=lambda l: (round(l[1]), l[0])):
        t = l[4]
        if re.fullmatch(r"[-–\s]*\d+[-–\s]*", t):
            continue  # page number
        if re.search(r"\b(BR\d+|M-\d+|COF Customer Agreement \d+|CMA[A-Z0-9]+)\b", t) and len(t) < 60:
            out.add(pno, "(form code)", "", "", "", t)
        else:
            out.add(pno, "(footer)", "", "", "", t)
    return top - 1, cop


def read_capone(pdf):
    doc = pymupdf.open(pdf)
    out = Out()
    st = {"heading": "", "sub": "", "title": False}
    for pi, page in enumerate(doc):
        pno = pi + 1
        foot_y, cop = foot_items(page, pno, out, C1)
        if pno == 1:
            pricing_page(page, pno, out, foot_y, cop)
            continue
        ls = [l for l in page_lines(page) if l[1] < foot_y and l not in cop]
        if not ls:
            continue
        body = collections.Counter(round(l[6]) for l in ls).most_common(1)[0][0]
        mid = page.rect.width / 2
        prev_head_y = None
        for l in sorted(ls, key=lambda l: (l[0] >= mid - 10, round(l[1]), l[0])):
            x0, y0, x1, y1, t, pieces, size = l
            if all_bold(l) and size >= body + 0.9:
                if not st["title"]:  # 'Capital One Customer Agreement'
                    out.add(pno, "(agreement title)", "", "", "", t)
                    st["title"] = True
                    continue
                if prev_head_y is not None and 0 < y0 - prev_head_y < size * 1.6:
                    st["heading"] = clean(st["heading"] + " " + t)  # a heading on two lines
                else:
                    st["heading"], st["sub"] = clean(t), ""
                prev_head_y = y0
                continue
            prev_head_y = None
            # a Glossary entry: a bold quoted term opening a line, with or without a bullet before it
            # ('•"Account" means ...'; Kohl's Rewards Visa: '"Account" means ...')
            m = re.match(r"^(?:•\s*)?([“\"][^”\"]{1,60}[”\"])\s*(.*)$", t)
            if st["heading"] == "Glossary" and m and any(b for tx, b in pieces[:2] if tx.strip()):
                st["sub"] = clean(m.group(1))
                out.add(pno, "Customer Agreement", st["heading"], st["sub"], "", t)
                continue
            out.add(pno, "Customer Agreement", st["heading"], st["sub"], "", t)
    return out.rows


def read_discover(pdf):
    doc = pymupdf.open(pdf)
    out = Out()
    st = {"section": "", "heading": "", "sub": ""}
    for pi, page in enumerate(doc):
        pno = pi + 1
        foot_y, cop = foot_items(page, pno, out, DB)
        if pno == 1:
            pricing_page(page, pno, out, foot_y, cop)
            continue
        ls = [l for l in page_lines(page) if l[1] < foot_y and l not in cop]
        if not ls:
            continue
        w = page.rect.width
        big = max(l[6] for l in ls)
        title = [l for l in ls if l[6] >= big - 0.1 and all_bold(l) and abs((l[0] + l[2]) / 2 - w / 2) < 120]
        for l in title:
            out.add(pno, "(agreement title)", "", "", "", l[4])
        ls = [l for l in ls if l not in title]
        rules = sorted({round(it[1].y, 1) for g in page.get_drawings() for it in g["items"]
                        if it[0] == "l" and abs(it[1].y - it[2].y) < 1 and abs(it[1].x - it[2].x) > w * 0.6})
        bands = list(zip([0] + rules, rules + [foot_y]))
        for a, b in bands:
            row = [l for l in ls if a <= (l[1] + l[3]) / 2 < b]
            if not row:
                continue
            # a section title: a bold line at the left margin printed larger than the row labels ('USING YOUR
            # ACCOUNT', 'FEES (See your Pricing Schedule for Additional Fees)'); one printed again at the top of the
            # next page, where the section carries on, is kept as a marked item
            body = collections.Counter(round(l[6], 1) for l in ls).most_common(1)[0][0]
            heads = [l for l in row if all_bold(l) and l[6] >= body + 1.4 and l[0] < 40]
            if heads:
                title = clean(" ".join(l[4] for l in sorted(heads, key=lambda l: (l[1], l[0]))))
                if title == st["section"]:
                    out.add(pno, st["section"], "(title printed again on a new page)", "", "", title)
                else:
                    st.update(section=title, heading="", sub="")
                row = [l for l in row if l not in heads]
                if not row:
                    continue
            # columns: lines grouped by where they start
            starts = sorted({round(l[0]) for l in row})
            cols = []
            for x in starts:
                if cols and x - cols[-1][-1] < 30:
                    cols[-1].append(x)
                else:
                    cols.append([x])
            colx = [c[0] for c in cols]
            col_of = lambda l: max(i for i, x in enumerate(colx) if l[0] >= x - 30)
            first = [l for l in row if col_of(l) == 0]
            label = len(cols) > 1 and first and all(all_bold(l) for l in first) and max(l[2] for l in first) < colx[1]
            if label:
                st["heading"], st["sub"] = clean(" ".join(l[4] for l in sorted(first, key=lambda l: l[1]))), ""
                textcols = range(1, len(cols))
            else:
                st["heading"] = "" if st["heading"] and not label and len(cols) else st["heading"]
                st["heading"], st["sub"] = "", ""
                textcols = range(0, len(cols))
            prev = None
            for k in textcols:
                for l in sorted([l for l in row if col_of(l) == k], key=lambda l: (round(l[1]), l[0])):
                    t = re.sub(r"^([“\"])[\u0007•]\s*", r"• \1", l[4])  # '“•Card”' is printed '• “Card”'
                    para = prev is None or re.search(r"[.:;?)][”\"’]?$", prev[4]) is not None
                    m = re.match(r"^(?:•\s*)?([“\"][^”\"]{1,60}[”\"])\s", t)
                    ld = lead_of(l, (":", "."))
                    if para and m and any(b for _, b in l[5][:2]):
                        st["sub"] = clean(m.group(1))
                    elif para and ld and not re.match(r"^[•\-–]", t):
                        st["sub"] = clean(ld[0].rstrip(":."))
                    out.add(pno, st["section"] or "(before the first section)", st["heading"], st["sub"], "", t)
                    prev = l
    return out.rows


def build(quarter):
    rows = []
    for issuer, stem, card in CARDS:
        f = file_of(issuer, stem, quarter)
        reader = read_discover if issuer == DB else read_capone
        for pg, part, h, sub, col, t in reader(f):
            rows.append(dict(card=card, issuer=issuer, file=os.path.basename(f), page=pg, part=part, heading=h,
                             subheading=sub, column=col, text=t))
    out = os.path.join(ROOT, "capone_text_%s.csv" % quarter)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL)
        w.writeheader(); w.writerows(rows)
    print("%d passages from %d agreements -> %s" % (len(rows), len(CARDS), os.path.relpath(out)))


def check(quarter):
    rows = list(csv.DictReader(open(os.path.join(ROOT, "capone_text_%s.csv" % quarter), newline="")))
    words = lambda t: re.findall(r"[a-z0-9]+", clean(t).lower())
    bad = 0
    for issuer, stem, card in CARDS:
        f = file_of(issuer, stem, quarter)
        src = collections.Counter()
        for page in pymupdf.open(f):
            for l in page_lines(page):
                if not re.fullmatch(r"[-–\s]*\d+[-–\s]*", l[4]) or l[1] < page.rect.height - 60:
                    src.update(words(l[4]))
        mine = [r for r in rows if r["file"] == os.path.basename(f)]
        out, seen = collections.Counter(), set()
        for r in mine:
            # a title is counted once where it is printed: the part once, each step of a heading path once
            # ('THINGS YOU SHOULD KNOW ABOUT THIS CARD' heads several notes but is printed once); my labels are not
            if r["part"] and not r["part"].startswith("(") and r["part"] not in ("Notes", "Customer Agreement") \
                    and ("p", r["part"]) not in seen:
                seen.add(("p", r["part"])); out.update(words(r["part"]))
            path = r["heading"].split(" > ") if r["heading"] else []
            for i, step in enumerate(path):
                k = ("h", r["part"], tuple(path[:i + 1]))
                if k in seen or step.startswith("(") or step.startswith("Footnote "):
                    continue
                seen.add(k); out.update(words(step))
            out.update(words(r["text"]))
        lost, extra = src - out, out - src
        flag = "" if not lost and not extra else "  <-- check"
        bad += bool(flag)
        print("%-52s words %5d  missing %3d  extra %3d%s" % (card[:52], sum(src.values()), sum(lost.values()), sum(extra.values()), flag))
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


def markdown(quarter, name="capitalone_2026Q2"):
    """One file per card, standing alone: its pricing page, then its agreement, each in the order printed under its
    own headings, the page after each passage. Passages are left out only by their reviewed text
    (data/cfpb/rules/dropped_passages.csv), as for the other banks."""
    from cfpb_markdown import text_key, REVIEWED_TEXT
    tidy = lambda t: re.sub(r"(?<=[a-z%])\.([1-3a-e])(?=\s|$)", r". (\1)", re.sub(r"•(\s*•)+", "•", t))
    rows = list(csv.DictReader(open(os.path.join(ROOT, "capone_text_%s.csv" % quarter), newline="")))
    man = {r["file"]: r for r in csv.DictReader(open(os.path.join(ROOT, "manifest.csv"), newline=""))}
    out = os.path.join(ROOT, name)
    os.makedirs(out, exist_ok=True)
    for issuer, stem, card in CARDS:
        mine = [r for r in rows if r["card"] == card]
        f = mine[0]["file"]
        m = man.get(f, {})
        meta = lambda part: " / ".join(r["text"] for r in mine if r["part"] == part)
        n_left = sum(text_key(r["text"]) in REVIEWED_TEXT for r in mine if not r["part"].startswith("("))
        body = [r for r in mine if not r["part"].startswith("(") and text_key(r["text"]) not in REVIEWED_TEXT
                and r["heading"] != "(title printed again on a new page)"]
        lines = ["# %s" % card, "",
                 "| | |", "|---|---|",
                 "| Issuer | %s |" % issuer.replace("_", " "),
                 "| Filed in | %s |" % quarter.replace("_", " "),
                 "| File | %s |" % f,
                 "| Source | %s |" % m.get("source_url", ""),
                 "| Pages | %s |" % m.get("pages", ""),
                 "| Title as printed | %s |" % meta("(title)"),
                 "| Agreement title as printed | %s |" % meta("(agreement title)"),
                 "| Form codes | %s |" % meta("(form code)"),
                 "| Printed at the foot of the pages | %s |" % " / ".join(dict.fromkeys(r["text"] for r in mine if r["part"] == "(footer)")), "",
                 "A card usable anywhere on its payment network (data/cfpb/DECISIONS.md). The text word for word, under "
                 "the document's own headings, in the order printed, with the page after each passage.", "",
                 ("Left out here: %d passages, each read: not part of planning, or nothing to set (each listed with its reason in "
                  "data/cfpb/rules/dropped_passages.csv; the full text is in capone_text_%s.csv)." % (n_left, quarter)) if n_left else
                 "Left out here: nothing. No passage of this card has been reviewed for leaving out yet.", ""]
        intro = [r for r in mine if r["part"] == "(introduction)" and text_key(r["text"]) not in REVIEWED_TEXT]
        lines += ["## Pricing (page 1)", ""] + ["%s (page %s)" % (tidy(r["text"]), r["page"]) for r in intro] + ([""] if intro else [])
        cur = [None, None, None]
        agreement_started = False
        for r in body:
            if r["page"] != "1" and not agreement_started:
                lines += ["## Agreement", ""]; agreement_started = True; cur = [None, None, None]
            sec, hd, sub = r["part"], r["heading"], r["subheading"]
            if sec != cur[0]:
                if sec not in ("Customer Agreement", "Notes") or True:
                    lines += ["### " + sec, ""]
                cur = [sec, None, None]
            bits = hd.split(" > ") if hd else []
            if hd != cur[1]:
                old = cur[1].split(" > ") if cur[1] else []
                for i, b in enumerate(bits):
                    if i < len(old) and old[i] == b and i < len(bits) - 1:
                        continue
                    if b.startswith("("):
                        continue
                    lines += [("#### " if i == 0 else "**") + b + ("" if i == 0 else "**"), ""]
                cur[1], cur[2] = hd, None
            if sub != cur[2]:
                if sub:
                    lines += ["**%s**" % sub, ""]
                cur[2] = sub
            lines += ["%s (page %s)" % (tidy(r["text"]), r["page"]), ""]
        fname = re.sub(r"[^A-Za-z0-9]+", "_", card).strip("_") + ".md"
        with open(os.path.join(out, fname), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
    print("%d Markdown files in data/cfpb/%s/" % (len(CARDS), name))


if __name__ == "__main__":
    main()
