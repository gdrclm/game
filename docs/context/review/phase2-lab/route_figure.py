"""Use every line at the same scale, including the six distinct replacement windows."""
import numpy as np
from transit_plot import page,plt,PdfPages,E,read,INK,BLUE,HOT


def plot(data):
    fig=page('Одно закрытие у берега и доступность пути',
        '45 линий в каждом мире   •   У каждой линии по очереди закрыта мокрая ячейка одного из двух подходов',1)
    for k,world in enumerate(data):
        x=np.arange(len(world['rows']))+1
        left=.077+.47*(k%2)
        top=.69-.35*(k//2)
        ax=fig.add_axes([left,top,.385,.088])
        y=np.array([v['available']/world['ticks'] for v in world['rows']])
        u=np.array([v['service'] for v in world['rows']])
        h=[j for j,r in enumerate(world['rows']) if any(r['available']!=a[1] for a in r['alternatives'])]
        ax.set_title(str(world['seed'])+'   ·   Линий с потерей части окон обхода — '+str(len(h)),
                     size=9.9,color=INK,loc='left',pad=9,weight='bold')
        ax.bar(x,y,color='#a5d6e5')
        ax.scatter(x,u,s=10,color=INK)
        ax.scatter(x[h],u[h],s=22,color=HOT)
        ax.set_xlim(.2,45.8)
        ax.set_ylim(0,1.12)
        ax.set_yticks([0,.5,1.],['0','½','1'])
        ax.set_xticks([])
        ax2=fig.add_axes([left,top-.12,.385,.099])
        d=np.array([r['storm']-r['reference'] for r in world['rows']])
        ax2.bar(x,d,color=np.where(d>0,HOT,BLUE))
        ax2.set_xticks([1,10,20,30,40,45])
        ax2.set_xlim(ax.get_xlim())
        ax2.set_ylim(-.17,.17)
        ax2.set_yticks([-.15,0,.15],['−0,15','0','+0,15'])
        ax2.axhline(0,color=INK,lw=.6)
        for axes in [ax,ax2]:
            axes.tick_params(axis='both',labelsize=8,colors=INK)
            axes.spines[['top','right']].set_visible(False)
            for s in ('left','bottom'):axes.spines[s].set_color('#9cbac7')
    for j,(name,color) in enumerate([('▮  Доля года на исходной линии',BLUE),('●  Резерв при худшем закрытии',INK),
                                   ('●  Обход теряет часть окон',HOT)]):
        fig.text(.055+j*.312,.112,name,size=10,color=color,weight='bold')
    fig.text(.055,.058,'Внизу — напор на пути минус средний по морю. Номера линий совпадают с журналом. Для всех 360 отказов сеть сохраняет исходные окна.',
        color=INK,size=10)
    with PdfPages(E.parent/'route-windows.pdf',metadata={'CreationDate':None,'ModDate':None}) as pdf:
        pdf.savefig(fig)
    plt.close(fig)


if __name__=='__main__':
    plot(read(E/'route-guard.json')['worlds'])
