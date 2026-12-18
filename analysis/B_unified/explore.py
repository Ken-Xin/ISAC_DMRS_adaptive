from evaluate import *
import argparse
def investigate(speed):
    d=load("AB",speed); a=load("AA",speed)
    assert np.array_equal(d.seeds,a.seeds)
    print('AB:',d.train.shape)
    g=grid(ys=np.arange(-5,5.01,.5))
    out=[]
    for ms in [8,16,20]:
        k=4
        tr,*_=samples(d,2*ms,k)
        eig=svd(tr-tr.mean(0),compute_uv=False)**2/63
        print(ms,np.round(eig[:26],2),'tail',np.median(eig[32:63]))
        aa=scan(a,ms,g,'cut',rank=7,loading=0,k=k)
        out.append(evaluate(aa,g,speed,ms,'AA',link='AA')[0])
        for kind,r,reg in [('raw',0,0),('notch',0,0),('amf',None,1.),('amf',None,.05)]+[('cut',i,0) for i in (5,8,10,12,15,20,24,32,40)]:
            ab=scan(d,ms,g,kind,rank=r,loading=reg,k=k)
            tag=kind+str(r or reg)
            out.append(evaluate(ab,g,speed,ms,tag,link='AB')[0])
            mix=normalized(aa)+normalized(ab)
            out.append(evaluate(mix,g,speed,ms,'mix'+tag,link='joint')[0])
            if ms==16 and r in [12,20,32]:
                for z in [ab,mix]:
                    gest=g[z.argmax(1)]
                    print(tag,'walk,stop',np.round(np.quantile(gest.reshape(3,32,3)[1:], [.1,.5,.9],axis=1),2).tolist())
    frame=pd.DataFrame(out)
    frame.to_csv(f'dev_round2_{speed}.csv',index=False)
    brief(frame[frame.ms==16])
if __name__=='__main__':
    investigate(int(__import__('sys').argv[1]))
