"""The project's in-house English of Dioscorides (edition-workbench dioscorides-inhouse).

Published as a labelled, unreviewed draft, not for citation (Sean Coughlin, 2026-12-12, amending D239, which had kept
it in-house; the reader had built it only privately, behind a guard against leaks into public output, now retired).
Its chapters name the Wellmann chapters they render (@corresp), and the reader pairs them through those.
The translation has no chapter titles (its producer omits editorial headings); the reader labels each chapter for
navigation with a short English name of its subject in the translation's own words ("Nard", "Celtic nard", "Mountain
nard"; headwords/inhouse-english.tsv, Sean, 2026-12-12), shown in the contents and at the head of the chapter with
its number. The Greek headword of its Wellmann chapter(s) (wellmann-edition's editorial headwords) stands beside each
name in that table, for review.
"""
import csv
import hashlib
import json
import re
from pathlib import Path

from lxml import etree

KEY = 'dioscorides-inhouse'
LABEL = 'In-house English (model-assisted draft, not reviewed; not for citation)'


def chapter_pairing(bundle, entry):
    """Use the source's explicit chapter targets, including prefaces/arguments."""
    ns = {"t": "http://www.tei-c.org/ns/1.0"}
    tree = etree.parse(str(bundle.path(entry['tei_path'])),
                       etree.XMLParser(resolve_entities=False, no_network=True))
    targets = {}
    reverse = {}
    for chapter in tree.xpath('//t:div[@subtype="book"]/t:div[@subtype="chapter"]', namespaces=ns):
        key = chapter.getparent().get('n') + '.' + chapter.get('n')
        correspondences = chapter.get('corresp', '').split()
        mapped = []
        for correspondence in correspondences:
            match = re.fullmatch(r'wellmann1906\.xml#n:([1-5]\.[^\s.]+)', correspondence)
            if not match:
                raise ValueError("In-house chapter requires an explicit Wellmann chapter target")
            mapped.append(match.group(1))
        if not mapped:
            raise ValueError("In-house chapter lacks a Wellmann chapter target")
        targets[key] = mapped
        for target in mapped:
            reverse.setdefault(target, []).append(key)
    return {"to_wellmann": targets, "from_wellmann": reverse}


CHAPTER_KEY = re.compile(r"\d+[A-Za-z]*")
HEADWORDS_LOCK = Path(__file__).resolve().parents[2] / "headwords.lock.json"
ENGLISH_HEADINGS = Path(__file__).resolve().parents[2] / "headwords/inhouse-english.tsv"
GREEK = re.compile(r"[\u0370-\u03FF\u1F00-\u1FFF]")


def load_english(path=ENGLISH_HEADINGS):
    """{in-house chapter: English heading} from headwords/inhouse-english.tsv (chapter, greek, english); {} when absent.
    A chapter named twice, or an English heading with Greek letters in it, is refused."""
    if not path.exists():
        return {}
    out = {}
    for row in csv.DictReader(path.read_text(encoding="utf-8").splitlines(), delimiter="\t"):
        chapter, english = row["chapter"], row["english"].strip()
        if chapter in out or not english or GREEK.search(english):
            raise ValueError(f"English heading of in-house chapter {chapter} is repeated, empty or not English")
        out[chapter] = english
    return out


def load_headwords(lock_path=HEADWORDS_LOCK):
    """{Wellmann chapter: Greek headword} from headwords/wellmann.tsv (wellmann-edition's editorial headwords, vendored
    by scripts/vendor_wellmann_headwords.py), checked against its lock; {} when none are vendored."""
    if not lock_path.exists():
        return {}
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    data = (lock_path.parent / lock["vendored"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != lock["sha256"]:
        raise ValueError("Vendored Wellmann headwords differ from headwords.lock.json")
    rows = list(csv.DictReader(data.decode("utf-8").splitlines(), delimiter="\t"))
    if len(rows) != lock["rows"]:
        raise ValueError("Vendored Wellmann headword count differs from headwords.lock.json")
    return {row["wellmann"]: row["headword"] for row in rows}


def headings(pairing, headwords, wellmann_labels, english=None):
    """{book.chapter: heading} for every chapter of the in-house English: its English name (english, Sean, 2026-12-12);
    with no English table, the Greek headword of the Wellmann chapter(s) it renders (several joined with ' / '); a
    recension (RV) chapter takes its chapter's headword, marked (RV); Wellmann's Greek title only where no target has a
    headword; a preface is 'Preface'. With an English table, a chapter it does not name is refused."""
    out = {}
    for key, targets in pairing['to_wellmann'].items():
        if english:
            if key not in english:
                raise ValueError(f"No English heading for in-house chapter {key} (headwords/inhouse-english.tsv)")
            out[key] = english[key]
            continue
        chapter = key.split('.', 1)[1]
        if not CHAPTER_KEY.fullmatch(chapter):
            out[key] = 'Preface' if chapter in ('preface', 'praef') else chapter.capitalize()
            continue
        def headword(target):
            if target in headwords:
                return headwords[target]
            base = re.sub(r'RV$', '', target)          # a recension chapter: its chapter's headword, marked
            return f'{headwords[base]} (RV)' if base != target and base in headwords else None
        labels = list(dict.fromkeys(h for target in targets if (h := headword(target))))
        if not labels:
            labels = list(dict.fromkeys(row['label_grc'] for target in targets
                                        if (row := wellmann_labels.get(target)) and row.get('label_grc')))
        if not labels and CHAPTER_KEY.fullmatch(chapter) and chapter.endswith('RV') and chapter[:-2] in {
                t.split('.', 1)[1] for t in headwords if t.startswith(key.split('.')[0] + '.')}:
            labels = [f"{headwords[key.split('.')[0] + '.' + chapter[:-2]]} (RV)"]
        if labels:
            out[key] = ' / '.join(labels)
    return out
