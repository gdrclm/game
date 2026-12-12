"""Reproducible maps of the source and cell projections. Inputs are never shorelines."""
from pathlib import Path
import sys
import json
import numpy as np
from matplotlib import pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import LinearSegmentedColormap, Normalize, ListedColormap
from matplotlib.patches import Rectangle
from matplotlib.collections import PatchCollection
from shapely.plotting import patch_from_polygon
import shapely as sh
import bodies as b
from check import GRIDS

root=b.ROOT
run=json.loads((root/'results.json').read_text())
inputs=json.loads((Path(sys.argv[1])/'forward.json').read_text())
paper,ink,muted,teal,rust='#fbf9f4','#152e43','#536775','#006d68','#b14425'
plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'axes.edgecolor':'#c3cdd0',
                     'font.size':10,'text.color':ink,'axes.labelcolor':ink,'xtick.color':ink,'ytick.color':ink})
colors={'A1':'#cbd9df','D-':'#cf6c49','G1':'#604b84','G2':'#a7799f','H1':'#2e8275','I1':'#d7ad4c'}
temp=LinearSegmentedColormap.from_list('thickness',[(0,'#1b3858'),(.1,'#328595'),(.27,'#c7e4c4'),
                                                     (.47,'#f3d992'),(.65,'#d56b38'),(1,'#6d1740')])
dense=LinearSegmentedColormap.from_list('rho',['#462556','#b6648b','#f4e2ac','#4d9882','#004a46'])
def text(x,y,s,size=11,color=ink,weight='normal',**kw):
    fig.text(x,y,s,size=size,color=color,weight=weight,**kw)

def page(n,title,sub):
    global fig
    fig=plt.figure(figsize=(15,10.8),facecolor=paper)
    text(.042,.949,'PATHS     /     06-A2-E       •       ГЕОЛОГИЧЕСКИЕ ТЕЛА',11,teal,'bold')
    text(.958,.949,f'{n:02d}    /    08',11,teal,'bold',ha='right')
    text(.042,.885,title,23,ink,'bold')
    text(.042,.842,sub,12,muted)
    text(.042,.026,'ИССЛЕДОВАНИЕ      /      inherited-bodies-lab-v1      •      12.12.2026',10,teal,'bold')
    text(.958,.026,'Изолированный стенд    /    без генерации миров',10,teal,'bold',ha='right')

def save():
    pdf.savefig(fig)
    plt.close(fig)

def intro():
    page(1,'Как далеко прослеживается сходство свойств коры',
         'Измерены 64 800 профилей CRUST1.0. Для пар на одной параллели шаг по долготе зависит от широты.')
    for j,key in enumerate(['T','rho']):
        x=.07+j*.467
        text(x,.752,['Мощность коры','Средняя плотность столба'][j],15,teal,'bold')
        ax=fig.add_axes([x,.351,.405,.36],facecolor=paper)
        for k,axis in enumerate(['NS','EW']):
            curve=b.OBS['directions'][axis]['curve']
            for field,ls in [(key,'-'),('within'+key.capitalize(),'--')]:
                ax.plot([v['km'] for v in curve],[v[field] for v in curve],ls,c=[teal,rust][k],lw=2.2)
        ax.axhline(np.exp(-1),c=muted,ls=':',lw=1.5)
        ax.set(xlim=(0,6000),ylim=(-.25,1.05),xlabel='Расстояние между центрами, км')
        ax.spines[['top','right']].set_visible(False)
        ax.set_yticks([-.2,0,.2,np.exp(-1),.6,.8,1],['−0,2','0','0,2','1/e','0,6','0,8','1'])
    text(.07,.244,'Север — юг',12,teal,'bold')
    text(.235,.244,'Запад — восток',12,rust,'bold')
    text(.46,.244,'Сплошная линия показывает корреляцию между всеми парами.',11)
    text(.46,.202,'Штрихи показывают отклонения от среднего внутри одного типа.',11)
    text(.07,.121,'1 607 областей',15,ink,'bold')
    text(.07,.083,'661 ограничена одной клеткой.',11)
    text(.38,.121,'146 образцов',15,ink,'bold')
    text(.38,.083,'Пять типов включений и фон A1.',11)
    text(.69,.121,'1 L ≈ 111,195 км',15,ink,'bold')
    text(.69,.083,'Шаг наблюдений вдоль меридиана.',11)
    save()

xs=[.042,.355,.668]
def panel(i,j,label):
    y=[.475,.122][i]
    text(xs[j],y+.322,label,12,teal,'bold')
    ax=fig.add_axes([xs[j],y,.29,.29*15/10.8*.75])
    ax.set_xticks([])
    ax.set_yticks([])
    return ax

def draw(ax,parts,half,style):
    rect=sh.box(-half,-half*.75,half,half*.75)
    patches,faces=[],[]
    for p in parts:
        if not p.polygon.intersects(rect):
            continue
        for g in sh.get_parts(p.polygon.intersection(rect)):
            if not g.area: continue
            patches.append(patch_from_polygon(g))
            if style=='material':
                faces.append(colors[b.CODES[p.profiles[0][0]]])
            else:
                t=sum(b.T[i]*w for i,w in p.profiles)
                faces.append(temp((t-5)/65))
    ax.add_collection(PatchCollection(patches,facecolors=faces,edgecolors='face',linewidths=.22))
    ax.set(xlim=(-half,half),ylim=(-half*.75,half*.75))

