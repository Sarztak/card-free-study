#!/usr/bin/env python3
"""Parse the rates and fees table (pages 1-2) of fetched CFPB card agreements.

Reads the .txt files written by ref/cfpb_fetch.py (pdftotext -layout) and pulls each setting with the exact
sentence it came from and its page. A setting the table doesn't state is written as value "not stated".

Usage:
  python3 -I ref/cfpb_table.py                 # every agreement in data/cfpb/manifest.csv
  python3 -I ref/cfpb_table.py --issuer JPMORGAN_CHASE_BANK_NATIONAL_ASSOCIATION --quarter 2026_Q2

Output:
  data/cfpb/table_long.csv   one row per agreement and setting: value, quote, page
  data/cfpb/table_wide.csv   one row per agreement, one column per setting (values only)
"""
import argparse, csv, os, re, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")
NS = "not stated"
MONEY = r"\$(\d+(?:\.\d\d)?)"
PCT = r"(\d+(?:\.\d+)?)%"


def pages_of(path):
    """Pages as lists of whitespace-collapsed lines (pdftotext puts a form feed between pages)."""
    raw = open(path, encoding="utf-8", errors="replace").read().split("\f")
    return [[re.sub(r"\s+", " ", l).strip() for l in p.splitlines() if l.strip()] for p in raw]


class Doc:
    def __init__(self, path):
        self.pages = pages_of(path)
        # the table: pages up to and including the one with the minimum payment / prime rate notes (1-2 usually)
        self.flat = [(i + 1, l) for i, p in enumerate(self.pages[:3]) for l in p]
        self.text = "\n".join(l for _, l in self.flat)
        self.joined = self.text.replace("\n", " ")  # same offsets; for sentences that wrap across lines

    def find(self, pattern, flags=re.I):
        """First match in the table: (match, quote, page). The quote is the line(s) the match spans.
        Patterns that name a line break (\\n) run on the lines; the rest run with line breaks read as spaces."""
        m = re.search(pattern, self.text if "\\n" in pattern else self.joined, flags)
        if not m:
            return None, None, None
        # map character offset back to lines
        start, end, pos = m.start(), m.end(), 0
        lines, page = [], None
        for pg, l in self.flat:
            a, b = pos, pos + len(l)
            if b >= start and a <= end:
                lines.append(l)
                page = page or pg
            pos = b + 1
        return m, " / ".join(lines), page


def row_label(doc, label, nxt):
    """The table cell after a row label, up to the next row label (labels sit at the start of a line)."""
    return doc.find(r"(?:^|\n)%s\s*(.*?)(?=\n(?:%s))" % (label, nxt), re.I | re.S)


