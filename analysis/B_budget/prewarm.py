"""Cache only deterministic dictionary matrices. Does not use target or evaluation data."""
from study import *
while not fname(100,1,2).exists(): time.sleep(2)
x=loadmat(fname(100,1,2),squeeze_me=True)
switch(2,40)
for kind,ms in [('D',8),('D',16),('B',8),('B',4)]:
    n=x['nP']+(x['nD'] if kind=='D' else 0)
    meta=NS(link='AA' if kind=='D' else 'AB',v=100/3.6,
            fb=x['FD' if kind=='D' else 'FA'],comp=x['DA' if kind=='D' else 'PB'],
            f=x['freq'][:n],t0=x['time'][:n])
    for slope in SLOPES: physical.bank(meta,ms,k=4,dy=.02,slope=slope)
    print(kind,ms,flush=True)
