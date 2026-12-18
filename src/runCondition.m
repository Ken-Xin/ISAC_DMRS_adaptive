function summary = runCondition(q,c,folder)
s = buildScenario(q,c);
schedule = scheduleResources(s,c);
c.referenceW = c.txW;
if c.energySlots>0
    c.txW = c.referenceW*c.energySlots/numel(schedule.active);
end
assert(schedule.total<99999,'Duration exceeds the reserved seed range.');
r = linkResources(q,c);
save(fullfile(folder,'scenario.mat'),'s','schedule','c');
if strlength(c.calibrationFrom)==0
    calibration = cell(c.nCalibration,1);
    for rep=1:c.nCalibration
        calibration{rep} = runLink(s,c,r,"calibration",rep,folder);
    end
    training = vertcat(calibration{:});
    thresholds = calibrate(training,c);
    clear calibration
    appendRows(fullfile(folder,'windows.csv'),training);
    clear training
else
    % For matched background controls reuse the reference thresholds exactly.
    origin = fileparts(c.calibrationFrom);
    source = load(fullfile(origin,'scenario.mat'),'s','schedule');
    settings = load(fullfile(fileparts(origin),'config.mat'),'c');
    for key = ["link","speed","layout","snrDB","dmrs","rb","rx","spacing"]
        assert(isequaln(q.(key),source.s.q.(key)),'Frozen threshold mismatch: %s',key);
    end
    for key = ["lengthGrid","dopplerGrid","directionGrid","delayOnly","minEnergyRatio", ...
               "timeline","hopSlots","pfa","noiseMode","energySlots","idealReference", ...
               "monoReference","compareSuppression","temperatureK","noiseFigureDB", ...
               "refineHz","refinePeaks","rankCorrection"]
        assert(isequaln(c.(key),settings.c.(key)),'Incompatible calibration: %s',key);
    end
    assert(c.referenceW==settings.c.txW,'Different reference transmit power.');
    assert(isequal(schedule,source.schedule),'Different observation schedules.');
    thresholds = readtable(c.calibrationFrom,'TextType','string');
    assert(isscalar(unique(thresholds.condition)) && ...
        isequal(sort(unique(thresholds.slots)),sort(schedule.lengths(:))), ...
        'Supply one matching reference condition.');
    thresholds.source(:) = c.calibrationFrom;
    thresholds.condition(:) = q.condition;
    thresholds.calibrationID = q.condition+"-"+thresholds.method+"-"+thresholds.slots;
end
writetable(thresholds,fullfile(folder,'thresholds.csv'));
windows = cell(c.nEvaluation,2);
communication = cell(c.nEvaluation,2);
for rep=1:c.nEvaluation
    for arm=1:2
        names = ["absent","present"];
        [w,tb] = runLink(s,c,r,names(arm),rep,folder);
        windows{rep,arm} = w;
        communication{rep,arm} = tb;
        appendRows(fullfile(folder,'windows.csv'),w);
        appendRows(fullfile(folder,'communication.csv'),tb);
    end
end
[summary,detail,drives,pairs] = evaluateResults(vertcat(windows{:}), ...
    vertcat(communication{:}),thresholds,s,c);
writetable(detail,fullfile(folder,'evaluation.csv'));
writetable(drives,fullfile(folder,'drives.csv'));
appendRows(fullfile(folder,'paired.csv'),pairs);
end
