"""Small fixed-scale plates, no resampling of modeled data before classification."""
from pathlib import Path
import sys
import json
import numpy as np
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import LinearSegmentedColormap as Palette
from results import load, HERE, BASE, SLIP, AXIS, conditions
import pymupdf
from PIL import Image

D = Path(sys.argv[1])
data = json.loads((D/'results.json').read_bytes())
ledger = json.loads((HERE/'lineage.json').read_bytes())
ink, gray, sea = '#122d41','#395366','#c8d8dd'
mpl.rcParams.update({'font.family':'DejaVu Sans','text.color':ink,'pdf.fonttype':42})
terrain = Palette.from_list('bed',[(0,'#071a35'),(.35,'#155780'),(.49999,'#8bd3e6'),
    (.5,'#b3d58f'),(.62,'#ead281'),(.78,'#b66746'),(1,'#faf6fa')],N=512)
moist = Palette.from_list('wet',['#b26436','#efd398','#d6e8ac','#00877b','#0c4167'])
def page(n, title, caption):
    fig = plt.figure(figsize=(14,9),facecolor='#f6f7f4')
    fig.text(.045,.94,'PATHS     /     06-A2-L     •     ПРОИСХОЖДЕНИЕ И СРЕДА',fontsize=11,color='#087776',weight='bold')
    fig.text(.954,.94,f'{n:02}    /    06',ha='right',weight='bold')
    fig.text(.045,.875,title,fontsize=20,weight='bold')
    fig.text(.045,.834,caption,fontsize=11,color=gray)
    return fig

