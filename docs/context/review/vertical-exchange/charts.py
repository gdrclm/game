"""Common-scale maps, residuals and along-flow release. No smoothing."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import sys,json
from pin import HERE,PAIRS,DX
from maps import panel


def section(path):
    profile=json.loads((HERE/'evidence/profile.json').read_bytes())['section']
    records=json.loads((HERE/'evidence/local.json').read_bytes())['section']
    xx=np.arange(len(profile))-8
    paper='#f8f6f0'
    ink='#173544'
    fig,ax=plt.subplots(3,1,figsize=(11,9),sharex=True,facecolor=paper)
    fig.subplots_adjust(left=.11,right=.96,bottom=.10,top=.85,hspace=.22)
    fig.text(.11,.94,'2027808484   /   Сечение вдоль притока',fontsize=20,weight='bold',color=ink)
    fig.text(.11,.896,'Сутки без пополнения   •   52 шага   •   ячейка 0 — максимум годовых осадков (79, 0)',color=ink,fontsize=12)
    ax[0].fill_between(xx,0,[r['zKm'] for r in profile],color='#8a7563',alpha=.9)
    ax[0].set_ylabel('Высота, км')
    ax[1].set_ylabel('Осадки, кг/м²')
    ax[2].set_ylabel('Пар, кг/м²')
    for axis in ax:
        axis.axvline(0,color='#486778',lw=1,ls=':')
        axis.grid(axis='y',color='0.85',lw=.6)
        axis.set_axisbelow(True)
        axis.set_xticks(xx)
        axis.set_facecolor('#fffefa')
        axis.spines[['right','top']].set_visible(False)
    for tau,flat,ls,color,label in [
        ('1000',True,'-','#1e8069','Плоский контроль'),
        ('0',False,'-','#163d68','Мгновенно'),
        ('1000',False,'--','#ea8621','1000 с'),
        ('10000',False,':','#941c59','10 000 с')]:
        obs=next(r for r in records if r['steps']==52 and r['tau']==tau and r['flat']==flat)
        for j,k in enumerate(['P','vapor'],1):
            ax[j].plot(xx,obs[k],ls=ls,color=color,lw=2.1,label=label)
    ax[0].legend(*ax[1].get_legend_handles_labels(),loc='upper left',fontsize=10,frameon=False)
    ax[2].set_xlabel('Смещение вдоль сечения, шаг сетки 124,76 км')
    fig.text(.11,.02,'Кривые при разных временах обмена почти совпадают. Сохраняется боковой приток всей сетки.',color=ink)
    fig.savefig(path/'section.png',dpi=145)
    plt.close(fig)


if __name__=='__main__':
    t,out=map(Path,sys.argv[1:])
    section(out)
    data=t/'map'
    data.mkdir(exist_ok=True)
    for pair in PAIRS:
        name=str(pair['integrated']['seed'])+'.npz'
        a=np.load(t/'wall'/name)
        with np.load(t/'wall-v'/name) as w,np.load(t/'seam-v'/name) as s:
            p=w['precip']
            np.savez(data/name,z=a['z'],old=a['precip'],new=p,seam=s['precip'],
                snow=w['snow'],days=w['snowDays'],melt=w['melt'],delta=p-a['precip'])
    mass=[0,10,100,1000,10000,100000]
    spec=lambda text,k:(text,lambda d:d[k],'magma',mass)
    panel(data,out,'rain.png','Вертикальный обмен   /   осадки за третий год',
          'кг/м² за 360 суток, шкала ln(1 + x). Профиль рельефа и границы суши неизменны.',
          [spec('Мгновенно   ·   стенка','old'),spec('1000 с   ·   стенка','new'),spec('1000 с   ·   шов X','seam')])
    panel(data,out,'storage.png','Хранение воды   /   стенка, обмен 1000 с',
          'Масса в кг/м² по шкале ln(1 + x). Справа — доля подшагов со снегом на конце, без оценки непрерывности.',
          [('Снег на конец года',lambda d:d['snow'],'inferno',[0,10,100,1000,10000,150000]),
           spec('Таяние за год','melt'),('Снег на конце шага',lambda d:d['days']/360,'viridis',[0,.25,.5,.75,1])])
