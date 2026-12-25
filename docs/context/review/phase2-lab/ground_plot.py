"""Measured map and counts. The first atlas root and the largest discrepancy are labelled."""
from pathlib import Path
import numpy as np
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from roots import read,snapshot
from sphere import Planet
from ground import read_solid,E


def axes(fig,p,q,out,s,left):
    ax=fig.add_axes([left,.55,.437,.327])
    old=snapshot(p,q,s)[1]
    src,x=read_solid(out,s)
    z=old['z'].reshape(128,256)
    assert np.array_equal(old['z']>0,x['z']>0)
    ax.imshow(z>0,cmap=ListedColormap(['#dcebf3','#fdf8ed']),interpolation='nearest')
    ax.contour(z,levels=[0],linewidths=.35,colors=['#51687a'])
    yes=x['meltDebit']>0
    bad=(old['meltDebit']>0)&~yes
    for v,color,size,marker in [(yes,'#005d58',4,'s'),(bad,'#c73e13',20,'x')]:
        y,x0=np.where(v.reshape(z.shape))
        ax.scatter(x0,y,color=color,s=size,marker=marker,linewidths=.95 if marker=='x' else 0)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlim(-.5,255.5)
    ax.set_ylim(127.5,-.5)
    ax.set_title(f"{s}    ·    {yes.sum()} подтверждено    /    {bad.sum()} без донора",loc='left',size=11,weight='bold')


def draw(q,out):
    p=Planet()
    mat=read(E/'material.json')
    solid=read(E/'solid.json')
    plt.rcParams.update({'font.size':10,'text.color':'#122e47','axes.labelcolor':'#122e47',
        'axes.edgecolor':'#b1bece','xtick.color':'#122e47','ytick.color':'#122e47'})
    fig=plt.figure(figsize=(11.7,8.27))
    fig.text(.055,.923,'Подача магмы и фактические доноры',size=22,weight='bold')
    chosen=max(mat,key=lambda v:v['falseSites'])
    axes(fig,p,q,out,mat[0]['seed'],.054)
    axes(fig,p,q,out,chosen['seed'],.511)
    fig.text(.055,.526,'■  Есть подача из открывшегося участка с океаническим материалом',color='#005d58')
    fig.text(.651,.526,'×  Нет источника в матрице переноса',color='#c73e13')
    fig.text(.055,.49,'Одинаковый масштаб. Слева первый контроль, справа максимум ошибочных адресов. Две карты в координатах сферических сеток.',size=9)
    ax=fig.add_axes([.14,.097,.385,.306])
    y=np.arange(len(mat))
    ax.set_yticks(y,[str(a['seed'])for a in mat],fontsize=9)
    current=[a['newZones'] for a in mat]
    ax.barh(y,current,color='#005d58')
    ax.barh(y,[len(a['ghosts']) for a in mat],left=current,color='#c73e13')
    ax.set_xlabel('Связные зоны после проверки и удалённые целиком',fontsize=9)
    ax.invert_yaxis()
    ax.spines[['top','right']].set_visible(False)
    ax.set_title('Зоны поступления материала',loc='left',weight='bold',pad=10,fontsize=12)
    ax=fig.add_axes([.584,.07,.37,.38])
    ax.axis('off')
    ax.text(0,.92,'Десять исходных миров',size=13,weight='bold')
    for j,(num,label) in enumerate([(sum(a['falseSites'] for a in mat),'адресов без физического источника'),
       (sum(len(a['ghosts']) for a in mat),'целых зон исключены'),
       (sum(a['partial'] for a in mat),'зон сохранились с меньшей площадью'),
       (sum(a['differences']['macroCells'] for a in solid),'макровысот изменились'),
       (sum(a['differences']['regionalCells'] for a in solid),'региональных высот изменились'),
       (sum(a['differences']['sign']+a['differences']['regionalSign']for a in solid),'смен знака относительно уровня моря')]):
        ax.text(0,.76-j*.124,str(num),weight='bold',size=14)
        ax.text(.15,.76-j*.124,label,size=10)
    fig.savefig(E.parent/'material.pdf',metadata={'CreationDate':None,'ModDate':None})
    plt.close(fig)


if __name__=='__main__':
    draw(*map(Path,sys.argv[1:3]))
