"""Common scales and aligned panels. Compare ownership before any geographic test."""
import json
import sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import to_rgb,SymLogNorm
import numpy as np
from source import b,S,F,catalog,initial,project
import model

D=Path(sys.argv[2])
db=catalog(Path(sys.argv[1]))
read=lambda name:json.loads((D/(str(name)+'.json')).read_text())
templates=model.read(F)[0]
former=json.loads((F/'results.json').read_text())['rows']
matched=read('results')['rows']
native=read('native/current')
checks=read('native/support')
colors=np.array([to_rgb(x) for x in ('#ce713e','#f7d566','#153852')])
ink='#132c42'
plt.rcParams.update({'font.family':'DejaVu Sans','text.color':ink,'axes.titlecolor':ink,
                     'pdf.fonttype':42,'axes.titleweight':'bold','xtick.color':ink})
def page(title,sub,n,r,c,size):
    fig,axes=plt.subplots(r,c,figsize=size)
    fig.subplots_adjust(left=.04,right=.96,bottom=.15 if c==5 else .108,top=.833 if c==5 else .852,wspace=.12,hspace=.33)
    fig.text(.04,.956,'PATHS    /    06-A2-G      •      ЛАБОРАТОРИЯ ГЕОЛОГИЧЕСКИХ ИСТОЧНИКОВ',color='#136754',weight='bold',size=10)
    fig.text(.96,.956,f'{n:02}    /    08',ha='right',size=10)
    fig.text(.04,.908,title,weight='bold',size=22)
    fig.text(.04,.878,sub,size=11)
    for a in axes.flat:
        a.axis('off')
    return fig,axes
def finish(fig,line):
    fig.text(.04,.035,line,size=10)
    pdf.savefig(fig,dpi=130)
    plt.close(fig)
def count(g):
    bg=next(i for i,k in enumerate(g['keys']) if k.endswith('/A1'))
    fg=(g['origin']!=bg).reshape(42,56)
    return sum(int(np.count_nonzero(np.diff(fg,axis=a))) for a in [0,1])
stats=[]
images=[]
for hist,row in zip(former,matched,strict=True):
    assert hist['seed']==row['seed']
    src,base=b.make_sources(row['key'])
    maps=[]
    for mode,layer in [('previous',b.owned(src,base)),('core',model.assemble(src,base,templates)[1])]:
        g=b.project(layer,56,42,S)
        ref=hist['grids']['approved']['states'][mode]
        assert abs(g['T'].mean()-ref['meanT'])<1e-10 and count(g)==ref['interfaces']
        maps.append(g['T'].reshape(42,56))
    item=dict(seed=row['seed'])
    for mode in ('cores','approved'):
        p,r,info=initial(row['key'],db,transitions=mode=='approved')
        g,ls,x,f,err=project(p,r,db,(56,42,S))
        assert b.digest(ls.tolist())==row['states'][mode]['layerHash']
        item[mode]=count(g)
        maps.append(x[:,0].reshape(42,56))
    maps.append((f@colors).reshape(42,56,3).clip(0,1))
    images.append(maps)
    stats.append(item)
