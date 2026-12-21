"""Isolated Atlas-4 configuration. Additional roots use exactly the same entry point."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVIEW = HERE.parent
for name in ('atlas3','atlas2','planetary','vertical-exchange','air-balance','procedural'):
    if str(REVIEW/name) not in sys.path:
        sys.path.append(str(REVIEW/name))
VERSION = 'worldgen-v1-06a2m-atlas-4'
ROOTS = (2027808484,1168653571,1541067307,2027109451)
HOLDOUT = (1383485514,2221710166,2652135416,32621092)
if not __debug__:
    raise RuntimeError('Atlas checks require Python without -O')
if os.getenv('OPENBLAS_NUM_THREADS') != '1':
    raise RuntimeError('set OPENBLAS_NUM_THREADS=1 for deterministic replay')
