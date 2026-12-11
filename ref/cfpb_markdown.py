#!/usr/bin/env python3
"""One Markdown file per agreement, from the combined table (ref/cfpb_combine.py).

Usage:
  python3 -I ref/cfpb_markdown.py --name chase_2026Q2

Reads data/cfpb/<name>_quotes.csv and manifest.csv; writes data/cfpb/<name>/<CODE>_<Product>.md.
"""
import argparse, csv, hashlib, os, re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")

# Left out of the Markdown: passages reviewed one by one and found unable to set or change how balances, interest, fees,
# the minimum, payments, dates or rates work (rights, procedures, disputes, legal terms, how to use the card), or about
# what happens after delinquency (not modelled). They are matched by their text, not by their heading: a passage is left
# out only if its exact words (spaces aside) were reviewed. A new or changed passage is kept and marked for review.
# Each reviewed passage and its reason: data/cfpb/rules/dropped_passages.csv. The full text stays in <name>_quotes.csv.
REVIEWED = os.path.join(ROOT, "rules", "dropped_passages.csv")


def text_key(t):
    return hashlib.sha256(re.sub(r"\s+", " ", t).strip().encode()).hexdigest()[:16]


def load_reviewed():
    with open(REVIEWED, newline="") as f:
        rows = list(csv.DictReader(f))
    return {r["text_sha"] for r in rows}, {r["item"] for r in rows}


REVIEWED_TEXT, REVIEWED_ITEMS = load_reviewed()
UNREVIEWED = "(Not reviewed yet: this text differs from the reviewed one under the same heading.) "


NONE = "none: not in this agreement"
# The box or note each number is read from (pages 1-2), shown instead of the matched lines
FROM = [("Purchase APR margin", "Footnote (a)"), ("Cash advance APR margin", "Footnote (b)"), ("Penalty APR margin", "Footnote (c)"),
        ("Maximum APR", "Footnotes"), ("Purchase APR", "Purchase Annual Percentage Rate (APR)"), ("My Chase Loan APR", "My Chase Loan APR"),
        ("Balance transfer APR", "Balance Transfer APR"), ("Cash advance APR", "Cash Advance APR"),
        ("Penalty APR", "Penalty APR and When It Applies"), ("Due date", "Paying Interest"), ("Minimum interest", "Minimum Interest Charge"),
        ("Annual membership", "Annual Membership Fee"), ("Chase Pay Over Time", "Chase Pay Over Time Fee"),
        ("Balance transfer fee", "Balance Transfers"), ("Cash advance fee", "Cash Advances"), ("Foreign transaction", "Foreign Transactions"),
        ("Late payment", "Late Payment"), ("Return payment", "Return Payment"), ("Return check", "Return Check"),
        ("Over-the-credit-limit", "Over-the-Credit-Limit"), ("Penalty fee", "Penalty Fees (note)"), ("Higher fee", "Penalty Fees (note)"),
        ("Prime Rate", "Prime Rate (note)")]


def source_of(item):
    return next((b for k, b in FROM if item.startswith(k)), "")


def tidy(t):
    """Extraction marks only: repeated empty bullets ("• •") read as one; a footnote letter stuck to the end of a
    sentence ("Prime Rate.a") set apart as "(a)"."""
    t = re.sub(r"•(\s*•)+", "•", t)
    return re.sub(r"\.([a-e])(?=\s|$)", r". (\1)", t)


def dropped(r):
    return text_key(r["Value"]) in REVIEWED_TEXT


def unreviewed(r):
    return r["Item"] in REVIEWED_ITEMS and not dropped(r) and not r["Value"].startswith(NONE)


