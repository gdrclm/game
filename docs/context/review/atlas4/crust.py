"""Surface formation, typed mass ledger and provenance. No admission or strategy imports."""
from dataclasses import dataclass
from functools import partial
import numpy as np
from scipy.sparse import csr_matrix, diags

from settings import VERSION
from seeds import inputs,birth
from sphere import N
from pin import KM,SHAPE,digest,DAY
from geology import DISTANCE,plates,face_axes,transfer,REFERENCE,solve
from heritage import free,wind
from processes import feed,abrade,feed_oceanic


@dataclass
class Surface:
    fields: dict
    proof: dict
    contact: dict
    centres: list
    # Each column indexes an original material parcel (before pooling by root).
    motion: csr_matrix
    sediment: csr_matrix
    initial: np.ndarray
    final: np.ndarray
    magma: np.ndarray

    def grid(self):
        return {k:v.reshape(SHAPE) for k,v in self.fields.items()}


def address(a):
    return digest(a.indptr,a.indices,a.data)


def movement(p,raw,mode='observed',steps=1):
    if mode not in ('observed','rigid','still') or type(steps) is not int or steps<1:
        raise ValueError('motion trial')
    owners,omega = plates(p,raw)
    if mode=='rigid':
        omega = np.broadcast_to(omega[0],omega.shape)
    elif mode=='still':
        omega *= 0
    step,_,gap,shear,cfl = transfer(p,face_axes(p),owners,omega,DISTANCE/steps)
    mat = step
    for _ in range(steps-1):
        mat = step @ mat
    assert abs(mat.sum(axis=0).A1-1).max()<1e-12
    strain = mat.sum(axis=1).A1-1
    if mode!='observed':
        assert abs(strain).max()<1e-12 and not gap.any()
    return owners,mat,strain,gap,shear,cfl


def balances(a,roots,motion,sediment,magma,final):
    inherit = csr_matrix((np.ones(N),(np.arange(N),roots)),shape=(N,N))
    original = inherit.T@a
    result = []
    # Source columns include both thickness and mass. Sediment takes the coastal
    # path only once. Mantle input is separate and does not acquire a crust parent.
    for j in range(a.shape[1]):
        transfer = sediment if j<6 else motion
        recovered = (transfer@diags(a[:,j])@inherit).sum(axis=0).A1
        result.append(float(np.max(abs(recovered-original[:,j])/np.maximum(original[:,j],1))))
    total = np.max(abs(final.sum(0)-a.sum(0)-magma.sum(0))/np.maximum(a.sum(0),1))
    assert max(result)<1e-10 and total<1e-10 and final.min()>=0 and np.isfinite(final).all()
    weighted = motion@diags(a[:,7::2].sum(1))@inherit
    assert np.allclose(weighted.sum(axis=1).A1+magma[:,7::2].sum(1),final[:,7::2].sum(1))
    major = np.asarray(weighted.argmax(axis=1)).ravel()
    share = weighted.max(axis=1).toarray().ravel()/final[:,7::2].sum(1)
    return result,float(total),major,share


def form(p,inp,origin,*,mode='observed',steps=1,potential=1320.,windScale=1.):
    return assemble(p,inp,origin,mode,steps,potential,windScale,transport_classes=None)


def assemble(p,inp,origin,mode,steps,potential,windScale,*,transport_classes):
    # The historical entry point keeps its own expression and field set.
    a,q,parent,roots,field = origin
    W = inp['W']['equivalentDepth']
    owners,mat,strain,gap,shear,cfl = movement(p,inp['motion'],mode,steps)
    compressed = mat@a
    basalt = a[q==0].mean(0)
    if transport_classes is None:
        mix = (mat@q)/(1+strain)
        assert mix.min()>=-1e-12 and mix.max()<=1+1e-12
        mix = mix.clip(0,1)
        supply = feed(p,compressed,strain,mix,basalt,potential)
    else:
        mix,ocean = transport_classes(mat,q)
        if not (np.all((mix>=0)&(mix<=1)) and np.allclose(mix+ocean,1.,atol=2.e-15,rtol=0.)):
            raise ValueError('incompatible transport shares')
        supply = feed_oceanic(p,compressed,strain,ocean,basalt,potential)
    magma,stock,debit,openings,groups,centres,ledger = supply
    pre = compressed+magma
    loaded = partial(solve,W=W)
    before,_ = loaded(free(pre)-REFERENCE/KM)
    if not np.isfinite(windScale) or windScale<0:
        raise ValueError('shore wind scale')
    raw = wind(p,inp['wind'])*windScale
    final,surf,coast = abrade(p,before,pre,raw)
    z,level = loaded(free(final)-REFERENCE/KM)
    sediment = surf@mat
    errors,total,major,share = balances(a,roots,mat,sediment,magma,final)
    capacity = free(compressed)/(1+strain)
    bed = capacity-REFERENCE/KM
    uplift = capacity*strain
    erosion = free(final)-free(pre)
    igneous = free(magma)
    assert np.max(abs(bed+uplift+igneous+erosion-free(final)+REFERENCE/KM))<1e-12
    quiet,_ = loaded(free(a)-REFERENCE/KM)
    moved,_ = loaded(free(compressed)-REFERENCE/KM)
    bare,_ = loaded(bed)
    # Diagnostic removal of only the extensional term. W is unchanged. These
    # load decompositions are not alternative mass-conserving geological histories.
    noOpening,_ = loaded(bed+np.maximum(uplift,0)+igneous+erosion)
    noCompression,_ = loaded(bed+np.minimum(uplift,0)+igneous+erosion)
    fields = dict(z=z,bed=bed,q=mix,owners=owners,uplift=uplift,igneous=igneous,abrasion=erosion,
                  parent=parent,roots=roots,major=major,share=share,quiet=quiet,moved=moved,
                  before=before,reliefOnly=bare,noOpening=noOpening,noCompression=noCompression,
                  strain=strain,meltStock=stock,meltDebit=debit,opening=openings,feedZone=groups)
    proof = dict(seed=inp['seed'],W=W,mode=mode,steps=steps,cfl=cfl,source=digest(parent,roots,a,field),
                 levelV=level,waterErrorV=float(np.maximum(-z,0).mean()-W),z=digest(z),
                 finalStock=digest(final),original=a.sum(0).tolist(),external=magma.sum(0).tolist(),
                 final=final.sum(0).tolist(),rootErrors=errors,maxRootError=max(errors),error=total,
                 motion=address(mat),sediment=address(sediment),gap=digest(gap),shear=digest(shear),
                 mantle=ledger,coast=coast)
    if transport_classes is not None:
        fields['oceanShare']=ocean
        proof['classTransfer']=digest(mix,ocean)
    return Surface(fields,proof,dict(gap=gap,shear=shear),centres,mat,sediment,a,final,magma)


def generate(p,d,seed,**kw):
    return form(p,inputs(seed),birth(p,d,seed),**kw)
