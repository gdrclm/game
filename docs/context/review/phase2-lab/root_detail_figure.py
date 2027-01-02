"""Visual G8 control. The diagnostic uses the same queried cells as the headless reader."""
from pathlib import Path
import argparse
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.collections import PolyCollection
from matplotlib.patches import Rectangle
from root_detail import Detail,W,H

INK='#182c36'
LIGHT='#f8f6f0'
WATER='#166681'
OCHRE='#9a622b'
LINE='#e65323'
SKY=LinearSegmentedColormap.from_list('depth',['#16446a','#3887a1','#9cced7'])
EARTH=LinearSegmentedColormap.from_list('ground',['#dfdcaf','#acc287','#91724c','#f5e3bf'])


def crossing(d):
    # First ordinary landing on the first direct line with more than one opening.
    # Fall back to the first ordinary landing if every direct line has a single window.
    candidates=[]
    for name,lane in d.places['lanes']:
        w=d.by_profile['macroRoutes:'+name]['laneWindows']
        for k,(a,b) in enumerate(zip(lane,lane[1:])):
            if (a,b) not in d.grid.ports:
                continue
            _,x,y,n,_=d.grid.decode(a)
            _,u,v,r,_=d.grid.decode(b)
            if n==r==1 and abs(x-u)+abs(y-v)==1:
                candidates.append((w['direct']['count']<2,name,k,a,b,lane,w))
                break
    if not candidates:
        raise ValueError('no ordinary departure for this visual check')
    return min(candidates,key=lambda v:v[0])


