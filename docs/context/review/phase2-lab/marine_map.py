"""Identical addresses and scales for full controls, marine partition and sensitivities."""
from pathlib import Path
import numpy as np
import sys
from transit_plot import page,map_area,scale,E,read,plt,PdfPages,INK,BLUE,HOT,SymLogNorm
from environment_contrast import current,load,states
from physical_access import content,unpack
from humidity_support import lookup,training
from background import opened,exclude


def humidity(out,row,stats,land,ref):
    s=row['seed']
    b=out/row['mode']
    atm=unpack(b/f'{s}-atmosphere.npz')
    timeline=unpack(b/f'{s}-chronology.npz')
    assert content(atm)==row['source']==stats['measured'] and content(timeline)==row['clock']
    mask=~land
    data=np.stack([exclude(atm[key][:,:,mask]) for key in ('temperatureK','vapourKgM2')],3).reshape(-1,2)
    clock=opened(timeline['tick'],row['steps'])[:,:,mask].reshape(36,-1)
    stamp,q=lookup(data,ref[1.],1.,clock.ravel()/row['steps'])
    assert stamp==stats['support']['1.0']
    known=np.isfinite(q[:,0]).reshape(clock.shape)
    top=(data[:,1]>q[:,-1]).reshape(clock.shape)
    days=(clock*known).sum(0)
    excess=(clock*known*top).sum(0)
    fraction=np.full(land.shape,np.nan)
    fraction[mask]=np.divide(excess,days,out=np.full(len(days),np.nan),where=days>0)
    return np.ma.masked_invalid(fraction),stamp['high']['fraction']


def regions(fig,k,ix,z,v,title,cmap,**color):
    left=.045+.47*k
    y=.478-.417*ix
    width=.415
    cm=plt.get_cmap(cmap).copy()
    cm.set_bad('#e6e9e9')
    a,axis=map_area(fig,left,y,width,z,v,title,cmap=cm,**color)
    axis.spines[:].set_color('#cbd6d6')
    return a


def baseline(out,rows,ref,original):
    fig=page('Пар над открытой водой','Доля времени выше архивного максимума в полосе температуры 1 К   •   36 декад третьего года',1)
    historical=read(E/'humidity-support.json')['worlds']
    for i,r in enumerate(rows[:2]):
        for k,(b,y,t) in enumerate(((states()[i],historical[i],'Исходный обмен'),(r,r['vapour'],'Два изменения'))):
            land=original[i]['land']
            vals,w=humidity(out,b,y,land,ref)
            a=regions(fig,k,i,land,vals,f"{r['seed']}     /     {t}     •     {w:.2%}",'YlOrRd',vmin=0,vmax=1)
    scale(fig,a,.05,.034,.401,['0','25%','50%','75%','100%'],[0,.25,.5,.75,1.])
    fig.text(.515,.033,'Серым показаны суша и участки без совместного наблюдения.',size=9,color=INK)
    return fig


def results(out,r,c,d):
    return load(out,r,c['environment'],c['scope'],d['domains'],c['access'])


def downstream(b,u,checks,i,subtitle):
    fig=page('Вода, давление и ритм дефицита',f"Мир {b['seed']}    •    {subtitle}    •    Разность на одном физическом адресе",i)
    land=b['land']
    def field(name,k):
        v=u['channels'][name][k]-b['channels'][name][k]
        assert int(np.count_nonzero(v[land]))==checks['groups'][name][k]['changed']
        return np.ma.masked_where(~land,v)
    rain=u['rain']-b['rain']
    a=regions(fig,0,0,land,rain,'Изменение осадков за год, кг/м²','BrBG',
                norm=SymLogNorm(linthresh=10,vmin=-10000,vmax=10000))
    scale(fig,a,.051,.450,.401,['−10⁴','−10²','0','10²','10⁴'],[-1e4,-100,0,100,1e4])
    for j,(group,key,label) in enumerate((('measured','waterStress','Водное давление'),('food','foodStress','Пищевое давление'),
                                            ('scarcity','deficitPersistence','Длительность дефицита'))):
        n=checks['groups'][group][key]['changed']
        a=regions(fig,int(j!=1),int(j!=0),land,field(group,key),f'{label}    •    изменено {n} ячеек','RdBu_r',
                  norm=SymLogNorm(linthresh=.001,vmin=-1.,vmax=1.))
    scale(fig,a,.52,.450,.401,['−1','−0,1','−0,01','0','0,01','0,1','1'],[-1,-.1,-.01,0,.01,.1,1])
    fig.text(.045,.022,'Три шкалы давления и ритма одинаковы. Красный обозначает рост. В центре шкал есть линейный участок.',size=9,color=INK)
    return fig


def draw(out):
    original=current(out)
    rows=read(E/'marine-column.json')
    chain=read(E/'marine-cascades.json')
    domains=read(E/'marine-domains.json')
    v=read(E/'marine-contrast.json')
    ref=training(out)
    with PdfPages(E.parent/'marine-column.pdf',metadata={'CreationDate':None,'ModDate':None}) as doc:
        def save(fig):
            doc.savefig(fig,dpi=140)
            plt.close(fig)
        save(baseline(out,rows,ref,original))
        currentA=results(out,rows[0],chain[0],domains[0])
        for i in [0,1]:
            y=currentA if not i else results(out,rows[i],chain[i],domains[i])
            save(downstream(original[i],y,v['tests'][i]['changes'],i+2,'Совместное воздействие относительно исходного обмена'))
        save(downstream(currentA,results(out,rows[4],chain[4],domains[4]),v['convergence']['changes'],4,
                        'Шаг времени вдвое короче при той же модели'))


if __name__=='__main__':
    draw(Path(sys.argv[1]))
