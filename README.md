# Dioscorides reader

Read parallel Dioscorides editions, notes, critical apparatus and source facsimiles.
The Sprengel page view preserves physical lines and connects them to chapter routes.
This repository owns presentation. Edition Workbench owns the maintained corpus and
scholarly corrections; the reader consumes immutable exports and never edits them.

## Run locally

Use Python 3.12 or newer and an authenticated GitHub CLI (`gh`) with access to the private corpus. From this repository:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python -m dioscorides_reader fetch --repository alchemiesofscent/edition-workbench --tag corpus-5b2356c89644b0a7 --lock corpus.lock.json
.venv/bin/python -m dioscorides_reader build --bundle .cache/corpus/5b2356c89644b0a721d9811b6192608591b260c21241024d3acf34875728e1d8 --lock corpus.lock.json --output dist
.venv/bin/python -m dioscorides_reader serve --directory dist
```

Open `http://127.0.0.1:8000/reader.html`. The server binds to loopback by default.
`dist` is reproducible output and must not be edited as an edition source.
Builds require the exported text and metadata; the production checkout is unnecessary.

To select a pinned snapshot, use `--lock corpus.lock.json` with `build` or `fetch`.
The lock records `bundle_id` and `producer_commit`. Fetch verifies every file before
publishing an entry under the ignored cache and prints the resulting bundle directory:

```bash
.venv/bin/python -m dioscorides_reader fetch --source /absolute/path/to/corpus-export --cache .cache/corpus --lock corpus.lock.json
.venv/bin/python -m dioscorides_reader fetch --repository alchemiesofscent/edition-workbench --tag corpus-5b2356c89644b0a7 --asset dioscorides-corpus.tar.gz --cache .cache/corpus --lock corpus.lock.json
```

Private release retrieval uses the authenticated `gh` CLI. The exact release and bundle are recorded in `corpus.lock.json`. It downloads no scan images. Release
archives must contain one bundle directory and regular files; links and escaping paths
are rejected before extraction. Reader builds reject corrupt or unsupported bundles and
replace previous completed output only after all generation succeeds.

## Public site

`.github/workflows/pages.yml` publishes the reader to
<https://alchemiesofscent.github.io/dioscorides-reader/> on every push to `main` (or by hand
from the Actions tab). It fetches the pinned release and builds with `--exclude beck2020`:
Beck 2020 is in copyright and never appears in the public site, and the workflow refuses to
deploy if any Beck text or facsimile record reaches the output. The same public build locally:

```bash
.venv/bin/python -m dioscorides_reader build --bundle <bundle> --lock corpus.lock.json --output dist --exclude beck2020
```

The workflow needs two repository settings: Pages with source "GitHub Actions", and an Actions
secret `CORPUS_TOKEN`, a fine-grained token with read-only Contents access to
`alchemiesofscent/edition-workbench` so it can download the private corpus release.

## Mattioli's Book 6 and the treatises on poisons (private builds)

Mattioli's Book 6 renders the pseudo-Dioscorides treatises on poisons (De venenis, De venenatis
animalibus: TLG 1118.001–002, Sprengel 1830), not Wellmann. Their Greek is a TLG text: it may be
shown in a private build and never in a public one. It is not in the corpus bundle or in this
repository; a build reads it from a local checkout of `alchemiesofscent/corpora` only when asked,
and only files with the sha256 pinned in `local_texts.lock.json`:

```bash
.venv/bin/python -m dioscorides_reader build --bundle <bundle> --lock corpus.lock.json --output dist-private \
  --exclude paul-heiberg-vii --local-text tlg1118=/path/to/corpora
```

Book 6 then pairs chapter by chapter with the treatises through the concordance's rows to them
(`concordance/edition_of_tlg1118.tsv`: keys, offsets and lead words only). Without `--local-text`
those rows are not read and nothing of the treatises is built, so the public site needs no change.

## Phones and small screens

Up to 900px wide the reader switches to a compact layout. The routes, the data and the
text are the same; only the arrangement changes.

- **One edition at a time.** The **1/2** button in the bottom bar swaps between the left
  (primary) and right (comparison) edition of the current route; the menu has the same choice
  as **Primary edition** / **Comparison edition**.
- **Bottom bar.** ☰ opens the menu; ← and → step chapters; the chapter number opens the
  contents; **Facsimile** lays the page image over the text, and the arrows then turn its
  pages instead.
- **Page bar.** Under the page image (at every width): ‹ and › turn through the book's pages, the
  chapter's pages are buttons, and `[` / `]` turn pages from the keyboard.
- **Menu.** Both edition pickers, Pages (Sprengel page view), Lineation, Page furniture and
  Reading settings.
- **Contents.** A drawer with the contents search (below).
- **Notes and apparatus** open as a sheet above the bottom bar.

**Reading settings** (text size, night theme) exist at every width. They and the last
position (route and scroll) are saved in the browser's local storage on that device only,
under `dioscorides-mobile-v1`; nothing is sent anywhere. Without a chosen size, the text is
16px on desktop and 21px in the compact layout. The panel also shows the reader version and
the corpus bundle the site was built from, which is what to quote when reporting a problem.

