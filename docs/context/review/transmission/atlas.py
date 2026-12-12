"""Actual signed maps and fixed-source contrasts. python atlas.py RAW"""
from ledger import out,models,array,samples,final,measure
import numpy as np
import gzip,json
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import ListedColormap,BoundaryNorm
from matplotlib.patches import Rectangle

records={(r['seed'],r['model']):r for r in map(json.loads,gzip.open(out/'interventions.jsonl.gz'))}
ink='#152f42'
teal='#126b66'
rust='#a44523'
paper='#faf9f4'
blue='#236585'
plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'text.color':ink,
                     'axes.labelcolor':ink,'pdf.compression':9,'axes.edgecolor':ink})
colors=ListedColormap(['#103755','#164f70','#28789a','#77b4c3','#eece94','#bcc585','#7aa271','#577f61','#755843'])
bounds=BoundaryNorm([-2,-.09,-.04,-.01,np.nextafter(0.,1.),.01,.04,.08,.15,2],colors.N)
names=['C3   /   центры плит','06-A   /   конечный контакт','06-A2   /   локальная сила']
xs=[.035,.353,.671]
w=.293
def text(x,y,value,size=11,weight='normal',color=ink,**kw):
    fig.text(x,y,value,size=size,weight=weight,color=color,**kw)
def page(part,title,sub):
    global fig,num
    num+=1
    fig=plt.figure(figsize=(15,10.8),facecolor=paper)
    text(.035,.954,'PATHS     /     06-A2      •      '+part,11,'bold',teal)
    text(.965,.954,f'{num:02d}',12,'bold',ha='right')
    text(.035,.902,title,23,'bold')
    text(.035,.868,sub,12)
    text(.035,.018,'worldgen-v1-c3       /       worldgen-v1-06a-finite-contact       /       worldgen-v1-06a2-ridge-load        •        bc2e718       •       256 × 128',10,'bold',teal)
def done():
    pdf.savefig(fig)
    plt.close(fig)
def image(x,y,z,lim=None,cmap='magma'):
    ax=fig.add_axes([x,y,w,w*15/21.6])
    ax.set_axis_off()
    limits=dict(norm=bounds,cmap=colors) if lim is None else dict(cmap=cmap,vmin=lim[0],vmax=lim[1])
    ax.imshow(z,interpolation='none',**limits)
    return ax
def legend(y):
    text(.035,y,'Высота V1',10,'bold')
    for i,c in enumerate(colors.colors):
        x=.126+i*.09
        fig.add_artist(Rectangle((x,y-.001),.087,.014,color=c))
        if i: text(x-.002,y-.019,['','−0,09','−0,04','−0,01','0','0,01','0,04','0,08','0,15'][i],9,ha='center')
def heads():
    for x,name in zip(xs,names):text(x,.817,name,13,'bold',teal)
def maps(group,title,sub,items,note):
    page(group,title,sub)
    heads()
    for i,(seed,y) in enumerate(zip(items,[.572,.272])):
        for j,(x,model) in enumerate(zip(xs,models)):
            r=records[seed,model]
            z=final(seed,model)
            ax=image(x,y,z)
            if group=='ВНУТРЕННИЕ ТЕЛА':
                for b,mask in measure(z>0):
                    if not b['border']:
                        ax.contour(mask.astype(int),levels=[.5],colors='white',linewidths=1)
            text(x+.006,y+.179,str(seed),10,'bold','white',bbox=dict(facecolor=ink,edgecolor='none',pad=2))
            status='допуск' if r['status']=='accepted' else 'только экспорт' if r['strict'] else 'отказ экспорта'
            text(x,y-.023,status,11,'bold',teal if r['eligible'] and r['strict'] else rust)
            n=len(r['bodyEffects'])
            text(x+w,y-.023,f"Тел от 819    {n}",10,'bold',ha='right')
            text(x,y-.047,f"Крупнейшее   {r['largest']}     /     суша   {r['land']}     /     горы   {len(r['admission']['mountains'])}",10)
    if len(items)==1:
        text(.035,.426,'Куда исчезли крупные тела',16,'bold')
        text(.035,.376,'В эксперименте осталось 1 305 сухих клеток. Самая большая связная компонента занимает 579 клеток.',13)
        text(.035,.333,'Сравнение пары не определено. Малые тела сохранены и продолжают участвовать в измерении морской связности.',13)
    text(.035,.147,note,11,'bold')
    legend(.084)
    done()
def fields(seed):
    page('ПЕРЕДАЧА НАГРУЗКИ    /    '+str(seed),'Как направление превращалось в полосу давления',
        'Верхний ряд — величина, прочитанная потребителями хребта. Внизу виден результат повторного прохождения через базовую массу.')
    heads()
    for j,(x,m) in enumerate(zip(xs,models)):
        for y,key,title,hi in [(.586,'load' if j==2 else 'unit','Вход хребта',1),(.332,'pressure','Тектоническое давление',.65),(.078,'mass','Базовая масса',.60)]:
            image(x,y,array(seed,m,key),(0,hi))
            text(x,y-.021,f'{title}    /    0 … {hi:g}',10,'bold')
    done()
