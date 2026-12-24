"""Atlas-5. Figures are views of certified data. They are never generator inputs."""
from pathlib import Path
import sys
import datetime as dt
from functools import lru_cache
import numpy as np
from scipy.spatial import cKDTree
from lab5 import HOME,PRIOR,BLIND
from join5 import ALL
from proof4 import fingerprint,read,unpack
from atlas4 import (plt,PdfPages,LinearSegmentedColormap,ListedColormap,SymLogNorm,Normalize,
    BoundaryNorm,Line2D,INK,JADE,TEXT,RED,PAPER,RAIN,SEA,GOLD,Maps,number,fmt,scale,save,panel,Planet)
from tiles import surface
from network5 import endpoint_coverage
from ledger5 import decode,content
from sailing5 import candidate_path,node_tokens
from certify_links5 import load_bound

SKY=LinearSegmentedColormap.from_list('snow',['#e8e1c4','#f8faf2','#97d4de','#338bae','#37427d'])
ACCESS=LinearSegmentedColormap.from_list('access',['#b0482e','#da9848','#f2e7bd','#96cc9f','#016459'])
COLD=ListedColormap(['#d0e2e8','#174868','#b8b5a2','#f4e3b2'])
SCALE=[0,1,10,100,1000,10000]
COLORS=['#07685f','#67ae8d','#b88a32','#d55c37','#ccd6da']


def frame(index,title,sub,tag,foot):
    f=plt.figure(figsize=(14,10),facecolor=PAPER)
    f.text(.044,.956,'PATHS     /     WORLDGEN                                       '+tag.upper(),
           color=JADE,fontsize=11,fontweight='bold')
    f.text(.957,.956,f'ATLAS  05     •     {index:02d}',size=11,ha='right',weight='bold',color=JADE)
    f.text(.044,.899,title,fontsize=22,weight='bold')
    f.text(.045,.859,sub,fontsize=12,color=TEXT)
    for h in (.836,.083):
        f.add_artist(Line2D([.044,.956],[h,h],lw=.9,c='#97b4b1',transform=f.transFigure))
    f.text(.044,.049,foot,fontsize=10,color=TEXT)
    return f


def badge(f,x,y,color,label):
    f.add_artist(Line2D([x,x+.018],[y,y],color=color,lw=6,transform=f.transFigure,solid_capstyle='butt'))
    f.text(x+.024,y-.004,label,size=10,color=INK)


