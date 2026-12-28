"""Measured controls for the lower reservoir. Deterministic output from the receipts."""
from transit_plot import plt,np,PdfPages,page,BLUE,HOT,INK,E,read
from profile_holdout import accepted,EXT

LABELS=['Море','Суша','Смешанные','Тёплые','Холодные','Вся выборка']
GROUPS=['sea','land','coast','warm','cold','all']


def axis(fig,left,base,width,height,title):
    ax=fig.add_axes([left,base,width,height])
    ax.set_title(title,pad=14,loc='left',size=11,color=INK,weight='bold')
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.tick_params(length=0,pad=6,colors=INK,labelsize=9.0)
    ax.set_axisbelow(True)
    return ax


def chart():
    accepted()

    ext=read(EXT)
    marine=read(E/'humidity-support.json')
    fig=page('Как распределяется водяной пар',
        'Сначала проверяем, где модель выходит за пределы данных. Затем фиксируем запас и меняем только его распределение.',1)
    ax=axis(fig,.075,.49,.375,.235,'За верхней границей при той же температуре, %')
    x=np.arange(len(marine['width']))
    for k,i in enumerate((0,1,2)):
        record=marine['worlds'][i]
        h=[record['support'][str(v)]['high']['fraction']*100 for v in marine['width']]
        name=['2027808484','1168653571','2027808484 · полшага'][i]
        ax.bar(x+(k-1)*.233,h,width=.215,color=[BLUE,HOT,'#64a497'][i],label=name)
    ax.set_xticks(x,[f'{a:g} K'.replace('.',',') for a in marine['width']])
    ax.set_ylim(0,68)
    ax.grid(axis='y',color='#dfe6e7')
    ax.legend(loc='upper center',bbox_to_anchor=(.50,-.103),frameon=False,fontsize=7.6,ncol=3,handlelength=1.1,columnspacing=1.2)
    ax=axis(fig,.58,.49,.35,.235,'Заполнение слоёв в реанализе, %')
    summary=read(E/'profile-measure.json')['groups']
    for i,c in enumerate(('lower','upper')):
        h=[100*summary[a]['1000']['all'][c] for a in ('development','sector','held')]
        bars=ax.bar(x+(i-.5)*.37,h,width=.343,color=[BLUE,HOT][i],label=['1000–850 гПа','850–100 гПа'][i])
        ax.bar_label(bars,fmt='%.1f',color=INK,fontsize=9,padding=2)
    ax.set_xticks(x,['Обучение','Сектор','2017'])
    ax.set_ylim(0,100)
    ax.grid(axis='y',color='#dfe6e7')
    ax.legend(loc='upper center',frameon=False,fontsize=8,ncol=2)
    fig.text(.075,.410,'Слева доля открытой воды по площади и времени. Для сравнения, в 2017 году за границей в интервале 1 K лежит 0,16 %.',color=INK,size=10)
    ax=axis(fig,.075,.128,.85,.186,'Независимая проверка 2016 года   /   Среднеквадратичная ошибка нижнего запаса, кг/м²')
    y=np.arange(len(GROUPS))
    for k,i in enumerate(('equal','measured')):
        bins=ax.bar(y+(k-.5)*.35,[ext['scores'][g][i]['rmse'] for g in GROUPS],width=.33,color=[HOT,BLUE][k],
               label=['Равное насыщение','Морской обмен'][k])
        ax.bar_label(bins,fmt='%.2f',color=INK,fontsize=8,padding=2)
    ax.set_xticks(y,LABELS)
    ax.set_ylim(0,4.55)
    ax.grid(axis='y',color='#dfe6e7')
    ax.legend(loc='upper center',bbox_to_anchor=(.50,1.065),frameon=False,fontsize=9,ncol=2)
    fig.text(.075,.047,'1 277 230 допустимых столбов. Проверено распределение заданного запаса. Проверка скорости обмена и осадков проводится отдельно.',size=9.3,color=INK)
    return fig


if __name__=='__main__':
    with PdfPages(E.parent/'profile.pdf',metadata={'CreationDate':None,'ModDate':None}) as doc:
        doc.savefig(chart())
