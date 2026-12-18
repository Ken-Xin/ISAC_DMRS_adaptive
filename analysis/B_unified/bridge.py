"""Adapt transported covariance with a small fixed bank of local background windows."""
from motion import *
def adapt(d,source,n,weight):
    aa=copy(d)
    if n==0:
        aa.train=source.train
        return aa
    a=d.train[:n]
    b=source.train
    a0=a.mean(0)
    b0=b.mean(0)
    # Let each source have its own mean. Target mean estimated mainly from the larger bank.
    centre=(len(b)*b0+n*a0)/(len(b)+n)
    aa.train=centre+np.concatenate([weight*(b-b0),a-a0])
    return aa
def develop():
    d=load('AB',40)
    src=load('AB',100)
    out=[]
    for kind in ['nearest','0.001']:
        source=transfer(src,d.v,kind)
        for n in [4,8,16]:
            for weight in [.25,1.,2.]:
                a=adapt(d,source,n,weight)
                f=Fit(a,16,ntrain=len(a.train))
                s=f.scan(g)
                z=selected_fit([f],s,True)
                row,t=evaluate(s,g,40,16,kind+'+'+str(n)+'w'+str(weight),True,'AB',location=z)
                out.append(row)
    pd.DataFrame(out).to_csv(BASE/'distance_develop.csv',index=False)
    brief(out)
if __name__=='__main__': develop()
