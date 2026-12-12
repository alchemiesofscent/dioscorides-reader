#!/usr/bin/env python3
"""Preserved edition-aware TEI rendering for verified corpus export bundles.

The compiler supplies immutable source paths and display output locations.
HTML and JSON here are derived presentation, never maintained scholarly text.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote, urlparse
import xml.etree.ElementTree as ET

from .xml_utils import local_name, norm_space, parse_tei, xml_id
from .credits import extract as extract_credits

# Configured by the bundle compiler; never points to another checkout.
ROOT = Path(".")
FACSIMILES = {}

TEI = "{http://www.tei-c.org/ns/1.0}"
XML = "{http://www.w3.org/XML/1998/namespace}"
OUT_DIR = ROOT / "reader" / "data"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


CHAPTER_TABLE = ROOT / "editions" / "sprengel" / "sprengel_chapter_table.tsv"

# The order of the editions in the reader, chronological by edition, a machine or draft translation after its
# original (Sean, 2026-12-11; 2026-12-12: by the edition, not by the date of the translation it prints): Mattioli
# 1554, Sprengel 1829 and 1830, the Longobardus (Hofmann, Auracher, Stadler 1883-1903, of a sixth-century
# translation), Berendes 1902, Wellmann 1906, Gunther 1934 (Goodyer's English of 1655), Beck 2020, the project's
# in-house draft. A stream not listed comes last, in the bundle's order.
CHRONOLOGY = {
    "mattioli1554": (1554, 0), "mattioli1554-eng": (1554, 1),
    "sprengel1829-grc": (1829, 0), "sprengel1829-lat": (1829, 1),
    "sprengel1830-comm": (1830, 0), "sprengel1830-comm-eng": (1830, 1), "tlg1118": (1830, 2),
    "dioscorides-longobardus": (1883, 0),
    "berendes1902": (1902, 0), "berendes1902-eng": (1902, 1),
    "wellmann1906": (1906, 0),
    "gunther1934": (1934, 0),
    "beck2020": (2020, 0),
    "dioscorides-inhouse": (2026, 0),
}


def chronological(editions: dict) -> dict:
    """The editions in CHRONOLOGY's order (the reader's edition pickers follow the manifest's)."""
    return dict(sorted(editions.items(), key=lambda item: CHRONOLOGY.get(item[0], (10_000, 0))))


# ---------------------------------------------------------------------------
# Existing display adapters preserve route and rendering behavior. The compiler
# selects streams and replaces historical TEI paths from the verified manifest.
# Sprengel 1829 exposes Greek and Latin streams from one scholarly edition.
# ---------------------------------------------------------------------------
EDITIONS = [
    {
        "key": "sprengel1829-grc",
        "label": "Sprengel 1829 (Greek)",
        "lang": "grc",
        "tei_path": "editions/sprengel/tei/sprengel1829_epidoc.xml",
        "stream": {"type": "edition", "lang": "grc"},
        "facs": "sprengel1829",
        "label_source": "table:grc",
        "anchored_notes": "auto",
        "concordance": "sprengel1829",
    },
    {
        "key": "sprengel1829-lat",
        "label": "Sprengel 1829 (Latin)",
        "lang": "lat",
        "tei_path": "editions/sprengel/tei/sprengel1829_epidoc.xml",
        "stream": {"type": "translation", "lang": "lat"},
        "facs": "sprengel1829",
        "label_source": "table:la",
        "anchored_notes": True,
        "concordance": "sprengel1829",
    },
    {
        "key": "sprengel1830-comm",
        "label": "Sprengel 1830 Commentarius (Latin)",
        "lang": "lat",
        "tei_path": "editions/sprengel/tei/sprengel1830_comm_epidoc.xml",
        "stream": {"type": "commentary"},
        "facs": "archive-download",
        "label_source": "table:la",
        "anchored_notes": True,
        "concordance": "sprengel1830",
    },
    {
        "key": "dioscorides-inhouse",
        "label": "In-house English (model-assisted draft, not reviewed; not for citation)",
        "lang": "eng",
        "tei_path": "editions/dioscorides-inhouse/tei/dioscorides-inhouse.xml",
        "stream": {"type": "translation", "lang": "en"},
        "facs": "none",
        "label_source": "head",
        "anchored_notes": True,
    },
    {
        "key": "sprengel1830-comm-eng",
        "label": "Sprengel 1830 Commentarius (English draft)",
        "lang": "eng",
        "tei_path": "editions/sprengel/tei/sprengel1830_comm_eng_epidoc.xml",
        "stream": {"type": "translation", "lang": "eng"},
        "facs": "none",
        "label_source": "head",
        "anchored_notes": True,
        "concordance": "sprengel1830",
    },
    {
        "key": "berendes1902",
        "label": "Berendes 1902 (German)",
        "lang": "deu",
        "tei_path": "editions/berendes/tei/berendes1902_epidoc.xml",
        "stream": {"type": "translation"},
        "facs": "heidelberg",
        # Berendes cites his own chapters as printed (DC-001: 5.115bis, 3.41a, bis keys):
        # label from his heads, not from the Sprengel table.
        "label_source": "head",
        "anchored_notes": True,
        "concordance": "berendes1902",
    },
    {
        "key": "berendes1902-eng",
        "label": "Berendes 1902 (English, machine translation)",
        "lang": "eng",
        "tei_path": "editions/berendes/translation/tei/berendes1902_en.xml",
        "stream": {"type": "translation", "lang": "eng"},
        "facs": "heidelberg",
        "label_source": "head",
        "anchored_notes": True,
        "concordance": "berendes1902",
    },
    {
        "key": "beck2020",
        "label": "Beck 2020 (English)",
        "lang": "eng",
        "tei_path": "editions/beck/tei/beck2020_fresh_diplomatic_epidoc.xml",
        "stream": {"type": "translation"},
        "facs": "local",
        "label_source": "head",
        "anchored_notes": True,
        # Beck's concordance rows stay private (in copyright): Beck pairs by its own numbering,
        # which is Wellmann's.
    },
    {
        "key": "mattioli1554",
        "label": "Mattioli 1554 (Latin, with commentary)",
        "lang": "lat",
        "tei_path": "editions/mattioli1554/tei/mattioli1554.xml",
        "stream": {"type": "edition"},
        "facs": "iiif-image",
        "label_source": "head",
        "anchored_notes": True,
        # Each chapter holds Dioscorides' text (section n="translation", Mattioli's Latin)
        # and Mattioli's commentary (section n="commentary"): shown as distinct blocks.
        "text_and_commentary": True,
        # The leaves before Book 1 and each book's prefaces and closing lines are sections,
        # not chapters: they get their own routes instead of being reported as structure errors.
        "section_routes": True,
        # Paired with the other editions through Wellmann (concordance edition_of rows).
        "concordance": "mattioli1554",
    },
    {
        "key": "mattioli1554-eng",
        "label": "Mattioli 1554 (English, machine translation)",
        "lang": "eng",
        "tei_path": "editions/mattioli1554/tei/mattioli1554-eng.xml",
        "stream": {"type": "translation", "lang": "eng"},
        "facs": "iiif-image",
        "label_source": "head",
        "anchored_notes": True,
        # The Latin's structure block for block (corresp): the same chapters, sections and zones.
        "text_and_commentary": True,
        "section_routes": True,
        # Paired with the other editions through Wellmann (concordance edition_of rows).
        "concordance": "mattioli1554",
    },
    {
        "key": "gunther1934",
        "label": "Gunther 1934 (Goodyer's English, 1655)",
        "lang": "eng",
        "tei_path": "editions/gunther1934/tei/gunther1934.xml",
        "stream": {"type": "translation", "lang": "eng"},
        # Page images hosted with the site (facsimiles.lock.json): @facs="#scan-0060" → 0060.jpg
        "facs": "site",
        "facs_dir": "facsimiles/gunther1934",
        "label_source": "head",
        "anchored_notes": True,
        # front matter, each book's preface, Daubeny's appendix and the indexes are sections
        "section_routes": True,
        "concordance": "gunther1934",
    },
    {
        "key": "dioscorides-longobardus",
        "label": "Dioscorides Longobardus (Latin, Clm 337; ed. Hofmann, Auracher, Stadler 1883–1903)",
        "lang": "lat",
        "tei_path": "editions/dioscorides-longobardus/tei/dioscorides-longobardus.xml",
        "stream": {"type": "translation", "lang": "lat"},
        # The pages were transcribed from JSTOR's copies, which are licensed and not published; @facs names
        # their leaves (#scan-NNNN). The images shown are the same printed pages in public-domain scans of the
        # journal at the Internet Archive, found by text and checked by reading every image
        # (edition-workbench, editions/dioscorides-longobardus/sources/public-scans.tsv and public_scans.py,
        # commit c72b515c). Leaves run in step: (first leaf, last leaf, item, item leaf of the first).
        "facs": "archive-runs",
        "facs_runs": [
            (2, 42, "romanischeforsch01franuoft", 59),      # RF 1 (1883), pp. 49-89
            (43, 58, "romanischeforsch01franuoft", 102),    # pp. 90-105, after two leaves the scan sets aside
            (60, 126, "romanischeforsc30wissgoog", 192),    # RF 10.2 (1899), pp. 181-247
            (128, 205, "romanischeforsc30wissgoog", 382),   # RF 10.3 (1899), pp. 369-446
            (207, 327, "romanischeforsc29wissgoog", 14),    # RF 11.1 (1901), pp. 1-121
            (329, 411, "romanischeforsch13franuoft", 171),  # RF 13.1 (1902), pp. 161-243
            (413, 448, "romanischeforsch14franuoft", 619),  # RF 14.2 (1903), pp. 601-636
        ],
        "facs_note": ("Page images: another copy of the print, scanned for the Internet Archive "
                      "(vols. 1, 13 and 14 by the University of Toronto; vols. 10 and 11 from the University of "
                      "Michigan, scanned by Google). The text was transcribed from JSTOR's copy."),
        "label_source": "head",
        "anchored_notes": True,
        # the editors' introductions, the manuscript's chapter lists, the letters to Areius, the
        # explicits, Stadler's appendix and the word index are sections
        "section_routes": True,
        # glosses printed in the margin are shown in place, bracketed
        "marginal_notes": True,
        # a chapter's label is its numeral and title, without footnote marks and folio references
        "label_without_marks": True,
        "concordance": "dioscorides-longobardus",
    },
    {
        # Not in the corpus bundle: a TLG text, read from a local corpora checkout in a private build only
        # (venenis.py). Mattioli's Book 6 pairs with it through the concordance's rows to tlg1118.
        "key": "tlg1118",
        "label": "Ps.-Dioscorides, De venenis; De venenatis animalibus (Sprengel 1830, Greek, TLG)",
        "lang": "grc",
        "tei_path": "",
        "stream": {"type": "edition", "lang": "grc"},
        "facs": "none",
        "label_source": "head",
        "anchored_notes": False,
        "section_routes": True,
    },
    {
        "key": "wellmann1906",
        "label": "Wellmann 1906 (Greek, critical)",
        "lang": "grc",
        "tei_path": "Wellmann_Dioscorides/tei/wellmann1906.xml",
        "stream": {"type": "edition"},
        "facs": "bbaw",
        "label_source": "table:grc",
        "anchored_notes": True,
    },
]

