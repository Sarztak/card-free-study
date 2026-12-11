#!/usr/bin/env python3
"""Outputs for separate pricing tables (Citi's "Fact Sheet / Pricing Information Table"), from
data/cfpb/pricing_text_<issuer>_<quarter>.csv (ref/cfpb_sections.py pricing).

  data/cfpb/<name>_pricing.csv          a row per product, the same columns for every product, text as printed
                                        ("none: not in this agreement" where a product doesn't print an item)
  data/cfpb/<name>_pricing_quotes.csv   a row per product and item: value (the printed text), page
  data/cfpb/<name>/<Product>.md         one file per card, standing alone: its pricing table, then its Cardmember
                                        Agreement (data/cfpb/citi_agreement_text_<quarter>.csv, ref/cfpb_citi_agreement.py),
                                        each in the order printed under its own headings, the page after each passage

Usage:
  python3 -I ref/cfpb_pricing_out.py --issuer CITIBANK_N.A. --quarter 2026_Q2 --name citi_2026Q2
"""
import argparse, csv, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfpb_markdown import text_key, REVIEWED_TEXT  # passages left out by their reviewed text, as for Chase

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")
NONE = "none: not in this agreement"
# Left out of the Markdown: only passages whose exact words were reviewed and recorded in
# data/cfpb/rules/dropped_passages.csv (as for Chase); never by heading. The full text stays in the CSV files.
def left_out(text):
    return text_key(text) in REVIEWED_TEXT


def tidy(t):
    """Extraction marks only: repeated empty bullets ("• •") read as one; a footnote letter stuck to the end of a
    sentence ("Rate.a") set apart as "(a)"."""
    t = re.sub(r"•(\s*•)+", "•", t)
    return re.sub(r"\.([a-e])(?=\s|$)", r". (\1)", t)


def product_of(fname):
    return re.sub(r"_Pricing_and_Information_Table.*$", "", fname).replace("_", " ")


