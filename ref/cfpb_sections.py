#!/usr/bin/env python3
"""The agreement text (page 3 on) as the agreement itself lays it out: section, heading, part, text, page.

No list of terms is decided in advance: every section title and every row heading the agreement prints becomes an
item, and its text is kept word for word.

How the layout is read (PyMuPDF):
  - tables: the agreement draws its tables as grids of ruled lines. Each row is the space between two horizontal
    rules; its cells are the spaces between the vertical rules that cross it. Every word goes to the cell it sits in.
    A row whose words are all bold and larger than the body text is a header row: it names the columns (e.g.
    "IMPORTANT TERM | WHAT IT MEANS TO YOU | OUR RESPONSIBILITY"). The first column is the row heading; the other
    cells are its parts, named by their column. A row with an empty first column continues the row above (a row
    carried over to the next page).
  - outside tables: lines in reading order (frame by frame; frames sorted by column, then from the top). A bold line
    in a larger font is a section title; a bold line in body size starts a new heading (e.g. "Who will pay for
    costs?"). Text between a section title and its table is the section's introduction.
Page numbers and the COL code in the footer are left out.

Needs PyMuPDF (pip install pymupdf; the project's .venv has it).

Usage:
  .venv/bin/python -I ref/cfpb_sections.py [--quarter 2026_Q2] [--issuer JPMORGAN_CHASE_BANK_NATIONAL_ASSOCIATION] [--only FILE]
Writes data/cfpb/sections_<issuer>_<quarter>.csv: file, page, section, heading, part, text.
"""
import argparse, csv, os, re, sys
import pymupdf

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")
FOOTER = re.compile(r"^(\d{1,2}|[A-Z]{3}\d{5}|CFB\d+|\d{3}[A-Z]?(/\d{3}[A-Z]?)* v\d+|v\d+)$")  # page numbers, form codes ('COL00072', '089 v28')


def is_bold(span):
    """Set off from the body text: bold, or italic (Billing Rights uses italic headings)."""
    return bool(span["flags"] & 18) or any(w in span["font"] for w in ("Bold", "Black", "Heavy", "Semibold", "Demi", "Obli", "Italic"))


def clean(t):
    # a soft hyphen marks a word broken at a line end ("unwill\u00ad" + "ing"): the word joins up, no space
    t = re.sub("\u00ad\\s*", "", t.replace("\u00a0", " "))
    # a bullet followed by invisible marks (\u0007): the marks are not more bullets ('• \u0007' read as '• •');
    # a mark alone is the bullet (Citi prints its bullets that way)
    t = re.sub("([•\u0007])(?:\\s*\u0007)+", r"\1", t).replace("\u0007", "•")
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s*—\s*", "—", t)  # 'Calculation— Daily' (a line break after the dash)
    t = re.sub(r"•(?=\S)", "• ", t)  # a bullet and its text are separate pieces in the PDF
    # a hyphenated word broken at a line end ('government-' / 'mandated'): joined, the hyphen kept; not before
    # 'and' or 'or', where the hyphen is a suspended one ('pre- and post-')
    t = re.sub(r"(?<=[A-Za-z])- (?=[a-z])(?!(?:and|or)\b)", "-", t)
    t = re.sub(r"(?<=[A-Za-z]-[a-z]{2})- (?=[A-Z])", "-", t)  # inside a hyphenated chain: 'Truth-in- Lending'
    t = re.sub(r"(?<=[A-Za-z]-[a-z]{1})- (?=[A-Z])", "-", t)
    # letter-spaced words in some PDFs: 'W e', 'T he', 'W hile', 'W ithin', 'D escription', 'A ny'. Only these are
    # joined: a capital standing alone is often a letter in its own right ('Regulation Z require', 'Where B is the
    # Citi Flex Plan balance', 'I think'), which an open-ended rule wrongly joined ('Zrequire', 'Bis')
    return re.sub(r"\b(W) (e|hile|ithin|hen|here|hat|ith)\b|\b(T) (he|his|hese|hey|hen|here|hat)\b|\b(D) (escription)\b|\b(A) (ny)\b",
                  lambda m: "".join(g for g in m.groups() if g), t)


def raised(text, at_start):
    """Raised text (set smaller, above the line): a single digit or a letter a-e is a footnote mark, set apart as
    '(1)'; anything else is an exponent, marked '^' ('(1+IPAPR/12)^-N', '(1+APR/365)^(365/12)')."""
    r = text.strip()
    if not r:
        return text
    if re.fullmatch(r"[®™℠]|SM|TM", r):  # a trademark sign set raised ('Visa®'): as printed
        return r
    if re.fullmatch(r"\d|[a-e]", r):
        return "(%s) " % r if at_start else " (%s)" % r
    return "^" + r


def group_raised(chars):
    """chars: [(ch, bbox, bold, size, baseline y)] of one line. Each run of raised characters (set at under 80 % of
    the line's type size, with its baseline above the line's) becomes one item: [(text, bbox, bold, size, raised)]."""
    vis = [c for c in chars if c[0].strip()]
    if not vis:
        return [(c[0], c[1], c[2], c[3], False) for c in chars]
    big = max(c[3] for c in vis)
    base = max(c[4] for c in vis if c[3] >= big - 0.1)
    out = []
    for c in chars:
        up = bool(c[0].strip()) and c[3] < big * 0.8 and c[4] < base - 0.8
        if up and out and out[-1][4]:
            t, bb, b, sz, _ = out[-1]
            out[-1] = (t + c[0], (bb[0], bb[1], c[1][2], bb[3]), b, sz, True)
        else:
            out.append((c[0], c[1], c[2], c[3], up))
    return out


