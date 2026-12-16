"""Common scales and original cell boundaries. No spatial interpolation."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize,FuncNorm
from matplotlib.ticker import FixedLocator
import sys
import numpy as np
from worlds import PAIRS


def panel(folder,out,name,title,subtitle,specs):
    paper='#f8f6f0'
    ink='#173544'
    plt.rcParams.update({'text.color':ink,'axes.labelcolor':ink,'xtick.color':ink,
                         'font.size':11,'font.family':'DejaVu Sans'})
    fig,axes=plt.subplots(4,3,figsize=(15,12),facecolor=paper)
    fig.subplots_adjust(left=.052,right=.982,bottom=.094,top=.855,wspace=.055,hspace=.095)
    fig.text(.052,.956,title,fontsize=23,weight='bold')
    fig.text(.052,.919,subtitle,fontsize=13)
    for i,pair in enumerate(PAIRS):
        seed=pair['integrated']['seed']
        with np.load(folder/f'{seed}.npz') as d:
            for j,(label,key,cm,ticks) in enumerate(specs):
                ax=axes[i,j]
                a=key(d)
                assert a.max()<=ticks[-1] and a.min()>=ticks[0],(label,a.max())
                norm=(FuncNorm((np.log1p,np.expm1),0,ticks[-1]) if ticks[-1]>1
                      else Normalize(ticks[0],ticks[-1]))
                im=ax.imshow(a,cmap=cm,norm=norm,interpolation='nearest')
                ax.contour(d['z'],levels=[0],colors='#ffffff',linewidths=.32,alpha=.72)
                ax.set_xticks([])
                ax.set_yticks([])
                for spine in ax.spines.values():
                    spine.set_visible(False)
                if i==0:
                    ax.set_title(label,fontsize=13,pad=8,weight='bold',color=ink)
                if j==0:
                    ax.set_ylabel(str(seed),fontsize=12,weight='bold',labelpad=10)
                if i==3:
                    pos=ax.get_position()
                    cax=fig.add_axes([pos.x0,.066,pos.width,.012])
                    cbar=fig.colorbar(im,cax=cax,orientation='horizontal',ticks=FixedLocator(ticks))
                    cbar.outline.set_visible(False)
                    labels=cbar.ax.get_xticklabels()
                    labels[0].set_ha('left')
                    labels[-1].set_ha('right')
                    cbar.ax.tick_params(labelsize=10,length=2)
    fig.text(.052,.015,'06-A2-L   /   D     •     256 × 128     /     Белая линия — уровень воды L. Верх карты соответствует нулевой строке.',fontsize=11)
    fig.savefig(out/name,dpi=150)
    plt.close(fig)


if __name__=='__main__':
    folder,out=map(Path,sys.argv[1:])
    mass=[0,10,100,1000,10000,250000]
    unit=[0,.25,.5,.75,1]
    panel(folder,out,'water.png','Потоки и запасы воды',
          'Третий год   /   Масса в кг/м² по шкале ln(1 + x). Доля насыщения столба показана линейно.',
          [('Осадки за год',lambda d:d['precip'],'magma',mass),
           ('Средняя доля насыщения',lambda d:d['rh'],'viridis',unit),
           ('Снег на конец года',lambda d:d['stock'],'inferno',mass)])
    panel(folder,out,'projection.png','Что получает климатическая стадия',
          'Первые два поля безразмерны. Справа выделен случай, когда любое ненулевое количество осадков даёт индекс 1.',
          [('Исходная влажность L',lambda d:d['original'],'viridis',unit),
           ('Обеспеченность D',lambda d:d['wet'],'viridis',unit),
           ('P > 0 при нулевом спросе',lambda d:((d['precip']>0)&(d['demand']==0)).astype(float),'cividis',[0,1])])
