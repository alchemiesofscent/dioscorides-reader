# Changelog

Versions of the reader software. The corpus it displays is versioned separately:
each build records its pinned edition-workbench bundle in `corpus.lock.json` and
shows it beside the reader version under **Reading settings**. Release tags
`v<version>` are created automatically after deployment (see README, "Versions").

While the reader is in alpha, a minor version (0.x.0) adds or reorganises how people read;
a patch version (0.x.y) fixes behaviour without changing the layout.

## 0.18.4-alpha — 2026-12-12

- The headword search also finds the in-house English's chapter names: "indian cyperus" or "mountain nard" finds the
  chapter in any edition, with "In-house English (model-assisted draft, not reviewed)" as the source.
- Corpus 8dd595c3: Mattioli's Latin is accepted (Sean, 12 Dec 2026), and its credits no longer say "Unaccepted
  candidate; not for publication"; the in-house English follows Sean's rulings at 4.48 ("with a sharpened blade") and
  4.148 ("nor giving off down when broken"), with 3.30, 3.43 and 3.59 rendered as elsewhere.

## 0.18.3-alpha — 2026-12-12

- In-house English: the chapter headings are English names of each chapter's subject in the translation's own words,
  one per chapter: "1.7 · Spikenard", "1.8 · Celtic nard", "1.9 · Mountain nard", "1.5 · Indian cyperus",
  "5.49 · Thyme wine", instead of the Greek headwords of 0.18.2.

## 0.18.2-alpha — 2026-12-12

- In-house English: the chapter headings are Wellmann's Greek headwords (e.g. "1.5 · κύπερος Ἰνδική", "1.9 · νάρδος
  ὀρεινή"), not the project's names of the substances, which gave neighbouring chapters the same English name (1.4
  and 1.5 both "Kyperos (Galingale)") and lost names such as the mountain nard. A recension chapter takes its chapter's
  headword marked "(RV)".

## 0.18.1-alpha — 2026-12-12

- Wellmann's measure signs are shown. The corpus encodes them as signs declared in the edition's header (the ounce 𐆄,
  the drachma 𐅻: 32 in the text, 291 in the apparatus), and the reader showed nothing in their place, so amounts
  appeared without a unit. Each now shows its declared character, with its name on hover. A small font for these
  signs comes with the site (a subset of Noto Sans Symbols 2; about 18 KB). The corpus's units are shown as encoded:
  a check against the print has found some given as drachmas where Wellmann prints the ounce; that is being corrected
  in the corpus.
- In-house English, corpus 1f5a373b: quantities under Wellmann's ounce sign (<·) were given as drachmas; 20 sentences
  in 16 chapters now say ounces (e.g. 5.49 "100 ounces of thyme").

## 0.18.0-alpha — 2026-12-12

- In-house English: chapter headings. Each chapter is named in the contents, and headed in the text with its number,
  by the project's name of its substance (e.g. "1.2 · Akoron (Yellow flag)"; Wellmann's Greek title where the project
  has no name; "Preface"). The headings are the reader's, for finding one's way; the translation has none of its own.
  The contents search does not count them as names the edition gives.
- In-house English, corpus 04fd58f4: the rewordings of 0.17.0 were reviewed against the Greek, and the whole
  translation was checked against Goodyer's English and the project's English of Berendes, the Greek deciding; 36
  sentences corrected (e.g. 5.16 six cotylai, 2.110 one cubit, 3.80 pomegranate rind, not an iron vessel). Its source
  and credits now say how it was made and checked. Mattioli 1554 English: "for review only; not for citation".

## 0.17.0-alpha — 2026-12-12

- New: the project's in-house English of Dioscorides, a model-assisted translation of Wellmann's Greek, all 835
  chapters, paired with Wellmann. It is published as an unreviewed draft and is not for citation: the label says so
  in the edition picker and above every chapter, and its source and credits carry the rights statement (all rights
  reserved; research preview; licence pending) and the notice. Before publication, every sentence that shared a run
  of eight or more words with another, in-copyright English translation was re-rendered from the Greek (362
  sentences in 256 chapters). Corpus cce32d06 adds only this stream; every other text is unchanged.

## 0.16.2-alpha — 2026-12-12

