"""Render analytical sections separately from physical diagnostic arrays."""
import json,sys
from hashlib import sha256
from pathlib import Path
import numpy as np
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.backends.backend_pdf import PdfPages

out=Path(__file__).parent
tmp=Path(sys.argv[1])
rows=json.loads((out/'motion.json').read_text())['rows']
checks=json.loads((out/'fixtures.json').read_text())['tests']
def fixture(prefix):
    return next(t['values'] for t in checks if t['name'].startswith(prefix))
ink='#15314a'
teal='#00695e'
rust='#ad4423'
ocean='#356eaa'
paper='#fbfaf6'
cmap=LinearSegmentedColormap.from_list('change',['#162c58','#166c98','#93cbd6','#faf5e8','#f2c07d','#c75432','#682239'])
plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'text.color':ink,
    'axes.labelcolor':ink,'xtick.color':ink,'ytick.color':ink,'axes.edgecolor':ink})
def text(x,y,s,size=11,bold=False,c=ink,**kw):
    fig.text(x,y,s,size=size,weight='bold' if bold else 'normal',color=c,**kw)
def page(i,tag,title,sub):
    global fig
    fig=plt.figure(figsize=(15,10.8),facecolor=paper)
    text(.04,.952,'PATHS     /     06-A2-C     •     '+tag,11,True,teal)
    text(.96,.952,'0'+str(i)+'   /   03',11,True,teal,ha='right')
    text(.04,.887,title,23,True)
    text(.04,.849,sub,12)
def finish():
    text(.04,.022,'ИССЛЕДОВАНИЕ     /     column-balance-lab-v1      •      12.12.2026',10,True,teal)
    text(.96,.022,'Без изменения генератора',10,True,teal,ha='right')
    pdf.savefig(fig)
    plt.close(fig)
def section():
    page(1,'АНАЛИТИЧЕСКИЙ СТЕНД','Одинаковая высота допускает разные столбы',
         'Длина в единицах эталонной толщины. Плотность замещающего слоя равна 4. Все числа на этой странице — тестовые.')
    p=fixture('equal buoyancy')
    ax=fig.add_axes([.09,.17,.35,.55],facecolor=paper)
    for i,c in enumerate(p['sameHeight']):
        top=c['equilibrium']
        bottom=top-c['thickness']
        x=1.6*i
        ax.bar(x,bottom+4,bottom=-4,width=1.24,color='#d9dbdc')
        ax.bar(x,c['thickness'],bottom=bottom,width=1.24,color=[teal,rust][i])
        ax.text(x,(top+bottom)/2,'T = %d\nρ = %d'%(c['thickness'],c['density']),
                ha='center',va='center',color='white',weight='bold',size=12)
        ax.text(x,top+.14,'m = %d'%c['mass'],ha='center',size=11,weight='bold')
    ax.set(ylim=(-4,.7),xticks=[0,1.6],xticklabels=['A','Б'],yticks=[-4,-3,-2,-1,0])
    ax.axhline(.25,ls=':',lw=1,c=ink)
    ax.text(.8,-3.6,'Замещающий слой',ha='center',size=12)
    ax.set_ylabel('Отметка относительно опорной поверхности')
    ax.spines[['top','right']].set_visible(False)
    text(.04,.767,'01   /   Один уровень кровли, разная масса',14,True)
    text(.04,.10,'При увеличении T на 0,5 подъём равен 0,25 в А и 0,125 в Б.',11,True)
    text(.04,.067,'В обоих случаях исходная нагрузка на глубине 4 равна 15.',11)
    text(.52,.767,'02   /   Смена текущей нагрузки при том же запасе',14,True)
    f=fixture('coherent inherited')
    x=np.arange(len(f['current']))
    for j,key in enumerate(['quiet','current']):
        ax=fig.add_axes([.56,.54-.30*j,.39,.17],facecolor=paper)
        y=np.array(f[key])
        h=f['quietLevel' if j==0 else 'level']
        ax.fill_between(x,y,np.maximum(h,y),step='mid',color='#add7ed')
        ax.step(x,y,where='mid',c=teal if j==0 else rust,lw=2.2)
        ax.axhline(h,color=ocean,ls='--',lw=1.2)
        ax.spines[['top','right']].set_visible(False)
        ax.set(ylim=(-.24,.8),xticks=x,yticks=[0,.25,.5,.75])
        ax.set_title(['Без смещения','С заданным смещением'][j]+'     /     h = '+f'{h:.4f}'.replace('.',','),size=11,loc='left')
    text(.52,.168,'Номера колонок вдоль сечения. Голубым показана вода.',11)
    text(.52,.117,'Запас в обоих опытах равен 0,25 на клетку.',12,True,teal)
    text(.52,.076,'Плотности и толщина не меняются при смещении.',11)
    finish()
def maps(num,group):
    page(num,'ДИАГНОСТИКА     /     RIDGE-LOAD','Фон сохраняется при развороте движения плит',
         'Столбцы 2 и 3 — разность с одним и тем же фоном до вулканизма и воды. В первом столбце шкала увеличена в 10 раз.')
    xs=[.04,.353,.666]
    for j,name in enumerate(['Фон минус плоскость','Исходное движение','Разворот скоростей на 180°']):
        text(xs[j],.792,name,12,True,teal)
    for i,r in enumerate(group):
        for j,key in enumerate(['anomaly','increment','reversed']):
            data=(tmp/(str(r['seed'])+'-'+key+'.bin')).read_bytes()
            assert sha256(data).hexdigest()==r['maps'][key]
            a=np.frombuffer(data,dtype='<f8').reshape(128,256)
            v=.05 if j==0 else .5
            assert np.max(np.abs(a))<=v
            y=.566-.236*i
            ax=fig.add_axes([xs[j],y,.295,.295*7.5/10.8])
            ax.imshow(a,cmap=cmap,vmin=-v,vmax=v,interpolation='nearest')
            ax.set_axis_off()
            text(xs[j],y-.018,str(r['seed'])+'      /      RMS  '+f'{np.mean(a*a)**.5:.5f}'.replace('.',','),10,True)
    for j in [0,1]:
        ax=fig.add_axes([xs[j],.043,[.295,.608][j],.012])
        ax.imshow(np.linspace(-1,1,256)[None,:],cmap=cmap,aspect='auto')
        ax.set_axis_off()
        labels = (['−0,05', 'Фон в V1', '+0,05'] if j==0 else
                  ['−0,50', 'Понижение', '0', 'Поднятие', '+0,50'])
        for k, label in enumerate(labels):
            pos = xs[j]+[.295,.608][j]*k/(len(labels)-1)
            align = 'left' if not k else 'right' if k==len(labels)-1 else 'center'
            text(pos,.059,label,9,True,ha=align)
    finish()
with PdfPages(out/'atlas.pdf',metadata={'Title':'Paths · Равновесие столбов и движение плит','CreationDate':None}) as pdf:
    section()
    maps(2,rows[:3])
    maps(3,rows[3:])