BBAW_VOLUMES = {
    "Vol1_Lib_I_II": "Ped_Diosc_De_mat_med_Wellmann_Lib_I_II",
    "Vol2_Lib_III_IV": "Ped_Diosc_De_mat_med_Wellmann_Lib_III_IV",
    "Vol3_Lib_V": "Ped_Diosc_De_mat_med_Wellmann_Lib_V",
}

HYPHENS = ("-", "‐", "⸗")


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def squash(value: str) -> str:
    return re.sub(r"\s+", " ", value or "")


def normalize_reading_label(value: str) -> str:
    """Remove a printed line-end split from a compact navigation label."""
    label = norm_space(value)
    hyphens = "".join(re.escape(char) for char in HYPHENS)
    return re.sub(rf"(?<=\w)[{hyphens}]\s+(?=\w)", "", label)


SECTION_LABELS = {"praef": "Praefatio", "titulus": "Titulus", "dedicatio": "Dedicatio",
                  "praefatio": "Praefatio", "privilegia": "Privilegia",
                  "typographus": "Typographus lectori", "errata": "Errata", "index": "Index",
                  "matter": "Front matter",
                  # Dioscorides Longobardus: the editors' German matter and the manuscript's own parts
                  "einleitung": "Einleitung", "capitula": "Capitula", "explicit": "Explicit",
                  "nachwort": "Nachwort", "anhang-2": "Anhang: II. Buch", "anhang-3": "Anhang: III. Buch",
                  "bononiensis": "Varianten des Codex Bononiensis", "corrigenda": "Corrigenda",
                  "nachtraege": "Nachträge", "wortindex": "Wortindex"}
SECTION_LABELS_ENG = {"praef": "Preface", "titulus": "Title page", "dedicatio": "Dedication",
                      "praefatio": "Preface", "privilegia": "Privileges",
                      "typographus": "The printer to the reader", "errata": "Errata", "index": "Index",
                      "matter": "Front matter", "appendix": "Appendix", "index-saracen": "Saracen's Latin index",
                      "index-supplemental": "Supplemental index"}


def section_label(cfg: dict, book_n: str, n: str, div: ET.Element, table: dict, report: Report) -> str:
    """A named non-chapter section (praef, titulus, index …): its conventional label, else its head."""
    labels = SECTION_LABELS_ENG if cfg["lang"] == "eng" else SECTION_LABELS
    if n in labels:
        return labels[n]
    if n.split("-")[0] in labels:
        return labels[n.split("-")[0]]
    head = div.find(f"{TEI}head")
    if head is not None and element_reading_text(head):
        return element_reading_text(head)
    return n


def element_reading_text(el: ET.Element, without_marks: bool = False) -> str:
    """Extract reading text while respecting TEI ``lb/@break`` semantics.

    ``without_marks`` leaves out what is printed beside or after the words of a title: footnote
    marks, folio references and notes (a label in a chapter list, not the printed head).
    """
    parts: list[str] = []
    trailing_hyphen = re.compile(
        rf"[{''.join(re.escape(char) for char in HYPHENS)}]\s*$"
    )

    def walk(node: ET.Element) -> None:
        if node.text:
            parts.append(node.text)
        for child in node:
            if child.tag == f"{TEI}lb":
                if child.get("break") == "no":
                    joined = "".join(parts)
                    parts[:] = [trailing_hyphen.sub("", joined)]
                else:
                    parts.append(" ")
            elif child.tag == f"{TEI}note" and child.get("type") == "translator":
                pass                     # a translator's doubt is not part of the reading text
            elif without_marks and (child.tag == f"{TEI}note" or (
                    child.tag == f"{TEI}ref" and child.get("type") == "footnote-ref")):
                pass
            elif child.tag == f"{TEI}figure":
                pass                     # a woodcut's caption is not part of a heading's reading text
            elif child.tag == f"{TEI}fw":
                # Running heads and printed page numbers are not reading text.
                # Their tails are still handled below so ordinary word spacing
                # survives when no explicit no-break milestone follows.
                pass
            else:
                walk(child)
            if child.tail:
                tail = child.tail
                if child.tag == f"{TEI}lb" and child.get("break") == "no":
                    tail = tail.lstrip()
                if tail:
                    parts.append(tail)

    walk(el)
    return norm_space("".join(parts))


def now_utc() -> str:
    return "content-addressed"


class Report:
    """Collects everything the build could not decide deterministically."""

    def __init__(self) -> None:
        self.items: list[tuple[str, str, str]] = []

    def add(self, edition: str, category: str, detail: str) -> None:
        self.items.append((edition, category, detail))

    def write(self, path: Path) -> None:
        lines = [
            "> **Doc:** Reader build QA report · **Version:** (generated) · "
            f"**Updated:** {now_utc()} · **Status:** generated",
            "> **Context:** Emitted by `dioscorides_reader`. Items the "
            "build could not decide deterministically. Regenerated on every build — "
            "do not edit by hand.",
            "",
            "# Reader build report",
            "",
        ]
        if not self.items:
            lines.append("No undecidable items in this build.")
        by_cat: dict[str, list[tuple[str, str]]] = {}
        for edition, category, detail in self.items:
            by_cat.setdefault(category, []).append((edition, detail))
        for category in sorted(by_cat):
            lines.append(f"## {category} ({len(by_cat[category])})")
            lines.append("")
            for edition, detail in by_cat[category]:
                lines.append(f"- `{edition}`: {detail}")
            lines.append("")
        path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------
# Facsimile resolution (no network at build time; endpoints documented in
# reader/TODO.md and verified out-of-band).
# ---------------------------------------------------------------------------

def iiif3_archive(path_after_download: str) -> dict:
    enc = quote(path_after_download, safe="")
    base = f"https://iiif.archive.org/image/iiif/3/{enc}"
    return {"kind": "iiif", "info": f"{base}/info.json",
            "direct": f"{base}/full/max/0/default.jpg"}


def resolve_local_facs(facs: str, tei_path: Path, report: Report, edition_key: str) -> dict | None:
    """Resolve one repository-local facsimile without allowing path escape."""
    record = FACSIMILES.get((tei_path.resolve().as_posix(), facs), {})
    url = record.get("url")
    if url and url.startswith(("https://", "http://", "facsimiles/")):
        return {"kind": "image", "url": url}
    report.add(edition_key, "facsimile unavailable", facs)
    return None


