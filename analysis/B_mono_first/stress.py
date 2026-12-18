"""Synthetic design probe, never pooled with waveform-level validation. New continuous slopes and heights."""
from plane import *
from policydev import logfeatures
def augment(v=60):
    a=batch(v)
    rng=np.random.default_rng(54389)
    refx=np.arange(32.05,64,.1)
    weight=lambda x:1/((x*x+3.125**2+1)*((x-40)**2+3.125**2+1))
    eta=10**(-1.37/10)*100/((56**2+2.375**2+.01)*(16**2+2.375**2+.01)*sum(weight(refx))*.10)
    offsets=rng.uniform(2.65,4.20,6)
    slopes=rng.uniform(-.018,.018,6)
    heights=rng.uniform(.45,.75,6)
    start=rng.uniform(30.5,33.5,6)
    gains=(rng.standard_normal((36,128))+1j*rng.standard_normal((36,128)))/np.sqrt(2)
    for view,noise in [('D',.80),('P',.55),('B',.55)]:
        d=a.ch[view]
        r=d.obs.copy()
        table=curve(d,np.unique(d.t0))
        resp=[]
        for n,(y,m,z,x0) in enumerate(zip(offsets,slopes,heights,start)):
            x=x0+np.arange(128)*.25+.125
            xyz=np.stack([x,y+(x-48)*m,x*0+z],axis=1)
            bank=line_response(d,xyz,np.eye(32),np.arange(32),np.arange(4),table)
            resp.append(gains[n*6:n*6+6]@bank)
        echo=np.concatenate(resp).reshape(36,32,4,16)*1e6*L/(4*np.pi*np.sqrt(4*np.pi))*np.sqrt(.25*eta)
        eta0=noise*(rng.standard_normal(echo.shape)+1j*rng.standard_normal(echo.shape))/np.sqrt(2)
        for j in range(3):
            sl=slice(a.start+36*j,a.start+36*(j+1))
            r[sl]=d.obs[sl]-d.obs[a.start:a.start+36]+echo+eta0
        d.obs=r
    return a,np.repeat(np.stack([offsets,slopes,heights],axis=1),6,axis=0)

if __name__=='__main__':
    a,layout=augment()
    out=[]
    for slopes in [[0.],[-.016,-.008,0.,.008,.016]]:
        h,r,b,q=pair(a,slopes=slopes)
        for view,f,u in [('D',h,r),('B',b,q)]:
            t=logfeatures(a,u,view+str(len(slopes)))
            t[['line','slope','height']]=np.tile(layout,(3,1))
            t['predline']=f.Y[u.j][a.start:];t['predslope']=f.S[u.j][a.start:]
            out.append(t)
    pd.concat(out).to_csv(ROOT/'synthetic_design.csv',index=False)
