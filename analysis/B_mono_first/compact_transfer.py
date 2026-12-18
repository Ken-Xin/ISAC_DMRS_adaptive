"""Move the four existing time-basis projections to receiver B, before quantization."""
from quantization import *
import quantization as q

def compact(d,bits):
    c=copy(d)
    c.obs=np.full_like(d.obs,np.nan)
    z=d.obs[:,16:]
    b=basis(z.shape[1],4)
    x=np.einsum('tk,ntij->nkij',b,z)
    assert x[0].size==256
    peak=np.maximum(abs(x.real).max((2,3)),abs(x.imag).max((2,3)))
    step=(peak/(2**(bits-1)-1)).astype('float32')[:,:,None,None]
    result=(np.rint(x.real/step)+1j*np.rint(x.imag/step))*step
    # Re-expand for the existing detector; the equivalent B input is the four
    # coefficients above because the segment-origin phase is constant in time.
    c.obs[:,16:]=np.einsum('tk,nkij->ntij',b,result)
    test=np.einsum('tk,ntij->nkij',b,c.obs[:,16:])
    assert np.linalg.norm(test-result)<1e-6*np.linalg.norm(result)
    return c

if __name__=='__main__':
    rows=[]
    for roads in [(4,5),(6,)]:
        for v in (60,100):
            print(v,roads,flush=True)
            part=q.study(v,roads,prefix='compact',samples=256,nscales=4,method=compact)
            rows.append(part)
            pd.concat(rows).to_csv(DIR/'compact.csv',index=False,float_format='%.5f')