def resolve_facs(cfg: dict, facs: str, tei_path: Path, report: Report) -> dict | None:
    mode = cfg["facs"]
    if mode == "none":
        return None
    if not facs:
        report.add(cfg["key"], "pb without @facs", "page break missing @facs")
        return None
    if mode == "sprengel1829":
        parsed = urlparse(facs)
        if parsed.netloc == "archive.org" and parsed.path.startswith("/download/"):
            return iiif3_archive(unquote(parsed.path[len("/download/"):]))
        m = re.search(r"page-(\d+)\.png$", facs)
        if not m:
            report.add(cfg["key"], "unrecognized facs", facs)
            return None
        leaf = m.group(1).zfill(4)
        return iiif3_archive(
            f"b23982500_0001/b23982500_0001_jp2.zip/b23982500_0001_jp2/b23982500_0001_{leaf}.jp2"
        )
    if mode == "archive-download":
        parsed = urlparse(facs)
        if not parsed.scheme and not parsed.netloc:
            return resolve_local_facs(facs, tei_path, report, cfg["key"])
        if parsed.netloc != "archive.org" or not parsed.path.startswith("/download/"):
            report.add(cfg["key"], "unrecognized facs", facs)
            return None
        path = unquote(parsed.path[len("/download/"):])
        return iiif3_archive(path)
    if mode == "heidelberg":
        basename = unquote(urlparse(facs).path).rsplit("/", 1)[-1]
        ident = quote(f"berendes1902:{basename}", safe="")
        base = f"https://digi.ub.uni-heidelberg.de/iiif/2/{ident}"
        return {"kind": "iiif", "info": f"{base}/info.json", "direct": facs}
    if mode == "bbaw":
        m = re.search(r"(Vol\d_Lib_[IV_]+)/png/Vol\d_p(\d+)\.png$", facs)
        if not m or m.group(1) not in BBAW_VOLUMES:
            report.add(cfg["key"], "unrecognized facs", facs)
            return None
        fn = f"/silo10/cmg/{BBAW_VOLUMES[m.group(1)]}/"
        pn = int(m.group(2))
        return {"kind": "image",
                "url": f"https://digilib.bbaw.de/digilib/Scaler?fn={fn}&pn={pn}&dw=1800"}
    if mode == "local":
        return resolve_local_facs(facs, tei_path, report, cfg["key"])
    if mode == "iiif-image":
        # @facs is an IIIF Image API request (…/IDENTIFIER/full/max/0/default.jpg)
        m = re.match(r"(https://[^?#]+?)/full/[^/]+/0/default\.(?:jpg|png)$", facs)
        if not m:
            report.add(cfg["key"], "unrecognized facs", facs)
            return None
        return {"kind": "iiif", "info": f"{m.group(1)}/info.json", "direct": facs}
    if mode == "archive-runs":
        # @facs is a scan reference (#scan-NNNN) of the copy transcribed; the image is the same printed page
        # in an Internet Archive scan, at the leaf counted along its run (cfg["facs_runs"])
        m = re.fullmatch(r"#scan-(\d{4})", facs)
        leaf = int(m.group(1)) if m else -1
        for first, last, item, at in cfg["facs_runs"]:
            if first <= leaf <= last:
                n = at + leaf - first
                return iiif3_archive(f"{item}/{item}_jp2.zip/{item}_jp2/{item}_{n:04d}.jp2")
        report.add(cfg["key"], "unrecognized facs", facs)
        return None
    if mode == "site":
        # @facs is a scan reference (#scan-NNNN); the image is published with the site
        m = re.fullmatch(r"#scan-(\d{4})", facs)
        if not m:
            report.add(cfg["key"], "unrecognized facs", facs)
            return None
        return {"kind": "image", "url": f"{cfg['facs_dir']}/{m.group(1)}.jpg"}
    report.add(cfg["key"], "unknown facs mode", mode)
    return None


# ---------------------------------------------------------------------------
# TEI -> HTML
# ---------------------------------------------------------------------------

