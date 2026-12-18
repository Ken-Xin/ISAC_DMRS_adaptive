from decision import *
from targets import randomize
def test_gate(speed,move):
    d=load('AB',speed)
    truth=None
    if move: d,truth=randomize(d,16)
    out=[]
    blocks={}
    for ms in [4,8,16]:
        f=Fit(d,ms)
        s=f.scan(g)
        z=selected_fit([f],s,True)
        blocks[ms]=s,z,s[:32].max()
        row,t=evaluate(s,g,speed,ms,'AB',link='AB',scenario=truth,location=z)
        out.append(row)
    for ms in [4,8]:
        for margin,minv in [(10,1.),(15,1.5),(10,0.)]:
            s,z,t=gate(blocks[ms],blocks[16],speed,ms,16,margin,minv)
            row,_=evaluate(s,g,speed,16,f'{ms}to16_{margin}_{minv}',link='AB',scenario=truth,location=z,duration=t)
            out.append(row)
    frame=pd.DataFrame(out)
    frame.to_csv(f'dev_round6_{speed}_{int(move)}.csv',index=False)
    print(speed,move,frame[['method','ms','walk_tight','stop_tight','walk_ms','stop_ms','stop_lat90','walk_v90']].round(2).to_string(index=False),flush=True)
if __name__=='__main__':
    for move in [False,True]:
        for speed in [40,100]: test_gate(speed,move)
