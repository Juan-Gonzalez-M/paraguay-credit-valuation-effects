"""Make the cleaned copies of the workbooks redistributed in data/raw/ (NSDP, daily exchange rates).

The Statistical Annex is no longer redistributed (data/download.py); the rules for its metadata are kept below.

Usage:
  python3 src/clean_copies.py ORIGINAL.xlsx COPY.xlsx      # write the cleaned copy of ORIGINAL
  python3 src/clean_copies.py --check ORIGINAL.xlsx COPY.xlsx  # rebuild the copy in memory and compare

The cleaning works on the XML parts of the workbook; the workbook is never opened and re-saved in a
spreadsheet program. It removes metadata that name people or record internal network paths, and leaves
every worksheet, sharedStrings.xml and styles.xml byte-identical (DATA_SOURCES.md lists what is removed):
  - docProps/core.xml: the last-modified-by name is emptied, and so is the creator when it names a person;
  - xl/workbook.xml: the saved-at path (x15ac:absPath), the revision element with the document id
    (xr:revisionPtr) and the hidden settings of the legacy save-as-HTML wizard (defined names HTML_*,
    which in the Annex hold a contact name and e-mail and a local template path) are removed;
  - customXml/*, docProps/custom.xml and docMetadata/* (SharePoint and labelling properties) are removed,
    with their entries in [Content_Types].xml and the .rels files;
  - xl/comments*.xml: the names of the people who wrote the cell comments are replaced by "BCP", in the
    author list and in the "Name:" heading that Excel writes at the start of each comment (the rest of
    the comment text is kept);
  - xl/externalLinks/_rels/*.rels: the network path of each linked workbook is reduced to its file name.
Members are written in the original order with fixed timestamps, so the copy is reproducible.
"""
import hashlib
import io
import re
import sys
import zipfile

DROP = re.compile(r"^(customXml/|docMetadata/|docProps/custom\.xml$|docProps/thumbnail\.)")
# Names kept as they are: BCP units and software. Any other comment author becomes "BCP" and any other
# creator is emptied, so no name of a person is published or needed here.
KEEP_AUTHORS = {"BCP", "DEM"}
KEEP_CREATORS = {"Apache POI", "Unidad de Estudios y Publicaciones"}


def clean_part(name: str, data: bytes, dropped: set[str]) -> bytes:
    if name == "docProps/core.xml":
        s = data.decode("utf-8")
        s = re.sub(r"<cp:lastModifiedBy>[^<]*</cp:lastModifiedBy>", "<cp:lastModifiedBy></cp:lastModifiedBy>", s)
        for n in re.findall(r"<dc:creator>([^<]+)</dc:creator>", s):
            if n not in KEEP_CREATORS:
                s = s.replace(f"<dc:creator>{n}</dc:creator>", "<dc:creator></dc:creator>")
        return s.encode("utf-8")
    if name == "xl/workbook.xml":
        s = data.decode("utf-8")
        s = re.sub(r"<mc:AlternateContent[^>]*>\s*<mc:Choice Requires=\"x15\">\s*<x15ac:absPath[^>]*/>\s*"
                   r"</mc:Choice>\s*</mc:AlternateContent>", "", s)
        s = re.sub(r"<x15ac:absPath[^>]*/>", "", s)
        s = re.sub(r"<xr:revisionPtr[^>]*/>", "", s)
        s = re.sub(r'<definedName name="HTML_[^"]*"[^>]*>[^<]*</definedName>', "", s)
        return s.encode("utf-8")
    if re.fullmatch(r"xl/comments\d*\.xml", name):
        s = data.decode("utf-8")
        for n in set(re.findall(r"<author>([^<]+)</author>", s)):
            if n not in KEEP_AUTHORS:
                s = s.replace(n, "BCP")
        return s.encode("utf-8")
    if re.fullmatch(r"xl/externalLinks/_rels/externalLink\d+\.xml\.rels", name):
        s = data.decode("utf-8")
        s = re.sub(r'Target="file:///[^"]*[\\/]([^"\\/]+)"', r'Target="\1"', s)
        return s.encode("utf-8")
    if name == "[Content_Types].xml":
        s = data.decode("utf-8")
        for d in dropped:
            s = re.sub(r'<Override PartName="/' + re.escape(d) + r'"[^>]*/>', "", s)
        return s.encode("utf-8")
    if name.endswith(".rels"):
        s = data.decode("utf-8")
        for d in dropped:
            base = d.split("/")[-1]
            s = re.sub(r'<Relationship [^>]*Target="[^"]*' + re.escape(base) + r'"[^>]*/>', "", s)
        return s.encode("utf-8")
    return data


def build(original: str) -> bytes:
    zin = zipfile.ZipFile(original)
    names = [i.filename for i in zin.infolist()]
    dropped = {n for n in names if DROP.match(n)}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            if info.filename in dropped:
                continue
            data = clean_part(info.filename, zin.read(info.filename), dropped)
            zi = zipfile.ZipInfo(info.filename, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, data)
    return out.getvalue()


def main() -> None:
    args = sys.argv[1:]
    check = args[:1] == ["--check"]
    if check:
        args = args[1:]
    if len(args) != 2:
        sys.exit(__doc__)
    original, copy = args
    data = build(original)
    if check:
        same = open(copy, "rb").read() == data
        print(("OK      " if same else "DIFFERS ") + copy)
        sys.exit(0 if same else 1)
    with open(copy, "wb") as f:
        f.write(data)
    print(f"{copy}: {len(data):,} bytes, SHA-256 {hashlib.sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