class ChapterRenderer:
    """Renders one chapter div to HTML, accumulating book-level side tables
    (lifted footnotes, apparatus entries) and the chapter's page list."""

    def __init__(self, cfg: dict, tei_path: Path, witnesses: dict[str, str],
                 report: Report,
                 stand_off_apps: dict[str, list[ET.Element]] | None = None,
                 body_apparatus: dict | None = None) -> None:
        self.cfg = cfg
        self.tei_path = tei_path
        self.witnesses = witnesses
        self.report = report
        self.notes: dict[str, str] = {}
        self.apps: dict[str, str] = {}
        self.app_counter = 0
        self.stand_off_apps = stand_off_apps or {}
        self.body_apparatus = body_apparatus or {"open": {}, "close": {}, "mark": {}}
        self.glyphs: dict[str, tuple[str, str]] = {}
        self.recensions: dict[str, list[list[tuple[ET.Element, ET.Element | None, int]]]] = {}
        self._page_records: dict[ET.Element, dict] = {}
        # per-chapter state
        self.pages: list[dict] = []
        self.note_ids: list[str] = []
        self.ref_note_ids: list[str] = []
        self.sigla: list[str] = []
        self._bracketed_chapter = False
        self._track_running_text = True
        self._last_running_text: tuple[list[str], int] | None = None
        self._pending_page_break: (
            tuple[list[str], int, tuple[list[str], int] | None] | None
        ) = None

    # -- helpers ------------------------------------------------------------

    def _wit_html(self, tokens: str) -> str:
        parts = []
        for token in (tokens or "").split():
            ident = token.lstrip("#")
            desc = self.witnesses.get(ident)
            if desc:
                parts.append(f'<abbr title="{esc(desc)}">{esc(ident)}</abbr>')
            else:
                parts.append(esc(ident))
                self.report.add(self.cfg["key"], "unresolved siglum", token)
        return " ".join(parts)

    def _rstrip_out(self, out: list[str]) -> None:
        while out and not out[-1]:
            out.pop()
        if out:
            out[-1] = out[-1].rstrip()
            if not out[-1]:
                self._rstrip_out(out)

    def _append_text(self, out: list[str], value: str) -> None:
        """Append escaped TEI text and remember its position in the reading text.

        The remembered position deliberately survives intervening page furniture.
        A ``break="no"`` line can therefore mark the printed hyphen at the end of
        the preceding page even when ``pb``, ``fw``, and paragraph tags separate
        the two word fragments in the generated HTML.
        """
        rendered = esc(squash(value))
        out.append(rendered)
        if self._track_running_text and rendered.strip():
            self._last_running_text = (out, len(out) - 1)
            # Any real reading text after a page marker means that marker is
            # not the bridge to a later ``lb[@break='no']``.
            if (
                self._pending_page_break is not None
                and self._pending_page_break[0] is out
            ):
                self._pending_page_break = None

    def _mark_no_break_page_bridge(self, out: list[str]) -> bool:
        """Mark a ``pb`` crossed by the current explicit no-break milestone.

        Page furniture is rendered without changing ``_last_running_text``.
        Consequently the saved positions prove that no intervening reading
        text occurred; no lexical join is guessed here.  Whitespace emitted
        around the hidden furniture is removed so the two word fragments are
        adjacent in default reading mode.
        """
        pending = self._pending_page_break
        current = self._last_running_text
        self._pending_page_break = None
        if pending is None or current is None:
            return False
        pending_out, page_index, preceding = pending
        if (
            pending_out is not out
            or preceding is None
            or preceding[0] is not out
            or current[0] is not out
            or preceding[1] != current[1]
        ):
            return False
        marker = out[page_index]
        if 'class="pb"' not in marker:
            return False
        out[page_index] = marker.strip().replace(
            'class="pb"', 'class="pb nobreak-bridge"', 1
        )
        for index in range(current[1] + 1, len(out)):
            if index != page_index and not out[index].strip():
                out[index] = ""
        return True

    def _render_children_untracked(self, el: ET.Element, out: list[str]) -> None:
        """Render non-reading material without displacing the last text token."""
        previous_tracking = self._track_running_text
        previous_text = self._last_running_text
        self._track_running_text = False
        try:
            self.render_children(el, out)
        finally:
            self._track_running_text = previous_tracking
            self._last_running_text = previous_text

    def _render_children_isolated(self, el: ET.Element, out: list[str]) -> None:
        """Render a separate reading-text layer, then restore the outer layer."""
        previous_tracking = self._track_running_text
        previous_text = self._last_running_text
        self._track_running_text = True
        self._last_running_text = None
        try:
            self.render_children(el, out)
        finally:
            self._track_running_text = previous_tracking
            self._last_running_text = previous_text

    def _mark_token_hyphen(self, out: list[str], index: int) -> bool:
        if 'class="eol-hyphen"' in out[index]:
            return False
        trailing_hyphen = re.compile(
            rf"([{''.join(re.escape(value) for value in HYPHENS)}])"
            r"((?:</[^>]+>\s*)*)$"
        )
        value = out[index]
        match = trailing_hyphen.search(value)
        if not match:
            return False
        out[index] = (
            value[:match.start()]
            + f'<span class="eol-hyphen">{match.group(1)}</span>'
            + match.group(2)
        )
        return True

    def _mark_trailing_line_hyphen(self, out: list[str]) -> bool:
        """Wrap the last visible hyphen, looking through inline closing tags.

        A printed split can end inside ``hi`` (for example italic
        ``tenuifo-``), so the immediately preceding HTML token may be
        ``</em>`` rather than the text token itself.
        """
        closing_tag = re.compile(r"^</[^>]+>$")
        for index in range(len(out) - 1, -1, -1):
            value = out[index]
            if not value:
                continue
            if self._mark_token_hyphen(out, index):
                return True
            if closing_tag.fullmatch(value.strip()):
                continue
            break
        if self._last_running_text is not None:
            text_out, index = self._last_running_text
            if text_out is out and 0 <= index < len(out):
                return self._mark_token_hyphen(out, index)
        return False

    def _page_record(self, el: ET.Element) -> dict:
        if el not in self._page_records:
            self._page_records[el] = {
                "n": el.get("n", ""),
                "facs": resolve_facs(
                    self.cfg, el.get("facs", ""), self.tei_path, self.report
                ),
            }
        return dict(self._page_records[el])

    # -- element dispatch ---------------------------------------------------

    def render_children(self, el: ET.Element, out: list[str]) -> None:
        if el.text:
            self._append_text(out, el.text)
        children = list(el)
        i = 0
        while i < len(children):
            child = children[i]
            self.render_element(child, out)
            if child.tail:
                tail = child.tail
                if local_name(child.tag) == "lb" and child.get("break") == "no":
                    tail = tail.lstrip()
                if tail:
                    self._append_text(out, tail)
            i += 1

    def render_element(self, el: ET.Element, out: list[str]) -> None:
        name = local_name(el.tag)
        handler = getattr(self, f"el_{name}", None)
        if handler is not None:
            handler(el, out)
            return
        tag_info = name + "".join(f"[@{k}={v}]" for k, v in el.attrib.items())
        self.report.add(self.cfg["key"], "unmapped element", tag_info)
        out.append(f'<span class="tei-unknown" data-tag="{esc(name)}">')
        self.render_children(el, out)
        out.append("</span>")

    def el_div(self, el: ET.Element, out: list[str]) -> None:
        if self.cfg.get("text_and_commentary") and el.get("n") in ("translation", "commentary"):
            if el.get("n") == "commentary":
                out.append('<section class="commentary author-commentary">'
                           '<span class="block-label">'
                           + ("Commentary" if self.cfg["lang"] == "eng" else "Commentarius") + '</span>')
            else:
                out.append('<section class="dioscorides-text">'
                           '<span class="block-label">Dioscorides</span>')
            self.render_children(el, out)
            out.append("</section>")
        elif el.get("type") == "commentary":
            out.append('<section class="commentary">')
            self.render_children(el, out)
            out.append("</section>")
        elif el.get("subtype") == "section":
            n = el.get("n", "")
            out.append(f'<section class="section" data-n="{esc(n)}">')
            self.render_children(el, out)
            out.append("</section>")
        else:
            out.append('<div class="tei-div">')
            self.render_children(el, out)
            out.append("</div>")

    def el_p(self, el: ET.Element, out: list[str]) -> None:
        classes = ["commentary"] if el.get("rend") == "commentary" else []
        if el.get("part") in ("I", "M", "F"):     # a paragraph split by a page break
            classes.append(f"part-{el.get('part')}")
        cls = " ".join(classes)
        out.append(f'<p class="{cls}">' if cls else "<p>")
        self.render_children(el, out)
        out.append("</p>")

    def _sigla(self, el: ET.Element, nid: str = "") -> None:
        """A list of sigla (codices, editions) belongs with the notes: the chapter's
        Notes section shows it first, so the running text is not interrupted."""
        inner: list[str] = []
        self._render_children_isolated(el, inner)
        self.sigla.append(f'<div class="siglorum" id="{esc(nid)}">{"".join(inner).strip()}</div>')

    def el_ptr(self, el: ET.Element, out: list[str]) -> None:
        if el.get("type") != "rv-line-key":
            self.render_children(el, out)

    def el_ab(self, el: ET.Element, out: list[str]) -> None:
        if self.cfg["key"] == "wellmann1906" and el.get("type") == "recension":
            return  # rendered once, under the chapter named by @corresp
        if el.get("subtype") == "siglorum" or el.get("type") == "siglorum":
            self._sigla(el, xml_id(el))
            return
        ab_type = el.get("subtype") or el.get("type") or "ab"
        out.append(f'<div class="tei-ab tei-ab-{esc(ab_type)}">')
        self.render_children(el, out)
        out.append("</div>")

    def el_head(self, el: ET.Element, out: list[str]) -> None:
        if self._bracketed_chapter:
            return
        out.append('<h3 class="chapter-head">')
        self.render_children(el, out)
        out.append("</h3>")

    def el_seg(self, el: ET.Element, out: list[str]) -> None:
        seg_type = el.get("type", "seg")
        out.append(f'<span class="seg-{esc(seg_type)}">')
        self.render_children(el, out)
        out.append("</span>")

    def el_foreign(self, el: ET.Element, out: list[str]) -> None:
        lang = el.get(f"{XML}lang", "")
        cls = "foreign grc" if lang == "grc" else "foreign"
        out.append(f'<span class="{cls}" lang="{esc(lang)}">')
        self.render_children(el, out)
        out.append("</span>")

    def el_del(self, el: ET.Element, out: list[str]) -> None:
        if el.get("rend") == "brackets":
            out.append('<span class="tei-del-brackets">[')
            self.render_children(el, out)
            out.append("]</span>")
            return
        out.append("<del>")
        self.render_children(el, out)
        out.append("</del>")

    def el_supplied(self, el: ET.Element, out: list[str]) -> None:
        out.append('<span class="tei-supplied" title="supplied by the editor">⟨')
        self.render_children(el, out)
        out.append("⟩</span>")

    def el_surplus(self, el: ET.Element, out: list[str]) -> None:
        out.append('<span class="tei-surplus" title="deleted by the editor">[')
        self.render_children(el, out)
        out.append("]</span>")

    def el_hi(self, el: ET.Element, out: list[str]) -> None:
        rend = el.get("rend", "")
        tag = {"italic": "em", "bold": "strong"}.get(rend)
        out.append(f"<{tag}>" if tag else f'<span class="hi" data-rend="{esc(rend)}">')
        self.render_children(el, out)
        out.append(f"</{tag}>" if tag else "</span>")

    def el_choice(self, el: ET.Element, out: list[str]) -> None:
        """<choice><sic/><corr/></choice>: the text as printed, the correction on hover."""
        sic = el.find(f"{TEI}sic")
        corr = el.find(f"{TEI}corr")
        if sic is None:
            self.render_children(el, out)
            return
        recte = norm_space("".join(corr.itertext())) if corr is not None else ""
        # a correction the author made himself (corr/@source → his errata) is labelled as his
        errata = corr is not None and (corr.get("source") or "").startswith("#")
        who = "author's errata" if errata else "recte"
        if not norm_space("".join(sic.itertext())) and corr is not None:
            # nothing printed: an addition (e.g. from the errata) is shown, marked as added
            out.append(f'<span class="sic-add" title="added from the {esc(who)}: {esc(recte)}">⟨')
            self.render_children(corr, out)
            out.append("⟩</span>")
            return
        title = f' title="{esc(who)}: {esc(recte)}" data-corr="{esc(recte)}"' if recte else ""
        out.append(f'<span class="sic{" sic-errata" if errata else ""}"{title}>')
        self.render_children(sic, out)
        out.append("</span>")

    def el_sic(self, el: ET.Element, out: list[str]) -> None:
        out.append('<span class="sic">')
        self.render_children(el, out)
        out.append("</span>")

    def el_label(self, el: ET.Element, out: list[str]) -> None:
        out.append('<span class="tei-label margin-label" data-place="margin">'
                   if el.get("place") == "margin" else '<span class="tei-label">')
        self.render_children(el, out)
        out.append("</span>")

    def el_num(self, el: ET.Element, out: list[str]) -> None:
        num_type = el.get("type", "num")
        out.append(f'<span class="tei-num tei-num-{esc(num_type)}">')
        self.render_children(el, out)
        out.append("</span>")

    def el_expan(self, el: ET.Element, out: list[str]) -> None:
        out.append('<span class="expan">')
        self.render_children(el, out)
        out.append("</span>")

    def el_ex(self, el: ET.Element, out: list[str]) -> None:
        # letters supplied in expanding an abbreviation
        out.append('<span class="ex">')
        self.render_children(el, out)
        out.append("</span>")

    def el_unclear(self, el: ET.Element, out: list[str]) -> None:
        out.append('<span class="unclear" title="uncertain reading">')
        self.render_children(el, out)
        out.append("</span>")

    def el_gap(self, el: ET.Element, out: list[str]) -> None:
        out.append('<span class="gap" title="illegible">[…]</span>')

    def el_add(self, el: ET.Element, out: list[str]) -> None:
        # letters the print sets above the line (Dioscorides Longobardus)
        out.append(f'<span class="tei-add" data-place="{esc(el.get("place", ""))}">')
        self.render_children(el, out)
        out.append("</span>")

    def el_g(self, el: ET.Element, out: list[str]) -> None:
        # a printed sign (ϑ for the ti ligature, ζ for the uncia): part of the word it stands in. An empty <g> points at a
        # glyph its header declares (Wellmann's measure signs: <g ref="#ounce"/>); it shows the glyph's declared
        # character, and its name on hover. Before 0.18.1 such signs were not shown at all.
        glyph = self.glyphs.get((el.get("ref") or "").lstrip("#")) if not (el.text or len(el)) else None
        if glyph:
            out.append(f'<span class="tei-g tei-sign" title="{esc(glyph[1])}">{esc(glyph[0])}</span>')
            return
        out.append('<span class="tei-g">')
        self.render_children(el, out)
        out.append("</span>")

    def el_cb(self, el: ET.Element, out: list[str]) -> None:
        out.append('<span class="cb"></span>')

    def el_figure(self, el: ET.Element, out: list[str]) -> None:
        head = el.find(f"{TEI}head")
        caption = element_reading_text(head) if head is not None else ""
        out.append(f'<span class="figure" title="woodcut">❦ {esc(caption)}</span>' if caption
                   else '<span class="figure" title="woodcut">❦</span>')

    def el_lb(self, el: ET.Element, out: list[str]) -> None:
        n = el.get("n", "")
        broken = el.get("break") == "no"
        if broken:
            self._mark_no_break_page_bridge(out)
        else:
            self._pending_page_break = None
        self._rstrip_out(out)
        if broken:
            self._mark_trailing_line_hyphen(out)
        self._last_running_text = None
        show = ""
        try:
            if n and int(n) % 5 == 0:
                show = ' data-show="1"'
        except ValueError:
            pass
        cls = "lb nobreak" if broken else "lb"
        out.append(f'<span class="{cls}" data-n="{esc(n)}"{show}></span>')
        if not broken:
            out.append(" ")
        self._body_apparatus_at(el, out)

    def el_pb(self, el: ET.Element, out: list[str]) -> None:
        idx = len(self.pages)
        page = self._page_record(el)
        self.pages.append(page)
        marker_index = len(out)
        out.append(
            f' <a class="pb" href="#" data-page="{idx}" '
            f'title="printed page {esc(page["n"])}">p.&nbsp;{esc(page["n"])}</a> '
        )
        self._pending_page_break = (
            out,
            marker_index,
            self._last_running_text,
        )

    def el_fw(self, el: ET.Element, out: list[str]) -> None:
        fw_type = el.get("type", "")
        out.append(f'<span class="fw fw-{esc(fw_type)}">')
        self._render_children_untracked(el, out)
        out.append("</span>")

    def el_ref(self, el: ET.Element, out: list[str]) -> None:
        if el.get("type") == "footnote-ref":
            target = (el.get("target") or "").lstrip("#")
            if target:
                self.ref_note_ids.append(target)
            rid = xml_id(el)
            text = norm_space("".join(el.itertext()))
            out.append(
                f'<a class="fnref" href="#" id="{esc(rid)}" data-note="{esc(target)}">'
                f"<sup>{esc(text)}</sup></a>"
            )
        else:
            out.append('<span class="tei-ref">')
            self.render_children(el, out)
            out.append("</span>")

    def el_note(self, el: ET.Element, out: list[str]) -> None:
        note_type = el.get("type", "")
        nid = xml_id(el)
        if note_type == "footnote":
            key, body = self._footnote(el)
            if not self.cfg["anchored_notes"]:
                out.append(f'<span class="note-block" id="{esc(nid)}">{body}</span>')
        elif note_type == "siglorum":
            self._sigla(el, nid)
        elif note_type in ("apparatus", "parallels"):
            # the apparatus printed at the foot of a page, already sorted to its chapter: listed
            # with the chapter's notes, under the page it stands on
            inner: list[str] = []
            self._render_children_isolated(el, inner)
            page = self.pages[-1]["n"] if self.pages else ""
            label = f"app. p. {page}" if page else "app."
            key = nid or f"note-{self.cfg['key']}-{len(self.notes)}"
            self.notes[key] = f'<span class="note-n">{esc(label)}</span> ' + "".join(inner).strip()
            self.note_ids.append(key)
        elif note_type == "folio":
            # the manuscript's folio and column, printed in the margin or in the line
            out.append(f'<span class="note-folio" data-place="{esc(el.get("place", ""))}">')
            self._render_children_untracked(el, out)
            out.append("</span>")
        elif note_type in ("marginal", "lemma") and (self.cfg.get("text_and_commentary")
                                                      or self.cfg.get("marginal_notes")):
            out.append(f'<span class="note-{note_type}">')
            self._render_children_untracked(el, out)
            out.append("</span>")
        elif note_type == "translator":
            # the machine translator's doubt: a marker, the note on hover, outside the reading text
            text = norm_space("".join(el.itertext()))
            out.append(f'<span class="tr-note" title="Translator: {esc(text)}">⚑</span>')
        else:
            out.append('<span class="note-inline">')
            self.render_children(el, out)
            out.append("</span>")

    def _footnote(self, el: ET.Element) -> tuple[str, str]:
        """Register one footnote and return its side-table key and rendered body."""
        inner: list[str] = []
        self._render_children_isolated(el, inner)
        n = el.get("n", "")
        body = f'<span class="note-n">{esc(n)}</span> ' if n else ""
        body += "".join(inner).strip()
        nid = xml_id(el)
        key = nid or f"note-{self.cfg['key']}-{len(self.notes)}"
        if self.cfg["anchored_notes"]:
            if not nid:
                self.report.add(
                    self.cfg["key"],
                    "footnote without xml:id",
                    norm_space("".join(el.itertext()))[:80],
                )
            self.notes[key] = body
            self.note_ids.append(key)
            if not el.get("corresp"):
                self.report.add(
                    self.cfg["key"], "footnote without corresp anchor", key
                )
        return key, body

    def _register_app(self, el: ET.Element) -> tuple[str, str, str]:
        """Add an apparatus popover entry and return its id, register, and lemma."""
        self.app_counter += 1
        app_id = f"app-{self.app_counter}"
        register = "testimonia" if el.get("type") == "testimonia" else "crit"
        lem = el.find(f"{TEI}lem")
        lem_out: list[str] = []
        if lem is not None:
            self._render_children_isolated(lem, lem_out)
        lem_html = "".join(lem_out).strip()
        entry: list[str] = []
        if register == "testimonia":
            entry.append('<div class="app-register-label">Testimonia</div>')
        if lem is not None:
            wit = self._wit_html(" ".join(filter(None, [lem.get("wit"), lem.get("source")])))
            entry.append(
                '<div class="app-reading app-lem-line">'
                f'<span class="app-lem-text">{lem_html or "&nbsp;"}</span>'
                + (f' <span class="app-wit">{wit}</span>' if wit else "")
                + "</div>"
            )
        for child in el:
            cname = local_name(child.tag)
            if cname == "rdg":
                rdg_out: list[str] = []
                self._render_children_isolated(child, rdg_out)
                rdg_html = "".join(rdg_out).strip() or "<em>om.</em>"
                wit = self._wit_html(" ".join(filter(None, [child.get("wit"), child.get("source")])))
                entry.append(
                    f'<div class="app-reading"><span class="app-rdg">{rdg_html}</span>'
                    + (f' <span class="app-wit">{wit}</span>' if wit else "")
                    + "</div>"
                )
            elif cname == "note":
                note_out: list[str] = []
                self._render_children_isolated(child, note_out)
                entry.append(f'<div class="app-note">{"".join(note_out).strip()}</div>')
            elif cname == "lem":
                for sub in child:
                    if local_name(sub.tag) == "note":
                        note_out = []
                        self._render_children_isolated(sub, note_out)
                        entry.append(
                            f'<div class="app-note">{"".join(note_out).strip()}</div>'
                        )
        self.apps[app_id] = "".join(entry)
        return app_id, register, lem_html

    def el_app(self, el: ET.Element, out: list[str]) -> None:
        app_id, register, lem_html = self._register_app(el)
        display = lem_html if lem_html else f'<span class="app-empty">{APP_MARK}</span>'
        out.append(
            f'<span class="app app-{register}" data-app="{app_id}">{display}</span>'
        )
        if self._track_running_text:
            self._last_running_text = (out, len(out) - 1)

    def el_anchor(self, el: ET.Element, out: list[str]) -> None:
        for app in self.stand_off_apps.get(xml_id(el), []):
            app_id, register, _lem_html = self._register_app(app)
            out.append(
                f'<span class="app app-{register} app-standoff" '
                f'data-app="{app_id}">{APP_MARK}</span>'
            )
        self._body_apparatus_at(el, out)

    def _body_apparatus_at(self, el: ET.Element, out: list[str]) -> None:
        """The body apparatus at this anchor or line (collect_body_apparatus): lemma underlines it ends, marks, then
        lemma underlines it begins. A space before an underline's end stays outside it, so that a line break can
        still take it away."""
        apparatus = self.body_apparatus
        for _ in range(apparatus["close"].get(el, 0)):
            space = ""
            if out and out[-1] != out[-1].rstrip():
                space = out[-1][len(out[-1].rstrip()):]
                out[-1] = out[-1].rstrip()
            out.append("</span>" + space)
        for register, entries in apparatus["mark"].get(el, {}).items():
            app_id = self._register_printed(entries)
            out.append(f'<span class="app app-{register} app-standoff" data-app="{app_id}">{APP_MARK}</span>')
        for entries in apparatus["open"].get(el, []):
            app_id = self._register_printed(entries)
            out.append(f'<span class="app app-crit" data-app="{app_id}">')

    def _register_printed(self, entries: list) -> str:
        """Apparatus entries as printed, in one popover: each entry's lemma (the words of the text it is attached to,
        also where the print gives none) and the printed entry."""
        self.app_counter += 1
        app_id = f"app-{self.app_counter}"
        html: list[str] = []
        for register, lem, printed in entries:
            html.append('<div class="app-entry">')
            if register == "testimonia":
                html.append('<div class="app-register-label">Testimonia</div>')
            if lem is not None:
                lem_out: list[str] = []
                self._render_children_isolated(lem, lem_out)
                if lem_html := "".join(lem_out).strip():
                    html.append(f'<div class="app-reading app-lem-line"><span class="app-lem-text">{lem_html}</span></div>')
            printed_out: list[str] = []
            self._render_children_isolated(printed, printed_out)
            html.append(f'<div class="app-printed">{"".join(printed_out).strip()}</div></div>')
        self.apps[app_id] = "".join(html)
        return app_id

    def el_lem(self, el: ET.Element, out: list[str]) -> None:  # only via el_app
        self.render_children(el, out)

    def el_rdg(self, el: ET.Element, out: list[str]) -> None:  # only via el_app
        self.render_children(el, out)

    def el_milestone(self, el: ET.Element, out: list[str]) -> None:
        unit = el.get("unit", "")
        out.append(f'<span class="milestone" data-unit="{esc(unit)}"></span>')

    # -- entry point ----------------------------------------------------------

    def render_chapter(self, div: ET.Element,
                       entry_pb: ET.Element | None = None) -> dict:
        self._track_running_text = True
        self._last_running_text = None
        self._pending_page_break = None
        self.pages = []
        if entry_pb is not None:
            inherited = self._page_record(entry_pb)
            inherited["inherited"] = True
            self.pages.append(inherited)
        self.note_ids = []
        self.ref_note_ids = []
        self.sigla = []
        out: list[str] = []
        n = div.get("n", "")
        cid = xml_id(div)
        out.append(f'<div class="chapter" data-n="{esc(n)}" id="{esc(cid)}">')
        bracketed = self.cfg["key"] == "wellmann1906" and is_bracketed_rv(div)
        self._bracketed_chapter = bracketed
        bracket_body = bracketed and div.get("rend") == "bracketed"
        if bracketed:
            out.append(f'<h3 class="chapter-head">[{esc(n.replace("RV", " RV"))}]</h3>')
        if bracket_body:
            out.append('<div class="tei-rv-bracketed"><span class="rv-bracket">[</span>')
        self.render_children(div, out)
        if bracket_body:
            out.append('<span class="rv-bracket">]</span></div>')
        for group in self.recensions.get(cid, []):
            out.append('<div class="tei-recension">')
            self._last_running_text = None
            self._pending_page_break = None
            for position, (segment, page, index) in enumerate(group):
                if position == 0:
                    ptr = segment.find(f"{TEI}ptr[@type='rv-line-key']")
                    label = ptr.get("n", "") if ptr is not None else segment.get("n", "")
                    if label:
                        subtype = segment.get("subtype", "")
                        label = label.removesuffix(subtype).strip() if subtype else label
                        out.append(f'<span class="rv-label">{esc(label)} {esc(subtype)}</span> ')
                out.append(f'<span class="rv-segment" data-rv-segment="{index}">')
                if page is not None:
                    self.el_pb(page, out)
                brackets = segment.get("rend") == "bracketed"
                if brackets:
                    out.append('<span class="tei-rv-bracketed"><span class="rv-bracket">[</span>')
                self.render_children(segment, out)
                if brackets:
                    out.append('<span class="rv-bracket">]</span></span>')
                out.append('</span>')
            out.append('</div>')
        out.append("</div>")
        return {
            "id": cid,
            "html": "".join(out),
            "pages": self.pages,
            "noteIds": self.note_ids,
            "refNoteIds": self.ref_note_ids,
            "sigla": self.sigla,
        }


