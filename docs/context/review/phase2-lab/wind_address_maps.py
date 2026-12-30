"""A marine reference, a regional event and direct exposure have different supports."""
from pathlib import Path
import numpy as np
import sys
from matplotlib.colors import ListedColormap
from transit_plot import E,read,INK,HOT,BLUE,page,map_area,PdfPages,plt
from wind_addresses import key,received,LEVELS
from ground import read_solid

COLORS=['#e5edef','#c9ab7f','#216981','#942f61']


def surface(out,r,j):
    q=key(read(E/'wind-records.json'),r['i'])
    s=r['seed']
    base=out/r['mode']/'bound'
    assert q['from']==r['sha']
    v=received(base,s,'wind-regions',q['from'])['regions']
    obs=received(base,s,'weather',r['weather'])
    records=received(base,s,'environment',obs['state'])['groups']['climateBands']
    chart=np.array(received(base,s,'water',r['mask'])['mesh']['climate'])
    band=v['climate']
    sea=v['sea']
    crossed=lambda row:np.array(row['sum'])[:,j+2,6]>0
    local=crossed(band)
    lookup={t['climateBandId']:t['seaRegionIds']for t in records}
    water={'sea_'+str(k)for k,yes in zip(sea['ids'],crossed(sea),strict=True)if yes}
    related=np.asarray([bool(water.intersection(lookup['band_'+str(k)]))for k in band['ids']])
    raw=related.astype(int)+2*local.astype(int)
    # 3 shared, 1 outside, 2 local only.
    ix=np.searchsorted(band['ids'],chart)
    assert np.array_equal(np.array(band['ids'])[ix],chart)
    kind=raw[ix]
    row=q['matches'][j]
    assert all(int((raw==a).sum())==row[k]for a,k in [(3,'shared'),(1,'overstated'),(2,'missed')])
    return s,read_solid(out,s)[1]['z'],kind,row


def plot(out,j):
    speed=str(LEVELS[j]).replace('.',',')
    fig=page('Ветер от '+speed+' м/с в климатических полосах',
        'Сравнение с переносом события на все полосы связанного моря. Цвет относится к полосе целиком.',j+1)
    for k,item in enumerate(read(E/'wind-addresses.json')['worlds']):
        s,z,v,row=surface(out,item,j)
        bottom=.484-.371*(k//2)
        left=.045+.47*(k%2)
        title=f"{s}     ·     есть в полосе {row['actual']}     ·     по морю {row['anyLink']}"
        _,ax=map_area(fig,left,bottom,.414,z,v,title,cmap=ListedColormap(COLORS),vmin=0,vmax=3)
        ax.collections[-1].set_linewidth(.18)
        ax.axvline(127.5,color=INK,lw=.4,ls=':')
        ax.set(xlim=(-.5,255.5),ylim=(127.5,-.5))
    for x,c,t in [(.045,'#977243','Только по морю'),(.274,COLORS[2],'Только в полосе'),(.50,COLORS[3],'Оба признака'),(.72,'#536b72','Серым показано отсутствие')]:
        fig.text(x,.062,'●  '+t,color=c,size=9.6,weight='bold')
    fig.text(.045,.03,'Достаточно одного шестичасового отсчёта в одной клетке за год. Числа над картами показывают количество полос.',size=9.4,color=INK)
    return fig


if __name__=='__main__':
    with PdfPages(E.parent/'wind-regions.pdf',metadata={'CreationDate':None,'ModDate':None}) as doc:
        for j in [0,1]:
            fig=plot(Path(sys.argv[1]),j)
            doc.savefig(fig,dpi=180)
            plt.close(fig)
