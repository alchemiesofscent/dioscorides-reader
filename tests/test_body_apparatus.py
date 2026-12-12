"""Wellmann's apparatus beside the text (div[@type="apparatus"] in the body, since edition-workbench's apparatus round
8): entries shown as printed, lemmata underlined, the rest marked; review notes never shown."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from dioscorides_reader.render import APP_MARK, ChapterRenderer, Report, TEI, collect_body_apparatus

NS = TEI.strip("{}")
DOC = f"""<TEI xmlns="{NS}"><text><body>
<div type="edition"><div type="textpart" subtype="book" n="1"><div type="textpart" subtype="chapter" n="1">
<p><lb n="1" xml:id="w-1-1-1"/>ἄρχεται <anchor xml:id="a1"/>τὸ <anchor xml:id="a2"/>πρῶτον<anchor xml:id="a2e"/>
λόγος<anchor xml:id="a1e"/> <anchor xml:id="a3"/>ἔτι <anchor xml:id="a4"/>καὶ<anchor xml:id="a3e"/> νῦν<anchor xml:id="a4e"/>
<lb n="2"/>τέλος <anchor xml:id="a5"/>ἐστίν<anchor xml:id="a5e"/></p></div></div></div>
<div type="apparatus" subtype="criticus" n="1-1"><listApp>
<app xml:id="e1" n="1" from="#a1" to="#a1e"><lem>τὸ πρῶτον λόγος</lem><rdg wit="#H">derived</rdg>
<note type="printed">τὸ πρῶτον λόγος om. H</note><note type="flag">needs_review</note>
<note type="placement-reason">model guess</note></app>
<app xml:id="e2" n="1" from="#a2" to="#a2e"><lem rend="unprinted">πρῶτον</lem><note type="printed">πρῶτος Da</note></app>
<app xml:id="e2-dup" n="1" from="#a2" to="#a2e"><lem>πρῶτον</lem><note type="printed">cf. p. 5</note></app>
<app xml:id="e3" n="1" from="#a3" to="#a3e"><lem>ἔτι καὶ</lem><note type="printed">ἔτι καὶ del. Wellmann</note></app>
<app xml:id="e4" n="1" from="#a4" to="#a4e"><lem>καὶ νῦν</lem><note type="printed">καὶ νῦν H, om. Di</note></app>
<app xml:id="e5" n="2" from="#a5" to="#a5e"><lem>ἐστίν</lem><note type="printed">ἐστι Da</note></app>
<app xml:id="e5-s2" n="2"><note type="printed">ἐστίν alterum ex Gal.</note></app>
<app xml:id="e5-fix6-c2" n="2"><lem>ἐστίν</lem></app>
<app xml:id="e6" n="2"><lem>τέλος</lem><note type="printed">τέλος ex Orib.</note></app>
<app xml:id="e7" n="9"><note type="printed">lost line</note></app>
<app xml:id="e8" n="2"><lem>x</lem><note type="flag">only a flag</note></app>
</listApp></div>
<div type="apparatus" subtype="fontium" n="1-1">
<note type="parallel" xml:id="f1" target="#w-1-1-1"><note>SIM. legacy</note><bibl>Pl.</bibl>
<note type="printed">SIM. Pl. XXV 79</note><note type="flag">ref_unresolved</note></note></div>
<div type="apparatus" subtype="synonyma" n="1-1"/>
</body></text></TEI>"""


def build():
    root = ET.fromstring(DOC)
    stream = root.find(f"{TEI}text/{TEI}body/{TEI}div")
    report = Report()
    cfg = {"key": "wellmann1906", "anchored_notes": False}
    apparatus = collect_body_apparatus(root, stream, cfg, report)
    renderer = ChapterRenderer(cfg, Path("synthetic.xml"), {}, report, None, apparatus)
    out: list[str] = []
    renderer.render_element(stream.find(f".//{TEI}p"), out)
    return "".join(out), renderer.apps, report


def text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html)).strip()


def test_lemmata_are_underlined_and_nested_and_the_text_is_unchanged():
    html, apps, _ = build()
    assert text(html).replace("◦", "").split() == "ἄρχεται τὸ πρῶτον λόγος ἔτι καὶ νῦν τέλος ἐστίν".split()
    assert html.count("<span") == html.count("</span")
    outer = re.search(r'<span class="app app-crit" data-app="(app-\d+)">τὸ <span class="app app-crit" '
                      r'data-app="(app-\d+)">πρῶτον</span>', html)
    assert outer, html
    assert "τὸ πρῶτον λόγος om. H" in apps[outer.group(1)]
    # two entries on the same words share one underline and one popover
    assert "πρῶτος Da" in apps[outer.group(2)] and "cf. p. 5" in apps[outer.group(2)]
    assert apps[outer.group(2)].count('class="app-entry"') == 2


def test_an_entry_crossing_an_underlined_lemma_keeps_a_mark():
    html, apps, _ = build()
    # ἔτι καὶ is underlined; καὶ νῦν begins inside it and ends after it, so it is a mark where it begins
    found = re.search(r'<span class="app app-crit" data-app="(app-\d+)">ἔτι <span class="app app-crit app-standoff" '
                      r'data-app="(app-\d+)">◦</span>καὶ</span> νῦν', html)
    assert found, html
    assert "ἔτι καὶ del. Wellmann" in apps[found.group(1)] and "καὶ νῦν H, om. Di" in apps[found.group(2)]


def test_printed_text_only_never_derived_readings_or_review_notes():
    _, apps, _ = build()
    shown = "".join(apps.values())
    for hidden in ("derived", "needs_review", "model guess", "ref_unresolved", "only a flag", "SIM. legacy"):
        assert hidden not in shown
    assert '<span class="app-lem-text">τὸ πρῶτον λόγος</span>' in shown


def test_parts_and_unanchored_entries_find_their_place_or_are_reported():
    html, apps, report = build()
    # e5-s2 (no anchor) goes where e5 goes; e5-fix6-c2 (no printed text) shows e5's
    mark = re.search(r'<span class="app app-crit app-standoff" data-app="(app-\d+)">◦</span>'
                     r'<span class="app app-crit" data-app="(app-\d+)">ἐστίν</span>', html)
    assert mark, html
    assert "ἐστίν alterum ex Gal." in apps[mark.group(1)] and apps[mark.group(1)].count("ἐστι Da") == 1
    # e6 has no anchor: it goes to its printed line, 2 in chapter 1.1
    line = re.search(r'<span class="lb" data-n="2"></span> <span class="app app-crit app-standoff" '
                     r'data-app="(app-\d+)">◦</span>τέλος', html)
    assert line and "τέλος ex Orib." in apps[line.group(1)]
    problems = {(category, detail) for _, category, detail in report.items}
    assert ("apparatus entry not placed", "e7: no anchor, line 9") in problems
    assert ("apparatus entry without printed text", "e8") in problems


def test_the_mark_is_no_sign_the_editions_print():
    assert APP_MARK == "◦" and APP_MARK != "†"


def test_the_fontium_is_marked_at_its_line_as_testimonia():
    html, apps, _ = build()
    mark = re.search(r'<span class="lb" data-n="1"></span> <span class="app app-testimonia app-standoff" '
                     r'data-app="(app-\d+)">◦</span>', html)
    assert mark, html
    assert apps[mark.group(1)] == ('<div class="app-entry"><div class="app-register-label">Testimonia</div>'
                                   '<div class="app-printed">SIM. Pl. XXV 79</div></div>')


def test_a_declared_measure_sign_is_shown_with_its_name():
    from dioscorides_reader.render import glyph_map
    header = ET.fromstring(f"""<TEI xmlns="{NS}"><teiHeader><encodingDesc><charDecl>
      <glyph xml:id="ounce"><mapping type="standard">𐆄</mapping></glyph>
      <glyph xml:id="metrological-angle-dot"><mapping>&lt;·</mapping></glyph></charDecl></encodingDesc></teiHeader></TEI>""")
    renderer = ChapterRenderer({"key": "wellmann1906", "anchored_notes": False}, Path("x.xml"), {}, Report())
    renderer.glyphs = glyph_map(header)
    out: list[str] = []
    renderer.render_element(ET.fromstring(f'<p xmlns="{NS}">ῥίζης <g ref="#ounce"/> νʹ <g ref="#metrological-angle-dot"/> γʹ <g>ϑ</g></p>'), out)
    html = "".join(out)
    assert '<span class="tei-g tei-sign" title="ounce">𐆄</span> νʹ' in html
    assert '<span class="tei-g tei-sign" title="metrological angle dot">&lt;·</span> γʹ' in html
    assert '<span class="tei-g">ϑ</span>' in html
