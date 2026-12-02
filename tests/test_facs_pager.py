"""The page bar under the page image: ‹ › through the book's pages, the chapter's pages as buttons, [ and ]."""
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"


def test_the_page_bar_is_in_the_panel_and_wired():
    html = (WEB / "reader.html").read_text(encoding="utf-8")
    start = html.index('<aside id="facs"')
    panel = html[start:html.index("</aside>", start)]
    for part in ('id="facsPager"', 'id="facsPrev"', 'id="facsAt"', 'id="facsChapterPages"', 'id="facsNext"'):
        assert part in panel, part
    js = (WEB / "reader.js").read_text(encoding="utf-8")
    assert '$("#facsPrev").addEventListener("click", () => facsStep(-1))' in js
    assert '$("#facsNext").addEventListener("click", () => facsStep(1))' in js
    assert re.search(r'\["\[", "\]"\]\.includes\(event\.key\)', js)          # [ and ] turn pages while the panel is open
    assert "renderFacsPager();" in js[js.index("function openFacs("):]          # every page opened redraws the bar
