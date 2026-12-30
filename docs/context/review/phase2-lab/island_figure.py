"""Direct voyages on their measured addresses, including chart seams and clocks."""
from pathlib import Path
import numpy as np
from transit_plot import page,plt,PdfPages,E,read,INK,BLUE,HOT
from coast_physics import received
from route_state import content,unpack
from matplotlib.collections import LineCollection
import sys

GREEN='#1b7a60'
PALE='#e8f1f3'


def chart(tokens):
    t=np.asarray(tokens)
    m=np.where(t<0,-1-t,t//64)
    x=m%256+np.where(t<0,.5,(t%8+.5)/8)
    y=m//256+np.where(t<0,.5,(t%64//8+.5)/8)
    z=np.column_stack((x,y))
    assert np.all((z>=0)&(z<[256,128]))
    # No chord across the map at a mirrored polar edge or the horizontal seam.
    return z,np.split(z,np.flatnonzero((abs(np.diff(z,axis=0))>1).any(1))+1)


def plot(pdf,root,h,l,page_id):
    s=h['seed']
    assert h['sha']==l['lines'] and h['seed']==l['seed']
    base=root/h['mode']/'bound'
    doc=received(base,s,'group-lines',h['sha'])
    wet=received(base,s,'local-communication',l['sha'])
    mesh=unpack(base/f'{s}-grid.npz')
    assert content(mesh)==h['coordinates']==doc['coordinates']
    body=np.array(mesh['body'])
    sea=np.array(mesh['sea'])
    pairs=[(g,z)for g in doc['groups']for z in g['pairs']]
    g,z=max(pairs,key=lambda v:len(v[1]['choices']))
    active=next(v for v in wet['groups']if v['id']==g['archipelagoId'])
    link=next(t for t in active['pairs']if(t['a'],t['b'])==(z['a'],z['b']))
    n=4*doc['steps']
    su=h['summary']
    assert all(len(set(tuple(v['tokens'])for v in r['choices']))==len(r['choices'])for _,r in pairs)
    fig=page(f'Переправы внутри архипелагов  ·  {s}',
         f"Группы  {su['groups']}    /    Пары  {len(pairs)}    /    Линии  {su['choices']}    /    Пары со сменой пути  {su['several']}    /    Шагов в году  {n}",page_id)
    ax=fig.add_axes([.045,.339,.603,.461])
    image=np.full((256*128,4),plt.matplotlib.colors.to_rgba(PALE))
    def fill(test,color):
        image[test]=plt.matplotlib.colors.to_rgba(color)
    fill(sea==g['sea'],'#d7e8ee')
    fill(body>=0,'#a8b7ab')
    fill(np.isin(body,g['members']),GREEN)
    fill(np.isin(body,[z['a'],z['b']]),HOT)
    ax.imshow(image.reshape(128,256,4),extent=(0,256,128,0),interpolation='nearest')
    other=[]
    for group,row in pairs:
        assert (sea==group['sea']).any()
        if row is z:
            continue
        for v in row['choices']:
            other.extend(chart(v['tokens'])[1])
    ax.add_collection(LineCollection(other,colors=BLUE,linewidths=.55,alpha=.46))
    chosen=sorted(z['choices'],key=lambda x:-x['use']['steps'])
    points=[]
    for j in reversed(range(len(chosen))):
        line=chosen[j]
        xy,segments=chart(line['tokens'])
        ix=xy[[0,-1]].astype(int)
        assert np.array_equal(body[ix[:,1]*256+ix[:,0]],[z['a'],z['b']])
        points.extend(xy[[0,-1]])
        ax.add_collection(LineCollection(segments,colors=HOT if j==0 else '#e89821',
                                  linewidths=1.6 if j==0 else .8,alpha=1 if j==0 else .48))
    ax.scatter(*np.array(points).T,s=11,c=HOT,edgecolors='white',linewidths=.4,zorder=3)
    ax.set(xticks=[],yticks=[],xlim=(0,256),ylim=(128,0))
    ax.spines[:].set_visible(False)
    fig.text(.678,.757,"Пара с наибольшим числом линий",size=11,color=INK,weight='bold')
    fig.text(.678,.694,f"{z['a']}   ↔   {z['b']}     /     море {g['sea']}",size=14,color=HOT,weight='bold')
    fig.text(.678,.639,f"Вариантов в течение года   {len(chosen)}",size=11,color=INK)
    fig.text(.678,.586,f"Сочетаний высадок   {len(link['berths'])}",size=11,color=INK)
    fig.text(.678,.532,"Длина морской части, км",size=10,color=INK)
    km=[v['wetKm']for v in chosen]
    fig.text(.678,.476,f"{min(km):,.0f}  –  {max(km):,.0f}".replace(',',' '),size=15,color=INK,weight='bold')
    fig.text(.678,.414,'●  Чаще всего выбранная линия',color=HOT,size=10)
    fig.text(.678,.377,'●  Её альтернативы',color='#98590a',size=10)
    fig.text(.678,.340,'●  Другие пары',color=BLUE,size=10)
    ax=fig.add_axes([.239,.104,.64,.164])
    times=[(z['directUnion']['intervals'],'Ближайшие берега',BLUE),
           (chosen[0]['use']['windows'],'Самая частая линия',HOT),
           (link['windows']['windows'],'Все прямые варианты',INK),
           (link['contacts']['windows'],'С водой в обоих центрах',GREEN)]
    for j,(windows,label,c) in enumerate(times):
        ax.barh(j,n,color=PALE,height=.64)
        for a,b in windows:
            ax.barh(j,b-a,left=a,color=c,height=.64)
        ax.text(n*1.025,j,f"{sum(b-a for a,b in windows)/n*100:.1f} %".replace('.',','),color=c,va='center',size=10)
    ax.set(xlim=(0,n),ylim=(len(times)-.5,-.5))
    ax.set_yticks(range(len(times)),[t[1]for t in times])
    ax.set_xticks(np.arange(4)*n/4+n/8,['I','II','III','IV'])
    for j in (1,2,3):
        ax.axvline(n*j/4,c='white',lw=1)
    ax.tick_params(length=0,colors=INK,labelsize=10)
    ax.spines[:].set_visible(False)
    fig.text(.045,.037,'На карте разрывы по швам полушарий. Шкала показывает четверти года. Доступ отражает одновременную открытость всего пути.',size=9.4,color=BLUE)
    pdf.savefig(fig)
    plt.close(fig)


if __name__=='__main__':
    with PdfPages(E.parent/'island-lines.pdf',metadata={'CreationDate':None,'ModDate':None}) as pdf:
        for j,(h,l) in enumerate(zip(read(E/'island-lines.json'),read(E/'island-checks.json'),strict=True),1):
            plot(pdf,Path(sys.argv[1]),h,l,j)
