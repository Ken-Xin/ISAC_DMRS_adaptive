"""Decisions at 8 ms. This module is intentionally independent of the evaluator."""
import numpy as np
def controller(obs,mode='normal',motion=.30,tolerance=.10):
    # Only observations available by the end of slot 15 are passed here.
    q=obs.Aq.to_numpy()
    u=abs(obs.Au.to_numpy())
    x=obs.Ax.to_numpy()
    sx,sy=obs.sx.to_numpy(),obs.sy.to_numpy()
    ratio=np.hypot(x,obs.Ay)/np.maximum(1.,np.hypot(x-40.,obs.Ay))
    candidate=(q>=3)|((u<=.40)&(q>=1.5))
    fast=(q>=15)&(u>=motion)
    strong=fast&(sy<=tolerance)
    # A second local look is reserved for moving, well-separated Doppler.
    local=fast&~strong&(u>=.60)
    light=(sx<=.30)&(ratio>=3)
    if mode=='range': light=x<=54
    if mode=='score': light=q>=15
    command=np.where(light,'lights','pluss')
    if mode=='spectrum':
        command=np.where(light,'halfSs','pluss')
    if mode=='tiered':
        command=np.where(light&(sx<=.20),'halfSs',command)
        command=np.where((sx>.75)&(x>=54)&(u<=.25)&(q>=3),'fours',command)
    if mode=='short': command='lights'
    if mode=='long': command='pluss'
    if mode=='same': command='K'
    if mode=='q12': command=np.where(light,'l12s','q12s')
    if mode=='q10': command=np.where(light,'l10s','q10s')
    if mode=='late2': command=np.where(light,'lag4s','lag2s')
    if mode=='late4': command='lag4s'
    code=np.select([strong,local,candidate],['A','L',command],default='-')
    if mode!='no_open':
        isolated=obs.Ores.to_numpy()<=6
        code=np.where(isolated,np.where(obs.Oq.to_numpy()>=15,'O','-'),code)
    return code
def route(f,mode='normal',**kw):
    return controller(f[['Ax','Ay','Au','Aq','sx','sy','Ores','Oq']],mode,**kw)
