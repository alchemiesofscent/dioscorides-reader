"""Vendor the concordance's edition_of rows at one commit, with their lock.

    python scripts/vendor_concordance.py CONCORDANCE_CHECKOUT COMMIT
    python scripts/vendor_concordance.py CONCORDANCE_CHECKOUT COMMIT --only VERSION

Reads links.tsv at COMMIT (git show) and keeps the rows with relation edition_of, in the columns
urn_a, relation, urn_b, status only: this repository is public and the concordance is private, so
its evidence and notes stay there, and the rows of in-copyright editions (PRIVATE) are left out, as are
rows whose other end is neither Wellmann's Dioscorides (the reader pairs through Wellmann) nor the
pseudo-Dioscorides treatises on poisons (tlg1118.tlg001-002, which Mattioli's Book 6 renders: Sean, 2026-10-11).
Those go to their own file, concordance/edition_of_tlg1118.tsv: the reader reads them only in a build given the
treatises' Greek (a TLG text, never in a public build), and their offsets count the words of the treatise's
chapter as w_from and w_to count Wellmann's.
A link to part of a Wellmann chapter (a section, a run of sections, a span of words: Sean,
2026-10-09) also gets w_from and w_to, the words of the chapter it covers, and a span (on either side) its
first three words (a_lead, w_lead), by which the reader finds it on the page (0-based, end exclusive,
as the concordance's tools/tokens.py cuts the pinned text; empty for a whole chapter), so that the
reader pairs two parts only where they overlap. These are computed with the concordance's own
tools/editions/sections.py, so the checkout must be at COMMIT with its local sources configured.
Writes concordance/edition_of.tsv, concordance/edition_of_tlg1118.tsv and concordance.lock.json
(repository, commit, sha256 of links.tsv and of the vendored rows of each file).

--only VERSION adds one edition's rows from COMMIT and leaves every other row as it is vendored (the lock's
"added" lists the edition, its commit and its rows; a later full vendoring replaces everything). It is for an
edition that is new to the concordance while the corpus pinned here still has an earlier Wellmann text than the
one the concordance now pins: the two key the book prefaces and one chapter differently (READER_KEYS), and the
rows are written with the keys of the corpus's Wellmann, since the reader pairs chapters by them. Only links to
whole Wellmann chapters can be added this way: the word offsets of a part are counted in the concordance's
Wellmann text, so an edition with such links has to wait for a full vendoring against a matching corpus.

    python scripts/vendor_concordance.py CONCORDANCE_CHECKOUT COMMIT --names

--names vendors the names for the contents search from tables/edition_names.tsv at COMMIT into
concordance/edition_names.tsv (the lock's "names"), and leaves the edition_of rows as they are. Each row is a name an
edition gives a Wellmann chapter (wellmann, edition, language, name, kind: chapter title, synonym printed with it,
index name), without the rows of in-copyright editions (PRIVATE) and without the concordance's sources, statuses and
full titles. The project's own name of the chapter's substance, its group label ("akoron (Yellow flag)"), is added once
per chapter as edition "aos", kind "group label" (Sean, 2026-12-11: titles, printed names and the group labels). Its
Wellmann keys are written as the corpus has them (READER_KEYS), as --only writes them. A full vendoring also vendors
the names when COMMIT has the table, with the concordance's keys.
"""
import csv
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ("beck2020",)
WELLMANN = "urn:cts:greekLit:tlg0656.tlg001.wellmann1906:"
VENENIS = ("urn:cts:greekLit:tlg1118.tlg001.", "urn:cts:greekLit:tlg1118.tlg002.")
COLUMNS = ("urn_a", "relation", "urn_b", "status")
SPAN = ("w_from", "w_to", "a_lead", "w_lead")
LEAD = 3
# Wellmann chapter keys of the concordance's pin (wellmann-edition) -> those of the corpus pinned in
# corpus.lock.json (edition-workbench's Wellmann): the prefaces, and the pyrethron chapter, which the corpus
# numbers 3.73b beside a 3.73a. Every other chapter key is the same in both (compared 2026-12-02).
READER_KEYS = {"1.pr": "1.praef", "2.pr": "2.arg", "3.pr": "3.arg", "4.pr": "4.arg", "5.pr": "5.arg", "3.73": "3.73b"}
NAMES_TABLE = "tables/edition_names.tsv"
NAMES = "concordance/edition_names.tsv"
NAME_COLUMNS = ("wellmann", "edition", "language", "name", "kind")


def text_id(S, urn):
    """The manifest id of the text a URN names, by work and version (sprengel1830 names the commentary
    on Dioscorides and the treatises on poisons alike)."""
    work, version = urn.split(":")[3].rsplit(".", 1)
    work = "urn:cts:greekLit:" + work
    return next(m["id"] for m in S.U.manifest() if m["work"] == work and m["version"] == version)