def heading_name(t):
    t = clean(t).strip(" :.")
    t = re.sub(r"\s*(SM|®)(?=\s|$)", "", t)
    t = re.sub(r"(\w)- (\w)", r"\1-\2", t)  # a word broken across lines: 'Credit- Limit'
    return re.sub(r"^[.…]+\s*", "", t)  # '… my card is lost' -> 'my card is lost'


def merge(vals, tol=1.5):
    out = []
    for v in sorted(vals):
        if not out or v - out[-1] > tol:
            out.append(v)
    return out


def grid(page):
    """Table rows on the page: [(y0, y1, [(x0, x1), ...])], from the ruled lines."""
    hs, vs = [], []
    for g in page.get_drawings():
        for it in g["items"]:
            if it[0] == "l":
                a, b = it[1], it[2]
                if abs(a.y - b.y) < 1 and abs(a.x - b.x) > 20:
                    hs.append((a.y, min(a.x, b.x), max(a.x, b.x)))
                elif abs(a.x - b.x) < 1 and abs(a.y - b.y) > 5:
                    vs.append((a.x, min(a.y, b.y), max(a.y, b.y)))
            elif it[0] == "re":
                r = it[1]
                if r.height < 2 and r.width > 20:
                    hs.append(((r.y0 + r.y1) / 2, r.x0, r.x1))
                elif r.width < 2 and r.height > 5:
                    vs.append(((r.x0 + r.x1) / 2, r.y0, r.y1))
    rows = []
    ys = merge([h[0] for h in hs] + [v[1] for v in vs] + [v[2] for v in vs], tol=3)
    for y0, y1 in zip(ys, ys[1:]):
        mid = (y0 + y1) / 2
        xs = merge([v[0] for v in vs if v[1] - 1 <= mid <= v[2] + 1])
        if len(xs) >= 2 and y1 - y0 > 4:
            rows.append((y0, y1, list(zip(xs, xs[1:]))))
    # a break in the rules that a line of text runs across isn't a row boundary ('Penalty APR and When It' /
    # 'Applies' across a rule drawn only inside the right-hand box): the two rows are one
    boxes = [l["bbox"] for b in page.get_text("dict")["blocks"] for l in b.get("lines", [])]
    out = []
    for r in rows:
        if out and len(r[2]) == len(out[-1][2]) > 1 and abs(out[-1][1] - r[0]) < 3:
            c0 = (r[2][0][0] + r[2][0][1]) / 2
            ruled = any(abs(h[0] - r[0]) < 3 and h[1] - 1 <= c0 <= h[2] + 1 for h in hs)
            crossed = any(by0 < r[0] - 2 and by1 > r[0] + 2 and r[2][0][0] <= bx0 <= r[2][-1][1]
                          for bx0, by0, bx1, by1 in boxes)
            if not ruled and crossed:
                out[-1] = (out[-1][0], r[1], out[-1][2])
                continue
        out.append(r)
    return out


def margin_mark(page, x0, text):
    """A one- or two-digit number alone in the right margin ('2' beside 'Flexible Financing Offers' in 14 agreements,
    '8' in one): a layout mark in smaller type, not agreement text."""
    return text.strip().isdigit() and len(text.strip()) <= 2 and x0 > page.rect.width - 20


def lines_of(page):
    """Every text line: (x0, y0, x1, y1, text, bold, size, frame number)."""
    out = []
    for bi, b in enumerate(page.get_text("dict")["blocks"]):
        if b["type"] != 0:
            continue
        for l in b["lines"]:
            sp = [s for s in l["spans"] if s["text"].strip()]
            if sp and margin_mark(page, l["bbox"][0], "".join(s["text"] for s in sp)):
                continue
            if sp:
                out.append((*l["bbox"], "".join(s["text"] for s in l["spans"]), all(is_bold(s) for s in sp),
                            max(s["size"] for s in sp), bi))
    return out


def words_with_style(page):
    """Words with their bold flag and size: (x0, y0, x1, y1, word, bold, size)."""
    spans = [(s["bbox"], is_bold(s), s["size"]) for b in page.get_text("dict")["blocks"] if b["type"] == 0
             for l in b["lines"] for s in l["spans"] if s["text"].strip()]
    out = []
    for w in page.get_text("words"):
        if margin_mark(page, w[0], w[4]):
            continue
        cx, cy = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
        st = next(((bd, sz) for (x0, y0, x1, y1), bd, sz in spans if x0 - .5 <= cx <= x1 + .5 and y0 - .5 <= cy <= y1 + .5),
                  (False, 0))
        out.append((w[0], w[1], w[2], w[3], w[4], st[0], st[1]))
    return out


