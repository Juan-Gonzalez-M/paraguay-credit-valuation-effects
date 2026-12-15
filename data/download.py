"""Get the two BCP workbooks that this repository does not redistribute, and check them.

Usage (from the repository root):
  python3 data/download.py --from DIR   # take the workbooks from a local folder (e.g. your downloads)
  python3 data/download.py --check      # only check what is already in data/raw/
  python3 data/download.py              # fetch each workbook from its file address, when one is recorded

No file address is recorded for either workbook (`file_url` is None): the BCP site refuses automated downloads
and the Annex edition used has since been replaced on its page. So, for now, `--from` is the way in: save each
workbook you hold (the bulletin can be saved from the page given below; for the Annex, only the 13 August 2026 edition replicates exactly: it has been replaced on the page, and no copy is in or offered by this repository) and point the
script at the folder. The full replication requires that Annex edition. The SHA-256 authenticates a copy obtained elsewhere; it cannot make one available.

The Statistical Annex (edition of 13 August 2026) and the bank bulletin (Tablas Boletin Bancos, vintage Jul26)
are published by the Banco Central del Paraguay on its website. They are used here but not copied into the
repository: the bulletin reports balances bank by bank, and the Annex carries series that the BCP attributes to
a third-party data vendor. Each workbook is identified below by the address where the BCP publishes it, the date
the file used for the paper was obtained, and the SHA-256 and size of that file as published (no cleaning).
A workbook is accepted only if its SHA-256 matches; it is then saved in data/raw/ under the name the build
expects. The BCP replaces these files in place, so a later edition has another SHA-256 and is refused: it is a
different vintage, and the results built from it can differ.
"""
from __future__ import annotations

import csv
import hashlib
import shutil
import sys
import tempfile
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