class View:
    raster=Maps.raster

    def __init__(self,q,y,rows):
        self.q,self.y=q,y
        self.k='cosine-1'
        self.rows={r['seed']:r for r in rows}
        self.p=p=Planet()
        lat,lon=np.radians(np.mgrid[89.75:-90.0:-.5,-179.75:180:.5])
        xyz=np.stack([np.cos(lat)*np.cos(lon),np.cos(lat)*np.sin(lon),np.sin(lat)],-1)
        self.pix=cKDTree(p.xyz).query(xyz)[1]
        assert len(np.unique(self.pix))==len(p.xyz)
        for s,r in self.rows.items():
            m=read(q/self.k/f'{s}.json')
            assert r['certificate']['origin']==fingerprint(m) and m['mesh']==p.hash
            if s in PRIOR:
                old=read(y/'joint'/f'{s}.json')
                assert old['support']==m['support'] and old['streams']==m['streams']
                assert old['years'][-1]==r['physical']['prior']

    @lru_cache(maxsize=3)
    def data(self,s,prev=False):
        stage=self.y/'joint' if prev else self.q/self.k
        with np.load(stage/f'{s}-observations.npz',allow_pickle=False) as a:
            rain=a['precip'][-4:].sum(0)
            snow=a['snow'][-1]
        record=self.rows[s]['physical']['prior' if prev else 'year']
        assert np.isclose(rain.mean(),record['mean']) and np.isclose(snow.mean(),record['snowMean'])
        return rain,snow

    def coast(self,ax,s):
        with np.load(self.q/self.k/f'{s}-terrain.npz',allow_pickle=False) as a:
            z=a['z']
        ax.contour(z[self.pix]>0,levels=[.5],colors='#222b38',linewidths=.40,
                   extent=(-180,180,-90,90),origin='upper',alpha=.7)

    def changes(self,book,i,roots):
        f=frame(i,'Осадки при неизменной географии','Сумма дождя и снега за третий год. Слева ступенчатые сезоны, справа непрерывный тепловой цикл.',
            'Вода в атмосфере','Цветовая шкала логарифмическая выше 1 кг/м². Процент показывает долю почти сухих центров на воде между 15° ю. ш. и 15° с. ш.')
        norm=SymLogNorm(linthresh=1,vmin=0,vmax=40000)
        for j,s in enumerate(roots):
            for col in (0,1):
                q=self.rows[s]['physical']['year' if col else 'prior']
                percent=100*q['almostDry']/q['wet']
                ax=panel(f,2*j+col,f"{s}    /    A{4+col}     ·     {number(q['mean'])} кг/м²     ·     {number(percent)} %")
                self.raster(ax,self.data(s,not col)[0],RAIN,norm)
                self.coast(ax,s)
        scale(f,RAIN,norm,SCALE,'кг/м² за год')
        save(book,f)

    def snow(self,book,i,roots):
        f=frame(i,'Запас снега и фактическое таяние','Слева вода в снеге на конец третьего года, справа сумма таяния за год. Числа над картами дают среднее по всей сфере.',
            'Холодное хранение','Сравнение конечного запаса и годового расхода не задаёт доступность источника. Масса холодной воды учтена в общем балансе.')
        norm=SymLogNorm(linthresh=1,vmin=0,vmax=40000)
        for j,s in enumerate(roots):
            with np.load(self.q/self.k/f'{s}-observations.npz',allow_pickle=False) as a:
                melt=a['melt'][-4:].sum(0)
            for col,(label,data) in enumerate([('Запас',self.data(s)[1]),('Таяние',melt)]):
                ax=panel(f,2*j+col,f'{s}    /    {label}     ·     {number(data.mean())} кг/м²')
                self.raster(ax,data,SKY,norm)
                self.coast(ax,s)
        scale(f,SKY,norm,SCALE,'кг/м²')
        save(book,f)

    def access(self,book,i,roots):
        f=frame(i,'Местный источник и доступ по суше','Доля незатопленного времени с доступом к тёплой воде. Слева на месте или через грань озера, справа также по связной суше.',
            'Водоснабжение','Серо-синие участки вне наблюдения. Доступность не определяет объём, питьевые свойства или цену доставки. Расчёт на макросетке.')
        norm=Normalize(0,100)
        cmap=ACCESS.with_extremes(bad='#cddfe5')
        for j,s in enumerate(roots):
            a=unpack(self.q/'access'/self.k/f'{s}.npz')
            assert content(a)==read(self.q/'access'/self.k/f'{s}.json')['fields']
            dry=a['dry'].sum(0)
            for col,(label,name) in enumerate([('Локально','local'),('По суше','network')]):
                n=a[name].sum(0)
                data=np.divide(n*100.,dry,out=np.full_like(dry,np.nan,dtype=float),where=dry>0)
                ax=panel(f,2*j+col,f'{s}    /    {label}    ·    {number(n.sum()*100/dry.sum())} % времени × площади')
                self.raster(ax,data,cmap,norm)
                self.coast(ax,s)
        scale(f,cmap,norm,[0,25,50,75,100],'%')
        save(book,f)

    def fresh(self,book,i):
        f=frame(i,'Новые входы, зафиксированные до расчётов','Одинаковый тип сезонного воздействия. Слева осадки за третий год, справа конечный запас воды в снеге.',
            'Независимые миры','Масса на единицу площади. Развёртка по ближайшему центру на сфере, координаты и геометрия передаются независимо от карты.')
        norm=SymLogNorm(linthresh=1,vmin=0,vmax=40000)
        for j,s in enumerate(BLIND):
            for col,(label,v) in enumerate(zip(['Осадки','Запас'],self.data(s),strict=True)):
                ax=panel(f,2*j+col,f'{s}    /    {label}     ·     {number(v.mean())} кг/м²')
                self.raster(ax,v,RAIN if col==0 else SKY,norm)
                self.coast(ax,s)
        for k,c in enumerate([RAIN,SKY]):
            scale(f,c,norm,SCALE,'кг/м²',left=.062+k*.47,width=.333)
        save(book,f)

    def witness(self,book,i,s):
        root=self.q
        def file(folder,suffix=''):
            return root/folder/self.k/f'{s}{suffix}'
        def validated(area,tag):
            return load_bound(root/area/self.k,s,'expanded',tag)
        base=root/self.k
        o=unpack(base/f'{s}-observations.npz')
        t=surface(self.p,unpack(base/f'{s}-terrain.npz'),o)
        cover=endpoint_coverage(self.p,t,o,unpack(base/f'{s}-timing.npz'))
        sr=self.rows[s]
        w=read(file('witness','.json'))
        n=read(file('network','-summary.json'))
        assert fingerprint(n)==sr['certificate']['survey'] and fingerprint(w)==sr['certificate']['alternative']
        assert cover==load_bound(root/'network'/self.k,s,'cuts',n['inventory'])['coverage']
        extra=validated('witness',w['expanded']['details'])
        data=validated('network',n['expanded']['evidence'])
        # Predefined example. First uncovered pair in the original stable ordering.
        record=extra[0]
        branch=record['alternatives'][0]
        line=next(r for r in data['owner']['candidateRoutes'] if r['routeId']==record['id'])
        paths=unpack(file('network','-expanded.npz'))
        source=data['input']
        idx={k:int(t.address([v])[0]) for k,v in node_tokens(t,source).items()}
        edges={v['id']:v for v in source['physical']}
        chosen=candidate_path(idx,edges,{k:t.address(paths[k]) for k in line['edgePathIds']},line)
        graph=unpack(file('witness','-expanded.npz'))
        assert content(graph)==w['expanded']['paths']
        alt=t.address(graph[branch['name']])
        assert (chosen[[0,-1]]==alt[[0,-1]]).all()
        when=branch['served']['intervals'][0][0]
        k=sr['physical']['n']*4
        stage=root/'repeat'/self.k
        assert fingerprint(read(stage/f'{s}-chronology.json'))==sr['certificate']['ledger']
        with np.load(stage/f'{s}-chronology.npz',allow_pickle=False) as history:
            wet=decode(history['tick'])
        opened=np.where(t.liquid,wet[:,2],~wet[:,1])
        states=[]
        for path in (chosen,alt):
            parents=np.unique(t.parent[path])
            states.append(np.all(opened[:,parents],axis=1))
        assert not states[0][when] and states[1][when]
        assert int(states[1].sum())==branch['possible']['count']
        active=opened[when]
        blocked=chosen[~active[t.parent[chosen]]]
        assert len(blocked)
        duration=360/k
        sample=number((when+1)*duration)
        title='Обход при тех же точках доступа' if branch['name'].startswith('fixed') else 'Переход к другим береговым контактам'
        f=frame(i,title,f"{s}    /    День {sample} третьего года. Береговые опоры участков {record['id'].split('_')[2]} и {record['id'].split('_')[-1]}.",
              'Морская связь','Проверяется одновременная открытость адресов. Между точками карты нет имитации движения судна во времени.')
        ax=f.add_axes([.045,.357,.91,.449])
        # Only shift the view by whole meridians. Keep every address and both polar folds.
        whole=t.xyz[np.r_[chosen,alt]]
        lon=np.degrees(np.arctan2(whole[:,1],whole[:,0]))
        central=min([0,60,-60,120,-120,180],key=lambda v:np.max(abs((lon-v+180)%360-180)))
        shown=np.roll(self.pix,-2*central,axis=1)
        self.pix,original=shown,self.pix
        try:
            self.raster(ax,active.astype(int)+2*(~t.liquid).astype(int),COLD,BoundaryNorm([-.5,.5,1.5,2.5,3.5],4))
        finally:
            self.pix=original
        f.text(.945,.814,f'Центр карты {central}°',ha='right',size=8,color=TEXT)
        def xy(row):
            a=t.xyz[row]
            return (np.degrees(np.arctan2(a[:,1],a[:,0]))-central+180)%360-180,np.degrees(np.arcsin(np.clip(a[:,2],-1,1)))
        for path,col,lw in [(chosen,'#cf5237',2.2),(alt,'#0aa580',2.0)]:
            x,y=xy(path)
            # Never draw an artificial chord across the projection seam.
            cuts=np.where(abs(np.diff(x))>180)[0]+1
            for u,v in zip(np.split(x,cuts),np.split(y,cuts),strict=True):
                ax.plot(u,v,color=PAPER,lw=lw+1.55)
                ax.plot(u,v,color=col,lw=lw)
        ax.scatter(*xy(blocked),marker='x',s=25,c='#9c203a',linewidths=1.6,zorder=6)
        ax.scatter(*xy(chosen[[0,-1]]),marker='o',ec=INK,lw=1,s=55,c=GOLD,zorder=7)
        for x,col,label in [(.05,'#cf5237','Исходный путь'),(.226,'#0aa580','Дополнительный путь'),
              (.451,'#174868','Открытая вода'),(.63,'#d0e2e8','Холодная вода'),(.802,'#9c203a','Закрытые точки')]:
            badge(f,x,.327,col,label)
        ax=f.add_axes([.28,.19,.661,.09])
        for j,(values,col) in enumerate(zip(states,['#cf5237','#0aa580'],strict=True)):
            edges=np.flatnonzero(np.diff(np.r_[False,values,False].astype(int)))
            ax.broken_barh([(a*duration,(b-a)*duration) for a,b in edges.reshape(-1,2)],(1-j+.1,.78),color=col)
            label=('Исходный','Обход')[j]
            km=(line['km'],branch['lengthKm'])[j]
            f.text(.05,.241-.045*j,f'{label}   /   {fmt(round(km))} км',size=11,color=INK)
        ax.axvline((when+.5)*duration,lw=1.4,color=INK)
        ax.set(xlim=(0,360),ylim=(0,2),yticks=[],xticks=np.arange(0,361,45))
        ax.tick_params(axis='x',length=2)
        f.text(.05,.116,'Цветом отмечены открытые интервалы в сутках. Вертикальная черта соответствует карте выше.',size=11,color=TEXT)
        save(book,f)

    def windows(self,book,i):
        f=frame(i,'Какая доля соединений доступна одновременно','Одна единица наблюдения — одна пара опор за один шаг. Доли посчитаны отдельно в каждом мире для расширенного набора.',
                'Проверка достижимости','Сумма по строке равна 100 %. Показывается физическая открытость. Стратегическая полезность и цена передвижения требуют отдельных данных.')
        ax=f.add_axes([.157,.233,.791,.563])
        ax.set(xlim=(0,100),ylim=(-.5,9.5),xticks=np.arange(0,101,10),yticks=np.arange(10),yticklabels=ALL)
        ax.tick_params(axis='both',length=0,labelsize=11,pad=10)
        ax.invert_yaxis()
        for edge in ax.spines.values():
            edge.set_visible(False)
        for j,s in enumerate(ALL):
            d=self.rows[s]['network']['expanded']
            n=d['denominator']
            left=0.
            raw=[d[k] for k in ('selectedOpenSteps','sampledAlternative','rerouted','otherCoasts','noPhysicalLink')]
            assert sum(raw)==n and n>0
            for k,v in enumerate(raw):
                width=100*v/n
                ax.barh(j,width,left=left,height=.62,color=COLORS[k])
                if width>=5:
                    ax.text(left+.5*width,j,number(width),ha='center',va='center',weight='bold',size=10,
                            color=PAPER if k in (0,3) else INK)
                left+=width
        for y in (3.5,7.5):
            ax.axhline(y,color=TEXT,alpha=.5,lw=.6)
        for x,c,l in zip([.045,.221,.40,.602,.812],COLORS,['Исходная линия','Учтённый обход','Новая траектория',
                'Другие высадки','Пути нет'],strict=True):
            badge(f,x,.157,c,l)
        f.text(.045,.109,'Узкие интервалы сохранены в журнале. Первая группа — исходные миры, ниже четыре прежних и два новых контроля.',
               color=TEXT,size=10)
        save(book,f)


def render(q,y,links,out,*,proof=False):
    rows=read(links)
    if not proof:
        assert tuple(r['seed'] for r in rows)==ALL
    meta={'Title':'Paths · Atlas-5 · Вода, время и причинная передача',
          'Creator':'Paths · WorldGen','CreationDate':dt.datetime(2026,12,24,tzinfo=dt.timezone.utc)}
    view=View(q,y,rows)
    with PdfPages(out,metadata=meta) as book:
        if proof:
            view.changes(book,1,PRIOR[:2])
            view.snow(book,2,PRIOR[:2])
            view.access(book,3,PRIOR[:2])
            for i,s in enumerate(PRIOR[:2]):
                view.witness(book,i+4,s)
            return
        for j in range(4):
            view.changes(book,j+1,PRIOR[2*j:2*j+2])
        view.fresh(book,5)
        for j in range(2):
            view.snow(book,6+j,PRIOR[2*j:2*j+2])
        for j in range(2):
            view.access(book,8+j,PRIOR[2*j:2*j+2])
        for i,s in enumerate(PRIOR[:2]):
            view.witness(book,i+10,s)
        view.windows(book,12)


if __name__=='__main__':
    render(*map(Path,sys.argv[1:5]),proof='--proof' in sys.argv[5:])
