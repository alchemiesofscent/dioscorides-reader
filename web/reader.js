/* Dioscorides parallel reader.
   Data: data/manifest.json + data/{edition}/book-{n}.json
   (built by python -m dioscorides_reader build). Serve the repo root with
   `python -m dioscorides_reader serve --directory dist`; open /reader.html. */

(function () {
  "use strict";

  const DATA = "data";
  const NONE = "-";
  const state = { edL: null, edR: null, book: null, ch: null };
  let renderGeneration = 0;
  let manifest = null;
  const chunkCache = new Map(); // "edition/book" -> Promise<chunk>

  const $ = (sel) => document.querySelector(sel);
  // The compact layout (mobile.css) shows one pane and lays the facsimile over it.
  const compact = window.matchMedia("(max-width: 900px)");
  const facsCoversText = () => compact.matches && !$("#facs").hidden;
  const paneL = $("#paneL"), paneR = $("#paneR");
  const pickL = $("#pickL"), pickR = $("#pickR");
  const toc = $("#toc"), popover = $("#popover");

  // ---------- data ----------

  async function loadManifest() {
    const res = await fetch(`${DATA}/manifest.json`);
    if (!res.ok) throw new Error(`manifest.json: HTTP ${res.status}`);
    manifest = await res.json();
    const version = $("#readerVersion");
    if (version && manifest.reader_version) {
      version.textContent = `Reader ${manifest.reader_version} · corpus ${manifest.bundle_id.slice(0, 12)}`;
    }
  }

  function loadChunk(edition, book) {
    const key = `${edition}/${book}`;
    if (!chunkCache.has(key)) {
      chunkCache.set(key, fetch(`${DATA}/${edition}/book-${book}.json`).then((r) => {
        if (!r.ok) throw new Error(`book-${book}.json: HTTP ${r.status}`);
        return r.json();
      }));
    }
    return chunkCache.get(key);
  }

  // ---------- routing ----------

  function parseHash() {
    const m = location.hash.match(/^#\/([^/]+)\/([^/]+)\/([^.]+)\.(.+)$/);
    if (!m) return null;
    const [, edL, edR, book, ch] = m;
    if (!manifest.editions[edL]) return null;
    if (edR !== NONE && !manifest.editions[edR]) return null;
    return { edL, edR, book, ch };
  }

  function writeHash() {
    const h = `#/${state.edL}/${state.edR}/${state.book}.${state.ch}`;
    if (location.hash !== h) location.hash = h; // triggers render via hashchange
    else render();
  }

  function defaultRoute() {
    const keys = Object.keys(manifest.editions);
    const edL = keys.includes("sprengel1829-grc") ? "sprengel1829-grc" : keys[0];
    // Builds may omit streams (a public build has no Beck), so never pair a stream with itself.
    const edR = ["beck2020", "sprengel1829-lat"].find((key) => keys.includes(key))
      || keys.find((key) => key !== edL) || NONE;
    const book = manifest.editions[edL].books[0];
    const ch = book.chapters[0];
    return { edL, edR, book: book.n, ch: ch.n };
  }

  // ---------- chapter list helpers ----------

  function flatChapters(edition) {
    const out = [];
    for (const book of manifest.editions[edition].books) {
      for (const ch of book.chapters) out.push({ book: book.n, ch: ch.n, label: ch.label });
    }
    return out;
  }

  function currentIndex() {
    const flat = flatChapters(state.edL);
    return { flat, i: flat.findIndex((c) => c.book === state.book && c.ch === state.ch) };
  }

  function step(delta) {
    const { flat, i } = currentIndex();
    const next = flat[i + delta];
    if (!next) return;
    state.book = next.book;
    state.ch = next.ch;
    writeHash();
  }

  // ---------- pairing through Wellmann ----------
  // An edition with concordance rows (manifest pairing.to_wellmann) maps its chapters to
  // Wellmann's; the other pane shows the chapters of its own edition that render the same
  // Wellmann chapter(s). Editions without rows pair by identical key, as before.

  const CHAPTER_KEY = /^\d+[A-Za-z]*$/;
  const inverseCache = new Map();

  function toWellmann(edition, book, ch) {
    const pairing = manifest.editions[edition].pairing;
    const key = `${book}.${ch}`;
    if (!pairing) return [key];
    if (key in pairing.to_wellmann) return pairing.to_wellmann[key];
    return CHAPTER_KEY.test(ch) ? [] : [key];   // a chapter without rows has no counterpart; sections pair by key
  }

  function fromWellmann(edition, wkeys) {
    const pairing = manifest.editions[edition].pairing;
    if (!pairing) return wkeys;
    if (!inverseCache.has(edition)) {
      const inverse = new Map();
      for (const c of flatChapters(edition)) {
        for (const w of pairing.to_wellmann[`${c.book}.${c.ch}`] || []) {
          if (!inverse.has(w)) inverse.set(w, []);
          inverse.get(w).push(`${c.book}.${c.ch}`);
        }
      }
      inverseCache.set(edition, inverse);
    }
    const inverse = inverseCache.get(edition);
    const out = [];
    for (const w of wkeys) {
      const own = inverse.get(w) || (CHAPTER_KEY.test(w.slice(w.indexOf(".") + 1)) ? [] : [w]);
      for (const k of own) if (!out.includes(k)) out.push(k);
    }
    return out;
  }

  // What part of Wellmann's chapters a chapter renders: [Wellmann chapter, from word, to word, label];
  // from/to null for a whole chapter. pairing.spans holds only the chapters linked to a part
  // (a section or a span of words: 1.42.1); two parts of one Wellmann chapter pair where they overlap.
  function spansOf(edition, key) {
    const pairing = manifest.editions[edition].pairing;
    const spans = pairing && pairing.spans && pairing.spans[key];
    if (spans) return spans;
    return (pairing ? pairing.to_wellmann[key] || [] : [key]).map((w) => [w, null, null, w]);
  }
  function overlaps(a, b) {
    if (a[0] !== b[0]) return false;
    if (a[1] === null || b[1] === null) return true;
    return a[1] < b[2] && b[1] < a[2];
  }

  // What part of a target chapter to show (Sean, 2026-10-09: "can the view simply display that portion"):
  // Wellmann's chapter when the left chapter renders only some of its sections or words (Gunther 1.52 =
  // Wellmann 1.42.2), or an edition's chapter that renders more Wellmann chapters than the left one (Gunther 1.4
  // is Wellmann 1.4 and 1.5; beside Wellmann 1.5 only its part). null: the whole chapter.
  // A target text paired through keys of its own (pairing.target: the treatises on poisons, V1.n and V2.n, which
  // Mattioli's Book 6 renders) is shown as Wellmann is.
  function selectionFor(edition, mine, key) {
    const pe = manifest.editions[edition].pairing;
    if (!pe || pe.target) {
      const pivot = pe ? (pe.to_wellmann[key] || [key])[0] : key;
      const sels = mine.filter((m) => m[0] === pivot);
      if (!sels.length || sels.some((m) => !m[4])) return null;
      return { sels: sels.map((m) => m[4]), label: viaLabel(sels.map((m) => m[3])) };
    }
    const parts = pe.parts && pe.parts[key];
    if (!parts) return null;
    const mineW = new Set(mine.map((m) => m[0]));
    const theirs = pe.to_wellmann[key] || [];
    const shared = theirs.filter((w) => mineW.has(w));
    if (shared.length === theirs.length || !shared.every((w) => parts[w])) return null;
    const siblings = theirs.filter((w) => !mineW.has(w) && parts[w] && parts[w].sub).map((w) => parts[w]);
    return { sels: shared.map((w) => parts[w]), siblings, label: `the part rendering Wellmann ${shared.join(", ")}` };
  }

  // "Wellmann 1.42.1, 1.43", or the treatise's own label ("De venenatis animalibus 2 (part)").
  const TREATISES = { V1: "De venenis", V2: "De venenatis animalibus" };
  function viaLabel(labels) {
    labels = labels.map((l) => l.replace(/^(V[12])\.(\S+)/, (_, t, n) => `${TREATISES[t]} ${n}`));
    const w = labels.filter((l) => /^\d/.test(l)), other = labels.filter((l) => !/^\d/.test(l));
    return [w.length ? `Wellmann ${w.join(", ")}` : "", ...other].filter(Boolean).join(", ");
  }

  // The chapters of `edition` that answer the route's chapter in `from` (the left edition).
  function pairedTargets(from, edition, route) {
    const plain = [{ book: route.book, ch: route.ch }];
    if (from === edition) return { targets: plain, note: "" };
    const isRecension = (ed, book, ch) => {
      const b = manifest.editions[ed].books.find((b) => b.n === book);
      return b && b.chapters.some((c) => c.n === ch && c.recension);
    };
    if (isRecension(from, route.book, route.ch)) return { targets: [], note: "Recension: no translation counterpart" };
    const pf = manifest.editions[from].pairing, pe = manifest.editions[edition].pairing;
    if (!pf && !pe) return isRecension(edition, route.book, route.ch)
      ? { targets: [], note: "Recension: no translation counterpart" } : { targets: plain, note: "" };
    const wkeys = toWellmann(from, route.book, route.ch);
    const keys = fromWellmann(edition, wkeys);
    // a section key the other edition does not have (front matter, a preface it lacks) is no counterpart
    const present = new Set(flatChapters(edition).map((c) => `${c.book}.${c.ch}`));
    const mine = spansOf(from, `${route.book}.${route.ch}`);
    const inChapter = keys.filter((k) => present.has(k) && !isRecension(edition, ...k.split(".")));
    const overlapping = inChapter.filter((k) => spansOf(edition, k).some((t) => mine.some((m) => overlaps(m, t))));
    const kept = overlapping.length ? overlapping : inChapter;
    const labels = [...new Set(mine.map((m) => m[3]))];
    const targets = kept.map((k) => {
      const i = k.indexOf(".");
      return { book: k.slice(0, i), ch: k.slice(i + 1), select: selectionFor(edition, mine, k) };
    });
    const status = [pf, pe].some((p) => p && p.status !== "checked") ? "proposed concordance" : "concordance";
    const same = targets.length === 1 && targets[0].book === route.book && targets[0].ch === route.ch;
    const via = pf && !pf.target && wkeys.length && !(wkeys.length === 1 && wkeys[0] === `${route.book}.${route.ch}`)
      ? ` = ${viaLabel(labels)}` : "";
    const note = same ? "" : `${manifest.editions[from].label} ${route.book}.${route.ch}`
      + (wkeys.length ? `${via} = ${manifest.editions[edition].label} ${kept.length ? kept.join(", ") : "(none)"}`
        : " has no Wellmann counterpart")
      + ` · ${status}`;
    return { targets, note };
  }

  // ---------- rendering ----------

  function editionOptions(select, value, allowNone) {
    select.innerHTML = "";
    if (allowNone) {
      const opt = document.createElement("option");
      opt.value = NONE;
      opt.textContent = "— single pane —";
      select.appendChild(opt);
    }
    for (const [key, ed] of Object.entries(manifest.editions)) {
      const opt = document.createElement("option");
      opt.value = key;
      opt.textContent = ed.label;
      select.appendChild(opt);
    }
    select.value = value;
  }

  function buildToc() {
    toc.innerHTML = "";
    const ed = manifest.editions[state.edL];
    // The search finds a chapter by its number or title, or by any name of its subject in another edition
    // (web/headwords.js); the compact layout adds the drawer's heading (mobile.js).
    const search = document.createElement("div");
    search.className = "contents-search";
    const input = document.createElement("input");
    input.type = "search";
    input.placeholder = "Find a chapter or name, any language…";
    input.setAttribute("aria-label", "Find a chapter by number, title or a name in any language");
    const status = document.createElement("p");
    status.className = "contents-status";
    status.setAttribute("role", "status");
    search.appendChild(input);
    search.appendChild(status);
    toc.appendChild(search);
    input.addEventListener("input", () => {
      requestHeadwordNames();
      filterToc(input.value);
    });
    for (const book of ed.books) {
      const det = document.createElement("details");
      det.className = "book";
      det.open = book.n === state.book;
      const sum = document.createElement("summary");
      sum.textContent = book.label || `Book ${book.n}`;
      det.appendChild(sum);
      for (const ch of book.chapters) {
        const a = document.createElement("a");
        a.href = `#/${state.edL}/${state.edR}/${book.n}.${ch.n}`;
        a.dataset.key = `${book.n}.${ch.n}`;
        a.innerHTML = `<span class="n">${ch.n}</span><span class="t"></span>`;
        const title = a.querySelector(".t");
        title.textContent = ch.label || "";
        const via = document.createElement("small");
        via.className = "via";
        via.hidden = true;
        title.appendChild(via);
        if (book.n === state.book && ch.n === state.ch) {
          a.className = "current";
        }
        det.appendChild(a);
      }
      toc.appendChild(det);
    }
    const elsewhere = document.createElement("section");
    elsewhere.className = "contents-elsewhere";
    elsewhere.hidden = true;
    toc.appendChild(elsewhere);
    const cur = toc.querySelector("a.current");
    if (cur) cur.scrollIntoView({ block: "center" });
  }

  // ---------- headword search ----------

  let headwordNames = null, headwordIndex = null, namesRequested = false;

  function headwords() {
    if (!headwordIndex) headwordIndex = window.DioscoridesHeadwords.headwordIndex(manifest, headwordNames);
    return headwordIndex;
  }

  // The concordance's names (data/headword-names.json) are fetched at the first search; a build without
  // them searches the editions' own titles.
  function requestHeadwordNames() {
    if (namesRequested || !manifest.headword_names) return;
    namesRequested = true;
    fetch(`${DATA}/${manifest.headword_names.file}`).then((r) => (r.ok ? r.json() : null)).then((data) => {
      if (!data || data.schema !== "dioscorides-reader-names/1") return;
      headwordNames = data;
      headwordIndex = null;
      const input = toc.querySelector(".contents-search input");
      if (input && input.value.trim()) filterToc(input.value);
    }).catch(() => {});
  }

  function filterToc(query) {
    const H = window.DioscoridesHeadwords;
    const found = H ? H.searchChapters(headwords(), manifest, state.edL, query) : null;
    let shown = 0;
    for (const det of toc.querySelectorAll(".book")) {
      let hits = 0;
      for (const a of det.querySelectorAll("a")) {
        const match = !found || found.chapters.has(a.dataset.key);
        const via = found && found.chapters.get(a.dataset.key);
        a.hidden = !match;
        const hint = a.querySelector(".via");
        hint.hidden = !via;
        hint.textContent = via ? H.viaText(via, query) : "";
        if (match) hits++;
      }
      det.hidden = !hits;
      if (found) det.open = !!hits;
      shown += hits;
    }
    const elsewhere = toc.querySelector(".contents-elsewhere");
    elsewhere.innerHTML = "";
    elsewhere.hidden = !found || !found.elsewhere.length;
    if (found && found.elsewhere.length) {
      const heading = document.createElement("h3");
      heading.textContent = `Not in ${H.sourceLabel(manifest.editions[state.edL].label)}`;
      elsewhere.appendChild(heading);
      // Wellmann on the left; the comparison edition stays on the right.
      const right = state.edR === "wellmann1906" ? state.edL : state.edR;
      for (const item of found.elsewhere) {
        const a = document.createElement("a");
        a.href = `#/wellmann1906/${right}/${item.book}.${item.ch}`;
        a.innerHTML = `<span class="n"></span><span class="t"></span>`;
        a.querySelector(".n").textContent = `${item.book}.${item.ch}`;
        const title = a.querySelector(".t");
        title.textContent = `Wellmann · ${item.label}`;
        const hint = document.createElement("small");
        hint.className = "via";
        hint.textContent = H.viaText(item.via, query);
        title.appendChild(hint);
        elsewhere.appendChild(a);
      }
    }
    const status = toc.querySelector(".contents-status");
    const more = found ? found.elsewhere.length : 0;
    const counts = [shown ? `${shown} chapter${shown === 1 ? "" : "s"}` : "", more ? `${more} ${shown ? "more " : ""}in Wellmann` : ""];
    status.textContent = !found ? "" : counts.filter(Boolean).join(", ") || "No chapter or name matches";
  }

  function renderCredits(pane, edition, metadata) {
    const details = pane.querySelector(".edition-credits");
    if (details.dataset.edition === edition) return;
    details.dataset.edition = edition;
    details.open = false;
    details.querySelector("summary").setAttribute("aria-label", `Source and credits for ${metadata.label}`);
    const content = details.querySelector(".credits-content");
    content.replaceChildren();
    const sections = metadata.credits?.sections || [];
    if (!sections.length) {
      const empty = document.createElement("p");
      empty.textContent = "Source and credit details are not recorded in this edition’s metadata.";
      content.appendChild(empty);
      return;
    }
    for (const section of sections) {
      const heading = document.createElement("h3");
      heading.textContent = section.title;
      content.appendChild(heading);
      const list = document.createElement("dl");
      for (const entry of section.entries) {
        const label = document.createElement("dt");
        label.textContent = entry.label;
        const description = document.createElement("dd");
        const text = document.createElement("span");
        text.textContent = entry.text;
        description.appendChild(text);
        const links = document.createElement("ul");
        links.className = "credits-links";
        for (const link of entry.links || []) {
          // Defence in depth for generated metadata: no HTML, relative URLs or
          // executable URL schemes are inserted into the reading surface.
          let url;
          try { url = new URL(link.href); } catch (_error) { continue; }
          if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) continue;
          const item = document.createElement("li");
          const anchor = document.createElement("a");
          anchor.textContent = link.text === entry.text ? "Open reference" : link.text;
          anchor.href = url.href;
          anchor.target = "_blank";
          anchor.rel = "noopener noreferrer";
          item.appendChild(anchor);
          links.appendChild(item);
        }
        if (links.children.length) description.appendChild(links);
        list.appendChild(label);
        list.appendChild(description);
      }
      content.appendChild(list);
    }
  }

  // ---------- showing part of a chapter ----------
  // A selector names sections ({from, to}), or words ({sub: "first[n]-last[m]"}, in a section or a named block
  // of the chapter). Words are found as the concordance counts them (tools/tokens.py): runs of letters and
  // digits in the chapter's running text, headings, labels, note marks and figures left out, a word broken
  // at a line end joined; form[n] is the n-th word of that form. Not found: the whole chapter is shown.
  const SKIP = "h3, .chapter-head, .eol-hyphen, .block-label, .figure, a.fnref, sup, .note-inline, .note-folio, .tr-note, .fw, .milestone, .commentary, .endnotes";
  const UNITS = { translation: ".dioscorides-text" };
  const formKey = (f) => f.normalize("NFC").replace(/[-‐᾿’ʼ'·\u00B2\u00B3\u00B9\u2070-\u209F]/g, "");
  const partSettingKey = "dioscorides-part-only-v1";
  let onlyMatchingPart = true;
  try { onlyMatchingPart = localStorage.getItem(partSettingKey) !== "false"; } catch (_) {}

  function syncPartSetting(button) {
    button.textContent = `Only the matching part: ${onlyMatchingPart ? "on" : "off"}`;
    button.classList.toggle("active", onlyMatchingPart);
    button.setAttribute("aria-pressed", String(onlyMatchingPart));
  }

  function toggleMatchingPart() {
    onlyMatchingPart = !onlyMatchingPart;
    try { localStorage.setItem(partSettingKey, String(onlyMatchingPart)); } catch (_) {}
    syncPartSetting($("#onlyMatchingPart"));
    return render();
  }

  function bindPartSetting() {
    const button = document.createElement("button");
    button.id = "onlyMatchingPart";
    button.type = "button";
    button.className = "btn";
    syncPartSetting(button);
    button.addEventListener("click", toggleMatchingPart);
    $("#readerSettings").prepend(button);
  }

  function wordsOf(scope) {
    const doc = scope.ownerDocument;
    const walker = doc.createTreeWalker(scope, 4, {
      acceptNode: (n) => (n.parentElement && n.parentElement.closest(SKIP) && scope.contains(n.parentElement.closest(SKIP))) ? 2 : 1 });
    let text = "";
    const at = [];
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      for (let i = 0; i < n.data.length; i++) at.push([n, i]);
      text += n.data;
    }
    const words = [];
    for (const m of text.matchAll(/[\p{L}\p{M}\p{N}]+/gu)) words.push({ start: m.index, end: m.index + m[0].length, form: formKey(m[0]) });
    return { words, at, text };
  }

  function findForm(words, spec) {
    const m = spec.match(/^(.+?)(?:\[(\d+)\])?$/);
    const want = formKey(m[1]);
    let n = Number(m[2] || 1);
    for (let i = 0; i < words.length; i++) if (words[i].form === want && --n === 0) return i;
    return -1;
  }

  // a part ends at its last word, or where the next part of the chapter begins (the texts the concordance and
  // the page cut into words may differ a little; the first words are enough)
  // A part's first words (lead, from the concordance): found together they place it; not found, no part
  // is shown (a single word and its count can land on the wrong occurrence when the texts cut words
  // differently).
  function findSeq(words, want) {
    for (let i = 0; i + want.length <= words.length; i++) {
      if (want.every((w, k) => words[i + k].form === w)) return i;
    }
    return -1;
  }
  function findLead(words, lead) {
    const want = lead.map(formKey).filter(Boolean);   // a footnote number is no word on the page
    let i = findSeq(words, want);
    if (i >= 0 || want.length < 3) return i;
    // a word of the three cut differently on the page: two of them in sequence
    i = findSeq(words, want.slice(0, 2));
    if (i >= 0) return i;
    i = findSeq(words, want.slice(1));
    return i > 0 ? i - 1 : -1;
  }

  function cutWords(scope, sub, siblings = [], lead = null) {
    const [a, b] = sub.split("-");
    const { words, at, text } = wordsOf(scope);
    const i = lead && lead.length ? findLead(words, lead) : findForm(words, a);
    if (i < 0) return null;
    const next = siblings.map((x) => (x.lead && x.lead.length ? findLead(words, x.lead)
      : findForm(words, x.sub.split("-")[0]))).filter((k) => k > i);
    let j = next.length ? Math.min(...next) - 1 : findForm(words, b || a);
    if (j < i) j = next.length ? Math.min(...next) - 1 : words.length - 1;
    // Keep closing punctuation, including spaces before it, but leave the next word alone.
    const punctuation = text.slice(words[j].end).match(/^(?:\s*[.,··;:?!\p{Pe}\p{Pf}"'])+/u);
    const end = words[j].end + (punctuation ? punctuation[0].length : 0);
    const range = scope.ownerDocument.createRange();
    const s = at[words[i].start], e = at[end - 1];
    range.setStart(s[0], s[1]);
    range.setEnd(e[0], e[1] + 1);
    const div = scope.ownerDocument.createElement("div");
    div.appendChild(range.cloneContents());
    return div.innerHTML;
  }

  function selectPart(html, select) {
    const tpl = document.createElement("template");
    tpl.innerHTML = html;
    const root = tpl.content.querySelector(".chapter");
    if (!root) return null;
    const out = [];
    for (const sel of select.sels) {
      if (sel.from !== undefined) {
        const sections = [...root.querySelectorAll(":scope > section.section")];
        const i = sections.findIndex((x) => x.dataset.n === sel.from), j = sections.findIndex((x) => x.dataset.n === sel.to);
        if (i < 0 || j < i) return null;
        out.push(sections.slice(i, j + 1).map((x) => x.outerHTML).join(""));
        continue;
      }
      const scope = sel.section ? root.querySelector(`:scope > section.section[data-n="${sel.section}"]`)
        : sel.unit ? root.querySelector(UNITS[sel.unit] || `[data-n="${sel.unit}"]`) : root;
      const part = scope && cutWords(scope, sel.sub, select.siblings || [], sel.lead);
      if (!part) return null;
      out.push(`<p class="part-words">${part}</p>`);
    }
    const head = root.querySelector(":scope > h3");
    return `<div class="chapter part" data-n="${root.dataset.n}">${head ? head.outerHTML : ""}${out.join('<p class="part-gap">…</p>')}</div>`;
  }

  async function renderPane(pane, edition, route, generation, paired = null) {
    const head = pane.querySelector(".pane-head");
    const body = pane.querySelector(".pane-body");
    pane._chapter = null;
    pane._chunk = null;
    if (edition === NONE) {
      pane.classList.add("hidden");
      return;
    }
    pane.classList.remove("hidden");
    const ed = manifest.editions[edition];
    renderCredits(pane, edition, ed);
    pane.dataset.lang = ed.lang;
    const status = typeof ed.status === "string" ? ed.status.replaceAll("_", " ") : "";
    const targets = paired ? paired.targets : [{ book: route.book, ch: route.ch }];
    const shown = targets.map((t) => `${t.book}.${t.ch}`).join(", ") || "—";
    head.textContent = `${ed.label} · ${shown}${status ? ` · ${status}` : ""}`;
    body.textContent = "Loading…";
    const banner = paired && paired.note
      ? `<p class="pairing-note">${paired.note.replace(/&/g, "&amp;").replace(/</g, "&lt;")}</p>` : "";
    if (!targets.length) {
      body.innerHTML = banner || `<p>No counterpart in ${ed.label}.</p>`;
      return;
    }
    const parts = [];
    let chunk = null, chapter = null;
    for (const target of targets) {
      let part;
      try {
        part = await loadChunk(edition, target.book);
      } catch (err) {
        if (generation !== renderGeneration) return;
        body.textContent = `Book ${target.book} is not available in this edition (${err.message}).`;
        pane._chunk = null;
        return;
      }
      if (generation !== renderGeneration) return;
      const found = part.chapters[target.ch];
      if (!found) {
        parts.push(`<p>Chapter ${target.book}.${target.ch} is not in ${ed.label}.</p>`);
        continue;
      }
      if (!chapter) { chunk = part; chapter = found; }
      let html = found.html;
      const shownPart = target.select ? selectPart(found.html, target.select) : null;
      if (shownPart) {
        html = `<p class="part-bar">Matching part: ${target.select.label.replace(/&/g, "&amp;").replace(/</g, "&lt;")} · `
          + `<button type="button" class="btn part-toggle" aria-pressed="${onlyMatchingPart}">`
          + `Only the matching part: ${onlyMatchingPart ? "on" : "off"}</button></p>${onlyMatchingPart ? shownPart : html}`;
      }
      const sigla = (found.sigla || []).join("");
      const noteIds = found.noteIds || [];
      if (sigla || noteIds.length) {
        const items = noteIds
          .map((id) => `<li id="en-${id}">${part.notes[id] || ""}</li>`)
          .join("");
        html += `<section class="endnotes"><h4>Notes</h4>${sigla}${items ? `<ol>${items}</ol>` : ""}</section>`;
      }
      parts.push(html);
    }
    pane._chunk = chunk;
    if (!chapter) {
      body.innerHTML = banner + parts.join("");
      return;
    }
    body.innerHTML = banner + parts.join("");
    for (const button of body.querySelectorAll("button.part-toggle")) {
      button.addEventListener("click", toggleMatchingPart);
    }
    configureMatter(body, chapter, route);
    const firstCommentary = body.querySelectorAll(".chapter > .commentary")[0]
      || body.querySelectorAll(".chapter .section > .commentary")[0];
    if (firstCommentary) {
      // Move the existing Notes section so its content and note IDs stay intact.
      const endnotes = body.querySelector(".endnotes");
      if (endnotes) firstCommentary.before(endnotes);
      firstCommentary.classList.add("commentary-first");
    }
    body.scrollTop = 0;
    pane.scrollTop = 0;
    pane._chapter = chapter;
  }

  function matterHref(route, target) {
    return `#/${route.edL}/${route.edR}/${target.route}`;
  }

  function configureMatter(body, chapter, route) {
    for (const link of body.querySelectorAll("a.matter-link")) {
      const targets = JSON.parse(link.dataset.targets);
      link.href = matterHref(route, targets[0]);
      if (targets.length > 1) {
        link.addEventListener("click", event => {
          event.preventDefault();
          event.stopPropagation();
          const list = document.createElement("div");
          for (const target of targets) {
            const item = document.createElement("p");
            const anchor = document.createElement("a");
            anchor.href = matterHref(route, target);
            anchor.textContent = `Chapter ${target.route}`;
            anchor.title = target.target;
            item.appendChild(anchor);
            list.appendChild(item);
          }
          showPopover(link, list.innerHTML);
        });
      }
    }
    if (chapter.kind !== "index") return;
    const label = document.createElement("label");
    label.className = "index-filter";
    label.textContent = "Filter index by headword ";
    const input = document.createElement("input");
    input.type = "search";
    input.placeholder = "Headword or English rendering";
    label.appendChild(input);
    body.prepend(label);
    input.addEventListener("input", () => {
      const query = input.value.trim().toLocaleLowerCase();
      for (const entry of body.querySelectorAll(".index-entry")) {
        entry.hidden = !entry.dataset.headword.toLocaleLowerCase().includes(query);
      }
      // while filtering, hide register/letter headings, page markers and paragraphs left without a match
      const register = typeof body.querySelector === "function" ? body.querySelector(".sachregister") : null;
      const container = register && (register.querySelector(".chapter") || register);
      if (container) {
        for (const block of container.children) {
          block.hidden = Boolean(query) && !block.querySelector(".index-entry:not([hidden])");
        }
      }
    });
  }

  async function render() {
    const generation = ++renderGeneration;
    const route = { ...state };
    hidePopover();
    $("#where").textContent = `${route.book}.${route.ch}`;
    pickL.value = route.edL;
    pickR.value = route.edR;
    buildToc();
    const paired = route.edR === NONE ? null : pairedTargets(route.edL, route.edR, route);
    await Promise.all([renderPane(paneL, route.edL, route, generation),
      renderPane(paneR, route.edR, route, generation, paired)]);
    if (generation !== renderGeneration) return;
    const facsChunk = await loadChunk(route.edL, route.book);
    if (generation !== renderGeneration) return;
    const seenPages = new Set();
    facsPages = Object.values(facsChunk.chapters).flatMap(c => c.pages || []).filter(page => {
      const key = `${page.n}/${JSON.stringify(page.facs || {})}`;
      if (seenPages.has(key)) return false;
      seenPages.add(key); return true;
    });
    facsIndex = -1;
    syncFacsNavigation();
    window.dioscoridesReaderRendered?.();
    updateDiplomaticLink();
    syncFacsNavigation();
    if (!$("#facs").hidden && paneL._chapter && paneL._chapter.pages.length) {
      openFacs(paneL._chapter.pages[0], route.edL);
    } else if (!$("#facs").hidden) setFacsVisible(true);
  }

  function facsimileLeaf(page) {
    if (!page || !page.facs) return null;
    const source = page.facs.info || page.facs.direct || page.facs.url || "";
    let decoded = source;
    try { decoded = decodeURIComponent(source); } catch (_error) {}
    const match = decoded.match(/_(\d{4})\.jp2(?:\/|$)/);
    return match ? match[1] : null;
  }

  function updateDiplomaticLink() {
    const link = $("#pageView");
    const candidates = [
      { edition: state.edL, pane: paneL },
      { edition: state.edR, pane: paneR },
    ];
    const match = candidates.find(({ edition, pane }) =>
      (edition === "sprengel1829-grc" || edition === "sprengel1829-lat") &&
      pane._chapter && pane._chapter.pages && pane._chapter.pages.length
    );
    const leaf = match ? facsimileLeaf(match.pane._chapter.pages[0]) : null;
    link.hidden = !leaf;
    if (leaf) {
      const chapter = encodeURIComponent(`${state.book}.${state.ch}`);
      link.href = `diplomatic.html?chapter=${chapter}#/sprengel1829/${leaf}`;
      link.title = `Open this chapter at scan leaf ${leaf}`;
    }
  }

  // ---------- popover ----------

  let noteTrigger = null;
  function showPopover(target, html) {
    noteTrigger = target;
    popover.innerHTML = `<button class="pop-close" aria-label="Close">×</button>${html}`;
    popover.hidden = false;
    const rect = target.getBoundingClientRect();
    const pw = Math.min(420, window.innerWidth - 24);
    let left = Math.min(rect.left, window.innerWidth - pw - 12);
    let top = rect.bottom + 6;
    popover.style.left = `${Math.max(8, left)}px`;
    popover.style.top = `${top}px`;
    const ph = popover.getBoundingClientRect().height;
    if (top + ph > window.innerHeight - 8) {
      popover.style.top = `${Math.max(8, rect.top - ph - 6)}px`;
    }
    popover.querySelector(".pop-close").addEventListener("click", hidePopover);
    popover.querySelector(".pop-close").focus({ preventScroll: true });
  }

  function hidePopover(restoreFocus = true) {
    const open = !popover.hidden;
    popover.hidden = true;
    if (restoreFocus && open && noteTrigger && noteTrigger.isConnected) noteTrigger.focus({ preventScroll: true });
  }

  function highlightNote(pane, elements) {
    document.querySelectorAll(".note-hl").forEach((el) => el.classList.remove("note-hl"));
    elements.forEach((el) => el.classList.add("note-hl"));
  }

  function handleTextClick(event) {
    const fnref = event.target.closest("a.fnref");
    const app = event.target.closest("span.app");
    const pb = event.target.closest("a.pb");
    const pane = event.target.closest(".pane");
    const endnote = event.target.closest(".endnotes li[id^='en-']");
    if (endnote && pane && !event.target.closest("a")) {
      // a note clicked: highlight it and its marks, bring the first mark into view
      const id = endnote.id.slice(3);
      const refs = [...pane.querySelectorAll(`a.fnref[data-note="${CSS.escape(id)}"]`)];
      highlightNote(pane, [endnote, ...refs]);
      if (refs.length) refs[0].scrollIntoView({ block: "center", behavior: "smooth" });
      return;
    }
    if (fnref && pane && pane._chunk) {
      event.preventDefault();
      const id = fnref.dataset.note;
      const target = pane.querySelector(`#en-${CSS.escape(id)}`);
      highlightNote(pane, [fnref, ...(target ? [target] : [])]);
      const note = pane._chunk.notes[id];
      if (note) {
        const endnote = pane.querySelector(`#en-${CSS.escape(id)}`);
        showPopover(fnref, note + (endnote ? "" : ""));
      } else {
        showPopover(fnref, `<em>Note ${id} is not in this book’s data (see build REPORT.md).</em>`);
      }
      return;
    }
    if (app && pane && pane._chunk) {
      event.preventDefault();
      const entry = pane._chunk.apps[app.dataset.app];
      showPopover(app, entry || "<em>No apparatus entry.</em>");
      return;
    }
    if (pb && pane && pane._chapter) {
      event.preventDefault();
      const page = pane._chapter.pages[Number(pb.dataset.page)];
      if (page) {
        $("#facs").hidden = false;
        $("#toggleFacs").classList.add("active");
        openFacs(page, pane === paneL ? state.edL : state.edR);
      }
      return;
    }
    if (!event.target.closest("#popover")) hidePopover();
  }

  // ---------- facsimile ----------

  let osd = null;
  let facsRetried = false;
  let currentFacs = null;

  function ensureOsd() {
    if (osd) return osd;
    osd = OpenSeadragon({
      id: "osd",
      prefixUrl: "vendor/openseadragon/images/",
      showNavigator: false,
      showNavigationControl: false,
      gestureSettingsTouch: {
        clickToZoom: false,
        dblClickToZoom: true,
        dblClickDragToZoom: true,
        pinchToZoom: true,
        dragToPan: true,
      },
      maxZoomPixelRatio: 2.5,
      crossOriginPolicy: false,
    });
    osd.addHandler("open-failed", () => {
      if (!facsRetried && currentFacs) {
        facsRetried = true;
        setTimeout(() => openSource(currentFacs), 400);
        return;
      }
      const direct = currentFacs && (currentFacs.direct || currentFacs.url);
      $("#facsLabel").textContent = "Facsimile unavailable.";
      if (direct) {
        const a = $("#facsDirect");
        a.href = direct;
        a.hidden = false;
      }
    });
    return osd;
  }

  function openSource(facs) {
    const viewer = ensureOsd();
    if (facs.kind === "iiif") viewer.open(facs.info);
    else viewer.open({ type: "image", url: facs.url });
  }

  let facsPages = [];
  let facsIndex = -1;
  function syncFacsNavigation() {
    const imageMode = facsCoversText();
    const { flat, i } = currentIndex();
    const index = imageMode ? facsIndex : i;
    const count = imageMode ? facsPages.length : flat.length;
    $("#prev").disabled = index <= 0;
    $("#next").disabled = index < 0 || index >= count - 1;
    for (const [id, direction] of [["prev", "Previous"], ["next", "Next"]]) {
      const label = `${direction} ${imageMode ? "facsimile page" : "chapter"}`;
      $("#" + id).setAttribute("aria-label", label);
      $("#" + id).title = label;
    }
  }
  function navigate(delta) {
    if (!facsCoversText()) step(delta);
    else {
      const page = facsPages[facsIndex + delta];
      if (page) openFacs(page, state.edL);
    }
  }

  // The page bar under the image: ‹ › step through every page of the book (crossing chapter ends); the
  // pages of the chapter on the left are buttons. [ and ] do the same as ‹ and ›.
  let facsShown = null;   // { page, edition } of the page in the panel
  function facsStep(delta) {
    if (!facsShown || facsShown.edition !== state.edL) {
      const pages = paneL._chapter?.pages || [];
      if (pages.length) openFacs(pages[delta > 0 ? 0 : pages.length - 1], state.edL);
      return;
    }
    const page = facsPages[facsIndex + delta];
    if (page) openFacs(page, state.edL);
  }
  function renderFacsPager() {
    const pager = $("#facsPager");
    if (!facsShown) { pager.hidden = true; return; }
    pager.hidden = false;
    const { page, edition } = facsShown;
    const own = edition === state.edL && facsIndex >= 0;
    $("#facsPrev").disabled = !own ? !(paneL._chapter?.pages || []).length : facsIndex <= 0;
    $("#facsNext").disabled = !own ? !(paneL._chapter?.pages || []).length : facsIndex >= facsPages.length - 1;
    $("#facsAt").textContent = `p. ${page.n}`;
    const box = $("#facsChapterPages");
    box.textContent = "";
    const pane = edition === state.edL ? paneL : paneR;
    const pages = (pane._chapter?.pages || []).filter((p, k, all) => all.findIndex(q => q.n === p.n) === k);
    if (pages.length > 1) {
      const label = document.createElement("span");
      label.className = "label"; label.textContent = "This chapter:";
      box.append(label);
      for (const p of pages) {
        const b = document.createElement("button");
        b.type = "button"; b.textContent = p.n;
        b.setAttribute("aria-label", `Page ${p.n}`);
        if (p.n === page.n) b.setAttribute("aria-current", "page");
        b.addEventListener("click", () => openFacs(p, edition));
        box.append(b);
      }
    }
  }

  function setFacsVisible(visible) {
    $("#facs").hidden = !visible;
    $("#toggleFacs").classList.toggle("active", visible);
    $("#toggleFacs").setAttribute("aria-pressed", String(visible));
    if (visible && paneL._chapter?.pages.length) openFacs(paneL._chapter.pages[0], state.edL);
    else if (visible) {
      osd?.close();
      $("#facsLabel").textContent = "No facsimile is recorded for this chapter.";
      $("#facsRights").textContent = "";
      $("#facsDirect").hidden = true;
      facsIndex = -1;
      facsShown = null;
      renderFacsPager();
    }
    syncFacsNavigation();
  }
  function openFacs(page, edition) {
    const ed = manifest.editions[edition];
    const rights = ed.facs_mode === "site"
      ? (ed.credits?.sections || []).find(section => section.title === "Publication and rights")
      : null;
    $("#facsRights").textContent = ed.facs_note || (rights?.entries || [])
      .filter(entry => entry.label === "Recorded rights statement")
      .map(entry => entry.text).join(" ");
    facsIndex = edition === state.edL ? facsPages.findIndex(p => p.n === page.n) : -1;
    facsShown = { page, edition };
    renderFacsPager();
    syncFacsNavigation();
    if (!page.facs) {
      if (osd) osd.close();
      currentFacs = null;
      $("#facsLabel").textContent = `p. ${page.n} — no facsimile for this page.`;
      $("#facsDirect").hidden = true;
      return;
    }
    facsRetried = false;
    currentFacs = page.facs;
    $("#facsLabel").textContent = `${ed.label} — printed p. ${page.n}`;
    const a = $("#facsDirect");
    const direct = page.facs.direct || page.facs.url;
    a.href = direct || "#";
    a.hidden = !direct;
    openSource(page.facs);
  }

  // ---------- wiring ----------

  function handleKeydown(event) {
    if (event.target.closest(".edition-credits")) return;
    if (event.key === "Escape") hidePopover();
    if (!popover.hidden) return;
    // In the compact layout an open drawer keeps the arrows for itself.
    if (compact.matches && (!toc.classList.contains("hidden") || $("#readerMenu")?.hidden === false)) return;
    if (event.target.matches("input, select, textarea")) return;
    if (!$("#facs").hidden && ["[", "]"].includes(event.key)) {
      event.preventDefault();
      facsStep(event.key === "[" ? -1 : 1);
      return;
    }
    if (facsCoversText() && ["ArrowLeft", "ArrowRight"].includes(event.key)) {
      event.preventDefault();
      const page = facsPages[facsIndex + (event.key === "ArrowLeft" ? -1 : 1)];
      if (page) openFacs(page, state.edL);
      return;
    }
    if (event.key === "ArrowLeft") step(-1);
    if (event.key === "ArrowRight") step(1);
  }

  function bind() {
    bindPartSetting();
    window.addEventListener("hashchange", () => {
      const route = parseHash();
      if (route) {
        Object.assign(state, route);
        render();
      }
    });
    pickL.addEventListener("change", () => {
      state.edL = pickL.value;
      const flat = flatChapters(state.edL);
      if (!flat.some((c) => c.book === state.book && c.ch === state.ch)) {
        state.book = flat[0].book;
        state.ch = flat[0].ch;
      }
      writeHash();
    });
    pickR.addEventListener("change", () => {
      state.edR = pickR.value;
      writeHash();
    });
    $("#prev").addEventListener("click", () => navigate(-1));
    $("#next").addEventListener("click", () => navigate(1));
    document.addEventListener("keydown", handleKeydown);
    document.addEventListener("click", e => { if (!e.target.closest("#popover, a.fnref, span.app")) hidePopover(false); });
    compact.addEventListener("change", syncFacsNavigation);
    $("#facsPrev").addEventListener("click", () => facsStep(-1));
    $("#facsNext").addEventListener("click", () => facsStep(1));
    $("#toggleToc").addEventListener("click", (e) => {
      toc.classList.toggle("hidden");
      e.currentTarget.classList.toggle("active", !toc.classList.contains("hidden"));
    });
    $("#toggleLineation").addEventListener("click", (e) => {
      const active = document.body.classList.toggle("show-lineation");
      e.currentTarget.classList.toggle("active", active);
      e.currentTarget.setAttribute("aria-pressed", String(active));
    });
    $("#toggleChapterNumerals").addEventListener("click", (e) => {
      const shown = !document.body.classList.toggle("hide-chapter-numerals");
      e.currentTarget.classList.toggle("active", shown);
      e.currentTarget.setAttribute("aria-pressed", String(shown));
    });
    $("#toggleFw").addEventListener("click", (e) => {
      document.body.classList.toggle("show-fw");
      e.currentTarget.classList.toggle("active");
    });
    $("#toggleFacs").addEventListener("click", () => {
      setFacsVisible($("#facs").hidden);
      $("#closeMenu")?.click();
    });
    document.addEventListener("click", handleTextClick);
  }

  // ---------- boot ----------

  (async function boot() {
    try {
      await loadManifest();
    } catch (err) {
      document.body.innerHTML =
        `<div style="padding:40px;font-family:sans-serif;max-width:44em">
         <h2>Reader data not reachable</h2>
         <p>Open the completed reader preview. If the problem persists, rebuild the
         preview from its selected corpus export using the project README.</p></div>`;
      return;
    }
    const route = parseHash() || defaultRoute();
    Object.assign(state, route);
    editionOptions(pickL, state.edL, false);
    editionOptions(pickR, state.edR, true);
    bind();
    $("#toggleToc").classList.add("active");
    writeHash();
    render();
  })();
})();
