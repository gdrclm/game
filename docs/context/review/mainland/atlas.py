"""Actual paired maps from observer records. python atlas.py RAW"""
import gzip
import json
from pathlib import Path
import sys
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import ListedColormap,BoundaryNorm
from matplotlib.patches import Rectangle
import numpy as np

raw=Path(sys.argv[1])
here=Path(__file__).parent
records=json.loads((here/'stages.json').read_text())
ink='#142f42'
teal='#126b66'
rust='#a44523'
paper='#faf9f4'
blue='#236585'
plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'text.color':ink,
                     'axes.labelcolor':ink,'pdf.compression':9,'axes.edgecolor':ink})
colors=ListedColormap(['#103755','#164f70','#28789a','#77b4c3','#eece94','#bcc585','#7aa271','#577f61','#755843'])
bounds=BoundaryNorm([-2,-.09,-.04,-.01,np.nextafter(0.,1.),.01,.04,.08,.15,2],colors.N)
focus=['1541067307','2027109451']
titles=['Два тела меняют пропорции','Три похожих пояса вместо двух разных тел',
        'Короткий контакт и ложная диагональ','Вытянутая пара теряет разделение',
        'Мир без архипелага в C3','Узкие места и один крупный материк','Недостаточная связность островов']
notes=['Оба варианта допустимы. Сходство двух крупнейших тел растёт даже после выравнивания масштаба и поворота.',
       'Оба варианта допустимы. В эксперименте все три пары близки по форме. Численный допуск этого не отражает.',
       '04–08 соединяет центры на расстоянии 100 клеток. Проекция единственной общей грани равна всего 0,60 клетки.',
       'Пояса 04–05 и 01–08 разворачиваются вдоль контактов. Одна крупная компонента исключает сравнение пары.',
       'Появление архипелага позволяет строгий экспорт. У крупнейшего тела не хватает связной континентальной опоры.',
       'C3 сохраняет отказ по полезности 0,2881285 при пороге 0,30. В эксперименте нарушен уже критерий материков.',
       'Строгий экспорт в эксперименте проходит. В общей морской компоненте 27 пригодных островов при минимуме 30.']

def text(x,y,value,size=11,weight='normal',color=ink,**kw):
    fig.text(x,y,value,size=size,weight=weight,color=color,**kw)

def page(kind,title,sub):
    global fig,num
    num+=1
    fig=plt.figure(figsize=(14,9.5),facecolor=paper)
    text(.04,.951,'PATHS     /     06-A      •      '+kind,11,'bold',teal)
    text(.96,.951,f'{num:02d}',12,'bold',ha='right')
    text(.04,.902,title,23,'bold')
    text(.04,.864,sub,12)
    text(.04,.023,'C3   worldgen-v1-c3       /       06-A   worldgen-v1-06a-finite-contact       •       c179539       •       эксперимент без смены основной версии',10,'bold',teal)

def done():
    pdf.savefig(fig)
    plt.close(fig)

def read(seed,key):
    return json.loads((raw/key/(seed+'.json')).read_text())

def image(x,y,w,values,scale=None,cmap='magma',h=None):
    if h is None: h=w*14/19
    ax=fig.add_axes([x,y,w,h])
    ax.set_axis_off()
    limits=dict(norm=bounds,cmap=colors) if scale is None else dict(cmap=cmap,vmin=scale[0],vmax=scale[1])
    ax.imshow(values,interpolation='none',**limits)
    return ax

def field(data,key):
    return np.asarray(data['fields'][key]).reshape(128,256)

def key(y):
    text(.04,y,'Высота V1',10,'bold')
    for i,c in enumerate(colors.colors):
        x=.14+i*.089
        fig.add_artist(Rectangle((x,y-.002),.084,.014,color=c))
        if i: text(x-.002,y-.019,['','−0,09','−0,04','−0,01','0','0,01','0,04','0,08','0,15'][i],9,ha='center')

