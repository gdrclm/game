"""Generate the companion atlas from selection/maps.cjs and author/project.cjs outputs."""
from pathlib import Path
import sys
import json
from hashlib import sha256
from collections import Counter
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Rectangle
from matplotlib import patheffects as pe
import numpy as np

raw, out = Path(sys.argv[1]), Path(__file__).parent
prior = json.loads((out.parent/'selection/verification.json').read_text())
controls = {c['seed']:c for c in prior['transport']['positiveControls']}
ink, paper, sea, amber = '#102e40','#fcfaf4','#164f70','#ffcf59'
plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'text.color':ink,'pdf.compression':9})
colors = ListedColormap(['#103755','#164f70','#28789a','#77b4c3','#eece94','#bcc585','#7aa271','#577f61','#755843'])
bounds = BoundaryNorm([-2,-.09,-.04,-.01,np.nextafter(0.,1.),.01,.04,.08,.15,2],colors.N)
types = {'inherited':2,'volcanic_satellite':3,'shelf_remnant':4}
origin = ListedColormap([sea,'#94a9b1','#75d8ae',amber,'#fc7563'])
shadows = [pe.withStroke(linewidth=2.2,foreground=ink),pe.Normal()]

def panel(x,w,data,palette,scale=None):
    ax=fig.add_axes([x,.392,w,.408])
    ax.imshow(data,cmap=palette,norm=scale,interpolation='none',**({} if scale else {'vmin':0,'vmax':4}))
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_color('#789aa7')
    return ax

def label(x,y,text,size=10,bold=False,color=ink,**kwargs):
    fig.text(x,y,text,size=size,weight='bold' if bold else 'normal',color=color,**kwargs)

def tag(ax,x,y,name):
    ax.text(x,y,name,va='center',ha='center',size=9,weight='bold',color=ink,zorder=6,
            bbox=dict(boxstyle='circle,pad=.17',fc=paper,ec=ink,lw=.8))

def local(i):
    o=i['physicalOrigin']
    return dict(id=i['islandId'],cells=i['areaCells'],origin=o['mechanism'],parent=o.get('parentPeakCell'),
                plate=o['sourcePlateId'],inherited=o['inheritedLandCells'],volcanic=o['volcanicRaisedCells'],
                fault=o['faultRaisedCells'],cold=i['inheritedSignals']['coldPressure'],
                wetness=i['localClimate']['wetness'],sources=i['waterAccess']['sourceCellCount'],
                storm=i['localPressure']['exposedLandStormContribution'],
                supply=i['localRecovery']['lowSeasonAllocatedSupplyPerLandArea'])

