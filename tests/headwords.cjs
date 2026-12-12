/* The contents search (web/headwords.js): a chapter found by any name of its subject, in any language. */
const { test } = require("node:test");
const assert = require("node:assert/strict");
const H = require("../web/headwords.js");

const pairing = (keys) => ({ to_wellmann: Object.fromEntries(keys.map((k) => [k, [k]])), status: "proposed" });
const MANIFEST = {
  editions: {
    wellmann1906: { label: "Wellmann 1906 (Greek, critical)", books: [
      { n: "1", chapters: [{ n: "praef", label: "Praefatio" }, { n: "1", label: "Περὶ Ἴριδος" },
        { n: "2", label: "Περὶ Ἀκόρου" }, { n: "3", label: "Περὶ Μήου" }] },
      { n: "2", chapters: [{ n: "178RV", label: "[178 RV]", recension: true }] },
    ] },
    berendes1902: { label: "Berendes 1902 (German)", pairing: pairing(["1.1", "1.2", "1.3"]), books: [
      { n: "front", label: "Front matter", chapters: [{ n: "matter", label: "Vorwort / Einleitung" }] },
      { n: "1", chapters: [{ n: "praef", label: "Praefatio" }, { n: "1", label: "Cap. 1. Περὶ Ἴριδος. Iris." },
        { n: "2", label: "Cap. 2. Περὶ Ἀκόρου. Akoron." }, { n: "3", label: "Cap. 3. Περὶ Μήου. Bärwurz." }] },
    ] },
    mattioli1554: { label: "Mattioli 1554 (Latin, with commentary)", pairing: pairing(["1.1", "1.2", "1.3"]), books: [
      { n: "1", chapters: [{ n: "1", label: "Ἶρις. IRIS. CAP. I." }, { n: "2", label: "Ἄκορον. ACORVM. CAP. II." },
        { n: "3", label: "Μῆον. MEON. CAP. III." }] },
    ] },
    gunther1934: { label: "Gunther 1934 (Goodyer's English, 1655)", pairing: pairing(["1.1", "1.2"]), books: [
      { n: "1", chapters: [{ n: "1", label: "1. IRIS. Iris Germanica or I. florentina" },
        { n: "2", label: "2. AKORON. Iris Pseudacorus" }] },
      { n: "back", label: "Back matter", chapters: [{ n: "index", label: "Index of plants" }] },
    ] },
  },
};
const NAMES = {
  schema: "dioscorides-reader-names/1",
  editions: { berendes1902: "Berendes 1902", desmoulins1572: "Des Moulins 1572" },
  languages: { deu: "German", fra: "French" },
  names: { "1.3": [["Gilge", "berendes1902", "deu", "index name"], ["meon (Baldmoney)", "aos", "", "group label"],
    ["De la Meon", "desmoulins1572", "fra", "chapter title"]] },
};

test("folding ignores accents, case, final sigma, curly apostrophes and Latin u/v, i/j", () => {
  assert.equal(H.fold("Ἶρις"), "ιρισ");
  assert.equal(H.fold("Περὶ Ἀκόρου"), "περι ακορου");
  assert.equal(H.fold("ACORVM"), "acorum");
  assert.equal(H.fold("yrjs illjrjca"), "yris illirica");
  assert.equal(H.fold("Bärwurz"), "barwurz");
  assert.equal(H.fold("Hart’s horn"), "hart's horn");
  assert.equal(H.fold("Cæſar"), "caesar");
});

test("a chapter title as a name has no chapter number", () => {
  assert.equal(H.cleanTitle("Cap. 3. Περὶ Μήου. Bärwurz."), "Περὶ Μήου. Bärwurz.");
  assert.equal(H.cleanTitle("Chapter I. On Iris."), "On Iris.");
  assert.equal(H.cleanTitle("2. AKORON. Iris Pseudacorus"), "AKORON. Iris Pseudacorus");
  assert.equal(H.cleanTitle("Ἄκορον. ACORVM. CAP. II."), "Ἄκορον. ACORVM.");
  assert.equal(H.cleanTitle("Cap. 5 (7). Περὶ Γλυκυῤῥίζης. Süssholz."), "Περὶ Γλυκυῤῥίζης. Süssholz.");
  assert.equal(H.cleanTitle("6. °6. ARISTOLOCHIA KLEMATITIS."), "ARISTOLOCHIA KLEMATITIS.");
  assert.equal(H.cleanTitle("Caput 151"), "");
  assert.equal(H.cleanTitle("Chapter III."), "");
  assert.equal(H.cleanTitle("Capillus Veneris"), "Capillus Veneris");
  assert.equal(H.cleanTitle("Iris. De la flambe"), "Iris. De la flambe");
});

test("a chapter is found by its own number or title, without a hint", () => {
  const index = H.headwordIndex(MANIFEST);
  const found = H.searchChapters(index, MANIFEST, "gunther1934", "iris");
  assert.deepEqual([...found.chapters.keys()], ["1.1", "1.2"]);
  assert.equal(found.chapters.get("1.1"), null);
  assert.deepEqual([...H.searchChapters(index, MANIFEST, "gunther1934", "1.2").chapters.keys()], []);
  assert.deepEqual([...H.searchChapters(index, MANIFEST, "gunther1934", "Index").chapters.keys()], ["back.index"]);
  assert.equal(H.searchChapters(index, MANIFEST, "gunther1934", "  "), null);
});

