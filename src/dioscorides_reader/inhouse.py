"""The project's in-house English of Dioscorides (edition-workbench dioscorides-inhouse).

Published as a labelled, unreviewed draft, not for citation (Sean Coughlin, 2026-12-12, amending D239, which had kept
it in-house; the reader had built it only privately, behind a guard against leaks into public output, now retired).
Its chapters name the Wellmann chapters they render (@corresp), and the reader pairs them through those.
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
