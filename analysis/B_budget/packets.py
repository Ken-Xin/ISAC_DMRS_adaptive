"""Example payload only. These bytes are NOT a standardized SCI or a MAC implementation."""
from receive import *
from control import route
from early import early_features,early_codes
import struct
def request(seq,action):
    d,rb,ms,off,bits=ACTIONS[action]
    assert bits and off>=8 and off+ms<=16
    # Sequence, relative start slot, slot count, RB, DM-RS, quantizer, basis order.
    return struct.pack('!H6B',seq,off*2,ms*2,rb,d,bits,4)
def reply(obs,bits):
    # Flatten the complex coefficients interleaving real and imaginary parts.
    xy=np.stack([obs.real,obs.imag],axis=-1).ravel()
    step=np.float32(np.max(abs(xy))/(2**(bits-1)-1))
    assert len(xy)==512 and step>0
    q=np.rint(xy/float(step)).astype(np.int32)
    packed=np.packbits(((q[:,None]>>np.arange(bits-1,-1,-1))&1).astype('uint8'))
    return struct.pack('!f',step)+packed.tobytes()
def decode(p,bits):
    scale=struct.unpack('!f',p[:4])[0]
    data=np.unpackbits(np.frombuffer(p[4:],dtype='uint8')).reshape(-1,bits)
    q=data@(1<<np.arange(bits-1,-1,-1))
    q=np.where(q>=1<<(bits-1),q-(1<<bits),q)
    return (q[::2]+1j*q[1::2])*scale
def check(roads,key):
    a,f,p=bundle(60,roads,['q12','l12'])
    obs=early_features(a)
    rows=[]
    expected={'normal12':route(f,'q12'),'early12':early_codes(obs,f,'early_q12')}
    # Mask every second-stage result except for the command actually sent.
    for k,codes in expected.items():
        w=f.copy()
        for tag in ['A','L','O','q12s','l12s']:
            w.loc[codes!=tag,[tag+col for col in 'qxyu']]=np.nan
        masked=decide(w,codes,p)
        assert np.isfinite(masked[['score','x','y','u']].values).all()
        pd.testing.assert_frame_equal(masked,decide(f,codes,p))
    for act in ['l12','q12']:
        d,rb,ms,off,bits=ACTIONS[act]
        b=data(60,roads,d,rb)
        dd=segment(b.ch['B'],off)
        y=samples(dd,2*ms,4)[1]
        q=samples(compressed(dd,ms,bits),ms*2,4)[1]
        for k,codes in expected.items():
            for i in np.flatnonzero(codes==act+'s'):
                if i<a.start: continue
                cmd=request(i,act)
                seq,start,nslot,band,pilots,width,order=struct.unpack('!H6B',cmd)
                assert (seq,start,nslot,band,pilots,width,order)==(i,off*2,2*ms,rb,d,bits,4)
                ans=reply(y[seq],width)
                back=decode(ans,width)
                assert len(cmd)==8 and len(ans)==772
                assert np.allclose(back,q[i],rtol=1e-9,atol=1e-9)
                rows.append([key,k,i,cmd.hex(),len(cmd),len(ans),nslot,band,pilots,width])
    out=pd.DataFrame(rows,columns='set mode row command_hex req_bytes reply_bytes slots RB dmrs bits'.split())
    out.to_csv(HERE/f'{key}_packets.csv',index=False)
    print(out.groupby(['mode','dmrs']).size())
if __name__=='__main__':
    if len(sys.argv)>1: check((7,8,9),'test60')
    else: check((4,5),'development')
