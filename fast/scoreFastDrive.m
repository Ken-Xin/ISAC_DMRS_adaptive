function windows = scoreFastDrive(s,c,schedule,buffer,z,phase,run,rep,base,folder,example)
% Keep the original absolute slot times and window denominators when thinning.
q = s.q;
present = phase=="present";
methods = ["none","delayLS","spatialNull","jointProjection"];
if q.mono
    methods = "mono";
else
    if c.rx==1, methods(methods=="spatialNull") = []; end
    if c.idealReference, methods(end+1) = "ideal"; end
end
assert(numel(methods)==q.methods);
record = cell(1,numel(schedule.lengths)*numel(methods));
row = 0;
if example
    exampleDir = fullfile(folder,'examples',run);
    times = [schedule.active*c.slot schedule.total*c.slot];
    trace = arrayfun(@(t)roadState(s,t),times,'UniformOutput',false);
    save(fullfile(exampleDir,'truth.mat'),'s','z','times','trace','-v7.3');
end
for len=schedule.lengths
    start = 0;
    stop = len;
    take = schedule.active<stop;
    active = schedule.active(take);
    block = [buffer{take}];
    assert(isequal([block.slot],active),'Stale slot in observation buffer.');
    o.t = vertcat(block.t);
    o.f = vertcat(block.f);
    o.d = vertcat(block.d);
    o.h = vertcat(block.h);
    o.parts = cat(1,block.parts);
    keepExample = example && start==0;
    truth = pathTruth(s,(o.t(1)+o.t(end))/2,c,z,present,keepExample);
    if keepExample
        snapshots = struct;
        windowFile = fullfile(exampleDir,"window-"+len+".mat");
    end
    for method=methods
        h = o.h;
        if method=="ideal", h = h-o.parts(:,:,1); end
        result = scorePedestrian(h,o.d,o.f,o.t,method,c);
        [item,peaks] = measureWindow(o,result,truth,method,c,present);
        item.condition = q.condition;
        item.run = run;
        item.phase = phase;
        item.rep = rep;
        item.scatterSeed = base+99999;
        item.present = present;
        item.method = method;
        item.slots = len;
        item.startSlot = start;
        item.stopSlot = stop;
        item.nTx = numel(active);
        item.firstPilotTime = o.t(1);
        item.lastPilotTime = o.t(end);
        item.span = o.t(end)-o.t(1);
        item.time = stop*c.slot;
        item.deadline = s.deadline;
        item.syncOK = true;  % known timing in §4.1
        item.windowID = q.condition+"-"+run+"-"+start+"-"+stop+"-"+method;
        item.calibrationID = q.condition+"-"+method+"-"+len;
        row = row+1;
        record{row} = item;
        if keepExample, snapshots.(method) = result; end
        if keepExample && ~isempty(peaks)
            candidates = array2table(peaks,'VariableNames', ...
                {'lengthM','dopplerHz','direction','score','nearP','nearBackground'});
            candidates.windowID = repmat(item.windowID,height(candidates),1);
            appendRows(fullfile(folder,'candidates.csv'),candidates);
        end
    end
    if keepExample
        save(windowFile,'snapshots','truth','o','active','-v7.3');
    end
end
assert(row==numel(record));
windows = struct2table([record{:}]);
end
