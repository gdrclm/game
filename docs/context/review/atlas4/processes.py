"""Isentropic dry end member and work-limited surf transfer on actual mobile stocks."""
import numpy as np
from scipy.sparse import csr_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.integrate import cumulative_trapezoid

from settings import VERSION
from pin import KM, DAY
from geology import N, RHO
from vertical import G

WATER = 1020.   # kg/m³
TOTAL_MASS = 1e6  # (km × g/cm³) to kg/m²
CP, ALPHA, DS = 1250., 3.e-5, 300.
T0 = 273.15


def phases(P, F):
    """Katz dry peridotite, inverse F(P,T). GPa, mass fraction -> kelvin."""
    s = 1085.7+132.9*P-5.1*P**2
    l = 1475.+80.*P-3.2*P**2
    h = 1780.+45.*P-2.*P**2
    out = .17/(.50+.08*P)
    t = s+(l-s)*out**(2/3)
    return T0+np.where(F<=out, s+(l-s)*F**(2/3),
                       t+(h-t)*(np.maximum(F-out,0)/(1-out))**(2/3))


def available(Ptop, potential, bins=2048):
    if not np.isfinite(Ptop).all() or Ptop.min()<0 or not 0 < potential < 1500 or bins<2:
        raise ValueError('dry mantle profile')
    P = np.linspace(0,4,bins+1)
    dry = (potential+T0)*np.exp(ALPHA*P*1e9/(RHO*1000*CP))
    low = np.zeros_like(P)
    high = np.ones_like(P)
    melted = phases(P,low)<dry
    if melted[-1] or (phases(P,high) < dry).any():
        raise ValueError('mantle integration extent')
    for _ in range(48):
        mid = (low+high)/2
        more = phases(P,mid)*np.exp(mid*DS/CP)<dry
        low,high = np.where(more,mid,low),np.where(more,high,mid)
    # Upper inventory over a vertical unit area. Below the solidus F is exactly zero.
    F = np.where(melted, low, 0.)
    residual = phases(P,F)*np.exp(F*DS/CP)-dry
    assert np.max(abs(residual[melted]),initial=0)<1e-8
    assert np.all(np.diff(F)<=1e-12) and np.all(F>=0)
    integral = cumulative_trapezoid(F,P,initial=0)*1e9/G
    capacity = integral[-1]-np.interp(Ptop,P,integral)
    assert np.all(capacity>=0)
    return capacity


def feed(p, compressed, strain, q, basalt, potential=1320., bins=2048):
    # All dimensions are area averages. Reference basalt excludes mobile sediment.
    if compressed.min()<0 or np.any((q<0)|(q>1)) or not np.isfinite(compressed).all():
        raise ValueError('invalid substrate')
    # Historical complement, retained byte-for-byte on the old paths.
    return feed_oceanic(p,compressed,strain,1-q,basalt,potential,bins)


def feed_oceanic(p,compressed,strain,ocean,basalt,potential=1320.,bins=2048):
    if (ocean.shape!=strain.shape or compressed.shape[0]!=len(ocean) or
        not np.isfinite(ocean).all() or not np.isfinite(strain).all() or
        not np.isfinite(compressed).all() or np.any((ocean<0)|(ocean>1)) or compressed.min()<0):
        raise ValueError('invalid transported substrate')
    ref = basalt.copy()
    ref[:6] = 0
    full = ref[1::2].sum()*TOTAL_MASS
    if not np.isfinite(full) or full<=0:
        raise ValueError('empty igneous reference')
    P = compressed[:,1::2].sum(1)*TOTAL_MASS*G/1e9
    stock = available(P,potential,bins)
    opened = np.where(strain < -1e-12, -strain, 0)*ocean
    supplied = np.minimum(stock,full)*opened
    # Remnant is unextracted mantle melt, not a second crustal layer.
    left = stock-supplied
    assert left.min()>=0 and np.isfinite(supplied).all()
    incoming = supplied[:,None]*ref[None,:]/full
    mass = incoming[:,1::2].sum(1)*TOTAL_MASS
    assert np.max(abs(left+mass-stock)/np.maximum(1,stock))<1e-12
    assert not incoming[:,:6].any()
    usable = mass > 0
    mask = usable[p.i] & usable[p.j]
    graph = csr_matrix((np.ones(mask.sum()),(p.i[mask],p.j[mask])),shape=(N,N))
    _,groups = connected_components(graph,directed=False)
    centres = []
    for group in np.unique(groups[usable]):
        ids = np.flatnonzero(groups==group)
        peak = int(ids[mass[ids].argmax()])
        centres.append(dict(id=f'feed/{peak}',peak=peak,count=len(ids),kg=float(mass[ids].sum()*p.area),
                            maxKgM2=float(mass[peak])))
    assert np.isclose(sum(c['kg'] for c in centres),mass.sum()*p.area,rtol=1e-12)
    proof = dict(potentialC=potential,referenceKgM2=float(full),supplyLimited=int(((stock<full)&(opened>0)).sum()),
                 opening=int((opened>0).sum()),active=int(usable.sum()),centres=len(centres),
                 availableKg=float(stock.sum()*p.area),emplacedKg=float(mass.sum()*p.area),
                 remnantKg=float(left.sum()*p.area),maxKgM2=float(mass.max()))
    return incoming,stock,mass,opened,groups,centres,proof


