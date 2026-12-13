"""Six aligned views per page. Render measured values only."""
import gzip,json,sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy import ndimage as nd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Rectangle
from matplotlib.backends.backend_pdf import PdfPages
root=Path(__file__).resolve().parent
D=Path(sys.argv[1])
def read(p):return json.loads(Path(p).read_bytes())
worlds=read(root/'ledger.json')['worlds']
islands=json.load(gzip.open(root/'islands.json.gz'))
policy={str(a['seed']):a for a in read(root/'policy.json') if a['model']=='J'}
ink='#142f42';blue='#046d79';rust='#cf5129';paper='#f7f6f1'
plt.rcParams.update({'font.family':'DejaVu Sans','text.color':ink,'axes.titlecolor':ink,'pdf.fonttype':42})
relief=ListedColormap(np.vstack([plt.get_cmap('Blues_r')(np.linspace(.96,.61,128)),
                                 plt.get_cmap('YlOrBr')(np.linspace(.17,.95,128))]))
pal=['#f1bd42','#c84459','#42b99d','#6d50ae','#f58849','#3386c5','#a5bf46','#c85caa','#65ceda','#bf8932']
def macro(a):return np.array(a).reshape(128,256)
def page(group,title,note):
    global fig,axes,n
    n+=1
    fig=plt.figure(figsize=(14,11),facecolor=paper)
    fig.text(.046,.956,'PATHS    /    06-A2-J      •      '+seed+'      /      '+group,weight='bold',size=11,color=blue)
    fig.text(.952,.956,f'{n:02d}   /   24',ha='right',size=11,weight='bold',color=blue)
    fig.text(.046,.911,title,weight='bold',size=22)
    fig.text(.046,.881,note,size=11)
    axes=[fig.add_axes([.046+.466*(i%2),.608-.268*(i//2),.44,.224]) for i in range(6)]
    for ax in axes:ax.set_axis_off()
def panel(i,title,x,cmap=relief,lo=-.35,hi=.35):
    a=axes[i]
    a.set_title(title,size=11,loc='left',pad=4,weight='bold')
    a.imshow(x,cmap=cmap,vmin=lo,vmax=hi,interpolation='nearest')
    a.set(xlim=(-.5,255.5),ylim=(127.5,-.5))
    return a
def done(text):
    fig.text(.046,.029,text,color=blue,size=10)
    pdf.savefig(fig,dpi=155)
    plt.close(fig)
def fine(ax,z,cmap=relief):
    ax.imshow(z,cmap=cmap,interpolation='nearest',vmin=-.35,vmax=.35,
        extent=(ox-.0625,ox+(w-1)/8+.0625,oy+(h-1)/8+.0625,oy-.0625))
    ax.add_patch(Rectangle((ox,oy),(w-1)/8,(h-1)/8,fill=False,color='#ea8355',lw=.8))
def xy(ids):
    v=np.asarray(ids,dtype=int)
    j=v-32768
    return np.where(j<0,v%256,ox+j%w/8),np.where(j<0,v//256,oy+j//w/8)
def line(a,ids,clr,width):a.plot(*xy(ids),color=clr,linewidth=width)
def gain(x,y):
    mask=(x>0).astype(int)+2*(y>0)
    return mask
change=ListedColormap([ink,'#ed7752','#36cda4','#d4c39f'])
n=0
with PdfPages(root/'atlas.pdf',metadata={'CreationDate':None,'Title':'PATHS • 06-A2-J'}) as pdf:
    for seed,row in worlds.items():
        p=D/'jr/j'
        c=read(p/(seed+'-capture.json'))
        g=c['g']
        st=read(D/'j'/(seed+'-stages.json'))
        m=read(D/'jr/i'/(seed+'-maps.json'))
        q=macro(m['q'])
        maps=np.load(D/'j'/(seed+'-masks.npz'))
        grid=m['projection']
        ox,oy,w,h=[grid[k] for k in ['originX','originY','width','height']]
        z={k:macro(x) for k,x in st['fields'].items()}
        end=macro(m['final'])
        bed=macro(m['B'])
        reg=np.fromfile(D/'jr/i'/(seed+'.f32'),'<f4').reshape(h,w)
        old=np.fromfile(D/'i'/(seed+'.f32'),'<f4').reshape(h,w)
        material=maps['dominant']
        codes=ListedColormap([ink]+[plt.get_cmap('turbo')((i*.618034)%1) for i in range(200)])
        page('01   ИСТОЧНИКИ','От материала к физическому воздействию',
             'Единая сетка 256 × 128. Север вверху. Цвет тела задаёт индекс реестра в пределах мира. Тёмный фон слева — субстрат A1.')
        panel(0,'01    Тела после пересечений  /  ведущий источник',material+1,codes,0,200)
        panel(1,'02    Доля ядра  /  от 0 до 1',q,'YlGn',0,1)
        a=panel(2,'03    Области плит и центры',macro([int(t.split('_')[-1]) for t in st['owners']]),'tab20',1,20)
        a4=panel(3,'04    Маска разломов и конечные контакты',macro(c['tectonic']['fractureMaskField']['values']),'magma',0,1)
        for link in islands[seed]['fracture']:
            a.scatter(*zip(*[(v['x'],v['y']) for v in link['seedPoints'].values()]),s=10,color=ink)
            a4.plot(*zip(*[(v['x'],v['y']) for v in link['loadSpan']]),color='white',lw=.6)
        panel(4,'05    Свободное ложе B  /  ±0,15',bed,'BrBG',-.15,.15)
        panel(5,'06    Полное смещение до моря  /  ±0,35',macro(st['all']['support']),'BrBG',-.35,.35)
        done('Коричневый ниже нуля, бирюзовый выше. Ноль на панелях 05–06 — опорная отметка или нулевой вклад. Берег ещё не определён.')
        page('02   РАВНОВЕСИЕ','Где возникает и сохраняется суша',
            '08–10 — расчётные ветви при одном запасе воды. Синий ниже уровня, охра выше. Пределы ±0,35. Снимки не датируют геологические эпохи.')
        panel(0,'07    Свободное дно с нагрузками до заполнения',macro(m['free']),'BrBG',-.35,.35)
        panel(1,'08    Только наследование  /  максимум '+str(row['stages']['inherited']['max']),z['inherited'])
        panel(2,'09    Только контакты поверх B',z['contact'])
        panel(3,'10    С обменом, дугами и вулканизмом',z['pre'])
        panel(4,'11    Наследование → полная нагрузка',gain(z['inherited'],z['pre']),change,0,3)
        a=panel(5,'12    Абразия и уточнение  /  рамка 8×',macro(m['post']))
        fine(a,reg)
        done('11    Бежевая суша сохраняется, коралловая затоплена, зелёная поднялась над водой. На 12 показан фон после абразии и итог окна внутри рамки.')
        page('03   СВЯЗИ','Поверхность, опора и пути воды',
             'Контуры I и J сравниваются при том же запасе воды. На 15 тёмная вода, синее затопленное ядро, зелёная опора, песочная прочая суша.')
        a=panel(0,'13    Исходный I  /  тот же масштаб',macro(read(D/'i'/(seed+'-maps.json'))['final']))
        fine(a,old)
        a=panel(1,'14    Итоговый J  /  макро и регион',end)
        fine(a,reg)
        panel(2,'15    Связная опора  /  q > ½',2*(end>0).astype(int)+(q>.5),
              ListedColormap([ink,'#53b5cf','#e5c28e','#208067']),0,3)
        a=panel(3,'16    Ведущий пик жерл  /  индекс клетки',end>0,ListedColormap([ink,'#aaa99e']),0,1)
        b=islands[seed]
        colors={r['cellIndex']:pal[j%len(pal)] for j,r in enumerate(b['peaks'])}
        for r in b['bodies']:
            if r['edge'] or not r['marine']:continue
            a.scatter(*r['center'],s=6+np.sqrt(r['cells'])*.22,color=colors[r['peak'][0][0]] if r['peak'] else 'white',lw=.15,edgecolor=ink)
        for j,r in enumerate(b['peaks']):
            a.text(np.clip(r['x'],7,249),np.clip(r['y']-5,4,125),str(r['cellIndex']),color=colors[r['cellIndex']],size=6,ha='center',bbox=dict(facecolor=ink,pad=.5,edgecolor='none'))
        a=panel(4,'17    Ветвление и слияние  /  08 → 14',end>0,ListedColormap([ink,'#c9bda4']),0,1)
        first,last=[nd.label(x>0)[0] for x in [z['inherited'],end]]
        for x,y,col in [(first,last,rust),(last,first,'#37c4a0')]:
            for k in range(1,x.max()+1):
                if len(np.unique(y[(x==k)&(y>0)]))>1:a.contour((x==k).astype(float),levels=[.5],colors=[col],linewidths=.8)
        a=panel(5,'18    Морские пути и речной сток',end>0,ListedColormap([ink,'#d7cba8']),0,1)
        for r in g['marineRouteGeometry']:
            for leg in r['legs']:line(a,leg['vertices'],'#ffd45b',.58)
        dr=c['finalDrainage']
        for u,v in enumerate(dr['downstreamCellIndices']):
            if v>=0 and dr['contributingCells'][u]>=dr['reachMinimumContributingCells']:line(a,[u,v],'#157ab6',.55)
        done('16    Белый — нет вклада жерла. 17    Красный контур — разделение, зелёный — слияние. 18    Золотые линии — морские пути, синие — сток.')
        # Show every edit with a fixed comparison scale. Beside it, enlarge a
        # 32 × 16 macro window around the most changes within eight macro cells.
        page('04   ДЕТАЛЬ','Местный отклик на общей поверхности',
            'Сверху все переходы через уровень моря I → J. Точки увеличены. Деталь ниже и справа привязана к скоплению изменений знака.')
        delta=(old>0)!=(reg>0)
        dy,dx=np.where(delta)
        points=cKDTree(np.column_stack([dx,dy]))
        pick=np.argmax(points.query_ball_point(points.data,64,return_length=True))
        x=int(np.clip(dx[pick]-128,0,w-257))
        y=int(np.clip(dy[pick]-64,0,h-129))
        area=np.s_[y:y+129,x:x+257]
        a=panel(0,'19    Потеря суши и появление суши  /  '+str(len(dx))+' ячеек',end>0,ListedColormap([ink,'#c9bda4']),0,1)
        a.scatter(ox+dx/8,oy+dy/8,s=6,c=np.where(reg[dy,dx]>0,'#2fbf9e','#f4553c'))
        a.add_patch(Rectangle((ox+x/8,oy+y/8),32,16,fill=False,color='white',lw=1))
        def zoom(j,name,values,cm=relief,hi=.06):
            a=axes[j]
            a.set_title(name,size=11,loc='left',pad=4,weight='bold')
            a.imshow(values[area],cmap=cm,vmin=-hi,vmax=hi,interpolation='nearest')
        zoom(1,'20    Наследуемая поверхность при итоговом уровне',np.array(c['inherited']).reshape(h,w))
        zoom(2,'21    Версия I',old)
        zoom(3,'22    Версия J',reg)
        for a in axes[2:4]:
            a.scatter(dx-x,dy-y,s=14,edgecolor='#990538',linewidth=.6,facecolor='none')
            a.set(xlim=(-.5,256.5),ylim=(128.5,-.5))
        zoom(4,'23    J без вклада жерл',np.fromfile(p/(seed+'-noVent.f32'),'<f4').reshape(h,w))
        fault=np.fromfile(p/(seed+'-fault.f32'),'<f4').reshape(h,w)
        zoom(5,'24    Слагаемое разлома J  /  ±0,002',fault,'BrBG',.002)
        done(f'Окно от ({ox+x/8:g}, {oy+y/8:g}), размер 32 × 16. Карты 20–23 в диапазоне ±0,06. Круги — смена знака. На 24 коричневый понижает, зелёный повышает.')
