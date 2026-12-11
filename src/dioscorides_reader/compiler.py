"""Compile verified corpus inputs into a self-contained static reading surface."""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import subprocess
import tarfile
from pathlib import Path

from . import __version__, concordance, diplomatic, render, venenis, xml_utils, matter, private_streams
from .bundle import Bundle, relative_path

MARKER = ".dioscorides-reader-output"


def verify_lock(bundle: Bundle, lock: Path | None) -> None:
    if lock is None:
        return
    expected = json.loads(lock.read_text(encoding="utf-8"))
    for field in ("bundle_id", "producer_commit"):
        if expected.get(field) != bundle.manifest[field]:
            raise ValueError(f"Corpus lock {field} does not match bundle")


def web_directory() -> Path:
    source = Path(__file__).resolve().parents[2] / "web"
    installed = Path(sys.prefix) / "share" / "dioscorides-reader" / "web"
    for location in (source, installed):
        if (location / "reader.html").is_file():
            return location
    raise ValueError("Reader web assets are missing; reinstall dioscorides-reader")


def compile_bundle(bundle_path: Path, output: Path, lock: Path | None = None,
                   exclude: tuple[str, ...] = (), local_texts: dict[str, Path] | None = None,
                   private_include: tuple[str, ...] = ()) -> dict:
    """local_texts: texts outside the bundle, by reader key, each from a local checkout (tlg1118: the treatises on
    poisons, a TLG text, for a private build only). Without them nothing of those texts is built."""
    local_texts = dict(local_texts or {})
    unknown_local = sorted(set(local_texts) - {venenis.KEY})
    if unknown_local:
        raise ValueError(f"No local text of that name: {unknown_local}")
    bundle = Bundle(bundle_path)
    verify_lock(bundle, lock)
    # Excluded streams (e.g. in-copyright editions in a public build) leave no
    # text, report entries or facsimile records in the output.
    exported = [item["id"] for item in bundle.manifest["editions"]]
    unknown = sorted(set(exclude) - set(exported))
    if unknown:
        raise ValueError(f"Cannot exclude streams absent from the bundle: {unknown}")
    if set(private_include) - {private_streams.KEY}:
        raise ValueError("Unknown private stream")
    if set(private_include) - set(exported):
        raise ValueError("Private stream is absent from bundle")
    if set(private_include) & set(exclude):
        raise ValueError("Private stream cannot also be excluded")
    omitted_private = {private_streams.KEY} - set(private_include)
    selections = [item for item in bundle.manifest["editions"]
                  if item["id"] not in set(exclude) | omitted_private]
    if not selections:
        raise ValueError("Every exported stream was excluded")
    if output.is_symlink():
        raise ValueError("Output must not be a symbolic link")
    output = output.resolve()
    if output == bundle.root or output in bundle.root.parents or bundle.root in output.parents:
        raise ValueError("Build output must be separate from the immutable bundle")
    if output.exists() and (not output.is_dir() or
                            (any(output.iterdir()) and not (output / MARKER).is_file())):
        raise ValueError("Refusing to replace a directory not created by dioscorides-reader")
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{output.name}-build-", dir=output.parent))
    # the TEI made from a local text is written here, never into the output
    scratch = Path(tempfile.mkdtemp(prefix="dioscorides-local-"))
    old_root, old_table, old_facs = render.ROOT, render.CHAPTER_TABLE, render.FACSIMILES
    old_bundle = xml_utils.ACTIVE_BUNDLE
    try:
        shutil.copytree(web_directory(), staging, dirs_exist_ok=True)
        data = staging / "data"
        data.mkdir()
        render.ROOT = bundle.root
        render.CHAPTER_TABLE = bundle.path("payload/editions/sprengel/sprengel_chapter_table.tsv")
        xml_utils.ACTIVE_BUNDLE = bundle
        facsimiles = bundle.read_json("payload/facsimiles.json")
        if facsimiles.get("schema") != "facsimiles/1":
            raise ValueError("Unsupported facsimile export schema")
        render.FACSIMILES = {
            (bundle.path(item["tei_path"]).as_posix(), item["facs"]): item
            for item in facsimiles["resources"]
        }
        table = render.load_chapter_table()
        report = render.Report()
        configs = {entry["key"]: entry for entry in render.EDITIONS}
        if private_streams.KEY in private_include:
            configs[private_streams.KEY] = {
                "key": private_streams.KEY, "label": private_streams.LABEL,
                "lang": "eng", "stream": {"type": "translation", "lang": "en"},
                "facs": "none", "label_source": "head", "anchored_notes": True,
            }
        pairings = concordance.load(venenis=venenis.KEY in local_texts)
        # Wellmann's chapters carry no titles; the Sprengel table's titles are Sprengel's numbering.
        # Through the concordance each Wellmann chapter takes the title of its first Sprengel chapter.
        wellmann_labels = concordance.relabel(table, pairings, "sprengel1829")
        editions = {}
        matter_config = {}
        if any(item['id'].startswith('berendes1902') for item in selections):
            german = next(item for item in bundle.manifest['editions'] if item['id'] == 'berendes1902')
            german_root = xml_utils.parse_tei(bundle.path(german['tei_path']))
            german_stream = render.find_stream(german_root, configs['berendes1902'], report)
            matter_config = {'matter_routes': matter.target_routes(german_stream),
                             'errata_lines': matter.errata_lines(german_root)}
            for auxiliary in german.get('auxiliary', []):
                if auxiliary['id'] != 'sachregister':
                    continue
                path = auxiliary['path']
                if bundle.files.get(path, {}).get('sha256') != auxiliary['sha256']:
                    raise ValueError('Sachregister auxiliary digest differs from manifest files')
                index = bundle.read_json(path)
                if auxiliary['schema'] != 'berendes-reader-index/1' or index.get('schema') != auxiliary['schema']:
                    raise ValueError('Unsupported Sachregister auxiliary schema')
                matter_config['reader_index'] = index
        for selection in selections:
            key = selection["id"]
            if key not in configs:
                raise ValueError(f"No reader adapter for exported stream: {key}")
            config = {**configs[key], "tei_path": selection["tei_path"]}
            if key.startswith('berendes1902'):
                config.update(matter_config, include_matter=True)
            edition = render.build_edition(config, wellmann_labels if key == "wellmann1906" else table,
                                           report, data)
            if not edition or not edition["books"] or any(not book["chapters"] for book in edition["books"]):
                raise ValueError(f"Selected edition did not produce complete readable books: {key}")
            edition.update(status=selection["status"], source_sha256=selection["source_sha256"],
                           edition_id=selection.get("edition_id", key))
            if key == private_streams.KEY:
                if (selection.get("restricted") is not True or selection.get("ruling") != "D42"
                        or selection.get("label") != private_streams.LABEL):
                    raise ValueError("Private stream requires D42 restriction and draft label")
                edition.update(restricted=True, ruling="D42", label=private_streams.LABEL)
            pairing = (private_streams.chapter_pairing(bundle, selection) if key == private_streams.KEY
                       else concordance.pairing_for(config, pairings))
            if pairing:
                edition["pairing"] = pairing
            editions[key] = edition
        if venenis.KEY in local_texts:
            tei, entry = venenis.prepare(local_texts[venenis.KEY], scratch)
            config = {**configs[venenis.KEY], "tei_path": str(tei)}
            edition = render.build_edition(config, table, report, data)
            if not edition or not edition["books"] or any(not book["chapters"] for book in edition["books"]):
                raise ValueError(f"Selected edition did not produce complete readable books: {venenis.KEY}")
            for book, title in zip(edition["books"], venenis.BOOKS):
                book["label"] = title
            edition.update(tei_path=f"{entry['repository']}@{entry['commit'][:12]}:"
                                    + ",".join(item["path"] for item in entry["files"]),
                           status="tlg-private", edition_id=venenis.KEY,
                           source_sha256={item["path"]: item["sha256"] for item in entry["files"]},
                           pairing=concordance.venenis_pairing(edition, pairings))
            editions[venenis.KEY] = edition
        if any(key.startswith("sprengel1829-") for key in editions):
            selection = next(item for item in selections if item["id"].startswith("sprengel1829-"))
            diplomatic.build(bundle.read_json("payload/diplomatic/sprengel1829.json"),
                             bundle.path(selection["tei_path"]), data / "sprengel1829-diplomatic")
        # Recension routes remain addressable witnesses, outside translation pairings.
        rv_keys = {f"{book['n']}.{chapter['n']}"
                   for book in editions.get("wellmann1906", {}).get("books", [])
                   for chapter in book["chapters"] if chapter.get("recension")}
        for edition in editions.values():
            pairing = edition.get("pairing")
            if not pairing:
                continue
            pairing["to_wellmann"] = {key: [w for w in targets if w not in rv_keys]
                                      for key, targets in pairing["to_wellmann"].items()}
            if "spans" in pairing:
                pairing["spans"] = {key: [span for span in spans if span[0] not in rv_keys]
                                    for key, spans in pairing["spans"].items()}
            if "parts" in pairing:
                pairing["parts"] = {key: {w: part for w, part in parts.items() if w not in rv_keys}
                                    for key, parts in pairing["parts"].items()}
        # Broken textual links/structure must not silently become a completed build.
        fatal = [item for item in report.items if item[1] in {
            "structure", "footnote ref target missing", "stand-off apparatus",
        }]
        if fatal:
            raise ValueError(f"Reader build has unresolved structural references: {fatal[:5]}")
        editions = render.chronological(editions)
        manifest = {"schema": "dioscorides-reader-data/1", "reader_version": __version__,
                    "bundle_id": bundle.manifest["bundle_id"],
                    "producer_commit": bundle.manifest["producer_commit"], "editions": editions,
                    "pairing": "through Wellmann where an edition has concordance rows (edition_of), "
                               "else by identical chapter key"}
        # The contents search's names from the concordance (web/headwords.js), keyed by Wellmann chapter.
        wellmann_keys = ({f"{book['n']}.{chapter['n']}" for book in editions["wellmann1906"]["books"]
                          for chapter in book["chapters"]} if "wellmann1906" in editions else None)
        names = concordance.load_names(exclude=tuple(exclude), wellmann=wellmann_keys)
        if names:
            (data / "headword-names.json").write_text(
                json.dumps(names, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
            manifest["headword_names"] = {"file": "headword-names.json", **names["source"]}
        (data / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n",
                                            encoding="utf-8")
        report.write(data / "REPORT.md")
        # Retain retrieval guidance even when optional facsimile images are unavailable.
        if exclude or omitted_private & set(exported):
            included_tei = {item["tei_path"] for item in selections}
            facsimiles["resources"] = [item for item in facsimiles["resources"]
                                       if item["tei_path"] in included_tei]
            (data / "facsimiles.json").write_text(json.dumps(facsimiles, ensure_ascii=False, indent=1) + "\n",
                                                  encoding="utf-8")
        else:
            shutil.copyfile(bundle.path("payload/facsimiles.json"), data / "facsimiles.json")
        (staging / MARKER).write_text(bundle.manifest["bundle_id"] + "\n", encoding="ascii")
        (staging / "index.html").write_text(
            '<!doctype html><html lang="en"><meta charset="utf-8"><title>Dioscorides reader</title>'
            '<meta http-equiv="refresh" content="0;url=reader.html"><a href="reader.html">Open reader</a></html>\n',
            encoding="utf-8")
        if private_streams.KEY not in private_include:
            leaks = private_streams.check_public_output(staging, bundle)
            if leaks:
                raise ValueError("Public output contains restricted material: " + "; ".join(leaks))
        backup = None
        if output.exists():
            backup = Path(tempfile.mkdtemp(prefix=f".{output.name}-previous-", dir=output.parent))
            backup.rmdir()
            output.rename(backup)
        try:
            staging.rename(output)
        except BaseException:
            if backup is not None:
                backup.rename(output)
            raise
        if backup is not None:
            shutil.rmtree(backup)
        return manifest
    finally:
        render.ROOT, render.CHAPTER_TABLE, render.FACSIMILES = old_root, old_table, old_facs
        xml_utils.ACTIVE_BUNDLE = old_bundle
        if staging.exists():
            shutil.rmtree(staging)
        shutil.rmtree(scratch, ignore_errors=True)


def fetch_bundle(source: Path, cache: Path, lock: Path | None = None) -> Path:
    bundle = Bundle(source)
    verify_lock(bundle, lock)
    cache = cache.resolve()
    target = cache / bundle.manifest["bundle_id"]
    if cache == bundle.root or bundle.root in cache.parents:
        raise ValueError("Cache must be outside the immutable export")
    if target.exists():
        if target.is_symlink():
            raise ValueError("Bundle cache entries must not be symbolic links")
        existing = Bundle(target)
        if existing.manifest["bundle_id"] != bundle.manifest["bundle_id"]:
            raise ValueError("Existing bundle cache entry has the wrong identity")
        return target
    cache.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".fetch-", dir=cache))
    try:
        shutil.copyfile(bundle.root / "manifest.json", staging / "manifest.json")
        for key in bundle.files:
            path = staging / key
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(bundle.path(key), path)
        Bundle(staging)
        staging.rename(target)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return target