# ---------------------------------------------------------------------------
# Per-edition build
# ---------------------------------------------------------------------------

def load_chapter_table() -> dict[str, dict[str, str]]:
    table: dict[str, dict[str, str]] = {}
    with CHAPTER_TABLE.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            table[row["n"]] = row
    return table


def load_witnesses(root: ET.Element) -> dict[str, str]:
    witnesses: dict[str, str] = {}
    for el in root.iter():
        if local_name(el.tag) in {"witness", "bibl"}:
            ident = xml_id(el)
            if ident:
                text = norm_space("".join(el.itertext()))
                witnesses.setdefault(ident, text)
    return witnesses


def collect_stand_off_apps(root: ET.Element, stream: ET.Element,
                           cfg: dict, report: Report) -> dict[str, list[ET.Element]]:
    """Index stand-off apparatus entries by each body start anchor they target."""
    body_anchors = {
        xml_id(anchor)
        for anchor in stream.iter(f"{TEI}anchor")
        if xml_id(anchor)
    }
    by_anchor: dict[str, list[ET.Element]] = {}
    for stand_off in root.findall(f"{TEI}standOff"):
        for list_app in stand_off.iter(f"{TEI}listApp"):
            for app in list_app.findall(f"{TEI}app"):
                label = xml_id(app) or "unidentified app"
                pointers = app.findall(f"{TEI}ptr")
                has_range = "from" in app.attrib or "to" in app.attrib
                if has_range:
                    if pointers or not app.get("from") or not app.get("to"):
                        report.add(cfg["key"], "stand-off apparatus", f"incomplete or mixed range on {label}")
                        continue
                    tokens = [app.get("from"), app.get("to")]
                else:
                    if len(pointers) != 1:
                        report.add(cfg["key"], "stand-off apparatus", f"expected one nonempty ptr on {label}")
                        continue
                    tokens = (pointers[0].get("target") or "").split()
                    if not tokens or len(tokens) % 2:
                        report.add(cfg["key"], "stand-off apparatus", f"incomplete ptr target pairs on {label}")
                        continue
                invalid = False
                for target in tokens:
                    anchor_id = target[1:] if target.startswith("#") else ""
                    if not anchor_id or anchor_id not in body_anchors:
                        report.add(
                            cfg["key"], "stand-off apparatus",
                            f"range endpoint is not a body anchor on {label}: {target or '(missing)'}",
                        )
                        invalid = True
                if not invalid:
                    for target in tokens[::2]:
                        by_anchor.setdefault(target[1:], []).append(app)
    return by_anchor


