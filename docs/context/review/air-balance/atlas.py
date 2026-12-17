"""Common-scale physical observations, before any projection into game fields."""
from pathlib import Path
import numpy as np
import sys
from carrier import HERE
from worlds import PAIRS
from maps import panel


if __name__=='__main__':
    tmp,out=map(Path,sys.argv[1:])
    data=tmp/'atlas'
    data.mkdir(exist_ok=True)
    for pair in PAIRS:
        name=str(pair['integrated']['seed'])+'.npz'
        with np.load(tmp/'wall'/name) as w,np.load(tmp/'seam'/name) as s:
            assert np.array_equal(w['z'],s['z'])
            np.savez(data/name,z=w['z'],wall=w['precip'],seam=s['precip'],old=w['old'],
                     snow=w['snow'],missing=1.-w['valid'],melt=w['melt'])
    mass=[0,10,100,1000,10000,100000]
    spec=lambda text,k:(text,lambda d:d[k],'magma',mass)
    panel(data,out,'rain.png','Осадки за третий год',
          'Одинаковая география L   /   кг/м² за 360 суток, шкала ln(1 + x). Шов X меняет только перенос в атмосфере.',
          [spec('D   ·   исходный ветер','old'),spec('Баланс   ·   стенки','wall'),spec('Баланс   ·   шов X','seam')])
    panel(data,out,'cold.png','Хранение и отдача воды',
          'Снег и таяние в кг/м², шкала ln(1 + x). Жёлтым справа выделены ячейки вне области вмешательства.',
          [('Снег на конец третьего года',lambda d:d['snow'],'inferno',[0,10,100,1000,10000,150000]),
           spec('Таяние за третий год','melt'),('Спрос отсутствует',lambda d:d['missing'],'cividis',[0,1])])
