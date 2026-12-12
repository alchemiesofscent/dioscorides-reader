"""The project's in-house English of Dioscorides (edition-workbench dioscorides-inhouse).

Published as a labelled, unreviewed draft, not for citation (Sean Coughlin, 2026-12-12, amending D239, which had kept
it in-house; the reader had built it only privately, behind a guard against leaks into public output, now retired).
Its chapters name the Wellmann chapters they render (@corresp), and the reader pairs them through those.
The translation has no chapter titles (its producer omits editorial headings); the reader labels each chapter for
navigation with the project's name of the substance of its Wellmann chapter(s) (headings), shown in the contents and
at the head of the chapter with its number (Sean, 2026-12-12).
"""
import re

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
GROUP_LABEL = re.compile(r"(?P<name>.+?) \((?P<english>.+)\)")


def group_heading(label):
    """'akoron (Yellow flag)' -> 'Akoron (Yellow flag)'; 'iris (Iris)' -> 'Iris'; 'ouba (Ouba / Sorb apples)' ->
    'Ouba (Sorb apples)'."""
    match = GROUP_LABEL.fullmatch(label.strip())
    name, english = (match['name'], match['english']) if match else (label.strip(), '')
    name = name[:1].upper() + name[1:]
    others = [part for part in english.split(' / ') if part and part.lower() != name.lower()]
    return f"{name} ({' / '.join(others)})" if others else name


def headings(pairing, names, wellmann_labels):
    """{book.chapter: heading} for every chapter of the in-house English: the project's names (the concordance's group
    labels, headword-names.json) of the Wellmann chapters it renders, else Wellmann's Greek title; a preface is
    'Preface'."""
    groups = {}
    for wellmann, rows in ((names or {}).get('names') or {}).items():
        groups[wellmann] = [name for name, edition, _, kind in rows if edition == 'aos' and kind == 'group label']
    out = {}
    for key, targets in pairing['to_wellmann'].items():
        chapter = key.split('.', 1)[1]
        if not CHAPTER_KEY.fullmatch(chapter):
            out[key] = 'Preface' if chapter in ('preface', 'praef') else chapter.capitalize()
            continue
        labels = list(dict.fromkeys(group_heading(name) for target in targets for name in groups.get(target, [])))
        if not labels:
            labels = list(dict.fromkeys(row['label_grc'] for target in targets
                                        if (row := wellmann_labels.get(target)) and row.get('label_grc')))
        out[key] = ' / '.join(labels) if labels else ''
    return {key: heading for key, heading in out.items() if heading}
