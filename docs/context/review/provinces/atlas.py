"""Common-scale comparisons. No geologic province is inferred by rendering."""
import json,gzip,sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.backends.backend_pdf import PdfPages
D=Path(sys.argv[1])
def read(p):return json.loads(p.read_bytes())
def macro(x):return np.array(x).reshape(128,256)
def field(name):return read(D/(stream+'-'+name)/(seed+'-field.json'))
ink='#163249'
teal='#087568'
paper='#faf9f4'
relief=ListedColormap(np.vstack([plt.get_cmap('Blues_r')(np.linspace(.97,.61,128)),
                                 plt.get_cmap('YlOrBr')(np.linspace(.17,.95,128))]))
plt.rcParams.update({'font.family':'DejaVu Sans','text.color':ink,'axes.titlecolor':ink,'pdf.fonttype':42})
def page(title,note):
    global fig,axes,n
    n+=1
    fig=plt.figure(figsize=(14,11),facecolor=paper)
    fig.text(.046,.956,f'PATHS    /    06-A2-K      •      {seed}      /      {stream}      /      macroSeed {key}',weight='bold',size=11,color=teal)
    fig.text(.952,.956,f'{n:02d}',ha='right',size=11,weight='bold',color=teal)
    fig.text(.046,.911,title,weight='bold',size=21)
    fig.text(.046,.881,note,size=11)
    axes=[fig.add_axes([.046+.466*(i%2),.608-.268*(i//2),.44,.224]) for i in range(6)]
    for ax in axes:ax.set_axis_off()
def panel(i,title,x,cmap=relief,lo=-.35,hi=.35):
    a=axes[i]
    a.set_title(title,loc='left',size=11,weight='bold')
    a.imshow(macro(x),cmap=cmap,interpolation='nearest',vmin=lo,vmax=hi)
    return a
def done(text):
    fig.text(.046,.041,text,size=10)
    pdf.savefig(fig,dpi=145)
    plt.close(fig)
def line(a,vertices,color):
    v=np.asarray(vertices,dtype=int)
    j=v-32768
    x=np.where(j<0,v%256,ox+j%w/8)
    y=np.where(j<0,v//256,oy+j//w/8)
    a.plot(x,y,color=color,lw=.66)
n=0
details=json.load(gzip.open(D/'footprints.json.gz'))
keys={str(k['seed']):k for k in read(Path(__file__).parent/'keys.json')}
with PdfPages(D/'atlas.pdf',metadata={'CreationDate':None,'Title':'Paths • 06-A2-K'}) as pdf:
 for row in read(D/'comparison.json'):
    seed,stream=row['seed'],row['stream']
    key=keys[seed][stream]['macroSeed']
    root=D/(stream+'-pairs')
    org=row['organization']
    f=field('pairs')
    j=field('J')
    null=field('null')
    reg=read(root/(seed+'-registry.json'))
    cols=np.array(read(root/(seed+'-input.json'))['columns'])
    page('Профили и физическая опора',f"Всего пар {org['pairs']}   •   между донорами {org['cross']}   •   макросетка 256 × 128   •   север сверху   •   везде один масштаб")
    pieces=reg['pieces']
    ids={o:i for i,o in enumerate(reg['owners'])}
    dominant=[pieces[max(cell,key=lambda r:r[1])[0]] for cell in reg['cells']]
    pal=ListedColormap(['#d5e0e5']+list(plt.get_cmap('tab20').colors))
    panel(0,'Владельцы по наибольшему фрагменту в клетке',
          [1+ids[r[0]]%20 if r[0] in ids else 0 for r in dominant],pal,0,20)
    margin=[sum(w for k,w in cell if pieces[k][2]=='margin') for cell in reg['cells']]
    panel(1,'Доля переходных участков  ·  0 → 1',margin,'magma',0,1)
    panel(2,'Толщина  ·  0 → 60 км аналога',cols[:,0],'viridis',0,60)
    panel(3,'Плотность  ·  2,5 → 3,1 г/см³',cols[:,1],'viridis',2.5,3.1)
    panel(4,'Современные плиты  ·  цвет по номеру',np.unique(f['owners'],return_inverse=True)[1],'tab20',0,19)
    panel(5,'Поле разломов  ·  0 → 1',read(root/(seed+'-fracture.json'))['values'],'inferno',0,1)
    done('Цвета владельцев повторяются. Серый фон обозначает A1. Количественные поля читаются от тёмного к светлому. Шкала толщины насыщается при 60 км.')
    delta=row['runs']['pairs']['delta']['pre']
    page('Передача соседства в рельеф',f"Грани с соседними профилями    J   {org['realized']['J']}     /     K   {org['realized']['pairs']}     /     перестановка   {org['realized']['null']}")
    panel(0,'J  ·  равновесие без текущего воздействия',j['bed'])
    panel(1,'K  ·  равновесие без текущего воздействия',f['bed'])
    panel(2,'J  ·  перед абразией',j['pre'])
    panel(3,'K  ·  перед абразией',f['pre'])
    panel(4,'Перестановка  ·  перед абразией',null['pre'])
    panel(5,f"J → K  ·  потеря {delta['lost']}   /   выход {delta['new']} клеток",
        (macro(j['pre'])>0).astype(int)+2*(macro(f['pre'])>0),ListedColormap([ink,'#ef5933','#22ddb4','#d8cba8']),0,3)
    done('Высота относительно воды от −0,35 до +0,35 V. Синий ниже нуля, охра выше. Справа внизу оранжевый — затопление, бирюзовый — выход суши.')
    if 'world' not in row['runs']['pairs']:continue
    report=row['runs']['pairs']['world']
    c=read(root/'j'/(seed+'-capture.json'))
    grid=c['regionalGrid']
    ox,oy,w,h=[grid[k] for k in ('originX','originY','width','height')]
    z=macro(read(root/'i'/(seed+'-maps.json'))['final'])
    fine=np.fromfile(root/'i'/(seed+'.f32'),'<f4').reshape(h,w)
    a=report['admission']
    page('География после обработки поверхности',f"Острова в окне   {a['extent']['emergent']}     /     доступны   {a['connected']}     /     горные системы   {report['mountains']}     /     горловины   {report['passages']}     /     макромаршруты   {report['routes']}")
    panel(0,'K  ·  поверхность после баланса воды',z)
    panel(1,'Ядро под водой и на суше',(z>0).astype(int)+2*(macro(f['q'])>.5),ListedColormap([ink,'#d9c9a5','#729cbd','#25845f']),0,3)
    a=panel(2,'Измеренные морские пути и сток',z>0,ListedColormap([ink,'#d7cba8']),0,1)
    for route in c['g']['marineRouteGeometry']:
        for leg in route['legs']:line(a,leg['vertices'],'#ffd45b')
    dr=c['finalDrainage']
    for u,v in enumerate(dr['downstreamCellIndices']):
        if v>=0 and dr['contributingCells'][u]>=dr['reachMinimumContributingCells']:line(a,[u,v],'#157ab6')
    a=panel(3,'Острова  ·  цвет по крупнейшему вкладу пика',z>0,ListedColormap([ink,'#d7cba8']),0,1)
    peaks=sorted({p for r in details[root.name+seed] for p,t in r['peak']})
    for r in details[root.name+seed]:
        color=plt.get_cmap('tab20')(peaks.index(r['peak'][0][0])%20) if r['peak'] else 'white'
        a.scatter(*r['center'],s=9,color=color,lw=.2,edgecolor=ink)
    for ax,data,title in [(axes[4],np.fromfile(root/'j'/(seed+'-noVent.f32'),'<f4').reshape(h,w),'Без региональных жерл'),(axes[5],fine,'С региональными жерлами')]:
        ax.set_title(f'{title}  ·  окно {w} × {h}, шаг ⅛',size=10,weight='bold')
        ax.imshow(data,cmap=relief,vmin=-.35,vmax=.35,interpolation='nearest')
    done('±0,35 V от воды. Ядро под водой голубое, на суше зелёное. Пути золотые, сток синий. Белые точки — без вклада пика. Нижняя пара в одном масштабе.')
    # J's archived picture is a visual reference only. Its statistics come
    # directly from the signed historical ledger, never from image pixels.
    import pymupdf
    from matplotlib.patches import Rectangle
    def draw(ax,z,fine,grid,title):
        ax.set_title(title,loc='left',size=11,weight='bold')
        ax.imshow(z,cmap=relief,vmin=-.35,vmax=.35,interpolation='nearest')
        x,y=grid['originX'],grid['originY']
        dx,dy=(grid['width']-1)/8,(grid['height']-1)/8
        ax.imshow(fine,cmap=relief,vmin=-.35,vmax=.35,interpolation='nearest',
            extent=(x-.0625,x+dx+.0625,y+dy+.0625,y-.0625))
        ax.add_patch(Rectangle((x,y),dx,dy,fill=False,color='#ea8355',lw=.8))
        ax.set_xlim(-.5,255.5)
        ax.set_ylim(127.5,-.5)
    page('Итоговые поверхности в одном масштабе','Слева J, справа K. Оранжевый контур показывает область регионального уточнения. Высота относительно воды от −0,35 до +0,35 V.')
    if stream=='historical':
        with pymupdf.open(Path(__file__).parent.parent/'inheritance/atlas.pdf') as archive:
            old=archive[4*list(keys).index(seed)+2]
            assert seed in old.get_text()
            pix=old.get_pixmap(clip=pymupdf.Rect(560,133,915,310),matrix=pymupdf.Matrix(2,2))
            axes[0].imshow(np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width,3))
            axes[0].set_title('J  ·  архив 06-A2-J, панель 14',loc='left',size=11,weight='bold')
    else:
        original=D/'causal-J'/'i'
        saved=read(original/(seed+'-maps.json'))
        draw(axes[0],macro(saved['final']),np.fromfile(original/(seed+'.f32'),'<f4').reshape(saved['projection']['height'],-1),
             saved['projection'],'J  ·  повтор с адресацией Causal Streams')
    draw(axes[1],z,fine,grid,'K  ·  с перенесёнными парами')
    panel(2,'Доля ядра  ·  0 → 1',f['q'],'YlGn',0,1)
    panel(3,'Совместное воздействие на макросетке  ·  ±0,35 V',f['support'],'BrBG',-.35,.35)
    panel(4,'Вклад цепи горячей точки  ·  0 → 0,35 V',f['rise'],'inferno',0,.35)
    panel(5,'Разность высот K − J перед абразией  ·  ±0,05 V',
          macro(f['pre'])-macro(j['pre']),'BrBG',-.05,.05)
    done('Зелёный слева — ядро. Справа коричневый ниже нуля, бирюзовый выше. Вклад горячей точки уже входит в совместное воздействие.')
