"""Common physical extent and time, rendering each dry-side segment once."""
from transit_plot import np,PdfPages,page,INK,E,read,scale
from matplotlib.collections import LineCollection
from matplotlib.colors import ListedColormap,LinearSegmentedColormap
from coast_clock import stored_clock,sha256,Path,sys
from coast_metric import across,coordinates,DX,DY,SIDE
from sphere import Planet


def show(fig,p,cases,summary,out,i,y):
    base,q,g,bank,coord=stored_clock(out,cases[i],read(E/'environments.json')[i])
    s=q['seed']
    path=base/f'{s}-front.json'
    assert sha256(path.read_bytes()).hexdigest()==summary[i]['sha']
    packet=read(path)
    name='otherBody'
    def gap(row):
        a=row[name]
        return np.array(a['anyQuarterFraction'])-np.array(a['accessibleKmDays'])/(90*row['km'])
    gaps=np.array([gap(row) for row in packet['entries']])
    index,j=np.unravel_index(gaps.argmax(),gaps.shape)
    assert np.isclose(gaps[index,j],summary[i]['summary'][name]['peakExcess'])
    k,d=np.nonzero(across(p,bank['pairs'][:,0])==bank['pairs'][:,1,None])
    a,b=coordinates(bank['pairs'][k,0])
    x=a+DX[d]/(2*SIDE)
    z=b+DY[d]/(2*SIDE)
    lines=np.stack([np.column_stack([x+t*DY[d]/SIDE,z-t*DX[d]/SIDE]) for t in (-.5,.5)],axis=1)
    cm=LinearSegmentedColormap.from_list('shore',['#a43d22','#da9539','#20a098','#003965'])
    t=g['signals']
    for kind,offset,title in [(1,.062,'Жидкая вода и доступная суша'),(2,.540,'Одновременный переход к другой суше')]:
        ax=fig.add_axes([offset,y,.385,.385*13/17])
        ax.imshow((coord['body']>=0).reshape(128,256),interpolation='nearest',
                  cmap=ListedColormap(['#dceaf2','#efe7ce']))
        ax.axvline(127.5,color='#688585',ls='--',lw=.6)
        lamps=((t&kind)>0).mean(1)
        values=lamps[g['link'][k]]
        traces=LineCollection(lines,linewidths=1.2,cmap=cm,capstyle='round')
        traces.set_array(values*100)
        traces.set_clim(0,100)
        ax.add_collection(traces)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_frame_on(False)
        fraction=summary[i]['summary']['open' if kind==1 else name]['fraction']
        ax.set_title(f'{s}   ·   {title}    {fraction*100:.1f} %'.replace('.',','),loc='left',size=9.6,color=INK,weight='bold',pad=6)
    return traces


def main(out):
    cases=read(E/'environment-shores.json')
    packet=read(E/'coast-clock.json')
    rows=packet['states']
    p=Planet()
    fig=page('От высадки до связи с другой сушей',
        'Доступная часть длины берега за 360 суток. Открытая грань сама по себе не доказывает переход.',1)
    for i,y in enumerate((.478,.147)):
        a=show(fig,p,cases,rows,out,i,y)
    scale(fig,a,.315,.114,.37,['0 %','25 %','50 %','75 %','100 %'],[0,25,50,75,100])
    fig.text(.045,.044,'Две равновеликие карты сферы. На стыках нет искусственного выхода в океан. Линии утолщены для чтения. Угроза ветра проверяется отдельно.',size=9.4,color=INK)
    with PdfPages(E.parent/'coast-clock.pdf',metadata={'CreationDate':None,'ModDate':None}) as doc:
        doc.savefig(fig)


if __name__=='__main__':
    main(Path(sys.argv[1]))