def draw(d):
    _,name,_,a,b,lane,w=crossing(d)
    row=d.place(a,0)
    link=next(t for t in row['links'] if t['token']==b)
    g=d.grid
    _,x,y,_,_=g.decode(a)
    cx,cy=max(0,min(W-48,x-24)),max(0,min(H-48,y-24))
    raw=g.raster()[cy:cy+48,cx:cx+48]
    height=np.array([[g.decode(int(t))[-1] for t in r]for r in raw])
    def colour(z):
        return SKY(float(np.clip(1+z/.18,0,1))) if z<=0 else EARTH(float(np.clip(z/.12,0,1)))
    rgba=np.array([[colour(z) for z in q] for q in height])
    pos=[]
    for t in lane:
        _,u,v,n,_=g.decode(t)
        pos.append((u+n/2,v+n/2))
    loc=np.array(pos)
    fig=plt.figure(figsize=(14,9),facecolor=LIGHT)
    def note(x,y,text,size=12,c=INK,bold=False,ha='left'):
        fig.text(x,y,text,fontsize=size,color=c,ha=ha,va='top',weight='bold' if bold else 'normal')
    note(.05,.96,'PATHS     /     PHASE 2     /     ПРОВЕРКА ПЕРЕДАЧИ',11,WATER,True)
    note(.95,.96,f'{d.seed}    ·    {d.places["root"]["sha256"][:12]}',11,WATER,True,'right')
    note(.05,.908,'Высадка и доступность всей линии',25,INK,True)
    note(.05,.85,f'{name}     ·     сухопутная ячейка {a}     →     морская ячейка {b}     ·     {link["km"]:.2f} км между центрами',13)
    note(.05,.787,'01    Сетка физических адресов',14,INK,True)
    ax=fig.add_axes([.05,.334,.271,.421])
    ax.imshow(rgba,extent=[cx,cx+48,cy+48,cy],interpolation='nearest')
    for axis,begin in [(ax.xaxis,cx),(ax.yaxis,cy)]:
        axis.set_ticks(np.arange((begin+7)//8*8,begin+49,8))
    ax.tick_params(length=0,pad=4,labelsize=8,colors=INK)
    ax.grid(color='white',alpha=.6,lw=1)
    # Do not draw a line across a chart fold.
    for segment in np.split(loc,np.flatnonzero(np.max(np.abs(np.diff(loc,axis=0)),1)>8)+1):
        ax.plot(*segment.T,color=LINE,lw=2,solid_capstyle='round')
    sx,sy=max(0,min(W-12,x-6)),max(0,min(H-12,y-6))
    ax.add_patch(Rectangle((sx,sy),12,12,facecolor='none',edgecolor=INK,lw=1.6))
    ax.set(xlim=(cx,cx+48),ylim=(cy+48,cy))
    note(.36,.787,'02    Те же ячейки в изометрии 2:1',14,INK,True)
    iso=fig.add_axes([.345,.415,.37,.31])
    cells=d.region(sx,sy,12,12)
    tiles={r['token']:r for r in cells['cells']}
    def project(x,y):
        return x-y,-(x+y)*.5
    poly=[]
    faces=[]
    at={}
    for j,line in enumerate(cells['addressGrid']):
        for k,t in enumerate(line):
            poly.append([project(k+u,j+v)for u,v in ((0,0),(1,0),(1,1),(0,1))])
            faces.append(colour(tiles[t]['zV']))
            if t==a or t==b:
                at[t]=project(k+.5,j+.5)
    assert len(at)==2
    iso.add_collection(PolyCollection(poly,facecolor=faces,edgecolor=LIGHT,linewidth=.48))
    inside=(loc[:,0]>=sx)&(loc[:,0]<sx+12)&(loc[:,1]>=sy)&(loc[:,1]<sy+12)
    for indices in np.split(np.flatnonzero(inside),np.flatnonzero(np.diff(np.flatnonzero(inside))!=1)+1):
        if len(indices):
            iso.plot(*project(loc[indices,0]-sx,loc[indices,1]-sy),lw=2,c=LINE)
    for t,offset in [(a,(40,35)),(b,(-46,-36))]:
        iso.scatter(*at[t],s=56,c=LINE,edgecolor='white',zorder=3)
        iso.annotate(str(t),at[t],xytext=offset,textcoords='offset points',ha='center',color=INK,fontsize=10,
            bbox=dict(boxstyle='round,pad=.3',facecolor=LIGHT,edgecolor=INK,lw=.6),
            arrowprops=dict(color=INK,arrowstyle='-'))
    iso.set(xlim=(-12.5,12.5),ylim=(-12.4,.4),aspect='equal')
    iso.axis('off')
    note(.36,.405,'Белые линии слева разделяют родительские ячейки.',10)
    note(.36,.376,'Рамка показывает участок 12 × 12. Оранжевый — путь.',10)
    note(.739,.787,'03    Календарь',14,INK,True)
    total=w['year']
    for ypos,label,value in [(.721,'обе стороны высадки',link['commonSteps']/(4*d.n)),
        (.596,'вся линия открыта',w['direct']['duration']/total),
        (.471,'путь открыт без ветра ≥ 17,2 м/с',w['strong']['usable']['duration']/total)]:
        note(.739,ypos,f'{360*value:.1f} сут.',21,WATER,True)
        note(.739,ypos-.048,label,11)
    note(.05,.270,'04    Окна движения за 360 суток',14,INK,True)
    ax=fig.add_axes([.224,.106,.723,.12],facecolor=LIGHT)
    for k,(caption,key,c)in enumerate([('Вся линия',w['direct'],INK),('Ветер ≥ 17,2 м/с',w['strong']['exposure'],LINE),
                                             ('Открыто без него',w['strong']['usable'],WATER)]):
        ax.barh(k,360,left=0,height=.53,color='#e3e3da')
        for u,v in key['runs']:
            ax.barh(k,360*(v-u)/total,left=360*u/total,height=.53,color=c)
        ax.text(-5,k,caption,ha='right',va='center',color=INK,fontsize=11)
    ax.set(xlim=(0,360),ylim=(2.5,-.5),xticks=[0,90,180,270,360],yticks=[])
    ax.tick_params(length=0,colors=INK)
    ax.grid(axis='x',lw=.8,color='#babfb8',alpha=.8)
    for spine in ax.spines.values():spine.set_visible(False)
    note(.05,.047,'Наблюдавшийся модельный год. Ветер относится к морским участкам. Окно не учитывает время рейса и другие опасности.',10)
    return fig


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('out',type=Path)
    args.add_argument('--pin',required=True)
    args.add_argument('image',type=Path)
    cmd=args.parse_args()
    fig=draw(Detail(cmd.out,cmd.pin))
    fig.savefig(cmd.image,dpi=130)
