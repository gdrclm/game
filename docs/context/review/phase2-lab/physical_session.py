"""One private generation, one measured atmosphere. No persistent cache and no timestamp trust."""
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from hashlib import file_digest
from air_verify import verify,content,fingerprint
from simulation import inputs

_active=ContextVar('sphere_physical_session',default=None)


def digest(path):
    with path.open('rb') as raw:
        return file_digest(raw,'sha256').hexdigest()


def sources(out,seed,mode):
    for suffix in ('.json','.npz'):
        yield out/'stone'/(str(seed)+suffix)
    for suffix in ('.json','-chronology.json','-terrain.npz','-observations.npz',
                   '-timing.npz','-chronology.npz','-atmosphere.npz','-weather.npz','-parts.npz'):
        yield out/mode/(str(seed)+suffix)


class Snapshot:
    def __init__(self,p,out,seed,version,mode):
        self.p=p
        self.key=(out.resolve(),seed,version,mode,p.hash,p.area)
        self.paths=tuple(sources(out,seed,mode))
        self.verified=None
        self.reads=0

    def seal(self):
        return tuple(digest(f) for f in self.paths),fingerprint(inputs(self.key[1]))

    def lookup(self,p,out,s,version,mode):
        if p is not self.p or self.key!=(out.resolve(),s,version,mode,p.hash,p.area):
            raise ValueError('incompatible physical session')
        if self.verified is None:
            self.identity=self.seal()
            frame,*tables,proof=verify(p,out,s,version=version,mode=mode)
            if self.identity!=self.seal():
                raise ValueError('changed while loading physical session')
            for table in tables:
                for a in table.values():
                    a.flags.writeable=False
            self.signatures=[content(d) for d in tables]
            self.verified=frame,tables,proof
        elif self.identity!=self.seal():
            raise ValueError('changed physical files')
        frame,tables,proof=self.verified
        self.reads+=1
        # Shallow dict copies isolate replacements. Views cannot enable writes on a frozen base.
        return (deepcopy(frame),*({k:v.view() for k,v in d.items()} for d in tables),deepcopy(proof))

    def close(self):
        if self.verified is None:
            return
        if self.identity!=self.seal() or self.signatures!=[content(d) for d in self.verified[1]]:
            raise ValueError('changed physical session')
        self.verified=None


@contextmanager
def session(p,out,seed,version,mode):
    if _active.get() is not None:
        raise ValueError('nested physical session')
    ref=Snapshot(p,out,seed,version,mode)
    token=_active.set(ref)
    try:
        yield ref
        ref.close()
    finally:
        _active.reset(token)


def checked(p,out,s,*,version,mode):
    view=_active.get()
    if view is None:
        return verify(p,out,s,version=version,mode=mode)
    return view.lookup(p,out,s,version,mode)
