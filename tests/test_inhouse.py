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
    # the reader's heading: the English name of the chapter's subject, with the chapter number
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


def test_headings_are_the_greek_headwords_with_fallbacks():
    headwords = {'1.4': 'κύπερος', '1.5': 'κύπερος Ἰνδική', '1.9': 'νάρδος ὀρεινή'}
    headwords['2.178'] = 'ἀργεμώνη'
    pairing = {'to_wellmann': {'1.preface': ['1.praef'], '1.4': ['1.4'], '1.5': ['1.5'], '1.9': ['1.9'],
                               '1.4x': ['1.4', '1.5'], '1.90': ['1.9', '1.90a'], '2.178RV': ['2.178RV'],
                               '2.179': ['2.179'], '2.178RVx': []}}
    labels = {'2.178RV': {'label_grc': 'Περὶ Ἀργεμώνης'}, '2.179': {'label_grc': 'Περὶ Ἑτέρου'}}
    assert inhouse.headings(pairing, headwords, labels) == {
        '1.preface': 'Preface', '1.4': 'κύπερος', '1.5': 'κύπερος Ἰνδική', '1.9': 'νάρδος ὀρεινή',
        '1.4x': 'κύπερος / κύπερος Ἰνδική', '1.90': 'νάρδος ὀρεινή', '2.178RV': 'ἀργεμώνη (RV)',
        '2.179': 'Περὶ Ἑτέρου'}


def test_english_headings_win_and_every_chapter_needs_one():
    pairing = {'to_wellmann': {'1.8': ['1.8'], '1.9': ['1.9']}}
    headwords = {'1.8': 'νάρδος Κελτική', '1.9': 'νάρδος ὀρεινή'}
    english = {'1.8': 'Celtic nard', '1.9': 'Mountain nard'}
    assert inhouse.headings(pairing, headwords, {}, english) == english
    with pytest.raises(ValueError, match='No English heading for in-house chapter 1.9'):
        inhouse.headings(pairing, headwords, {}, {'1.8': 'Celtic nard'})


def test_the_english_headings_name_each_chapter_apart(tmp_path):
    english = inhouse.load_english()
    assert len(english) == 835
    assert (english['1.4'], english['1.5']) == ('Cyperus', 'Indian cyperus')
    assert [english[f'1.{n}'] for n in (7, 8, 9)] == ['Spikenard', 'Celtic nard', 'Mountain nard']
    names = [name for name in english.values() if name != 'Preface']
    assert len(names) == len(set(names))
    bad = tmp_path / 'bad.tsv'
    bad.write_text('chapter\tgreek\tenglish\n1.9\tνάρδος ὀρεινή\tνάρδος ὀρεινή\n', encoding='utf-8')
    with pytest.raises(ValueError, match='not English'):
        inhouse.load_english(bad)


def test_the_vendored_headwords_match_their_lock():
    headwords = inhouse.load_headwords()
    assert len(headwords) == 827 and headwords['1.9'] == 'νάρδος ὀρεινή' and headwords['3.73b']
    assert '1.praef' not in headwords and not any(key.endswith('.pr') for key in headwords)
