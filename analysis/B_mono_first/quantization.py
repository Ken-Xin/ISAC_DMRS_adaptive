"""Optional AB transfer cost. Quantize the 8-ms AB record *after* frequency binning,
direct-path removal and speed compensation, before any joint processing.
One floating scale is sent with the block. No coding/packet-loss model.
"""
from fusion import *

def quantized(d,bits):
    c=copy(d)
    out=c.obs=np.full_like(d.obs,np.nan)
    x=d.obs[:,16:]
    peak=np.maximum(np.max(abs(x.real),axis=(1,2,3)),np.max(abs(x.imag),axis=(1,2,3)))
    level=2**(bits-1)-1
    step=(peak/level).astype('float32')[:,None,None,None]
    out[:,16:]=(np.rint(x.real/step)+1j*np.rint(x.imag/step))*step
    assert x[0].size==1024
    return c

def study(v,roads,prefix='quant',samples=1024,nscales=1,method=quantized):
    a=batch(v,roads=roads,test=True)
    F=pd.read_csv(path(a))
    A,sa=settings(a,F,'L','D',16,0,1.)
    out=[]
    for bits in (4,6,8,12):
        proc=NS(ch={'B':method(a.ch['B'],bits)},dev=a.dev,speed=v)
        rec={k:F[k].to_numpy() for k in F if k[0] in ('A','L')}
        stage(proc,rec,'H','B',8,offset=8,prior='A')
        B,sb=settings(proc,pd.DataFrame(rec),'H','B',8,.008,1.)
        rel=2*np.median(B.energy[:a.dev])/np.median(A.energy[:a.dev])
        z=features([A,B],[rel,1],loops=6,coarse=sb+rel*sa)
        z.gain=z.p
        record(rec,'K',z,a.dev,0,a.speed)
        decision=policy(pd.DataFrame(rec),last='K',lower=3.,slow=1.5)
        t=evaluate(a,decision,'q'+str(bits))
        base=pd.read_csv(ROOT/(f'fusion_{v}.csv.gz' if len(roads)==2 else f'extra_{v}_d3_6.csv.gz')).query("name=='K3'")
        assert np.array_equal(base.request,t.request)
        s=summarize(t)
        s['bits_per_component']=bits
        s['bytes_per_request']=samples*2*bits//8+4*nscales
        s['mean_bytes']=s.bytes_per_request*s.request_pct/100
        s['roads']=''.join(map(str,roads))
        show(s)
        out.append(s)
        t.to_csv(ROOT/f'{prefix}_{v}_{roads[0]}_{bits}.csv.gz',index=False,compression='gzip')
    return pd.concat(out,ignore_index=True)
if __name__=='__main__':
    rows=[]
    for roads in [(4,5),(6,)]:
        for v in (60,100):
            print(v,roads,flush=True)
            rows.append(study(v,roads))
            pd.concat(rows).to_csv(DIR/'quantization.csv',index=False,float_format='%.5f')
