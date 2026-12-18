"""Post-hoc timing sensitivity. Reserve 2ms to ask and 1ms for feedback.
No PHY BLER or end-to-end hardware latency inferred from this test.
"""
from packets import request,reply,decode
from followup import *
ACTIONS.update({'early14':(3,40,7,8,12),'late10':(3,40,5,10,12)})
def deadline(roads,key,pilots=3):
    assert pilots in [3,4]
    first_id,second_id=('early14','late10') if pilots==3 else ('four14','four10')
    suffix='_deadline' if pilots==3 else '_deadline4'
    ACTIONS.update({first_id:(pilots,40,7,8,12),second_id:(pilots,40,5,10,12)})
    a,f,p=bundle(60,roads,['l12',first_id,second_id])
    e=early_features(a)
    e6=route(e);e8=route(f)
    sent=np.isin(e6,['lights','pluss'])
    later=np.isin(e8,['lights','pluss'])
    # A may not request B retrospectively. Use slots 16:23, 16:29 or 20:29, zero-based inclusive.
    first=np.where(e6=='lights','l12s',first_id+'s')
    second=np.where(later,second_id+'s',e8)
    modes={'reserve':np.where(sent,first,second),'at8':second,
           'at6':np.where(sent,first,np.where(later,'-',e8))}
    results=[]; packets=[]
    for name,code in modes.items():
        t=evaluate(a,decide(f,code,p),name)
        t['slots']=t.bms*2
        t['RBslots']=t.slots*40
        t['extraRE']=t.slots*np.where(t.post==pilots,180 if pilots==3 else 420,0)
        t['request_at_ms']=np.where(t.request,t.offset-2,0)
        t['end_with_return']=t.ms+t.request.astype(int)
        assert t.end_with_return.max()<=16
        results.append(t)
    u=pd.concat(results,ignore_index=True)
    for act in ['l12',first_id,second_id]:
        d,rb,ms,off,bits=ACTIONS[act]
        b=data(60,roads,d,rb)
        dd=segment(b.ch['B'],off)
        y=samples(dd,ms*2,4)[1]
        q=samples(compressed(dd,ms,bits),ms*2,4)[1]
        for i in np.flatnonzero(modes['reserve']==act+'s'):
            if i<a.start: continue
            cmd=request(i,act)
            ans=reply(y[i],bits)
            assert np.allclose(decode(ans,bits),q[i])
            packets.append([i,act,off-2,cmd.hex(),len(cmd),len(ans),off+ms+1])
    pd.DataFrame(packets,columns='row action request_ms command_hex cmd_bytes reply_bytes finish_ms'.split()).to_csv(key+suffix+'_packets.csv',index=False)
    u.to_csv(key+suffix+'_trials.csv.gz',index=False)
    m=totals(u).merge(resources(u),on='name')
    m['avg_with_return']=m.name.map(u.groupby('name').end_with_return.mean())
    m.to_csv(key+suffix+'.csv',index=False)
    print(key,flush=True)
    review(u)
if __name__=='__main__':
    pilots=int(sys.argv[1]) if len(sys.argv)>1 else 3
    deadline((4,5),'development',pilots)
    deadline((7,8,9),'test60',pilots)