def cell_texts(page, y0, y1, cells):
    """The text of each cell of a table row, from the PDF's lines in their own order; a line crossing two cells is
    split between them span by span."""
    out = [[] for _ in cells]
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            parts = [[] for _ in cells]
            for sp in l["spans"]:
                if not sp["text"].strip():
                    for k in range(len(cells)):
                        if parts[k]:
                            parts[k].append(sp["text"])
                    continue
                cx, cy = (sp["bbox"][0] + sp["bbox"][2]) / 2, (sp["bbox"][1] + sp["bbox"][3]) / 2
                if not (y0 <= cy <= y1) or margin_mark(page, sp["bbox"][0], sp["text"]):
                    continue
                for k, (x0, x1) in enumerate(cells):
                    if x0 <= cx <= x1:
                        parts[k].append(sp["text"])
            for k in range(len(cells)):
                t = "".join(parts[k]).strip()
                if t:
                    out[k].append((l["bbox"][1], l["bbox"][0], t, all(is_bold(sp) for sp in l["spans"] if sp["text"].strip())))
    return [[x for x in sorted(c, key=lambda x: (round(x[0]), x[1]))] for c in out]


def text_of(words):
    """Words of one cell in reading order: by line (top to bottom), then left to right."""
    ws = sorted(words, key=lambda w: (round(w[1] / 3), w[0]))
    return clean(" ".join(w[4] for w in ws if not FOOTER.match(w[4]) or len(ws) > 1))


def body_size(doc, first):
    sizes = [round(l[6], 1) for p in range(first - 1, len(doc)) for l in lines_of(doc[p]) if len(l[4]) > 40]
    return max(set(sizes), key=sizes.count)