def cell(t):
    # inside a Markdown table: a list reads "a; b" (no CSV here), a literal | is escaped, no line breaks
    return re.sub(r"\s+", " ", t.replace(" | ", "; ").replace("|", "\\|")).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="chase_2026Q2")
    a = ap.parse_args()
    with open(os.path.join(ROOT, a.name + "_quotes.csv"), newline="") as f:
        rows = list(csv.DictReader(f))
    with open(os.path.join(ROOT, "manifest.csv"), newline="") as f:
        man = {(r["col_code"], r["quarter"], r["issuer"]): r for r in csv.DictReader(f)}
    with open(os.path.join(ROOT, a.name + ".csv"), newline="") as f:
        wide = list(csv.DictReader(f))
        files = {r["Code"]: r["File"] for r in wide}
        feet = {r["Code"]: r.get("Printed at the foot of the pages", "") for r in wide}
    quarter = re.search(r"(\d{4})Q(\d)", a.name)
    quarter = "%s_Q%s" % quarter.groups() if quarter else ""
    out = os.path.join(ROOT, a.name)
    os.makedirs(out, exist_ok=True)
    by_code = {}
    for r in rows:
        by_code.setdefault(r["Code"], []).append(r)
    for code, items in by_code.items():
        n_left = sum(dropped(r) for r in items)
        items = [r for r in items if not dropped(r)]
        left_out = ("Left out here: %d passages reviewed as unable to set or change how balances, interest, fees, the "
                    "minimum, payments, dates or rates work, matched by their exact text; each is listed with its reason in "
                    "data/cfpb/rules/dropped_passages.csv, and the full text is in the quotes table." % n_left)
        product = items[0]["Product"]
        m = next((v for (c, q, _), v in man.items() if c == code and q == quarter and v["file"] == files[code]), None)
        lines = ["# %s (%s)" % (product, code), ""]
        lines += ["| | |", "|---|---|",
                  "| Issuer | %s |" % (m["issuer"].replace("_", " ") if m else ""),
                  "| Filed in | %s |" % quarter.replace("_", " "),
                  "| File | %s |" % files[code],
                  "| Source | %s |" % (m["source_url"] if m else ""),
                  "| Pages | %s |" % (m["pages"] if m else ""),
                  "| Printed at the foot of the pages | %s |" % feet.get(code, ""), ""]
        lines += ["Pages 1-2 and page 3 on: the agreement's text word for word, under its own headings; "
                  "then numbers a script read from pages 1-2. "
                  "", left_out, ""]
        lines += ["## Rates and fees table (pages 1-2)", "",
                  "Every box of the table and every note and footnote under it, word for word.", ""]
        # an item only another agreement prints (the combined table's columns are every agreement's items) is left out
        items = [r for r in items if not r["Value"].startswith(NONE)]
        # each group's items together, groups in the order they first appear
        table = [r for r in items if r["Part"].startswith("Rates")]
        firsts = {}
        for i, r in enumerate(table):
            firsts.setdefault(" > ".join(r["Item"].split(" > ")[:-1]), i)
        table.sort(key=lambda r: firsts[" > ".join(r["Item"].split(" > ")[:-1])])
        cur = None
        for r in table:
            bits = r["Item"].split(" > ")
            where = " > ".join(bits[:-1])
            if where != cur:
                lines += ["### " + where.replace("Rates and Fees Table > ", ""), ""]; cur = where
            page = " (page %s)" % r["Page"] if r["Page"] else ""
            lines += ["**%s:** %s%s%s" % (bits[-1], UNREVIEWED if unreviewed(r) else "", tidy(r["Value"]), page), ""]
        lines += ["## Numbers read from pages 1-2", "",
                  "Read by a script from the printed text above; check each against the box or note it comes from.", "",
                  "| Item | Value | From | Page |", "|---|---|---|---|"]
        for r in items:
            if r["Part"].startswith("Numbers"):
                lines.append("| %s | %s | %s | %s |" % (cell(r["Item"]), cell(r["Value"]), cell(source_of(r["Item"])), r["Page"]))
        lines += ["", "## Agreement text (page 3 on)", "",
                  "Every section and heading the agreement prints, with its text word for word.", ""]
        cur_sec = cur_head = None
        for r in items:
            if not r["Part"].startswith("Agreement"):
                continue
            bits = r["Item"].split(" > ")
            sec, head, part = bits[0], (bits[1] if len(bits) > 1 else ""), (bits[2] if len(bits) > 2 else "")
            if sec != cur_sec:
                lines += ["### " + sec, ""]; cur_sec, cur_head = sec, None
            if head != cur_head:
                if head and head != "(section introduction)":
                    lines += ["**%s**" % head, ""]
                cur_head = head
            page = " (page %s)" % r["Page"] if r["Page"] else ""
            lines += [("*%s:* " % part if part else "") + (UNREVIEWED if unreviewed(r) else "") + tidy(r["Value"]) + page, ""]
        fname = "%s_%s.md" % (code, re.sub(r"[^A-Za-z0-9]+", "_", product).strip("_"))
        with open(os.path.join(out, fname), "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    print("%d files in data/cfpb/%s/" % (len(by_code), a.name))


if __name__ == "__main__":
    main()