APPARATUS_DIVS = {"criticus": "crit", "fontium": "testimonia"}
# The mark of an apparatus entry not shown by underlining its lemma: a sign no edition prints (Wellmann prints † as a
# crux; °, *, ‖, § and ‡ occur in the texts), and one the usual Greek and Latin fonts have (Sean, 2026-12-11).
APP_MARK = "◦"
SPLIT_PART = re.compile(r"(?:-fix\d+)?-[sc]\d+$")


Entry = tuple[str, "ET.Element | None", ET.Element]          # register, lem or None, printed note


def collect_body_apparatus(root: ET.Element, stream: ET.Element, cfg: dict, report: Report) -> dict:
    """The apparatus kept beside the text in divisions of the body, div[@type="apparatus"] (Wellmann since
    edition-workbench's apparatus round 8, 9 October 2026; stand-off apparatus is collect_stand_off_apps): the
    criticus's app, attached by @from to an anchor in the text (or to its line where the lemma could not be placed),
    and the fontium's note[@type="parallel"], whose @target is a line. Synonyma divisions are empty.

    An entry is shown as printed: its note[@type="printed"], the printed entry moved unchanged, under its lemma. What
    the producer derived from it (readings, witnesses, references) and its review notes (flags, placement reasons and
    the like) are not shown. A part of a split entry (@corresp, or its id: the entry's id with -s2, -c3, -fix6-c2)
    without printed text of its own shows its entry's; one without an anchor goes where its entry goes. An entry with
    no anchor at all goes to its printed line (@n) in its chapter (the division's @n, book-chapter) where exactly one
    line of the chapter has that number. One that still cannot be placed is reported, not fatal: the text is complete
    without it.

    A criticus entry whose two anchors are in one element underlines its lemma, the words between them (entries with
    the same lemma share one underline); where lemmata cross (one begins inside another and ends after it), the later
    one keeps a mark (APP_MARK) at its first anchor instead, as do entries placed at a line, the fontium's and those whose anchors
    are in different elements. Entries marked at one place share one mark per register.

    Returns {"open": {first anchor: [[entries], ...] outermost first}, "close": {last anchor: count},
    "mark": {anchor or line: {register: [entries]}}}; an entry is (register, lem or None, printed note)."""
    body = root.find(f"{TEI}text/{TEI}body")
    if body is None:
        return {}
    places = {xml_id(el): el for el in stream.iter() if local_name(el.tag) in ("anchor", "lb") and xml_id(el)}
    lines: dict[tuple[str, str], list[ET.Element]] = {}
    for book in stream.findall(f"{TEI}div"):
        for chapter in book.findall(f"{TEI}div"):
            for lb in chapter.iter(f"{TEI}lb"):
                lines.setdefault((f"{book.get('n')}-{chapter.get('n')}", lb.get("n", "")), []).append(lb)
    entries: list[tuple[str, ET.Element, str]] = []
    for div in body.findall(f"{TEI}div"):
        register = APPARATUS_DIVS.get(div.get("subtype", "")) if div.get("type") == "apparatus" else None
        if register == "crit":
            entries.extend((register, app, div.get("n", "")) for app in div.iter(f"{TEI}app"))
        elif register == "testimonia":
            parallels = [note for note in div.iter(f"{TEI}note") if note.get("type") == "parallel"]
            nested = {id(inner) for note in parallels for inner in note.iter(f"{TEI}note") if inner is not note}
            entries.extend((register, note, div.get("n", "")) for note in parallels if id(note) not in nested)
    by_id = {xml_id(el): el for _, el, _ in entries if xml_id(el)}

    def main_of(el: ET.Element) -> ET.Element | None:
        ident = xml_id(el)
        for key in ((el.get("corresp") or "").lstrip("#"), SPLIT_PART.sub("", ident),
                    re.sub(r"-[sc]\d+$", "", ident)):
            if key and key != ident and key in by_id:
                return by_id[key]
        return None

    def chain(el: ET.Element) -> list[ET.Element]:
        """The entry and the entries it is part of (a part of a part: -s2-fix7-c3, -s2, the entry)."""
        found = [el]
        while len(found) < 5 and (main := main_of(found[-1])) is not None and main not in found:
            found.append(main)
        return found

    def anchor_of(el: ET.Element) -> ET.Element | None:
        return places.get((el.get("from") or el.get("target") or "").lstrip("#"))

    placed: list[tuple[ET.Element, ET.Element | None, Entry]] = []
    for register, el, chapter in entries:
        label = xml_id(el) or "unidentified entry"
        entry_chain = chain(el)
        printed = next((p for e in entry_chain if (p := e.find(f"{TEI}note[@type='printed']")) is not None), None)
        if printed is None:
            report.add(cfg["key"], "apparatus entry without printed text", label)
            continue
        place = next((a for e in entry_chain if (a := anchor_of(e)) is not None), None)
        if place is None and not (el.get("from") or el.get("target")):
            candidates = lines.get((chapter, el.get("n", "")), [])
            place = candidates[0] if len(candidates) == 1 else None
        if place is None:
            report.add(cfg["key"], "apparatus entry not placed",
                       f"{label}: {el.get('from') or el.get('target') or 'no anchor, line ' + el.get('n', '?')}")
            continue
        lem = el.find(f"{TEI}lem") if local_name(el.tag) == "app" else None
        own_end = places.get((el.get("to") or "").lstrip("#")) if place is anchor_of(el) else None
        placed.append((place, own_end, (register, lem, printed)))

    parent = {child: element for element in stream.iter() for child in element}
    index = {child: i for element in stream.iter() for i, child in enumerate(element)}
    spans: dict[ET.Element, dict[tuple[int, int], list]] = {}
    ends: dict[tuple[ET.Element, int], ET.Element] = {}
    result: dict = {"open": {}, "close": {}, "mark": {}}

    def mark(place: ET.Element, entry: Entry) -> None:
        result["mark"].setdefault(place, {}).setdefault(entry[0], []).append(entry)

    for place, end, entry in placed:
        if (entry[0] == "crit" and end is not None and local_name(place.tag) == "anchor"
                and parent.get(place) is not None and parent.get(place) is parent.get(end)
                and index[place] < index[end]):
            key = (index[place], index[end])
            spans.setdefault(parent[place], {}).setdefault(key, []).append(entry)
            ends[(parent[place], key[0])] = place
            ends[(parent[place], key[1])] = end
        else:
            mark(place, entry)
    for element, ranges in spans.items():
        open_ends: list[int] = []
        for start, stop in sorted(ranges, key=lambda r: (r[0], -r[1])):
            while open_ends and open_ends[-1] < start:
                open_ends.pop()
            if open_ends and stop > open_ends[-1]:          # crosses a lemma already underlined
                for entry in ranges[(start, stop)]:
                    mark(ends[(element, start)], entry)
                continue
            open_ends.append(stop)
            result["open"].setdefault(ends[(element, start)], []).append(ranges[(start, stop)])
            result["close"][ends[(element, stop)]] = result["close"].get(ends[(element, stop)], 0) + 1
    return result


