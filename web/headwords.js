/* Headword search for the contents list: a chapter is found by any name of its subject, in any language.
   Every edition's chapter titles are names of the Wellmann chapter(s) the edition's chapter renders (its
   concordance pairing; Wellmann is its own pivot). The names from the concordance (data/headword-names.json:
   the titles, synonyms and index names of editions, and the project's names) join them when that file is
   built. The search of editions-reader (web/viewer.js: fold, headwords, searchHeadwords) is the model.
   Pure functions; reader.js uses them as window.DioscoridesHeadwords, the Node tests through require. */
(function (root) {
  "use strict";

  const CHAPTER_KEY = /^\d+[A-Za-z]*$/;
  const BOOK = /^\d+$/;

  // Accents, case and final sigma are ignored; a typed straight apostrophe finds a curly one; Renaissance and
  // medieval Latin print u as v and i as j (ACORVM, yrjs illjrjca), ligatures and the long s.
  function fold(value) {
    return String(value || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
      .replace(/[ςϲ]/g, "σ").replace(/[’ʼ]/g, "'").replace(/ſ/g, "s")
      .replace(/æ/g, "ae").replace(/œ/g, "oe").replace(/v/g, "u").replace(/j/g, "i");
  }

  // The Wellmann chapter(s) an edition's chapter renders, as reader.js toWellmann().
  function targetsOf(edition, book, ch) {
    const pairing = edition.pairing;
    const key = `${book}.${ch}`;
    if (!pairing) return [key];
    if (key in pairing.to_wellmann) return pairing.to_wellmann[key];
    return CHAPTER_KEY.test(ch) ? [] : [key];
  }

  // A chapter title as a name: without the chapter's number ("Cap. 1.", "Cap. 5 (7).", "Chapter I.", "Caput 151",
  // "6. °6.", "CAP. I."). A title that is only a number names nothing.
  const NUMBER = /^\s*(?:(?:cap|caput|chap|chapter)\.?\s*[0-9ivxlc]+|°?[0-9]+)(?:\s*\([^)]*\))?(?:\.\s*|\s+|$)/i;
  function cleanTitle(label) {
    let title = String(label || "");
    while (NUMBER.test(title)) title = title.replace(NUMBER, "");
    return title.replace(/\s*(?:cap|chap)\.\s*[0-9ivxlc]+\.?\s*$/i, "").trim();
  }

  // An edition's label as the source of a name, with its language (Berendes 1902 is German and English):
  // "Dioscorides Longobardus (Latin, Clm 337; ed. …)" -> "Dioscorides Longobardus (Latin, Clm 337)"
  const sourceLabel = (label) => String(label || "").replace(/;[^)]*\)/, ")");

  // Map: Wellmann chapter key -> [{name, folded, source, edition}]. Front and back matter, recensions and
  // chapters without a title name nothing. The in-house English's chapter names (supplied by the reader from its
  // text, edition.derived_labels) count like any edition's titles.
  function headwordIndex(manifest, extra) {
    const index = new Map();
    const add = (w, entry) => {
      if (!index.has(w)) index.set(w, []);
      index.get(w).push(entry);
    };
    for (const [key, edition] of Object.entries(manifest.editions)) {
      const source = sourceLabel(edition.label);
      for (const book of edition.books) {
        if (!BOOK.test(book.n)) continue;
        for (const ch of book.chapters) {
          if (ch.recension || !ch.label) continue;
          const name = cleanTitle(ch.label);
          if (!name) continue;
          for (const w of targetsOf(edition, book.n, ch.n)) add(w, { name, folded: fold(name), source, edition: key });
        }
      }
    }
    if (extra && extra.names) {
      const editions = extra.editions || {}, languages = extra.languages || {};
      for (const [w, rows] of Object.entries(extra.names)) {
        for (const [name, edition, lang, kind] of rows) {
          const base = edition === "aos" ? "AoS name (proposed)"
            : `${editions[edition] || edition}${languages[lang] ? ` (${languages[lang]})` : ""}`;
          add(w, { name, folded: fold(name), source: kind === "index name" ? `${base}, index` : base, edition });
        }
      }
    }
    return index;
  }

  // The first name of these Wellmann chapters that contains the query; an edition's own titles are left out
  // (its chapters are matched by their own title).
  function firstMatch(index, targets, needle, own) {
    for (const w of targets) {
      for (const entry of index.get(w) || []) {
        if (entry.edition !== own && entry.folded.includes(needle)) return entry;
      }
    }
    return null;
  }

  // The chapters of one edition that a query finds: chapters ("book.ch" -> null when its own number or title
  // matches, else the name that matched), and elsewhere: Wellmann chapters a name matches that the edition has
  // no chapter for. null for an empty query.
  function searchChapters(index, manifest, editionKey, query) {
    const needle = fold(String(query || "").trim());
    if (!needle) return null;
    const edition = manifest.editions[editionKey];
    const chapters = new Map();
    const covered = new Set();
    for (const book of edition.books) {
      for (const ch of book.chapters) {
        const key = `${book.n}.${ch.n}`;
        const targets = BOOK.test(book.n) && !ch.recension ? targetsOf(edition, book.n, ch.n) : [];
        for (const w of targets) covered.add(w);
        if (fold(`${ch.n} ${ch.label || ""}`).includes(needle)) {
          chapters.set(key, null);
          continue;
        }
        const via = firstMatch(index, targets, needle, editionKey);
        if (via) chapters.set(key, via);
      }
    }
    const elsewhere = [];
    const wellmann = manifest.editions.wellmann1906;
    if (wellmann && editionKey !== "wellmann1906") {
      for (const book of wellmann.books) {
        if (!BOOK.test(book.n)) continue;
        for (const ch of book.chapters) {
          const w = `${book.n}.${ch.n}`;
          if (ch.recension || covered.has(w)) continue;
          const via = firstMatch(index, [w], needle, null);
          if (via) elsewhere.push({ book: book.n, ch: ch.n, label: ch.label || "", via });
        }
      }
    }
    return { chapters, elsewhere };
  }

  // How a match through another edition is shown under the chapter's title: a long name is shortened at a
  // word, around the words the query matched.
  function viaText(via, query) {
    const name = via.name;
    if (name.length <= 60) return `${via.source} · ${name}`;
    const needle = fold(String(query || "").trim());
    const at = needle ? fold(name).indexOf(needle) : -1;
    const start = at + needle.length > 55 ? name.lastIndexOf(" ", Math.max(0, at - 15)) + 1 : 0;
    const piece = name.slice(start, start + 60);
    const shown = start + 60 < name.length ? `${piece.replace(/\s+\S*$/, "")}…` : piece;
    return `${via.source} · ${start ? "…" : ""}${shown}`;
  }

  const api = { fold, cleanTitle, sourceLabel, headwordIndex, searchChapters, viaText };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.DioscoridesHeadwords = api;
})(typeof window !== "undefined" ? window : globalThis);
