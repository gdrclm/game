"""Reproduce the dimensionless laboratory input from the original UCSD archives."""
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

import numpy as np

FILES = {
    'crust1.0.tar.gz': '0b41b46fc3e1a76debbbcb66ab407febaeee4dc3033db7a0a24d2bb7c7adfe3e',
    'crust1.0-addon.tar.gz': 'c6cdd3b9b378ca65cc5ac55fef198382bd086a0d20fec3c0586689195ea43893',
}
RADIUS = 6371.0  # NASA, volumetric mean, km
OCEAN = 1335000000  # NOAA ETOPO1 ice surface, km^3
H = .2


def get(archive, name, dtype=float):
    data = (Path(sys.argv[1])/archive).read_bytes()
    if hashlib.sha256(data).hexdigest() != FILES[archive]:
        raise ValueError('Source drift: '+archive)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        return np.loadtxt(tar.extractfile(name), dtype=dtype)


def quantiles(x, w, probs=(.05, .5, .95)):
    order = np.argsort(x, kind='stable')
    cdf = np.cumsum(w[order])
    return x[order[np.searchsorted(cdf, cdf[-1]*np.array(probs))]].tolist()


def average(x, w):
    return float(np.average(x, weights=w))


def summarize(mask):
    x, y, w = thickness[mask], density[mask], area[mask]
    t = average(x, w)
    rho = average(y, w)
    cov = average((x-t)*(y-rho), w)
    corr = cov / np.sqrt(average((x-t)**2, w)*average((y-rho)**2, w))
    return dict(n=len(x), thickness=quantiles(x, w), crystalline=quantiles(crystal[mask], w),
                density=quantiles(y, w), meanT=t, meanRho=rho, volumeRho=average(y, w*x),
                correlation=float(corr), mantle=quantiles(mantle[mask], w))


b = get('crust1.0.tar.gz', 'crust1.bnds')
r = get('crust1.0.tar.gz', 'crust1.rho')
codes = get('crust1.0-addon.tar.gz', 'CNtype1-1.txt', str).ravel()
assert b.shape == r.shape == (64800, 9) and codes.size == len(b)
area = np.repeat(np.cos(np.deg2rad(89.5-np.arange(180))), 360)
layers = -np.diff(b[:, 2:], axis=1)  # sediments and crystalline rock only
assert (layers >= 0).all() and (r[:, 2:8][layers > 0] > 0).all()
thickness = layers.sum(axis=1)
crystal = layers[:, 3:].sum(axis=1)
density = np.sum(layers*r[:, 2:8], axis=1)/thickness
mantle = r[:, 8]
assert (r[:, 0] == r[0, 0]).all()
water = float(r[0, 0])
mantle_range = quantiles(mantle, area)
rm = mantle_range[1]
assert water < density.min() and density.max() < mantle_range[0]
by_type = {code: summarize(codes == code) for code in np.unique(codes).tolist()}

# Each compartment is a conditional pair, preserving area mean thickness
# and mean mass per area. Ties at a quartile stay together.
states = []
ids = np.full(len(codes), -1)
for code in by_type:
    mask = codes == code
    cuts = quantiles(thickness[mask], area[mask], (.25, .50, .75))
    bins = np.searchsorted(cuts, thickness)
    for group in range(4):
        sel = mask & (bins == group)
        if not sel.any():
            continue
        ids[sel] = len(states)
        w, x = area[sel], thickness[sel]
        t, rho = average(x, w), average(density[sel], w*x)
        assert abs(t*rho-average(x*density[sel], w)) < 1e-10
        states.append(dict(type=code, quartile=group+1, T=t, rho=rho, area=float(w.sum())))
assert (ids >= 0).all()
# One degree on meridians. Symmetric pair measure at intervening parallel.
weights = np.repeat(np.cos(np.deg2rad(89-np.arange(179))), 360)
edges = np.zeros((len(states), len(states)))
np.add.at(edges, (ids[:-360], ids[360:]), weights)
edges = edges+edges.T
for i, row in enumerate(edges):
    states[i]['neighbors'] = [[int(j), float(row[j])] for j in np.flatnonzero(row)]
same = average(codes[:-360] == codes[360:], weights)

# Synthetic reference from normal oceanic type. Same averaging for the platform.
a, d = (by_type[k] for k in ('A1', 'D-'))
t0, rho0 = a['meanT'], a['volumeRho']
gel = OCEAN/(4*np.pi*RADIUS**2)
mean_fraction = 1-2*np.log(4/3)
scales = {'volumeP1': 3*gel, 'volumeMean': gel/mean_fraction, 'volumeP2': 2*gel}
for m in mantle_range:
    scales['pairAt'+str(m)] = d['meanT']*(1-d['volumeRho']/m)-t0*(1-rho0/m)
ratios = {}
for key, value in scales.items():
    ratios[key] = dict(HanalogKm=float(value), T0overH=t0/value, kmPerV=value/H,
                       T0inV=H*t0/value, WanalogKm=[value/3, value/2])
ledger = dict(version='earth-column-lab-v1', archives=FILES, units=['km','g/cm3'],
              H=H, radiusKm=RADIUS, oceanKm3=OCEAN, globalLiquidKm=gel,
              mantle=mantle_range, water=water, beta=water/rm,
              T0=t0, rho0=rho0, meridianKm=np.pi*RADIUS/180,
              adjacentSameType=same, analogues=ratios, types=by_type, states=states)
print(json.dumps(ledger, ensure_ascii=False, allow_nan=False, separators=(',', ':')))
