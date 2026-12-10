#!/usr/bin/env python3
"""Group fetched CFPB agreements by their rules text (the cardmember agreement after the rates and fees table).

Many cards of one issuer share the same rules text and differ only in the table. The rules text is read once per
version (data/cfpb/rules/<version>.json, written by reading the text), so this script finds the versions and which
agreement uses which.

Text: pdftotext in reading order (not -layout: the rules pages are in two columns), page by page from the first page
that isn't part of the table, with the COL code and page footers removed before comparing.

Usage:
  python3 -I ref/cfpb_rules_versions.py            # writes data/cfpb/rules/versions.csv and rules/text/<version>.txt
  python3 -I ref/cfpb_rules_versions.py --diff V1 V2   # show where two versions differ (by page)
"""
import argparse, csv, difflib, hashlib, os, re, subprocess, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")
OUT = os.path.join(ROOT, "rules")


def page_count(pdf):
    info = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout
    return int(re.search(r"^Pages:\s+(\d+)", info, re.M).group(1))


def rules_pages(pdf):
    """[(page number, text)] for the rules pages: from the first page after the table (the page holding
    'Minimum Payment: We will calculate' or the Military Lending Act note closes the table)."""
    n = page_count(pdf)
    pages = [(p, subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), pdf, "-"], capture_output=True, text=True).stdout)
             for p in range(1, n + 1)]
    start = 0
    for i, (_, t) in enumerate(pages[:4]):
        if re.search(r"MILITARY LENDING ACT NOTICE|Minimum Payment: We will calculate", t):
            start = i + 1
    return pages[start:]


def norm(t):
    t = re.sub(r"\b[A-Z]{3}\d{5}\b", "", t)          # COL code footer
    t = re.sub(r"(?m)^\s*\d{1,2}\s*$", "", t)          # page numbers
    return re.sub(r"\s+", " ", t).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--diff", nargs=2)
    a = ap.parse_args()
    os.makedirs(os.path.join(OUT, "text"), exist_ok=True)
    if a.diff:
        x, y = (open(os.path.join(OUT, "text", v + ".txt")).read().split("\n=== PAGE ") for v in a.diff)
        sx = [s for s in re.split(r"(?<=[.:;])\s+", " ".join(norm(p) for p in x))]
        sy = [s for s in re.split(r"(?<=[.:;])\s+", " ".join(norm(p) for p in y))]
        for line in difflib.unified_diff(sx, sy, a.diff[0], a.diff[1], n=0, lineterm=""):
            print(line)
        return
    with open(os.path.join(ROOT, "manifest.csv"), newline="") as f:
        man = list(csv.DictReader(f))
    rows, seen = [], {}
    for r in man:
        pdf = os.path.join(ROOT, r["issuer"], r["quarter"], r["file"])
        if not os.path.exists(pdf):
            print("missing %s" % pdf, file=sys.stderr)
            continue
        pages = rules_pages(pdf)
        v = hashlib.sha256(norm(" ".join(t for _, t in pages)).encode()).hexdigest()[:10]
        if v not in seen:
            seen[v] = 0
            with open(os.path.join(OUT, "text", v + ".txt"), "w") as f:
                f.write("".join("\n=== PAGE %d\n%s" % (p, t) for p, t in pages))
        seen[v] += 1
        rows.append(dict(issuer=r["issuer"], quarter=r["quarter"], file=r["file"], col_code=r["col_code"],
                         rules_version=v, first_rules_page=pages[0][0] if pages else ""))
    with open(os.path.join(OUT, "versions.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    print("%d agreements, %d rules versions" % (len(rows), len(seen)))
    for v, c in sorted(seen.items(), key=lambda x: -x[1]):
        users = [r["quarter"][-2:] + ":" + r["col_code"][-3:] + ("u" if "USA" in r["issuer"] else "") for r in rows if r["rules_version"] == v]
        print("  %s %2d  %s" % (v, c, " ".join(users)))


if __name__ == "__main__":
    main()
