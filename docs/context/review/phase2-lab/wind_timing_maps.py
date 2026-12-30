"""Measured waveforms and actual modelled thresholds in separate panels."""
import sys
import numpy as np
from pathlib import Path
from transit_plot import page,plt,PdfPages,E,read,INK,BLUE,HOT
from route_state import content,unpack
from wind_pulse import metrics,VERSION


def draw(pdf,root,row,j):
    s=row['seed']
    bundle=unpack(root/row['mode']/'bound'/f'{s}-pulse.npz')
    assert content(bundle)==row['fields']
    a=bundle['conditional']
    land=bundle['land'].reshape(128,256)
    n,m=map(int,a[:,2:,0].sum(0))
    fig=page(f'Ветровая нагрузка  ·  {s}',
        f'Начала эпизодов по ячейкам    /    от 17,2 м/с   {n:,}    /    от 24,5 м/с   {m:,}    /    шаг 6 ч'.replace(',',' ').replace('17 2','17,2').replace('24 5','24,5'),j)
    p=metrics(a[:,0])
    c=metrics(bundle['interleaved'][:,0])
    for ix,(v,title,cap,cmap) in enumerate((
        (p[:,0],'Нарастания по всем уровням',.08,'viridis'),
        (p[:,2],'Резкость подъёма',.15,'viridis'),
        (p[:,1],'Повтор за десять суток',1.,'Blues'),
        (c[:,0]-p[:,0],'Сдвиг при перестановке',.12,'magma'),
        (a[:,2,0],'Начала от 17,2 м/с',42.,'plasma'),
        (a[:,3,0],'Начала от 24,5 м/с',4.,'plasma'))):
        x=.045+(ix%3)*.311
        y=.561-(ix//3)*.334
        ax=fig.add_axes([x,y,.287,.219])
        low=.75 if ix==2 else 0
        high=cap
        assert np.isfinite(v).all()
        lim='both' if v.min()<low and v.max()>high else 'max' if v.max()>high else 'min' if v.min()<low else 'neither'
        im=ax.imshow(v.reshape(128,256),interpolation='nearest',cmap=cmap,vmin=low,vmax=high)
        ax.contour(land,levels=[.5],colors='#ffffff',linewidths=.2,alpha=.65)
        ax.set_title(title,size=10,color=INK,loc='left',pad=6,weight='bold')
        ax.set(xticks=[],yticks=[])
        ax.spines[:].set_visible(False)
        cb=fig.colorbar(im,cax=fig.add_axes([x,y-.025,.287,.012]),orientation='horizontal',extend=lim)
        cb.ax.tick_params(labelsize=8,colors=INK)
    fig.text(.045,.100,'Перестановка сохраняет все наблюдения в каждой декаде. Белые линии показывают берега. Частота относится к адресам сетки.',size=10,color=BLUE)
    fig.text(.045,.055,'Один эпизод ветра может охватывать много ячеек. Отдельные начала в каждой из них нельзя суммировать как число разных штормов.',size=10,color=HOT)
    pdf.savefig(fig)
    plt.close(fig)


if __name__=='__main__':
    data=read(E/'wind-series-owner.json')
    assert data['version']==VERSION
    with PdfPages(E.parent/'wind-timing.pdf',metadata={'CreationDate':None,'ModDate':None}) as pdf:
        for j,r in enumerate(data['worlds'],1):
            draw(pdf,Path(sys.argv[1]),r,j)
