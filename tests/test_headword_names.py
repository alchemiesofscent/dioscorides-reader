"""The contents search's names from the concordance: vendored (scripts/vendor_concordance.py --names), checked
against their lock (concordance.load_names) and written beside the manifest (data/headword-names.json)."""
import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

from dioscorides_reader import concordance
from dioscorides_reader.compiler import compile_bundle

from test_bundle import make_bundle

ROOT = Path(__file__).resolve().parents[1]
HEAD = "group_id\tgroup_label\twellmann\tedition\tedition_chapter\tlanguage\tname\ttitle\tkind\tsource\tstatus\n"
ROWS = [
    ("G1", "iris (Iris)", "1.1", "barbaro1530", "1", "lat", "Iris illyrica", "Iris illyrica", "chapter title"),
    ("G1", "iris (Iris)", "1.1", "beck2020", "1.1", "eng", "Iris", "Iris", "chapter title"),
    ("G1", "iris (Iris)", "1.1", "desmoulins1572", "1", "fra", "Flambe", "De la flambe", "chapter title"),
    ("G2", "pyrethron (Pellitory)", "3.73", "berendes1902", "3.78", "deu", "Bertramwurz", "Bertramwurz", "chapter title"),
    ("", "", "1.2", "berendes1902", "1.2", "deu", "Kalmus", "Kalmus", "index name"),
]


def script(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("vendor_concordance", ROOT / "scripts/vendor_concordance.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path / "reader")
    return module


def table(rows=ROWS):
    return HEAD + "".join("\t".join(row) + "\tsrc\tproposed\n" for row in rows)


def test_vendored_names_keep_the_names_and_the_group_labels_without_beck(tmp_path, monkeypatch):
    module = script(tmp_path, monkeypatch)
    rows = module.name_rows(table(), module.READER_KEYS)
    assert rows == [
        ("1.1", "aos", "", "iris (Iris)", "group label"),
        ("1.1", "barbaro1530", "lat", "Iris illyrica", "chapter title"),
        ("1.1", "desmoulins1572", "fra", "Flambe", "chapter title"),
        ("1.2", "berendes1902", "deu", "Kalmus", "index name"),
        ("3.73b", "aos", "", "pyrethron (Pellitory)", "group label"),
        ("3.73b", "berendes1902", "deu", "Bertramwurz", "chapter title"),
    ]
    assert not any("beck" in cell for row in rows for cell in row)


def test_names_are_vendored_with_their_lock(tmp_path, monkeypatch):
    module = script(tmp_path, monkeypatch)
    repo = tmp_path / "concordance"
    (repo / "tables").mkdir(parents=True)
    (repo / "tables/edition_names.tsv").write_text(table(), encoding="utf-8")
    for cmd in (["init", "-q"], ["add", "tables/edition_names.tsv"],
                ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "names"]):
        subprocess.run(["git", "-C", str(repo), *cmd], check=True)
    root = tmp_path / "reader"
    root.mkdir()
    (root / "concordance.lock.json").write_text(json.dumps({"repository": "alchemiesofscent/concordance",
                                                            "commit": "0" * 40}), encoding="utf-8")
    module.add_names(str(repo), "HEAD")
    lock = json.loads((root / "concordance.lock.json").read_text(encoding="utf-8"))
    data = (root / "concordance/edition_names.tsv").read_bytes()
    assert lock["commit"] == "0" * 40
    assert lock["names"]["rows"] == 6 and lock["names"]["sha256"] == hashlib.sha256(data).hexdigest()
    assert lock["names"]["excluded_versions"] == ["beck2020"]
    loaded = concordance.load_names(root / "concordance.lock.json", wellmann={"1.1", "1.2", "3.73b"})
    assert loaded["names"]["3.73b"] == [["pyrethron (Pellitory)", "aos", "", "group label"],
                                        ["Bertramwurz", "berendes1902", "deu", "chapter title"]]
    assert loaded["editions"] == {"barbaro1530": "Barbaro 1530", "desmoulins1572": "Des Moulins 1572",
                                  "berendes1902": "Berendes 1902"}
    assert loaded["source"]["commit"] == lock["names"]["commit"]


def vendored(tmp_path, rows, **change):
    data = ("wellmann\tedition\tlanguage\tname\tkind\n" + "".join("\t".join(r) + "\n" for r in rows)).encode()
    (tmp_path / "edition_names.tsv").write_bytes(data)
    lock = {"repository": "alchemiesofscent/concordance", "commit": "abc",
            "names": {"vendored": "edition_names.tsv", "commit": "def", "rows": len(rows),
                      "sha256": hashlib.sha256(data).hexdigest(), "excluded_versions": ["beck2020"], **change}}
    (tmp_path / "concordance.lock.json").write_text(json.dumps(lock))
    return tmp_path / "concordance.lock.json"


def test_names_are_refused_when_changed_or_unplaceable(tmp_path):
    rows = [("1.1", "berendes1902", "deu", "Iris", "chapter title")]
    with pytest.raises(ValueError, match="differ"):
        concordance.load_names(vendored(tmp_path, rows, sha256="0" * 64))
    with pytest.raises(ValueError, match="Wellmann does not have"):
        concordance.load_names(vendored(tmp_path, rows), wellmann={"1.2"})
    with pytest.raises(ValueError, match="cannot name"):
        concordance.load_names(vendored(tmp_path, [("1.1", "beck2020", "eng", "Iris", "chapter title")]))
    assert concordance.load_names(vendored(tmp_path, rows), exclude=("berendes1902",))["names"] == {}
    assert concordance.load_names(tmp_path / "missing.json") is None


def test_the_build_writes_the_names_beside_the_manifest(tmp_path):
    result = compile_bundle(make_bundle(tmp_path / "input"), tmp_path / "dist")
    lock = json.loads((ROOT / "concordance.lock.json").read_text(encoding="utf-8"))
    assert result["headword_names"] == {"file": "headword-names.json", "repository": lock["repository"],
                                        "commit": lock["names"]["commit"]}
    text = (tmp_path / "dist/data/headword-names.json").read_text(encoding="utf-8")
    names = json.loads(text)
    assert names["schema"] == "dioscorides-reader-names/1"
    assert sum(map(len, names["names"].values())) == lock["names"]["rows"]
    # the deployment's guard (.github/workflows/pages.yml) refuses any of these in the site's data
    assert not any(mark in text for mark in ("beck2020", "beck-0", "Beck 2020"))
