"""Aligned maps, measured transects, and one registered diagnostic aperture."""
from pathlib import Path
import sys
import json
import numpy as np
import shapely as sh
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import LinearSegmentedColormap,SymLogNorm,Normalize
from matplotlib.collections import PatchCollection
from shapely.plotting import patch_from_polygon
from survey import b,S
import model as m

folder=Path(sys.argv[1])
def read(name):
    return json.loads((folder/(name+'.json')).read_text())

run=read('results')
templates,sed=m.read(folder)
ink='#142c40'
paper='#faf9f4'
teal='#076c69'
rust='#af4327'
gray='#536878'
bg='#d6e0e2'
colors={'D-':'#ba694e','G1':'#574777','G2':'#ac80a8','H1':'#24847b','I1':'#d5a846','A1':bg}
height=LinearSegmentedColormap.from_list('height',['#133859','#317c91','#9bd4c8','#f8e696','#ce6239','#681744'])
delta=LinearSegmentedColormap.from_list('difference',['#193c70','#689cc0','#f4f3ea','#ec9962','#90270d'])
plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'font.size':10,
                     'axes.edgecolor':'#c3cdd0','text.color':ink,'axes.labelcolor':ink,
                     'xtick.color':gray,'ytick.color':gray})
def text(x,y,value,size=11,color=ink,weight='normal',**args):
    fig.text(x,y,value,fontsize=size,color=color,weight=weight,**args)

def page(n,title,caption):
    global fig
    fig=plt.figure(figsize=(16,11),facecolor=paper)
    text(.04,.948,'PATHS     /     06-A2-F      •      ГЕОЛОГИЧЕСКИЕ ПЕРЕХОДЫ',11,teal,'bold')
    text(.96,.948,f'{n:02d}    /    09',11,teal,'bold',ha='right')
    text(.04,.881,title,23,ink,'bold')
    text(.04,.84,caption,12,gray)
    text(.04,.023,'ИССЛЕДОВАНИЕ      /      composite-columns-lab-v1      •      12.12.2026',10,teal,'bold')
    text(.96,.023,'Материал и проекция    /    без расчёта береговой линии',10,teal,'bold',ha='right')

def done():
    pdf.savefig(fig)
    plt.close(fig)

def panel(i,j,title):
    x=.04+.312*j
    y=.475-.355*i
    text(x,y+.317,title,12,teal,'bold')
    ax=fig.add_axes([x,y,.294,.30],facecolor=bg)
    ax.set_xticks([])
    ax.set_yticks([])
    return ax

def draw(ax,polys,colors,bounds):
    patches=[]
    cols=[]
    for p,c in zip(polys,colors,strict=True):
        for g in sh.get_parts(p):
            if g.area:
                patches.append(patch_from_polygon(g))
                cols.append(c)
    ax.add_collection(PatchCollection(patches,facecolors=cols,edgecolors='face',linewidths=.12))
    x0,y0,x1,y1=bounds
    ax.set(aspect='equal',xlim=(x0,x1),ylim=(y0,y1))

def shapes():
    page(1,'Что меняется при восстановлении исходного контура',
         'Одинаковые площадь, масштаб и состав внутри каждой пары. Ориентация по главной оси. Светлым показаны пустоты.')
    for j,key in enumerate(['86','120',next(k for k,t in templates.items() if t['shape']['oneBand'] and len(t['source'])>1)]):
        td=templates[key]
        old=next(t for t in b.OBS['donors'] if str(t['id'])==key)
        a=b.marked_body('fixture',0,old,(0,0),0)
        from shapely.affinity import rotate,translate
        ps=[translate(p.polygon,-a.geometry.centroid.x,-a.geometry.centroid.y) for p in a.pieces]
        qs=[rotate(sh.box(*p),-td['angle'],origin=(0,0),use_radians=True) for p in td['boxes']]
        limit=np.max(np.abs(sh.get_coordinates(ps+qs))*[.75,1])*1.1
        bounds=[-limit*4/3,-limit,limit*4/3,limit]
        for i,(polys,name) in enumerate([(ps,'Сечения'),(qs,'Исходные клетки')]):
            ax=panel(i,j,f'{name}   /   образец {key}')
            draw(ax,polys,[colors[old['code']]]*len(polys),bounds)
        text(.04+.312*j,.073,f"{len(qs)} клеток    •    отверстий {td['shape']['holes']}    •    площадь {old['area']:.2f} L²",11)
    done()

