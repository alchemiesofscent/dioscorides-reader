"""scripts/vendor_concordance.py --only: one edition's rows added beside the rows already vendored."""
import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

from dioscorides_reader import concordance

ROOT = Path(__file__).resolve().parents[1]
P = "urn:cts:greekLit:tlg0656.tlg001."
HEAD = "link_id\turn_a\trelation\turn_b\tstatus\tcoarse\tevidence\tsource\tby\tdate\tnote\n"


def script(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("vendor_concordance", ROOT / "scripts/vendor_concordance.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path / "reader")
    return module


def checkout(tmp_path, rows):
    """A concordance checkout with one commit; links.tsv has link_id as its first column."""
    repo = tmp_path / "concordance"
    repo.mkdir()
    lines = [f"ID{n}\t{P}{a}\tedition_of\t{P}{b}\tproposed\t\tread\ttools\t\t2026-12-02\tprivate note\n"
             for n, (a, b) in enumerate(rows)]
    (repo / "links.tsv").write_text(HEAD + "".join(lines), encoding="utf-8")
    for cmd in (["init", "-q"], ["add", "links.tsv"],
                ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "links"]):
        subprocess.run(["git", "-C", str(repo), *cmd], check=True)
    return repo


def reader(tmp_path):
    """The reader's side: rows of another edition already vendored, with their lock."""
    root = tmp_path / "reader"
    (root / "concordance").mkdir(parents=True)
    data = ("urn_a\trelation\turn_b\tstatus\tw_from\tw_to\ta_lead\tw_lead\n"
            f"{P}sprengel1829:1.1\tedition_of\t{P}wellmann1906:1.1\tproposed\t\t\t\t\n").encode("utf-8")
    (root / "concordance/edition_of.tsv").write_bytes(data)
    lock = {"schema_version": 1, "repository": "alchemiesofscent/concordance", "commit": "0" * 40,
            "vendored": "concordance/edition_of.tsv", "rows": 1,
            "edition_of_sha256": hashlib.sha256(data).hexdigest()}
    (root / "concordance.lock.json").write_text(json.dumps(lock), encoding="utf-8")
    return root, data


def test_only_adds_one_edition_with_the_corpus_keys(tmp_path, monkeypatch):
    module = script(tmp_path, monkeypatch)
    repo = checkout(tmp_path, [("dioscorides-longobardus:1.praef", "wellmann1906:1.pr"),
                               ("dioscorides-longobardus:3.78", "wellmann1906:3.73"),
                               ("dioscorides-longobardus:1.4", "wellmann1906:1.4"),
                               ("dioscorides-longobardus:1.4", "wellmann1906:1.5"),
                               ("gunther1934:1.1", "wellmann1906:1.1")])
    root, before = reader(tmp_path)
    module.add_edition(str(repo), "HEAD", "dioscorides-longobardus")
    after = (root / "concordance/edition_of.tsv").read_bytes()
    assert after.startswith(before)                                  # the other editions' rows, byte for byte
    added = after[len(before):].decode("utf-8").splitlines()
    assert len(added) == 4 and all("gunther" not in line and "private note" not in line for line in added)
    lock = json.loads((root / "concordance.lock.json").read_text(encoding="utf-8"))
    assert lock["commit"] == "0" * 40 and lock["rows"] == 5
    assert lock["added"][0]["version"] == "dioscorides-longobardus" and lock["added"][0]["rows"] == 4
    assert lock["added"][0]["wellmann_keys"] == {"1.pr": "1.praef", "3.73": "3.73b"}
    table = concordance.load(root / "concordance.lock.json")
    # the prefaces and the pyrethron chapter carry the keys of the corpus's Wellmann; the rest are as linked
    assert table["dioscorides-longobardus"]["to_wellmann"] == {"1.praef": ["1.praef"], "3.78": ["3.73b"], "1.4": ["1.4", "1.5"]}
    assert table["sprengel1829"]["to_wellmann"] == {"1.1": ["1.1"]}
    # each edition names the commit its rows come from
    assert table["sprengel1829"]["source"]["commit"] == "0" * 40
    assert table["dioscorides-longobardus"]["source"]["commit"] == lock["added"][0]["commit"] != "0" * 40
    module.add_edition(str(repo), "HEAD", "dioscorides-longobardus")   # again: replaced, not doubled
    assert (root / "concordance/edition_of.tsv").read_bytes() == after


def test_only_refuses_a_link_to_part_of_a_chapter(tmp_path, monkeypatch):
    module = script(tmp_path, monkeypatch)
    repo = checkout(tmp_path, [("dioscorides-longobardus:1.4", "wellmann1906:1.4.2")])
    root, before = reader(tmp_path)
    with pytest.raises(SystemExit, match="full vendoring"):
        module.add_edition(str(repo), "HEAD", "dioscorides-longobardus")
    assert (root / "concordance/edition_of.tsv").read_bytes() == before