def contrast(seed):
    page('КОНТРФАКТУАЛЫ    /    '+str(seed),'Какая структура передаётся от подводного ложа',
         'Один seed и один запас воды. Верхний ряд показывает исходное ложе. Два нижних — разность высот после отклика коры до вулканизма.')
    heads()
    for x,m in zip(xs,models):
        base=array(seed,m,'responded')
        image(x,.586,array(seed,m,'initial'),(-1,0),'viridis')
        text(x,.564,'Исходное ложе   /   −1 … 0',10,'bold')
        for y,key,name,lim in [(.332,'bed','Контраст ложа',.015),(.078,'R','Сила хребта',.20)]:
            change=base-array(seed,m,key+'-bed')
            image(x,y,change,(-lim,lim),'RdBu_r')
            text(x,y-.021,f"{name}   /   ±{lim:g}     RMS   {np.sqrt(np.mean(change**2)):.5f}",10,'bold')
    text(.964,.018,'Красный — выше при включённом входе',9,ha='right')
    done()
def profile(seed):
    page('ЛОКАЛЬНЫЙ РАЗРЕЗ    /    '+str(seed),'Одинаковая геометрия, разная передача силы',
         'Через пик локальной нагрузки проведён горизонтальный разрез. Сравнение 06-A с 06-A2 при одних и тех же плитах и ядре.')
    a,b=models[1:]
    load=array(seed,a,'load')
    y,x=np.unravel_index(load.argmax(),load.shape)
    for i,(key,title) in enumerate([('unit','Числовой вход хребта'),('pressure','Тектоническое давление'),('preMarine','Высота относительно моря')]):
        ypos=.615-.245*i
        ax=fig.add_axes([.075,ypos,.55,.175],facecolor=paper)
        for m,color,label in [(a,blue,'06-A'),(b,rust,'06-A2')]:
            z=array(seed,m,'load' if key=='unit' and m==b else key)
            ax.plot(z[y],color=color,lw=1.8,label=label)
        ax.axhline(0,color=ink,lw=.6)
        ax.set_xlim(0,255)
        ax.grid(axis='y',alpha=.25)
        ax.tick_params(labelsize=9)
        ax.spines[['right','top']].set_visible(False)
        ax.set_title(title,loc='left',size=11,weight='bold',color=ink)
        if i==0:ax.legend(loc='upper right',ncol=2,fontsize=9)
        if i==2:ax.set_xlabel('Столбец макросетки',size=10)
        right=image(.671,ypos-.01,array(seed,b,'load' if key=='unit' else key),
                    None if i==2 else (0,1 if i==0 else .65))
        right.axhline(y,color='white',lw=1,ls='--')
    text(.035,.052,f'Справа — 06-A2, строка {y} отмечена пунктиром. Высота показана до абразии. Сравнение не требует совмещения береговых линий.',11)
    done()
num=0
with PdfPages(out/'atlas.pdf',metadata={'Title':'Paths · 06-A2 · Передача рельефа','CreationDate':None,'ModDate':None}) as pdf:
    maps('АВТОРСКИЙ АТЛАС    /    1','Одно направление не задаёт величину поднятия',
        'Сравнивайте средний и правый столбцы для эффекта нагрузки. Левый показывает каноническую географию.',
        samples['atlas'][:2],'Оба мира теряют допуск. У 1168653571 в 06-A2 исчезает и обязательная горная система.')
    maps('АВТОРСКИЙ АТЛАС    /    2','Что осталось от угловатого и вытянутого поясов',
        'После передачи локальной силы два крупных тела сохраняются только на первой карте. Оба теряют необходимую опору.',
        samples['atlas'][2:],'1541067307 проходит строгий экспорт. Доля связной опоры в каждом из двух тел ниже 50%.')
    maps('ПРЕЖНИЕ ОТКАЗЫ','Отказы видны на исходном seed',
        'При смене физической версии одна и та же карта запроса может нарушать разные условия. Все пороги сохранены.',
        samples['rejected'][:2],'На 3224355349 в C3 отказывает полезность проходов. В обеих экспериментальных версиях недостаёт материков.')
    maps('ПРЕЖНИЕ ОТКАЗЫ','Площадь суши и связность',
        '2546155002 — прежний отрицательный контроль. Величина крупнейшего тела рассчитана и ниже порога 819.',
        samples['rejected'][2:],'В 06-A достижимы 27 подходящих островов в одном море. В 06-A2 их 61, но допуск по материкам утрачен.')
    maps('ВНУТРЕННИЕ ТЕЛА','Соприкосновение с рамкой проверено отдельно',
        'Белой линией выделены тела от 819 клеток без контакта с краем. Миры выбраны по прежним маскам 06-A до эксперимента.',
        samples['interior'],'Внутренняя компонента 06-A есть в обоих мирах. Ни одна из двух не сохраняется в 06-A2 как внутренний материк.')
    maps('НЕЗАВИСИМЫЕ ВХОДЫ    /    1','Два первых диапазона uint32',
        'По одному заранее зафиксированному запросу на четверть диапазона, без поиска замены.',
        samples['fresh'][:2],'Ни одна из двух карт не проходит одновременно строгий экспорт и расширенный географический допуск.')
    maps('НЕЗАВИСИМЫЕ ВХОДЫ    /    2','Два последних диапазона uint32',
        '2451688626 проходит оба условия в C3. Устойчивость оценивается по первому входу, без повторного подбора.',
        samples['fresh'][2:],'У 3406291870 остаётся 673 клетки суши в 06-A2. Крупнейшая компонента занимает 316 клеток.')
    fields(1541067307)
    fields(2027109451)
    contrast(1541067307)
    contrast(64847321)
    profile(1541067307)
