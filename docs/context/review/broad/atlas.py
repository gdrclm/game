"""Render unmodified macro fields. No interpolation between cells."""
import json,sys
from pathlib import Path
import numpy as np
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap,ListedColormap,BoundaryNorm
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle
from measure import out,sources,zones

root=Path(sys.argv[1])
rows=json.loads((out/'sources.json').read_text())['worlds']
ink='#112d40'
mute='#486476'
teal='#006966'
red='#a93f1c'
paper='#faf9f5'
plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'text.color':ink,
    'axes.labelcolor':ink,'xtick.color':ink,'ytick.color':ink})
xs=[.035,.352,.669]
width=.296
div=LinearSegmentedColormap.from_list('delta',['#143259','#117ca0','#a4dbdf','#fcf5e8','#efc17d','#ca5d32','#712232'])
mat=LinearSegmentedColormap.from_list('material',['#194977','#60aabd','#f1efe1','#c2ad71','#694624'])
sea=ListedColormap(['#12365a','#1b6080','#31899d','#91cad0','#f6dd9c','#96af63','#558059','#925533'])
def depth():
    return sea,BoundaryNorm([-2,-.12,-.08,-.04,np.nextafter(0.,1.),.02,.06,.12,2],sea.N)
def text(x,y,s,size=11,bold=False,c=ink,**kw):
    fig.text(x,y,s,fontsize=size,weight='bold' if bold else 'normal',color=c,**kw)
def page(tag,title,desc):
    global fig
    fig=plt.figure(figsize=(16,11.4),facecolor=paper)
    text(.035,.954,'PATHS     /     06-A2-B          •          '+tag,11,True,teal)
    text(.966,.954,f'{num:02d}   /   09',11,True,teal,ha='right')
    text(.035,.891,title,23,True)
    text(.035,.855,desc,12,c=mute)
def finish():
    text(.035,.021,'WORLDGEN V1      /      bc2e718      •      256 × 128      •      Условные высоты V1      •      Без подбора seed',10,True,teal)
    text(.966,.021,'Диагностика до абразии',10,True,teal,ha='right')
    pdf.savefig(fig)
    plt.close(fig)
def panel(i,j,a,caption,cmap,limit=None):
    x=xs[j]
    y=.592-.254*i
    text(x,y+.217,caption,11,True)
    ax=fig.add_axes([x,y,width,width*8/11.4])
    if limit is None:
        cm,norm=cmap
        ax.imshow(a,cmap=cm,norm=norm,interpolation='nearest')
    else:
        ax.imshow(a,cmap=cmap,vmin=limit[0],vmax=limit[1],interpolation='nearest')
    ax.set_axis_off()
    return ax
def legend():
    text(.035,.054,'Относительно воды',10,True)
    x=.185
    for j,c in enumerate(sea.colors):
        fig.add_artist(Rectangle((x+.087*j,.056),.087,.012,color=c,linewidth=0))
    for j,s in enumerate(['−0,12','−0,08','−0,04','0','0,02','0,06','0,12']):
        text(x+.087*(j+1),.041,s,9,ha='center')
    text(.965,.054,'суша > 0',10,True,ha='right')
def fmt(x):
    return f'{x:.4f}'.replace('.',',')
def details(r):
    seed=r['seed']
    trace,a=sources(root,seed)
    assert trace['arrays']==r['arrays']
    st=r['states']
    y=a('111-Y')
    quiet=a('110-Y')
    active=st['111']
    bare=st['110']
    group='АВТОРСКИЙ АТЛАС' if seed in [w['seed'] for w in rows[:4]] else 'ВНУТРЕННИЙ КОНТРОЛЬ'
    page(group+'     /     '+str(seed),'Как меняется основание при тех же плитах и запасе воды',
        f'06-A2    •    Запас {fmt(r["inventory"]["equivalentDepth"])}    •    Максимум фона ниже уровня на {fmt(-bare["headroom"])}    •    Вне прямого следа до вулканизма сухих клеток {r["zones"]["outside"]["abovePre"]}')
    panel(0,0,a('z'),'Исходное ложе z     /     −1 … 0','viridis',(-1,0))
    ax=panel(0,1,a('q'),'Материал q     /     океанический → континентальный',mat,(0,1))
    for p in trace['primary']['plates']:
        k=p['plateClass']
        ax.scatter(p['seedPoint']['x'],p['seedPoint']['y'],marker='x' if k=='mixed' else 'o',
            s=27,color='black' if k=='mixed' else 'white',lw=1)
    panel(0,2,a('111-M'),'Базовая масса M     /     0 … 0,6','magma',(0,.6))
    panel(1,0,quiet,'Фон без нагрузки Y₀     /     0,08 … 0,16','viridis',(.08,.16))
    panel(1,1,y-quiet,'Переданный эффект Y − Y₀     /     ±0,32',div,(-.32,.32))
    panel(1,2,a('111-qEffect')*1e6,'Обмен материала × 10⁶     /     ±60',div,(-60,60))
    panel(2,0,quiet-bare['h0'],'Фон относительно своего уровня',depth())
    ax=panel(2,1,y-active['h0'],'С нагрузкой     /     белая граница прямого следа',depth())
    ax.contour(zones(trace,a)['direct'],[.5],colors='white',linewidths=.45)
    panel(2,2,a('111-Z')-active['h'],'После вулканизма     /     перед абразией',depth())
    legend()
    finish()
