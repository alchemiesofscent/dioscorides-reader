"""Make the reader's Greek web font from SIL Global's Gentium release (Sean, 2026-12-11: Gentium for the Greek).

    python scripts/make_greek_font.py GENTIUM_RELEASE.zip

Greek set in a font without polytonic letters or mark positioning (Georgia, the reader's serif) comes apart: the
browser spells an accented letter as the letter and a separate accent and cannot place the accent. Gentium has every
polytonic letter and places combining marks (numeral bars, λ̅), in all four styles. The reader therefore serves its
own Greek font, whatever the reader's machine has installed.

The font is a subset of Gentium (Greek and Coptic, Greek Extended, the combining diacritical marks and their
supplement, and U+02B9, the numeral sign as NFC writes it) in the four styles the reader uses, as WOFF2. A subset is a
Modified Version under the SIL Open Font License, which may not use the Reserved Font Names "Gentium" and "SIL"
(OFL-FAQ 2.6), so its names are "Dioscorides Reader Greek"; copyright, licence and trademark notices are kept, and
web/vendor/dioscorides-reader-greek/ holds the licence and says where the font comes from. reader.css declares the
same ranges as unicode-range, so the font is used for Greek and its marks only, everywhere in the reader.

Requires fontTools and brotli (not dependencies of the reader: install them where you run this).
"""
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web/vendor/dioscorides-reader-greek"
FAMILY = "Dioscorides Reader Greek"
UNICODES = "U+02B9,U+0300-036F,U+0370-03FF,U+1DC0-1DFF,U+1F00-1FFF"
STYLES = {"Regular": "Regular", "Bold": "Bold", "Italic": "Italic", "BoldItalic": "Bold Italic"}


def rename(font: TTFont, style: str) -> None:
    """The Modified Version's own names (OFL 3): family, style, full and PostScript names, unique identifier."""
    postscript = FAMILY.replace(" ", "") + "-" + style.replace(" ", "")
    names = {1: FAMILY, 2: style, 3: postscript + ";dioscorides-reader", 4: f"{FAMILY} {style}",
             6: postscript, 16: FAMILY, 17: style}
    table = font["name"]
    for record in list(table.names):
        if record.nameID in (1, 2, 3, 4, 6, 16, 17, 18, 21, 22):
            table.removeNames(nameID=record.nameID)
    for name_id, value in names.items():
        table.setName(value, name_id, 3, 1, 0x409)
    left = [r.toUnicode() for r in table.names if r.nameID not in (0, 7, 13, 14) and "Gentium" in r.toUnicode()]
    if left:
        sys.exit(f"a name still says Gentium: {left}")


def main(release: str) -> None:
    with zipfile.ZipFile(release) as archive, tempfile.TemporaryDirectory() as temporary:
        top = archive.namelist()[0].split("/")[0]
        OUT.mkdir(parents=True, exist_ok=True)
        for source, style in STYLES.items():
            path = Path(temporary) / f"{source}.woff2"
            path.write_bytes(archive.read(f"{top}/web/Gentium-{source}.woff2"))
            options = subset.Options()
            options.flavor = "woff2"
            options.layout_features = ["*"]
            options.name_IDs = ["*"]
            options.name_languages = ["*"]
            options.notdef_outline = True
            font = TTFont(path)
            subsetter = subset.Subsetter(options)
            subsetter.populate(unicodes=subset.parse_unicodes(UNICODES))
            subsetter.subset(font)
            rename(font, style)
            font.flavor = "woff2"
            target = OUT / f"DioscoridesReaderGreek-{source}.woff2"
            font.save(target)
            print(f"{target.relative_to(ROOT)}: {target.stat().st_size:,} bytes")
        with archive.open(f"{top}/OFL.txt") as licence, (OUT / "OFL.txt").open("wb") as out:
            shutil.copyfileobj(licence, out)
        print(f"from {top}")


if __name__ == "__main__":
    main(*sys.argv[1:])
