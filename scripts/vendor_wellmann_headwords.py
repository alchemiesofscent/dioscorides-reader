"""Vendor Wellmann's Greek chapter headwords from wellmann-edition, with their lock.

    python scripts/vendor_wellmann_headwords.py WELLMANN_EDITION_CHECKOUT COMMIT

Reads tei/wellmann.xml at COMMIT (git show) and keeps, for each chapter of De materia medica (the first book 1-5;
the Euporista, numbered from 1 again, are left out), the editor's Greek headword in the nominative
(<head type="editorial" xml:lang="grc">, e.g. νάρδος ὀρεινή). Keys are written as the corpus pinned in
corpus.lock.json numbers its Wellmann (1.pr -> 1.praef, 2-5.pr -> arg, 3.73 -> 3.73b). They stand beside the English
headings of the in-house English in headwords/inhouse-english.tsv, for review, and head its chapters when that table
is absent. Writes
headwords/wellmann.tsv and headwords.lock.json (repository, commit, sha256 of the TEI and of the vendored rows).
"""
import csv
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
T = "{http://www.tei-c.org/ns/1.0}"
READER_KEYS = {"1.pr": "1.praef", "2.pr": "2.arg", "3.pr": "3.arg", "4.pr": "4.arg", "5.pr": "5.arg", "3.73": "3.73b"}


def headwords(tei: bytes) -> list[tuple[str, str]]:
    root = etree.fromstring(tei, etree.XMLParser(huge_tree=True, resolve_entities=False, no_network=True))
    edition = next(d for d in root.iter(f"{T}div") if d.get("type") == "edition")
    rows, books = [], set()
    for book in edition:
        if book.get("subtype") != "book" or book.get("n") in books:
            continue
        books.add(book.get("n"))
        for chapter in book.iter(f"{T}div"):
            head = chapter.find(f'{T}head[@type="editorial"]')
            if chapter.get("subtype") == "chapter" and head is not None and "".join(head.itertext()).strip():
                key = f"{book.get('n')}.{chapter.get('n')}"
                rows.append((READER_KEYS.get(key, key), " ".join("".join(head.itertext()).split())))
    return rows


def main(checkout: str, commit: str) -> None:
    full = subprocess.run(["git", "-C", checkout, "rev-parse", commit], check=True, capture_output=True,
                          text=True).stdout.strip()
    tei = subprocess.run(["git", "-C", checkout, "show", f"{full}:tei/wellmann.xml"], check=True,
                         capture_output=True).stdout
    rows = headwords(tei)
    out = io.StringIO()
    writer = csv.writer(out, delimiter="\t", lineterminator="\n")
    writer.writerow(["wellmann", "headword"])
    writer.writerows(rows)
    data = out.getvalue().encode("utf-8")
    (ROOT / "headwords").mkdir(exist_ok=True)
    (ROOT / "headwords/wellmann.tsv").write_bytes(data)
    lock = {"schema_version": 1, "repository": "alchemiesofscent/wellmann-edition", "commit": full,
            "source": "tei/wellmann.xml", "source_sha256": hashlib.sha256(tei).hexdigest(),
            "vendored": "headwords/wellmann.tsv", "rows": len(rows), "sha256": hashlib.sha256(data).hexdigest()}
    (ROOT / "headwords.lock.json").write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    print(f"{len(rows)} headwords from {full[:12]}")


if __name__ == "__main__":
    main(*sys.argv[1:])