def unpack_archive(archive: Path, destination: Path) -> Path:
    """Extract only regular files/directories underneath one top-level directory."""
    with tarfile.open(archive, "r:gz") as handle:
        members = handle.getmembers()
        roots = set()
        seen = set()
        for member in members:
            name = member.name.rstrip("/")
            path = relative_path(name)
            if not (member.isfile() or member.isdir()) or name in seen:
                raise ValueError(f"Unsafe or duplicate archive member: {member.name}")
            roots.add(path.parts[0])
            seen.add(name)
        if len(roots) != 1:
            raise ValueError("Corpus archive must contain exactly one bundle root")
        for member in members:
            target = destination / member.name
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with handle.extractfile(member) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)
    root = destination / roots.pop()
    Bundle(root)
    return root


def fetch_release(repository: str, tag: str, asset: str, cache: Path, lock: Path) -> Path:
    if not repository or repository.startswith("-") or not tag or tag.startswith("-"):
        raise ValueError("Release repository and tag must be explicit values")
    if relative_path(asset).name != asset or not asset.endswith(".tar.gz"):
        raise ValueError("Release asset must be a plain .tar.gz filename")
    with tempfile.TemporaryDirectory(prefix="dioscorides-release-") as temporary:
        directory = Path(temporary)
        command = ["gh", "release", "download", tag, "--repo", repository,
                   "--pattern", asset, "--dir", str(directory)]
        result = subprocess.run(command, text=True, capture_output=True, check=False)
        if result.returncode:
            raise ValueError("Private release download failed; verify gh authentication and the pinned release")
        root = unpack_archive(directory / asset, directory / "extracted")
        return fetch_bundle(root, cache, lock)
