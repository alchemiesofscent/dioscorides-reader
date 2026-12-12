"""The in-house English, published as an unreviewed draft, not for citation (Sean Coughlin, 2026-12-12, amending D239).

Synthetic wording only: the translation itself belongs to the corpus bundle, not to test fixtures."""
import json
from pathlib import Path

import pytest

from dioscorides_reader import inhouse, render
from dioscorides_reader.__main__ import main
from dioscorides_reader.bundle import sha256
from dioscorides_reader.compiler import compile_bundle
from test_bundle import make_bundle, rewrite_manifest, TEI

KEY = inhouse.KEY
TEXT = 'Synthetic fixture words standing in for the in-house English translation.'


@pytest.fixture
def bundle_with_inhouse(tmp_path):
    bundle = make_bundle(tmp_path / 'bundle')
    path = 'payload/editions/dioscorides-inhouse/tei/dioscorides-inhouse.xml'
    target = bundle / path
    target.parent.mkdir(parents=True)
    target.write_text(TEI.replace('xml:lang="eng"', 'xml:lang="en"')
                      .replace('reading</lem>', TEXT + '</lem>')
                      .replace('../listWit.xml', '../../beck/listWit.xml')
                      .replace('xml:id="ch-1"', 'xml:id="DSC_DMM-1.1" corresp="wellmann1906.xml#n:1.1"')
                      .replace("<p>\n<app>", "<ab>\n<app>").replace("</ref></p>", "</ref></ab>"))
    def add(manifest):
        manifest['files'].append({'path': path, 'sha256': sha256(target), 'size': target.stat().st_size})
        manifest['editions'].append({'id': KEY, 'edition_id': KEY,
            'label': 'Dioscorides De materia medica I–V — in-house English translation',
            'status': 'draft', 'tei_path': path, 'source_sha256': sha256(target)})
    rewrite_manifest(bundle, add)
    return bundle


def test_the_label_says_unreviewed_and_not_for_citation():
    config = next(c for c in render.EDITIONS if c['key'] == KEY)
    assert config['label'] == inhouse.LABEL
    assert 'not reviewed' in inhouse.LABEL and 'not for citation' in inhouse.LABEL


def test_a_public_build_carries_the_stream_with_its_label_and_pairing(bundle_with_inhouse, tmp_path):
    output = tmp_path / 'public'
    assert main(['build', '--bundle', str(bundle_with_inhouse), '--output', str(output),
                 '--exclude', 'beck2020']) == 0
    manifest = json.loads((output / 'data/manifest.json').read_text())
    edition = manifest['editions'][KEY]
    assert edition['label'] == inhouse.LABEL and edition['status'] == 'draft'
    assert 'restricted' not in edition and 'ruling' not in edition
    assert edition['pairing']['to_wellmann']['1.1'] == ['1.1']
    book = json.loads((output / f'data/{KEY}/book-1.json').read_text())
    assert TEXT in book['chapters']['1']['html']
    # the reader's heading: the project's name of the Wellmann chapter's substance, with the chapter number
    assert book['chapters']['1']['label'] == 'Iris' and edition['derived_labels']
    assert book['chapters']['1']['html'].startswith('<h3 class="chapter-head reader-head"')
    assert '1.1 · Iris</h3>' in book['chapters']['1']['html']


def test_preface_pairs_by_explicit_source_target(bundle_with_inhouse, tmp_path):
    manifest = json.loads((bundle_with_inhouse / 'manifest.json').read_text())
    entry = manifest['editions'][-1]
    tei = bundle_with_inhouse / entry['tei_path']
    tei.write_text(tei.read_text().replace('subtype="chapter" n="1"', 'subtype="chapter" n="preface"')
                   .replace('wellmann1906.xml#n:1.1', 'wellmann1906.xml#n:1.praef'))
    def update(m):
        m['editions'][-1]['source_sha256'] = sha256(tei)
        record = next(f for f in m['files'] if f['path'] == entry['tei_path'])
        record.update(sha256=sha256(tei), size=tei.stat().st_size)
    rewrite_manifest(bundle_with_inhouse, update)
    result = compile_bundle(bundle_with_inhouse, tmp_path / 'out')
    assert result['editions'][KEY]['pairing']['to_wellmann']['1.preface'] == ['1.praef']


def test_a_chapter_without_a_wellmann_target_is_refused(bundle_with_inhouse, tmp_path):
    manifest = json.loads((bundle_with_inhouse / 'manifest.json').read_text())
    entry = manifest['editions'][-1]
    tei = bundle_with_inhouse / entry['tei_path']
    tei.write_text(tei.read_text().replace(' corresp="wellmann1906.xml#n:1.1"', ''))
    def update(m):
        m['editions'][-1]['source_sha256'] = sha256(tei)
        record = next(f for f in m['files'] if f['path'] == entry['tei_path'])
        record.update(sha256=sha256(tei), size=tei.stat().st_size)
    rewrite_manifest(bundle_with_inhouse, update)
    with pytest.raises(ValueError, match='lacks a Wellmann chapter target'):
        compile_bundle(bundle_with_inhouse, tmp_path / 'out')


def test_workflows_publish_without_beck_and_paul():
    pages = (Path(__file__).resolve().parents[1] / '.github/workflows/pages.yml').read_text()
    assert '--exclude beck2020 --exclude paul-heiberg-vii' in pages
    assert '--private-include' not in pages


def test_headings_come_from_the_project_names_with_fallbacks():
    assert inhouse.group_heading('akoron (Yellow flag)') == 'Akoron (Yellow flag)'
    assert inhouse.group_heading('iris (Iris)') == 'Iris'
    assert inhouse.group_heading('ouba (Ouba / Sorb apples)') == 'Ouba (Sorb apples)'
    names = {'names': {'1.2': [['akoron (Yellow flag)', 'aos', '', 'group label'], ['Acorus', 'ruel1516', 'lat', 'chapter title']],
                       '1.4': [['kyperos (Galingale)', 'aos', '', 'group label']], '1.5': [['kyperos (Galingale)', 'aos', '', 'group label']]}}
    pairing = {'to_wellmann': {'1.preface': ['1.praef'], '1.2': ['1.2'], '1.4': ['1.4', '1.5'], '2.132': ['2.132']}}
    labels = {'2.132': {'label_grc': 'Περὶ Σέρεως'}}
    assert inhouse.headings(pairing, names, labels) == {
        '1.preface': 'Preface', '1.2': 'Akoron (Yellow flag)', '1.4': 'Kyperos (Galingale)', '2.132': 'Περὶ Σέρεως'}
