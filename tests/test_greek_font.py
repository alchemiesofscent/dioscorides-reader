"""The reader's Greek font (web/vendor/dioscorides-reader-greek): served with the site, under its licence."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


def test_every_greek_font_face_is_shipped_with_its_licence():
    css = (WEB / "reader.css").read_text(encoding="utf-8")
    faces = re.findall(r"@font-face \{ font-family: 'Dioscorides Reader Greek';[^}]*\}", css)
    assert len(faces) == 4
    for face in faces:
        url = re.search(r"url\('([^']+)'\)", face).group(1)
        assert (WEB / url).is_file(), url
        assert "unicode-range: U+02B9, U+0300-036F, U+0370-03FF, U+1DC0-1DFF, U+1F00-1FFF;" in face
    assert "Reserved Font Names" in (WEB / "vendor/dioscorides-reader-greek/OFL.txt").read_text(encoding="utf-8")
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    for font in (WEB / "vendor/dioscorides-reader-greek").iterdir():
        assert f"web/vendor/dioscorides-reader-greek/{font.name}" in pyproject


def test_signs_then_greek_come_first_in_every_font_stack():
    css = (WEB / "reader.css").read_text(encoding="utf-8")
    for stack in ("--serif", "--greek", "--ui"):
        assert re.search(rf"{stack}: 'Dioscorides Reader Signs', 'Dioscorides Reader Greek', ", css), stack
    face = re.search(r"@font-face \{ font-family: 'Dioscorides Reader Signs';[^}]*\}", css).group(0)
    assert "unicode-range: U+10140-1018F;" in face
    assert (WEB / re.search(r"url\('([^']+)'\)", face).group(1)).is_file()
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    for font in (WEB / "vendor/dioscorides-reader-signs").iterdir():
        assert f"web/vendor/dioscorides-reader-signs/{font.name}" in pyproject
