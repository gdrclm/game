"""Direct and replacement routes plus independent price components."""
from pathlib import Path
import numpy as np
import sys
from axis_map import segments,xy,views,ListedColormap,LineCollection,INK,LINE,ALTERNATE,BLUE,page,map_area,PdfPages,plt
from route_state import E,read,content,unpack,received


def receipts(out):
    data=[]
    for view,seal in zip(views(out),read(E/'cut-records.json'),strict=True):
        seed=view[0]
        assert seed==seal['seed']
        q=next(m for m in read(E/'axis-reach.json') if m['i']==seal['i'])
        directory=out/q['mode']/'bound'
        s=received(directory,seed,'sills',seal['sha'])
        x=received(directory,seed,'detours',s['receipts']['detours'])
        net=unpack(directory/f'{seed}-detours.npz')
        assert content(net)==x['paths']
        data.append((view,s,x,net))
    return data


def maps(data):
    fig=page('Что остаётся после перекрытия',
        'В каждом мире взято самое узкое подтверждённое сечение. Показаны исходный путь и минимум с заменой пристани.',1)
    for j,((seed,z,m,v,r),s,x,net) in enumerate(data):
        a=min(s['passages'],key=lambda x:x['widthCells'])
        y=next(v for v in x['changes'] if v['id']==a['passageId'])
        selected=next(h for h in y['variants'] if a['seaEdgeId']=='lane_'+m['routes'][h['k']]['id'])
        old=m['routes'][selected['k']]
        after=selected['alternative']
        ix=after['path']
        lo,hi=net['start'][ix:ix+2]
        route=net['tokens'][lo:hi]
        penalty=(after['total']/old['total']-1)*100
        assert np.array_equal(route[[0,-1]],[old['tokens'][0],old['tokens'][-1]])
        title=f'{seed}     ·     путь № {selected["k"]+1}     ·     цена  +{penalty:.2f} %'.replace('.',',')
        _,ax=map_area(fig,.045+.47*(j%2),.477-.372*(j//2),.415,z,z>0,title,
                      cmap=ListedColormap(['#e6f1f6','#dfdfc7']))
        ax.collections[-1].set_linewidth(.24)
        ax.add_collection(LineCollection(segments(old['tokens']),color=LINE,linewidths=2.2,zorder=3))
        ax.add_collection(LineCollection(segments(route),color=ALTERNATE,linewidths=1.,zorder=4))
        ax.scatter(*xy(route[[0,-1]]).T,s=27,edgecolors=INK,facecolors='white',linewidths=1.1,zorder=6)
        y,x=np.divmod(a['restrictedCellIndices'],256)
        ax.scatter(x,y,c='#b11b51',s=14,linewidths=0,marker='s',zorder=7)
        ax.axvline(127.5,color=INK,lw=.4,ls=':')
        ax.set(xlim=(-.5,255.5),ylim=(127.5,-.5))
    for pos,c,text in [(.045,LINE,'Основной путь'),(.263,ALTERNATE,'Обход'),(.427,'#b11b51','Закрытые ячейки')]:
        fig.text(pos,.055,'●  '+text,color=c,size=10,weight='bold')
    fig.text(.658,.055,'На общих участках видны обе линии.',color=INK,size=9.4)
    return fig


def points(data):
    fig=page('Длина и цена меняются по-разному',
       'Все 948 пересечений линий с сечениями. Каждая точка показывает один повторный поиск при тех же погоде и ценах.',2)
    for j,((seed,z,m,v,r),s,x,net) in enumerate(data):
        ax=fig.add_axes([.08+.464*(j%2),.5-.354*(j//2),.375,.257])
        values=[]
        for change in x['changes']:
            for u in change['variants']:
                old=m['routes'][u['k']]
                a=u['alternative']
                values.append(((a['km']/old['km']-1)*100,(a['total']/old['total']-1)*100,
                    a['priceTransition']-old['priceTransition']>a['priceDistance']-old['priceDistance']))
        x,y,c=np.array(values).T
        ax.set_yscale('symlog',linthresh=.1)
        ax.set_xscale('symlog',linthresh=1.)
        ax.axvline(0,color=INK,lw=.55)
        ax.set(xlim=(-100,200),ylim=(0,70),xticks=[-50,-10,-1,0,1,10,50,150],yticks=[0,.1,1,10,50])
        ax.set_xticklabels(['−50','−10','−1','0','1','10','50','150'])
        ax.set_yticklabels(['0','0,1','1','10','50'])
        ax.set_axisbelow(True)
        ax.grid(lw=.3,color='#bdcbd3')
        ax.scatter(x,y,s=11,c=np.where(c>0,ALTERNATE,LINE),linewidths=0,alpha=.7)
        ax.set_title(f'{seed}   ·   короче в {int((x<0).sum())} случаях из {len(x)}',loc='left',size=10.4,color=INK,weight='bold')
        ax.tick_params(labelsize=8,colors=INK)
        if j%2==0:
            ax.set_ylabel('Рост цены, %',size=9,color=INK)
        if j>=2:
            ax.set_xlabel('Изменение длины, %',size=9,color=INK)
        assert np.all((x>=-100)&(x<=200)&(y>=0)&(y<=70))
    fig.text(.045,.044,'Главный вклад',color=INK,size=9.3)
    fig.text(.19,.044,'●   Смена среды',color=ALTERNATE,size=9.3,weight='bold')
    fig.text(.39,.044,'●   Движение',color=LINE,size=9.3,weight='bold')
    fig.text(.56,.044,'Масштаб логарифмический вне окрестности нуля.',color=INK,size=9.3)
    return fig


if __name__=='__main__':
    data=receipts(Path(sys.argv[1]))
    with PdfPages(E.parent/'detours.pdf',metadata={'CreationDate':None,'ModDate':None}) as doc:
        for chart in (maps(data),points(data)):
            doc.savefig(chart,dpi=160)
            plt.close(chart)
