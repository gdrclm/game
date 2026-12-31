"""Conditional event counts under the frozen rank process. No new random draws."""
import json
import sys
from pathlib import Path
import numpy as np
from scipy.special import ndtri, ndtr
from scipy.integrate import quad
from wind_material import get, decode_material, content, FEATURE_NAMES, ANNUAL, WIDTH
from wind_clock import LEVELS, YEAR

VERSION = 'lab-conditional-crossings-1'


def simultaneous(a, b, rho, n=32):
    """P(X>u and Y>v), with two standard normal marginals a, b and correlation rho.

    Integrate the derivative of the bivariate normal CDF in the correlation
    parameter from independence, with correlation = sin(angle).
    """
    a, b, rho = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float), np.asarray(rho, float))
    if (not (np.isfinite(a).all() and np.isfinite(b).all() and np.isfinite(rho).all())
            or ((a < 0) | (a > 1) | (b < 0) | (b > 1) | (abs(rho) >= 1)).any()):
        raise ValueError('invalid transition')
    interior = (a > 0) & (b > 0) & (a < 1) & (b < 1) & (rho != 0)
    value = np.array(a*b, copy=True)
    if interior.any():
        i, w = np.polynomial.legendre.leggauss(n)
        u, v = -ndtri(a[interior]), -ndtri(b[interior])
        delta, total = ((u-v)*.5)**2, ((u+v)*.5)**2
        half = np.arcsin(rho[interior])*.5
        add = np.zeros_like(half)
        for k in range(n):
            r = np.sin((i[k]+1)*half)
            add += w[k]*np.exp(-delta/(1-r)-total/(1+r))
        value[interior] += half*add/(2*np.pi)
    # Reject an unsuitable numerical approximation instead of modifying probabilities.
    if ((value < np.maximum(0, a+b-1)-2.e-15) | (value > np.minimum(a,b))).any():
        raise ArithmeticError('joint probability outside admissible interval')
    return value


def law(t, level):
    if level not in LEVELS:
        raise ValueError('unknown speed')
    cdf = t['cdf']
    if (cdf.ndim != 2 or not (np.isfinite(cdf).all() and (cdf[:, 0] >= 0).all()
            and (np.diff(cdf, axis=1) >= 0).all() and (cdf[:, -1] == 1).all())):
        raise ValueError('invalid conditional CDF')
    # wind_law.draw assigns the midpoint (index + 0.5) * 0.1 m/s.
    count = int((((np.arange(cdf.shape[1])+.5)*.1) < level).sum())
    assert count == round(10*level) and 0 < count <= cdf.shape[1]
    return 1-cdf[:, count-1]


def threshold_edges(t, tags, level):
    if (tags.ndim != 2 or tags.dtype.kind not in 'iu' or tags.shape[1] != ANNUAL or
            not tags.size or tags.min() < 0 or tags.max() >= len(t['surface'])):
        raise ValueError('unknown weather state')
    all_p = law(t, level)
    kind = t['surface'][tags]
    if not (kind == kind[:, :1]).all():
        raise ValueError('surface transition outside the model')
    # Neighbors inside one block share the local memory. At a join use
    # the material memory and the actual marginals of both adjacent blocks.
    native = simultaneous(all_p, all_p, t['rho'])
    n = len(all_p)
    pairs, inverse = np.unique((tags[:, :-1].astype(np.int64)*n + tags[:, 1:]).ravel(), return_inverse=True)
    l, r = np.divmod(pairs, n)
    between = simultaneous(all_p[l], all_p[r], t['across'][t['surface'][l]])
    return all_p[tags], native[tags], between[inverse].reshape(len(tags), ANNUAL-1)


def expectation(p, repeat, across, outside):
    if (p.shape != repeat.shape or p.shape != outside.shape or outside.dtype != bool or
            p.ndim != 2 or p.shape[1] != ANNUAL or across.shape != (len(p), ANNUAL-1)):
        raise ValueError('calendar mismatch')
    within = (p-repeat)*(WIDTH-1)
    join = p[:, 1:]-across
    continued = (WIDTH-1)*repeat.sum(1) + across.sum(1)
    first, last = p[:, 0], p[:, -1]
    starts = within.sum(1) + join.sum(1)
    ends = within.sum(1) + (p[:, :-1]-across).sum(1)
    occupied = WIDTH*p.sum(1)
    if ((within < 0).any() or (join < 0).any() or not np.isfinite(occupied).all()
            or np.any(continued < 0) or np.any(occupied > YEAR)):
        raise ValueError('invalid occupancy')
    np.testing.assert_allclose(occupied, first+starts+continued, atol=1.e-12, rtol=2.e-15)
    np.testing.assert_allclose(occupied, last+ends+continued, atol=1.e-12, rtol=2.e-15)
    # A supported join needs context on both sides. Memory is not reset when a mask changes.
    usable = ~outside
    both = usable[:, 1:] & usable[:, :-1]
    support = (within*usable).sum(1) + (join*both).sum(1)
    return dict(hours=6*occupied, starts=starts, ends=ends, continued=continued, first=first, last=last,
                joins=join.sum(1), inside=within.sum(1), supportedStarts=support,
                supportSteps=(WIDTH-1)*usable.sum(1)+both.sum(1), supportedHours=WIDTH*6*(p*usable).sum(1))


