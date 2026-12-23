"""Fixed-scale views of pinned physical fields. Plotting is downstream of all proofs."""
import sys
import datetime as dt
from pathlib import Path
from functools import lru_cache

from settings import HERE, ROOTS, HOLDOUT
import numpy as np
from scipy.spatial import cKDTree
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import LinearSegmentedColormap, Normalize, SymLogNorm, ListedColormap, BoundaryNorm
from matplotlib.cm import ScalarMappable
from matplotlib.lines import Line2D

from proof4 import read, Planet, fingerprint
from pin import KM

INK='#132d38'
SEA='#11606b'
JADE='#037464'
RED='#b74229'
TEXT='#405968'
PAPER='#fafaf7'
GOLD='#ffe77e'
plt.rcParams.update({'text.color':INK,'font.family':'DejaVu Sans','axes.labelcolor':TEXT,
                     'axes.edgecolor':'#c3d1d1','xtick.color':TEXT,'ytick.color':TEXT,
                     'axes.titleweight':'bold','font.size':10,'pdf.fonttype':42,
                     'axes.facecolor':PAPER,'xtick.labelsize':9,'ytick.labelsize':9})
TERRAIN=LinearSegmentedColormap.from_list('sea-level',[(0,'#0e2842'),(.24,'#1b5776'),
    (.4,'#5295a7'),(.49999,'#8dc9c6'),(.5,'#c6cf8e'),(.61,'#94ad6e'),
    (.74,'#b69762'),(.88,'#805146'),(1,'#fff9e8')],512)
RAIN=LinearSegmentedColormap.from_list('rain',['#8c522c','#deab66','#f1e7b5','#accd97',
    '#45967e','#0f6c7d','#255690','#402a66'])
NETWORK=ListedColormap(['#d0e5e6','#eae5d4','#80aa91','#145467'])
GRID='#567780'
fmt=lambda n:f'{n:,}'.replace(',',' ')
def figure(index,title,sub,section,foot):
    f=plt.figure(figsize=(14,10),facecolor=PAPER)
    f.text(.044,.956,'PATHS     /     WORLDGEN                                         '+section.upper(),
           color=JADE,fontsize=11,fontweight='bold')
    f.text(.957,.956,f'ATLAS  04     •     {index:02d}',size=11,ha='right',weight='bold',color=JADE)
    f.text(.044,.899,title,fontsize=22,weight='bold')
    f.text(.045,.859,sub,fontsize=12,color=TEXT)
    f.add_artist(Line2D([.044,.956],[.836,.836],lw=.9,c='#97b4b1',transform=f.transFigure))
    f.add_artist(Line2D([.044,.956],[.083,.083],lw=.7,c='#97b4b1',transform=f.transFigure))
    f.text(.044,.049,foot,fontsize=10,color=TEXT)
    return f


