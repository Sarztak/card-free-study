#!/usr/bin/env python3
"""Fetch one issuer's credit card agreements from the CFPB Credit Card Agreement Database.

Source: https://www.consumerfinance.gov/credit-cards/agreements/
  - latest quarter: per-issuer page lists direct PDF links
  - every quarter (2011 Q3 on): bulk zip per quarter in /credit-cards/agreements/archive/
    (~2 GB each). The server honours HTTP Range, so we read the zip's central
    directory remotely and pull only the issuer's entries.

Usage:
  python3 -I ref/cfpb_fetch.py                          # Chase, latest quarter (issuer page)
  python3 -I ref/cfpb_fetch.py --quarter 2025_Q4        # Chase, one archived quarter (bulk zip)
  python3 -I ref/cfpb_fetch.py --list-quarters
  python3 -I ref/cfpb_fetch.py --issuer-slug citibank-na --zip-match '^CITIBANK, N.A.$'
  python3 -I ref/cfpb_fetch.py --quarter 2026_Q2 --dry-run      # list what a bulk zip holds, download nothing

Output: data/cfpb/<ISSUER>/<quarter>/*.pdf and *.txt (pdftotext -layout),
plus data/cfpb/manifest.csv (one row per agreement file).
"""
import argparse, csv, hashlib, html as html_lib, os, re, struct, subprocess, sys, time, zlib

BASE = "https://www.consumerfinance.gov/credit-cards/agreements/"
BULK = "https://files.consumerfinance.gov/a/assets/bulk_agreements/{q}.zip"
UA = "Mozilla/5.0 (card-agreement research script)"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cfpb")
MANIFEST_FIELDS = ["issuer", "quarter", "file", "col_code", "product_hint", "source_url", "bytes", "sha256",
                   "pages", "text_chars", "needs_ocr", "fetched_at"]


def get(url, rng=None) -> bytes:
    # curl, not urllib: the CFPB CDN answers urllib with 403.
    cmd = ["curl", "-sSfL", "--retry", "3", "--max-time", "300", "-A", UA]
    if rng:
        cmd += ["-r", "%d-%d" % rng]
    return subprocess.run(cmd + [url], capture_output=True, check=True).stdout


def head_size(url) -> int:
    out = subprocess.run(["curl", "-sSfLI", "-A", UA, url], capture_output=True, text=True, check=True).stdout
    return int(re.findall(r"(?im)^content-length:\s*(\d+)", out)[-1])


def list_quarters():
    html = get(BASE + "archive/").decode("utf-8", "replace")
    return sorted(set(re.findall(r"bulk_agreements/(\d{4}_Q\d)\.zip", html)))


# ---- latest quarter via issuer page -------------------------------------------------
def issuer_page_links(slug):
    """Every agreement on the issuer's page. The page lists 40 at a time ('?page=2', ...): read pages until one adds
    nothing new."""
    links, page = set(), 1
    while True:
        html = get(BASE + "issuer/%s/?page=%d" % (slug, page)).decode("utf-8", "replace")
        # links come HTML-escaped ('AT&amp;T'): unescape them
        found = {html_lib.unescape(u) for u in re.findall(r'href="(https://files\.consumerfinance\.gov/[^"]+\.pdf)"', html)}
        if not found - links:
            break
        links |= found
        page += 1
    links = sorted(links)
    out = []
    for u in links:
        m = re.search(r"/pdf/Q(\d)(\d{4})/([^/]+)/([^/]+\.pdf)$", u)
        if m:
            out.append(("%s_Q%s" % (m.group(2), m.group(1)), m.group(3), m.group(4), u))
    return out