def network(ax,f,reference):
    for b in reference['boundaries']:
        x,y=np.array([[p['x'],p['y']] for p in b['loadSpan']]).T
        ax.plot(x,y,c='#7ce8ef',lw=.8,alpha=.88)
    for m in f['motion']:
        x,y=m['seedPoint'].values()
        u,v=m['motionVector'].values()
        ax.arrow(x,y,13*u,13*v,width=.47,head_width=2.7,length_includes_head=True,color='white')
        ax.scatter(x,y,s=13,color='white')
        ax.text(x+1.5,y+(-3 if y>115 else 6),m['plateId'][-2:],color='white',size=8,weight='bold',
                bbox=dict(fc=ink,alpha=.7,pad=.4,ec='none'))
    ax.set(xlim=(-.5,255.5),ylim=(127.5,-.5))

def pair(seed,i):
    page('ПАРНЫЕ КАРТЫ     /     '+seed,titles[i],notes[i])
    ref=read(seed,'mainland')
    for k,(mode,version) in enumerate([('default','C3'),('mainland','06-A')]):
        x=.04+.476*k
        data=ref if k else read(seed,mode)
        row=records[seed][mode]
        status='допуск' if row['status']=='accepted' else 'только строгий экспорт' if row['strict'] else 'отказ экспорта'
        text(x,.818,version+'    /    '+status,13,'bold',teal if status=='допуск' else rust)
        text(x+.44,.818,'море  '+format(row['datum'],'.5f'),10,ha='right')
        image(x,.48,.44,field(data,'signed'))
        bodies=row['metrics']['bodies']
        iou=max([p['iou64'] for p in row['metrics']['pairs']],default=None)
        text(x,.454,'Площадь  '+'  ·  '.join(str(b['area']) for b in bodies)+'      /      вытянутость  '+'  ·  '.join('%.2f'%b['elongation'] for b in bodies),10,'bold')
        text(x,.431,'Макс. IoU  '+('%.3f'%iou if iou else 'нет пары')+f"      /      горы  {row['mountains']}     проходы  {row['passages']}     острова в общем море  {row['islandCapacity']}",10)
        network(image(x,.088,.44,field(data,'uplift'),(0,.7)),data['fields'],ref['fields'])
    text(.04,.062,'Высота V1 — шкала на с. 9. Внизу — поднятие 0 … 0,70 (от тёмного к светлому), голубые контакты, белые скорости ×13. Сетка 256 × 128.',10)
    done()

def grid_panel(x,y,w,data,label,scale,cmap='magma'):
    text(x,y+w*14/19+.009,label,10,'bold')
    image(x,y,w,data,scale,cmap)