def transects():
    page(2,'Достаточно ли материала одной краевой клетки',
         '573 полных разреза CRUST1.0. Каждая точка соответствует направлению от одного ядра к A1 через измеренную окраину.')
    obs=read('transects')
    pts=[]
    for r in obs['paths']:
        if not r['zone']:
            continue
        take=[r['start'],*r['zone']]
        a=np.cos(np.deg2rad(89.5-np.array(take)//360))
        p=np.array([obs['cells'][str(k)][1:] for k in take])
        req=a[1:]@p[1:]
        pts.append([r['lengthKm'],p[0,6]*a[0]/req[6],p[0,4]*a[0]/req[4] if req[4] else np.nan,
                    p[0,6]/p[0,5],req[6]/req[5]])
    x=np.array(pts)
    for i,title in enumerate(['Кристаллическая часть','Осадки']):
        f=.073+i*.46
        text(f,.75,title,15,teal,'bold')
        ax=fig.add_axes([f,.325,.392,.385],facecolor='white')
        ax.scatter(x[:,0],x[:,1+i],c=np.where(x[:,1+i]<1,rust,teal),alpha=.55,s=13,edgecolors='none')
        ax.axhline(1,lw=1,color=ink,ls='--')
        ax.set(xlabel='Протяжённость перехода, км',ylabel='Доступная масса / масса перехода')
        ax.set_yscale('symlog',linthresh=.1)
        ax.set_yticks([0,.1,1,10],['0','0,1','1','10'])
        ax.set_ylim(-.009,max(11,np.nanmax(x[:,i+1])*1.15))
        text(f,.22,['376 из 573 разрезов','538 из 570 разрезов с осадками'][i],15,rust,'bold')
        text(f,.18,'Запас ниже измеренной массы перехода.',11)
    text(.073,.104,'Даже если передать весь запас донора, точкам ниже пунктирной линии потребуется дополнительный источник.',12,ink,'bold')
    text(.073,.069,'Соседние разрезы могут использовать одни и те же клетки. Это проверка бюджета, без датировки и реконструкции прошлого.',11)
    done()

def bar(j,cmap,norm,ticks,labels):
    x=.04+.312*j
    ax=fig.add_axes([x,.082,.294,.012])
    ax.imshow(np.linspace(0,1,512)[None,:],aspect='auto',cmap=cmap)
    ax.set_axis_off()
    for k,v in zip(ticks,labels):
        text(x+.294*float(norm(k)),.059,v,9,ha='center')

def world(n,r,zoom=False):
    key=r['key']
    src,base=b.make_sources(key)
    old=b.owned(src,base)
    shape,core,cells,claims=m.assemble(src,base,templates)
    parts,paths,_=m.allocate(shape,core,cells,claims)
    assert b.fingerprint(parts)==r['hash']
    areas=np.array([a['poly'].area for a in paths])
    w,h=56*S/2,42*S/2
    bounds=(-w,-h,w,h)
    if zoom:
        x,y=paths[areas.argmax()]['poly'].centroid.coords[0]
        x=np.clip(x,-w+8*S,w-8*S)
        y=np.clip(y,-h+6*S,h-6*S)
        bounds=(x-8*S,y-6*S,x+8*S,y+6*S)
    fields=json.loads((folder/(str(r['seed'])+'.json')).read_text())
    def t(k):
        return np.array(fields['approved_'+k])[:,0].reshape(42,56)
    a=t('core')
    assert abs(a.mean()-r['grids']['approved']['states']['core']['meanT'])<1e-10
    page(n,('Деталь перехода' if zoom else 'Вход '+str(r['seed']))+'    /    участков воздействия в полном окне — '+str(len(paths)),
         ('Вход '+str(r['seed'])+'. Увеличение у крупнейшего выхода. ' if zoom else 'Единый охват 56 × 42 макроклетки. ')+
         'Бирюзовый контур обозначает выход, тёмный — донор. Обе разности отсчитаны от ядра.')
    for j,(layer,title) in enumerate([(old,'06-A2-E    /    сечения'),(core,'06-A2-F    /    ядра и переходы')]):
        ax=panel(0,j,title)
        active=[p for p in layer if not p.source.endswith('/A1')]
        draw(ax,[p.polygon for p in active],[colors[b.CODES[p.profiles[0][0]]] for p in active],bounds)
        if j==1:
            for z in paths:
                ax.fill(*z['poly'].exterior.xy,color='#36d8bc',ec=teal,lw=.6)
                ax.plot(*cells[z['source'],z['cell']].exterior.xy,color=ink,lw=.7)
    hn=Normalize(0,60)
    dn=SymLogNorm(.1,vmin=-40,vmax=40)
    for i,j,z,title in [(0,2,a,'Ядра    /    мощность, км'),(1,0,t('stretch')-a,'Растяжение    /    Δ мощности, км'),
                        (1,1,t('sediment')-a,'Перенос осадков    /    Δ мощности, км'),(1,2,t('joint'),'Оба процесса    /    мощность, км')]:
        ax=panel(i,j,title)
        ax.imshow(z,extent=(-w,w,-h,h),interpolation='nearest',cmap=height if j==2 else delta,norm=hn if j==2 else dn)
        ax.set(xlim=(bounds[0],bounds[2]),ylim=(bounds[1],bounds[3]))
        if i and j<2 and zoom:
            for z in paths:
                ax.plot(*z['poly'].exterior.xy,color=teal,lw=.75)
    for j,(k,c) in enumerate(colors.items()):
        text(.041+.044*j,.453,'■',12,c,'bold')
        text(.052+.044*j,.453,k,9,ink)
    text(.352,.453,'Основание до вмешательств',9,gray)
    text(.664,.453,'Линейная шкала мощности, симметричная логарифмическая для Δ',9,gray)
    for j in [0,1]:
        bar(j,delta,dn,[-40,-1,-.1,0,.1,1,40],['−40','−1','−0,1','0','0,1','1','40'])
    bar(2,height,hn,[0,15,30,45,60],['0','15','30','45','60'])
    done()


with PdfPages(folder/'atlas.pdf',metadata={'Title':'Paths · Составные геологические тела','CreationDate':None}) as pdf:
    shapes()
    transects()
    for n,r in enumerate(run['rows'],3):
        world(n,r)
    world(9,run['rows'][-1],True)
