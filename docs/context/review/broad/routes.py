"""Optional extraction from the original 06-A2 strict observation logs."""
from measure import *
raw=Path(sys.argv[1])
rows=[]
for mode in ('default','mainland','transmission'):
    cases={r['seed']:r for r in map(json.loads,(raw/(mode+'.jsonl')).read_text().splitlines())}
    for seed in seeds:
        obs=cases[seed]['observation']
        assert obs['hashes']==archive[seed,mode]['hashes']
        rows.append(dict(seed=seed,model=mode,surfaceHash=obs['hashes']['final'],routeHash=obs['hashes']['routes'],
            **{k:obs['routes'][k] for k in ['total','seaRoutes','seaLanes','exact','mixedLanes','chokepoints']}))
(out/'routes.json').write_text(json.dumps(rows,indent=2)+'\n')
