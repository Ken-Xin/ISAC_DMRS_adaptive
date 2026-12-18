"""Reconcile the quantized-link and sequential results with the individual decisions."""
from inputs import *
from metrics import summarize
def check():
    r=pd.read_csv(DIR/'replay.csv')
    assert len(r)==6 and r.decision_differences.sum()==0 and r.records.sum()==1500
    assert r.b_records.sum()==567
    for file,prefix,num,scale in [('compact','compact',256,4),('quantization','quant',1024,1)]:
        s=pd.read_csv(DIR/(file+'.csv'))
        assert len(s)==16 and not s.duplicated(['roads','speed','bits_per_component']).any()
        for row in s.itertuples():
            n=row.bits_per_component
            z=pd.read_csv(ROOT/f'{prefix}_{row.speed}_{str(row.roads)[0]}_{n}.csv.gz')
            p=summarize(z).iloc[0]
            assert row.bytes_per_request==num*n//4+4*scale
            assert abs(row.mean_bytes-row.bytes_per_request*z.request.mean())<1e-4
            for k in ['n','threshold','walk_success','stop_success','fa','request_pct','ms','bms']:
                assert np.isclose(getattr(row,k),p[k],atol=.00001)
            assert np.all(z.success==(z.alarm&(z.xy<=2)&(z.dv<=.5)&(z.lateral<.375)))
        print(file,s[s.bits_per_component==12][['roads','speed','n','walk_success','stop_success','fa','bytes_per_request']].to_string(index=False))
if __name__=='__main__': check()