def compare(group):
    page('СОПОСТАВЛЕНИЕ     /     '+('I' if num==8 else 'II'),'Высота дна до вулканизма в трёх версиях',
         'Один seed в строке. Ноль — уровень заполнения данного ложа при общем запасе. В подписях указаны площади крупных тел от 819 клеток.')
    for i,r in enumerate(group):
        trace,a=sources(root,r['seed'])
        for j,(name,key) in enumerate([('C3','default'),('06-A','mainland'),('06-A2','111')]):
            s=r['states'][key]
            sizes=' · '.join(map(str,s['pre']['major'])) or 'нет крупных тел'
            panel(i,j,a(key+'-Y')-s['h0'],f'{r["seed"]}     /     {name}     /     {sizes}',depth())
    legend()
    finish()
def overview():
    page('ПОДВОДНОЕ ОСНОВАНИЕ','Широкая структура есть. Её перепада недостаточно для выхода суши.',
        'Шесть миров 06-A2. Слева — поверхность без передачи контактных сил до вулканизма. Справа — разложение длинных волн исходного расчёта.')
    ax=fig.add_axes([.138,.356,.362,.405],facecolor=paper)
    ax.set_title('Высоты относительно среднего по карте',loc='left',size=13,pad=14,color=ink,weight='bold')
    ax.axvline(0,color='#9bafad',lw=.8)
    for i,r in enumerate(rows):
        s=r['states']['110']
        lo,hi=s['Ymin']-s['Ymean'],s['heightAboveMean']
        w=r['inventory']['equivalentDepth']
        ax.plot([lo,hi],[i,i],color=teal,lw=8,solid_capstyle='round')
        ax.plot([hi+.003,w],[i,i],color=mute,lw=.9,ls=':')
        ax.plot(w,i,'|',markersize=18,mew=3,color=red)
    ax.set(ylim=(5.6,-.6),xlim=(-.05,.105),yticks=range(6),yticklabels=[str(r['seed']) for r in rows])
    ax.set_xticks([-.04,0,.04,.08,.10],['−0,04','0','0,04','0,08','0,10'])
    ax.tick_params(length=0,pad=8,labelsize=11)
    for spine in ax.spines.values():spine.set_visible(False)
    text(.035,.276,'●   Размах высот фона',12,True,teal)
    text(.292,.276,'│   Уровень воды',12,True,red)
    text(.55,.78,'Проекция контактного вклада',14,True)
    text(.55,.74,'Медиана по мирам. Длина волны в макроклетках.',11,c=mute)
    for j,(label,x) in enumerate([('Длина волны',.55),('Масса M',.731),('Высота Y',.864)]):
        text(x,.675,label,11,True,teal)
    for i,w in enumerate(['16','32','64']):
        y=.61-.065*i
        text(.55,y,'≥ '+w,14,True)
        for key,x in [('M',.731),('Y',.864)]:
            v=np.median([r['attribution'][key][w]['contacts'] for r in rows])
            text(x,y,fmt(v),14,True)
    text(.55,.396,'Проекция учитывает знак и взаимодействие входов.',11,c=mute)
    text(.55,.36,'Это не доля площади и не вероятность допуска.',11,c=mute)
    text(.55,.276,'0 из 114 675 клеток',17,True,teal)
    text(.55,.237,'вне прямого следа поднялись над водой до вулканизма.',11,c=mute)
    text(.035,.156,'Как читать карты',14,True)
    text(.035,.115,'Страницы 2–7 показывают отдельные входы и эффекты. Белые точки — опоры материала, кресты — смешанные плиты.',11)
    text(.035,.079,'В средней строке шкалы различаются. Красный означает подъём, синий — понижение. На страницах 8–9 шкала высот общая.',11)
    finish()
with PdfPages(out/'atlas.pdf',metadata={'Title':'Paths · 06-A2-B · Подводное основание','CreationDate':None}) as pdf:
    num=1
    overview()
    for num,r in enumerate(rows,2): details(r)
    for num,group in enumerate([rows[:3],rows[3:]],8): compare(group)