def unit_offsets(S, T, urn):
    """(from, to) words of a treatise's chapter that a span of it covers; ("", "") for the whole chapter."""
    head, _, sub = urn.rsplit(":", 1)[1].partition("@")
    if not sub:
        return "", ""
    i, j = T.span(T.tokens(S.U.reading(S.index(text_id(S, urn))[head])), sub)
    return str(i), str(j + 1)


def offsets(S, T, passage):
    """(from, to) words of the Wellmann chapter that a passage (chapter, section, range, span) covers."""
    head, _, sub = passage.partition("@")
    a, _, b = head.partition("-") if not sub else (head, "", "")
    chapter = ".".join(a.split(".")[:2])
    if a == chapter and not b and not sub:
        return "", ""
    toks, starts = S.wellmann(chapter)
    unit = {p: (s, s + len(st), st) for p, s, st in starts}
    if sub:
        base, words = (0, toks) if a == chapter else (unit[a][0], unit[a][2])
        i, j = T.span(words, sub)
        return str(base + i), str(base + j + 1)
    return str(unit[a][0]), str(unit[b or a][1])


def lead(S, T, urn):
    """The first words of a subreference's span (the reader finds a part by them), or ""."""
    head, _, sub = urn.rsplit(":", 1)[1].partition("@")
    if not sub:
        return ""
    words = T.tokens(S.U.reading(S.index(text_id(S, urn))[head]))
    i, _ = T.span(words, sub)
    return " ".join(f for _, _, f in words[i:i + LEAD])


def add_edition(checkout, commit, version):
    """--only: VERSION's rows from COMMIT beside the rows already vendored."""
    full = subprocess.run(["git", "-C", checkout, "rev-parse", commit], check=True, capture_output=True,
                          text=True).stdout.strip()
    if any(version == v for v in PRIVATE):
        sys.exit(f"{version} is not vendored (in copyright)")
    links = subprocess.run(["git", "-C", checkout, "show", f"{full}:links.tsv"], check=True,
                           capture_output=True).stdout
    lines = links.decode("utf-8").splitlines()
    head = lines[0].split("\t")
    idx = [head.index(c) for c in COLUMNS]
    prefix = WELLMANN.rsplit(".", 1)[0] + f".{version}:"
    new, mapped = [], {}
    for line in lines[1:]:
        cells = line.split("\t")
        a, relation, b, status = (cells[i] for i in idx)
        if relation != "edition_of" or not a.startswith(prefix):
            continue
        if not b.startswith(WELLMANN):
            sys.exit(f"{a}: its target is not in Wellmann's Dioscorides: {b}")
        key = b[len(WELLMANN):]
        if "@" in a or "@" in key or "-" in key or key.count(".") != 1:
            sys.exit(f"{a} -> {b}: a link to part of a chapter needs a full vendoring (see --only above)")
        if key in READER_KEYS:
            mapped[key] = READER_KEYS[key]
        new.append("\t".join([a, relation, WELLMANN + READER_KEYS.get(key, key), status, "", "", "", ""]) + "\n")
    if not new:
        sys.exit(f"no edition_of rows of {version} at {full[:12]}")
    path, lock_path = ROOT / "concordance" / "edition_of.tsv", ROOT / "concordance.lock.json"
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    old = path.read_bytes()
    if hashlib.sha256(old).hexdigest() != lock["edition_of_sha256"]:
        sys.exit("concordance/edition_of.tsv is not the file concordance.lock.json names")
    kept = [line for line in old.decode("utf-8").splitlines(keepends=True) if not line.startswith(prefix)]
    if kept[0] != "\t".join(COLUMNS + SPAN) + "\n":
        sys.exit("concordance/edition_of.tsv has other columns than this script writes")
    data = "".join(kept + new).encode("utf-8")
    path.write_bytes(data)
    lock["rows"] = len(kept) - 1 + len(new)
    lock["edition_of_sha256"] = hashlib.sha256(data).hexdigest()
    lock["added"] = [e for e in lock.get("added", []) if e["version"] != version] + [
        {"version": version, "commit": full, "links_sha256": hashlib.sha256(links).hexdigest(), "rows": len(new),
         "wellmann_keys": mapped}]
    lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    print(f"{len(new)} edition_of rows of {version} from {full[:12]} ({len(mapped)} Wellmann keys written as the "
          f"corpus has them); {len(kept) - 1} rows of the other editions kept as vendored")