test("a name in another edition finds the chapter through the concordance, with the name that matched", () => {
  const index = H.headwordIndex(MANIFEST);
  const latin = H.searchChapters(index, MANIFEST, "gunther1934", "acorum");
  assert.deepEqual([...latin.chapters.keys()], ["1.2"]);
  assert.equal(H.viaText(latin.chapters.get("1.2")), "Mattioli 1554 (Latin, with commentary) · Ἄκορον. ACORVM.");
  const greek = H.searchChapters(index, MANIFEST, "berendes1902", "ἶρις");
  assert.equal(H.viaText(greek.chapters.get("1.1")), "Mattioli 1554 (Latin, with commentary) · Ἶρις. IRIS.");
  const german = H.searchChapters(index, MANIFEST, "mattioli1554", "barwurz");
  assert.equal(H.viaText(german.chapters.get("1.3")), "Berendes 1902 (German) · Περὶ Μήου. Bärwurz.");
});

test("a matching Wellmann chapter the edition lacks is listed apart", () => {
  const index = H.headwordIndex(MANIFEST);
  const found = H.searchChapters(index, MANIFEST, "gunther1934", "Bärwurz");
  assert.equal(found.chapters.size, 0);
  assert.deepEqual(found.elsewhere.map((e) => [e.book, e.ch, e.label]), [["1", "3", "Περὶ Μήου"]]);
  assert.equal(found.elsewhere[0].via.source, "Berendes 1902 (German)");
  assert.deepEqual(H.searchChapters(index, MANIFEST, "wellmann1906", "Bärwurz").elsewhere, []);
});

test("front and back matter and recensions name no Wellmann chapter", () => {
  const index = H.headwordIndex(MANIFEST);
  assert.equal(index.has("front.matter"), false);
  assert.equal(index.has("2.178RV"), false);
  const found = H.searchChapters(index, MANIFEST, "mattioli1554", "Vorwort");
  assert.equal(found.chapters.size + found.elsewhere.length, 0);
  assert.equal(H.searchChapters(index, MANIFEST, "mattioli1554", "RV").elsewhere.length, 0);
});

test("the concordance's names join the editions' titles", () => {
  const index = H.headwordIndex(MANIFEST, NAMES);
  const index_name = H.searchChapters(index, MANIFEST, "mattioli1554", "gilge");
  assert.equal(H.viaText(index_name.chapters.get("1.3")), "Berendes 1902 (German), index · Gilge");
  const ours = H.searchChapters(index, MANIFEST, "mattioli1554", "baldmoney");
  assert.equal(H.viaText(ours.chapters.get("1.3")), "AoS name (proposed) · meon (Baldmoney)");
  const french = H.searchChapters(index, MANIFEST, "gunther1934", "de la meon");
  assert.equal(french.elsewhere[0].via.source, "Des Moulins 1572 (French)");
  assert.equal(H.searchChapters(H.headwordIndex(MANIFEST), MANIFEST, "mattioli1554", "gilge").chapters.size, 0);
});

test("a long name is shortened at a word", () => {
  const via = { source: "Gunther 1934", name: "ALPHA. Some very long English rendering of a name that runs on and on" };
  assert.equal(H.viaText(via), "Gunther 1934 · ALPHA. Some very long English rendering of a name that runs…");
  assert.equal(H.viaText(via, "alpha"), H.viaText(via));
  const late = { source: "Berendes 1902 (English, machine translation)",
    name: "Περὶ στύψεως ἰρίνου. Die Verdichtung des Schwertlilienöls [Compression of iris oil]." };
  assert.equal(H.viaText(late, "iris"),
    "Berendes 1902 (English, machine translation) · …[Compression of iris oil].");
  assert.equal(H.sourceLabel("Dioscorides Longobardus (Latin, Clm 337; ed. Hofmann 1883–1903)"),
    "Dioscorides Longobardus (Latin, Clm 337)");
});

test("the in-house English's chapter names find the chapter in the other editions", () => {
  const manifest = JSON.parse(JSON.stringify(MANIFEST));
  manifest.editions.inhouse = {
    label: "In-house English (model-assisted draft, not reviewed; not for citation)",
    derived_labels: "English names of the chapters' subjects", pairing: pairing(["1.3"]),
    books: [{ n: "1", chapters: [{ n: "3", label: "Mountain nard" }] }] };
  const index = H.headwordIndex(manifest);
  const found = H.searchChapters(index, manifest, "gunther1934", "mountain nard");
  const [via] = [...found.chapters.values()].concat(found.elsewhere.map((e) => e.via));
  assert.ok(via, "a chapter is found through the in-house name");
  assert.equal(H.viaText(via, "mountain nard"), "In-house English (model-assisted draft, not reviewed) · Mountain nard");
});
