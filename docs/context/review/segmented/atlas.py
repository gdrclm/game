"""Render only the frozen ledgers. No model or selection runs here."""
import sys
import json
import gzip
from pathlib import Path
import numpy as np

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.collections import LineCollection
from matplotlib.backends.backend_pdf import PdfPages

R=Path(__file__).resolve().parent
sys.path.insert(0,str(R.parent/'mainland'))
from forms import describe,measure,aligned
P=Path(sys.argv[1])
checks=json.loads((P/'checks.json').read_text())
ink='#143444'
blue='#057786'
rust='#c74e28'
plt.rcParams.update({'font.size':10,'font.family':'DejaVu Sans','text.color':ink,
                     'axes.titlecolor':ink,'pdf.fonttype':42,'pdf.compression':9})
# Adjacent sea/land colours change exactly at zero.
relief=ListedColormap(np.vstack([plt.get_cmap('Blues_r')(np.linspace(.94,.63,128)),
                                 plt.get_cmap('YlOrBr')(np.linspace(.18,.92,128))]))
def page(k,group,title,subtitle):
    fig=plt.figure(figsize=(13.5,10.6),facecolor='#f6f5ee')
    fig.text(.044,.956,'PATHS    /    06-A2-I     •     '+group,size=10,color=blue,weight='bold')
    fig.text(.956,.956,f'{k:02d}    /    15',size=10,ha='right',color=blue)
    fig.text(.044,.91,title,size=22,weight='bold')
    fig.text(.044,.88,subtitle,size=11)
    ax=[]
    for j in range(6):
        a=fig.add_axes([.044+.469*(j%2),.608-.268*(j//2),.442,.225])
        a.set_axis_off()
        ax.append(a)
    return fig,ax
def finish(fig,foot):
    fig.text(.044,.028,foot,size=10,color=blue)
    pdf.savefig(fig,dpi=130)
    plt.close(fig)
def panel(a,title,grid,cm=relief,lo=-.35,hi=.35):
    a.set_title(title,loc='left',size=11,pad=5,weight='bold')
    a.imshow(grid,cmap=cm,vmin=lo,vmax=hi,interpolation='nearest')
def xyz(f):
    return [f['x'],f['y']]
def pages(index,row):
    seed=str(row['seed'])
    def load(suffix):return json.loads((P/(seed+'-'+suffix+'.json')).read_text())
    a=load('result')
    assert a['pre']==row['base'] and a['version']=='worldgen-v1-06a2i-segmented'
    d=json.loads(gzip.decompress((P/(seed+'.json.gz')).read_bytes()))
    assert len(d['ledger'])==8 and d['winner']['id']==a['winner']
    data=load('maps')
    z=lambda key:np.array(data[key]).reshape(128,256)
    ad=a['admission']
    dry=z('final')>0
    forms={k:describe(z(k)>0) for k in ['pre','post','final']}
    assert sorted(b['area'] for b in forms['final']['bodies'])==sorted(b['landCells'] for b in ad['continents'])
    fig,ax=page(2*index+2,'ИСТОЧНИКИ    /    '+seed,'Где возникает направленный отклик',
        f"{a['faces']} граней    •    {a['segments']} участков    •    {a['neutral']} нейтральных граней    •    {a['arcs']} направляющих    •    {a['winner']} ведёт след")
    panel(ax[0],'01   Унаследованное ложе B   ·   −0,03 … 0,25 V',z('B'),'viridis',-.03,.25)
    panel(ax[1],'02   Доля ядра   ·   0 … 1   /   границы и центры плит',z('q'),'bone',0,1)
    panel(ax[2],'03   Участки   ·   цвет меняется на стыках',z('B'),'Greys',-.15,.6)
    panel(ax[3],'04   Контраст B − A   ·   синий −   /   рыжий +',z('B'),'Greys',-.15,.6)
    panel(ax[4],'05   Дуги и исходные пробы   ·   лидер выделен',z('q'),'bone',0,1)
    face,colors,deltas=[],[],[]
    for j,t in enumerate(d['parts']):
        for u,v,_,delta in t['faces']:
            x,y=(u%256+v%256)/2,(u//256+v//256)/2
            dx,dy=(0,.5) if abs(u-v)==1 else (.5,0)
            face.append([(x-dx,y-dy),(x+dx,y+dy)])
            colors.append(plt.get_cmap('tab10')(j%10))
            deltas.append(plt.get_cmap('RdBu_r')(.5+.5*np.clip(delta/2,-1,1)) if t['sign'] else '#424851')
    for axis,colorset,wide in [(1,'#ffb541',.9),(2,colors,2.1),(3,deltas,2.6)]:
        ax[axis].add_collection(LineCollection(face,colors=colorset,linewidths=wide,rasterized=True))
    for p in {p:xy for r in d['rows'] for p,xy in r['seedPoints'].items()}.values():
        ax[1].plot(*xyz(p),'o',ms=4,color=rust)
    ax[4].add_collection(LineCollection([[xyz(p) for p in g['curveSamples']] for g in d['arcs']],colors='#fd7047',linewidths=1.6))
    b=ax[5]
    b.set_axis_on()
    b.set_facecolor('#f6f5ee')
    b.set_title('06   Отклик пробы   ·   доля от площади и сила',loc='left',size=11,weight='bold')
    for j,t in enumerate(d['ledger']):
        win=t['id']==a['winner']
        ax[4].add_patch(plt.Circle(xyz(t['point']),t['radius'],color='#ffce32' if win else '#15c4d2',fill=False,lw=2))
        u=t['material']['core']
        v=t['material']['margin']
        b.barh(j,[u],height=.62,color='#ae693d')
        b.barh(j,[v],left=u,height=.62,color='#e7bb55')
        b.barh(j,[1-u-v],left=u+v,height=.62,color='#79babc')
        b.plot(t['score'],j,'D',color=ink,ms=5)
        b.text(-.015,j,t['id'],ha='right',va='center',weight='bold' if win else 'regular',size=9)
        b.text(1.02,j,'%.4f'%t['score'],va='center',size=9)
    b.set(xlim=(-.2,1.18),ylim=(7.8,-1),xticks=[],yticks=[])
    for sp in b.spines.values():sp.set_visible(False)
    finish(fig,'Шаг макросетки   •   256 × 128. Контраст в км аналога, насыщение при ±2. В пробах слева направо ядро, переход, океан. Ромб — вклад в след.')
    status='экспорт Phase 2' if a['strict'] else 'отказ Phase 1'
    fig,ax=page(2*index+3,'ГЕОГРАФИЯ    /    '+seed,'Поверхность и проверка опоры',
        f"{status}    •    крупных тел {len(ad['continents'])}    •    подтверждено {ad['supportedBodyCount']}    •    горных систем {a['mountains']}    •    морских горловин {len(ad['passages'])}")
    panel(ax[0],'01   Свободная поверхность   ·   −0,2 … 0,4 V',z('free'),'viridis',-.2,.4)
    panel(ax[1],'02   Первое равновесие   ·   до абразии',z('pre'))
    panel(ax[2],'03   Повторное равновесие   ·   после абразии',z('post'))
    panel(ax[3],'04   Итоговые высоты и глубины',z('final'))
    g=data['projection']
    w,h=g['width'],g['height']
    ax[3].add_patch(plt.Rectangle((g['originX'],g['originY']),(w-1)/8,(h-1)/8,fill=False,color='white',lw=.8))
    classes=np.where(dry,np.where(z('q')>.5,2,1),0)
    classes[z('mountains')==6]=3
    panel(ax[4],'05   Суша   ·   ядро бирюзовое, горы коричневые',classes,ListedColormap(['#dbe6e7','#e8c993',blue,'#773922']),0,3)
    fine=np.fromfile(P/(seed+'.f32'),'<f4').reshape(h,w)
    sea=np.array(data['open']).reshape(h,w)
    regional=np.where(fine>0,2,sea)
    panel(ax[5],f"06   Открытая вода   ·   {ad['connected']} островов в общей сети",regional,
          ListedColormap(['#142c49','#3182a6','#ecce86']),0,2)
    finish(fig,'02–04   •   Синий — глубина, охра — высота. Общий диапазон ±0,35 V. Белая рамка — область 06 с шагом ⅛. Тёмная вода изолирована.')
    return dict(seed=a['seed'],forms=forms,stages={k:a[k] for k in ['segments','arcs','faces','neutral','exactChanges',
        'winner','mountains','volcanic','routes','origins','waterLinks','basins','strict','status']},
        final={k:ad[k] for k in ['continents','supportedBodyCount','passages','shaped','landed','connected','eligible','reasons']})
with PdfPages(P/'atlas.pdf',metadata={'CreationDate':None,'ModDate':None,'Title':'PATHS · 06-A2-I'}) as pdf:
    fig,ax=page(1,'СРАВНЕНИЕ    /    МАСШТАБ 1 : 1','Шесть миров на одной шкале',
        'Итоговая поверхность. Синий — глубина, охра — высота над водой. Диапазон от −0,35 до +0,35 V. Один пиксель данных на макроклетку.')
    for axis,row in zip(ax,checks,strict=True):
        seed=str(row['seed'])
        v=json.loads((P/(seed+'-maps.json')).read_text())
        a=json.loads((P/(seed+'-result.json')).read_text())
        ad=a['admission']
        panel(axis,f"{seed}    /    тел {len(ad['continents'])}    •    с опорой {ad['supportedBodyCount']}    •    {'Phase 2' if a['strict'] else 'отказ Phase 1'}",
              np.array(v['final']).reshape(128,256))
    finish(fig,'Критерии применены после расчёта. Площадь от 819 клеток. Ядро занимает строго больше половины клетки. Связная опора от 50% площади тела.')
    results=[pages(i,row) for i,row in enumerate(checks)]
    groups=[]
    for pageIndex in range(2):
        fig,ax=page(14+pageIndex,'СРАВНЕНИЕ    /    H → I','Положение первой береговой линии',
            'Слева условная ветвь H. Справа локальные участки и независимая область источника I. Обе карты до абразии при одинаковом запасе воды.')
        for j in range(3):
            idx=3*pageIndex+j
            seed=str(checks[idx]['seed'])
            first=np.array(json.loads((P.parent/(seed+'-local.json')).read_text())['signed']).reshape(128,256)
            current=json.loads((P/(seed+'-maps.json')).read_text())
            new=np.array(current['pre']).reshape(128,256)
            change=int(((first>0)!=(new>0)).sum())
            results[idx]['changedFromH']=change
            panel(ax[2*j],seed+'   /   H',first)
            panel(ax[2*j+1],f'I   /   смена среды в {change} клетках',new)
            for pair in measure(np.array(current['final']).reshape(128,256)>0):
                groups.append((seed,pair[0]['anchor'],aligned(pair,64)))
        finish(fig,'Сопоставление совокупного изменения. Изолированные вмешательства приведены в checks.json. Моря и суша на общей шкале ±0,35 V.')
    for j,(seed,anchor,u) in enumerate(groups):
        row=next(r for r in results if str(r['seed'])==seed)
        for other,match,v in groups[:j]:
            if seed==other:continue
            n=max(len(u&v),len(u&{-x for x in v}))
            row.setdefault('otherWorlds',[]).append(dict(anchor=anchor,other=other,match=match,iou64=n/(len(u)+len(v)-n)))
(P/'summary.json').write_text(json.dumps(results,indent=1)+'\n')