# ---- archived quarter via remote zip ------------------------------------------------
class RemoteZip:
    """Read-only access to a zip over HTTP Range: central directory + chosen members."""

    def __init__(self, url):
        self.url = url
        self.size = head_size(url)
        tail_len = min(self.size, 1 << 20)
        tail = get(url, (self.size - tail_len, self.size - 1))
        i = tail.rfind(b"PK\x05\x06")
        if i < 0:
            raise RuntimeError("end of central directory not found")
        _, _, _, _, n, cd_size, cd_off, _ = struct.unpack("<4sHHHHIIH", tail[i:i + 22])
        # zip64?
        j = tail.rfind(b"PK\x06\x06")
        if j >= 0 and (n == 0xFFFF or cd_off == 0xFFFFFFFF or cd_size == 0xFFFFFFFF):
            n, cd_size, cd_off = struct.unpack("<QQQ", tail[j + 32:j + 56])
        cd = get(url, (cd_off, cd_off + cd_size - 1))
        self.entries = []
        p = 0
        while p < len(cd) and cd[p:p + 4] == b"PK\x01\x02":
            (method, csize, usize, nlen, xlen, clen, off) = (
                struct.unpack("<H", cd[p + 10:p + 12])[0],
                *struct.unpack("<II", cd[p + 20:p + 28]),
                *struct.unpack("<HHH", cd[p + 28:p + 34]),
                struct.unpack("<I", cd[p + 42:p + 46])[0])
            name = cd[p + 46:p + 46 + nlen].decode("utf-8", "replace")
            extra = cd[p + 46 + nlen:p + 46 + nlen + xlen]
            if 0xFFFFFFFF in (csize, usize, off):  # zip64 extra field
                k = 0
                while k + 4 <= len(extra):
                    hid, hlen = struct.unpack("<HH", extra[k:k + 4])
                    if hid == 1:
                        vals = list(struct.unpack("<%dQ" % (hlen // 8), extra[k + 4:k + 4 + hlen]))
                        if usize == 0xFFFFFFFF: usize = vals.pop(0)
                        if csize == 0xFFFFFFFF: csize = vals.pop(0)
                        if off == 0xFFFFFFFF: off = vals.pop(0)
                    k += 4 + hlen
            self.entries.append((name, method, csize, usize, off))
            p += 46 + nlen + xlen + clen

    def read(self, entry):
        name, method, csize, usize, off = entry
        hdr = get(self.url, (off, off + 29))
        nlen, xlen = struct.unpack("<HH", hdr[26:30])
        start = off + 30 + nlen + xlen
        data = get(self.url, (start, start + csize - 1)) if csize else b""
        if method == 0:
            return data
        if method == 8:
            return zlib.decompress(data, -15)
        raise RuntimeError("unsupported compression %d for %s" % (method, name))


# ---- text extraction ----------------------------------------------------------------
def extract(pdf_path):
    txt_path = pdf_path[:-4] + ".txt"
    pages = ""
    try:
        info = subprocess.run(["pdfinfo", pdf_path], capture_output=True, text=True, timeout=60).stdout
        m = re.search(r"^Pages:\s+(\d+)", info, re.M)
        pages = int(m.group(1)) if m else ""
        subprocess.run(["pdftotext", "-layout", pdf_path, txt_path], check=True, timeout=120)
        chars = len(re.sub(r"\s", "", open(txt_path, encoding="utf-8", errors="replace").read()))
    except Exception as e:
        print("  text extraction failed: %s" % e, file=sys.stderr)
        chars = 0
    # little or no text per page -> scanned image, needs OCR
    needs_ocr = (not pages) or chars < 200 * max(1, int(pages or 1))
    return pages, chars, needs_ocr


def load_manifest(path):
    if not os.path.exists(path):
        return {}
    with open(path, newline="") as f:
        return {(r["issuer"], r["quarter"], r["file"]): r for r in csv.DictReader(f)}


def save_manifest(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
        w.writeheader()
        for k in sorted(rows):
            w.writerow(rows[k])


def norm_issuer(folder):
    return re.sub(r"[^A-Z0-9]+", "_", folder.upper()).strip("_")


def parse_name(orig):
    """'COL00072 Hyatt Visa Signature Agreement.pdf-255614.pdf' -> ('COL00072', 'Hyatt Visa Signature Agreement', '255614')"""
    m = re.match(r"^([A-Z]{2,4}\d{3,})[\s._-]*(.*?)(?:\.pdf)?-(\d+)\.pdf$", orig, re.I)
    if not m:
        # no code (e.g. Citi: 'AAdvantage_Globe_Cardmember_Agreement-577097.pdf'): the name is the product
        m2 = re.match(r"^(.*?)(?:\.pdf)?-(\d+)(?:_\w+)?\.pdf$", orig, re.I)
        if m2:
            return "", re.sub(r"[\s_]+", " ", m2.group(1)).strip(" .-"), m2.group(2)
        return "", "", ""
    hint = re.sub(r"\s+", " ", m.group(2).replace("_", " ")).strip(" .-")
    if hint.lower() == "pdf":  # 'COL00035.pdf-271318.pdf': no product name in the file name
        hint = ""
    return m.group(1).upper(), hint, m.group(3)


def safe_name(orig):
    code, _, fid = parse_name(orig)
    if code and fid:
        return "%s-%s.pdf" % (code, fid)
    return re.sub(r"[^A-Za-z0-9._-]+", "_", orig)


def store(rows, issuer, quarter, fname, url, data, orig=None):
    d = os.path.join(ROOT, issuer, quarter)
    os.makedirs(d, exist_ok=True)
    pdf = os.path.join(d, os.path.basename(fname))
    with open(pdf, "wb") as f:
        f.write(data)
    pages, chars, ocr = extract(pdf)
    code, hint, _ = parse_name(orig or fname)
    rows[(issuer, quarter, os.path.basename(fname))] = dict(
        issuer=issuer, quarter=quarter, file=os.path.basename(fname), col_code=code,
        product_hint=hint, source_url=url,
        bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), pages=pages,
        text_chars=chars, needs_ocr=int(ocr), fetched_at=time.strftime("%Y-%m-%d"))
    print("  %-28s %4s pp %7d chars%s" % (os.path.basename(fname), pages, chars, "  NEEDS OCR" if ocr else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--issuer-slug", default="jpmorgan-chase-bank-national-association")
    ap.add_argument("--zip-match", default=r"^(JPMORGAN CHASE BANK|CHASE BANK USA)",
                    help="regex on the issuer folder name inside the bulk zips (case-insensitive). "
                         "Chase filed as CHASE BANK USA, N.A. before moving to JPMORGAN CHASE BANK, N.A.")
    ap.add_argument("--quarter", action="append", help="e.g. 2025_Q4; repeatable; 'all' for every quarter")
    ap.add_argument("--list-quarters", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="with --quarter: list the matching files, download nothing")
    a = ap.parse_args()

    if a.list_quarters:
        print("\n".join(list_quarters()))
        return
    os.makedirs(ROOT, exist_ok=True)
    mpath = os.path.join(ROOT, "manifest.csv")
    rows = load_manifest(mpath)

    if not a.quarter:
        links = issuer_page_links(a.issuer_slug)
        print("issuer page: %d agreements" % len(links))
        for quarter, issuer, fname, url in links:
            if (issuer, quarter, fname) in rows:
                continue
            store(rows, issuer, quarter, fname, url, get(url))
            save_manifest(mpath, rows)
    else:
        quarters = list_quarters() if a.quarter == ["all"] else a.quarter
        for q in quarters:
            url = BULK.format(q=q)
            rz = RemoteZip(url)
            rx = re.compile(a.zip_match, re.I)
            # the issuer's folder is the one just above the file: 'ISSUER/file.pdf' in older zips,
            # 'Q22026/ISSUER/file.pdf' from 2025 Q4 on (a quarter folder on top)
            mine = [e for e in rz.entries if "/" in e[0] and rx.search(e[0].split("/")[-2])
                    and e[0].lower().endswith(".pdf")]
            print("%s: %d entries in zip, %d match %r" % (q, len(rz.entries), len(mine), a.zip_match))
            if a.dry_run:
                for e in mine:
                    print("   ", e[0])
                continue
            for e in mine:
                folder, orig = e[0].split("/")[-2], e[0].split("/")[-1]
                issuer = norm_issuer(folder)
                fname = safe_name(orig)
                if (issuer, q, fname) in rows:
                    continue
                store(rows, issuer, q, fname, url + "#" + e[0], rz.read(e), orig)
                save_manifest(mpath, rows)
    save_manifest(mpath, rows)
    print("manifest: %s (%d rows)" % (os.path.relpath(mpath), len(rows)))


if __name__ == "__main__":
    main()
