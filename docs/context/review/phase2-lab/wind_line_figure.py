from pathlib import Path
import numpy as np
from transit_plot import page,plt,PdfPages,E,read,INK,BLUE,HOT
from coast_physics import received
import sys


def plot(root):
    years=read(E/'wind-lines.json')
    src=[received(root/v['mode']/'bound',r['seed'],'line-wind',r['sha'])
          for v,r in zip(read(E/'wind-sphere.json'),years,strict=True)]
    names=['Вся акватория','Открыта ячейка','Открыт весь путь','Вне опоры листа']
    colors=['#8a9faa','#4697ad',BLUE,HOT]
    keys=['allHours','singleHours','weightedHours','outsideHours']
    fig=page('Доступные окна морских линий  ·  180 маршрутов',
        'Сильный ветер от 17,2 м/с  ·  360 суток  ·  фиксированная геометрия, общий запас воды и источник погоды в каждой паре',1)
    for j,(s,d) in enumerate(zip(src,years,strict=True)):
        x0=.05+.233*j
        hours=d['measures']['conditional'][0]
        ax=fig.add_axes([x0,.546,.194,.19])
        vals=[hours[k] for k in keys]
        ax.set_title(str(s['seed']),size=11,color=INK,pad=10,weight='bold',loc='left')
        ax.barh([3,2,1,0],vals,color=colors)
        for k,r in zip([3,2,1,0],vals,strict=True):
            ax.text(r+15,k,f'{r:.1f}'.replace('.',','),size=9.5,va='center',color=INK)
        ax.spines[:].set_visible(False)
        ax.set(xlim=(0,1100),xticks=[],yticks=[])
        ax=fig.add_axes([x0,.2,.194,.208])
        a=np.array([[v['metrics'][0][k] for k in ('exposedHours','shiftedHours')] for v in s['lines']['conditional']])
        u=np.argsort(a[:,0],kind='stable')
        ax.plot(a[u,0],color=BLUE,lw=1.6)
        ax.scatter(np.arange(len(a)),a[u,1],ec=HOT,fc='none',s=14,lw=.9)
        ax.set_title(f"Изменилась экспозиция у {hours['shifted']} из 45",loc='left',size=9,color=INK)
        ax.set_axisbelow(True)
        ax.yaxis.grid(c='#dfe6e9')
        ax.spines[:].set_visible(False)
        ax.set_xticks([0,22,44],['1','23','45'])
        ax.tick_params(length=0,labelsize=9,colors=INK)
        ax.set_ylim(bottom=-10)
    for j,(title,color) in enumerate(zip(names,colors,strict=True)):
        fig.text(.05+.233*j,.786,'■  '+title,color=color,size=10,weight='bold')
    fig.text(.05,.479,'Вверху учтена доля длины под ветром. Оранжевый столбец показывает часть открытого пути вне диапазона своей группы.',size=10.4,color=INK)
    fig.text(.05,.125,'Внизу показаны часы с ветром хотя бы на одном участке. Маршруты упорядочены по времени совпадения с открытым путём.',size=10,color=INK)
    fig.text(.05,.081,'Линия — фактические часы. Кольца — тот же ветер при сдвиге доступности на 90 суток. Каждая панель имеет свою шкалу часов.',size=10,color=INK)
    with PdfPages(E.parent/'wind-lines.pdf',metadata={'CreationDate':None,'ModDate':None}) as pdf:
        pdf.savefig(fig)
    plt.close(fig)


if __name__=='__main__':
    plot(Path(sys.argv[1]))
