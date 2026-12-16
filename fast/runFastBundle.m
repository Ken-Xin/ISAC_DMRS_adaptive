function timing = runFastBundle(conditions,configs,folders,examples)
% One source plus any matched spacing contrasts, each scored and calibrated
% separately. Only the source generates waveforms, noise and received grids.
configs = configs(:);
n = numel(configs);
assert(numel(conditions)==n && numel(folders)==n && numel(examples)==n);
scenes = cell(n,1);
schedules = cell(n,1);
for j=1:n
    c = configs(j);
    c.referenceW = c.txW;
    assert(~c.timeline && ~c.fixedCount && c.energySlots==0 && ...
        c.noiseMode=="reference" && c.calibrationFrom=="" && ~c.idealReference);
    s = buildScenario(conditions(j),c);
    schedule = scheduleResources(s,c);
    assert(schedule.total<99999);
    scenes{j} = s;
    schedules{j} = schedule;
    if j>1
        shared = {'scene','layout','speed','link','background','snrDB','dmrs','rb','rx','methods'};
        for k=1:numel(shared)
            assert(isequal(conditions(j).(shared{k}),conditions(1).(shared{k})));
        end
        ignore = {'spacing','windows','dmrs','saveExamples','makeFigures'};
        assert(isequaln(rmfield(configs(1),ignore),rmfield(configs(j),ignore)));
        assert(all(ismember(schedule.active,schedules{1}.active)) && ~examples(j));
    end
    c.saveExamples = examples(j);
    save(fullfile(folders(j),'scenario.mat'),'s','schedule','c');
end
s = scenes{1};
c = configs(1);
c.referenceW = c.txW;
r = linkResources(s.q,c);
slots = schedules{1}.active;
assert(c.spacing==1 && isequal(slots,0:max(c.windows)-1));
% Avoid keeping ADC captures across trials. Limit the FIR bank to a bounded
% block of draws even for larger future trial counts.
starts = [c.seed+1e9+(0:c.nCalibration-1)*1e5, c.seed+(0:c.nEvaluation-1)*1e5];
training = cell(c.nCalibration,n);
windows = cell(c.nEvaluation,2,n);
comm = cell(c.nEvaluation,2,n);
timing = struct('bank',0,'calibration',0,'evaluation',0,'aggregation',0, ...
    'generated',0,'slotsPerDraw',numel(slots));