def name_rows(table, keys):
    """The vendored rows of tables/edition_names.tsv (see --names above), sorted; keys maps the concordance's
    Wellmann keys to the corpus's."""
    rows = set()
    for row in csv.DictReader(io.StringIO(table), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row["edition"] in PRIVATE:
            continue
        wellmann = keys.get(row["wellmann"], row["wellmann"])
        for cells in ((wellmann, row["edition"], row["language"], row["name"].strip(), row["kind"]),
                      (wellmann, "aos", "", row["group_label"].strip(), "group label")):
            if cells[3]:
                if any("\t" in c or "\n" in c for c in cells):
                    sys.exit(f"a tab or line break in a name of {wellmann}: {cells[3]!r}")
                rows.add(cells)
    return sorted(rows)


def names_lock(checkout, full, keys):
    """Write concordance/edition_names.tsv from COMMIT's table; its lock entry, or None when COMMIT has no table."""
    shown = subprocess.run(["git", "-C", checkout, "show", f"{full}:{NAMES_TABLE}"], capture_output=True)
    if shown.returncode:
        return None
    rows = name_rows(shown.stdout.decode("utf-8"), keys)
    data = ("\t".join(NAME_COLUMNS) + "\n" + "".join("\t".join(r) + "\n" for r in rows)).encode("utf-8")
    path = ROOT / NAMES
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(data)
    return {"vendored": NAMES, "commit": full, "source_sha256": hashlib.sha256(shown.stdout).hexdigest(),
            "rows": len(rows), "sha256": hashlib.sha256(data).hexdigest(), "columns": list(NAME_COLUMNS),
            "excluded_versions": list(PRIVATE)}


def add_names(checkout, commit):
    """--names: the names from COMMIT beside the edition_of rows already vendored."""
    full = subprocess.run(["git", "-C", checkout, "rev-parse", commit], check=True, capture_output=True,
                          text=True).stdout.strip()
    lock_path = ROOT / "concordance.lock.json"
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    entry = names_lock(checkout, full, READER_KEYS)
    if entry is None:
        sys.exit(f"no {NAMES_TABLE} at {full[:12]}")
    lock["names"] = entry
    lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    print(f"{entry['rows']} names from {full[:12]} ({', '.join(PRIVATE)} left out)")


def main(checkout, commit):
    full = subprocess.run(["git", "-C", checkout, "rev-parse", commit], check=True, capture_output=True,
                          text=True).stdout.strip()
    head_commit = subprocess.run(["git", "-C", checkout, "rev-parse", "HEAD"], check=True, capture_output=True,
                                 text=True).stdout.strip()
    if head_commit != full:
        sys.exit(f"the checkout is at {head_commit[:12]}, not {full[:12]}: its tools must be those of COMMIT")
    sys.path[:0] = [str(Path(checkout) / "tools"), str(Path(checkout) / "tools" / "editions")]
    import sections as S  # noqa: E402  (the concordance's)
    import tokens as T  # noqa: E402
    links = subprocess.run(["git", "-C", checkout, "show", f"{full}:links.tsv"], check=True,
                           capture_output=True).stdout
    lines = links.decode("utf-8").splitlines()
    head = lines[0].split("\t")
    idx = [head.index(c) for c in COLUMNS]
    rows, venenis = [], []
    for line in lines[1:]:
        cells = line.split("\t")
        # by name: links.tsv has had link_id as its first column since the links got permanent identifiers
        if cells[idx[1]] != "edition_of" or any(f".{v}:" in cells[idx[0]] for v in PRIVATE):
            continue
        target = cells[idx[2]]
        if target.startswith(VENENIS):        # Mattioli's Book 6 -> the treatises on poisons
            span = unit_offsets(S, T, target)
            into = venenis
        elif WELLMANN in target:
            span = offsets(S, T, target.rsplit(":", 1)[1])
            into = rows
        else:
            continue
        leads = (lead(S, T, cells[idx[0]]), lead(S, T, target))
        into.append("\t".join([*(cells[i] for i in idx), *span, *leads]) + "\n")
    out = ROOT / "concordance"
    out.mkdir(exist_ok=True)
    data = ("\t".join(COLUMNS + SPAN) + "\n" + "".join(rows)).encode("utf-8")
    (out / "edition_of.tsv").write_bytes(data)
    vdata = ("\t".join(COLUMNS + SPAN) + "\n" + "".join(venenis)).encode("utf-8")
    (out / "edition_of_tlg1118.tsv").write_bytes(vdata)
    lock = {"schema_version": 1, "repository": "alchemiesofscent/concordance", "commit": full,
            "links_sha256": hashlib.sha256(links).hexdigest(), "vendored": "concordance/edition_of.tsv",
            "rows": len(rows), "columns": list(COLUMNS + SPAN), "excluded_versions": list(PRIVATE),
            "edition_of_sha256": hashlib.sha256(data).hexdigest(),
            "tlg1118": {"vendored": "concordance/edition_of_tlg1118.tsv", "rows": len(venenis),
                        "sha256": hashlib.sha256(vdata).hexdigest()}}
    if names := names_lock(checkout, full, {}):
        lock["names"] = names
    (ROOT / "concordance.lock.json").write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    print(f"{len(rows)} edition_of rows and {len(venenis)} to the treatises on poisons from {full[:12]}")


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[3] == "--only":
        add_edition(sys.argv[1], sys.argv[2], sys.argv[4])
    elif len(sys.argv) == 4 and sys.argv[3] == "--names":
        add_names(sys.argv[1], sys.argv[2])
    else:
        main(*sys.argv[1:])
