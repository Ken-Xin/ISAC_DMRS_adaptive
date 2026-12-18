"""Optional precomputation for a single waveform. Observation values are not used."""
from extract import *
if __name__=='__main__':
    v,d=map(int,sys.argv[1:3])
    while not name(v,1,d).exists(): time.sleep(3)
    a=batch(v,learn=(1,),roads=(1,),dmrs=d)
    for key,ms in [('D',8),('D',16),('B',8),('B',16),('P',8),('P',16)]:
        for slope in SLOPES:
            bank(a.ch[key],ms=ms,dy=.02,slope=slope)
        print(v,d,key,ms,flush=True)
