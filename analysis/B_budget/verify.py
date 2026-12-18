"""Cross-check the reported 60 km/h outcomes and command timing."""
import pandas as pd
import numpy as np
from pathlib import Path
import hashlib
from control import route
for line in Path('lock.sha256').read_text().splitlines():
    sha,fn=line.split()
    assert hashlib.sha256(Path(fn).read_bytes()).hexdigest()==sha
def checks(file,name,walk,stop,fa):
    d=pd.read_csv(file+'_trials.csv.gz')
    d=d[d.name==name].reset_index(drop=True)
    assert d.groupby('kind').size().eq(96).all() and len(d)==288
    assert not d.duplicated(['seed','kind']).any()
    assert np.all(d.ms<=16)
    assert np.all(d.request==(d.bms>0))
    assert np.all(d.RBslots==d.rb*d.bms*2)
    assert d[d.kind=='walk'].success.sum()==walk
    assert d[d.kind=='stop'].success.sum()==stop
    assert d[d.kind=='empty'].alarm.sum()==fa
    mask=(d.score>d.threshold)&(d.lateral<.375)&(d.dv<=.5)&(d.xy<=2)
    assert np.all(mask==d.success)
    return d
a=checks('test60','normal',96,92,0)
assert np.all(route(a)==a.branch)
assert a.request.sum()==107 and sum(a.branch=='lights')==29
assert a[a.road==9].request.sum()==0
b=checks('test60','long',96,92,0)
assert np.all(a.success==b.success)
assert np.isclose(1-a.RBslots.sum()/b.RBslots.sum(),29/(2*107))
checks('test60','K3_d2',95,71,0)
checks('test60_followup','K3_open_d2',95,89,0)
checks('test60_followup','retry',96,92,0)
for tag,n in [('test60_deadline',87),('test60_deadline4',94)]:
    t=checks(tag,'reserve',96,n,0)
    q=pd.read_csv(tag+'_packets.csv')
    assert len(q)==t.request.sum()==114
    assert q.reply_bytes.eq(772).all() and q.cmd_bytes.eq(8).all()
    assert t.end_with_return.max()==16
    assert np.all((t.offset-t.request_at_ms)[t.request]==2)
    assert np.all(t[t.request].ms<=15)
    assert np.allclose(q.finish_ms,t.end_with_return.iloc[q.row-135])
print('Verified the frozen files, all main counts, the 8 ms controller replay, and 228 timed packet records.')