def panel(f,k,title):
    ax=f.add_axes([.044+.469*(k%2),.492-.339*(k//2),.444,.291])
    ax.set_title(title,fontsize=12,loc='left',pad=8)
    return ax


def scale(f,cmap,norm,ticks,txt,labels=None,left=.247,width=.50,bottom=.111):
    ax=f.add_axes([left,bottom,width,.012])
    bar=f.colorbar(ScalarMappable(norm=norm,cmap=cmap),cax=ax,orientation='horizontal',ticks=ticks)
    if labels is not None:
        bar.ax.set_xticklabels(labels)
    bar.ax.tick_params(length=2,pad=2)
    f.text(left+width+.013,bottom+.001,txt,size=10,color=TEXT)


def save(book,f):
    book.savefig(f,dpi=130)
    plt.close(f)


def number(n):
    return f'{n:.1f}'.replace('.',',')


class Maps:
    def __init__(self,x,y):
        self.x=x/'joint'
        self.y=y
        self.e=HERE/'evidence'
        self.p=p=Planet()
        self.lon=np.degrees(np.arctan2(p.xyz[:,1],p.xyz[:,0]))
        self.lat=np.degrees(p.lat)
        # One view only. For each pixel take the nearest physical centre in 3D.
        lat,lon=np.radians(np.mgrid[89.75:-90.0:-.5,-179.75:180:.5])
        xyz=np.stack([np.cos(lat)*np.cos(lon),np.cos(lat)*np.sin(lon),np.sin(lat)],-1)
        self.pix=cKDTree(p.xyz).query(xyz)[1]
        assert len(np.unique(self.pix))==len(p.xyz)
        self.roots=ROOTS+HOLDOUT
        self.cert={r['seed']:r for r in read(self.e/'verified.json')}
        self.stats={r['seed']:r for r in read(self.e/'extent.json')['worlds']}
        self.water={r['seed']:r for k in ('physical','holdout/h4-final') for r in read(self.e/(k+'.json'))}
        for s in self.roots:
            m=read(y/'joint'/f'{s}.json')
            assert self.cert[s]['identity']==self.stats[s]['identity']==self.water[s]['identity']==fingerprint(m)
            assert not self.cert[s]['strict'] and m['mesh']==p.hash

    @lru_cache(maxsize=3)
    def data(self,s,key):
        f={'reference':self.x/f'{s}.npz','addresses':self.y/'assay'/f'{s}-addresses.npz'}.get(
                          key,self.y/'joint'/f'{s}-{key}.npz')
        fields={'reference':('rain','snowfall','z'),'terrain':('z','uplift','igneous','abrasion'),
                'observations':('precip','snow','melt'),'addresses':('allDays','seasonal')}
        with np.load(f,allow_pickle=False) as src:
            return {k:src[k] for k in fields[key]}

    def raster(self,ax,a,cmap,norm):
        a=np.asarray(a).ravel()
        assert a.size==len(self.p.xyz)
        ax.imshow(a[self.pix],extent=(-180,180,-90,90),cmap=cmap,norm=norm,interpolation='nearest',
                  origin='upper',aspect='auto',rasterized=True)
        ax.set(xticks=[],yticks=[],xlim=(-180,180),ylim=(-90,90))
        for x in [-120,-60,0,60,120]:
            ax.axvline(x,color=GRID,lw=.3,alpha=.27)
        for t in [-60,-30,0,30,60]:
            ax.axhline(t,color=GRID,lw=.45 if t==0 else .3,alpha=.4 if t==0 else .23)

    def series(self,book,i,roots,climate=False,old=False):
        if old:
            title='Дождь и снег до и после изменения обмена' if climate else 'Высота дна и суши относительно воды'
            sub='Среднее за третий год и доля почти сухих центров на воде в пределах 15° от экватора. Шкала логарифмическая выше 1 кг/м².' if climate else 'Равнопромежуточная развёртка. Отметка отсчитывается от уровня моря каждого опыта, вертикальная шкала общая.'
            foot='Для карты берётся ближайший физический центр на сфере. Измерения выполнены по исходным ячейкам равной площади.'
            pairs=[(s,old_case) for s in roots for old_case in [True,False]]
        else:
            title='Отложенные миры   /   '+('распределение осадков' if climate else 'формы суши и дна')
            sub='Тот же водный баланс. Годовые осадки и доля почти сухих центров на воде между 15° ю. ш. и 15° с. ш.' if climate else 'Все четыре исходных входа сохранены. У последнего мира только один материк с подтверждённой опорой.'
            foot='Отложенные входы определены до запуска. Ни один мир не заменён. Диагностическая карта не подтверждает строгий допуск.'
            pairs=[(s,False) for s in roots]
        f=figure(i,title,sub,'Сравнение поверхностей' if old else 'Независимая выборка',foot)
        cmap,norm=(RAIN,SymLogNorm(linthresh=1,vmin=0,vmax=30000)) if climate else (TERRAIN,Normalize(-6,6))
        for k,(s,prev) in enumerate(pairs):
            row=self.water[s]
            data=self.data(s,'reference' if prev else ('observations' if climate else 'terrain'))
            name=f'{s}   /   '+('Atlas-3' if prev else 'Atlas-4')
            if climate:
                arr=(data['rain']+data['snowfall']).sum(0) if prev else data['precip'][8:].sum(0)
                dry=row['previous']['dryFraction'] if prev else row['almostDry']
                name+=f'    ·    {number(arr.mean())} кг/м²    ·    {number(100*dry)} %'
            else:
                arr=data['z']*KM
                name+=f'    ·    {fmt(int((arr>0).sum()))} ячеек суши'
            self.raster(panel(f,k,name),arr,cmap,norm)
        if climate:
            scale(f,cmap,norm,[0,1,10,100,1000,10000,30000],'кг/м² за год',['0','1','10','100','1 000','10 000','30 000'])
        else:
            scale(f,cmap,norm,[-6,-4,-2,0,2,4,6],'км от уровня моря')
        save(book,f)

    def index(self,book):
        f=figure(1,'Восемь миров и границы передачи в Phase 2',
            'Все входы прошли физический повтор. Строгий оркестратор отклонил восемь частичных пакетов.',
            'Результаты','Источники    /    evidence/extent.json     •     evidence/verified.json     •     evidence/owners/contracts-final.json')
        for x,n,key in [(.05,'3 636 613','проверенных адресов'),(.29,'24 228','климатических областей'),
                        (.525,'19 241','водосбор'),(.765,'0 / 8','строгих входов Phase 2')]:
            f.text(x,.76,n,fontsize=23,weight='bold',color=JADE if x<.75 else RED)
            f.text(x,.726,key,fontsize=11,color=TEXT)
        cols=[.05,.212,.353,.472,.568,.702,.815,.944]
        headers=['Исходный seed','Материки','Горы','Острова','Проходы','Оценка¹','Климат','Водосборы']
        for k,(x,h) in enumerate(zip(cols,headers)):
            f.text(x,.653,h,size=10,color=TEXT,weight='bold',ha='left' if k==0 else 'right')
        for j,s in enumerate(self.roots):
            z,a=self.stats[s],self.cert[s]
            y=.613-.045*j-(.023 if j>3 else 0)
            if j in (0,4):
                f.add_artist(Line2D([.045,.95],[y+.028]*2,lw=.6,c='#85a7a5',transform=f.transFigure))
            row=[str(s),str(z['supported']),str(z['ranges']),fmt(z['islands']['total']),
                  str(z['chokesInLengthAssay']),f"{z['provisionalScore']:.4f}".replace('.',','),
                  fmt(a['signals']),fmt(a['discharge'])]
            for k,(col,v) in enumerate(zip(cols,row)):
                clr=RED if k==1 and z['supported']<2 else JADE if k==0 else INK
                f.text(col,y,v,fontsize=12,weight='bold' if not k else 'normal',ha='left' if k==0 else 'right',color=clr)
        for k,txt in enumerate(['Первые четыре входа закреплены исторически. Следующие четыре объявлены до испытаний и сохранены без подбора.',
                 'Материки имеют связную опору. Горы показаны по числу систем. Острова включают малые транзитные тела.',
                 '¹ Условная сеть по длине пути. Порог 0,30 сохранён. Полная цена пути и строгая пригодность не установлены.']):
            f.text(.05,.202-.036*k,txt,color=TEXT,fontsize=11)
        save(book,f)

    def forces(self,book):
        s=2027808484
        f=figure(4,'Где геологический процесс изменил поверхность',
            '2027808484    /    Эффекты на одних и тех же адресах. У каждого поля своя единица. Масштаб абразии указан в миллиметрах.',
            'Геология','Величины в независимых опытах нельзя суммировать. Изменение глубины воды входит в разность конечных уровней.')
        a=self.data(s,'terrain')
        prev=self.data(s,'reference')
        arrays=[a['uplift']*KM*1000,a['igneous']*KM*1000,a['abrasion']*KM*1e6,(a['z']-prev['z'])*KM*1000]
        specs=[('Поднятие и опускание','м',2000),('Магматическая составляющая','м',250),
               ('Береговой перенос','мм',.08),('Итоговая отметка Atlas-4 минус Atlas-3','м',max(1,np.ceil(abs(arrays[3]).max())))]
        for k,(arr,(label,u,limit)) in enumerate(zip(arrays,specs)):
            cm=plt.get_cmap('RdBu_r' if k!=1 else 'YlOrBr')
            norm=Normalize(0 if k==1 else -limit,limit)
            ax=panel(f,k,label+'   ·   '+u)
            ax.set_position([.044+.469*(k%2),.532-.362*(k//2),.444,.252])
            self.raster(ax,arr,cm,norm)
            bar=f.add_axes([.102+.469*(k%2),.511-.362*(k//2),.32,.009])
            f.colorbar(ScalarMappable(norm=norm,cmap=cm),cax=bar,orientation='horizontal',
                        ticks=np.linspace(norm.vmin,norm.vmax,5))
            bar.tick_params(length=2,pad=2)
        save(book,f)

    def descent(self,book):
        f=figure(5,'Разрыв суши и общее подводное основание',
            'Слева и справа показаны локальные адреса сетки. Белым отмечены острова, красным — изменившиеся ячейки или седловина.',
            'Критерии родства','Механизмы A и B проверяются раздельно. Близость островов, общий номер предка и видимое сходство недостаточны.')
        a=read(self.e/'1168653571-identity.json')
        b=read(self.e/'holdout/2652135416-identity.json')
        r=next(i for i in a['A'] if i['root']==20995 and i['ancestor']==14904)
        t=next(i for i in b['B'] if i['localMerger'] and i['root']==20930)
        for k,(s,item,key,title) in enumerate([(1168653571,r,'lost','A    /    1168653571    ·    предок 20995'),
                                               (2652135416,t,'gate','B    /    2652135416    ·    предок 20930')]):
            ax=panel(f,k,title)
            x=self.data(s,'terrain')
            ys,xs=np.divmod(item['anchors']+item[key],256)
            xx,yy=round(xs.mean()),round(ys.mean())
            ax.imshow((x['z']*KM).reshape(128,256),cmap=TERRAIN,vmin=-5,vmax=5,origin='upper',interpolation='nearest')
            ax.set(xlim=(xx-9.5,xx+9.5),ylim=(yy+5.5,yy-5.5))
            ax.set_xticks([]);ax.set_yticks([])
            ax.set_aspect('auto')
            if k:
                path=np.array(item['path'])
                ax.plot(path%256,path//256,lw=2,c=GOLD)
            ax.scatter(xs[:2],ys[:2],s=67,c='#fff',ec=INK,lw=1.5,zorder=3)
            ax.scatter(xs[2:],ys[2:],s=44,c=RED,ec='white',marker='D',zorder=4)
            for ad in item['anchors']:
                ax.text(ad%256,ad//256+(.95 if k==0 and ad==max(item['anchors']) else -.8),
                        str(ad),size=9,ha='center',color=INK,weight='bold',
                        bbox=dict(boxstyle='round,pad=.2',fc='white',ec='none',alpha=.9))
        ax=f.add_axes([.085,.237,.366,.185])
        xx=np.arange(len(r['lost']))
        for i,(name,field,col) in enumerate([('Покой','quietKm',JADE),('Движение','movedKm',RED),
                                             ('Жёсткое вращение','rigidKm',INK)]):
            ax.bar(xx+(i-1)*.22,np.array(r[field])*1000,.215,color=col,label=name)
        ax.axhline(0,color=INK,lw=.7)
        ax.set_xticks(xx,labels=[str(k) for k in r['lost']])
        ax.set_ylabel('Отметка, м')
        ax.legend(loc='lower left',bbox_to_anchor=(0,1.005),frameon=False,ncol=3,fontsize=9)
        ax=f.add_axes([.56,.237,.36,.185])
        a=next(j for j in read(self.e/'holdout/sensitivity.json') if j['seed']==2652135416)
        runs=[(r['steps'],q['change']*1000) for r in a['cases'] for q in r['local']
                 if q['root']==20930 and q['anchors']==t['anchors']]
        assert len(runs)==4
        ax.plot([str(n) for n,v in runs],[v for n,v in runs],color=SEA,lw=2,marker='o',ms=7)
        ax.set_title('Изменение седловины при снятии раскрытия',size=10,loc='left',pad=10)
        ax.set(ylim=(0,145),ylabel='Смещение, м',xlabel='Число шагов переноса')
        for i,(_,v) in enumerate(runs):
            ax.text(i,v+9,number(v),ha='center',size=10)
        for x,txt in [(.05,'Разрыв сохраняется при жёстком вращении.\nЧисленное размытие остаётся возможной причиной.'),
                      (.52,'На пути сохраняется не менее 91,97 % общего материала.\nОба острова занимают по одной макроячейке.')]:
            f.text(x,.115,txt,color=TEXT,fontsize=11,linespacing=1.4)
        save(book,f)

    def clock(self,book):
        s=1168653571
        f=figure(8,'Когда начинается сильный дождь',
           '1168653571    /    Все 507 начал за три года пришлись на первый шаг сезона. Ветер порога шторма не достиг.',
           'Контроль календаря','В каждом опыте восстановлены девять запасов и незавершённые события. Отсутствие наблюдений о порывах сохраняется.')
        series=next(r for r in read(self.e/'phaseclock.json') if r['seed']==s)
        for k,r in enumerate(series['spans']):
            ax=f.add_axes([.087+.465*k,.535,.372,.23])
            for i,trial in enumerate(r['results']):
                if trial['ramp'] not in (0,1,2,16):
                    continue
                label,col={0:('Без смены',INK),1:('Скачок',RED),2:('2 шага',SEA),16:('16 шагов','#8971b5')}[trial['ramp']]
                ax.plot(np.arange(1,17),[a['peak'] for a in trial['trace']],label=label,c=col,lw=2)
            ax.axhline(7.62,ls='--',c=RED,lw=.8)
            ax.text(16,7.88,'7,62',color=RED,ha='right',size=9)
            ax.set(ylim=(0,12.5),xlim=(1,16),xticks=[1,4,8,12,16],xlabel='Шаг после смены профиля',ylabel='Максимум, мм/ч')
            ax.set_title(f"Сезон {r['index']+1}   ·   {r['results'][1]['starts']} начал при скачке",size=12,loc='left',pad=10)
        ax.legend(loc='lower center',bbox_to_anchor=(-.1,-.48),ncol=4,frameon=False)
        o=self.data(s,'observations')
        for k,key in enumerate(['snow','melt']):
            ax=panel(f,2+k,['Снег на конец третьего года','Таяние за третий год'][k])
            ax.set_position([.044+.469*k,.151,.444,.222])
            a=o[key][-1] if k==0 else o[key][8:].sum(0)
            self.raster(ax,a,plt.get_cmap('PuBu'),SymLogNorm(linthresh=1,vmin=0,vmax=100000))
        ticks=[0,1,10,100,1000,10000,100000]
        scale(f,plt.get_cmap('PuBu'),SymLogNorm(linthresh=1,vmin=0,vmax=100000),
              ticks,'кг/м²',[fmt(k) for k in ticks])
        save(book,f)

    def lanes(self,book,i,roots):
        f=figure(i,'Какие связи проходят через узкие места',
          'Бирюзовым показаны пути между терминалами, красным — проверенные перекрытия выбранных линий. Оценка учитывает только длину.',
          'Условная сеть','Отрезки показаны по родительским ячейкам. Сама проверка использует точный смешанный путь, включая подходы с суши.')
        for k,s in enumerate(roots):
            wire=read(self.y/'joint'/f'{s}-linked.json')
            routes=wire['owner']['candidateRoutes']
            rows=self.stats[s]
            score=str(round(rows['provisionalScore'],4)).replace('.',',')
            a=panel(f,k,f"{s}    ·    путей {len(routes)}    ·    проходов {rows['chokesInLengthAssay']}    ·    {score}")
            x=self.data(s,'terrain')
            base=np.where(x['z']<=0,0,np.where(x['z']>.05,2,1))
            self.raster(a,base,NETWORK,Normalize(0,3))
            with np.load(self.y/'joint'/f'{s}-linked.npz') as keys:
                used={key for r in routes for key in r['edgePathIds']}
                for key in sorted(used):
                    addr=keys[key]
                    ids=np.where(addr<0,-1-addr,addr//64)
                    assert ids.ndim==1 and min(ids)>=0 and max(ids)<len(base)
                    a.scatter(self.lon[ids],self.lat[ids],s=2,color=SEA,lw=0,rasterized=True)
                shut=sorted({c for r in wire['report'] if r['lane'] in used for c in r['block']})
                if shut:
                    a.scatter(self.lon[shut],self.lat[shut],s=9,color=RED,lw=.2,ec='white',rasterized=True)
        f.text(.045,.109,'Перекрытие проверяет зависимость. В итоговый счёт входят только прошедшие отдельную проверку проходы. Минимум 0,30.',size=11,color=TEXT)
        save(book,f)

    def supplies(self,book):
        f=figure(10,'Доступ к воде зависит от времени и пути',
          'Сравниваем круглогодичный доступ по незатопленной суше с наличием пути хотя бы в одном сезонном срезе.',
          'Гидрология','Положительный экспоненциальный остаток расхода может быть сколь угодно мал. Питьевые свойства и достаточность запаса неизвестны.')
        for k,s in enumerate(ROOTS):
            x=self.data(s,'terrain')
            a=self.data(s,'addresses')
            dry=x['z']>0
            allDays=np.isfinite(a['allDays'])
            episodes=np.any(np.isfinite(a['seasonal']),axis=0)
            assert np.all(~allDays|episodes)
            z=np.where(dry,np.where(allDays,3,np.where(episodes,2,1)),0)
            label=f'{s}    ·    весь год {fmt(int(allDays.sum()))}    ·    хотя бы раз {fmt(int(episodes.sum()))}'
            self.raster(panel(f,k,label),z,NETWORK,Normalize(0,3))
        scale(f,NETWORK,BoundaryNorm(range(5),4),np.arange(.5,4,1),'',
              ['Море','Нет пути','Сезонный путь','Весь год'],left=.155,width=.69)
        save(book,f)

    def contracts(self,book):
        f=figure(14,'Название режима изменяет показания владельца',
           'Контроль на границах категорий. Другие входы сохранены. Выраженный скачок сигнала может возникать при изменении влажности на 10⁻⁸.',
           'Чтение физических полей','Интерпретация проверена отдельно от допуска. Строгий отчёт о пригодности не создавался. Пороги модели сохранены.')
        data=read(self.e/'owners/2027808484-report.json')['interpreted']['sky']['edge']
        for k,(trial,key,desc) in enumerate([(data[0],'drynessSignal','Сухость на границе 0,16'),(data[-1],'humiditySignal','Влажность на границе 0,72')]):
            a=f.add_axes([.082+.46*k,.50,.368,.25])
            vals=[t[key] for t in trial]
            a.bar(np.arange(2),vals,width=.56,color=[SEA,RED])
            a.set_title(desc,loc='left',fontsize=12,pad=12)
            a.set(ylim=(0,1),xlim=(-.55,1.55),xticks=[0,1],xticklabels=[t['name'] for t in trial])
            for j,u in enumerate(vals):
                a.text(j,u+.03,str(u).replace('.',','),ha='center',weight='bold',size=11)
        lines=[('01   Измерения','Повторились 11 полей публичных владельцев. Подмена двух ссылок выявлена в каждом мире.'),
               ('02   Пробелы','Нет независимой частоты штормов, полноты стратегических связей и подтверждённого отчёта.'),
               ('03   Следующий опыт','Устранить календарный скачок и разделить числовой признак с его описательной категорией.')]
        for j,(key,value) in enumerate(lines):
            y=.353-.092*j
            f.text(.055,y,key,size=12,color=JADE,weight='bold')
            f.text(.285,y,value,size=11,color=TEXT)
        save(book,f)


def render(x,y,out):
    maps=Maps(x,y)
    stamp=dt.datetime(2026,12,23,tzinfo=dt.timezone.utc)
    with PdfPages(out,metadata={'Title':'Paths · причинная передача в Phase 2 · Atlas-4',
                'Author':'Paths WorldGen','CreationDate':stamp,'ModDate':stamp}) as book:
        maps.index(book)
        maps.series(book,2,ROOTS[:2],old=True)
        maps.series(book,3,ROOTS[2:],old=True)
        maps.forces(book)
        maps.descent(book)
        maps.series(book,6,ROOTS[:2],climate=True,old=True)
        maps.series(book,7,ROOTS[2:],climate=True,old=True)
        maps.clock(book)
        maps.lanes(book,9,ROOTS)
        maps.supplies(book)
        maps.series(book,11,HOLDOUT)
        maps.series(book,12,HOLDOUT,climate=True)
        maps.lanes(book,13,HOLDOUT)
        maps.contracts(book)
        assert book.get_pagecount()==14


if __name__=='__main__':
    render(*map(Path,sys.argv[1:]))
