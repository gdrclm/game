"""Common-area comparison in Mollweide projection; no contour processing."""
from pathlib import Path
import sys
import numpy as np
from matplotlib.colors import LinearSegmentedColormap,ListedColormap,Normalize
from atlas import mollweide,plt,PdfPages,PAPER,TEAL,INK,KM
from contrast import read,HERE
from observations import maps


def render(d,u,t,rows):
    ix,ok=mollweide()
    dem=LinearSegmentedColormap.from_list('bed',[(0,'#112a4b'),(.32,'#277097'),(.499,'#ade0e8'),
        (.501,'#b8c986'),(.74,'#ac6c36'),(1,'#fff4d3')])
    water=ListedColormap(['#193b58','#bfbd96','#42d3ce','#ff675a'])
    def text(x,y,msg,size=10,color=INK,bold=False):
        fig.text(x,y,msg,color=color,fontsize=size,weight='bold' if bold else 'normal',va='center')
    def page(tag,data,foot,note):
        nonlocal fig,number
        number+=1
        fig=plt.figure(figsize=(10.8,11.8),facecolor=PAPER)
        text(.047,.97,'PATHS     /     WORLDGEN     •     06-A2-M',10,TEAL,True)
        text(.79,.97,f'{seed}     /     {number:02}',10,TEAL,True)
        text(.047,.93,tag,20,INK,True)
        for j,label in enumerate(('ATLAS-2   /   контроль','ATLAS-3   /   опыт')):
            text(.05+.476*j,.891,label,11,TEAL,True)
        for k,(title,l,r,pal,lo,hi,legend) in enumerate(data):
            top=.857-.262*k
            text(.05,top,title,11,INK,True)
            for j,arr in enumerate((l,r)):
                a=fig.add_axes([.043+.476*j,top-.226,.44,.213])
                a.axis('off')
                img=np.asarray(arr).ravel()[ix]
                cmap=plt.get_cmap(pal).copy()
                cmap.set_bad('#ced1d4')
                norm=Normalize(lo,hi,clip=True)
                rgba=cmap(norm(img))
                rgba[...,3]=ok
                a.imshow(rgba,interpolation='nearest')
            scale=fig.add_axes([.05,top-.239,.14,.006])
            scale.imshow(np.linspace(0,1,128)[None,:],aspect='auto',cmap=pal)
            scale.axis('off')
            text(.207,top-.236,legend,9)
        text(.05,.055,foot,10,TEAL,True)
        text(.05,.031,note,9)
        pdf.savefig(fig,dpi=150)
        plt.close(fig)
    fig=None
    number=0
    with PdfPages(t/'atlas.pdf',metadata={'Title':'Paths • Atlas-3','CreationDate':None,'ModDate':None}) as pdf:
        for i,row in enumerate(rows):
            seed=row['seed']
            old,x=[dict(np.load(folder/'joint'/f'{seed}.npz')) for folder in (u,t)]
            a,b=row['atlas2'],row['atlas3']
            link=read(t/'joint'/f'{seed}-links.json')
            survey=dict(np.load(t/'joint'/f'{seed}-links.npz'))
            control=dict(np.load(u/'joint'/f'{seed}-strategy.npz'))
            j=read(HERE/'evidence/ancestors.json')['worlds'][i]['jumps']
            def classes(ids):
                return np.unique(ids,return_inverse=True)[1].reshape(-1)*.61803398875%1
            base=np.load(d/f'{seed}-origin.npz')
            page('Происхождение и рельеф',[
                ('01    Материальные предки до движения',classes(base['roots']),classes(x['roots']),
                 'tab20',0,1,'Локальные ID. Цвета повторяются и не устанавливают родство.'),
                ('02    Континентальная доля основания',old['q'],x['q'],'cividis',0,1,'0  →  1      •      общая площадь и исходный запас материала'),
                ('03    Высота относительно уровня воды',old['z']*KM,x['z']*KM,dem,-10,10,
                 '−10  →  0  →  +10 км      •      за пределами шкалы цвет насыщен')],
                f"Средний перепад на 382 гранях в покое    {j['cylinder']['joined']['meanJumpKm']:.3f}  →  {j['sphere']['joined']['meanJumpKm']:.3f} км",
                f"Обычные грани    {j['cylinder']['ordinary']['meanJumpKm']:.3f}  →  {j['sphere']['ordinary']['meanJumpKm']:.3f} км     •     Сдвиг цилиндра отключён в сравнении источников.")
            page('Климат и вода',[
                ('01    Годовые осадки',*[np.log10(1+(v['rain']+v['snowfall']).sum(0)) for v in (old,x)],
                 'viridis',0,5,'0  →  99  →  99 999 кг/м²      •      log₁₀(1 + осадки за год 3)'),
                ('02    Снег на конец третьего года',*[np.log10(1+v['snow'][-1]) for v in (old,x)],
                 'Blues_r',0,5.2,'0  →  99  →  158 488 кг/м²      •      логарифмическая шкала'),
                ('03    Озёрное хранение',*[np.log10(1+v['lake'][-1]) for v in (old,x)],'inferno',0,5.2,
                 '0  →  99  →  158 488 кг/м²      •      на всю площадь родителя, конец года 3')],
                f"Доля почти сухих тропических водных ячеек    {a['dryFraction']:.1%}  →  {b['dryFraction']:.1%}",
                f"Средний снег Atlas-3 по годам, кг/м²     {'   →   '.join(f'{v:.2f}' for v in b['meanSnow'])}     •     Годовое таяние    {b['melt']:.2f} кг/м²")
            def path(v,cells,m):
                line=np.where(cells.ravel(),2,(v['z']>0).astype(int))
                for r in m['independent']['portCuts']:
                    line[r['cell']]=3
                return line
            def peaks(v,m):
                return np.where(m.ravel(),2,(v['z']>0).astype(int))
            page('Опоры, маршруты и наблюдения',[
                ('01    Кандидаты горных систем',peaks(old,control['mountains']),peaks(x,survey['mountains']),
                 ListedColormap(['#193b58','#bfbd96','#f05a43']),0,2,'Море   /   суша   /   горные опоры по разным критериям двух опытов'),
                ('02    Одинаковый протокол поиска и независимые разрезы',
                 path(old,control['routes'],link['atlas2']),path(x,survey['routeSurvey'],link),water,0,3,
                 'Море   /   суша   /   пути по протоколу Atlas-2   /   разрез между любыми портами'),
                ('03    Насыщение водяным паром',*[maps(v)['saturation'] for v in (old,x)],'viridis',0,1,
                 '0  →  1      •      четыре равных сезона. Это физическое наблюдение.')],
                f"Разрезы между портами    {row['oldCuts']}  →  {row['newCuts']}      •      Свидетельства разделения островов    {row['families']}",
                f"Atlas-3    Линии с проверкой родства    {len(link['transport']['legs'])}     •     Полезность    {row['ancestryScore']:.4f}     •     Строгий вход Phase 2 закрыт.")


if __name__=='__main__':
    d,u,t=map(Path,sys.argv[1:4])
    render(d,u,t,read(t/'comparison.json'))