for first = 1:100:numel(starts)
    ids = first:min(first+99,numel(starts));
    started = tic;
    draws = arrayfun(@(b)scatteringDraw(s,c,b+99999),starts(ids),'UniformOutput',false);
    initial = generateTx(r,0,c,starts(first));
    bank = prepareTapBank(s,c,initial,slots,draws);
    timing.bank = timing.bank+toc(started);
    for i=1:numel(ids)
        started = tic;
        index = ids(i);
        calibration = index<=c.nCalibration;
        if calibration
            rep = index;
            phases = "calibration";
        else
            rep = index-c.nCalibration;
            phases = ["absent","present"];
        end
        base = starts(index);
        keep = examples(1) && ~calibration && rep==1;
        runs = phases+"-"+string(sprintf('%06d',rep));
        if keep
            for run=runs, mkdir(fullfile(folders(1),'examples',run)); end
        end
        obs = cell(numel(phases),numel(slots));
        tb = cell(size(obs));
        for b=1:numel(slots)
            slot = slots(b);
            if i==1 && b==1
                tx = initial;
            else
                tx = generateTx(r,slot,c,base+slot);
            end
            timing.generated = timing.generated+1;
            noiseSeed = base+2e9+slot;
            [parts,noiseW] = applyTapBank(tx,s,c,bank,b,i,~calibration,noiseSeed);
            for arm=numel(phases):-1:1
                % P+ first, then remove the pedestrian only. The receiver
                % still demodulates and decodes each hypothesis separately.
                if ~calibration && arm==1, parts(:,:,2) = 0; end
                y = sum(parts,3);
                [grid,o] = receiveGrid(tx,y,parts,r,s,c);
                obs{arm,b} = o;
                if ~s.q.mono
                    link = decodeLink(grid,r,tx);
                    link.condition = s.q.condition;
                    link.run = runs(arm);
                    link.waveform = s.q.condition+"-"+runs(arm)+"-"+slot;
                    link.noiseW = noiseW;
                    link.directInBandSNR = 10*log10(mean(abs(parts(:,:,1)).^2,'all')/noiseW);
                    link.noiseSeed = noiseSeed;
                    link.present = phases(arm)=="present";
                    link.phase = phases(arm);
                    tb{arm,b} = link;
                end
                if keep && b==1
                    saveFirst(fullfile(folders(1),'examples',runs(arm)),tx,y,grid,parts,r.pilot,o);
                end
            end
        end
        for arm=1:numel(phases)
            transport = table;
            if ~calibration && ~s.q.mono, transport = struct2table([tb{arm,:}]); end
            for j=1:n
                schedule = schedules{j};
                selected = obs(arm,schedule.active+1);
                w = scoreFastDrive(scenes{j},configs(j),schedule,selected,draws{i}, ...
                    phases(arm),runs(arm),rep,base,folders(j),keep && j==1);
                if calibration
                    training{rep,j} = w;
                else
                    windows{rep,arm,j} = w;
                    t = table;
                    if ~s.q.mono
                        t = transport(schedule.active+1,:);
                        assert(isequal(t.slot(:).',schedule.active));
                        t.condition(:) = conditions(j).condition;
                        t.waveform = t.condition+"-"+t.run+"-"+t.slot;
                    end
                    comm{rep,arm,j} = t;
                end
            end
        end
        if calibration
            timing.calibration = timing.calibration+toc(started);
        else
            timing.evaluation = timing.evaluation+toc(started);
        end
        if mod(rep,10)==0 || index==numel(starts)
            if calibration
                fprintf('  calibration %d/%d\n',rep,c.nCalibration);
            else
                fprintf('  P-/P+ pairs %d/%d\n',rep,c.nEvaluation);
            end
        end
    end
    clear bank draws
end
started = tic;
for j=1:n
    folder = folders(j);
    c = configs(j);
    s = scenes{j};
    condition = s.q;
    train = vertcat(training{:,j});
    thresholds = calibrate(train,c);
    evaluation = vertcat(windows{:,:,j});
    communication = table;
    if ~condition.mono
        communication = vertcat(comm{:,:,j});
        assert(height(communication)==2*c.nEvaluation*numel(schedules{j}.active));
    end
    assert(height(evaluation)==2*c.nEvaluation*condition.methods*numel(c.windows));
    assert(height(train)==c.nCalibration*condition.methods*numel(c.windows));
    [summary,detail,drives,pairs] = evaluateResults(evaluation,communication,thresholds,s,c);
    writetable(thresholds,fullfile(folder,'thresholds.csv'));
    % runCondition appends raw records in (rep, arm) order, but passes
    % (arm, rep) order to evaluateResults. Match both without per-run I/O.
    rawWindows = windows(:,:,j).';
    writetable(vertcat(train,rawWindows{:}),fullfile(folder,'windows.csv'));
    if ~condition.mono
        rawComm = comm(:,:,j).';
        writetable(vertcat(rawComm{:}),fullfile(folder,'communication.csv'));
    end
    writetable(detail,fullfile(folder,'evaluation.csv'));
    writetable(drives,fullfile(folder,'drives.csv'));
    appendRows(fullfile(folder,'paired.csv'),pairs);
    save(fullfile(folder,'completed.mat'),'summary','condition');
end
timing.aggregation = toc(started);
assert(timing.generated==numel(starts)*numel(slots));
end

function saveFirst(folder,tx,y,grid,parts,pilotRE,obs)
save(fullfile(folder,'firstSlot.mat'),'tx','y','grid','parts','pilotRE','obs');
end
