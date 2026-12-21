"""Reconstruct every historical route from its support. Native cells, no smoothing."""
from pathlib import Path
import sys
import hashlib
import numpy as np
from scipy.sparse.csgraph import dijkstra
from atlas import mollweide,plt,PdfPages,PAPER,TEAL,INK,Planet,N,KM
from matplotlib.colors import LinearSegmentedColormap,ListedColormap,Normalize
from geography import network
from observations import maps
from comparison import read,HERE,OLD


def tracks(p,d,pack,seed):
    capture=read(d/'j'/f'{seed}-capture.json')
    fine=np.fromfile(d/'i'/f'{seed}.f32','<f4')
    graph,_,parent,wet,_,_=network(p,pack['z'],capture['regionalGrid'],fine)
    mask=np.zeros(N,bool)
    cache={}
    for leg in read(OLD/'bindings'/f'{seed}-admission.json')['transport']['legs']:
        a,b=leg['endpoints']
        if a not in cache:
            cache[a]=dijkstra(graph,indices=a,return_predecessors=True)
        dist,pred=cache[a]
        assert dist[b]==leg['newKm']
        path=[b]
        while path[-1]!=a:
            prev=pred[path[-1]]
            assert prev>=0
            path.append(prev)
        raw=np.array(path[::-1],'<i4').tobytes()
        assert hashlib.sha256(raw).hexdigest()==leg['digest']
        mask[parent[path]]=True
    return mask


def basin(pack):
    down=pack['down'].ravel()
    ids=np.arange(N)
    end=np.where(down<0,ids,down)
    while np.any(end[end]!=end):
        end=end[end]
    if 'basins' in pack:
        assert np.array_equal(pack['basins'].ravel(),np.where(pack['z']>0,end,-1))
    return np.where(pack['z']>0,np.bincount(end,weights=pack['z']>0,minlength=N)[end],0)


