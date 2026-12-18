from replay import *
if __name__=='__main__':
    for case in DEV:
        print(time.ctime(),case,flush=True)
        b=get(*case,['two10','two12','four12'])
        a,f,p,e=b
        for tag in ['two10s','two10n','two12s','two12n','four12s','four12n']:
            t=score(b,np.where(e.Ores<=6,'O',tag),tag)
            print(tag,*[int(t[t.kind==k].success.sum()) for k in ['stop','walk']],int(t[t.kind=='empty'].alarm.sum()),flush=True)