def glyph_map(root: ET.Element) -> dict[str, tuple[str, str]]:
    """{glyph id: (character, name)} from the header's charDecl: the standard mapping (else any), and the glyph's id as
    its name ("ounce", "metrological angle dot")."""
    glyphs = {}
    for glyph in root.iter(f"{TEI}glyph"):
        mappings = glyph.findall(f"{TEI}mapping")
        mapping = next((m for m in mappings if m.get("type") == "standard"), mappings[0] if mappings else None)
        if (ident := xml_id(glyph)) and mapping is not None and (mapping.text or "").strip():
            glyphs[ident] = (mapping.text.strip(), ident.replace("-", " "))
    return glyphs


def find_stream(root: ET.Element, cfg: dict, report: Report) -> ET.Element | None:
    body = root.find(f"{TEI}text/{TEI}body")
    if body is None:
        report.add(cfg["key"], "structure", "no text/body found")
        return None
    want = cfg["stream"]
    for div in body.findall(f"{TEI}div"):
        if div.get("type") != want["type"]:
            continue
        if "lang" in want and div.get(f"{XML}lang") != want["lang"]:
            continue
        return div
    report.add(cfg["key"], "structure", f"stream {want} not found")
    return None


def opens_with_page_break(div: ET.Element) -> bool:
    """True when a page milestone comes before any text of the division."""
    def first(el: ET.Element) -> bool | None:
        if el.tag == f"{TEI}pb":
            return True
        if isinstance(el.tag, str) and el.text and el.text.strip():
            return False
        for child in el:
            found = first(child)
            if found is not None:
                return found
            if child.tail and child.tail.strip():
                return False
        return None
    return first(div) is True


def chapter_entry_page_breaks(root: ET.Element) -> dict[ET.Element, ET.Element]:
    """Map each chapter to the page milestone active at chapter entry.

    A chapter that opens with its own page break starts on that page, so the
    page before it is not inherited (Sprengel 1829 praefatio starts on leaf 0033,
    not on the preceding page XXVIII)."""
    current_pb: ET.Element | None = None
    entry_pages: dict[ET.Element, ET.Element] = {}
    for el in root.iter():
        if el.tag == f"{TEI}pb":
            current_pb = el
        elif el.tag == f"{TEI}div" and (el.get("subtype") == "chapter" or
                                        el.get("type") in {"front_matter", "errata", "index"}):
            if current_pb is not None and not opens_with_page_break(el):
                entry_pages[el] = current_pb
    return entry_pages


def is_bracketed_rv(div: ET.Element) -> bool:
    return "RV" in div.get("n", "") and (div.get("rend") == "bracketed" or
        div.find(f'{TEI}ab[@type="recension"][@rend="bracketed"]') is not None)


def recension_groups(stream: ET.Element) -> dict:
    """Index physical segments by their semantic owner without changing the TEI."""
    chapters = {xml_id(div) for div in stream.iter(f"{TEI}div")
                if div.get("subtype") == "chapter"}
    groups: dict = {}
    active: dict = {}
    page = None
    index = 0
    for element in stream.iter():
        if element.tag == f"{TEI}pb":
            page = element
        if element.tag != f"{TEI}ab" or element.get("type") != "recension":
            continue
        owner = element.get("corresp", "").removeprefix("#")
        if owner not in chapters:
            raise ValueError(f"Recension has no chapter owner: {owner}")
        key = (owner, element.get("subtype"), element.get("n", ""))
        if element.get("part") in {"M", "F"}:
            if not element.get("n"):
                candidates = [k for k in active if k[:2] == key[:2]]
                if len(candidates) == 1:
                    key = candidates[0]
            if key not in active:
                raise ValueError(f"Recension continuation has no start: {key}")
            group = active[key]
        else:
            group = []
            groups.setdefault(owner, []).append(group)
            if element.get("part") == "I":
                active[key] = group
        group.append((element, page, index))
        index += 1
        if element.get("part") == "F":
            del active[key]
    if active:
        raise ValueError(f"Unfinished recension groups: {list(active)}")
    return groups


def chapter_label(cfg: dict, book_n: str, ch_n: str, div: ET.Element,
                  table: dict, report: Report) -> str | None:
    if cfg["key"] == "wellmann1906" and is_bracketed_rv(div):
        return f"[{ch_n.replace('RV', ' RV')}]"
    if ch_n == "praef":
        if book_n != "1":
            head = div.find(f"{TEI}head")
            if head is not None:
                label = norm_space("".join(head.itertext()))
                if label:
                    return label
        return "Praefatio"
    source = cfg["label_source"]
    if source.startswith("table:"):
        row = table.get(f"{book_n}.{ch_n}")
        if row:
            label = row.get(f"label_{source.split(':')[1]}", "").strip()
            if label:
                return normalize_reading_label(label)
    if source == "head" or source.startswith("table:"):
        head = div.find(f"{TEI}head")
        if head is not None:
            label = element_reading_text(head, bool(cfg.get("label_without_marks")))
            if label:
                return label
    # deterministic fallback: first words of the chapter body (notes excluded)
    words: list[str] = []
    for el in div.iter():
        if local_name(el.tag) in {"note", "fw", "head"}:
            continue
        if el.text:
            words.append(el.text)
        if len(" ".join(words)) > 120:
            break
    text = norm_space(" ".join(words))
    if not text:
        report.add(cfg["key"], "empty chapter label", f"{book_n}.{ch_n}")
        return None
    if len(text) > 60:
        text = text[:60].rsplit(" ", 1)[0] + "…"
    return text


def global_footnote_bodies(root: ET.Element, renderer: ChapterRenderer) -> dict[str, str]:
    """Render every addressable footnote once for cross-book ref resolution."""
    notes: dict[str, str] = {}
    for note in root.iter(f"{TEI}note"):
        if note.get("type") != "footnote":
            continue
        note_id = xml_id(note)
        if not note_id:
            continue
        inner: list[str] = []
        renderer.render_children(note, inner)
        n = note.get("n", "")
        body = f'<span class="note-n">{esc(n)}</span> ' if n else ""
        notes[note_id] = body + "".join(inner).strip()
    return notes


