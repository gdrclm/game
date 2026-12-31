"""Join observed in-year storm transitions with their *different* conditional expectation.

Never use validation, regional types or amount of rain to complete this record.
"""
import json
from pathlib import Path
import sys
import numpy as np
from wind_addresses import load, E, read, unpack, content
from wind_lines import put
from wind_pulse import measures, WIDTH
from wind_rate_worlds import rollup

VERSION = 'lab-year-onset-support-1'
KEYS = ['starts', 'hours', 'supportedStarts', 'supportedHours', 'supportSteps']


def tests():
    n = 1440
    sample = np.zeros((8, n))
    sample[1, 0] = 25  # pre-existing
    sample[2, 1] = 25  # no full history
    sample[3, [80, 90]] = 25
    sample[4, [80, 130]] = 25
    sample[5, 39:42] = 24.49
    sample[6, 79:81] = [24.49, 24.5]
    sample[7, 80] = 24.5
    b = measures(sample)[:, 3]
    assert WIDTH == 40
    assert b[0, :8].sum() == 0 and b[1, 4] == 1 and b[1, 0] == 0
    assert b[2, 0] == 1 and b[2, 2] == 0
    assert np.array_equal(np.sort(sample[3]), np.sort(sample[4]))
    assert b[3, 0] == b[4, 0] == 2 and b[3, 1] == 1 and b[4, 1] == 0
    assert b[5, :8].sum() == 0
    assert b[6, 0] == b[7, 0] == 1 and 0 < b[6, 3] < b[7, 3] == 1
    assert np.array_equal(b[::-1], measures(sample[::-1])[:, 3])
    return b.tolist()


def project(path, meta, pulse, climate, expected):
    s = meta['seed']
    q = {k[2:]: v for k, v in expected.items() if k.startswith('1_')}
    ids = np.unique(climate)
    obs = dict(starts=pulse['conditional'][:, 3, 0])
    summary = rollup(climate, obs, q)
    if (climate.min() < 0 or not np.isfinite(np.stack(list(q.values()))).all()
            or np.any((obs['starts'] > 0) & (q['starts'] == 0))):
        raise ValueError('incompatible event owner')
    data = np.column_stack([np.bincount(climate, weights=q[k])[ids] for k in KEYS])
    assert np.isclose(data[:, 0].sum(), summary['sum'])
    assert (data >= 0).all() and (data[:, 2:4] <= data[:, :2]+1.e-10).all()
    head = dict(version=VERSION, seed=s, i=meta['i'], physical=meta['origin'], threshold=24.5,
                mask=meta['certificate'], forecast=content(expected), wind=meta['fields'],
                clock=meta['clock'], law=meta['law'], coordinates=meta['coordinates'], keys=KEYS,
                streams=meta['streams'], W=meta['W'], partition=summary['field'])
    sha = put(path/f'{s}-storm-expectation.json', dict(**head, ids=ids.tolist(), sums=data.tolist()))
    return dict(**head, sha=sha, summary=summary)


def one(root, i):
    path, meta, pulse, mesh, _, _ = load(root, i)
    ref = next(x for x in read(E/'wind-rate-worlds.json') if x['i'] == i)
    expected = unpack(path/f"{meta['seed']}-expected-wind.npz")
    assert ref['result'] == content(expected)
    for k in ('fields', 'coordinates', 'seed', 'context', 'origin', 'certificate', 'clock', 'law'):
        assert ref[k] == meta[k]
    row = project(path, meta, pulse, mesh['climate'], expected)
    assert row['summary'] == ref['levels']['24.5']['regions']['climate']
    return row


if __name__ == '__main__':
    print(json.dumps(dict(samples=tests(), worlds=[one(Path(sys.argv[1]), int(k)) for k in sys.argv[2:]]),
                     indent=1, allow_nan=False))
