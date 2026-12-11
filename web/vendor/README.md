> **Doc:** Dioscorides reader vendored libraries · **Version:** 1.0 · **Updated:** 2026-09-12 · **Status:** active
> **Context:** Third-party code committed for offline use by the reader. No CDN dependencies.

# Vendored libraries

## openseadragon/

- **OpenSeadragon 5.0.1** — deep-zoom image viewer (IIIF Image API v2/v3 + plain images).
- Source: https://github.com/openseadragon/openseadragon/releases/download/v5.0.1/openseadragon-bin-5.0.1.zip
- License: BSD-3-Clause (see `openseadragon/LICENSE.txt`).
- Files kept: `openseadragon.min.js`, `images/` (navigation button sprites — the
  viewer's `prefixUrl` points here), `LICENSE.txt`.
- Update procedure: download a newer release zip, replace the same three items, bump
  this README's header.

## dioscorides-reader-greek/

- **Dioscorides Reader Greek**: the reader's font for Greek and combining marks (reader.css, `unicode-range`),
  in four styles (regular, bold, italic, bold italic), WOFF2.
- A Modified Version of **Gentium 7.000** by SIL Global (https://software.sil.org/gentium/;
  release `Gentium-7.000.zip`, https://github.com/silnrsi/font-gentium/releases/tag/v7.000): a subset of its web
  fonts to Greek and Coptic, Greek Extended, the combining diacritical marks and their supplement, and U+02B9.
  A subset may not use the Reserved Font Names "Gentium" and "SIL" (OFL-FAQ 2.6), hence its own name.
- License: SIL Open Font License 1.1 (see `dioscorides-reader-greek/OFL.txt`, SIL's, with its copyright and
  Reserved Font Names); the copyright, trademark and licence notices in the fonts are kept.
- Update procedure: `python scripts/make_greek_font.py Gentium-<version>.zip` (needs fontTools and brotli).