- Gunther (Goodyer's English of 1655) takes its place by its edition, 1934: after Wellmann, no longer after
  Mattioli. The editions are now in the order of their editions throughout.

## 0.16.1-alpha — 2026-12-12

- The Dioscorides Longobardus takes its place by its edition (Hofmann, Auracher and Stadler, 1883–1903): after
  Sprengel 1830 and before Berendes 1902, no longer first.

## 0.16.0-alpha — 2026-12-11

- Apparatus marks: where a lemma is not underlined, the mark is now a small raised ◦ (green for Testimonia)
  instead of †, which Wellmann prints as a crux. No edition prints ◦.
- Greek in one font everywhere: a Greek-only cut of SIL's Gentium, served with the site (about 45–50 KB a style).
  Greek set in the Latin, German and English editions, in headings and in popovers used the serif, Georgia, which
  has no polytonic letters, so accents came loose from their letters, most visibly in bold. On machines without
  Palatino Linotype, such as Macs, the Greek editions were likely affected too. Numeral bars (λ̅) now sit over their
  letter.
- The editions are listed in chronological order, by the date of the text or translation each gives: the
  Longobardus (a sixth-century translation), Mattioli 1554, Goodyer's English of 1655 (Gunther), Sprengel 1829 and
  1830, Berendes 1902, Wellmann 1906; a machine or draft translation follows its original.

## 0.15.1-alpha — 2026-12-11

- Wellmann's apparatus is shown again. Since mid-October the corpus has kept it beside the text, in divisions of its
  own, rather than in a stand-off list or in the text, and the reader did not read it there: Wellmann's text
  appeared without any apparatus. Now each entry's lemma is underlined, as before, and opens the entry as Wellmann
  printed it, under its lemma. The apparatus fontium appears as Testimonia, with a mark at the start of the line it
  cites. Where a lemma crosses another, or an entry has only its line, a † marks it; entries on the same words share
  one popover. The readings and witnesses the corpus derives from each entry, and its review notes, are not shown.
  31 of about 26,980 entries have no place in the text or no printed text and are listed in the build report.

## 0.15.0-alpha — 2026-12-11

- Contents search by name, in any language. The field above the contents now finds a chapter not only by its number
  and title in the edition on the left but by the title any other edition gives the same chapter: *Bärwurz*
  (Berendes) finds Περὶ Μήου in Sprengel's Greek, *acorum* (Mattioli's ACORVM) finds Gunther's AKORON, *sweet flag*
  finds the chapters Berendes's English renders so. Under a chapter found that way, the edition and the name that
  matched. Chapters the left edition does not have are listed under **Not in …** and open with Wellmann on the left.
  Latin u/v and i/j are treated alike. Before, the filter matched the left edition's own titles only.
