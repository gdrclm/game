"""Analytical and adversarial checks separate from the observed outcome table."""
import sys
import csv
from pathlib import Path
import numpy as np
from audit import possible, distance

def geometry():
    sea=np.zeros((128,256),bool)
    sea[65,100]=True
    reach=possible(sea.ravel()).reshape(sea.shape)
    assert reach[65,96] and reach[63,97]
    assert not reach[61,96] and not reach[65,95]
    assert distance(sea.ravel())[61*256+96]==4
    sea.fill(False)
    sea[0,0]=True
    reach=possible(sea.ravel()).reshape(sea.shape)
    assert reach[4,0] and not reach[0,-1] and not reach[-1,0]

def bounds():
    # Exactly as in the two-stage rounding, with all positive terms maximized.
    assert round(round(.0125*.72+.12,6)+round(.0125*.16,6),6)==.131
    # Positive weights saturate for speed 1 and infinite unit-strength tail.
    r=.68
    tail=r**5/(1-r)
    max_vapor=tail/(.5+r/(1-r))+.0125
    # Half a unit on vapor, base, gain, final. Use a conservative error envelope.
    cap=.12+.88*max_vapor+2e-6
    assert cap<.34
    print('tail fraction',max_vapor-.0125,'upper bound including rounding',cap)

def check(path):
    def read(name):
        with (path/(name+'.csv')).open() as f:
            return [r for r in csv.DictReader(f) if r['seed']=='all']
    groups={r['group']:r for r in read('cohorts')}
    def n(g,k='n'):
        return int(groups[g][k])
    assert n('land')==sum(n('distance'+str(i)) for i in range(1,5))+n('farWater')
    assert n('zero')==n('land','windMiss')+n('land','radialMiss')+n('land','noNearby')
    assert n('zero')==n('zero','dry')==n('afterFour')+n('unreached')
    assert n('farWater')==n('farWaterMiss')+n('farWaterHit') and n('farWaterHit')>0
    assert n('land','activeHeight')==0
    ops={(r['group'],r['mode']):r for r in read('interventions')}
    for k in ['higher','lower','outOfDry','intoDry','delta']:
        assert ops['land','noMountain'][k]==ops['land','noRelief'][k]
        assert float(ops['land','noElevation'][k])==0
    assert int(ops['land','noShadow']['lower'])==0
    assert int(ops['land','noBoost']['higher'])==0
    assert int(ops['zero','extended']['outOfDry'])==0
    assert int(ops['windMiss','reverseFetch']['higher'])>0
    assert all(int(ops['farSource',k]['higher'])==0 for k in ['reverseFetch','noSupply'])
    print('coverage, control signs and exclusions verified')

if __name__=='__main__':
    geometry()
    bounds()
    check(Path(sys.argv[1]))