(D/'interfaces.json').write_text(json.dumps(stats,indent=1)+'\n')
print('interfaces',sum(z['cores'] for z in stats),sum(z['approved'] for z in stats))
with PdfPages(D/'atlas.pdf',metadata={'CreationDate':None,'ModDate':None,'Title':'Paths • 06-A2-G'}) as pdf:
    for n in range(2):
        fig,axes=page('Одни и те же источники на сетке 56 × 42',
          'Первые четыре столбца показывают мощность коры. Справа указаны доли площади в ячейке. Все ряды сохраняют шаг и окно.',n+1,3,5,(16,10))
        for i,axs in enumerate(axes):
            k=i+3*n
            for j,(a,x) in enumerate(zip(axs,images[k])):
                if i==0:
                    a.set_title(['E  •  исходный опыт','F  •  ядра','G  •  без переходов','G  •  с переходами','G  •  происхождение'][j],size=12)
                if j==0:
                    a.text(-.06,.5,str(stats[k]['seed']),rotation=90,ha='center',va='center',transform=a.transAxes,weight='bold')
                if j<4:
                    im=a.imshow(x,cmap='magma',vmin=0,vmax=55,interpolation='nearest')
                else:
                    a.imshow(x,interpolation='nearest')
        cb=fig.colorbar(im,cax=fig.add_axes([.05,.094,.36,.013]),orientation='horizontal',extend='max')
        for i,t in enumerate(['Ядро','Переход','Фон A1']):
            fig.text(.56+.135*i,.087,'■',color=colors[i],size=22)
            fig.text(.585+.135*i,.09,t,size=11)
        finish(fig,'Мощность в км аналога. E и F используют групповые профили. Обе карты G используют локальные столбы. Цвет фона не означает воду.')
    norm=SymLogNorm(.001,vmin=-.22,vmax=.22)
    for n,(row,s) in enumerate(zip(native,checks,strict=True)):
        seed=row['seed']
        data=read(f'native/{seed}-input')
        m={k:np.array(v).reshape(128,256) for k,v in read(f'native/{seed}-current').items()}
        h=s['level']
        assert s['seed']==seed and int((m['free']>h).sum())==s['landCells']
        fig,axes=page(f'Вход {seed}    /    Материал, деформация и выбор очага',
           '256 × 128  •  Отдельная реализация при том же шаге. Базовая ветвь использует исходные классы плит и новый локальный отклик.',3+n,3,3,(16,11))
        mix=(np.asarray(data['fractions'])@colors).reshape(128,256,3).clip(0,1)
        fields=[
            ('Ядро  /  переход  /  фон',mix,None,None),
            ('Опора от плит',m['oldQ'],'viridis',(0,1)),
            ('Опора от тел',m['q'],'viridis',(0,1)),
            ('Равновесие B',m['B'],'magma',(-.02,.24)),
            ('Отклик контактов',m['current'],'RdBu_r',(-.33,.33)),
            ('До абразии • выше уровня',m['free']>h,'cividis',(0,1)),
            ('Вулканическое смещение',m['rise'],'inferno',(0,.21)),
            ('Разность • площадь − точка',m['change'],'RdBu_r',norm),
            ('Разность • очаг − точка',m['localChange'],'RdBu_r',norm)]
        for i,(a,(title,z,palette,lim)) in enumerate(zip(axes.flat,fields)):
            a.set_title(title,size=12,pad=6)
            kwargs={'norm':norm} if lim is norm else (dict(vmin=lim[0],vmax=lim[1]) if lim else {})
            im=a.imshow(z,cmap=palette,interpolation='nearest',**kwargs)
            if i in (0,5):
                legend=[('Ядро',colors[0]),('Переход',colors[1]),('A1',colors[2])] if i==0 else [('Вода',im.cmap(0.)),('Суша',im.cmap(1.))]
                for j,(label,c) in enumerate(legend):
                    a.text(.08+.32*j,-.096,'■',color=c,transform=a.transAxes,size=13)
                    a.text(.13+.32*j,-.09,label,transform=a.transAxes,size=9)
                continue
            ticks=[-.2,-.01,-.001,0,.001,.01,.2] if lim is norm else [lim[0],sum(lim)/2,lim[1]]
            cb=fig.colorbar(im,cax=a.inset_axes([.04,-.055,.92,.032]),orientation='horizontal',ticks=ticks)
            cb.set_ticklabels([f'{v:g}' for v in ticks])
            cb.ax.tick_params(labelsize=8,length=2)
        ids='   /   '.join(x['hotspot'][-2:] if x['hotspot'] else '∅' for x in row['branches'])
        fig.text(.04,.061,f'Плита источника по четырём правилам (исходное, точка, площадь, очаг)     {ids}          •          Несогласие по опоре при любом весе перехода     {s["stableConflict"]} клеток',size=10,weight='bold')
        finish(fig,'Опора безразмерна. Высоты и разности в V. Две разности полных смещений используют симметричную логарифмическую шкалу с линейным центром ±0,001 V.')
