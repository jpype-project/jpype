# Linux only (pthread_t as c_ulong, CDLL(None)).
# Measures what a thread without a Python thread state reads from
# _PyThreadState_UncheckedGet() while another thread holds the GIL (P3, a raw
# pthread, like a Java thread).  Before CPython 3.12 the foreign thread reads
# non-NULL in nearly every case; P3 shows that bug.
# P2 compares that read with PyGILState_GetThisThreadState(), but it runs on a
# Python thread, so it does NOT show that the comparison fixes the case of a
# thread with no Python state.  That case is correct by reasoning:
# GetThisThreadState is NULL for such a thread, and the non-NULL test on the
# current state rules out NULL == NULL.  Prints one JSON line.
import ctypes, threading, sys, json
N=200000
sys.setswitchinterval(1e-5)
def sym(lib,names):
    for n in names:
        try:
            f=getattr(lib,n); f.restype=ctypes.c_void_p; f.argtypes=[]; return n,f
        except AttributeError: pass
    return None,None
free=ctypes.CDLL(None); hold=ctypes.PyDLL(None)
un,U=sym(free,["_PyThreadState_UncheckedGet","PyThreadState_GetUnchecked"])
_,G=sym(free,["PyGILState_GetThisThreadState"])
_,Uh=sym(hold,["_PyThreadState_UncheckedGet","PyThreadState_GetUnchecked"])
_,Gh=sym(hold,["PyGILState_GetThisThreadState"])
if U is None: print(json.dumps({"err":"no symbol"})); sys.exit()
def run(fn):
    r=[]; t=threading.Thread(target=lambda:r.append(fn())); t.start(); t.join(); return r[0]
def p1():
    c=0
    for _ in range(N):
        if U(): c+=1
    return c
def p2():
    c=0;g0=0
    for _ in range(N):
        u=U(); g=G()
        if g: g0+=1
        if u==g: c+=1
    return c,g0
def c1():
    c=0
    for _ in range(N):
        if Uh()==Gh(): c+=1
    return c
def withA(fn):
    stop=[False]
    def a():
        n=0
        while not stop[0]: n+=1
    ta=threading.Thread(target=a); ta.start()
    try: return run(fn)
    finally: stop[0]=True; ta.join()
M=20000
libc=ctypes.CDLL(None)
libc.pthread_create.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p]
libc.pthread_join.argtypes=[ctypes.c_ulong,ctypes.c_void_p]
fa=ctypes.cast(U,ctypes.c_void_p).value
def p3():
    c=0; tid=ctypes.c_ulong(); rv=ctypes.c_void_p()
    for _ in range(M):
        libc.pthread_create(ctypes.byref(tid),None,fa,None)
        libc.pthread_join(tid.value,ctypes.byref(rv))
        if rv.value: c+=1
    return c
def p3main():
    return p3()
out={"P3":[],"N3":[],"sym":un,"P1":[],"N1":[],"P2":[],"P2_getthis_nonnull":[],"C1":[]}
for i in range(5):
    out["N1"].append(run(p1))
    out["P1"].append(withA(p1))
    c,g=withA(p2); out["P2"].append(c); out["P2_getthis_nonnull"].append(g)
    out["C1"].append(run(c1))
    out["N3"].append(p3())
    out["P3"].append(withA(p3))
print(json.dumps(out))