def abrade(p,z,before,air,seconds=90*DAY):
    """One finite work interval. Only mobile sediment may change cells."""
    if seconds<0 or not np.isfinite(seconds) or (before<0).any() or not np.isfinite(air).all():
        raise ValueError('invalid shore process')
    i,j = p.i,p.j
    edge = ((z[i]>0)&(z[j]<0))|((z[j]>0)&(z[i]<0))
    wet = np.where(z[i]<0,i,j)[edge]
    dry = np.where(z[i]>0,i,j)[edge]
    if not edge.any():
        return before.copy(),diags(np.ones(N),format='csr'),dict(edges=0,erodedKg=0.,spentJ=0.,waveJ=0.,windJ=0.)
    v = p.xyz[dry]-p.xyz[wet]
    v /= np.linalg.norm(v,axis=1)[:,None]
    u = np.maximum((air[wet]*v).sum(1),0)
    span = p.length[edge]
    run = p.distance[edge]
    depth = -z[wet]*KM*1e3
    X = G*(run/2)/np.maximum(u**2,1e-20)
    hs = np.minimum(.78*depth, .283*u**2/G*np.tanh(.0125*X**.42))
    period = 7.54*u/G*np.tanh(.077*X**.25)
    possible = WATER*G**2*hs**2*period/(64*np.pi)*span*seconds
    # Every water cell has one budget, even where two faces touch the same neighbour.
    airPower = 1.225*.0012*np.linalg.norm(air,axis=1)**3*p.area
    totals = np.bincount(wet,possible,minlength=N)
    cap = np.minimum(1,airPower*seconds/np.maximum(totals,1.e-30))
    work = cap[wet]*possible
    assert np.all(np.bincount(wet,work,minlength=N) <= airPower*seconds*(1+1e-12))
    height = before[:,:6:2].sum(1)*1e3
    mass = before[:,1:6:2].sum(1)*TOTAL_MASS
    density = np.divide(mass,height,out=np.zeros(N),where=height>0)
    if ((density<=WATER)&(height>0)).any() or ((height==0)!=(mass==0)).any():
        raise ValueError('mobile layer density')
    slope = (z[dry]-z[wet])*KM*1000/run
    width = np.minimum(hs/slope,run/2)
    fraction = span*width/p.area*np.minimum(1,hs/.78/np.maximum(height[dry],1e-30))
    cost = G*(1-WATER/np.maximum(WATER,density[dry]))*hs/2  # J per kg
    request = np.divide(work,p.area*mass[dry]*cost,out=np.zeros_like(work),where=cost>0)
    share = np.minimum(request,fraction)
    share /= np.maximum(1,np.bincount(dry,share,minlength=N)[dry])
    debit = np.bincount(dry,share,minlength=N)
    spent = share*mass[dry]*p.area*cost
    assert np.all(spent<=work*(1+1e-12)) and debit.max()<=1+1e-12
    transport = csr_matrix((share,(wet,dry)),shape=(N,N))+diags(np.maximum(0,1-debit))
    assert np.max(abs(transport.sum(axis=0).A1-1)) < 1e-12
    after = before.copy()
    after[:,:6] = transport@before[:,:6]
    eroded = debit@mass*p.area
    gain = (after[z<0,1:6:2]-before[z<0,1:6:2]).sum()*p.area*TOTAL_MASS
    assert np.isclose(gain,eroded,rtol=1e-9,atol=1.)
    info = dict(edges=len(dry),exposed=int((u>0).sum()),active=int((share>0).sum()),
                erodedKg=float(eroded),spentJ=float(spent.sum()),waveJ=float(work.sum()),
                windJ=float(airPower[np.unique(wet)].sum()*seconds),peakHsM=float(hs.max()),
                energyLimited=int(((request<fraction)&(cost>0)).sum()))
    return after, transport, info
