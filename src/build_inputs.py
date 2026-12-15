"""Build the monthly input series of the paper from the Banco Central del Paraguay (BCP) sources.

Usage (from the repository root):
  python3 src/build_inputs.py --verify-sources   # check the source files against config/sources.csv
  python3 src/build_inputs.py                    # build data/derived/*.csv from the workbooks in data/raw/
                                                 # and check every derived file against config/derived.csv

Sources (config/sources.csv; DATA_SOURCES.md describes each one):
  data/raw/Anexo_Estad*.xlsx         BCP "Anexo Estadistico del Informe Economico", edition of 13 Aug 2026 (as published; not
                                     redistributed, see data/download.py)
  data/raw/NSDP_Tipo_de_Cambio.xlsx  BCP NSDP exchange rates, as downloaded on 2026-11-25 (cleaned copy; only the
                                     months up to the paper's vintage are kept)

Outputs (data/derived/, one CSV per table, `date` = first day of the month, written in the same text format as
R's write.csv so that the files are byte-identical to the ones the paper was built from):
  bcp_credit_banks_fin_private.csv  Cuadro 24a, credit of banks and finance companies to the private sector
  bcp_cpi.csv                       Cuadro 14, consumer price index (Dec 2017 = 100)
  bcp_fx_nominal.csv                Cuadros 60a and 60b, nominal exchange rate (monthly average)
  nsdp_fx.csv                       NSDP, PYG/USD period average (ENDA) and end of period (ENDE)
  vintage.csv                       name and edition date of the statistical annex used

Annex tables are located by sheet name and columns by position; the header text of each column used is checked, so
a layout change in another edition stops the build instead of silently shifting columns.
"""
from __future__ import annotations

import csv
import datetime as dt
import glob
import hashlib
import math
import os
import re
import sys
import unicodedata
from pathlib import Path

import openpyxl.worksheet._reader as _xlsx_reader
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"
DERIVED = ROOT / "data" / "derived"
NSDP_LAST_MONTH = "2026-09"   # last month of the NSDP vintage used by the paper (downloaded 2026-11-25)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_csv_rows(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def source_path(row: dict) -> Path:
    return ROOT / row["location"] / unicodedata.normalize("NFC", row["file_name"])


def find_file(row: dict) -> Path | None:
    """The file of a source row, tolerant to the Unicode normalisation of accented file names."""
    p = source_path(row)
    if p.is_file():
        return p
    target = unicodedata.normalize("NFC", row["file_name"])
    d = ROOT / row["location"]
    if d.is_dir():
        for q in d.iterdir():
            if unicodedata.normalize("NFC", q.name) == target:
                return q
    return None


# ------------------------------------------------------------------------------------------- source verification
def verify_sources(only: set[str] | None = None) -> None:
    bad = []
    for row in read_csv_rows(CONFIG / "sources.csv"):
        if only is not None and row["source_id"] not in only:
            continue
        if row["sha256"] in ("", "none"):
            bad.append(f"NO PIN {row['source_id']}: config/sources.csv gives no SHA-256, so the file cannot be checked")
            continue
        p = find_file(row)
        if p is None:
            bad.append(f"MISSING {row['location']}/{row['file_name']}\n    if you hold this exact file, run python3 data/download.py --from <folder>; the BCP page is {row['official_url']} (an edition replaced there, such as the Annex of 13 August 2026, is no longer available from it, and this repository includes or offers no copy)\n"
                       f"    expected SHA-256 {row['sha256']}\n    {row['retrieved_note']}")
            continue
        h = sha256(p)
        if h != row["sha256"]:
            bad.append(f"DIFFERS {row['location']}/{row['file_name']}: SHA-256 {h}, expected {row['sha256']}\n"
                       f"    {row['retrieved_note']}")
        else:
            print(f"source OK  {row['source_id']}: {row['location']}/{row['file_name']}")
    if bad:
        sys.exit("Source files missing or different (DATA_SOURCES.md):\n" + "\n".join(bad))


def verify_derived() -> None:
    bad = []
    for row in read_csv_rows(CONFIG / "derived.csv"):
        p = ROOT / row["path"]
        h = sha256(p) if p.is_file() else "missing"
        print(f"derived {'OK ' if h == row['sha256'] else 'BAD'} {row['path']}")
        if h != row["sha256"]:
            bad.append(f"{row['path']}: {h}, expected {row['sha256']}")
    if bad:
        sys.exit("Derived inputs differ from config/derived.csv (a different edition of a source?):\n" + "\n".join(bad))


