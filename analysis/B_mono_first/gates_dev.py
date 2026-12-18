from extract import path
from metrics import *
def test(a,f):
    variants={}
    for code in 'APLRBCHIJTUV':
        variants[code]=fixed(f,code,8 if code in 'AP' else 16,0 if code in 'APLR' else (8 if code in 'HIJ' else 16))
    for last in 'HIJUV':
        for boundary,slow in [(1,0),(2.5,.5),(3,1.5),(4,3),(6,6),(10,10)]:
            variants[f'{last}{boundary}/{slow}']=policy(f,last=last,buffer=last in 'UV',lower=boundary,slow=slow)
    t=pd.concat([evaluate(a,r,name) for name,r in variants.items()])
    scores=summarize(t)
    scores.to_csv(ROOT/f'gates_dev_{a.speed}.csv',index=False)
    show(scores[scores.name.str.len()<=1])
    show(scores[scores.name.str.startswith('J')|scores.name.str.startswith('V')])
if __name__=='__main__':
    for v in map(int,sys.argv[1:]):
        a=batch(v)
        test(a,pd.read_csv(path(a)))
