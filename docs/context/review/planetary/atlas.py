"""Plot native chart observations and the same finite volumes on Mollweide maps."""
import sys,json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import FuncNorm,TwoSlopeNorm
from matplotlib import colormaps
import numpy as np
from pin import PAIRS,SHAPE,KM
from sphere import Planet,N

INK='#143043'
PAPER='#faf8f2'
TEAL='#006c69'
plt.rcParams.update({'text.color':INK,'font.family':'DejaVu Sans',
    'axes.labelcolor':INK,'axes.titlecolor':INK,'xtick.color':INK,'ytick.color':INK})


def index(x,y,z):
    # Invert Lambert and concentric map with the actual half-cell boundaries.
    r=np.sqrt(1-np.abs(x))
    theta=np.arctan2(np.abs(z),np.abs(y))*4/np.pi
    a=np.sign(y)*r*np.minimum(1,2-theta)
    b=np.sign(z)*r*np.minimum(1,theta)
    def cell(q):
        return np.clip(np.floor(64*(q+1)).astype(int),0,127)
    return cell(-b)*256+np.where(x>=0,cell(a),255-cell(a))


def mollweide():
    p=Planet()
    assert np.array_equal(index(*p.xyz.T),np.arange(N))
    a,b=np.meshgrid((np.arange(960)+.5)/480-1,1-(np.arange(480)+.5)/240)
    ok=a*a+b*b<=1
    t=np.arcsin(b)
    lat=np.arcsin((2*t+np.sin(2*t))/np.pi)
    lon=np.pi*a/np.cos(t)
    return index(np.cos(lon)*np.cos(lat),np.sin(lon)*np.cos(lat),np.sin(lat)),ok


def plot(t,out):
    frame,inside=mollweide()
    sets=[]
    for pair in PAIRS:
        seed=str(pair['integrated']['seed'])
        def arrays(mode):
            with np.load(t/mode/(seed+'.npz')) as file:
                return dict(file)
        def rain(a):
            return (a['rain']+a['snowfall']).sum(axis=0)
        m=arrays('planet')
        fast=rain(arrays('fast'))
        control=arrays('original')
        annual=rain(m)
        sets.append((seed,m['z'],[
            (control['precip'],fast,annual),
            (m['z']*KM,annual,annual-fast),
            (m['snow'][-1],m['melt'].sum(axis=0),m['film'][-1])]))
    mass=[0,10,100,1000,10000,60000]
    log=lambda n:FuncNorm((np.log1p,np.expm1),vmin=0,vmax=n)
    precip=('magma',log(mass[-1]),mass)
    terrain=('BrBG_r',TwoSlopeNorm(0,-12,14),[-12,-6,0,7,14])
    delta=('RdBu_r',FuncNorm((np.arcsinh,np.sinh),vmin=-10000,vmax=10000),[-10000,-100,0,100,10000])
    stock=('inferno',log(150000),mass[:-1]+[150000])
    pages=[
        ('rain','Что меняет перенос конденсата',
         'Осадки третьего года в кг/м². Один и тот же ID ячейки во всех трёх столбцах. Вид в исходных координатах.',
         ['L   /   стенка','M   /   сразу на поверхность','M   /   два облачных запаса'],
         [precip]*3,'Белая линия — уровень воды. Шкала ln(1 + x). Левая панель сохраняет прежнюю физику L.'),
        ('planet','Поверхность и осадки на сфере',
         'Равноплощадная проекция Мольвейде. Справа показан эффект задержки при неизменной сферической геометрии.',
         ['Высота и глубина, км','За третий год, кг/м²','Изменение, кг/м²'],
         [terrain,precip,delta],'Справа красный означает прирост, синий — убыль. Шкалы линейная, ln(1 + x) и asinh(x).'),
        ('cold','Где остаётся вода',
         'Снег и плёнка на конец третьего года. Таяние за весь третий год. Единица измерения — кг/м² полной ячейки.',
         ['Снежный запас','Таяние','Тёплая плёнка на суше'],
         [stock]*3,'Плёнка учитывает только жидкость при разрешённом обмене. Шкала ln(1 + x). Источники питья не определялись.')]
    meta={'CreationDate':None,'ModDate':None,'Title':'Paths 06-A2-M'}
    with PdfPages(out/'atlas.pdf',metadata=meta) as pdf:
        for page,(name,title,sub,labels,formats,note) in enumerate(pages):
            fig=plt.figure(figsize=(14,11),facecolor=PAPER)
            fig.text(.055,.949,title,fontsize=23,weight='bold')
            fig.text(.945,.956,f'PATHS    /    06-A2-M     •     0{page+1}',ha='right',fontsize=11,color=TEAL)
            fig.text(.055,.91,sub,fontsize=12)
            for x,(label,(cmap,norm,ticks)) in enumerate(zip(labels,formats)):
                left=.081+.297*x
                fig.text(left+.138,.862,label,fontsize=12,weight='bold',ha='center')
                for j,(seed,z,data) in enumerate(sets):
                    ax=fig.add_axes([left,.665-.186*j,.278,.177])
                    v=data[page][x].reshape(SHAPE)
                    def raster(a):
                        return np.ma.array(a.ravel()[frame],mask=~inside) if page else a.reshape(SHAPE)
                    cm=colormaps[cmap].copy()
                    cm.set_bad(PAPER)
                    im=ax.imshow(raster(v),norm=norm,cmap=cm,interpolation='nearest')
                    if not page or (x==1 and page==1):
                        ax.contour(raster(z>0),levels=[.5],colors='white',linewidths=.32,alpha=.6)
                    ax.set_axis_off()
                    if not x:
                        fig.text(.057,.752-.186*j,seed,fontsize=11,weight='bold',va='center',rotation=90)
                bar=fig.colorbar(im,cax=fig.add_axes([left+.006,.081,.266,.011]),orientation='horizontal')
                bar.set_ticks(ticks,labels=[str(k).replace('-','−') for k in ticks])
                bar.outline.set_visible(False)
                bar.ax.tick_params(labelsize=9,length=2)
            fig.text(.055,.021,note,fontsize=10)
            pdf.savefig(fig,dpi=160)
            fig.savefig(out/(name+'.png'),dpi=145)
            plt.close(fig)


if __name__=='__main__':
    plot(*map(Path,sys.argv[1:]))
