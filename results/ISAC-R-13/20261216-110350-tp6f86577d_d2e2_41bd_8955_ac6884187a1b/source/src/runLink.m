function [windows,comm] = runLink(s,c,r,phase,rep,folder)
% One drive. Absolute time, scatter and seeds survive window boundaries.
present = phase=="present";
q = s.q;
schedule = scheduleResources(s,c);
run = string(sprintf('%s-%06d',phase,rep));
% Calibration and evaluation use disjoint random streams. The two evaluation
% arms share nuisance draws. A block of 100000 slots per replicate.
base = c.seed + (rep-1)*100000+double(phase=="calibration")*1e9;
z = scatteringDraw(s,c,base+99999);
methods = ["none","delayLS","spatialNull","jointProjection"];
if q.mono
    methods = "mono";
else
    if c.rx==1, methods(methods=="spatialNull") = []; end
    if c.idealReference, methods(end+1) = "ideal"; end
end
assert(numel(methods)==q.methods);
capacity = max(schedule.lengths);
buffer = cell(1,capacity);
record = cell(1,sum(cellfun(@numel,schedule.ends))*numel(methods));
transport = cell(1,numel(schedule.active));
example = c.saveExamples && rep==1 && phase~="calibration";
if example
    exampleDir = fullfile(folder,'examples',run);
    mkdir(exampleDir);
    trace = cell(1,numel(schedule.active));
end
row = 0;
tb = 0;
for slot=0:schedule.total-1
    if mod(slot,c.spacing)==0
        tb = tb+1;
        tx = generateTx(r,slot,c,base+slot);
        [y,parts,noiseW] = applyChannel(tx,s,c,z,present,base+2e9+slot);
        [grid,obs] = receiveGrid(tx,y,parts,r,s,c);
        buffer{mod(slot,capacity)+1} = obs;
        if ~q.mono
            link = decodeLink(grid,r,tx);
            link.condition = q.condition;
            link.run = run;
            link.waveform = q.condition+"-"+run+"-"+slot;
            link.noiseW = noiseW;
            link.directInBandSNR = 10*log10(mean(abs(parts(:,:,1)).^2,'all')/noiseW);
            link.noiseSeed = base+2e9+slot;
            link.present = present;
            link.phase = phase;
            transport{tb} = link;
        end
        if example
            trace{tb} = roadState(s,tx.time);
            if tb==1
                pilotRE = r.pilot;
                save(fullfile(exampleDir,'firstSlot.mat'),'tx','y','grid','parts','pilotRE','obs');
            end
        end
    end
    for j=1:numel(schedule.lengths)
        stop = slot+1;
        len = schedule.lengths(j);
        start = stop-len;
        if start<0 || (~c.timeline && start~=0) || mod(start,c.hopSlots)~=0
            continue
        end
        active = start+mod(-start,c.spacing):c.spacing:slot;
        cells = buffer(mod(active,capacity)+1);
        block = [cells{:}];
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
            if phase~="calibration" && ~isempty(peaks)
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
end
if example
    lastTime = schedule.total*c.slot;
    if c.timeline, lastTime = s.duration; end
    times = [schedule.active*c.slot lastTime];
    trace{end+1} = roadState(s,lastTime);
    save(fullfile(exampleDir,'truth.mat'),'s','z','times','trace','-v7.3');
end
assert(row==numel(record));
windows = struct2table([record{:}]);
comm = table;
if ~q.mono, comm = struct2table([transport{:}]); end
end
