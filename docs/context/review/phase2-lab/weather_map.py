"""Independent annual head, coast exposure and effects measured by the two readers."""
from hashlib import sha256
from pathlib import Path
import numpy as np
import sys
import json
from transit_plot import page,map_area,scale,E,read,plt,PdfPages,INK,BLUE,HOT
from ground import read_solid
from proof4 import fingerprint


def sources(out):
    proof=read(E/'weather-checks.json')+[z['result'] for z in read(E/'extended-records.json')]
    worlds=[]
    for p in (5,6,10,11):
        a=next(v for v in proof if v['i']==p)
        u=a['proof']
        s=u['seed']
        q=out/u['mode']/'bound'
        def get(suffix,receipt):
            raw=(q/f'{s}-{suffix}.json').read_bytes()
            assert sha256(raw).hexdigest()==u[receipt]
            return json.loads(raw)
        t=get('weather','source')
        packet=get('weather-records','sha')
        m,x=read_solid(out,s)
        assert fingerprint(m)==u['ground']
        assert t['origin']==u['origin']==packet['origin']
        z=x['z']
        load=np.asarray(t['storm'])
        wear=np.asarray(packet['decay'],float)
        assert np.isfinite(load).all() and np.array_equal(np.isfinite(wear),z>0)
        worlds.append((s,z,load,wear,a))
    return worlds


def charts(views,k):
    title=['Климатический напор у поверхности','Износ на сухой стороне берега'][k]
    note=['Материки и акватории   •   36 ожидаемых пиков за 360 суток   •   Граница суши обведена линией',
          'Нагрузка через соседние водные грани   •   На суше вдали от границы износ равен нулю   •   Вода показана белым'][k]
    fig=page(title,note,k+1)
    for j,(s,z,load,wear,r) in enumerate(views):
        first=[f'напор основного моря  {r["sea"]["pressure"]:.4f}',
               f'{r["wear"]["n"]} участков   ·   средний износ  {r["wear"]["mean"]:.4f}'][k]
        top=.477-.372*(j//2)
        left=.045+.47*(j%2)
        q,ax=map_area(fig,left,top,.415,z,[load,wear][k],f'{s}   ·   '+first,
              cmap=['viridis','YlOrRd'][k],vmin=0,vmax=(.60,.30)[k])
        if k:
            ax.collections[-1].set_linewidth(.15)
            y,x=np.divmod(np.flatnonzero(wear>0),256)
            ax.scatter(x,y,c=wear[wear>0],cmap='YlOrRd',vmin=0,vmax=.30,s=3.1,
                       linewidths=0,marker='s',rasterized=True)
    if k==0:
        scale(fig,q,.045,.066,.401,['0','0,15','0,30','0,45','≥ 0,60'],[0,.15,.3,.45,.6])
        foot='Квадрат скорости относительно 24,5 м/с с ограничением в единице.'
        sub='Напор моря учитывает также геометрию всей акватории.'
    else:
        scale(fig,q,.045,.066,.401,['0','0,10','0,20','≥ 0,30'],[0,.10,.20,.30])
        foot='Внутри участка вес контакта пропорционален его длине.'
        sub='Среднее в заголовке рассчитано по участкам с одинаковым весом.'
    fig.text(.51,.067,foot,color=INK,size=9)
    fig.text(.51,.041,sub,color=INK,size=9)
    return fig


def response(rows,views):
    fig=page('Что меняет расчёт ритма штормов',
        'Фактический результат StormCadenceInterpreter   •   Среднее модулей изменений по всем полосам каждого мира',3)
    x=np.arange(len(rows))
    labels=[str(v[0]) for v in views]
    ax=fig.add_axes([.09,.512,.855,.235])
    for n,(name,title,col) in enumerate([('calm','Убран ветер над морем',BLUE),('shut','Закрыто главное море','#639867'),
            ('names','Сменена метка типа моря',HOT),('labels','Сняты метки климата','#b66a34')]):
        y=[v[name]['rhythm']['stormCadence']['mean'] for v in rows]
        bars=ax.bar(x+(n-1.5)*.198,y,width=.178,label=title,color=col)
        ax.bar_label(bars,fmt='%.4f',size=8.5,padding=2)
    ax.set_ylim(0,.086)
    ax.set_xticks(x,labels=labels)
    ax.legend(ncol=4,frameon=False,bbox_to_anchor=(0.,1.02,1.,.2),loc='lower left',mode='expand',fontsize=9.4)
    ax.tick_params(labelsize=9)
    ax.spines[['top','right']].set_visible(False)
    ax.set_ylabel('Разность индекса',size=9)
    fig.text(.045,.425,'Участки на общем побережье',fontsize=14,weight='bold',color=INK)
    fig.text(.045,.386,'Первые три опыта затрагивают главное море. Справа показано среднее изменение качества гавани при снятии напора.',color=INK,fontsize=10)
    xs=[.045,.24,.425,.615,.79]
    names=['Мир','Профили','Длина, тыс. км','Только суша','Только вода']
    for pos,name in zip(xs,names):
        fig.text(pos,.33,name,color=BLUE,weight='bold',size=10)
    for j,((s,_,_,_,a),source) in enumerate(zip(views,rows,strict=True)):
        assert source['seed']==s and source['input']==a['proof']['records']
        def response(k):
            return a['isolate'][k]['harborQualityScore']['absolute']
        data=[str(s),str(a['coast']['n']),f"{a['sea']['km']/1000:.2f}",f"{response('bank'):.5f}",f"{response('approach'):.5f}"]
        for pos,value in zip(xs,data):
            fig.text(pos,.282-.048*j,value,color=INK,size=10)
    fig.text(.045,.080,'Длина относится к основному морю. Профили включают все акватории. Три независимых компонента высадки сохраняются.',color=INK,fontsize=9.4)
    fig.text(.045,.042,'Верхний график выявляет зависимость действующего интерпретатора от имён. Физические входы в опытах с текстом закреплены.',color=HOT,fontsize=9.4)
    return fig


if __name__=='__main__':
    out=Path(sys.argv[1])
    v=sources(out)
    with PdfPages(E.parent/'weather.pdf',metadata={'CreationDate':None,'ModDate':None}) as doc:
        for chart in (charts(v,0),charts(v,1),response(read(E/'weather-read.json'),v)):
            doc.savefig(chart,dpi=160)
            plt.close(chart)