def build_edition(cfg: dict, table: dict, report: Report,
                  out_dir: Path = OUT_DIR) -> dict | None:
    tei_path = ROOT / cfg["tei_path"]
    # Bundle verification already checked this XML. Attribution is read before
    # includes expand the separate witness/reference libraries into the header.
    credits = extract_credits(ET.parse(tei_path).getroot())
    root = parse_tei(tei_path)
    if root is None:
        report.add(cfg["key"], "structure", f"cannot parse {cfg['tei_path']}")
        return None
    stream = find_stream(root, cfg, report)
    if stream is None:
        return None
    witnesses = load_witnesses(root)
    renderer_cfg = cfg
    if cfg["anchored_notes"] == "auto":
        renderer_cfg = {
            **cfg,
            "anchored_notes": any(
                ref.get("type") == "footnote-ref" for ref in stream.iter(f"{TEI}ref")
            ),
        }
    stand_off_apps = collect_stand_off_apps(root, stream, cfg, report)
    body_apparatus = collect_body_apparatus(root, stream, cfg, report)
    renderer = ChapterRenderer(
        renderer_cfg, tei_path, witnesses, report, stand_off_apps, body_apparatus
    )
    renderer.glyphs = glyph_map(root)
    if cfg["key"] == "wellmann1906":
        renderer.recensions = recension_groups(stream)
    global_notes = global_footnote_bodies(root, renderer)
    # Born-digital translations deliberately have no physical-page model.  Other
    # editions retain root-level inheritance because some TEIs place the active
    # page milestone immediately outside their selected text stream.
    entry_pages = {} if cfg["facs"] == "none" else chapter_entry_page_breaks(root)

    edition_out_dir = out_dir / cfg["key"]
    edition_out_dir.mkdir(parents=True, exist_ok=True)
    books_manifest: list[dict] = []
    chunks: list[tuple[Path, dict]] = []
    book_numbers: set[str] = set()

    def add_matter(location: str) -> None:
        from .matter import MatterRenderer
        container = root.find(f"{TEI}text/{TEI}{location}")
        if container is None:
            return
        sections = container.findall(f"{TEI}div")
        if not sections:
            return
        matter_renderer = MatterRenderer(
            renderer_cfg, tei_path, witnesses, report,
            routes=cfg.get('matter_routes'), index=cfg.get('reader_index'),
            errata=cfg.get('errata_lines') if cfg['lang'] == 'eng' else None,
        )
        chapters = {}
        chapter_list = []
        for number, section in enumerate(sections, 1):
            kind = section.get('type', '')
            key = 'matter' if kind == 'front_matter' else kind or str(number)
            if not re.fullmatch(r'[a-zA-Z0-9_-]+', key) or key in chapters:
                raise ValueError(f'Invalid or duplicate matter route: {location}.{key}')
            rendered = matter_renderer.render_chapter(section, entry_pages.get(section))
            label = {'front_matter': 'Preface / Introduction' if cfg['lang'] == 'eng' else 'Vorwort / Einleitung',
                     'errata': 'Corrections' if cfg['lang'] == 'eng' else 'Verbesserungen',
                     'index': 'Sachregister'}.get(kind)
            if not label:
                head = section.find(f'{TEI}head')
                label = element_reading_text(head) if head is not None else key
            rendered['label'] = label
            chapters[key] = rendered
            chapter_list.append({'n': key, 'label': label})
        chunks.append((edition_out_dir / f'book-{location}.json', {
            'edition': cfg['key'], 'book': location, 'chapters': chapters,
            'notes': dict(matter_renderer.notes), 'apps': dict(matter_renderer.apps),
        }))
        books_manifest.append({'n': location, 'label': 'Front matter' if location == 'front' else 'Back matter',
                               'chapters': chapter_list})

    if cfg.get('include_matter'):
        add_matter('front')

    for book in stream.findall(f"{TEI}div"):
        if book.get("subtype") != "book":
            if cfg.get("section_routes") and book.get("subtype") == "section" and book.get("n") in ("front", "back"):
                # the leaves before Book 1 (front) or after the last book (back): one route per section
                location = book.get("n")
                chapters, chapter_list = {}, []
                for section in book.findall(f"{TEI}div"):
                    sec_n = section.get("n", "")
                    if not re.fullmatch(r"[a-zA-Z0-9_-]+", sec_n) or sec_n in chapters:
                        raise ValueError(f"Invalid or duplicate {location} route in {cfg['key']}: {sec_n}")
                    rendered = renderer.render_chapter(section, entry_pages.get(section))
                    rendered["label"] = section_label(cfg, location, sec_n, section, table, report)
                    chapters[sec_n] = rendered
                    chapter_list.append({"n": sec_n, "label": rendered["label"]})
                chunks.append((edition_out_dir / f"book-{location}.json", {
                    "edition": cfg["key"], "book": location, "chapters": chapters,
                    "notes": dict(renderer.notes), "apps": dict(renderer.apps)}))
                renderer.notes.clear()
                renderer.apps.clear()
                books_manifest.append({"n": location, "label": "Front matter" if location == "front" else "Back matter",
                                       "chapters": chapter_list})
                continue
            report.add(cfg["key"], "structure",
                       f"non-book div under stream: {book.attrib}")
            continue
        book_n = book.get("n", "")
        if not re.fullmatch(r"[1-9][0-9]*", book_n):
            raise ValueError(f"Invalid book identifier for reader output: {book_n!r}")
        if book_n in book_numbers:
            raise ValueError(f"Duplicate book route in {cfg['key']}: {book_n}")
        book_numbers.add(book_n)
        chapters: dict[str, dict] = {}
        chapter_list: list[dict] = []
        for chapter in book.findall(f"{TEI}div"):
            if chapter.get("subtype") == "section" and cfg.get("section_routes"):
                pass                    # a book's preface or closing lines: routed by its own @n
            elif chapter.get("subtype") != "chapter":
                report.add(cfg["key"], "structure",
                           f"non-chapter div under book {book_n}: {chapter.attrib}")
                continue
            ch_n = chapter.get("n", "")
            if ch_n in chapters:
                raise ValueError(f"Duplicate chapter route in {cfg['key']}: {book_n}.{ch_n}")
            if not ch_n or "/" in ch_n or any(character.isspace() for character in ch_n):
                raise ValueError(f"Invalid chapter route in {cfg['key']}: {book_n}.{ch_n}")
            rendered = renderer.render_chapter(chapter, entry_pages.get(chapter))
            if heading := cfg.get("headings", {}).get(f"{book_n}.{ch_n}"):
                # a heading the reader supplies for navigation (the in-house English has none of its own)
                label = heading
                rendered["html"] = (f'<h3 class="chapter-head reader-head" title="Heading supplied by the reader for '
                                    f'navigation; not part of the translation">{esc(book_n)}.{esc(ch_n)} · {esc(heading)}'
                                    f'</h3>') + rendered["html"]
            elif chapter.get("subtype") == "section":
                label = section_label(cfg, book_n, ch_n, chapter, table, report)
            else:
                label = chapter_label(cfg, book_n, ch_n, chapter, table, report)
            rendered["label"] = label
            chapters[ch_n] = rendered
            chapter_list.append({"n": ch_n, "label": label, **({"recension": True}
                                if cfg["key"] == "wellmann1906" and is_bracketed_rv(chapter) else {})})
        chunk = {
            "edition": cfg["key"],
            "book": book_n,
            "chapters": chapters,
            "notes": dict(renderer.notes),
            "apps": dict(renderer.apps),
        }
        renderer.notes.clear()
        renderer.apps.clear()
        chunk_path = edition_out_dir / f"book-{book_n}.json"
        chunks.append((chunk_path, chunk))
        books_manifest.append({"n": book_n, "chapters": chapter_list})

    if cfg.get('include_matter'):
        add_matter('back')

    # A chapter's Notes are the notes its own marks cite, in citation order — not the notes
    # printed on its pages: a page's footnotes can belong to the chapter before or after
    # (Sprengel 1830 1.2 printed 31b–33 of 1.1 and lacked its own 35). Notes printed in a
    # chapter that no mark in the edition cites stay listed there, so nothing disappears.
    all_cited = {
        note_id
        for _, chunk in chunks
        for chapter in chunk["chapters"].values()
        for note_id in chapter.get("refNoteIds", [])
    }
    for chunk_path, chunk in chunks:
        referenced = set()
        for chapter in chunk["chapters"].values():
            cited = list(dict.fromkeys(chapter.pop("refNoteIds")))
            uncited = [n for n in chapter.get("noteIds", []) if n not in all_cited and n not in cited]
            chapter["noteIds"] = cited + uncited
            referenced.update(cited)
        for note_id in sorted(referenced):
            body = global_notes.get(note_id)
            if body is None:
                report.add(cfg["key"], "footnote ref target missing", note_id)
            else:
                chunk["notes"].setdefault(note_id, body)
        chunk_path.write_text(
            json.dumps(chunk, ensure_ascii=False), encoding="utf-8", newline="\n"
        )

    return {
        "label": cfg["label"],
        "lang": cfg["lang"],
        "tei_path": cfg["tei_path"],
        "facs_mode": cfg["facs"],
        **({"facs_note": cfg["facs_note"]} if cfg.get("facs_note") else {}),
        "credits": credits,
        "books": books_manifest,
    }
