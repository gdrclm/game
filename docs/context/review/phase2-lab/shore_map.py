"""Reproducible diagnostic views on the actual 8x shore addresses."""
import sys
import datetime as dt
from pathlib import Path
import numpy as np
from join5 import read,fingerprint
from atlas4 import plt,Line2D,ListedColormap,INK,JADE,TEXT,PAPER,RED

HERE=Path(__file__).parent
BLUE='#d3e6ee'
BEIGE='#c5b697'
GREY='#b4c3b9'
OCHRE='#b65a0e'
PURPLE='#6d417e'
WHITE='#fffefa'


def point(path):
    t=np.asarray(path)
    c=np.where(t<0,-1-t,t//64)
    x=c%256+np.where(t<0,0,(t%8-3.5)/8)
    y=c//256+np.where(t<0,0,(t%64//8-3.5)/8)
    return x,y


def render(ax,q,out,s,x0,y0,spread,chosen,highlight):
    obs=read(out/f'{s}-shore.json')
    local=read(out/f'{s}-local.json')
    signed=next(r for r in read(HERE/'evidence'/'locality.json') if r['seed']==s)
    assert signed['result']==fingerprint(local) and signed['source']==fingerprint(obs)
    pack=np.load(q/'projection'/'cosine-1'/f'{s}-addresses.npz')
    body=pack['body'].reshape(128,256)
    sea=pack['sea'].reshape(128,256)
    ocean=int(np.bincount(sea[sea>=0]).argmax())
    palette=[BLUE,'#92c4d2',GREY,JADE,PURPLE,OCHRE]
    land=np.where(body>=0,2,np.where(sea==ocean,0,1))
    for label,idx in chosen:
        land[np.isin(body,label)]=idx
    columns=np.arange(x0,x0+spread)%256
    image=land[y0:y0+spread,columns]
    ax.imshow(image,interpolation='nearest',cmap=ListedColormap(palette),vmin=0,vmax=5,
              extent=(x0-.5,x0+spread-.5,y0+spread-.5,y0-.5))
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlim(x0-.5,x0+spread-.5)
    ax.set_ylim(y0+spread-.5,y0-.5)
    for edge in ax.spines.values():
        edge.set_visible(False)
    if x0<0:
        ax.axvline(-.5,color='#627f94',lw=1,ls=(0,(4,4)))
    shown=set()
    for r in obs['rows']:
        a,b,h=r['a'],r['b'],r['sea']
        key=(h,min(a,b),max(a,b))
        if key in shown or not highlight(a,b,h,ocean):
            continue
        shown.add(key)
        marks=next(v for v in local['links'] if v['a']==a and v['b']==b and v['sea']==h)
        x,y=point(r['path'])
        x=np.where(x>127,x-256,x) if x0<0 else x
        x[[0,-1]]=.5*(x[[0,-1]]+x[[1,-2]])
        y[[0,-1]]=.5*(y[[0,-1]]+y[[1,-2]])
        assert np.all(np.abs(np.diff(x))<=1.01)
        ax.plot(x,y,color=WHITE,lw=3.5)
        ax.plot(x,y,color=INK if marks['common'] else RED,lw=1.6)
        ax.scatter(x[[0,-1]],y[[0,-1]],s=14,c=INK if marks['common'] else RED,
                   edgecolors='white',linewidths=.55,zorder=4)
    return shown


def note(ax,x,y,t):
    ax.text(x,y,t,color=INK,size=8.5,weight='bold',ha='center',va='center',
        bbox=dict(facecolor=WHITE,alpha=.94,pad=2.,edgecolor='none'))


def page(q,out):
    f=plt.figure(figsize=(15.4,8.35),facecolor=PAPER)
    f.text(.042,.941,'PATHS     /     PHASE 2                                      ГЕОГРАФИЯ   •   БЕРЕГОВЫЕ СВЯЗИ',color=JADE,weight='bold',size=11)
    f.text(.958,.941,'01    /    01',ha='right',color=JADE,weight='bold',size=11)
    f.text(.042,.866,'Как меняется группа островов при учёте расстояния',weight='bold',size=25)
    f.text(.042,.82,'Три фрагмента сохранённых миров. Цвета суши показывают принадлежность тел, линии проходят по измеренным водным граням.',size=12,color=TEXT)
    for v in (.79,.104):
        f.add_artist(Line2D([.042,.958],[v,v],color='#acc4c4',lw=.8,transform=f.transFigure))
    views=[]
    data=[('01   /   1168653571','Участок разделения суши'),('02   /   2027808484','Острова по обе стороны шва'),
          ('03   /   1541067307','Предел близости по рангу')]
    for j,(num,title) in enumerate(data):
        x=.042+j*.312
        f.text(x,.756,num,size=10,weight='bold',color=JADE)
        f.text(x,.712,title,size=15,weight='bold')
        views.append(f.add_axes([x,.261,.29,.431]))
    ids=[18954,19465,20232,21764,22276]
    a=render(views[0],q,out,1168653571,-1,71,19,[(ids[:2],4),([ids[2]],3),(ids[3:],5)],
        lambda a,b,h,o:h==o and a in ids and b in ids)
    assert len(a)==3
    note(views[0],12.8,74.9,'105 км')
    note(views[0],11.95,78.5,'104 км')
    note(views[0],7.5,86.,'83 км')
    v=read(out/'2027808484-local.json')
    z=next(g for g in v['groups'] if 15106 in g['members'])
    ids=set(z['members'])
    b=render(views[1],q,out,2027808484,-17,62,29,[(list(ids),3)],lambda a,b,h,o:a in ids and b in ids and h==o)
    assert b
    note(views[1],-.5,63.4,'шов')
    g=read(out/'1541067307-local.json')
    long=max(g['links'],key=lambda r:r['km'])
    chosen=[long['a'],long['b']]
    c=render(views[2],q,out,1541067307,165,68,29,[([chosen[0]],3),([chosen[1]],5)],
        lambda a,b,h,o:a in chosen and b in chosen and h==o)
    assert len(c)==1 and not long['common']
    note(views[2],181.5,79.8,'3 319 км')
    labels=[
        'Два фрагмента предка 20995 дали пары A.\nЗелёный остров присоединился к первой\nгруппе только по близости.',
        'Зелёные острова связаны через океан.\nТёмная вода внутри суши образует другие\nакватории. Происхождение A/B не доказано.',
        'Охристый берег ближайший по воде. Длина\nпути превосходит оба масштаба пары\n(809 и 1 159 км). Тела остались раздельными.'
    ]
    for j,text in enumerate(labels):
        f.text(.042+.312*j,.211,text,va='top',size=11,color=TEXT,linespacing=1.37)
    f.text(.042,.058,'Серый цвет обозначает другие тела. Масштаб фрагментов различается. Расстояния взяты с поверхности сферы, связь не означает судоходность.',size=10,color=TEXT)
    f.savefig(out/'coasts.pdf',metadata={'CreationDate':dt.datetime(2026,12,24,tzinfo=dt.timezone.utc)})
    plt.close(f)


if __name__=='__main__':
    page(*map(Path,sys.argv[1:3]))
