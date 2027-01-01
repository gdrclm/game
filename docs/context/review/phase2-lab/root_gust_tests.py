"""T0. Detect temporal changes without folding spatial contrast into volatility."""
import numpy as np
from root_gusts import components


def check():
    a=np.array([0,0,2])
    peaks=np.repeat(np.array([[12],[316],[224]],np.uint16),36,1)
    off=np.zeros_like(peaks,bool)
    before=components(a,peaks,off)
    assert before==[[0,2,0,70,0,0,0],[2,1,0,35,0,0,0]]
    peaks[0,2]+=10
    assert components(a,peaks,off)[0]==[0,2,0,70,20,200,200]
    off[0,2]=True
    assert components(a,peaks,off)[0]==[0,2,1,68,20,200,0]
    off[0,2]=False
    peaks[0,2]-=10
    assert components(a,peaks,off)==before==components(a[::-1],peaks[::-1],off[::-1])
    peaks[0,-1]+=10
    assert components(a,peaks,off)[0]==[0,2,0,70,10,100,100]
    for col,w,v in ((a[:2],peaks,off),(a,peaks,off[:,:-1]),(-a,peaks,off),(a,peaks.astype(float),off)):
        try:
            components(col,w,v)
        except ValueError:
            continue
        raise AssertionError('malformed input')
    print('gusts: 5 controls and 4 rejections')


if __name__=='__main__':
    check()
