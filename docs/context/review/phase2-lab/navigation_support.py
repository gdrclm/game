"""Time of recorded adverse sea conditions along the actual marine trace.

Read the signed six-hour series already used for wind_lines. Never redraw
weather, close a water lane, or infer availability from terminal proximity.
"""
import json
from pathlib import Path
import sys
import numpy as np
from wind_lines import receipts, unpack, events, LEVELS, SLOTS, YEAR, E, read, content, put
from axis_routes import received

VERSION = 'lab-route-weather-slots-1'


def sparse(series, indices):
    ids = np.unique(indices)
    if not len(ids) or ids.min() < 0 or ids.max() >= len(series):
        raise ValueError('invalid marine footprint')
    high = series[ids].max(axis=0)
    return [np.flatnonzero(high >= round(v*10)).tolist() for v in LEVELS]


def check():
    a = np.array([[171, 172, 245, 244], [172, 10, 0, 0], [300, 300, 300, 300]])
    assert sparse(a, [0, 1]) == [[0, 1, 2, 3], [2]] == sparse(a, [1, 1, 0])
    assert sparse(a, [0]) == [[1, 2, 3], [2]]
    for indices in ([], [-1], [3]):
        try:
            sparse(a, indices)
        except ValueError:
            continue
        raise AssertionError('missing footprint check')
    return {'level': list(LEVELS), 'invalid': 3}


def one(root, k):
    base, tag, n, _, _, lines, active = receipts(root, k)
    return write(base, tag, n, lines, active, next(z['sha'] for z in read(E/'wind-lines.json') if z['i'] == k))


def write(base, tag, n, lines, active, digest):
    seed = tag['seed']
    aggregate = received(base, seed, 'line-wind', digest)
    assert {k: aggregate[k] for k in tag} == tag
    sig = tag['signatures']['conditional']
    a = unpack(base/f'{seed}-conditional-series.npz')
    assert content(a) == sig
    series = events(a)
    out = []
    observed = [0, 0]
    for (rid, idx, mass, common), slots, ref in zip(lines, active, aggregate['lines']['conditional'], strict=True):
        assert rid == ref['id'] and len(common) == n*4 and len(slots) == YEAR
        np.testing.assert_allclose(mass.sum(), ref['km'], rtol=1.e-12)
        indices = sparse(series, idx)
        for j, (hits, q) in enumerate(zip(indices, ref['metrics'], strict=True)):
            assert LEVELS[j] == q['level'] and len(hits) == q['slots']
            value = slots[hits].sum()*6/n
            assert abs(value - q['exposedHours']) < 1.e-9
            observed[j] += int(value > 0)
        out.append(dict(id=rid, marine=idx.tolist(), hits=indices))
    head = dict(version=VERSION, i=tag['i'], seed=seed, physical=tag['physical'], W=tag['W'],
        streams=tag['streams'], source=digest, wind=sig, calendar=tag['calendar'], routes=tag['routes'],
        levels=list(LEVELS), slots=YEAR, perQuarter=SLOTS, ticks=4*n)
    sha = put(base/f'{seed}-nav-clock.json', dict(**head, records=out))
    return dict(**head, sha=sha, observed=observed, routesChecked=len(out))


if __name__ == '__main__':
    targets = sys.argv[2:]
    print(json.dumps(dict(controls=check(), worlds=[one(Path(sys.argv[1]), int(k)) for k in targets]),
                     indent=1, allow_nan=False))
