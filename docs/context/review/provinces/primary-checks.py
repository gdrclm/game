"""Focused K4 provenance and spatial regressions."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

root = Path(__file__).resolve().parent
spec = spec_from_file_location('primary_evidence', root / 'primary-evidence.py')
evidence = module_from_spec(spec)
spec.loader.exec_module(evidence)


def rejected(label, run):
    try:
        run()
    except ValueError as error:
        assert label in str(error), error
    else:
        raise AssertionError('accepted invalid input: ' + label)


def check_observations(data):
    assert data['counts'] == {
        'samplesByProvinceAtPrintPrecision': {'28': 24, '29': 2, 'None': 1},
        'sampleIDs': 27, 'primaryAgeEstimates': 51, 'uniquePrintedCoordinates': 23,
        'reportedAgesWithoutSampleID': 5, 'samplesInWholePriorProfiles': 12,
        'wholePriorProfileCells': [39107],
    }
    assert [row['rows'] for row in data['pairs']] == [[7, 28], [26, 28]]
    assert all(not row['hasTwoSidedEvidence'] for row in data['pairs'])
    assert all(row['sample'] is None and row['province'] is None for row in data['reportedAges'])
    assert data['samples']['Mad 104']['provinceUnderPrintPrecision'] is None
    samples = data['samples']
    assert samples['Mad 50']['latLon'] == samples['Mad 62']['latLon']
    assert samples['Mad 50']['unit'] != samples['Mad 62']['unit']
    ages = {row['event'] for row in data['primaryAges'] if row['sample'] == 'Mad 50'}
    assert ages == {'protolith_emplacement', 'metamorphism', 'xenocryst'}
    links = {(a, b) for a, b, _ in data['citations']}
    assert ('merdith2021', 'collins2005') in links
    assert {('collins2005', 'kroner1996'), ('collins2005', 'kroner2000')} <= links


def check_corruption():
    with tempfile.TemporaryDirectory() as location:
        folder = Path(location)
        (folder / 'pdf').write_bytes(b'%PDF-corrupted')
        rejected('johnson2014', lambda: evidence.citation_paths(folder))
    original = evidence.rows
    with patch.object(evidence, 'rows', side_effect=lambda name: original(name) + original(name)[:1]):
        data = json.loads((root / 'primary-observations.json').read_text())
        rejected('duplicate primary estimate', lambda: evidence.observations(data['samples']))

    metadata = {'message': {'DOI': '10.1016/j.earscirev.2020.103477', 'reference': []}}
    model = next(s for s in evidence.SOURCES if s['id'] == 'merdith2021')
    missing, _ = evidence.source_bytes(model, json.dumps(metadata).encode())
    metadata['message']['reference'].append({'key': 'example', 'DOI': '10.1016/j.earscirev.2005.02.004'})
    replacement, links = evidence.source_bytes(model, json.dumps(metadata).encode())
    assert missing != replacement and links[0][1] == '10.1016/j.earscirev.2005.02.004'


if __name__ == '__main__':
    check_observations(json.loads((root / 'primary-observations.json').read_text()))
    check_corruption()
    print('K4 placement, event identity, reference provenance and source substitution checks passed')
