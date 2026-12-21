"""Verify the joint handoff before running the isolated physical consumers."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from sphere import Planet, N, digest
from geography import labels, LIMIT

HERE = Path(__file__).resolve().parent
LAB = 'worldgen-v1-06a2m-atlas-2'
ORDER = ('saturation', 'snow', 'film', 'open', 'wetFraction', 'temperature',
         'rain', 'snowfall', 'melt', 'runoff', 'demand', 'evap', 'snowDays',
         'lake', 'spill', 'terminal', 'inundated')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def maps(p):
    """Annual physical diagnostics; NaN means no paired terrestrial demand."""
    land = np.asarray(p['wetFraction']).reshape(4, N) == 0
    if 'inundated' in p:
        land &= p['inundated'].reshape(4, N) == 0
    demand = np.where(land, p['demand'].reshape(4, N), 0).sum(axis=0)
    evap = np.where(land, p['evap'].reshape(4, N), 0).sum(axis=0)
    ratio = np.divide(evap, demand, out=np.full(N, np.nan), where=demand > 0)
    out = dict(saturation=p['saturation'].mean(axis=0), unmet=1-ratio,
               snowRange=np.ptp(p['snow'], axis=0), rain=p['rain'].sum(axis=0))
    if 'lake' in p:
        direct = p['terminal'].reshape(4, N).sum(axis=0)
        down = p['down'].ravel()
        mask = down >= 0
        out.update(lake=p['lake'][-1], outlet=p['spill'].reshape(4, N).sum(axis=0)
                   + np.bincount(down[mask], weights=direct[mask], minlength=N))
    return {k: a.reshape(128, 256) for k, a in out.items()}


def build(p, log):
    meta = json.loads(subprocess.check_output(
        ['node', '-p', 'JSON.stringify(require(process.argv[1]).contract)', str(HERE/'observations.cjs')]))
    identity = json.loads(p['identity'].item())
    seed = int(p['seed'])
    assert identity == log['identity'] and identity['version'] == LAB and identity['seed'] == seed
    old = json.loads((HERE.parent/'planetary/evidence/planet'/f'{seed}.json').read_bytes())['identity']
    assert identity['streams'] == old['streams']
    assert identity['source'] == log['geology']['source'] and identity['terrain'] == log['geology']['z']
    assert identity['flux'] == log['flow']['flux']
    seasons = log['seasons']
    assert len(seasons) == 12 and seasons[0]['start'] == log['initial']
    for i, current in enumerate(seasons):
        assert (current['year'], current['season']) == (1+i//4, i%4)
        assert not i or current['start'] == seasons[i-1]['end']
    assert seasons[8]['start'] == identity['start'] and seasons[-1]['end'] == identity['end']
    planet = Planet()
    z = p['z'].reshape(N)
    assert identity['terrain'] == sha(z.astype('<f8').tobytes())
    assert identity['mesh'] == planet.hash and np.array_equal(p['neighbors'], planet.neighbors)
    assert float(p['area']) == planet.area == log['area']
    down, _ = planet.drainage(z)
    assert np.array_equal(down.ravel(), p['down'].ravel())
    basin = p['basins'].reshape(N)
    successor = np.where(down.ravel() < 0, np.arange(N), down.ravel())
    while not np.array_equal(successor, successor[successor]):
        successor = successor[successor]
    assert np.array_equal(np.where(z > 0, successor, -1), basin)
    data = {k: p[k] for k in ORDER}
    assert log['observationHash'] == digest(*data.values())
    temperature = data.pop('temperature')
    assert all(v.shape == (4, N) for v in [temperature, *data.values()])
    ids, fine = p['fineIds'], p['fineZ']
    assert ids.ndim == 1 and np.issubdtype(ids.dtype, np.integer)
    assert len(np.unique(ids)) == len(ids) and np.all((0 <= ids) & (ids < N))
    assert fine.shape == (len(ids), 8, 8) and np.isfinite(fine).all()
    assert np.all((fine > 0) == (z[ids, None, None] > 0))
    assert np.allclose(fine.mean((1, 2)), z[ids], atol=1e-16, rtol=1e-14)
    coast = ((z > 0)[:, None] != (z[planet.neighbors] > 0)).any(axis=1)
    assert np.array_equal(ids, np.flatnonzero(coast | coast[planet.neighbors].any(axis=1)))
    dry = labels(z > 0, planet.i, planet.j)
    counts = np.bincount(dry[z > 0], minlength=N)
    islands = [np.flatnonzero(dry == k).tolist() for k in np.flatnonzero((counts > 0) & (counts < LIMIT))]
    regional = dict(parents=ids.tolist(), geometry=digest(ids, fine), subdivision=8, islands=islands)
    assert regional['geometry'] == log['regional']
    water = labels(z <= 0, planet.i, planet.j)
    components, areas = np.unique(water[z <= 0], return_counts=True)
    ocean = np.zeros(N, bool)
    if len(components):
        ocean = water == components[areas.argmax()]
    return dict(**meta, identity=identity, areaBasis='total_cell', areaM2=planet.area,
                observationHash=log['observationHash'], regional=regional,
                width=256, basin=basin.tolist(), ocean=ocean.tolist(), neighbors=planet.neighbors.tolist(), z=z.tolist(), down=down.ravel().tolist(),
                temperatureK=temperature.tolist(),
                seasons=[dict(index=s, data={k: v[s].astype(float).tolist() for k, v in data.items()})
                         for s in range(4)])


def run(path):
    log = json.loads(path.with_suffix('.json').read_bytes())
    with np.load(path, allow_pickle=False) as p:
        data = build(p, log)
    raw = json.dumps(data, separators=(',', ':'), allow_nan=False).encode()
    result = subprocess.check_output(['node', str(HERE/'observations.cjs'), sha(raw)], input=raw)
    receipt = json.loads(result)
    assert receipt['checkpoint']['sha256'] == sha(raw)
    assert len(log['seasons']) == 12 and len(receipt['hydrology']) == 4
    for row, season in zip(receipt['hydrology'], log['seasons'][-4:]):
        assert np.isclose(row['endLake']['value']*row['endLake']['validM2'],
                          season['basins']['lakeKg'], rtol=1e-11)
        assert np.isclose(row['endWet']['value']*row['endWet']['validM2'],
                          season['basins']['wetM2'], rtol=1e-11)
        assert np.isclose(row['returnedKg']/(N*data['areaM2']), season['means']['returned'],
                          atol=1e-10, rtol=1e-11)
    sys.stdout.buffer.write(result)


if __name__ == '__main__':
    run(Path(sys.argv[1]))
