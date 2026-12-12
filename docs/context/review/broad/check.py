"""Small diagnostics, never used as world acceptance criteria."""
from measure import *
from tempfile import TemporaryDirectory
from shutil import copyfile

# One known DCT-II mode. Constant offsets cannot change a measured band.
s=scale(7+np.cos(2*np.pi*(col+.5)/32))
assert s['fraction32']>.99999999 and s['fraction64']<1e-14
assert abs(s['rms32']-2**-.5)<1e-12
assert scale(np.ones(row.shape))['fraction16'] is None
assert components(np.eye(3,dtype=bool))['largest']==1
d=distance([dict(loadSpan=[dict(x=0,y=0),dict(x=4,y=0)])])
assert d[3,8]==5 and d[3,4]==3
root=Path(sys.argv[1])
# An altered raster must fail its manifest check before any measurement.
with TemporaryDirectory() as tmp:
    target=Path(tmp)/str(seeds[0])
    target.mkdir()
    copyfile(root/target.name/'trace.json',target/'trace.json')
    (target/'q.bin').write_bytes(np.zeros(row.shape,dtype='<f8').tobytes())
    _,read=sources(Path(tmp),seeds[0])
    try: read('q')
    except AssertionError: pass
    else: raise AssertionError('Changed q accepted')

saved=json.loads((out/'sources.json').read_text())
assert len(saved['worlds'])==len(seeds)==6 and saved['bound']==bound()
for seed,record in zip(seeds,saved['worlds'],strict=True):
    trace,a=sources(root,seed)
    assert record['seed']==seed
    for name in trace['arrays']: a(name)
    assert json.loads(json.dumps(evaluate(root,seed)))==record
    assert np.array_equal(a('restore-Z'),a('111-Z'))
    assert np.array_equal(a('restore-Y'),a('111-Y'))
    # Constant shift of the diagnostic datum and all bed heights changes no water volume.
    for state in ('111','110'):
        y=a(state+'-Y')
        h=trace['states'][state]['h0']
        assert np.allclose(np.maximum(h-y,0),np.maximum((h+1)-(y+1),0),rtol=0,atol=1e-15)
    assert trace['states']['111']['hashes']['responded']!=trace['states']['110']['hashes']['responded']
    assert trace['states']['110']['hashes']['responded']!=trace['states']['010']['hashes']['responded']
print('Six controls, spectra, connectivity, geometry, integrity, sources, water and restoration passed.')