def evaluate(t, x, level):
    if x.ndim != 3 or x.shape[1:] != (ANNUAL,len(FEATURE_NAMES)):
        raise ValueError('wrong addresses')
    flat = x.reshape(-1, x.shape[-1])
    group, kind = decode_material(t, flat)
    lo, hi = t['bands'][group].transpose(1,0,2)
    outside = ((flat < lo) | (flat > hi)).any(1).reshape(len(x), ANNUAL)
    p, at, joint = threshold_edges(t, group.reshape(len(x), ANNUAL), level)
    dependent = expectation(p, at, joint, outside)
    shuffled = expectation(p, p*p, p[:, :-1]*p[:, 1:], outside)
    for k in ('hours','first','last','supportedHours','supportSteps'):
        assert np.array_equal(dependent[k], shuffled[k])
    return dependent, shuffled, outside


def check(t):
    err = []
    for level in LEVELS:
        p = law(t, level)
        ok = np.flatnonzero(p)
        rho = t['rho']
        near = simultaneous(p,p,rho)
        err.append(float(np.max(abs(near-simultaneous(p,p,rho,64)))))
        assert np.all(near >= p*p)
        assert np.all((near>0)==(p>0))
        # One-dimensional conditional normal integral with adaptive quadrature.
        for k in (ok[np.argmax(p[ok])],ok[np.argmin(p[ok])],ok[np.argmax(rho[ok])],ok[np.argmin(rho[ok])]):
            for h in (k,ok[0],ok[-1]):
                a,b,r = -ndtri(p[k]), -ndtri(p[h]), rho[k]
                def f(v):
                    return np.exp(-v*v*.5)*ndtr((v*r-b)/np.sqrt(1-r*r))/np.sqrt(2*np.pi)
                ref = quad(f,a,np.inf,epsabs=1.e-16,epsrel=1.e-12)[0]
                err.append(abs(float(simultaneous(p[k],p[h],r))-ref))
    for k in (-.88,0,.92):
        err.append(abs(float(simultaneous(.5,.5,k))-(.25+np.arcsin(k)/(2*np.pi))))
    assert max(err) < 1.e-13
    assert (simultaneous([0,1,.6],[.5,.9,.8],0)==[0,.9,.48]).all()
    tags = np.repeat(np.arange(len(t['cdf']))[:,None],ANNUAL,axis=1)
    p,at,joint = threshold_edges(t,tags,LEVELS[0])
    empty = np.zeros_like(p,dtype=bool)
    all_ok = expectation(p,at,joint,empty)
    assert np.array_equal(all_ok['starts'],all_ok['supportedStarts'])
    assert (all_ok['supportSteps']==YEAR-1).all()
    result = expectation(p,at,joint,~empty)
    assert (result['supportedStarts']==0).all() and (result['supportSteps']==0).all()
    assert np.array_equal(result['starts'],all_ok['starts'])
    empty[:,1] = True
    gap = expectation(p,at,joint,empty)
    assert (gap['supportSteps']==YEAR-1-(WIDTH-1)-2).all()
    tests = []
    def reject(k,op):
        try:
            op()
        except ValueError:
            tests.append(k)
        else:
            raise AssertionError('accepted '+k)
    mixed = tags.copy()
    mixed[0,-1] = np.flatnonzero(t['surface']!=t['surface'][0])[0]
    reject('change of material',lambda:threshold_edges(t,mixed,LEVELS[0]))
    reject('wrong calendar',lambda:threshold_edges(t,tags[:,1:],LEVELS[0]))
    reject('unsupported speed',lambda:law(t,-1))
    reject('foreign state',lambda:threshold_edges(t,-tags,LEVELS[0]))
    reject('outside probability',lambda:simultaneous(-.1,.3,.5))
    reject('missing input',lambda:simultaneous(.4,np.nan,.5))
    reject('unit memory',lambda:simultaneous(.4,.1,1))
    reject('shifted edges',lambda:expectation(p,at,joint[:,1:],empty))
    return dict(version=VERSION,law=content(t),maxAbsError=max(err),references=len(err),negative=tests,
                states=len(t['cdf']),levels={str(k):int((law(t,k)>0).sum()) for k in LEVELS})


if __name__ == '__main__':
    print(json.dumps(check(get(Path(sys.argv[1]))),indent=1,allow_nan=False))
