"""Exploratory supplementary comparison. Does not train on the background bank.
One line location per record. Still uses target-free threshold calibration."""
from rail_model import *
def run(speed):
    d=load('AB',speed,False)
    s,z,y=scoreline(d,make_basis(d),1e-5)
    row,t=evaluate(s,g,speed,16,'line',False,'AB',location=z)
    t['estimatedLineY']=y[99:]
    t['seed']=np.tile(d.seeds[195:],3)
    pd.DataFrame([row]).to_csv(BASE/f'line_{speed}.csv',index=False)
    t.to_csv(BASE/f'line_{speed}_trials.csv.gz',index=False,compression='gzip')
    print(speed,row['walk_tight'],row['stop_tight'],row['fa'],flush=True)
if __name__=='__main__':
    for sp in [40,100,60,80]:
        deadline=time.time()+1800
        while not (BASE/f'AB_{sp}.mat').exists():
            if time.time()>deadline: raise TimeoutError(sp)
            time.sleep(4)
        run(sp)