def frame(ax):
    for c,lw in [('white',2.4),(ink,.9)]:
        ax.add_patch(Rectangle((-8,-6),16,12,fc='none',ec=c,lw=lw))

def raster(ax,a,w,cmap=temp,lo=5,hi=70):
    h=a.size//w
    ax.imshow(a.reshape(h,w),interpolation='nearest',extent=(-w/2,w/2,-h/2,h/2),cmap=cmap,vmin=lo,vmax=hi)

def window(n,r,row):
    page(n,'Вход '+str(r['seed'])+'    /    от источника к ячейке',
         'Вверху поле 64 × 48 L. Рамка выделяет центральные 16 × 12 L. Внизу один и тот же охват и единая шкала мощности.')
    src,base=b.make_sources(r['key'])
    pieces=b.owned(src,base)
    assert b.fingerprint(pieces)==r['sourceHash']
    wide,small=[b.project(pieces,*GRIDS[k]) for k in ('wide','matched')]
    for g,name in [(wide,'wide'),(small,'matched')]:
        assert b.digest(g['witnesses'])==r['grids'][name]['hash']
    axes=[panel(0,j,name) for j,name in enumerate(['Тип исходного материала','Проекция мощности, км','Проекция плотности, г/см³'])]
    draw(axes[0],pieces,32,'material')
    raster(axes[1],wide['T'],64)
    raster(axes[2],wide['rho'],64,dense,2.63,2.94)
    for ax in axes: frame(ax)
    old=panel(1,0,'06-A2-D    /    последовательный рост')
    raster(old,b.T[row['grid']['profiles']],16)
    draw(panel(1,1,'06-A2-E    /    до проекции'),pieces,8,'thickness')
    raster(panel(1,2,'06-A2-E    /    проекция 16 × 12'),small['T'],16)
    for i,(code,c) in enumerate(colors.items()):
        x=.042+i*.049
        fig.add_artist(Rectangle((x,.078),.012,.015,transform=fig.transFigure,fc=c))
        text(x+.015,.078,code,9,ink,'bold')
    for x,cmap,labels in [(xs[1],temp,['5','Мощность, км','70']),(xs[2],dense,['2,63','Плотность, г/см³','2,94'])]:
        ax=fig.add_axes([x,.082,.29,.012])
        ax.imshow(np.linspace(0,1,256)[None,:],aspect='auto',cmap=cmap)
        ax.set_axis_off()
        for j,s in enumerate(labels):
            text(x+.145*j,.060,s,9,ink,'bold',ha=['left','center','right'][j])
    save()

def detail():
    page(8,'Что теряется при выборе одного владельца',
         'Вход 1168653571. Цвет показывает долю площади конкретного источника. Граница на последней панели соответствует 50%.')
    r=run['rows'][1]
    src,base=b.make_sources(r['key'])
    pieces=b.owned(src,base)
    cm=LinearSegmentedColormap.from_list('share',['#eef1eb','#f0c767','#a63729'])
    for i,(key,x0,y0) in enumerate([('44',2,6),('48',-30,-17)]):
        for j,step in enumerate([1,.5,.25]):
            ax=panel(i,j,f'Тело {key}    /    шаг {str(step).replace(".",",")} L')
            area=sh.union_all([p.polygon for p in pieces if p.source.endswith('/'+key)])
            assert area.geom_type=='Polygon'
            y,x=np.indices((int(6/step),int(8/step)))
            x,y=x0+x*step,y0-y*step
            a=sh.area(sh.intersection(sh.box(x,y-step,x+step,y),area))/step**2
            assert np.isclose(a.sum()*step**2,area.area)
            ax.imshow(a,cmap=cm,extent=(x0,x0+8,y0-6,y0),interpolation='nearest',vmin=0,vmax=1)
            ax.plot(*area.exterior.xy,lw=1.3,color=ink)
            if j==2:
                for q in sh.get_parts(sh.union_all(sh.box(x,y-step,x+step,y)[a>.5])):
                    ax.plot(*q.exterior.xy,c='white',lw=1.4)
            ax.set(xlim=(x0,x0+8),ylim=(y0-6,y0))
    text(.042,.074,'Тёмный контур — граница источника. Белый — край клеток с долей больше половины.',11)
    a=fig.add_axes([.76,.076,.155,.014])
    a.imshow(np.linspace(0,1,256)[None,:],aspect='auto',cmap=cm)
    a.set_axis_off()
    text(.73,.076,'0%',10)
    text(.92,.076,'100%',10)
    save()

with PdfPages(root/'atlas.pdf',metadata={'Title':'Paths · Источники и проекция 06-A2-E','CreationDate':None}) as pdf:
    intro()
    for i,(r,row) in enumerate(zip(run['rows'],inputs,strict=True)):
        assert r['seed']==row['seed']
        window(i+2,r,row)
    detail()