def read_agreement(pdf, first_page):
    doc = pymupdf.open(pdf)
    body = body_size(doc, first_page)
    items = []  # [section, heading, part, text, page]
    state = {"section": "", "heading": "", "columns": None}

    def add(heading, part, text, page):
        text = clean(text)
        if not text or FOOTER.match(text):
            return
        last = items[-1] if items else None
        if last and last[0] == state["section"] and last[1] == heading and last[2] == part:
            last[3] += " " + text
        else:
            items.append([state["section"], heading, part, text, page])

    def free_text(ls_all, pno, w):
        """Lines outside any table, in reading order; titles and bold headings start new items."""
        frames = {}
        for l in ls_all:
            frames.setdefault(l[7], []).append(l)
        events = [(min(l[1] for l in ls), int(min(l[0] for l in ls) // (w / 3)), ls) for ls in frames.values()]
        # a page in columns: body frames (not titles, narrower than half the page) in two or more thirds
        body_frames = [e for e in events if not all(l[5] and l[6] >= body + 1.5 for l in e[2])
                       and max(l[2] for l in e[2]) - min(l[0] for l in e[2]) < w * 0.45]
        multi = len({e[1] for e in body_frames}) > 1
        # a centred title heads the page wherever it sits; everything else by column or by position
        def centred_title(ls):
            return all(l[5] and l[6] >= body + 1.5 for l in ls) and \
                abs((min(l[0] for l in ls) + max(l[2] for l in ls)) / 2 - w / 2) < w * 0.15
        events.sort(key=lambda e: (not centred_title(e[2]),) + ((e[1], e[0]) if multi else (e[0], e[1])))
        for _, _, ls in events:
            # consecutive lines in the same style read as one unit: a bold sentence over two lines stays a sentence
            units = []
            for x0, y0, x1, y1, t, bold, size, _ in sorted(ls, key=lambda l: (l[1], l[0])):
                if FOOTER.match(t.strip()):
                    continue
                u = units[-1] if units else None
                big = size >= body + 4  # a display title, bold or not ('WELCOME TO' / 'YOUR ACCOUNT')
                if u and (bold or big) and (u["bold"] or u["size"] >= body + 4) and abs(u["size"] - size) < 0.3 \
                        and y0 - u["y1"] < size * 0.9 \
                        and not u["text"].rstrip().endswith((".", ":")):
                    u["text"] += " " + t.strip(); u["y1"] = y1
                else:
                    units.append({"x0": x0, "y0": y0, "y1": y1, "text": t.strip(), "bold": bold, "size": size})
            buf = []
            for u in units:
                t, bold, size, x0, y0 = u["text"], u["bold"], u["size"], u["x0"], u["y0"]
                if re.match(r"^Copyright ©", t.strip()):  # 'Copyright ©2024 JPMorgan Chase & Co. ...': foot text
                    if buf:
                        add(state["heading"], "", " ".join(buf), pno); buf = []
                    items.append(["(footer)", "", "", clean(t), pno])
                    continue
                if (bold and size >= body + 1.5) or size >= body + 4:  # section title
                    if buf:
                        add(state["heading"], "", " ".join(buf), pno); buf = []
                    title = heading_name(t)
                    # a title on two lines ("About Our" / "Relationship") joins the one just read above it
                    if state.get("title_page") == pno and 0 < y0 - state.get("title_y", -99) < size * 1.6 \
                            and abs(state.get("title_x", -99) - x0) < w * 0.3:
                        state["section"] = state["section"] + " " + title
                    else:
                        state["section"] = title
                    state["title_page"], state["title_y"], state["title_x"] = pno, u["y1"] - size, x0
                    state["heading"] = "(section introduction)"
                    continue
                if bold and size >= body - 0.6 and len(t) < 160 and not t.rstrip().endswith("."):  # a heading
                    if buf:
                        add(state["heading"], "", " ".join(buf), pno); buf = []
                    state["heading"] = heading_name(t)
                    continue
                if not state["section"]:
                    # an opening title set in body size: 'WELCOME TO YOUR ACCOUNT Take a moment ...'
                    m = re.match(r"^([A-Z][A-Z .:'’]{8,}?[A-Z.])\s+(?=[A-Z][a-z])", t)
                    if m:
                        state["section"], state["heading"] = heading_name(m.group(1)), "(section introduction)"
                        t = t[m.end():]
                    elif re.fullmatch(r"[A-Z][A-Z .:'’]+", t):
                        # a title alone in capitals ('WELCOME TO YOUR ACCOUNT'; a cover's 'YOUR CARDMEMBER AGREEMENT'
                        # becomes a section with nothing in it)
                        state["section"], state["heading"] = heading_name(t), "(section introduction)"
                        continue
                buf.append(t)
            if buf:
                add(state["heading"], "", " ".join(buf), pno)

    def grid_table(rows, page, pno):
        words = words_with_style(page)
        for y0, y1, cells in rows:
            cw = [[ww for ww in words if x0 <= (ww[0] + ww[2]) / 2 <= x1 and y0 <= (ww[1] + ww[3]) / 2 <= y1]
                  for x0, x1 in cells]
            ct = [clean(" ".join(t for _, _, t, _ in c)) for c in cell_texts(page, y0, y1, cells)]
            allw = [ww for c in cw for ww in c]
            if not allw:
                continue
            if all(ww[5] for ww in allw) and max(ww[6] for ww in allw) > body + 0.3:  # header row
                state["columns"] = [re.sub(r"^(\w+) (?=\1\b)", "", t) for t in ct]
                continue
            names = state["columns"] if state["columns"] and len(state["columns"]) == len(cells) else [""] * len(cells)
            head = ct[0]
            if head:
                state["heading"] = heading_name(head)
            elif not state["heading"]:
                state["heading"] = "(continued)"
            for k in range(1, len(cells)):
                add(state["heading"], names[k], ct[k], pno)
        state["heading_pending"] = False

    def ruleless_table(ls, header, pno):
        """A table drawn without rules: columns from the header row's positions, row headings in the first column,
        each frame of text beside them going to the nearest row heading."""
        cols = []  # [x0, [header texts]]
        for l in sorted(header, key=lambda l: (l[0], l[1])):
            if cols and abs(cols[-1][0] - l[0]) < 30:
                cols[-1][1].append(l[4])
            else:
                cols.append([l[0], [l[4]]])
        names = [re.sub(r"^(\w+) (?=\1\b)", "", clean(" ".join(c[1]))) for c in cols]
        bound = cols[1][0] - 4
        labels = []
        for l in sorted([l for l in ls if (l[0] + l[2]) / 2 < bound], key=lambda l: l[1]):
            if labels and l[1] - labels[-1][1] < l[6] * 0.9:
                labels[-1][1] = l[3]; labels[-1][2] += " " + l[4]
            else:
                labels.append([l[1], l[3], l[4]])
        groups = {}
        for l in ls:
            if (l[0] + l[2]) / 2 >= bound:
                groups.setdefault(l[7], []).append(l)
        placed = []
        for g in groups.values():
            cy = (min(l[1] for l in g) + max(l[3] for l in g)) / 2
            col = max(i for i, c in enumerate(cols) if c[0] - 4 <= min(l[0] for l in g)) if cols else 0
            head = min(labels, key=lambda r: abs((r[0] + r[1]) / 2 - cy))[2] if labels else state["heading"]
            row_y = min(labels, key=lambda r: abs((r[0] + r[1]) / 2 - cy))[0] if labels else 0
            placed.append((row_y, col, min(l[1] for l in g), heading_name(head),
                           " ".join(l[4] for l in sorted(g, key=lambda l: (l[1], l[0])))))
        for row_y, col, _, head, text in sorted(placed):
            state["heading"] = head
            add(head, names[col] if col < len(names) else "", text, pno)
        state["heading_pending"] = False

    for pi in range(first_page - 1, len(doc)):
        page, pno = doc[pi], pi + 1
        w = page.rect.width
        rows = grid(page)
        in_table = lambda x, y: any(r[0] <= y <= r[1] and r[2][0][0] <= x <= r[2][-1][1] for r in rows)
        free = [l for l in lines_of(page) if not in_table((l[0] + l[2]) / 2, (l[1] + l[3]) / 2)
                and not FOOTER.match(l[4].strip())]
        if rows:
            frames = {}
            for l in free:
                frames.setdefault(l[7], []).append(l)
            seq = [(min(l[1] for l in ls), 1, ls) for ls in frames.values()] + [(r[0], 0, r) for r in rows]
            for _, kind, obj in sorted(seq, key=lambda e: (e[0], e[1])):
                if kind:
                    free_text(obj, pno, w)
                else:
                    grid_table([obj], page, pno)
            continue
        # a header row without rules: two or more bold labels, a little larger than the body, on one line
        mid = [l for l in free if l[5] and body + 0.4 <= l[6] < body + 1.5]
        header = []
        for l in mid:
            same = [m for m in mid if abs(m[1] - l[1]) < 3]
            if len(same) >= 2:
                hy = min(m[1] for m in same)
                header = [m for m in mid if hy - 1 <= m[1] <= hy + 14]
                break
        if header:
            hy = min(l[1] for l in header)
            free_text([l for l in free if l[3] <= hy + 1], pno, w)
            state["columns"] = None
            ruleless_table([l for l in free if l[1] > hy + 1 and l not in header], header, pno)
        else:
            free_text(free, pno, w)
    return items


def split_at_known_headings(rows):
    """A heading printed in plain type in one agreement (so read as text) is split out when the same words are a
    heading of the same section in the issuer's other agreements."""
    sec = lambda r: re.sub(r"[^a-z]+", " ", r["section"].lower()).strip()
    known = {}
    for r in rows:
        if r["heading"] and not r["heading"].startswith("("):
            known.setdefault(sec(r), set()).add(r["heading"])
    out = []
    for r in rows:
        mine = {x["heading"] for x in rows if x["file"] == r["file"] and sec(x) == sec(r)}
        parts = [r]
        for h in sorted(known.get(sec(r), ()), key=len, reverse=True):
            if h in mine or r["part"]:
                continue
            new = []
            for q in parts:
                i = q["text"].find(h)
                if i >= 0 and (i == 0 or q["text"][i - 1] in " .:"):
                    before, after = q["text"][:i].strip(), q["text"][i + len(h):].strip(" :")
                    if before:
                        new.append(dict(q, text=before))
                    new.append(dict(q, heading=h, text=after, split="heading in plain type here"))
                else:
                    new.append(q)
            parts = new
        out += parts
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quarter", default="2026_Q2")
    ap.add_argument("--issuer", default="JPMORGAN_CHASE_BANK_NATIONAL_ASSOCIATION")
    ap.add_argument("--only", help="one file name, to check the reading")
    a = ap.parse_args([x for x in sys.argv[1:]])
    with open(os.path.join(ROOT, "rules", "versions.csv"), newline="") as f:
        first = {(r["issuer"], r["quarter"], r["file"]): int(r["first_rules_page"]) for r in csv.DictReader(f)}
    rows = []
    for (iss, q, fname), fp in sorted(first.items()):
        if iss != a.issuer or q != a.quarter or (a.only and fname != a.only):
            continue
        for s, h, part, t, p in read_agreement(os.path.join(ROOT, iss, q, fname), fp):
            rows.append(dict(file=fname, page=p, section=s, heading=h, part=part, text=t, split=""))
    rows = split_at_known_headings(rows)
    out = os.path.join(ROOT, "sections_%s_%s.csv" % (a.issuer, a.quarter))
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL)
        w.writeheader(); w.writerows(rows)
    print("%d items from %d agreements -> %s" % (len(rows), len({r["file"] for r in rows}), os.path.relpath(out)))




# ---------------------------------------------------------------------------------------------------------------
# Pages 1-2: the rates and fees table and the notes under it, as printed
# ---------------------------------------------------------------------------------------------------------------
def spans_of_line(l):
    return [(s["text"], is_bold(s), s["size"]) for s in l["spans"] if s["text"]]


def read_table_pages(pdf, last_page):
    """[part, heading, text, page] for pages 1..last_page.

    The table: a grid of ruled boxes. A row of one box is a part's title ('INTEREST RATES AND INTEREST CHARGES',
    'FEES'); a row of two boxes is a label and its text. A bold label with nothing beside it heads the rows under it
    ('Transaction Fees' > 'Balance Transfers').
    Under the table: a paragraph starts at a bold lead-in ending in ':' ('Minimum Payment:'), at a footnote letter
    ('a We add ...'), after a wider gap between lines, or at a whole-bold line. A short paragraph with no closing
    punctuation is a heading for the paragraphs after it ('Promotional Financing', 'Special Financing')."""
    doc = pymupdf.open(pdf)
    out = []
    part, group, heading = "", "", ""

    def add(p, h, t, pno):
        t = clean(t)
        if not t:
            return
        if out and out[-1][0] == p and out[-1][1] == h:
            out[-1][2] += " " + t
        else:
            out.append([p, h, t, pno])

    for pi in range(0, last_page):
        page, pno = doc[pi], pi + 1
        rows = grid(page)
        words = words_with_style(page)
        in_table = lambda x, y: any(r[0] <= y <= r[1] and r[2][0][0] <= x <= r[2][-1][1] for r in rows)
        # the table title above the grid ('CARDMEMBER AGREEMENT RATES AND FEES TABLE')
        lines = []
        for b in page.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                sp = spans_of_line(l)
                if sp and "".join(s[0] for s in sp).strip():
                    lines.append((l["bbox"], sp))
        top = rows[0][0] if rows else 0
        for (x0, y0, x1, y1), sp in sorted(lines, key=lambda l: (l[0][1], l[0][0])):
            if rows and y1 <= top + 1:
                part = clean("".join(s[0] for s in sp))
        for y0, y1, cells in rows:
            cw = [[w for w in words if x0 <= (w[0] + w[2]) / 2 <= x1 and y0 <= (w[1] + w[3]) / 2 <= y1] for x0, x1 in cells]
            cl = cell_texts(page, y0, y1, cells)
            ct = [clean(" ".join(t for _, _, t, _ in c)) for c in cl]
            if len(cells) == 1:
                t = ct[0]
                if t:
                    part, group = "Rates and Fees Table > " + t, ""
                continue
            label, text = ct[0], ct[1]
            # a group box: a label with indented sub-labels ('Transaction Fees' / '  Balance Transfers' ...), each
            # paired with the text on its own line in the right-hand box
            lab = cl[0]
            subs = [x for x in lab[1:] if x[1] > lab[0][1] + 3] if lab else []
            if subs and len(cells) == 2:
                group = heading_name(lab[0][2]) if lab[0][3] else group
                for i, (sy, _, st, _) in enumerate(subs):
                    ny = subs[i + 1][0] if i + 1 < len(subs) else 1e9
                    t = clean(" ".join(vt for vy, _, vt, _ in cl[1] if sy - 3 <= vy < ny - 3))
                    heading = heading_name(st)
                    add(part, group + " > " + heading, t, pno)
                continue
            label_bold = bool(cw[0]) and all(w[5] for w in cw[0] if not re.fullmatch(r"\(.*|.*\)|[^A-Za-z]*", w[4]))
            if label and not text and label_bold:
                group = heading_name(label)
                continue
            if label_bold:
                group = ""
            h = heading_name(label) if label else heading
            heading = h
            add(part, (group + " > " if group else "") + h, text, pno)
        # under the table
        paras, prev_y1, prev_size = [], None, None
        for (x0, y0, x1, y1), sp in sorted(lines, key=lambda l: (l[0][1], l[0][0])):
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            if in_table(cx, cy) or (rows and y1 <= rows[0][0] + 1):
                continue
            text = "".join(s[0] for s in sp).strip()
            if FOOTER.match(text):
                continue
            size = max(s[2] for s in sp)
            first = sp[0]
            lead = ""
            # bold lead-in ending in ':' ('Minimum Payment:', 'MILITARY LENDING ACT NOTICE:')
            bold_prefix = ""
            for s in sp:
                if s[1]:
                    bold_prefix += s[0]
                else:
                    break
            if bold_prefix.strip().endswith(":") and len(bold_prefix.strip()) < 60:
                lead = bold_prefix.strip().rstrip(":")
            elif re.fullmatch(r"\s*[a-h]\s*", first[0]) and len(sp) > 1 and first[2] < size + .1:
                lead = "Footnote " + first[0].strip()
            whole_bold = all(s[1] for s in sp if s[0].strip())
            gap = prev_y1 is not None and y0 - prev_y1 > (prev_size or size) * 0.55
            heading_line = whole_bold and not lead and len(text) < 90
            if lead or whole_bold or gap or not paras or paras[-1].get("closed"):
                paras.append({"lead": lead, "lines": [text], "bold": whole_bold, "closed": heading_line})
                if lead:
                    paras[-1]["lines"] = [text[len(bold_prefix):].strip() if not lead.startswith("Footnote")
                                          else text[len(first[0]):].strip()]
            else:
                paras[-1]["lines"].append(text)
                paras[-1]["bold"] = False
            prev_y1, prev_size = y1, size
        if paras:
            note_part = "Under the table" if rows else (part if part.startswith("Under") else "Under the table")
            h = heading if not rows else ""
            split = []
            for p in paras:
                # a heading in plain type inside a paragraph: a short line with no closing punctuation after a full
                # sentence ('Promotional Financing Terms for Special Financing and Equal Pay' / 'From time to time,')
                ls, cur = p["lines"], []
                for i, ln in enumerate(ls):
                    nxt = ls[i + 1] if i + 1 < len(ls) else ""
                    starts = i == 0 or ls[i - 1].rstrip().endswith((".", ":"))
                    if not p["lead"] and starts and nxt and not re.search(r"[.:;,)%]$", ln) and len(ln) < 90 \
                            and len(ln) < 0.75 * len(nxt) and nxt[:1].isupper():
                        if cur:
                            split.append(dict(p, lines=cur, lead=p["lead"] if not split or split[-1] is not p else ""))
                        split.append({"lead": "", "lines": [ln], "bold": True})
                        cur = []
                    else:
                        cur.append(ln)
                if cur:
                    split.append(dict(p, lines=cur))
            group_h = ""
            for i, p in enumerate(split):
                t = " ".join(p["lines"])
                is_head = not p["lead"] and (p["bold"] or not re.search(r"[.:;)%]$", t)) and len(t) < 90 and len(p["lines"]) == 1
                if p["lead"]:
                    h, group_h = p["lead"], ""
                    add(note_part, h, t, pno)
                elif is_head:
                    nxt = split[i + 1] if i + 1 < len(split) else None
                    nt = " ".join(nxt["lines"]) if nxt else ""
                    next_is_head = nxt and not nxt["lead"] and (nxt["bold"] or not re.search(r"[.:;)%]$", nt)) \
                        and len(nt) < 90 and len(nxt["lines"]) == 1
                    if next_is_head:
                        group_h = heading_name(t)  # 'Promotional Financing' above 'Special Financing'
                    else:
                        h = (group_h + " > " if group_h else "") + heading_name(t)
                else:
                    add(note_part, h or "(text)", t, pno)
            part = note_part
            heading = h
    return out


def main_tables():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quarter", default="2026_Q2")
    ap.add_argument("--issuer", default="JPMORGAN_CHASE_BANK_NATIONAL_ASSOCIATION")
    ap.add_argument("--only")
    a = ap.parse_args(sys.argv[2:])
    with open(os.path.join(ROOT, "rules", "versions.csv"), newline="") as f:
        first = {(r["issuer"], r["quarter"], r["file"]): int(r["first_rules_page"]) for r in csv.DictReader(f)}
    rows = []
    for (iss, q, fname), fp in sorted(first.items()):
        if iss != a.issuer or q != a.quarter or (a.only and fname != a.only):
            continue
        for p, h, t, pg in read_table_pages(os.path.join(ROOT, iss, q, fname), fp - 1):
            rows.append(dict(file=fname, page=pg, part=p, heading=h, text=t))
    out = os.path.join(ROOT, "table_text_%s_%s.csv" % (a.issuer, a.quarter))
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL)
        w.writeheader(); w.writerows(rows)
    print("%d items from %d agreements -> %s" % (len(rows), len({r["file"] for r in rows}), os.path.relpath(out)))


# ---------------------------------------------------------------------------------------------------------------
# Separate pricing tables (Citi: "Fact Sheet / Pricing Information Table"), as printed
# ---------------------------------------------------------------------------------------------------------------
def black_boxes(page):
    """Filled dark rectangles: the title bars ('Interest Rates and Interest Charges', 'Fees') and the header box of a
    table's first column ('Details About Your Interest Rates')."""
    out = []
    for g in page.get_drawings():
        f = g.get("fill")
        if f and max(f) < 0.3 and g["rect"].width > 20 and g["rect"].height > 8:
            out.append(g["rect"])
    return out


def cell_lines(page, y0, y1, cells):
    """Each cell's lines in the PDF's order, each line a list of (text, bold) spans."""
    out = [[] for _ in cells]
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            parts = [[] for _ in cells]
            for sp in l["spans"]:
                cx, cy = (sp["bbox"][0] + sp["bbox"][2]) / 2, (sp["bbox"][1] + sp["bbox"][3]) / 2
                if not (y0 <= cy <= y1) or margin_mark(page, sp["bbox"][0], sp["text"]):
                    continue
                for k, (x0, x1) in enumerate(cells):
                    if x0 <= cx <= x1:
                        parts[k].append((sp["text"], is_bold(sp) and bool(sp["text"].strip())))
            for k in range(len(cells)):
                if "".join(t for t, _ in parts[k]).strip():
                    out[k].append((l["bbox"][1], l["bbox"][0], parts[k]))
    return [[spans for _, _, spans in sorted(c, key=lambda x: (round(x[0]), x[1]))] for c in out]


def line_text(spans):
    return "".join(t for t, _ in spans)


def bullet_lead(spans):
    """'• Balance Transfer: Either ...' -> ('Balance Transfer', 'Either ...'): a bullet followed by a bold lead-in
    and a colon (the colon bold or not, the rest bold or not); else None."""
    t = clean(line_text(spans).replace("\u0007", "•"))
    if not t.startswith("•"):
        return None
    body = t.lstrip("• ").strip()
    bold = clean("".join(txt for txt, b in spans if b).replace("\u0007", "").replace("•", "")).strip()
    m = re.match(r"^([^:]{2,60}):\s*(.*)$", body)
    # the words before the colon must be bold: 'Late Payment' (bold) ': Up to $41'
    if m and bold and (bold.startswith(m.group(1).strip()) or m.group(1).strip().startswith(bold.rstrip(":").strip())):
        return m.group(1).strip(), m.group(2).strip()
    return None


def read_pricing_table(pdf):
    """[part, heading, column, text, page] for a separate pricing table.

    Title bars (filled dark, full width) start a part. In the ruled tables, a row whose first box is dark is a header
    row: its first box titles the part, its other boxes name the columns. A row of one box is a line across the table.
    A box of bullets with bold lead-ins ('• Balance Transfer: ...') gives one item per bullet, under the row's label.
    Under the tables: a paragraph starts at a bold lead-in ending in ':' or '.' ('Note:', 'Protections.'); a line all
    in bold is a heading for the paragraphs after it."""
    doc = pymupdf.open(pdf)
    out = []
    form_codes = []
    state = {"part": "", "columns": None, "group": ""}

    def add(part, heading, col, text, pno):
        text = clean(text)
        if not text:
            return
        if out and out[-1][:3] == [part, heading, col]:
            out[-1][3] += " " + text
        else:
            out.append([part, heading, col, text, pno])

    for pi in range(len(doc)):
        page, pno = doc[pi], pi + 1
        w = page.rect.width
        boxes = black_boxes(page)
        bars = [b for b in boxes if b.width > w * 0.6]
        rows = grid(page)
        events = [(b.y0, 0, ("bar", b)) for b in bars] + [(r[0], 1, ("row", r)) for r in rows]
        in_rows = lambda x, y: any(r[0] <= y <= r[1] and r[2][0][0] <= x <= r[2][-1][1] for r in rows)
        in_bar = lambda x, y: any(b.x0 <= x <= b.x1 and b.y0 <= y <= b.y1 for b in bars)
        free = []
        for b in page.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                spans = [(s["text"], is_bold(s) and bool(s["text"].strip())) for s in l["spans"]]
                t = line_text(spans).strip()
                x0, y0, x1, y1 = l["bbox"]
                # the table's form code and version ('089 v28', '408S v27', '520/521 v31'): kept as an item
                if re.fullmatch(r"\d{3}[A-Z]?(/\d{3}[A-Z]?)* v\d+", t):
                    form_codes.append((t, pno))
                    continue
                if not t or FOOTER.match(t) or margin_mark(page, x0, t):
                    continue
                if in_rows((x0 + x1) / 2, (y0 + y1) / 2) or in_bar((x0 + x1) / 2, (y0 + y1) / 2):
                    continue
                free.append((y0, x0, y1, spans))
        # free lines that sit above the first table on the page and above every bar are the document title
        events += [(f[0], 2, ("line", f)) for f in free]
        for _, _, (kind, obj) in sorted(events, key=lambda e: (e[0], e[1])):
            if kind == "bar":
                txt = clean(page.get_textbox(obj))
                state.update(part=txt, columns=None, group="")
                continue
            if kind == "row":
                y0, y1, cells = obj
                cl = cell_lines(page, y0, y1, cells)
                texts = [clean(" ".join(line_text(l) for l in c)) for c in cl]
                first = cells[0]
                dark = any(b.x0 - 1 <= (first[0] + first[1]) / 2 <= b.x1 + 1 and b.y0 - 1 <= (y0 + y1) / 2 <= b.y1 + 1
                           for b in boxes if b not in bars)
                if dark:  # header row
                    state.update(part=texts[0], columns=texts, group="")
                    continue
                if len(cells) == 1:
                    add(state["part"], "(line across the table)", "", texts[0], pno)
                    continue
                label = heading_name(texts[0]) if texts[0] else (out[-1][1].split(" > ")[0] if out else "(continued)")
                cols = state["columns"] if state["columns"] and len(state["columns"]) == len(cells) else [""] * len(cells)
                for k in range(1, len(cells)):
                    leads = [bullet_lead(l) for l in cl[k]]
                    if len(cells) == 2 and any(leads):
                        h = None
                        for l, ld in zip(cl[k], leads):
                            if ld:
                                h = label + " > " + heading_name(ld[0])
                                add(state["part"], h, cols[k], ld[1], pno)
                            else:
                                add(state["part"], h or label, cols[k], line_text(l), pno)
                    else:
                        add(state["part"], label, cols[k], texts[k], pno)
                continue
            # a free line
            y0, x0, y1, spans = obj
            t = clean(line_text(spans))
            whole_bold = all(b for txt, b in spans if txt.strip())
            bold_prefix = ""
            for txt, b in spans:
                if b:
                    bold_prefix += txt
                else:
                    break
            lead = bold_prefix.strip()
            if not out or (out[-1][0] == "(document title)" and len(out) == 1):
                # before any table: the document's title ('Fact Sheet' / 'Pricing Information Table')
                add("(document title)", "(document title)", "", t, pno)
                continue
            if whole_bold and len(t) < 120 and not re.search(r"[.:]$", t):
                state["group"] = heading_name(t)
                state["part"] = "Under the tables"
                state["heading"] = state["group"]
                continue
            if lead and re.search(r"[.:]$", lead) and len(lead) < 60 and not whole_bold:
                state["part"] = "Under the tables"
                h = heading_name(lead.rstrip(".:"))
                state["heading"] = (state["group"] + " > " + h) if state["group"] else h
                add(state["part"], state["heading"], "", t[len(clean(bold_prefix)):].strip() if t.startswith(clean(bold_prefix)) else t, pno)
                continue
            if state["part"] != "Under the tables" and (rows or bars) and y0 > max([r[1] for r in rows] + [0]):
                state["part"], state["heading"] = "Under the tables", "(text)"
            if state["part"] == "Under the tables":
                # a paragraph after a gap starts a new item when it has no lead-in
                prev = state.get("prev_y1")
                if prev is not None and y0 - prev > 6 and state.get("heading") and not state["heading"].startswith("("):
                    if not state["group"]:
                        state["heading"] = "(text)"
                add(state["part"], state.get("heading") or "(text)", "", t, pno)
            else:
                # above the tables: the document's title ('Fact Sheet' / 'Pricing Information Table')
                add("(document title)", "(document title)", "", t, pno)
            state["prev_y1"] = y1
            continue
    for t, pno in form_codes:
        add("(form code)", "(form code)", "", t, pno)
    return out


def main_pricing():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quarter", default="2026_Q2")
    ap.add_argument("--issuer", default="CITIBANK_N.A.")
    ap.add_argument("--match", default="Pricing_and_Information_Table", help="file names to read")
    ap.add_argument("--only")
    a = ap.parse_args(sys.argv[2:])
    with open(os.path.join(ROOT, "manifest.csv"), newline="") as f:
        files = sorted(r["file"] for r in csv.DictReader(f) if r["issuer"] == a.issuer and r["quarter"] == a.quarter
                       and a.match in r["file"] and (not a.only or r["file"] == a.only))
    rows = []
    for fname in files:
        for p, h, c, t, pg in read_pricing_table(os.path.join(ROOT, a.issuer, a.quarter, fname)):
            rows.append(dict(file=fname, page=pg, part=p, heading=h, column=c, text=t))
    out = os.path.join(ROOT, "pricing_text_%s_%s.csv" % (a.issuer, a.quarter))
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL)
        w.writeheader(); w.writerows(rows)
    print("%d items from %d files -> %s" % (len(rows), len(files), os.path.relpath(out)))


if __name__ == "__main__":
    # 'tables' as the first argument: pages 1-2 instead of page 3 on
    # 'tables': pages 1-2 of a combined agreement; 'pricing': a separate pricing table (Citi); else page 3 on
    {"tables": main_tables, "pricing": main_pricing}.get(sys.argv[1] if len(sys.argv) > 1 else "", main)()
