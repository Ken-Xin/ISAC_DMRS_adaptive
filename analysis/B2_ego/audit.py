"""ISAC-R-13. Recompute B2 rates from trial records, including separate follow-up results."""
from pathlib import Path
import csv, math, statistics, json, sys
from collections import defaultdict

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]/'results'/'ISAC-R-13'
SPEEDS=[40,60,80,100]
LENGTHS=[4,8,12,16,20,30,40,50]
def rows(p):
    with p.open(encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def write(p,data):
    with p.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)
def same(a,b): return math.isclose(float(a),float(b),rel_tol=1e-8,abs_tol=0)
def ci(k,n):
    z=1.959963984540054
    mid=(k+z*z/2)/(n+z*z)
    h=z*math.sqrt(k*(1-k/n)+z*z/4)/(n+z*z)
    return round(max(0,mid-h),6),round(min(1,mid+h),6)

def summarize(speed,ms,ev,g,stage):
    yes=[r for r in ev if r['phase']=='present']
    no=[r for r in ev if r['phase']=='absent']
    n={'screen':20,'new':80,'total':100}[stage]
    assert len(yes)==len(no)==n
    seeds=lambda z:[int(r['scatterSeed']) for r in z]
    assert seeds(yes)==seeds(no)==[170012+100000*i for i in range(20 if stage=='new' else 0,20 if stage=='screen' else 100)]
    assert all(same(r['gamma'],g) and r['method']=='monoClutter' and int(r['nTx'])==2*ms
        and r['startSlot']=='0' and r['payloadRE']=='0' and r['backgroundVisible']=='1' for r in ev)
    scores=[float(r['pScore']) for r in yes if math.isfinite(float(r['pScore']))]
    h=sum(x>g for x in scores)
    f=sum(float(r['maxScore'])>g for r in no)
    assert all((float(r['pScore'])>g)==bool(int(r['hit'])) for r in yes)
    assert all((float(r['maxScore'])>g)==bool(int(r['falseAlarm'])) for r in no)
    top=sum(float(r['pScore'])>g and same(r['pScore'],r['maxScore']) for r in yes)
    def loss(s):
        return 10*math.log10(sum(float(r[s+'Before']) for r in yes)/sum(float(r[s+'After']) for r in yes))
    pl=loss('p')
    lo,hi=ci(h,n)
    fl,fh=ci(f,n)
    return dict(stage=stage,speedKmh=speed,durationMs=ms,slots=ms*2,centerHz=round(2*speed/3.6*5.9e9/299792458,3),
        nYes=n,nNo=n,nCandidates=len(scores),candidateRate=len(scores)/n,nMatched=h,pd=h/n,pdLow=lo,pdHigh=hi,
        nAlarm=f,pfa=f/n,faLow=fl,faHigh=fh,nTopMatched=top,nRailPeaksPresent=sum(int(r['confused']) for r in yes),
        nAnyHitPresent=sum(int(r['detected']) for r in yes),railSuppressionDB=round(loss('rail'),6),
        pedestrianLossDB=round(pl,6),pedestrianRetained=round(10**(-pl/10),7),windowThreshold=g,
        medianCandidateMarginDB=round(10*math.log10(statistics.median(scores)/g),4) if scores else '')

def verify_stats(r,t):
    for key in ('nMatched','nAlarm','nCandidates','nYes','nNo','pd','pfa','candidateRate','windowThreshold'):
        assert same(r[key],t[key]),(key,r,t)
    for key in ('pedestrianLossDB','railSuppressionDB'):
        assert abs(float(r[key])-float(t[key]))<0.000001
    assert t['method']=='monoClutter' and t['scene']=='B2' and t['link']=='AA' and t['noiseMode']=='thermal'
    assert t['nCalibration']=='99' and t['dmrs']=='3' and t['railN']=='4096' and t['rb']=='40' and t['rx']=='4'

