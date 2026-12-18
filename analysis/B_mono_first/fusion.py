"""New exploratory arm: repeat the spatial scan after nuisance suppression
and combine A's local window with B's requested, future-only window."""
from confirm import *

def corrected_map(h,j,f,U,fac,offset=0.,grid=G):
    # Move hypotheses into the local time frame of the observed segment.
    theta=grid.copy()
    theta[:,0]+=(theta[:,2]-f.d.v)*offset
    bank=np.vstack([track(f.d,theta[l:l+1024],*f.args) for l in range(0,len(theta),1024)])
    # The linear transform is W then C on row vectors. Apply the adjoint
    # C then W on the data to avoid storing a distinct dictionary per record.
    base=route_fit(h,j)
    raw_energy=np.sum(abs(bank)**2,axis=1)
    Cx=f.obs-np.einsum('nj,njk->nk',np.einsum('nk,njk->nj',f.obs,U.conj())*fac,U)
    numerator=abs(base.W(Cx)@bank.conj().T)**2
    denom=np.empty_like(numerator)
    adjustedU=base.W(U.transpose(1,0,2).reshape(-1,U.shape[2])).reshape(3,len(j),-1).transpose(1,0,2)
    for ix in np.unique(j):
        select=j==ix
        v=h.V[ix]; e=h.s[ix]
        frac=1-h.reg/(e**2/e[0]**2+h.reg)
        denom[select]=raw_energy-abs(bank@v.conj().T)**2@frac
    for q in range(3):
        pr=abs(adjustedU[:,q,:]@bank.conj().T)**2
        denom-=pr*(2*fac[:,q]-fac[:,q]**2)[:,None]
    return numerator/np.maximum(denom,1e-15)

def global_fit(f,offset):
    result=copy(f)
    def dictionary(x):
        y=x.copy()
        y[:,0]+=(y[:,2]-f.d.v)*offset
        return f.dictionary(y)
    result.dictionary=dictionary
    return result

def settings(a,F,tag,view,ms,offset=0.,scale=1.):
    d=segment(a.ch[view],int(offset*1000))
    h=plane(d,ms,dy=.02,reg=1e-6 if view!='B' else 1e-7)
    j=nearest(h,F[tag+'line'].to_numpy()+offset*d.v*F[tag+'slope'].to_numpy(),F[tag+'slope'].to_numpy())
    r=NS(j=j)
    f,U,fac=cleanfit(h,r,scale=scale)
    s=corrected_map(h,j,f,U,fac,offset)
    fit=global_fit(f,offset)
    for q in (0,1430,5218):
        z=fit.dictionary(np.broadcast_to(G[q],(len(j),3)))
        exact=np.abs(np.sum(fit.obs*z.conj(),axis=1))**2
        assert np.allclose(s[:,q],exact,rtol=1e-5,atol=1e-5),np.max(abs(s[:,q]-exact))
    return fit,s

def experiment(a,F):
    d={}
    tic=time.time()
    A,sa=settings(a,F,'L','D',16,0,1.)
    B,sb=settings(a,F,'H','B',8,.008,1.)
    print('maps',a.speed,round(time.time()-tic,1),flush=True)
    # Whitened thermal floor is slightly larger for 16QAM inverse equalization.
    rel=np.median(B.energy[:a.dev])/np.median(A.energy[:a.dev])
    for name,w in [('Z',0.),('F',.5),('G',1.),('K',2.)]:
        z=features([A,B],[rel*w,1],loops=6,coarse=sb+rel*w*sa)
        z.gain=z.p
        record(d,name,z,a.dev,0,a.speed)
    df=pd.concat([F,pd.DataFrame(d)],axis=1)
    out=[]
    for second in 'ZFGK':
        for lower,slow in [(3.,1.5),(1.,0.)]:
            r=policy(df,last=second,lower=lower,slow=slow)
            out.append(evaluate(a,r,second+str(int(lower))))
    rows=pd.concat(out,ignore_index=True)
    show(summarize(rows))
    return df,rows
if __name__=='__main__':
    for v in map(int,sys.argv[1:]):
        a=batch(v,roads=(4,5),test=True)
        f,r=experiment(a,pd.read_csv(path(a)))
        f.to_csv(ROOT/f'fusion_features_{v}.csv.gz',index=False,compression='gzip')
        r.to_csv(ROOT/f'fusion_{v}.csv.gz',index=False,compression='gzip')