WORKBOOKS = {
    "bcp_statistical_annex": {
        "file_name": "Anexo_Estadístico_del_Informe_Económico_13_08_2026.xlsx",
        "sha256": "25818cb75022083e13cab48e773038b4f4c82557fa6e307ec50b428eefd9f0ae",
        "bytes": 8_855_976,
        "obtained": "2026-08-24 (latest date; edition of 2026-08-13)",
        "page": "https://www.bcp.gov.py/informe-economico-i362",
        "file_url": None,  # address of the file itself; not recorded when it was obtained
        "note": "The BCP has since replaced this edition on its page; exact replication requires the 13 August 2026 edition "
                "(no copy is in this repository); it is accepted if its SHA-256 matches.",
    },
    "sib_bulletin_banks": {
        "file_name": "1.1 Tablas Boletín Bancos Jul26 1.xlsx",
        "sha256": "3809900872e5af28e11ae86ecca29027159ffec268d9f059b4aa448bf0b76879",
        "bytes": 18_100_537,
        "obtained": "2026-08-24 (latest date; workbook last modified 2026-08-14)",
        "page": "https://www.bcp.gov.py/en/web/institucional/boletines-estadistico-financieros",
        "file_url": None,  # address of the file itself; not recorded when it was obtained
        "note": "Superintendencia de Bancos, statistical and financial bulletins, banks, vintage Jul26.",
    },
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def existing(folder: Path, name: str) -> Path | None:
    """The file called `name` in `folder`, tolerant to the Unicode normalisation of accented names."""
    if not folder.is_dir():
        return None
    for q in folder.iterdir():
        if q.is_file() and nfc(q.name) == nfc(name):
            return q
    return None


def check_pins() -> None:
    """The SHA-256 here must be the ones the build checks (config/sources.csv)."""
    with open(ROOT / "config" / "sources.csv", newline="", encoding="utf-8") as f:
        rows = {r["source_id"]: r for r in csv.DictReader(f)}
    wanted = {sid for sid, r in rows.items() if r["distribution"] == "download"}
    if wanted != set(WORKBOOKS):
        sys.exit(f"config/sources.csv lists {sorted(wanted)} for download, data/download.py {sorted(WORKBOOKS)}")
    for sid, w in WORKBOOKS.items():
        r = rows[sid]
        if (r["sha256"], nfc(r["file_name"]), r["location"], r["official_url"]) != (w["sha256"], nfc(w["file_name"]), "data/raw", w["page"]):
            sys.exit(f"{sid}: data/download.py and config/sources.csv disagree (file name, location, page or SHA-256)")


def accept(src: Path, w: dict) -> bool:
    h = sha256(src)
    if h != w["sha256"]:
        print(f"  refused {src.name}: SHA-256 {h}, expected {w['sha256']} (another edition or vintage)")
        return False
    RAW.mkdir(parents=True, exist_ok=True)
    dest = RAW / w["file_name"]
    if src.resolve() != dest.resolve():
        # copy to a temporary file next to the destination, check the copy, then move it into place
        fd, name = tempfile.mkstemp(dir=RAW, prefix=".partial-", suffix=".xlsx")
        tmp = Path(name)
        try:
            with open(fd, "wb") as out, open(src, "rb") as inp:
                shutil.copyfileobj(inp, out)
            if tmp.stat().st_size != w["bytes"] or sha256(tmp) != w["sha256"]:
                print(f"  refused {src.name}: the copy in data/raw/ does not match (changed while copying?)")
                return False
            tmp.replace(dest)
        finally:
            tmp.unlink(missing_ok=True)
    print(f"  OK  data/raw/{w['file_name']}")
    return True


def from_folder(folder: Path, w: dict) -> bool:
    if not folder.is_dir():
        print(f"  {folder} is not a folder")
        return False
    try:
        q = existing(folder, w["file_name"])
        if q is not None and accept(q, w):
            return True
        for q in sorted(folder.glob("*.xls*")):  # same file saved under another name
            if q.is_file() and q.stat().st_size == w["bytes"] and sha256(q) == w["sha256"]:
                return accept(q, w)
    except OSError as e:  # unreadable file, full disk, permissions
        print(f"  could not read or copy from {folder}: {e}")
    return False


def fetch(w: dict) -> bool:
    if not w["file_url"]:
        return False
    req = urllib.request.Request(w["file_url"], headers={"User-Agent": "replication-download/1.0"})
    fd, name = tempfile.mkstemp(suffix=".xlsx")
    tmp = Path(name)
    try:
        got = 0
        with open(fd, "wb") as t, urllib.request.urlopen(req, timeout=120) as r:
            for block in iter(lambda: r.read(1 << 20), b""):
                got += len(block)
                if got > w["bytes"]:  # larger than the pinned file: not this edition
                    print(f"  refused {w['file_url']}: more than {w['bytes']:,} bytes")
                    return False
                t.write(block)
        return accept(tmp, w)
    except (urllib.error.URLError, OSError) as e:  # e.g. HTTP 403: the site refuses automated downloads
        print(f"  could not fetch {w['file_url']}: {e}")
        return False
    finally:
        tmp.unlink(missing_ok=True)


def main() -> None:
    args = sys.argv[1:]
    folder = None
    if args[:1] == ["--from"] and len(args) == 2:
        folder = Path(args[1]).expanduser()
    elif args not in ([], ["--check"]):
        sys.exit(__doc__)
    check_pins()
    missing = []
    for sid, w in WORKBOOKS.items():
        print(sid)
        q = existing(RAW, w["file_name"])
        if q is not None and sha256(q) == w["sha256"]:
            print(f"  OK  data/raw/{w['file_name']} (already present)")
            continue
        if q is not None:
            print(f"  data/raw/{w['file_name']} is present but its SHA-256 differs (another edition or vintage)")
        if args == ["--check"]:
            ok = False
        elif folder is not None:
            ok = from_folder(folder, w)
        else:
            ok = fetch(w)
        if not ok:
            missing.append(w)
    if missing:
        msg = ["Missing or different workbooks. Put each one you hold in a folder (the bulletin can be saved from the BCP page below;",
               "the 13 August 2026 Statistical Annex edition has been replaced on the BCP site and this repository neither includes nor",
               "offers a copy: complete replication needs that edition, see README.md), then run",
               "  python3 data/download.py --from <folder where you saved it>"]
        for w in missing:
            msg += [f"- {w['file_name']}", f"    page: {w['page']}",
                    f"    SHA-256 {w['sha256']} ({w['bytes']:,} bytes); obtained {w['obtained']}", f"    {w['note']}"]
        sys.exit("\n".join(msg))


if __name__ == "__main__":
    main()
