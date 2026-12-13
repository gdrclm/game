"""Render fixed-grid causal comparisons. All arrays are upstream of abrasion."""
import sys
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import to_rgb,ListedColormap
from scipy.ndimage import label
import numpy as np

folder=Path(sys.argv[1])
def read(name):
    return json.loads((folder/(str(name)+'.json')).read_text())

rows=read('results')['rows']
navy='#183348'
green='#007369'
palette=['#193952','#f5d992','#df8655','#088870']
plt.rcParams.update({'text.color':navy,'axes.titlecolor':navy,'axes.titleweight':'bold',
                     'font.family':'DejaVu Sans','pdf.fonttype':42})

def sheet(n,title,note,h=3,w=3):
    fig,ax=plt.subplots(h,w,figsize=(16,11))
    fig.subplots_adjust(left=.044,right=.956,top=.835,bottom=.17 if h==2 else .132,hspace=.345,wspace=.115)
    fig.text(.044,.947,'PATHS     /     06-A2-H      •      ЛОКАЛЬНЫЙ МАТЕРИАЛ',color=green,size=11,weight='bold')
    fig.text(.955,.947,f'{n:02}    /    07',size=11,ha='right')
    fig.text(.044,.902,title,size=22,weight='bold')
    fig.text(.044,.867,note,size=12)
    for a in ax.flat:
        a.axis('off')
    return fig,ax

def plot(a,z,title,cmap=None,limits=None):
    a.set_title(title,pad=6,size=12)
    im=a.imshow(z,interpolation='nearest',cmap=cmap,**({'vmin':limits[0],'vmax':limits[1]} if limits else {}))
    if limits:
        cb=a.figure.colorbar(im,cax=a.inset_axes([.03,-.065,.94,.037]),orientation='horizontal',
                             ticks=[limits[0],sum(limits)/2,limits[1]])
        cb.ax.tick_params(labelsize=9,length=2)

def finish(fig,t1,t2):
    fig.text(.044,.058,t1,weight='bold',size=11)
    fig.text(.044,.031,t2,size=10)
    pdf.savefig(fig,dpi=125)
    plt.close(fig)

def grid(a):
    return np.array(a).reshape(128,256)

def rgb(seq):
    return np.array([to_rgb(x) for x in seq])

with PdfPages(folder/'atlas.pdf',metadata={'CreationDate':None,'ModDate':None,'Title':'Paths • 06-A2-H'}) as pdf:
    seed=rows[0]['seed']
    assert seed==2027808484
    src=read(f'{seed}-input')
    fields=read(f'{seed}-local')
    old=read(f'{seed}-current')
    land=grid(fields['fixed'])>0
    pieces,_=label(land)
    test=pieces==pieces.flat[15243]
    assert test.sum()==1515
    y,x=np.where(test)
    box=np.s_[max(0,y.min()-4):y.max()+5,max(0,x.min()-4):x.max()+5]
    fig,axes=sheet(1,'Одна поверхность, четыре измерения опоры',
        '2027808484    /    Срез G до абразии. Одинаковое окно вокруг компонента 15243. Показаны только его клетки.',2,2)
    raw=np.array(src['fractions'])
    for a,q,title,expected in zip(axes.flat,[old['oldQ'],old['q'],raw[:,0],raw[:,0]+raw[:,1]],
        ['Прежние метки плит','G   •   половина доли перехода','H   •   подтверждённая доля ядра','H   •   верхняя граница'],[1515,573,569,580]):
        support=test & (grid(q)>.5)
        ids,_=label(support)
        big=ids==np.bincount(ids.ravel())[1:].argmax()+1
        assert big.sum()==expected
        pixels=test.astype(int)+support.astype(int)+big.astype(int)
        plot(a,rgb(palette)[pixels[box]],f'{title}     /     {support.sum()}   →   {big.sum()}')
    for i,tag in enumerate(['За пределами тела','Без опоры','Другие пятна','Крупнейшее пятно']):
        fig.text(.075+i*.23,.111,'■',color=palette[i],size=19)
        fig.text(.099+i*.23,.114,tag,size=11)
    finish(fig,'В заголовках указаны общее число клеток с опорой и размер крупнейшего связного пятна. Нужно не менее 758 из 1 515.',
        'При обоих крайних вариантах учёта переходов крупнейшее пятно остаётся ниже половины площади. Высоты, вода и граница компонента зафиксированы.')
    for n,r in enumerate(rows,2):
        seed=r['seed']
        data=read(f'{seed}-input')
        f=read(f'{seed}-local')
        state=r['normal']
        fig,ax=sheet(n,f'Вход {seed}    /    От исходных столбов до нагруженного рельефа',
            '256 × 128    •    Условная ветвь до абразии. Отдельные воздействия показаны в единицах V. Масштаб одинаков для всех входов.')
        values=np.array(data['columns'])
        mix=np.array(data['fractions'])@rgb(['#df8655','#f8db4d','#193952'])
        plot(ax[0,0],mix.reshape(128,256,3).clip(0,1),'Ядро  /  переход  /  фон A1')
        plot(ax[0,1],grid(values[:,0]),'Мощность, км аналога','magma',(0,60))
        owners=grid([int(x[-2:]) for x in f['owners']])
        plot(ax[0,2],owners,'Плиты, грани и источники','Pastel2')
        for s,faces in zip(state['segments'],f['faces']):
            dots=np.array([[(i%256+j%256)/2,(i//256+j//256)/2] for i,j,w in faces])
            ax[0,2].scatter(*dots.T,s=2,c='#a62239' if s['mode']=='collision' else navy,linewidths=0)
        for t in state['basins']:
            ax[0,2].scatter(t['point']['x'],t['point']['y'],marker='s',s=15,c='#1372bd',linewidths=0)
        for t in state['hot']:
            winner=t['id']==state['ranks']['aperture']['winner']
            ax[0,2].scatter(t['point']['x'],t['point']['y'],marker='*' if winner else 'o',s=100 if winner else 18,
                            c='#ffe938' if winner else 'white',edgecolors=navy,linewidths=.8)
        ax[0,2].set(xlim=(-.5,255.5),ylim=(127.5,-.5))
        plot(ax[1,0],grid(f['B']),'Равновесие B','magma',(-.02,.24))
        plot(ax[1,1],grid(f['response']),'Смещение до нагрузки','RdBu_r',(-.36,.36))
        plot(ax[1,2],grid(f['signed']),'Относительно воды','BrBG',(-.4,.4))
        plot(ax[2,0],grid(f['siteDelta']),'Центр очага − область источника','RdBu_r',(-.21,.21))
        plot(ax[2,1],grid(f['polarityDelta']),'Смена стороны дуг при равенстве','RdBu_r',(-.03,.03))
        plot(ax[2,2],grid(f['materialDelta']),'Весь столб − слои 6–8 для дуг','RdBu_r',(-.03,.03))
        counts='   /   '.join(str(r['stats'][key]['wetDry']) for key in ['siteChange','polarityChange','alternative'])
        finish(fig,f'Нижний ряд показывает разности смещений. После расчёта воды статус суши изменился у следующего числа клеток слева направо     {counts}.',
            'Вверху слева оранжевый — ядро, жёлтый — переход. Справа красные грани — столкновения, квадраты — впадины, круги — очаги, звезда — выбранный источник.')