- The search also knows the names the concordance gathers from twelve editions' chapter titles, printed synonyms and
  indexes, including editions the reader does not show: *flambe* (Des Moulins's French), *Gilge* (Berendes's index),
  *enula campana* (Lusitanus's Italian), and transliterated Greek such as *akoron*. It also knows the project's own
  names of the substances, marked "AoS name (proposed)": *yellow flag*, *myrrh*. Beck 2020's names are not included.

## 0.14.0-alpha — 2026-12-02

- Page images: a page bar under the image. ‹ and › turn through every page of the book, past the end of the
  chapter; the pages of the chapter on the left are buttons (shown when it has more than one), the page in view
  marked. `[` and `]` do the same as ‹ and › while the image is open. Before, a chapter's second page could only be
  reached through the page markers of **Pages**.

## 0.13.1-alpha — 2026-12-02

- Dioscorides Longobardus: page images. They are another copy of the print than the one transcribed (JSTOR's,
  which is licensed and not published): the public-domain scans of *Romanische Forschungen* at the Internet Archive,
  vols. 1, 13 and 14 from the University of Toronto, vols. 10 and 11 from the University of Michigan, scanned by
  Google. Each page was found in them by its text, and every image was read again to check it shows that page. The
  image panel says which copy it shows.

## 0.13.0-alpha — 2026-12-02

- New edition: the Dioscorides Longobardus, the early medieval Latin translation in Munich, Clm 337, as printed by
  Hofmann, Auracher and Stadler (*Romanische Forschungen* 1883–1903): Books I–V with the editors' introductions, the
  manuscript's chapter lists, the appendices and the word index. It is a provisional machine transcription, not yet
  read or accepted by a person. The apparatus at the foot of each page is listed with its chapter's notes; letters
  printed above the line, the manuscript's folio references and its marginal glosses are shown in place. No page
  images (the scans are licensed copies): page numbers only.
- Its chapters pair with the other editions through Wellmann (870 proposed links from the concordance at 32c3eea;
  one chapter, De cardamu agreste in Book IV, has no counterpart). The other editions' pairing is unchanged.
- Corpus 66bb8b0e: adds the Longobardus, and Wellmann v7 (text/wellmann1906/v7) replaces v4: the project's own
  transcription of the printed main text, the apparatus criticus re-anchored, a structured apparatus fontium; all
  rights reserved pending the open-data office (releases up to v6.1 remain CC BY-SA). v7 is an interim (Sean,
  2 December): the newest Wellmann is in the wellmann-edition repository and needs an adapter here first. v7 marks
  36 readings as of low certainty; the reader does not show that mark yet.
- Local private builds can opt into the D42 in-house English draft, visibly labeled as unreviewed. Public builds omit it and reject leaked identifiers or text.

## 0.12.0-alpha — 2026-10-25

- Corpus 34d01a52: Wellmann v4 (text/wellmann1906/v4): the main text checked against an independent reading of the
  scans (1,491 corrections), 17 passages lost in v1 restored, and the Recensio Vindobonensis encoded as Sean chose
  (29 restored blocks; labels now give the RV citation and witness, e.g. "2.105 R"). Sprengel 1829 v2, Paul VII v3 (not
  in the public build).
- Rights (D110): Mattioli 1554 (Latin, English), Gunther 1934 and the draft English translations show "All rights
  reserved (research preview; licence pending the open-data office)"; the facsimile viewer now shows the edition's
  recorded rights statement for site-hosted page images (Gunther).

## 0.11.0-alpha — 2026-10-15

- Wellmann v1: recension (RV/C) blocks shown under their chapter as printed, with
  joined continuations and page/line references; bracketed RV chapters retain their routes.
- Corpus 7c9c1ff7: Wellmann v1 (text/wellmann1906/v1).
- Wellmann v1 changed sections in 13 chapters; old section citations map as follows:
  I 101, II 149, II 164, II 166, IV 182: the opening text is now section 1 (old 2, 3, 4 keep their numbers);
  III 64RV: new section 1 before section 2; I 127: new section 2 begins at φύεται (sections 1 and 3 unchanged);
  II 154: 1, 1, 3 → 1, 2, 3; IV 93: 91 → 1; IV 157: 2s → 2; IV 164: 22 → 2; V 11: 2a, 2b → 2, 3;
  V 76: the false section 5 is removed (the "5" was a printed line number).

## 0.10.2-alpha — 2026-10-09

- "Only the matching part" is now an on/off switch, above the part and in Reading settings. It is
  remembered for all panes and later chapters.
- A part shown alone keeps the punctuation after its last word (the final full stop was lost).
- Corpus 38085b0b: Sean's Gunther corrections (footnote Greek in 1.38; 5·76 pints in the 1.32 note;
  Gunther's comment after 1.51 as a note; Iasmelaion as chapter 1.76a; the section heading "Dakrua. Tears or
  gums of trees"), and the Sprengel 1830 commentary's restored chapter boundaries.

## 0.10.1-alpha — 2026-10-09

- A part of a chapter is found by its first words together, not by one word and its count. 0.10.0 could
  land on the wrong occurrence where the texts cut words differently: beside Wellmann 1.5, Gunther
  showed the whole of 1.4 instead of its last part. If a part's first words can't be found, the whole
  chapter is shown, never a wrong part. 1,130 of 1,165 partial links are now shown as parts.

## 0.10.0-alpha — 2026-10-09

- **Only the matching part is shown.** When the chapter on the left renders part of a chapter on the right,
  the right pane shows just that part, with "show the whole chapter" above it.
  - Gunther 1.52 is Wellmann 1.42.2, so Wellmann shows §2.
  - Beside Wellmann 1.5, Gunther, Berendes, Mattioli and Sprengel show only the end of their chapter 1.4.
  - Word spans inside a section work too: Sprengel 1.35 beside Wellmann 1.30.6.
  - The part is found by its first words in the page. Where they can't be found (about 3%, and in
    Sprengel's Latin stream, which has no word spans of its own), the whole chapter is shown, as before.

## 0.9.1-alpha — 2026-10-09

- **No Wellmann chapter is skipped where an edition joins two.** Wellmann 1.4 and 1.5 are one chapter in
  the other editions. Each Wellmann chapter is now linked to its part of that chapter, so Wellmann 1.5
  shows Gunther, Berendes, Mattioli and Sprengel 1.4 (concordance 185ebb4). The same holds across the
  work, with three passages found in other places: Wellmann 2.7 is in Sprengel 2.4, and 4.16 and 4.180
  are also printed in Sprengel 4.99 and 4.7.

## 0.9.0-alpha — 2026-10-09

- **Chapters pair by Wellmann's sections.** Where an edition divides a Wellmann chapter into several
  chapters, each part is now linked to the sections it renders, or to a span of words. It pairs
  only with the parts of other editions that render the same text. Example: Mattioli 1.40 =
  Wellmann 1.42.1 = Gunther 1.51 (mastic oil), and Mattioli 1.41 = Wellmann 1.42.2 = Gunther 1.52.
  Before, both were shown against both. The note above the pane names the section. 92 Wellmann
  chapters are affected (concordance d8c6767, which also corrects 18 links). The vendored rows
  carry each link's word range in Wellmann (`w_from`, `w_to`), and nothing else new.

## 0.8.1-alpha — 2026-10-09

- Corpus 91dd9bab (Gunther 1934 corrections). Every printed footnote mark in Gunther is a link
  to its note. The 396 woodcuts carry their printed captions. The garbled OCR (bookplate, stamps,
  the handwritten plate, noise) is gone. Daubeny's appendix and Saracen's index are re-read from
  the scans, with the Greek in Greek letters.

## 0.8.0-alpha — 2026-10-09

- **Wellmann shows its printed structure.** Editorial additions appear in angle brackets
  ⟨ ⟩ and deletions in square brackets [ ], as Wellmann prints them; the printed chapter
  numerals stand on their line; the printed marginal section numbers sit in the margin
  beside their line.
- A **Chapter numerals** switch in the toolbar and mobile menu hides or shows the printed
  chapter numerals in the running text; they are shown by default. Numbers that belong to
  a chapter heading (Sprengel, Mattioli, Gunther) always stay.
- Corpus corpus-0a3620f2bc9b715b (edition-workbench 86256ba0). Paul of Aegina VII is in
  the corpus but not yet in the public build (no reader adapter yet).

## 0.7.0-alpha — 2026-10-09

- **Gunther 1934 has its facsimile.** Every chapter opens on its printed page, and the
  arrows turn the 728 pages of the scan. The images are published with the site, pinned in
  `facsimiles.lock.json` (a release asset of this repository, checked against its sha256 when
  the site is built). They are a second input beside `corpus.lock.json`, because no public image
  service holds this scan. Copyright: see README, "Facsimiles".

## 0.6.0-alpha — 2026-10-08

- New edition: **Gunther 1934 (Goodyer's English, 1655)**, *The Greek Herbal of Dioscorides*.
  It has John Goodyer's English with Gunther's identifications in the chapter heads and his
  footnotes. The front matter, each book's preface, Daubeny's appendix and the two indexes are
  sections. It is paired with every other edition through Wellmann. The text is read from the
  scans and is not yet reviewed; there is no facsimile.
- Sections after the last book (the back matter) get routes of their own, as the front matter
  already does.
- The Mattioli corpus update gives each chapter one commentary section (no split commentary).

## 0.5.1-alpha — 2026-10-08

- If a section exists in only one of the two editions (Mattioli's dedication, Berendes' index,
  a book preface the Sprengel commentary lacks), the other pane now says there is no
  counterpart instead of "not in this edition".

## 0.5.0-alpha — 2026-10-08

- **Chapters pair through Wellmann.** Before this, the second pane showed whatever chapter had
  the same number. Now each edition maps its chapters to Wellmann's, using the concordance's
  `edition_of` links: Mattioli, Sprengel 1829 (Greek and Latin), the Sprengel 1830 commentary
  and Berendes (German and English). The other pane shows the chapter or chapters that render
  the same Dioscorides text. For example:
  - Wellmann 1.43 (ῥόδινον) is Berendes 1.53 and Mattioli 1.42.
  - Wellmann 1.68 (λίβανος) is Mattioli 1.70–1.73.

  A line above the paired text says which chapters are shown, or that there is no
  counterpart. The pairing is proposed, not yet checked.
- **Wellmann's table of contents has the right titles.** It used to take Sprengel's chapter
  titles by number. Now each Wellmann chapter takes the title of the Sprengel chapter that
  corresponds to it.
- **Where the rows come from.** `concordance/edition_of.tsv`, pinned by `concordance.lock.json`,
  holds only chapter keys and status, without evidence or notes, and leaves out Beck, which is in
  copyright. Beck pairs by its own numbering, which is Wellmann's.

## 0.4.0-alpha — 2026-10-08

- New edition: **Mattioli 1554 (English, machine translation)**. It is an English translation of
  the whole Latin text except the Index and Errata, built block for block on the Latin, with
  the same chapters, prefaces and front-matter sections. It can be read side by side with
  the Latin. Its blocks are labelled **Dioscorides** and **Commentary**, and its sections are
  named in English: Preface, Title page, Dedication, Privileges, The printer to the reader.
  The page links are approximate. The translation is unreviewed and not accepted.

## 0.3.1-alpha — 2026-10-08

- Mattioli's commentary is set upright. It is still marked off by its **Commentarius** label,
  smaller size and side rule.
- Mattioli's sections carry the usual names: each book opens with its **Praefatio**, and the
  front matter lists Titulus, Dedicatio, Praefatio, Privilegia, Typographus lectori, Errata and
  Index.

## 0.3.0-alpha — 2026-10-08

Mattioli 1554 (Latin, with commentary), review pending, not accepted.

- Each chapter shows Dioscorides' text and Mattioli's commentary as two labelled blocks:
  **Dioscorides** in upright type, then **Commentarius** in italic as printed, with a rule
  beside it. Words printed upright inside the commentary stay upright.
- The leaves before Book 1 (title page, dedication, preface, privileges, index) are listed as
  **Front matter**. Each book's prefaces and closing lines are entries in the contents, in
  reading order.
- Expansions show the supplied letters dimmed. Marginal notes appear in small brackets where
  they stand, woodcuts as ❦ with their caption, and illegible letters as […].
- Facsimiles open the Wellcome Collection page images.
- Side-by-side pairing goes by chapter number. Mattioli's numbering is his own, so his
  chapters do not line up with Wellmann's or Sprengel's.

## 0.2.1-alpha — 2026-10-07

- A chapter that opens with its own page break no longer also lists the page before it, so
  the facsimile opens on the right page. Affected: the Sprengel 1829 praefatio (Greek and
  Latin; it opened one leaf early), Berendes English 1.46, 5.5, 5.28, 5.41, 5.64 and 5.80,
  and the Berendes Sachregister. Text is unchanged.

## 0.2.0-alpha — 2026-10-07

Reading on phones and small tablets (up to 900px wide).

- One edition at a time, with a **1/2** button in the bottom bar to swap between the left
  (primary) and right (comparison) edition. Routes are unchanged, so a link opens the same
  pair on any device.
- Bottom navigation bar: menu, previous chapter, current chapter (tap for contents), next
  chapter, facsimile. While the facsimile is open, the arrows turn its pages instead.
- Menu drawer with both edition pickers, Pages, Lineation, Page furniture and reading settings.
- Contents drawer with a filter that matches chapter numbers and titles, ignoring accents.
- Notes and apparatus open as a sheet above the bottom bar; focus returns to the note mark
  when it closes.
- Facsimile fills the screen, with pinch, double-tap and drag gestures.
- 44px touch targets, a skip link to the text, and focus kept inside open drawers.

Every width:

- **Reading settings**: text size and a night theme. These and the last reading position
  (route and scroll) are kept in the browser on this device only.
- The settings panel shows the reader version and the pinned corpus bundle.
- Clicking outside a note closes it; Escape closes a note before anything else.

Desktop keeps facing pages, the contents rail and the facsimile side pane. The controls
are the same as before, now in one top bar that wraps on narrower screens.

## 0.1.0-alpha — 2026-10-07

The first public reader, at <https://alchemiesofscent.github.io/dioscorides-reader/>.
Tagged retrospectively at the state deployed before the phone layout.

- Parallel reading of Wellmann 1906, Sprengel 1829 (Greek and Latin), Sprengel's 1830
  commentary (Latin, with a draft English translation) and Berendes 1902 (German, with
  English), built from one pinned edition-workbench corpus release.
- Notes, critical apparatus and commentary in popovers; a chapter's Notes section lists the
  notes its own marks cite; printer's errors shown as printed, with the correction on hover;
  Sperrdruck shown.
- Lineation and page-furniture views; page breaks linked to facsimiles from Archive.org,
  Heidelberg and the BBAW.
- Sprengel 1829 page view preserving physical lines, linked to chapter routes, with note
  markers linked to their notes.
- Berendes front matter, errata and Sachregister (German and English), with a filter.
- Source and credits from the verified TEI headers.
- Public build without Beck 2020 (in copyright), deployed to GitHub Pages from `main`.
- Chapters are paired by equal chapter number: provisional, not a scholarly concordance.