def stages(seed):
    page('ПЕРЕДАЧА ФОРМЫ     /     '+seed,'Где расходятся поля',
        'По два столбца на стадию. Слева C3, справа 06-A. Ложе и материал совпадают. Диапазон каждой пары фиксирован.')
    data=[read(seed,m) for m in ('default','mainland')]
    charts=[('initial','Ложе   −1 … 0',(-1,0),'viridis'),('crust','Материал q   0 … 1',(0,1),'viridis'),
            ('subsidence','Опускание   0 … 0,7',(0,.7),'magma'),('fracture','Разломы   0 … 0,7',(0,.7),'magma'),
            ('pressure','Давление плит   0 … 0,7',(0,.7),'magma'),('mass','Базовая масса   0 … 0,6',(0,.6),'viridis'),
            ('responded','Ложе после отклика   0 … 0,5',(0,.5),'viridis'),('volcanic','Вулканизм   0 … 0,25',(0,.25),'magma')]
    for j,(name,title,scale,cmap) in enumerate(charts):
        for i,d in enumerate(data):
            grid_panel(.04+(2*(j%2)+i)*.234,.661-.199*(j//2),.218,field(d,name),
                       ['C3    ','06-A    '][i]+title,scale,cmap)
    text(.04,.044,'Шкалы возрастают от тёмного к светлому. Показаны вычислительные состояния одной поверхности, без датировки геологических эпох.',10)
    done()

def controls(seed):
    page('ВМЕШАТЕЛЬСТВА     /     '+seed,'Один изменённый вход на сравнение',
        'Вверху два способа размещения нагрузки при двух законах отклика. Внизу — движение плиты и каналы рельефа.')
    cases=[('default','span','Ближайшая точка'),('finiteAxis','mainland','Конечная нагрузка'),
           ('motion','aligned','Скорость 04 = '+('08' if seed==focus[0] else '05')),
           ('default-upliftField','mainland-upliftField','Среднее поднятие'),
           ('default-platePressureField','mainland-platePressureField','Среднее давление')]
    for j,(a,b,title) in enumerate(cases):
        x=.04+(j-2)*.312
        y=.562 if j<2 else .217
        if j>=2: text(x,y+.248,title,13,'bold',teal)
        for i,mode in enumerate((a,b)):
            xx=x+i*.15
            yy=y
            if j<2:
                xx=.04+j*.472+i*.228
                if i==0: text(xx,y+.248,title,13,'bold',teal)
            w=.218 if j<2 else .144
            if j>=2:
                xx=.04+(j-2)*.312+i*.15
            text(xx,yy+(.214 if j<2 else .16),('Центры' if i==0 else 'Контакты'),10,'bold')
            image(xx,yy+.04,w,field(read(seed,mode),'signed'))
            row=records[seed][mode]
            areas=' · '.join(str(b['area']) for b in row['metrics']['bodies'])
            text(xx,yy+.011,areas,10,'bold')
            text(xx,yy-.012,'экспорт' if row['strict'] else 'отказ экспорта',9,color=teal if row['strict'] else rust)
    text(.04,.149,'Числа под картами — площади компонент от 819 клеток. В нижнем ряду исходные версии C3 и 06-A меняются по одному входу.',11)
    text(.04,.122,'Среднее поле подано только на вход рельефа. При изменении скорости пересчитаны все контакты плиты 04. Сравнение внутри ряда в одном масштабе.',10)
    key(.076)
    done()

def detail(seed):
    page('ПРОВЕРКА МАСШТАБА     /     '+seed,'Абразия и региональная сетка',
        'Слева и справа исходное разрешение 256 × 128. Нижние окна показаны при одном увеличении, по восемь интервалов на клетку.')
    for i,mode in enumerate(('default','mainland')):
        d=read(seed,mode)
        row=records[seed][mode]
        x=.04+i*.476
        grid=row['regional']
        ox,oy=grid['originX'],grid['originY']
        name=['C3','06-A'][i]
        text(x,.811,name+'   /   до абразии',12,'bold')
        text(x+.23,.811,'После абразии',12,'bold')
        image(x,.637,.21,field(d,'preMarine'))
        ax=image(x+.23,.637,.21,field(d,'signed'))
        ax.add_patch(Rectangle((ox,oy),(grid['width']-1)/8,(grid['height']-1)/8,
                               fill=False,ec='white',lw=1))
        text(x,.605,f"Сменили знак  {row['marineSignChanges']}     /     изменили высоту  {row['marineHeightChanges']}",11,'bold')
        text(x,.572,f"Окно от ({ox}, {oy})    •    {grid['width']} × {grid['height']} узлов",11)
        width=.435*grid['width']/1130
        height=width*14/9.5*grid['height']/grid['width']
        image(x+.218-width/2,.345-height/2,width,np.array(d['regional']).reshape(grid['height'],grid['width']),h=height)
        text(x,.119,f"Несовпадения знака на общих узлах   {grid['signDifference']} / {grid['anchors']}",11,'bold',teal)
    key(.076)
    done()

def silhouettes():
    from forms import aligned,measure
    page('СОПОСТАВЛЕНИЕ     /     4 МИРА','Сходство после выравнивания',
         'Для каждой версии взята пара с наибольшим IoU. Центры совмещены, площадь нормирована, главные оси горизонтальны.')
    for j,seed in enumerate(list(records)[:4]):
        x=.04+.233*j
        text(x,.798,seed,13,'bold')
        for k,mode in enumerate(('default','mainland')):
            row=records[seed][mode]
            y=.545-.326*k
            bodies=measure(field(read(seed,mode),'signed')>0)
            shapes=[aligned(b,64) for b in bodies]
            if len(shapes)>1:
                pair=max(row['metrics']['pairs'],key=lambda t:t['iou64'])
                a,b=[next(s for s,(m,_) in zip(shapes,bodies) if m['anchor']==id) for id in pair['anchors']]
                rev={-v for v in b}
                if len(a&b)<len(a&rev): b=rev
                title='IoU  %.3f'%pair['iou64']
            else:
                a,b=shapes[0],set()
                title='один материк'
            raster=np.zeros((161,301),int)
            for bit,pts in enumerate((a,b)):
                idx=np.array(list(pts),dtype=int)
                u=(idx+32768)//65536
                v=idx-u*65536
                assert max(abs(u),default=0)<=150 and max(abs(v),default=0)<=80
                raster[80+v,150+u]+=1<<bit
            image(x,y,.218,raster,(0,3),ListedColormap(['#e4e9e9',blue,'#ed9848','#153336']))
            text(x,y-.025,['C3','06-A'][k]+'    /    '+title,12,'bold',[blue,rust][k])
            text(x,y-.056,'Площади  '+' · '.join(str(m['area']) for m,_ in bodies
                 if not b or m['anchor'] in pair['anchors']),10)
    text(.04,.119,'Синий и оранжевый — участки одного тела, тёмный — общие клетки. Разрешён поворот на 180°. Отражение и растяжение по одной оси исключены.',11)
    text(.04,.081,'Единица площади представлена примерно 64 × 64 отсчётами. Для одиночного тела пересечение не определено.',11)
    done()

def stats():
    with gzip.open(here/'measurements.jsonl.gz') as f:
        rows=[json.loads(line) for line in f]
    v=json.loads((here/'verification.json').read_text())
    page('ПАРНЫЕ НАБЛЮДЕНИЯ     /     413 + 16','Форма и допуск измеряются раздельно',
         'Линии показывают накопленную долю наблюдений на прежних 413 входах. Новая выборка приведена отдельно внизу.')
    series=[rows[:826:2],rows[1:826:2]]
    for j,title in enumerate(['Вытянутость тел','Доля прямых окон, 12 клеток','Максимальный IoU в мире']):
        x=.04+.314*j
        text(x,.80,title,13,'bold')
        ax=fig.add_axes([x+.027,.46,.245,.31],facecolor=paper)
        for i,col in enumerate((blue,rust)):
            if j<2: a=[b[['elongation','straight12'][j]] for r in series[i] for b in r['bodies']]
            else: a=[max(p['iou64'] for p in r['pairs']) for r in series[i] if r['pairs']]
            ax.step(sorted(a),np.arange(1,len(a)+1)/len(a),where='post',color=col,lw=2.2)
            text(x,.389-.028*i,['C3','06-A'][i]+f'     n = {len(a)}     медиана {np.median(a):.3f}',11,'bold',col)
        ax.set_ylim(0,1.02)
        ax.tick_params(labelsize=9)
        ax.grid(axis='y',alpha=.2)
        ax.spines[['right','top']].set_visible(False)
    text(.04,.299,'Выборка   /   версия',11,'bold')
    for x,label in zip([.28,.45,.60,.77],['Экспорт','География','Оба условия','Миры с парой']):
        text(x,.299,label,11,'bold')
    for i,(sample,model) in enumerate([('prior','c3'),('prior','finite'),('fresh','c3'),('fresh','finite')]):
        r=v[sample][model]
        y=.26-i*.037
        name=['Прежние','Новые'][i//2]+'     /     '+['C3','06-A'][i%2]
        text(.04,y,name,11,'bold',[blue,rust][i%2])
        for x,value in zip([.28,.45,.60,.77],[r['strict'],r['geography'],r['status'].get('accepted',0),r['worldsWithPairs']]):
            text(x,y,f"{value} / {r['n']}",11)
    text(.04,.079,'Сравнение IoU исключает миры без пары. Исчезновение второго материка никогда не записывается как нулевое сходство.',11)
    done()

num=0
with PdfPages(here/'atlas.pdf',metadata=dict(Title='Paths / 06-A. Геометрия материков',CreationDate=None,ModDate=None)) as pdf:
    for i,seed in enumerate(records): pair(seed,i)
    for seed in focus:
        stages(seed)
        controls(seed)
        detail(seed)
    silhouettes()
    if (here/'verification.json').exists(): stats()
