"""One-cell upstream horizon on the existing two-chart spherical surface.

Use the actual prescribed wind at each site. This is a geometric shelter
measurement, with no change to the mass-conserving atmospheric face fluxes.
"""
import json
from pathlib import Path
import sys
import numpy as np
from sphere import Planet, dot, transport, N
from exposure5 import prescribed_wind
from route_state import cases, bind, E, read, content, received
from environment_join import put
from pin import digest

VERSION = 'lab-face-horizon-1'


def horizon(p, z, wind):
    if (z.shape != (N,) or wind.shape != (N, 3) or not np.isfinite(z).all()
            or not np.isfinite(wind).all() or np.max(abs(dot(p.xyz, wind))) > 1e-11):
        raise ValueError('invalid elevation or tangent wind')
    # The co-normal already integrates length. Both faces of a corner count,
    # even when the cells on the opposite chart have the same address.
    dst, src = np.r_[p.i, p.j], np.r_[p.j, p.i]
    normal = np.concatenate((-p.normal, p.normal))
    points = np.concatenate((p.mid, p.mid))
    into = np.maximum(0., dot(transport(p.xyz[dst], points, wind[dst]), normal))
    weights = np.bincount(dst, weights=into, minlength=N)
    delta = np.bincount(dst, weights=into*(z[src]-z[dst]), minlength=N)
    rise = np.divide(delta, weights, out=np.zeros(N), where=weights > 0)
    if not np.isfinite(rise).all() or np.any((weights > 0) != (np.linalg.norm(wind, axis=1) > 0)):
        raise ValueError('missing windward face')
    return rise, weights, into


def tests(p):
    def reject(z, wind):
        try:
            horizon(p, z, wind)
        except ValueError:
            return 1
        raise AssertionError('bad source accepted')
    flat = np.ones(N)
    assert not horizon(p, flat, p.east)[0].any()
    assert not horizon(p, flat, p.east*0)[1].any()
    neg = sum([reject(flat[:-1], p.east), reject(flat, p.xyz), reject(flat, p.south[:-1]),
               reject(flat*np.nan, p.east), reject(flat, p.south*np.nan)])
    controls = []
    for seam in (False, True):
        # A unit high neighbour is windward, then leeward, with the same relief.
        idx = np.flatnonzero((p.seam == seam) & (p.i % 128 == 15))[0]
        a, b = p.i[idx], p.j[idx]
        z = flat.copy()
        z[b] += 1
        wind = np.zeros_like(p.xyz)
        wind[a] = transport(p.mid[idx], p.xyz[a], -p.normal[idx]/p.length[idx])
        rise, weight, into = horizon(p, z, wind)
        assert np.count_nonzero(weight) == 1 and 0 < rise[a] <= 1
        assert np.isclose(rise[a], into[idx]/weight[a])
        assert horizon(p, z, -wind)[0][a] == 0
        assert horizon(p, -z, wind)[0][a] == -rise[a]
        assert np.array_equal(horizon(p, z+3, wind)[0], rise)
        assert np.array_equal(horizon(p, z, wind*2)[0], rise)
        controls.append(dict(seam=seam, address=int(a), source=int(b), rise=float(rise[a])))
    return dict(negative=neg, faces=controls, flat=True, calmUnclassified=True, seams=int(p.seam.sum()))


def project(p, m, x, obs, site, seal):
    water = x['z'] <= 0
    cells = np.flatnonzero(~water)
    if (site['seed'] != m['seed'] or site['stone'] != m['origin'] or m['mesh'] != p.hash
            or site['clock'] != seal['clock'] or m['support'] != digest(x['z'])
            or not np.array_equal(cells, site['cells'])):
        raise ValueError('altered site or physical source')
    wind = prescribed_wind(p, m, obs)
    rise, weights, flux = horizon(p, x['z'], wind)
    valid = weights[cells] > 0
    high = rise[cells] > 0
    reverse = horizon(p, x['z'], -wind)[0][cells] > 0
    if not (np.all(~high | valid) and np.all(~reverse | valid)):
        raise ValueError('unobserved shelter')
    tag = dict(version=VERSION, seed=m['seed'], site=seal['sha'], origin=site['origin'],
               stone=site['stone'], clock=site['clock'], mesh=p.hash, coordinates=site['coordinates'],
               surface=m['support'], wind=m['flow']['wind'], weights=digest(flux), land=len(cells))
    packet = dict(**tag, cells=cells.tolist(), rise=rise[cells].tolist(), classified=valid.tolist())
    return packet, dict(**tag, classifiedLand=int(valid.sum()), sheltered=int(high.sum()),
        seamLand=int(np.count_nonzero(~water[np.unique(np.r_[p.i[p.seam],p.j[p.seam]])])),
        reversalChanged=int(np.count_nonzero(high != reverse)),
        reversed=int(reverse.sum()), restored=np.array_equal(rise, horizon(p, x['z'], wind)[0]))


def one(out, p, k):
    return measured(out,p,k,cases()[k][0][0][0],next(v for v in read(E/'site-resource.json') if v['i']==k))


def measured(out,p,k,source,seal):
    m, x, obs, _, fields, _, _ = bind(p, out, source)
    assert seal['i']==k and seal['seed']==m['seed']
    if source['origin'] != seal['origin'] or content(fields) != seal['clock']:
        raise ValueError('wrong physical clock')
    folder = out/source['mode']/'bound'
    site = received(folder, m['seed'], 'site', seal['sha'])
    packet, result = project(p, m, x, obs, site, seal)
    assert result['restored']
    sha = put(folder/f"{m['seed']}-horizon.json", packet)
    return dict(i=k, **result, sha=sha)


if __name__ == '__main__':
    p = Planet()
    print(json.dumps(dict(tests=tests(p), worlds=[one(Path(sys.argv[1]),p,int(k))
        for k in sys.argv[2:]]), indent=1, allow_nan=False))