def filing_of(fname):
    m = re.search(r"-(\d+)(?:_\w+)?\.pdf$", fname)
    return m.group(1) if m else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--issuer", default="CITIBANK_N.A.")
    ap.add_argument("--quarter", default="2026_Q2")
    ap.add_argument("--name", default="citi_2026Q2")
    a = ap.parse_args()
    with open(os.path.join(ROOT, "pricing_text_%s_%s.csv" % (a.issuer, a.quarter)), newline="") as f:
        rows = list(csv.DictReader(f))
    with open(os.path.join(ROOT, "manifest.csv"), newline="") as f:
        man = {r["file"]: r for r in csv.DictReader(f) if r["issuer"] == a.issuer and r["quarter"] == a.quarter}

    # columns: (part, heading, column) compared without case ('When It Applies' / 'When it Applies'), labelled with
    # the wording most products print, in the order printed (median place across the products)
    key = lambda r: (r["part"].lower(), r["heading"].lower(), r["column"].lower())
    labels, pos, seq = {}, {}, {}
    for r in rows:
        if r["part"] in ("(document title)", "(form code)"):
            continue
        labels.setdefault(key(r), []).append((r["part"], r["heading"], r["column"]))
        s = seq.setdefault(r["file"], [])
        if key(r) not in s:
            s.append(key(r))
    for f, s in seq.items():
        for i, k in enumerate(s):
            pos.setdefault(k, []).append(i / max(1, len(s) - 1))
    cols = sorted(labels, key=lambda k: sorted(pos[k])[len(pos[k]) // 2])
    label = {}
    for k, ls in labels.items():
        part, head, col = max(set(ls), key=ls.count)
        label[k] = " > ".join(x for x in (part, head, col) if x)

    files = sorted({r["file"] for r in rows}, key=product_of)
    vals = {}
    for r in rows:
        v = vals.setdefault((r["file"], key(r)), {"text": [], "pages": [], "printed": (r["part"], r["heading"], r["column"])})
        v["text"].append(r["text"]); v["pages"].append(r["page"])
    meta = {f: {"title": " ".join(r["text"] for r in rows if r["file"] == f and r["part"] == "(document title)"),
                "form": " ".join(r["text"] for r in rows if r["file"] == f and r["part"] == "(form code)")} for f in files}

    wide, quotes = [], []
    for f in files:
        row = {"Product": product_of(f), "Filing number": filing_of(f), "File": f,
               "Document title": meta[f]["title"], "Form code": meta[f]["form"]}
        for k in cols:
            v = vals.get((f, k))
            text = " ".join(v["text"]) if v else NONE
            # an item printed in another case than the column's label keeps its printed wording in the quotes file
            row[label[k]] = text
            quotes.append({"Product": row["Product"], "Filing number": row["Filing number"],
                           "Item": label[k], "Printed label": " > ".join(x for x in v["printed"] if x) if v else "",
                           "Value": text, "Page": ",".join(sorted(set(v["pages"]))) if v else ""})
        wide.append(row)
    head = ["Product", "Filing number", "File", "Document title", "Form code"] + [label[k] for k in cols]
    with open(os.path.join(ROOT, a.name + "_pricing.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=head, quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(wide)
    with open(os.path.join(ROOT, a.name + "_pricing_quotes.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(quotes[0]), quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(quotes)

    # Markdown: one file per card, standing alone: its pricing table, then its Cardmember Agreement, each in the
    # order printed, under its own headings, the page after each passage
    ag_rows = []
    ag_csv = os.path.join(ROOT, "citi_agreement_text_%s.csv" % a.quarter)
    if os.path.exists(ag_csv):
        with open(ag_csv, newline="") as fh:
            ag_rows = list(csv.DictReader(fh))
    out = os.path.join(ROOT, a.name)
    os.makedirs(out, exist_ok=True)
    for old in os.listdir(out):
        if old.endswith("_Pricing.md"):
            os.remove(os.path.join(out, old))  # replaced by one file per card
    agreements = {re.sub(r"_Cardmember_Agreement.*$", "", r): r for r in man if "_Cardmember_Agreement" in r and "_1_068" not in r}
    for f in files:
        prod = product_of(f)
        ag = agreements.get(re.sub(r"_Pricing_and_Information_Table.*$", "", f), "")
        mine = [r for r in rows if r["file"] == f and r["part"] not in ("(document title)", "(form code)")]
        agr = [r for r in ag_rows if r["file"] == ag]
        n_left = sum(left_out(r["text"]) for r in mine + agr)
        mine = [r for r in mine if not left_out(r["text"])]
        agr = [r for r in agr if not left_out(r["text"])]
        m, mg = man.get(f, {}), man.get(ag, {})
        ag_title = " / ".join(r["text"] for r in ag_rows if r["file"] == ag and r["section"] == "(title)")
        ag_form = " ".join(r["text"] for r in ag_rows if r["file"] == ag and r["section"] == "(form code)")
        lines = ["# %s" % prod, "",
                 "| | Pricing and Information Table | Cardmember Agreement |", "|---|---|---|",
                 "| Issuer | %s | %s |" % ((a.issuer.replace("_", " "),) * 2),
                 "| Filed in | %s | %s |" % ((a.quarter.replace("_", " "),) * 2),
                 "| File | %s | %s |" % (f, ag or "not found"),
                 "| Source | %s | %s |" % (m.get("source_url", ""), mg.get("source_url", "")),
                 "| Pages | %s | %s |" % (m.get("pages", ""), mg.get("pages", "")),
                 "| Title as printed | %s | %s |" % (meta[f]["title"], ag_title),
                 "| Form code | %s | %s |" % (meta[f]["form"], ag_form), "",
                 "The text of both documents word for word, under their own headings, in the order printed, with the page "
                 "after each passage.", "",
                 ("Left out here: %d passages, each read: not part of planning, or nothing to set (each listed with its reason in "
                  "data/cfpb/rules/dropped_passages.csv; the full text is in the CSV files)." % n_left) if n_left else
                 "Left out here: nothing. No passage of this card has been reviewed for leaving out yet.", "",
                 "## Pricing and Information Table", ""]
        # groups in the order they first appear; a 3-column table as a table
        parts = []
        for r in mine:
            if r["part"] not in parts:
                parts.append(r["part"])
        for part in parts:
            items = [r for r in mine if r["part"] == part]
            lines += ["### " + part, ""]
            if any(r["column"] for r in items):
                colnames = []
                for r in items:
                    if r["column"] and r["column"] not in colnames:
                        colnames.append(r["column"])
                lines += ["| | " + " | ".join(colnames) + " |", "|---|" + "---|" * len(colnames)]
                heads, pages = [], set()
                for r in items:
                    if r["column"] and r["heading"] not in heads:
                        heads.append(r["heading"])
                for h in heads:
                    cells = [next((tidy(r["text"]) for r in items if r["heading"] == h and r["column"] == c), "")
                             for c in colnames]
                    pages |= {r["page"] for r in items if r["heading"] == h}
                    lines.append("| **%s** | %s |" % (h, " | ".join(c.replace("|", "\\|") for c in cells)))
                lines += ["", "(page %s)" % ", ".join(sorted(pages)), ""]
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
                name = bits[-1]
                if name.startswith("("):
                    lines += ["%s (page %s)" % (tidy(r["text"]), r["page"]), ""]
                elif len(bits) > 1:
                    lines += ["- **%s:** %s (page %s)" % (name, tidy(r["text"]), r["page"]), ""]
                else:
                    lines += ["**%s:** %s (page %s)" % (name, tidy(r["text"]), r["page"]), ""]
        # the Cardmember Agreement
        lines += ["## Cardmember Agreement", ""]
        cur = [None, None, None]
        for r in agr:
            if r["section"] in ("(title)", "(form code)"):
                continue
            sec, hd, sub = r["section"], r["heading"], r["subheading"]
            page = " (page %s)" % r["page"]
            if sec != cur[0]:
                lines += ["### " + sec, ""]; cur = [sec, None, None]
            if hd != cur[1]:
                if hd and not hd.startswith("(") and not hd.startswith("Fees table: "):
                    lines += ["#### " + hd, ""]
                cur[1], cur[2] = hd, None
            if sub != cur[2]:
                if sub:
                    lines += ["**%s**" % sub, ""]
                cur[2] = sub
            if hd.startswith("Fees table: "):
                fee = hd[len("Fees table: "):]
                lines += ["- **%s**, %s: %s%s" % (fee, r["part"], tidy(r["text"]), page), ""]
            else:
                lines += [tidy(r["text"]) + page, ""]
        fname = re.sub(r"[^A-Za-z0-9]+", "_", prod).strip("_") + ".md"
        with open(os.path.join(out, fname), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
    print("%d products x %d columns -> data/cfpb/%s_pricing.csv (+ _quotes.csv); %d Markdown files in data/cfpb/%s/"
          % (len(wide), len(head), a.name, len(files), a.name))


if __name__ == "__main__":
    main()
