function tx = generateTx(r,nslot,c,seed)
% UWICORE simulator lines 378–500. One new TB, HARQ process 0, RV=0.
% Restore the caller's stream, including on errors in the vendor functions.
previous = rng;
cleanup = onCleanup(@() rng(previous));
rng(seed,'twister');
carrier = r.carrier;
carrier.NSlot = mod(nslot,carrier.SlotsPerFrame);
p = r.p;
[second,n2,k2,nPolar2,e2] = nrSCI2Encode(randi([0 1],35,1), ...
    p.TargetCodeRate,numel(r.data));
tx.sci2 = [k2 nPolar2 e2];
tx.n2 = n2;
tx.tbs = nrTBSSidelink(p,r.sci,numel(r.data),n2);
tx.dataRE = numel(r.data)-n2;
tx.coded = tx.dataRE*p.ModulationOrder;
assert(numel(second)==2*n2 && tx.dataRE>0);
enc = r.enc;
setTransportBlock(enc,randi([0 1],tx.tbs,1),0);
coded = enc(p.Modulation,1,tx.coded,0,0);
mixed = DataControlMultiplexing(coded,int8(second),1);
[first,k1,nPolar1,e1,tx.crc1] = nrSCI1Encode(p.TotalNumSubchannels,r.control);
tx.sci1 = [k1 nPolar1 e1];
tx.pilot = nrPSSCHDMRS(r.counts,14,carrier.NSlot,tx.crc1,p,r.sci);
tx.controlPilot = nrPSCCHDMRS(14,carrier.NSlot,r.sci,numel(r.controlPilot));
% One nonzero column of the upstream precoder [1,0].
grid = nrResourceGrid(carrier,1);
grid(r.data) = nrPSSCH(1,p.Modulation,mixed,e2,tx.crc1,true);
% Keep exactly the symbols mapped to the PSSCH transport block, excluding SCI2.
if c.monoReference~="dmrs"
    tx.payload = grid(r.data(n2+1:end));
    assert(numel(tx.payload)==tx.dataRE && all(abs(tx.payload(:))>0));
end
grid(r.control) = nrPSCCH(int8(first));
grid(r.pilot) = tx.pilot;
grid(r.controlPilot) = tx.controlPilot;
grid(:,1) = grid(:,2);  % AGC
[wave,info] = nrOFDMModulate(carrier,grid,'Windowing',0,'Nfft',1024);
tx.rms = sqrt(mean(abs(wave).^2));
tx.wave = wave/tx.rms;
tx.fs = info.SampleRate;
tx.lengths = reshape(info.SymbolLengths(1:14),1,[]);
tx.carrier = carrier;
tx.slot = nslot;
tx.time = nslot*c.slot;
tx.seed = seed;
assert(sum(tx.lengths)==numel(wave) && numel(wave)==round(tx.fs*c.slot));
end