def make(d,t,u):
    p=Planet()
    ix,ok=mollweide()
    sea=ListedColormap(['#193b58','#c2bb95','#38dfeb','#fa5037'])
    dem=LinearSegmentedColormap.from_list('bed',[(0,'#112a4b'),(.32,'#277097'),(.499,'#ade0e8'),
        (.501,'#b8c986'),(.74,'#ac6c36'),(1,'#fff4d3')])
    def line(x,y,msg,size=10,color=INK,bold=False):
        fig.text(x,y,msg,color=color,fontsize=size,weight='bold' if bold else 'normal',va='center')
    def page(tag,rows,foot1,foot2):
        nonlocal fig,number
        number+=1
        fig=plt.figure(figsize=(10.8,11.8),facecolor=PAPER)
        line(.047,.97,'PATHS     /     WORLDGEN     •     06-A2-M',10,TEAL,True)
        line(.79,.97,f'{seed}     /     {number:02}',10,TEAL,True)
        line(.047,.93,tag,20,INK,True)
        for j,label in enumerate(('ATLAS-1   /   контроль','ATLAS-2   /   опыт')):
            line(.05+.476*j,.891,label,11,TEAL,True)
        for k,(title,l,r,pal,lo,hi,legend) in enumerate(rows):
            top=.857-.262*k
            line(.05,top,title,11,INK,True)
            for j,data in enumerate((l,r)):
                a=fig.add_axes([.043+.476*j,top-.226,.44,.213])
                a.axis('off')
                img=np.asarray(data).ravel()[ix]
                cmap=plt.get_cmap(pal).copy()
                cmap.set_bad('#ced1d4')
                norm=Normalize(lo,hi,clip=True)
                rgba=cmap(norm(img))
                rgba[...,3]=ok
                a.imshow(rgba,interpolation='nearest')
            scale=fig.add_axes([.05,top-.239,.14,.006])
            scale.imshow(np.linspace(0,1,128)[None,:],aspect='auto',cmap=pal)
            scale.axis('off')
            line(.207,top-.236,legend,9)
        line(.05,.055,foot1,10,TEAL,True)
        line(.05,.031,foot2,9)
        pdf.savefig(fig,dpi=150)
        plt.close(fig)
    fig=None
    number=0
    with PdfPages(u/'atlas.pdf',metadata={'Title':'Paths • Atlas-2','CreationDate':None,'ModDate':None}) as pdf:
        for record in read(HERE/'evidence/comparison.json'):
            seed=record['seed']
            data=read(d/'causal-slip/i'/f'{seed}-maps.json')
            old,new=[dict(np.load(folder/f'{seed}.npz')) for folder in (t/'planet',u/'joint')]
            route=dict(np.load(u/'joint'/f'{seed}-strategy.npz'))
            first=tracks(p,d/'causal-slip',old,seed)
            def paint(pack,roads):
                return np.where(roads.ravel(),2,(pack['z']>0).astype(int))
            second=paint(new,route['routes'])
            second[route['throats'].ravel()]=3
            a,b=record['atlas1'],record['atlas2']
            def pair(key):
                return f"{a[key]:.2f}  →  {b[key]:.2f}"
            g=[r['actual'] for r in record['criteria']]
            page('Кора, рельеф и морская сеть',[
                ('01    Доля континентального материала q',data['q'],new['q'],'cividis',0,1,'0  →  1      •      доля материала, не высота'),
                ('02    Высота относительно воды',old['z']*KM,new['z']*KM,dem,-10,10,'−10  →  0  →  +10 км      •      за пределами шкалы цвет насыщен'),
                ('03    Измеренные пути на опоре макроячеек',paint(old,first),second,sea,0,3,
                 'Море   /   суша   /   путь   /   сечение Atlas-2. Терминалы построены раздельно.')],
                f"Отрезки    {record['oldLegs']}  →  {record['newLegs']}      •      Опытные проходы    {g[3]}      •      Изолированная оценка    {record['score']:.4f}  при пороге 0,30",
                f"Atlas-2    Материки с опорой  {g[1]} из {g[0]}    •    Кандидаты гор  {g[2]}    •    Группы островов  {g[4]}    •    Строгий допуск не установлен")
            def log(x):
                return np.log10(1+np.maximum(0,x))
            page('Водосборы и накопление',[
                ('01    Размер водосбора по конечному получателю',log(basin(old)),log(basin(new)),'viridis',0,2,
                 '0  →  9  →  99+ ячеек      •      логарифмическая шкала. Только суша.'),
                ('02    Тёплая плёнка в замкнутых центрах  /  запас озёр',log(old['film'][-1]*((old['z']>0)&(old['down']<0))),
                 log(new['lake'][-1]),'magma',0,5,'0  →  99  →  99 999+ кг/м²      •      разные резервуары, конец года 3'),
                ('03    Все осадки за третий год',*[log((x['rain']+x['snowfall']).sum(axis=0)) for x in (old,new)],
                 'viridis',0,5,'0  →  99  →  99 999 кг/м²      •      log₁₀(1 + масса на единицу площади)')],
                f"Средние осадки    {pair('mean')} кг/м²      •      Пик    {pair('peak')} кг/м²",
                f"Atlas-2    Конечный объём озёр  {record['water']['lakeM3']/1e12:.2f} тыс. км³    •    Перелив к постоянной воде за три года  {record['water']['oceanReturnKg']:.3g} кг")
            ma,mb=maps(old),maps(new)
            page('Холод и доступность воды',[
                ('01    Снег в конце третьего года',log(old['snow'][-1]),log(new['snow'][-1]),'Blues_r',0,5.2,
                 '0  →  99  →  158 488 кг/м²      •      логарифмическая шкала'),
                ('02    Среднее насыщение паром',ma['saturation'],mb['saturation'],'viridis',0,1,'0  →  1      •      четыре равных периода, только пар'),
                ('03    Неудовлетворённая доля испарительного спроса',ma['unmet'],mb['unmet'],'YlOrRd',0,1,
                 '0  →  1      •      серый — нет парной опоры суши или положительного спроса')],
                f"Насыщение    {pair('saturation')}      •      Вызовы климата    {record['visits']['inferClimateSignals']}      •      Ветви воды    {record['visits']['inferHydrologySignals']}",
                'Это физические наблюдения. Игровые оценки без соответствия шкалам отсутствуют. Строгий вход Phase 2 закрыт.')


if __name__=='__main__':
    make(*map(Path,sys.argv[1:]))