# ------------------------------------------------------------------------------------------- R-compatible writing
def r_num(x, digits: int = 15) -> str:
    """Format a double as R's write.csv does (formatReal/scientific in src/main/format.c, 15 significant digits,
    double-precision branch as on arm64): the number of significant digits is found by scaling and rounding in
    floating point, then the value is printed with sprintf in fixed notation unless scientific is narrower."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return ""
    x = float(x)
    if x == 0:
        return "0"
    neg = x < 0
    r = -x if neg else x
    kp = math.floor(math.log10(r)) - digits + 1
    if abs(kp) <= 22:
        r_prec = r / float(10 ** kp) if kp >= 0 else r * float(10 ** -kp)
    else:
        r_prec = r / 10.0 ** kp
    if r_prec < float(10 ** (digits - 1)):
        r_prec *= 10.0
        kp -= 1
    alpha = float(round(r_prec))                       # nearbyint: round half to even
    nsig = digits
    for _ in range(digits):
        alpha /= 10.0
        if alpha == math.floor(alpha):
            nsig -= 1
        else:
            break
    if nsig == 0:
        nsig, kp = 1, kp + 1
    kpower = kp + digits - 1
    rgt_cut = min(max(digits - kpower, 0), 22)
    widens = 0 < kpower <= 22 and r < float(10 ** kpower) - 0.5 / float(10 ** rgt_cut)
    left = kpower + 1 - (1 if widens else 0)
    sleft = int(neg) + (1 if left <= 0 else left)
    rgt = max(nsig - left, 0)
    if left < 0:
        sleft = 1 + int(neg)
    w_fixed = sleft + rgt + (rgt != 0)
    e = 2 if (left > 100 or left <= -99) else 1
    d = nsig - 1
    w_sci = int(neg) + (d > 0) + d + 4 + e
    if w_fixed <= w_sci:
        return f"{x:.{rgt}f}"
    return f"{x:#.{d}e}" if d > 0 else f"{x:.0e}"


def write_out(rows: list[dict], cols: list[str], name: str) -> Path:
    DERIVED.mkdir(parents=True, exist_ok=True)
    path = DERIVED / f"{name}.csv"
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(",".join(f'"{c}"' for c in cols) + "\n")
        for r in rows:
            f.write(",".join([f'"{r["date"]}"'] + [r_num(r[c]) for c in cols[1:]]) + "\n")
    print(f"  {path.name:<34} {len(rows):4d} rows  {rows[0]['date']} .. {rows[-1]['date']}")
    return path


# ------------------------------------------------------------------------------------------- R-compatible reading
def r_strtod(text: str):
    """Parse a numeric cell string exactly as R (R_strtod in src/main/util.c, used by as.numeric) did on the arm64
    machine that built the paper's inputs: the mantissa digits are accumulated as ans = 10*ans + digit, which the
    compiler fuses into one multiply-add (a single rounding), then ans is divided by 10^k computed by repeated
    squaring. For cells stored with 17 significant digits this can differ from the correctly rounded double in the
    last binary digit (and then in the 15th significant digit written to CSV); it is emulated so that the derived
    files are byte-identical to the ones the paper was built from (checked on all 332,604 such cells of the inputs)."""
    m = re.fullmatch(r"([+-]?)([0-9]*)(?:\.([0-9]*))?(?:[eE]([+-]?[0-9]+))?", text.strip())
    if not m or not (m.group(2) or m.group(3)):
        return float(text)
    if "." not in text and "e" not in text.lower():
        return int(text)
    ans = 0.0
    for ch in (m.group(2) or "") + (m.group(3) or ""):
        ans = float(int(ans) * 10 + int(ch))          # fused multiply-add: exact product and sum, one rounding
    expn = (int(m.group(4)) if m.group(4) else 0) - len(m.group(3) or "")
    fac, p10, n = 1.0, 10.0, abs(expn)
    while n:
        if n & 1:
            fac *= p10
        n >>= 1
        p10 *= p10
    ans = ans / fac if expn < 0 else ans * fac
    return -ans if m.group(1) == "-" else ans


_xlsx_reader._cast_number = r_strtod


# ------------------------------------------------------------------------------------------- annex helpers
MONTHS_ES = dict(ene=1, feb=2, mar=3, abr=4, may=5, jun=6, jul=7, ago=8, sep=9, set=9, oct=10, nov=11, dic=12)


def to_text(v):
    if v is None:
        return None
    if isinstance(v, str):
        return v
    return v


def num(v) -> float:
    if v is None or isinstance(v, (dt.datetime, dt.date)):
        return float("nan")
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).strip())
    except ValueError:
        return float("nan")


def parse_month(v) -> str | None:
    """Excel serials (30000-60000), date cells or Spanish text such as 'abr-24 (1/)' -> 'YYYY-MM-01'."""
    if v is None:
        return None
    if isinstance(v, (dt.datetime, dt.date)):
        return f"{v.year:04d}-{v.month:02d}-01"
    n = num(v)
    if not math.isnan(n) and 30000 < n < 60000:
        d = dt.date(1899, 12, 30) + dt.timedelta(days=int(n))
        return f"{d.year:04d}-{d.month:02d}-01"
    s = str(v).strip().lower()
    m = re.match(r"^([a-z]+)\.?[- /]*([0-9]{2,4})\b", s)
    if not m or m.group(1)[:3] not in MONTHS_ES:
        return None
    y = int(m.group(2))
    if y < 100:
        y = 1900 + y if y > 50 else 2000 + y
    return f"{y:04d}-{MONTHS_ES[m.group(1)[:3]]:02d}-01"


class Annex:
    def __init__(self, path: Path):
        self.path = path
        self.wb = load_workbook(path, read_only=True, data_only=True)

    def sheet(self, name: str) -> list[list]:
        hit = [s for s in self.wb.sheetnames if s.strip().lower() == name.strip().lower()]
        if len(hit) != 1:
            sys.exit(f"Sheet '{name}' not found (or ambiguous) in {self.path.name}")
        rows = [list(r) for r in self.wb[hit[0]].iter_rows(values_only=True)]
        while rows and all(c is None for c in rows[0]):   # leading empty rows are skipped, as readxl does
            rows.pop(0)
        width = max(len(r) for r in rows)
        return [r + [None] * (width - len(r)) for r in rows]


def col(d: list[list], j: int) -> list:
    return [r[j - 1] if j - 1 < len(r) else None for r in d]


def check_header(d: list[list], j: int, pattern: str, nrows: int = 20) -> None:
    h = " ".join(str(v) for v in col(d, j)[:nrows] if v is not None)
    if not re.search(pattern, h, flags=re.I):
        sys.exit(f"Layout check failed: column {j} header '{h}' does not match '{pattern}'")


def extract(d: list[list], date_col: int, cols: dict[str, int]) -> list[dict]:
    out = {}
    for r in d:
        ym = parse_month(r[date_col - 1])
        if ym is None:
            continue
        out.pop(ym, None)                     # duplicated dates: the last row wins (R: duplicated(fromLast = TRUE))
        out[ym] = dict(date=ym, **{k: num(r[c - 1]) for k, c in cols.items()})
    return [out[k] for k in sorted(out)]


# ------------------------------------------------------------------------------------------- series
def build_credit_private(ax: Annex) -> None:
    """Cuadro 24a: col 2 domestic currency (MN), col 4 foreign currency in PYG, col 5 foreign currency in USD million,
    col 7 exchange rate, col 8 total (millions of PYG, end of month)."""
    d = ax.sheet("CUADRO 24a")
    check_header(d, 1, "sector privado"); check_header(d, 8, "Total")
    x = extract(d, 1, dict(credit_mn=2, credit_me_pyg=4, credit_me_usd=5, fx=7, credit_total=8))
    write_out(x, ["date", "credit_mn", "credit_me_pyg", "credit_me_usd", "fx", "credit_total"], "bcp_credit_banks_fin_private")


def build_cpi(ax: Annex) -> None:
    """Cuadro 14: consumer price index, Asuncion metropolitan area, Dec 2017 = 100 (col 14, general index)."""
    d = ax.sheet("CUADRO 14")
    check_header(d, 14, "general")
    write_out(extract(d, 1, dict(cpi=14)), ["date", "cpi"], "bcp_cpi")


def build_fx_nominal(ax: Annex) -> None:
    """Cuadro 60a: PYG per unit, monthly average (col 3 ARS, 4 BRL, 5 USD, 6 EUR), from Jan 1997. `pyg_usd_ext` extends
    PYG/USD back to 1995 with the Cuadro 60b nominal index (col 6), rescaled to Cuadro 60a in its first common month."""
    d = ax.sheet("CUADRO 60a")
    check_header(d, 5, "USD")
    x = {r["date"]: r for r in extract(d, 2, dict(pyg_ars=3, pyg_brl=4, pyg_usd=5, pyg_eur=6))}
    r = ax.sheet("CUADRO 60b")
    check_header(r, 6, "TCN")
    idx = {q["date"]: q["tcn_index"] for q in extract(r, 2, dict(tcn_index=6))}
    nan = float("nan")
    rows = []
    for k in sorted(set(x) | set(idx)):
        rows.append(dict(date=k, tcn=idx.get(k, nan), **{c: x[k][c] if k in x else nan for c in ("pyg_ars", "pyg_brl", "pyg_usd", "pyg_eur")}))
    a = next(q for q in rows if not math.isnan(q["pyg_usd"]) and not math.isnan(q["tcn"]))
    sc = a["pyg_usd"] / a["tcn"]
    for q in rows:
        q["pyg_usd_ext"] = q["tcn"] * sc if q["date"] < a["date"] else q["pyg_usd"]
    write_out(rows, ["date", "pyg_ars", "pyg_brl", "pyg_usd", "pyg_eur", "pyg_usd_ext"], "bcp_fx_nominal")


def build_nsdp_fx(path: Path) -> None:
    """NSDP exchange rates: ENDA = PYG/USD period average, ENDE = end of period; months after NSDP_LAST_MONTH dropped."""
    wb = load_workbook(path, read_only=True, data_only=True)
    d = [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
    wb.close()
    pat = re.compile(r"^(19|20)[0-9]{2}-[0-9]{2}$")
    hr = next(i for i, r in enumerate(d) if any(isinstance(v, str) and pat.match(v) for v in r))
    hdr = d[hr]
    dcols = [j for j, v in enumerate(hdr) if isinstance(v, str) and pat.match(v)]
    icol = next(j for j, v in enumerate(hdr) if isinstance(v, str) and v.upper() == "INDICATOR")
    codes = dict(pyg_usd_avg="ENDA_XDC_USD_RATE", pyg_usd_eop="ENDE_XDC_USD_RATE")
    series = {}
    for nm, code in codes.items():
        hit = [r for r in d if len(r) > icol and r[icol] == code]
        if len(hit) != 1:
            sys.exit(f"NSDP code {code} not found once in {path.name}")
        series[nm] = [num(hit[0][j]) for j in dcols]
    rows = []
    for i, j in enumerate(dcols):
        r = dict(date=f"{hdr[j]}-01", **{nm: series[nm][i] for nm in codes})
        if hdr[j] <= NSDP_LAST_MONTH and any(not math.isnan(r[nm]) for nm in codes):
            rows.append(r)
    write_out(rows, ["date", "pyg_usd_avg", "pyg_usd_eop"], "nsdp_fx")


def main() -> None:
    args = sys.argv[1:]
    if args == ["--verify-sources"]:
        verify_sources()
        return
    if args:
        sys.exit(__doc__)
    rows = {r["source_id"]: r for r in read_csv_rows(CONFIG / "sources.csv")}
    verify_sources({"bcp_statistical_annex", "bcp_nsdp_exchange_rates"})
    annex = find_file(rows["bcp_statistical_annex"])
    nsdp = find_file(rows["bcp_nsdp_exchange_rates"])
    ax = Annex(annex)
    print(f"Annex: {annex.name}")
    build_credit_private(ax)
    build_cpi(ax)
    build_fx_nominal(ax)
    ax.wb.close()
    build_nsdp_fx(nsdp)
    m = re.search(r"([0-9]{2})_([0-9]{2})_([0-9]{4})", annex.name)
    edition = f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else "NA"
    with open(DERIVED / "vintage.csv", "w", encoding="utf-8", newline="") as f:
        f.write(f"anexo_file,{unicodedata.normalize('NFD', annex.name)}\nanexo_edition,{edition}\n")
    verify_derived()


if __name__ == "__main__":
    main()
