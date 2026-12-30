"""Blind check of the conditional surface law. Preserve observed adverse results."""
from transit_plot import page,plt,PdfPages,E,read,INK,BLUE,HOT
import numpy as np


def plot():
    d,=read(E/'surface-independent.json')
    assert d['blind'] and d['year']==2014
    a=d['arms']
    zones=('water','unseen','coast','polar','mixed','land')
    names=['Вся вода','Сектор¹','У берега','У полюсов','Смешанные','Суша']
    rows=np.arange(len(zones))
    fig=page('Ветер над разными поверхностями  ·  2014',
        'ARCO-ERA5  /  отложенный год  ·  360 суток по 6 ч  ·  одинаковые погодные условия и адреса случайного потока',1)
    methods=(('observed','Реанализ',INK,'o'),('all-same','Общая выборка и память','#8664ae','s'),
             ('material-same','По материалу',BLUE,'^'),('material-memory','По материалу с местной памятью',HOT,'D'))
    for x,(_,title,color,m) in zip((.052,.205,.474,.667),methods,strict=True):
        fig.add_artist(plt.Line2D([x],[.778],transform=fig.transFigure,marker=m,color=color,markersize=7))
        fig.text(x+.014,.772,title,size=10,color=color)
    for j,(field,title,lim) in enumerate((
        ('starts','Начала на ячейку',(0.,7.)),('duration','Длительность, ч',(8.,14.5)),
        ('peak','Пик, м/с',(18.3,19.3)),('n','≥ 24,5 м/с  ·  отсчёты',(0.,136.)))):
        ax=fig.add_axes([.138+j*.209,.285,.18,.39])
        ax.set_title(title,size=11,loc='left',pad=11,weight='bold',color=INK)
        for k,(key,_,color,m) in enumerate(methods):
            y=rows+(k-1.5)*.167
            vals=[a[key][z][int(field=='n')][field] for z in zones]
            ax.scatter(vals,y,s=30,c=color,marker=m,zorder=3)
        ax.set_yticks(rows,labels=names if not j else [])
        ax.set_xlim(lim)
        ax.set_ylim(len(rows)-.41,-.59)
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis='x',color='#d9e3e5',lw=.8)
        for v in rows[:-1]:
            ax.axhline(v+.5,lw=.6,c='#c4d6db')
        ax.tick_params(length=0,labelsize=9.6,colors=INK,pad=6)
    fig.text(.045,.198,'Частые эпизоды от 17,2 м/с',color=INK,weight='bold',size=11)
    fig.text(.045,.159,'Взвешены по площади. У пиков и длительности исключены обрезанные эпизоды. Время определяется с шагом в шесть часов.',size=10,color=INK)
    fig.text(.045,.112,'Редкие превышения',color=HOT,size=10,weight='bold')
    fig.text(.22,.112,'Справа показано число отсчётов без весов. В отложенном секторе зарегистрировано 53, воспроизведено 13.',size=10,color=INK)
    fig.text(.045,.064,'¹ Вода в исключённой четверти долгот. Сектор, прибрежная вода и полярные воды пересекаются. Складывать строки нельзя.',size=9.5,color=BLUE)
    with PdfPages(E.parent/'wind-material.pdf',metadata={'CreationDate':None,'ModDate':None}) as pdf:
        pdf.savefig(fig)
    plt.close(fig)


if __name__=='__main__':
    plot()