ledger={}
with PdfPages(out/'atlas.pdf',metadata={'Title':'Paths · Рельеф, проходы и происхождение островов','CreationDate':None}) as pdf:
    for position,seed in enumerate([2027808484,1168653571,1541067307,2027109451],1):
        m=json.loads((raw/f'{seed}.json').read_text())
        data=(raw/f'{seed}-projection.json').read_bytes()
        p=json.loads(data)
        assert m['hashes']==prior['mapHashes'][str(seed)]
        g=m['grid']
        w,h=g['width'],g['height']
        assert g['subdivision']==8
        fig=plt.figure(figsize=(14,8.5),facecolor=paper)
        label(.04,.933,'PATHS     /     06      •      ФИЗИЧЕСКИЕ ИСТОЧНИКИ',11,True,sea)
        label(.96,.933,f'worldgen-v1-c3       /       {position} из 4',11,True,sea,ha='right')
        label(.04,.861,f'Мир {seed}',23,True)
        label(.96,.869,f"Горные системы   {len(p['mountains'])}       /       Морские рёбра маршрутов   {len(p['lanes'])}       /       Связная ёмкость   {m['admission']['connected']}",11,ha='right')
        label(.04,.81,'Общая поверхность   /   256 × 128',12,True)
        label(.545,.81,f'Происхождение островов   /   {w} × {h}   ·   шаг ⅛',12,True)
        ax=panel(.04,.47,np.array(m['bed']).reshape(128,256),colors,bounds)
        ax.add_patch(Rectangle((g['originX'],g['originY']),(w-1)/8,(h-1)/8,fill=False,lw=1.1,ec=amber))
        for line in p['lanes']:
            x,y=zip(*line['points'])
            ax.plot(x,y,color='#eafeff',lw=.8,alpha=.88)
        for mountain in p['mountains']:
            ax.plot(*[[mountain[k][c] for k in ['start','end']] for c in ['x','y']],
                    color='#ed6b50',lw=1.7,path_effects=shadows)
        ax.set(xlim=(-.5,255.5),ylim=(127.5,-.5))
        ctrl=controls.get(seed,{})
        for letter,key in zip('AB',ctrl.get('passageIds',[])):
            cell=next(r['cellIndex'] for r in p['passages'] if r['passageId']==key)
            tag(ax,cell%256,cell//256,letter)
        raster=(np.array(m['regional'])>0).astype(int)
        for i in p['islands']:
            assert sum(n for _,n in i['landRuns'])==i['areaCells']
            for start,n in i['landRuns']:
                assert np.all(raster[start:start+n]==1)
                raster[start:start+n]=types[i['physicalOrigin']['mechanism']]
        detail=panel(.545,.415,raster.reshape(h,w),origin)
        span=80
        detail.plot([w*.05,w*.05+span],[h*.94]*2,color='white',lw=2,path_effects=shadows)
        detail.text(w*.05,h*.90,'10 макроклеток',size=8,color='white',path_effects=shadows)
        label(.04,.366,'Белые линии — водные пути. Красные оси — горные системы.',10)
        label(.04,.341,'Рамка — регион. Высоты и глубины в шкале основного атласа.',10)
        counts=Counter(i['physicalOrigin']['mechanism'] for i in p['islands'])
        for j,(k,title) in enumerate([('inherited','Наследование'),('volcanic_satellite','Спутники'),('shelf_remnant','Шельф')]):
            x=.545+j*.142
            label(x,.36,'■',15,True,origin(types[k]),path_effects=[pe.withStroke(linewidth=1,foreground=ink)])
            label(x+.019,.363,f'{title}  {counts[k]}',10)
        label(.545,.335,'Серым показана прочая суша в окне. Цифрами отмечена одна семья.',9)
        rows=sorted(p['islands'],key=lambda i:-i['areaCells'])
        parent,child=next((a,b) for a in rows if a['physicalOrigin']['mechanism']=='inherited'
            for b in rows if b['physicalOrigin']['mechanism']=='volcanic_satellite' and
            b['physicalOrigin'].get('parentPeakCell')==a['physicalOrigin']['parentPeakCell'] and
            np.hypot(a['anchor']['x']-b['anchor']['x'],a['anchor']['y']-b['anchor']['y'])>7)
        members=[parent,child]
        for n,i in enumerate(members,1):
            x,y=[int((i['anchor'][axis]-g['origin'+axis.upper()])*8) for axis in 'xy']
            assert any(start<=y*w+x<start+length for start,length in i['landRuns'])
            detail.annotate(str(n),xy=(x,y),xytext=(0,23 if i['anchor']['y']<members[2-n]['anchor']['y'] else -23),textcoords='offset points',
                color=ink,weight='bold',size=10,ha='center',va='center',
                arrowprops=dict(arrowstyle='-',color=paper,lw=1.1,path_effects=shadows),
                bbox=dict(boxstyle='circle,pad=.2',fc=paper,ec=ink,lw=.6))
        pair=list(map(local,[parent,child]))
        assert pair[0]['plate']==pair[1]['plate']
        label(.545,.268,f"Общая вершина {pair[0]['parent']}   /   {pair[0]['plate']}",12,True)
        for x,title in zip([.545,.587,.66,.738,.818,.896],['№','Площадь','Влага','Шторм','Источн.','Подача']):
            label(x,.222,title,9,True,sea)
        for n,i in enumerate(pair,1):
            for x,v in zip([.545,.587,.66,.738,.818,.896],[n,i['cells'],i['wetness'],i['storm'],i['sources'],i['supply']]):
                label(x,.222-n*.036,str(v),10)
        label(.545,.102,'Источники и площадь в клетках. Подача в сухой сезон на единицу площади.',8.8)
        if ctrl:
            label(.04,.268,'Перекрытие проходов   /   длины водных путей',12,True)
            names=['Открыто','Только A','Только B','A и B']
            for n,pairIds in enumerate(ctrl['linePairs']):
                label(.04,.218-.046*n,' → '.join(map(str,pairIds)),10,True,sea)
                for idx,dist in enumerate(ctrl['observed']):
                    label(.173+idx*.085,.218-.046*n,names[idx]+'  '+str(dist[n] if dist[n]!=None else '×'),9)
            label(.04,.102,'×   Нет пути между терминалами. Единица длины — макроклетка.',9)
        else:
            label(.04,.268,'Границы наблюдения',12,True)
            label(.04,.216,'Показаны измеренные водные рёбра выбранных маршрутов.',10)
            label(.04,.176,'Контролируемые перекрытия приведены на страницах 2 и 3.',10)
            label(.04,.102,'Ось горной системы показывает направление. Ширина пояса не задана.',9)
        all_rows=list(map(local,rows))
        eligible=max((c['eligibleIds'] for c in m['admission']['seas']),key=len)
        assert len(eligible)==m['admission']['connected']
        for row in all_rows:
            row['connectedEligible']=row['id'] in eligible
        print(seed,len(eligible),sum(i['connectedEligible'] and not i['sources'] for i in all_rows),
            sum(i['connectedEligible'] and not i['cold']['coveredLandCells'] for i in all_rows))
        ledger[seed]=dict(hashes=m['hashes'],projectionDigest=sha256(data).hexdigest(),
            mountains=p['mountains'],waterEdges=len(p['lanes']),connected=m['admission']['connected'],
            closure=ctrl.get('passageIds'),family=[i['id'] for i in pair],counts=counts,islands=all_rows)
        label(.04,.038,'ИСТОЧНИКИ     /     Phase 1   •   mountainBeltCandidates, measuredWaterPath, physicalOrigin       /       Phase 2   •   regionalIslandEnvironmentalProjection',9,True,sea)
        pdf.savefig(fig)
        plt.close(fig)
(out/'sources.json').write_text(json.dumps(ledger,indent=1)+'\n')
