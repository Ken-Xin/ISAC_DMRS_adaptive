function row = decodeLink(grid,r,tx)
% §4.1.3. One decode before the four sensing methods. Same known SCI1
% seed as the fixed release. Retain the stricter joint success separately.
if ~any(grid(:))
    % A completely silent received grid cannot convey SCI or a TB.
    bad1 = true;
    bad2 = true;
    badTB = true;
else
    [bad1,bad2,badTB] = decodeGrid(grid,r,tx);
end
row = record(tx,r,bad1,bad2,badTB);
end

function [bad1,bad2,badTB] = decodeGrid(grid,r,tx)
[ctrl,weight,nv] = equalize(grid,tx.carrier,r.controlPilot,tx.controlPilot,r.control);
controlLLR = nrPSCCHDecode(ctrl,nv);
s1 = tx.sci1;
[~,bad1] = nrSCIDecode(controlLLR(:).*repelem(weight,2),s1(1),s1(2),s1(3),1);
[data,weight,nv] = equalize(grid,tx.carrier,r.pilot,tx.pilot,r.data);
s2 = tx.sci2;
[tbLLR,sciLLR] = nrPSSCHDecode(r.p.Modulation,data,s2(3),nv,tx.crc1,true,1);
sciLLR = sciLLR(:).*repelem(weight(1:tx.n2),2);
[~,bad2] = nrSCIDecode(sciLLR,s2(1),s2(2),s2(3),2);
tbLLR = tbLLR(:).*repelem(weight(tx.n2+1:end),r.p.ModulationOrder);
decoder = r.dec;
reset(decoder);
decoder.TransportBlockLength = tx.tbs;
[~,badTB] = decoder(tbLLR,r.p.Modulation,1,0,0);
end

function row = record(tx,r,bad1,bad2,badTB)
row.slot = tx.slot;
row.time = tx.time;
row.bitSeed = tx.seed;
row.tbs = tx.tbs;
row.dataRE = tx.dataRE;
row.pilotRE = numel(r.pilot);
row.effectiveRate = tx.tbs/tx.coded;
row.sci1Fail = logical(bad1);
row.sci2Fail = logical(bad2);
row.tbFail = logical(badTB);
row.delivered = tx.tbs*(~badTB);
row.jointDelivered = tx.tbs*(~bad1 && ~bad2 && ~badTB);
end

function [symbols,weight,nv] = equalize(grid,carrier,indices,pilots,data)
% Fixed reference scaling for conditioning at very small received powers.
grid = grid*1e5;
[H,nv] = nrChannelEstimate(carrier,grid,indices,pilots,'CDMLengths',[1 1]);
nv = max(nv,eps);
[rx,h] = nrExtractResources(data,grid,H);
[symbols,csi] = nrEqualizeMMSE(rx,h,nv);
weight = csi(:);
end