**Contents search.** The field above the contents (at every width) finds a chapter of the left
edition by its number or title, or by a name any other edition gives the same subject, in any
language: the chapter titles of every edition in the build, joined through the concordance's
Wellmann pairing (Wellmann is its own pivot), and the names in the concordance's
`tables/edition_names.tsv`. Those are the chapter titles, synonyms printed with them and index
names of twelve editions, among them six the reader does not show (Ruel, Barbaro, Laguna,
Lusitanus, Des Moulins, Saracenus), with Greek transliterated. They also include the project's
own name of each chapter's substance, its group label, shown as "AoS name (proposed)", and the English
chapter names the reader gives the in-house English ("Celtic nard", "Mountain nard"). Accents,
case, final sigma and the Latin u/v and i/j are ignored, so *acorum* finds Mattioli's ACORVM and
*Bärwurz* finds Περὶ Μήου in the Greek. A chapter found through another edition shows that
edition and the name under its title. Wellmann chapters that a name matches but the left edition
lacks are listed under **Not in …** and open with Wellmann on the left. `web/headwords.js` holds
the search (the model is editions-reader's headword search); `tests/headwords.cjs` tests it.

The names are vendored from the private concordance like its `edition_of` rows:
`python scripts/vendor_concordance.py CONCORDANCE_CHECKOUT COMMIT --names` writes
`concordance/edition_names.tsv`, which `concordance.lock.json` binds under `"names"` (commit,
sha256, rows). Only the name, its edition, language and kind and the Wellmann chapter are kept,
not the concordance's sources, statuses or full titles. Beck 2020's names are left out (Sean,
2026-12-11: titles, printed names and the group labels). The build writes them, keyed by Wellmann
chapter, to `data/headword-names.json`, which the reader fetches at the first search. It refuses
a name of a chapter its Wellmann does not have and any name of an in-copyright edition.

`web/mobile.css` holds the compact layout and the desktop arrangement of the shared top-bar
markup; `web/mobile.js` runs before `web/reader.js` and handles preferences, drawers and the
edition toggle. The browser smoke runner checks the compact shell at 390px.

## Versions

There is no release schedule: every push to `main` deploys, and a change people will notice
ships as a new version as soon as it is ready.

- A fix that does not change the layout is a patch version (0.2.1 → 0.2.2); a new way of
  reading is a minor version (0.2 → 0.3). Several fixes made in one sitting can share one.
- Refactors, tests and documentation need no version. A new corpus pin is not a reader
  version either: the bundle identifier is shown beside the version.

To release, in the commit that makes the change: set the version in `pyproject.toml`,
`src/dioscorides_reader/__init__.py` and the `?v=` asset queries in `web/reader.html` (which
stop browsers serving a cached script or stylesheet), and add a `CHANGELOG.md` entry headed
`## <version> — <date>`. `tests/test_version.py` fails if these disagree. Versions use the
`-alpha` suffix while the reader is in alpha; Python reads `0.2.1-alpha` as `0.2.1a0`.

After a successful deployment, the Pages workflow's `tag` job runs `.github/release_tags.py`.
It tags every version that has a changelog entry as `v<version>`, on the commit that first
set that version in `pyproject.toml`, with the changelog entry as the tag message. Existing
tags are never moved. `python .github/release_tags.py --dry-run` shows what it would do.

## Corpus interface

`manifest.json` declares `dioscorides-corpus-export/1`, the production commit, the selected
display streams and their scholarly status, and every payload file's hash and byte size.
The bundle identifier is SHA-256 of sorted compact UTF-8 JSON with `bundle_id` and optional
top-level timestamps omitted. Included XML must resolve entirely within the verified files.

The payload carries selected TEI and XInclude dependencies, the chapter-label table,
`diplomatic-pages/1` parsed Sprengel page records, and `facsimiles/1` retrieval records.
Physical page records keep exact lines, blank lines, furniture and notes; the reader derives
line identifiers, chapter bridges and browser chunks. Shared diplomatic parsing belongs
to production. No source checkout paths, cross-repository imports, or scan binaries are needed.

The existing seven stream identifiers and hash URLs remain stable:

```text
reader.html#/wellmann1906/sprengel1829-grc/1.1
reader.html#/sprengel1830-comm-eng/sprengel1830-comm/1.praef
reader.html#/beck2020/-/1.1
diplomatic.html#/sprengel1829/0499
```

Equal chapter numbers provide provisional display pairing, not an assertion of scholarly
equivalence. The English translation retains its draft label. Candidate status is displayed
in the reading pane. Mattioli and Hájek can remain production work in progress until their
exports have supported reading structures; the reader never invents chapter alignment.

Remote facsimiles use the existing Archive.org, Heidelberg and BBAW adapters. Beck images
and two recovered Sprengel pages need their recorded optional image source.

## Facsimiles

Gunther 1934 has no public image service: its pages are published with the site.
`facsimiles.lock.json` pins one tar of JPEG pages per edition (a release asset of this
repository: tag, asset, sha256, page count). After the build, `scripts/fetch_facsimiles.py dist`
downloads it, checks it and writes the pages to `dist/facsimiles/<edition>/`. The TEI's
`@facs="#scan-NNNN"` resolves to `NNNN.jpg` there (facs mode `site`).

The Gunther pages are the 728 pages of the Internet Archive scan
(`greekherbalofdio0000dios`, the Hafner reprint of 1968), rendered at 360 dpi and
saved as greyscale JPEGs. Sean Coughlin decided to publish them on 2026-10-09, with this
justification:

> The 396 botanical illustrations in Robert T. Gunther's The Greek Herbal of Dioscorides
> (1934; Hafner facsimile, 1968) are copies made by F. A. Boustead of illustrations in the
> sixth-century Vienna Dioscorides (Codex Vindobonensis medicus graecus 1), as explicitly
> acknowledged by Gunther in his preface.
>
> The underlying illustrations are in the public domain. Under U.S. copyright law, faithful
> reproductions of two-dimensional public-domain artworks generally do not attract independent
> copyright protection (Bridgeman Art Library v. Corel Corp., 1999). Similarly, Article 14 of
> EU Directive 2019/790 excludes new copyright or related-right protection for reproductions of
> public-domain works of visual art unless they constitute original intellectual creations.
>
> Accordingly, insofar as Boustead's drawings are faithful reproductions rather than original
> artistic reinterpretations, there are strong grounds for treating them as public-domain
> material. Neither Gunther's editorial copyright nor the 1968 facsimile publication would, by
> itself, establish new copyright in the underlying illustrations.
>
> This assessment is subject to verification that the drawings do not contain independently
> protectable creative contributions. When an image
is unavailable, reading remains usable; its retrieval record remains in the built data.
No build fetches, retains or commits scans. Image restoration is a separate local operation.

## Development and verification

`src/dioscorides_reader` contains bundle validation and rendering; `web` contains the
maintained static application and vendored OpenSeadragon; `tests` contains synthetic
regressions. Historical implementations were selected from tei-maker commit
`ec8823eef290fe5bef51a4fa7afe0e7ffcceff83` and adapted for immutable input bundles.

```bash
.venv/bin/python -m pytest
```

Focused tests cover isolated deterministic builds, notes and inline, stand-off and beside-the-text apparatus,
word joins across lines/pages, duplicate routes, complete apparatus targets, encoding-aware
DTD rejection, bundle integrity and includes, lock mismatch, safe archive extraction, and
preservation of previous output. When Node.js is available, pytest also runs delayed-fetch
regressions against the actual UI functions to ensure navigation cannot mix old text with a
new heading. Full-corpus integration additionally checks all route sets, note/apparatus
references, 855 Sprengel physical leaves, and browser behavior.
Human scholarly acceptance and deployment are separate from these engineering checks.

An optional browser smoke runner uses an existing Chromium executable through its debugging
protocol; it needs Node.js 22 or newer and no npm packages. It checks popovers, stable routes,
the physical-page bridge, mobile layout and continued reading with unavailable image services:

```bash
node tests/browser_smoke.cjs dist /absolute/path/to/chromium /tmp/dioscorides-browser-evidence
```

## Source and credits

Open **Source and credits** beneath either edition heading to see the source edition,
recorded contributors and responsibilities, project methods, funding and licence. The
content comes from the pinned TEI headers; it is not inferred from author names or witnesses.
The Wellmann headers now credit Sean Coughlin and Alchemies of Scent for documented
transcription corrections, editorial review, TEI/apparatus work and quality checks, while
retaining the original First1K contributors and distinguishing the printed editor.
Automated/AI-assisted methods and review limits remain explicit.

The September 2026 Wellmann attribution correction preserves every non-header XML byte.
The reader still displays the same chapter text and apparatus, and inherited full-document
EpiDoc limitations remain recorded by the producer.

### The in-house English

The project's own English of Dioscorides (edition-workbench `dioscorides-inhouse`, a model-assisted
translation of Wellmann's Greek) is published as an unreviewed draft, not for citation (Sean
Coughlin, 2026-12-12, amending D239, under which it had been built only privately). Its label says
so in the edition picker and on every chapter, and its source and credits carry the rights
statement and the notice. Its chapters pair with Wellmann through their own `corresp` targets
(`src/dioscorides_reader/inhouse.py`). The translation has no chapter titles; the reader heads each chapter with a
short English name of its subject in the translation's own words ("Celtic nard", "Mountain nard"), from
`headwords/inhouse-english.tsv`, which gives beside each name the Greek headword of the chapter's Wellmann chapter(s).
Those headwords are vendored from wellmann-edition's editorial headwords
(`python scripts/vendor_wellmann_headwords.py WELLMANN_EDITION_CHECKOUT COMMIT` writes `headwords/wellmann.tsv` and
`headwords.lock.json`). Every chapter of the translation needs a row: a chapter without one stops the build.
Before publication the producer re-rendered from the Greek
every sentence that shared a run of eight or more words with Beck 2020, which the translation
workflow had used as a reference; edition-workbench's tests keep that gate.
`python scripts/check_wellmann_streams.py DIST BUNDLE` checks the built Wellmann text and
recensions against the bundle.
