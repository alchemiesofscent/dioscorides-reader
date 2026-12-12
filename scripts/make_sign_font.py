"""Make the reader's font for the Greek measure and number signs from Noto Sans Symbols 2.

    python scripts/make_sign_font.py NotoSansSymbols2-Regular.ttf

Wellmann's text encodes its measure signs as glyphs declared in its header (the ounce, GREEK OUNKIA SIGN 𐆄; the
drachma, GREEK DRACHMA SIGN 𐅻), in the Ancient Greek Numbers block (U+10140-1018F), which Gentium, Palatino Linotype,
Georgia and the other usual fonts lack. This takes that block from Noto Sans Symbols 2 (SIL Open Font License, no
Reserved Font Names; google/fonts ofl/notosanssymbols2) as one WOFF2 file, named Dioscorides Reader Signs so that it is
not taken for the whole font, with its copyright and licence kept. reader.css uses it for that block only
(unicode-range). Requires fontTools and brotli.
"""
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web/vendor/dioscorides-reader-signs"
FAMILY = "Dioscorides Reader Signs"


def main(source: str) -> None:
    options = subset.Options()
    options.flavor = "woff2"
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    font = TTFont(source)
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=range(0x10140, 0x10190))
    subsetter.subset(font)
    table = font["name"]
    for name_id in (1, 3, 4, 6, 16, 17):
        table.removeNames(nameID=name_id)
    for name_id, value in {1: FAMILY, 3: "DioscoridesReaderSigns-Regular;dioscorides-reader", 4: f"{FAMILY} Regular",
                           6: "DioscoridesReaderSigns-Regular"}.items():
        table.setName(value, name_id, 3, 1, 0x409)
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / "DioscoridesReaderSigns-Regular.woff2"
    font.save(target)
    print(f"{target.relative_to(ROOT)}: {target.stat().st_size:,} bytes")


if __name__ == "__main__":
    main(*sys.argv[1:])
