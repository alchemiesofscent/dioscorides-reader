"""Dioscorides Longobardus: page-foot apparatus sorted to its chapter, folio references, printed signs."""
from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from dioscorides_reader.render import (
    ChapterRenderer, EDITIONS, Report, TEI, chapter_label, resolve_facs, section_label,
)

NS = TEI.strip("{}")
CFG = next(e for e in EDITIONS if e["key"] == "dioscorides-longobardus")
CHAPTER = f"""<div xmlns="{NS}" type="textpart" subtype="chapter" n="8" xml:id="dl-4.8">
  <pb n="7" facs="#scan-0213"/><fw type="pageNum">7</fw>
  <head><lb/><num type="chapter" value="8"><hi rend="italic"><foreign xml:lang="grc">Η</foreign>'</hi></num> <hi rend="spaced">De cameleonta alba</hi><ref type="footnote-ref" n="1" target="#dl-fn-0213-1" xml:id="dl-ref-0213-1">1)</ref>.<note type="folio" place="inline">[<hi rend="bold">98</hi>c]</note></head>
  <ab><lb/>Cameleonta alba<add place="above">s</add> pondus <g type="sign">ζ</g> I co<lb break="no"/>ctio<hi rend="italic">n</hi>is <note type="marginal" place="margin">Nota</note> ra<g type="sign">ϑ</g>o <hi rend="blackletter">a</hi>.<note type="folio" place="margin"><hi rend="bold">98</hi>d</note>
    <note type="footnote" place="foot" n="1" xml:id="dl-fn-0213-1" corresp="#dl-ref-0213-1">Diosc. III 8.</note>
    <note type="apparatus" place="foot" xml:id="dl-app-0213-1">3 albas <hi rend="italic">corr.</hi><milestone unit="entry"/>4 ratio <hi rend="italic">Par.</hi></note></ab>
</div>"""


class LongobardusTest(unittest.TestCase):
    def render(self):
        report = Report()
        renderer = ChapterRenderer(CFG, Path("dioscorides-longobardus.xml"), {}, report)
        return renderer, renderer.render_chapter(ET.fromstring(CHAPTER)), report

    def test_every_element_has_a_handler(self) -> None:
        _, chapter, report = self.render()
        html = chapter["html"]
        self.assertNotIn("tei-unknown", html)
        self.assertEqual([i for i in report.items if i[1] == "unmapped element"], [])
        self.assertIn('<span class="tei-add" data-place="above">s</span>', html)
        self.assertIn('<span class="tei-g">ζ</span>', html)
        self.assertIn('data-rend="blackletter"', html)
        self.assertIn('<span class="note-marginal">', html)

    def test_folio_references_are_shown_in_place_and_marked(self) -> None:
        html = self.render()[1]["html"]
        self.assertIn('<span class="note-folio" data-place="margin"><strong>98</strong>d</span>', html)
        self.assertIn('<span class="note-folio" data-place="inline">', html)

    def test_page_foot_apparatus_is_listed_with_the_chapters_notes(self) -> None:
        renderer, chapter, _ = self.render()
        self.assertIn("dl-app-0213-1", chapter["noteIds"])
        body = renderer.notes["dl-app-0213-1"]
        self.assertIn('<span class="note-n">app. p. 7</span>', body)
        self.assertIn('3 albas', body)
        self.assertIn('<span class="milestone" data-unit="entry"', body)
        self.assertNotIn("3 albas", chapter["html"])          # not in the running text
        self.assertIn("dl-fn-0213-1", chapter["refNoteIds"])  # the footnote is cited by its mark

    def test_the_label_is_numeral_and_title_without_marks(self) -> None:
        div = ET.fromstring(CHAPTER)
        self.assertEqual(chapter_label(CFG, "4", "8", div, {}, Report()), "Η' De cameleonta alba.")

    def test_sections_have_their_names(self) -> None:
        div = ET.fromstring(f'<div xmlns="{NS}" n="x"><p>Text</p></div>')
        for n, label in (("einleitung", "Einleitung"), ("capitula", "Capitula"), ("explicit", "Explicit"),
                         ("anhang-2", "Anhang: II. Buch"), ("bononiensis", "Varianten des Codex Bononiensis")):
            self.assertEqual(section_label(CFG, "1", n, div, {}, Report()), label)

    def test_page_images_are_the_public_scan_leaves(self) -> None:
        def leaf(facs):
            report = Report()
            found = resolve_facs(CFG, facs, Path("x.xml"), report)
            return (found["direct"].split("%2F")[-1].split("/")[0] if found else None), report.items

        for facs, image in (("#scan-0002", "romanischeforsch01franuoft_0059.jp2"),   # RF 1, p. 49
                            ("#scan-0042", "romanischeforsch01franuoft_0099.jp2"),   # the scan sets aside
                            ("#scan-0043", "romanischeforsch01franuoft_0102.jp2"),   # its leaves 100 and 101
                            ("#scan-0060", "romanischeforsc30wissgoog_0192.jp2"),    # RF 10.2, p. 181
                            ("#scan-0128", "romanischeforsc30wissgoog_0382.jp2"),    # RF 10.3, p. 369
                            ("#scan-0207", "romanischeforsc29wissgoog_0014.jp2"),    # RF 11.1, p. 1
                            ("#scan-0329", "romanischeforsch13franuoft_0171.jp2"),   # RF 13.1, p. 161
                            ("#scan-0448", "romanischeforsch14franuoft_0654.jp2")):  # RF 14.2, p. 636
            self.assertEqual(leaf(facs), (image, []), facs)
        found = resolve_facs(CFG, "#scan-0002", Path("x.xml"), Report())
        self.assertEqual(found["kind"], "iiif")
        self.assertTrue(found["info"].startswith("https://iiif.archive.org/image/iiif/3/romanischeforsch01franuoft%2F"))
        # JSTOR's cover sheets are no printed page and have no image
        for cover in ("#scan-0001", "#scan-0059", "#scan-0206", "#scan-0449", "scan-0002"):
            image, items = leaf(cover)
            self.assertIsNone(image, cover)
            self.assertEqual(items[0][1], "unrecognized facs")


if __name__ == "__main__":
    unittest.main()
