"""Isolated test family. Neither the production version nor its writers are changed."""
from hashlib import sha256
from pathlib import Path
import sys
import os

HOME=Path(__file__).resolve().parent
LAB4=HOME.parent/'atlas4'
if str(LAB4) not in sys.path:
    sys.path.insert(0,str(LAB4))
if not __debug__ or os.environ.get('OPENBLAS_NUM_THREADS')!='1':
    raise RuntimeError('require OPENBLAS_NUM_THREADS=1 and Python without -O')
from settings import ROOTS,HOLDOUT,VERSION as PREVIOUS

VERSION='worldgen-v1-06a2m-atlas-5'
PRIOR=ROOTS+HOLDOUT
BLIND=tuple(int.from_bytes(sha256(f'paths:atlas5:blind:{i}'.encode()).digest()[:4],'big')
            for i in range(2))
assert len(set(PRIOR+BLIND))==len(PRIOR)+len(BLIND)