def parse(doc):
    out = {}

    def put(key, value, quote=None, page=None):
        out[key] = (value if value not in (None, "") else NS, quote or "", page or "")

    # --- APRs ---
    m, q, p = doc.find(r"Purchase Annual (?:Percentage Rate \(APR\) )?(.*?%[^.]*?)\.\s")
    if m:
        r = re.findall(PCT, m.group(1))
        put("purchase_apr_low", r[0] if r else None, q, p)
        put("purchase_apr_high", r[-1] if r else None, q, p)
        put("purchase_apr_variable", "yes" if re.search(r"vary with the market", q, re.I) else "no", q, p)
    m, q, p = doc.find(r"My Chase Loan\S* APR\s*(.*?%[^.]*?)\.\s")
    if m:
        r = re.findall(PCT, m.group(1))
        put("my_chase_loan_apr_low", r[0] if r else None, q, p)
        put("my_chase_loan_apr_high", r[-1] if r else None, q, p)
    m, q, p = doc.find(r"Balance Transfer APR\s*(.*?)(?:\.\s|\n)")
    if m:
        r = re.findall(PCT, m.group(1))
        put("transfer_apr_low", r[0] if r else None, q, p)
        put("transfer_apr_high", r[-1] if r else None, q, p)
    m, q, p = doc.find(r"Cash Advance APR\s*(.*?)(?:\.\s|\n)")
    if m:
        r = re.findall(PCT, m.group(1))
        put("cash_apr", r[0] if r else None, q, p)
    m, q, p = doc.find(r"Penalty APR and When It\s*(.*?)(?:\.\s|\n)")
    if m:
        r = re.findall(PCT, m.group(1))
        put("penalty_apr_max", r[-1] if r else None, q, p)
    if "penalty_apr_max" not in out and not re.search(r"Penalty APR and When It", doc.joined):
        for k in ("penalty_apr_max", "penalty_margin_max"):
            put(k, "none", "(no Penalty APR row in the rates and fees table)", 1)
        put("penalty_triggers", "none", "(no Penalty APR row in the rates and fees table)", 1)
        put("penalty_duration", "none", "(no Penalty APR row in the rates and fees table)", 1)
    triggers = []
    m, q, p = doc.find(r"We may apply the Penalty APR to your account if you:(.*?)How Long", re.I | re.S)
    if m:
        t = m.group(1)
        if re.search(r"fail to make a Minimum Payment", t, re.I): triggers.append("minimum not paid by due date and time")
        if re.search(r"returned unpaid", t, re.I): triggers.append("payment returned unpaid")
        put("penalty_triggers", "; ".join(triggers), re.sub(r"\s+", " ", t).strip(), p)
    m, q, p = doc.find(r"How Long Will the Penalty APR Apply\?:?\s*([^.]*\.(?:[^.]*indefinitely\.)?)")
    if m:
        put("penalty_duration", "indefinitely" if "indefinitely" in m.group(1) else m.group(1).strip(), q, p)
    m, q, p = doc.find(r"Introductory APRs?[^\n]*")
    put("intro_apr_note", m.group(0) if m else None, q, p)

    # --- margins, prime, daily periodic rates (gives the day basis) ---
    m, q, p = doc.find(r"based on the " + PCT + r" Prime Rate as of ([A-Z][a-z]+ \d+, \d{4})")
    if m:
        put("prime_rate", m.group(1), q, p)
        put("prime_rate_date", m.group(2), q, p)
    m, q, p = doc.find(r"We add " + PCT + r"(?: to " + PCT + r")? to the Prime Rate to determine the Purchase")
    if m:
        put("purchase_margin_low", m.group(1), q, p)
        put("purchase_margin_high", m.group(2) or m.group(1), q, p)
    m, q, p = doc.find(r"We add " + PCT + r" to the Prime Rate to determine the Cash Advance APR")
    if m: put("cash_margin", m.group(1), q, p)
    m, q, p = doc.find(r"We add up to " + PCT + r" to the Prime Rate to determine the Penalty APR")
    if m: put("penalty_margin_max", m.group(1), q, p)
    m, q, p = doc.find(r"Maximum APR " + PCT + r" \(daily periodic rate " + PCT + r"\)")
    if m:
        put("max_apr", m.group(1), q, p)
        put("max_apr_daily_rate", m.group(2), q, p)

    # --- interest ---
    m, q, p = doc.find(r"Your due date will be (?:a minimum of|at least) (\d+) days after the close of each billing cycle")
    put("due_days_after_close_min", m.group(1) if m else None, q, p)
    m, q, p = doc.find(r"We will not charge you interest on (?:new )?purchases if you pay[^.]*\.", re.I | re.S)
    put("grace_rule", re.sub(r"\s+", " ", m.group(0)) if m else None, q, p)
    m, q, p = doc.find(r"We will begin charging interest on ([^.]*?) on the transaction date")
    put("no_grace_on", m.group(1) if m else None, q, p)
    m, q, p = doc.find(r"Minimum Interest Charge\s*(None|.*?" + MONEY + r"[^\n]*)")
    if m: put("minimum_interest_charge", "0" if m.group(1).lower().startswith("none") else m.group(2), q, p)
    m, q, p = doc.find(r"We use the ([a-z ]+method[^.]*)\.")
    put("balance_method", m.group(1) if m else None, q, p)

    # --- fees ---
    m, q, p = doc.find(r"Annual (?:Membership )?Fee\s*([^\n]*)")
    if m:
        v = m.group(1)
        amts = re.findall(MONEY, v.split(";")[0])
        put("annual_fee", "0" if re.match(r"None\s*$", v) else ("0 to " + amts[-1] if v.lower().startswith("none to") and amts else (amts[0] if amts else v)), q, p)
    m, q, p = doc.find(r"each authorized user:\s*([^.\n]*)")
    put("annual_fee_authorized_user", m.group(1).strip() if m else None, q, p)
    m, q, p = doc.find(r"\n\s*Return Check\s*(?:Up to )?(?:" + MONEY + r"|(None))")
    put("return_check_fee", (m.group(1) or "0") if m else None, q, p)
    for key, label in (("transfer_fee", "Balance Transfers"), ("cash_fee", "Cash Advances")):
        m, q, p = doc.find(r"\n\s*" + label + r"\s*(Either " + MONEY + r" or " + PCT + r"[^\n]*|None[^\n]*)")
        if m:
            put(key + "_flat", m.group(2) or "0", q, p)
            put(key + "_percent", m.group(3) or "0", q, p)
            continue
        # older wording: "3% to 5% of the amount of each transfer (minimum fee $5)"
        m, q, p = doc.find(r"\n\s*" + label + r"\s*" + PCT + r"(?: to " + PCT + r")? of the amount[^\n]*?\(minimum fee " + MONEY + r"\)")
        if m:
            put(key + "_flat", m.group(3), q, p)
            put(key + "_percent", m.group(1) + (" to " + m.group(2) if m.group(2) else ""), q, p)
    m, q, p = doc.find(r"\n\s*Foreign Transactions\s*([^\n]*)")
    if m:
        r = re.findall(PCT, m.group(1))
        put("foreign_fee_percent", "0" if m.group(1).startswith("None") and not r else ("0 to " + r[-1] if m.group(1).startswith("None to") else r[-1] if r else m.group(1)), q, p)
    for key, label in (("late_fee_max", "Late Payment"), ("return_payment_fee_max", "Return Payment")):
        m, q, p = doc.find(r"\n\s*" + label + r"\s*(?:Up to )?(?:" + MONEY + r"|(None))")
        put(key, (m.group(1) or "0") if m else None, q, p)
    m, q, p = doc.find(r"\n\s*Over-the-Credit-Limit\s*(?:Up to )?(?:" + MONEY + r"|(None))")
    put("over_limit_fee", ((m.group(1) or "0") if m else "no row in table"), q, p)
    m, q, p = doc.find(r"A single violation of each type will not exceed " + MONEY)
    put("late_fee_first", m.group(1) if m else None, q, p)
    m, q, p = doc.find(r"if another violation of the same type occurs within (\w+) (?:monthly )?billing periods")
    put("repeat_fee_window_periods", {"six": "6"}.get(m.group(1).lower(), m.group(1)) if m else None, q, p)
    m, q, p = doc.find(r"(?:Late Payment and Return Payment fees|fees?) will not exceed the related minimum payment")
    put("fee_capped_at_minimum", "yes" if m else None, q, p)
    m, q, p = doc.find(r"Chase Pay Over Time\S*\s*Fee?\s*Monthly fee of up to " + PCT)
    if not m:
        m, q, p = doc.find(r"Monthly fee of up to " + PCT)
    put("pay_over_time_fee_max_percent", m.group(1) if m else None, q, p)

    if out.get("late_fee_max", (NS,))[0] == "0" and out.get("return_payment_fee_max", (NS,))[0] == "0":
        for k in ("late_fee_first", "repeat_fee_window_periods", "fee_capped_at_minimum"):
            if out.get(k, (NS,))[0] == NS:
                put(k, "no late or return fee", out["late_fee_max"][1], out["late_fee_max"][2])

    # --- minimum payment ---
    m, q, p = doc.find(r"Minimum Payment: We will calculate the minimum payment as:(.*?)(?:\nPrime Rate:|\n[a-d] We add)", re.I | re.S)
    if m:
        t = re.sub(r"\s+", " ", m.group(1)).strip()
        put("minimum_formula", t, t, p)

    # --- promotional programs printed with the table (store/co-brand cards) ---
    progs = [(pg, l) for pg, l in doc.flat if re.search(r"\d+% APR on .* for \d+ months", l)]
    if progs:
        terms = sorted({int(x) for _, l in progs for x in re.findall(r"for (\d+) months", l)})
        equal = any("divided equally" in l for _, l in progs)
        put("promo_programs", "0%% for %s months%s" % ("/".join(map(str, terms)), "; equal-pay versions" if equal else ""),
            " / ".join(l for _, l in progs[:2]), progs[0][0])
    else:
        put("promo_programs", None)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--issuer")
    ap.add_argument("--quarter")
    a = ap.parse_args()
    with open(os.path.join(ROOT, "manifest.csv"), newline="") as f:
        man = [r for r in csv.DictReader(f)
               if (not a.issuer or r["issuer"] == a.issuer) and (not a.quarter or r["quarter"] == a.quarter)]
    # product name by COL code: newer filings carry only the code, older ones (Chase Bank USA) name the product
    with open(os.path.join(ROOT, "manifest.csv"), newline="") as f:
        names = {}
        for r in csv.DictReader(f):
            if r.get("product_hint"):
                names.setdefault((r["col_code"]), r["product_hint"])
    long_rows, wide_rows, keys = [], [], []
    for r in man:
        path = os.path.join(ROOT, r["issuer"], r["quarter"], r["file"][:-4] + ".txt")
        if not os.path.exists(path):
            print("missing text: %s (run ref/cfpb_fetch.py)" % path, file=sys.stderr)
            continue
        doc = Doc(path)
        got = parse(doc)
        ident = {k: r[k] for k in ("issuer", "quarter", "file", "col_code")}
        ident["product"] = r.get("product_hint") or names.get(r["col_code"], "")
        # Spanish versions: the English patterns can't read them
        ident["language"] = "es" if re.search(r"\b(TASA|CARGOS|Tarjeta)\b", doc.joined) else "en"
        for k, (v, q, p) in got.items():
            if k not in keys:
                keys.append(k)
            long_rows.append(dict(ident, setting=k, value=v, quote=q, page=p))
        wide_rows.append(dict(ident, **{k: v for k, (v, _, _) in got.items()}))
    idf = ["issuer", "quarter", "file", "col_code", "product", "language"]
    with open(os.path.join(ROOT, "table_long.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=idf + ["setting", "value", "quote", "page"])
        w.writeheader(); w.writerows(long_rows)
    with open(os.path.join(ROOT, "table_wide.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=idf + keys, restval=NS)
        w.writeheader(); w.writerows(wide_rows)
    # coverage report: how many agreements each setting was found in
    n = len(wide_rows)
    print("%d agreements" % n)
    for k in keys:
        found = sum(1 for w_ in wide_rows if w_.get(k, NS) != NS)
        print("  %-32s %3d/%d" % (k, found, n))


if __name__ == "__main__":
    main()