def panel(j,title,a,cmap=None,scale=(0,1),aspect='equal'):
    ax=fig.add_axes([.045+.313*(j%3),.544-.318*(j//3),.284,.22])
    ax.set_title(title,loc='left',fontsize=11,pad=7,weight='bold')
    ax.imshow(a,cmap=cmap,interpolation='nearest',vmin=scale[0],vmax=scale[1],aspect=aspect)
    ax.set_axis_off()
    return ax

def finish(*lines):
    for i,line in enumerate(lines):
        fig.text(.045,.154-.042*i,line,fontsize=10,color=gray if i else ink,weight='normal' if i else 'bold')
    pdf.savefig(fig,dpi=205)
    plt.close(fig)

def grid(a):
    return np.asarray(a).reshape(128,256)

def substrate(i,kind):
    a = np.load(D/f"{ledger[i]['seed']}-origin.npz")
    return a['layer'][a[kind]][:,:,::2].sum(2)

def signed(j,title,a):
    return panel(j,title,grid(a),terrain,(-.45,.45))

def field(n,key):
    return grid(n['fields'][key+'Field']['values'])

with PdfPages(D/'atlas.pdf',metadata={'CreationDate':None,'ModDate':None}) as pdf:
    for i,row in enumerate(data['pairs']):
        world = row['integrated']
        seed = world['seed']
        a,b = [load(D,k,i,'field') for k in (BASE,SLIP)]
        m,n = [load(D,SLIP,i,k) for k in ('maps','natural')]
        w = world['conditions']
        flags = ['Строгий экспорт прошёл', 'Отказ Phase 2  ·  избыток восстановления',
                 'Отказ Phase 1  ·  один материк, нет горной системы',
                 'Отказ Phase 1  ·  недостаточно материков и опоры']
        fig=page(i+1,f'{seed}    /    {flags[i]}',
            f"256 × 128    •    {ledger[i]['checks']['reservoirs']} источников    •    "
            f"{world['seafloor']['land']} клеток суши    •    {world['rivers']} бассейнов    •    "
            f"{world['admission']['connected']} связанных островов    •    {world['routes']} маршрутов")
        panel(0,'01    Мощность до сдвига, 0–60 км',substrate(i,'base'),'magma',(0,60),2)
        panel(1,'02    Мощность после сдвига',substrate(i,'slip'),'magma',(0,60),2)
        signed(2,'03    Равновесие без текущей нагрузки',b['bed'])
        signed(3,'04    Итоговая поверхность',m['final'])
        land = grid(m['final'])>0
        for j,key,cm,title in [(4,'temperatureColdLoad','RdYlBu_r','05    Холод → тепло'),
                               (5,'wetness',moist,'06    Сухо → влажно')]:
            c=mpl.colormaps[cm].copy() if isinstance(cm,str) else cm.copy()
            c.set_bad(sea)
            ax=panel(j,title,np.where(land,field(n,key),np.nan),c)
            if j==5:
                y,x=np.where(grid(conditions(m,n)["warmHumid"]))
                ax.scatter(x,y,s=12,facecolors="none",edgecolors=ink,lw=.55)
                ax.set(xlim=(-.5,255.5),ylim=(127.5,-.5))
        y,h,x=ledger[i]['checks']['slip']
        finish(f"Сдвиг по X {x:+} клетки в строках {y}–{y+h-1}. До абразии статус суша/вода различается в {row['change']['shore']} клетках пары.",
               f"Холодных долин {w['coldValley']}. Тёплых влажных клеток {w['warmHumid']}, из них тропических {w['tropicalHumid']}. Снег и лес не измерены.",
               '01–02  тёмное → светлое     •     03–04  −0,45…+0,45 V, вода синяя     •     05–06  0…1, вода серая, круги на 06 — тёплые влажные клетки')
    fig=page(5,'2027808484    /    Разделение одного источника',
             'Общий корень 26284, материал G1. Цветные участки показывают положение его вещества независимо от уровня воды.')
    a=np.load(D/'2027808484-origin.npz')
    root=26284
    masks=[a['roots'][a[k]]==root for k in ['base','slip']]
    y,x=np.where(masks[0]|masks[1])
    y0,x0=int(np.median(y))-8,int(np.median(x))-32
    for j,k in enumerate(['base','slip']):
        v=mpl.colormaps['Greys'](substrate(0,k)/70)
        v[masks[j]]=[.88,.26,.06,1.]
        panel(j,['01    До переноса, площадь 33','02    После, части 15 и 18'][j],v[y0:y0+16,x0:x0+64],aspect=2)
    b,c = [load(D,k,0,'maps') for k in (BASE,SLIP)]
    signed(2,'03    Итог без сдвига',b['final'])
    signed(3,'04    Итог со сдвигом',c['final'])
    panel(4,'05    Смена знака высоты', (grid(c['final'])>0).astype(int)-(grid(b['final'])>0).astype(int),
          'RdBu_r',(-1,1))
    u,v = [load(D,k,0,'natural') for k in (BASE,SLIP)]
    panel(5,'06    Изменение влажности',field(v,'wetness')-field(u,'wetness'),'BrBG',(-.5,.5))
    finish('Две половины в клетке 26140 занимают по 50% площади. Доли массы двух разных источников равны 16,53% и 83,47%.',
           '01–02  фрагмент 32 × 16 клеток     •     03–04  ±0,45 V     •     05  выход суши красным, затопление синим     •     06  ±0,5',
           'Вмешательство действует на всю полосу. Разница поверхностей включает все перемещённые источники и пересчёт воды.')
    fig=page(6,'2027808484    /    Изменчивость среды +0,10',
             'Одинаковые 14 подсемян, состав, движение плит и запас воды. Для каждой карты разности вычтен исходный расчёт.')
    a,b = [load(D,k,0,'natural') for k in (SLIP,AXIS)]
    panel(0,'01    Штормовое поле, Δ до 0,013',field(b,'stormCorridor')-field(a,'stormCorridor'),'Blues',(0,.013))
    panel(1,'02    Сезонность, Δ до ±0,0012',field(b,'seasonality')-field(a,'seasonality'),'PuOr',(-.0012,.0012))
    panel(2,'03    Влажность, Δ = 0',field(b,'wetness')-field(a,'wetness'),'BrBG',(-.5,.5))
    rows,cols=553,609
    orig,alt=[np.fromfile(D/z/'i/2027808484.f32','<f4').reshape(rows,cols) for z in (SLIP,AXIS)]
    flips=(orig>0)!=(alt>0)
    y,x=np.where(flips)
    for j,z in enumerate([orig,alt]):
        y0,x0=np.clip(y[0]-25,0,rows-50),np.clip(x[0]-50,0,cols-100)
        ax=panel(3+j,['04    Берег до вмешательства','05    Тот же участок после'][j],(z>0)[y0:y0+50,x0:x0+100],
            Palette.from_list('water',['#24577b','#dace93']))
        ax.scatter(x-x0,y-y0,facecolors='none',edgecolors='#f94622',s=110)
        ax.set(xlim=(-.5,99.5),ylim=(49.5,-.5))
    panel(5,'06    Накопление стока, 0–3',grid(b['drainage']['runoffPotentialByCell']),'viridis',(0,3))
    finish('Ни одна макроклетка не сменила знак. В региональном растре изменились 3 из 336 777 точек. Показан один участок.',
           '04–05  фрагмент 100 × 50 узлов, вода синяя, изменение обведено     •     06  потенциал по влажности, не расход в м³/с',
           'Совпала 1 из 10 морских траекторий. Из 282 общих записей Phase 2 изменились 234 набора давления и 246 наборов ритмов.')

doc=pymupdf.open(D/'atlas.pdf')
assert len(doc)==6
sheet=Image.new('RGB',(1400,1350),'white')
for i,page in enumerate(doc):
    for block in page.get_text('blocks'):
        assert block[0]>=0 and block[2]<=page.rect.width and block[3]<=page.rect.height,block[:4]
    pix=page.get_pixmap(matrix=pymupdf.Matrix(50/72,50/72))
    sheet.paste(Image.frombytes('RGB',(pix.width,pix.height),pix.samples),(i%2*700,i//2*450))
sheet.save(D/'pages.jpg',quality=92)
