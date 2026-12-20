function r = linkResources(c)
% UWICORE release pinned in README.md. Prepare one grid mask per condition.
r.carrier = nrCarrierConfig('NSizeGrid',c.rb,'SubcarrierSpacing',c.scsHz/1e3, ...
    'CyclicPrefix','normal','NCellID',0);
p.SubchannelSize = 10;
p.NumSubchannels = c.rb/10;
p.TotalNumSubchannels = getTotalNumSubchannels(20,10,c.scsHz/1e3);
p.DMRSLength = c.dmrs;
p.NumLayers = 1;
[p.TargetCodeRate,p.Modulation,p.ModulationOrder] = getMCSinformation(c.mcs,1);
r.p = p;
r.sci.TimeResourcePSCCH = 3;
r.sci.FreqResourcePSCCH = 10;
grid = nrResourceGrid(r.carrier,2);
[r.data,r.pilot,r.control,r.controlPilot,agc,guard,r.counts] = ...
    nrSidelinkIndices(grid,p,r.sci);
allRE = [r.data(:);r.pilot(:);r.control(:);r.controlPilot(:);agc(:);guard(:)];
assert(isequal(sort(double(allRE)),(1:c.rb*12*14)'),'Overlapping or missing REs.');
assert(numel(r.counts)==c.dmrs && all(r.counts>0));
r.enc = nrULSCH('TargetCodeRate',p.TargetCodeRate,'MultipleHARQProcesses',true);
r.dec = nrULSCHDecoder('TargetCodeRate',p.TargetCodeRate, ...
    'MultipleHARQProcesses',true,'LDPCDecodingAlgorithm','Normalized min-sum', ...
    'MaximumLDPCIterationCount',6);
end