def screen(p):
    records={}
    summary=p/'job1/summary.csv'
    stats={(int(x['speed']),int(x['durationMs'])):x for x in rows(summary)} if summary.exists() else {}
    previous=ROOT/'B2-suppression-20261217-163047/job1/C000001/windows.csv'
    ref={(r['phase'],r['rep'],r['slots']):r for r in rows(previous) if r['method']=='monoClutter'}
    for i,speed in enumerate(SPEEDS,1):
        d=p/'job1'/f'C{i:06d}'
        if not (d/'completed.mat').exists():continue
        raw=rows(d/'windows.csv')
        ev=rows(d/'evaluation.csv')
        thresholds=rows(d/'thresholds.csv')
        assert (len(raw),len(ev),len(thresholds))==(1112,320,8)
        if i==1:
            replay={(r['phase'],r['rep'],r['slots']):r for r in raw if r['slots'] in ('8','100')}
            assert replay.keys()==ref.keys() and len(replay)==278
            for k,a in replay.items():
                assert all(same(a[x],ref[k][x]) for x in ['maxScore','pScore','scatterSeed','railAfter','pAfter']),k
        for ms in LENGTHS:
            match=lambda r:int(r['slots'])==ms*2
            cal=[r for r in raw if match(r) and r['phase']=='calibration']
            assert len(cal)==99 and [int(r['scatterSeed']) for r in cal]==[1000170012+q*100000 for q in range(99)]
            g=max(float(r['maxScore']) for r in cal)
            t,=[r for r in thresholds if match(r)]
            assert same(g,t['windowThreshold']) and t['windowRank']=='99'
            e=[r for r in ev if match(r)]
            a=summarize(speed,ms,e,g,'screen')
            if stats: verify_stats(a,stats[speed,ms])
            records[speed,ms]=(a,e)
        print(speed,'km/h: ms, candidate, pd, fa, top, rail peak, remaining %')
        print([(m,*[records[speed,m][0][k] for k in ['nCandidates','nMatched','nAlarm','nTopMatched','nRailPeaksPresent']],round(100*records[speed,m][0]['pedestrianRetained'],1)) for m in LENGTHS])
    return records
def validate(p,records):
    selected=rows(p/'selected.csv')
    out=[]
    for v in SPEEDS:
        eligible=[a for (speed,m),(a,e) in records.items() if speed==v and a['nAlarm']==0 and a['nMatched']>0]
        if not eligible:
            assert v==100
            eligible=[records[v,16][0]]
        best=min(eligible,key=lambda a:(-a['nMatched'],a['durationMs']))
        ms=best['durationMs']
        chosen,=[r for r in selected if int(r['speed'])==v]
        assert int(chosen['durationMs'])==ms
        d=p/f'speed{v}'/'job1'
        if not (d/'summary.csv').exists(): continue
        raw=rows(d/'C000001/windows.csv')
        assert len(raw)==160 and all(r['phase']!='calibration' for r in raw)
        ev=rows(d/'C000001/evaluation.csv')
        g=best['windowThreshold']
        new=summarize(v,ms,ev,g,'new')
        verify_stats(new,rows(d/'summary.csv')[0])
        combined=summarize(v,ms,records[v,ms][1]+ev,g,'total')
        print(v,ms,[(a['nMatched'],a['nAlarm'],a['nTopMatched'],a['nRailPeaksPresent']) for a in (best,new,combined)])
        out.extend([best,new,combined])
    if len(out)==3*len(selected):
        write(OUT/'B2_validation.csv',out)


def replay(p,records):
    detail=rows(p/'B2_peak_replay.csv')
    assert len(detail)==160
    result=[]
    for speed in SPEEDS:
        for ms in [12,16]:
            d=[a for a in detail if int(a['speed'])==speed and int(a['durationMs'])==ms]
            assert [int(a['rep']) for a in d]==list(range(1,21))
            assert all((abs(float(a['errorHz']))<=25)==bool(int(a['dopplerMatch'])) for a in d)
            assert all((abs(float(a['errorRoundTripM']))<=10.41 and abs(float(a['errorU']))<=.25)==bool(int(a['spatialMatch'])) for a in d)
            assert sum(int(a['topHit']) for a in d)==records[speed,ms][0]['nTopMatched']
            errors=[float(a['errorHz']) for a in d]
            row=dict(speed=speed,ms=ms,**{k:sum(int(a[k]) for a in d) for k in ['above','spatialMatch','dopplerMatch','railMatch','topHit']},
                minHz=round(min(errors),3),medianHz=round(statistics.median(errors),3),maxHz=round(max(errors),3))
            print(list(row.values()))
            result.append(row)
    write(OUT/'B2_peak_replay.csv',detail)
    write(OUT/'B2_doppler.csv',result)

if __name__=='__main__':
    p=ROOT/sys.argv[1]
    records=screen(p)
    if len(records)==32 and json.load(open(p/'manifest.json'))['status']=='complete':
        write(OUT/'B2_screen.csv',[r[0] for r in records.values()])
        if len(sys.argv)>2:validate(ROOT/sys.argv[2],records)
        if (p/'B2_peak_replay.csv').exists():replay(p,records)

