"""Independent axes for event duration, spatial co-occurrence and time seams."""
from transit_plot import page,plt,PdfPages,E,read,INK,BLUE,HOT
import numpy as np


def draw(path,rows,labels,palette,k=1):
    fig=page('Длительность и непрерывность сильного ветра',
             'Море   •   10 м над поверхностью   •   Порог 17,2 м/с   •   Первые 360 суток каждого года   •   Шаг 6 ч',k)
    rows=sorted(rows,key=lambda a:a['year'])
    years=[str(a['year']) for a in rows]
    metrics=[('starts','Начала на ячейку за год'),('duration','Полные события, ч'),('peak','Пик события, м/с'),
             ('east','Сосед на востоке'),('inside','Внутри десяти суток'),('across','На границе блоков')]
    for j,(key,label) in enumerate(metrics):
        ax=fig.add_axes([.069+.307*(j%3),.544-.321*(j//3),.245,.205])
        for h,(arm,_) in enumerate(labels):
            vals=[a['arms'][arm]['water'][0][key] for a in rows]
            x=np.arange(len(years))+(h-(len(labels)-1)*.5)*.136
            ax.scatter(x,vals,s=39,marker=['o','s','^','D','X'][h],c=palette[h])
        ax.set_xticks(np.arange(len(years)),years)
        ax.set_xlim(-.48,len(years)-.52)
        if j>=3:ax.set_ylim(-.014,.72)
        elif j==2:ax.set_ylim(18.,19.)
        ax.set_axisbelow(True)
        ax.grid(axis='y',color='#d9e3eb')
        for s in ('right','top'):ax.spines[s].set_visible(False)
        for s in ('left','bottom'):ax.spines[s].set_color('#a4b8c2')
        ax.tick_params(labelsize=9,colors=INK)
        ax.set_title(label,color=INK,size=11,loc='left',pad=8,weight='bold')
    for h,(_,name) in enumerate(labels):
        fig.text(.054+.9*h/len(labels),.118,'●  '+name,size=11,color=palette[h],weight='bold')
    fig.text(.054,.051,'Внизу доля совпадения двух серий   •   2 × общие превышения / сумма превышений. Нулевое совпадение означает отсутствие общих отсчётов.',
             color=INK,size=9.6)
    with PdfPages(path,metadata={'CreationDate':None,'ModDate':None}) as pdf:
        pdf.savefig(fig)
    plt.close(fig)


if __name__=='__main__':
    draw(E.parent/'spells.pdf',read(E/'spell-events.json'),
         [('observed','Реанализ'),('severity','По пику'),('paired','По пику и фазе'),('unordered','Перестановка')],
         [INK,'#7150a1',BLUE,HOT])
