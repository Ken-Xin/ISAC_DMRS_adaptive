function [summary,scored,drives,pairs] = evaluateResults(w,communication,thresholds,s,c)
% §5.9. The two hypotheses and the control/calibration partition remain explicit.
assert(~any(w.phase=="calibration"));
[found,index] = ismember(w.calibrationID,thresholds.calibrationID);
assert(all(found),'Missing calibration.');
w.gamma = thresholds.windowThreshold(index);
w.driveGamma = thresholds.driveThreshold(index);
w.detected = w.maxScore>w.gamma;
w.positionHit = w.present & w.positionScore>w.gamma;
w.dopplerHit = w.positionHit & abs(w.positionErrorHz)<=c.matchHz;
w.positionErrorM(~w.positionHit) = NaN;
w.positionErrorHz(~w.positionHit) = NaN;
w.hit = w.present & w.pScore>w.gamma;
w.falseAlarm = ~w.present & w.maxScore>w.gamma;
w.confused = w.confusionScore>w.gamma;
w.ambiguous = w.ambiguousScore>w.gamma;
w.driveHit = w.present & w.pScore>w.driveGamma;
w.driveFalse = ~w.present & w.maxScore>w.driveGamma;
w.errorM(~w.hit) = NaN;
w.errorHz(~w.hit) = NaN;
w.bBlocked = nan(height(w),1);
if startsWith(s.q.link,"B")
    w.bBlocked = double(w.txBlocked);
elseif endsWith(s.q.link,"B")
    w.bBlocked = double(w.rxBlocked);
end
w.afterRecovery = false(height(w),1);
% Same deterministic road geometry for every replicate. Record the first
% observed B-P reopening for each window duration, at the decision time.
for len = unique(w.slots).'
    first = w(w.slots==len & w.rep==1 & w.present,:);
    opening = find(diff(first.bBlocked)==-1,1)+1;
    if ~isempty(opening)
        mask = w.slots==len & w.time>=first.time(opening) & w.bBlocked==0;
        w.afterRecovery(mask) = true;
    end
end
scored = w;
ids = unique(w.calibrationID);
rows = cell(1,numel(ids));
runs = cell(size(rows));
for j=1:numel(ids)
    t = w(w.calibrationID==ids(j),:);
    yes = t(t.present,:);
    no = t(~t.present,:);
    d = driveRows(yes,no,s,c);
    runs{j} = d;
    b = s.q;
    b.calibrationID = ids(j);
    b.method = t.method(1);
    b.slots = t.slots(1);
    b.durationMs = b.slots*c.slot*1000;
    b.activeTxW = c.txW;
    b.energyJ = c.txW*c.slot*mean(yes.nTx);
    b.nYes = height(yes);
    b.nNo = height(no);
    b.nMatched = nnz(yes.hit);
    b.nMiss = b.nYes-b.nMatched;
    b.nAlarm = nnz(no.falseAlarm);
    b.nSyncFailure = nnz(~t.syncOK);
    % pd preserves the original joint matching rule for comparisons.
    b.pd = mean(yes.hit);
    b.nPresence = nnz(yes.detected);
    b.nPosition = nnz(yes.positionHit);
    b.nDoppler = nnz(yes.dopplerHit);
    b.pdPresence = b.nPresence/b.nYes;
    b.pdPosition = b.nPosition/b.nYes;
    b.pdDoppler = b.nDoppler/b.nYes;
    b.dopplerGivenPosition = ratio(b.nDoppler,b.nPosition);
    b.positionRmseM = sqrt(mean(yes.positionErrorM.^2,'omitnan'));
    b.dopplerRmseHz = sqrt(mean(yes.positionErrorHz.^2,'omitnan'));
    if c.delayOnly
        b.nDoppler = NaN;
        b.pdDoppler = NaN;
        b.dopplerGivenPosition = NaN;
    end
    b.pilotRE = mean(yes.pilotRE);
    b.payloadRE = mean(yes.payloadRE);
    b.refineHz = c.refineHz;
    b.targetPfa = c.pfa;
    b.nCalibration = thresholds.nCalibration(find(thresholds.calibrationID==ids(j),1));
    noiseConfig = c;
    if ~isfield(c,'referenceW'), noiseConfig.referenceW = c.txW; end
    b.noiseW = noisePower(noiseConfig,s.q.snrDB);
    b.noiseDBm = 10*log10(b.noiseW)+30;
    if c.noiseMode~="reference", b.snrDB = NaN; end
    b.pfa = mean(no.falseAlarm);
    [b.pdLow,b.pdHigh] = rateInterval(yes.hit,yes.rep);
    [b.faLow,b.faHigh] = rateInterval(no.falseAlarm,no.rep);
    b.ambiguousRate = mean(yes.ambiguous);
    b.separation = NaN;
    if s.reflect && ~ismember(s.group,["A","E"]), b.separation = b.pd; end
    b.confusion = NaN;
    b.confusionAbsent = NaN;
    if ismember(s.group,["C","F"]) && s.reflect
        b.confusion = mean(yes.confused);
        b.confusionAbsent = mean(no.confused);
    end
    b.rmseM = sqrt(mean(yes.errorM.^2,'omitnan'));
    b.rmseHz = sqrt(mean(yes.errorHz.^2,'omitnan'));
    b.scnrDB = dbRatio(sum(yes.signal),sum(yes.interference));
    b.suppressionDB = dbRatio(sum(yes.directBefore),sum(yes.directAfter));
    b.pRetained = ratio(sum(yes.pAfter),sum(yes.pBefore));
    if ismember('railBefore',yes.Properties.VariableNames)
        b.nCandidates = nnz(isfinite(yes.pScore));
        b.candidateRate = b.nCandidates/b.nYes;
        b.railSuppressionDB = dbRatio(sum(yes.railBefore),sum(yes.railAfter));
        b.pedestrianLossDB = dbRatio(sum(yes.pBefore),sum(yes.pAfter));
        b.windowThreshold = t.gamma(1);
    end
    b.drivePfa = mean(d.falseAlarm);
    b.endMiss = NaN;
    if c.timeline, b.endMiss = mean(isnan(d.firstDetection)); end
    b.deadlineRate = mean(d.onTime,'omitnan');
    b.beforeRecovery = mean(d.beforeRecovery,'omitnan');
    b.obstructedPd = mean(yes.hit(yes.bBlocked==1));
    b.clearPd = mean(yes.hit(yes.bBlocked==0));
    b.recoveredPd = mean(yes.hit(yes.afterRecovery));
    b.vehiclePoints = c.vehiclePoints;
    b.shadowDB = c.shadowDB;
    b.wallEnd = c.wallEnd;
    b.noiseMode = c.noiseMode;
    b.railSingle = c.railSingle;
    b.railDB = c.railDB;
    b.railN = c.railN;
    b.vehicleDB = c.vehicleDB;
    b.pol = c.pol;
    b.sciPolicy = "known";
    b.nTB = 0;
    b.nFailed = 0;
    b.bler = NaN;
    b.jointBler = NaN;
    b.goodputMbps = NaN;
    b.efficiency = NaN;
    b.blerLow = NaN;
    b.blerHigh = NaN;
    if ~s.q.mono
        % Only one copy per TX, even if many windows cover it.
        stop = max(yes.stopSlot);
        a = communication(communication.present & communication.slot<stop,:);
        elapsed = numel(unique(a.run))*stop*c.slot;
        b.nTB = height(a);
        b.nFailed = nnz(a.tbFail);
        b.bler = b.nFailed/b.nTB;
        [b.blerLow,b.blerHigh] = rateInterval(a.tbFail,a.run);
        b.jointBler = mean(a.jointDelivered==0);
        b.goodputMbps = sum(a.delivered)/elapsed/1e6;
        b.efficiency = sum(a.delivered)/(elapsed*c.rb*12*c.scsHz);
    end
    rows{j} = b;
end
summary = struct2table([rows{:}]);
drives = vertcat(runs{:});
pairs = pairedMethods(w);
end

function d = driveRows(yes,no,s,c)
list = unique(yes.rep);
items = cell(1,numel(list));
for k=1:numel(list)
    t = yes(yes.rep==list(k),:);
    a.condition = t.condition(1);
    a.calibrationID = t.calibrationID(1);
    a.run = t.run(1);
    a.rep = list(k);
    a.method = t.method(1);
    a.slots = t.slots(1);
    a.endTime = max(t.time);
    a.falseAlarm = any(no.driveFalse(no.rep==list(k)));
    a.firstDetection = NaN;
    a.notification = NaN;
    a.deadline = s.deadline;
    a.onTime = NaN;
    a.beforeRecovery = NaN;
    a.recovery = NaN;
    a.afterRecoveryDelay = NaN;
    if c.timeline
        if any(t.driveHit), a.firstDetection = min(t.time(t.driveHit)); end
        if isfinite(s.deadline)
            a.onTime = double(a.firstDetection<=s.deadline);
        end
        recovery = find(t.afterRecovery,1);
        if ~isempty(recovery)
            a.recovery = t.time(recovery);
            a.beforeRecovery = double(a.firstDetection<a.recovery);
            valid = t.driveHit & t.afterRecovery;
            if any(valid), a.afterRecoveryDelay = min(t.time(valid))-a.recovery; end
        end
    end
    items{k} = a;
end
d = struct2table([items{:}]);
end

function pairs = pairedMethods(w)
pairs = table;
for width=unique(w.slots).'
    a = w(w.slots==width & w.present,:);
    baseline = "none";
    if any(a.method=="mono"), baseline = "mono"; end
    ref = a(a.method==baseline,:);
    if isempty(ref), continue, end
    for method=setdiff(unique(a.method),baseline).'
        x = a(a.method==method,:);
        assert(isequal([x.rep x.stopSlot],[ref.rep ref.stopSlot]));
        delta = double(x.hit)-double(ref.hit);
        group = findgroups(x.rep);
        ci = driveBootstrap(accumarray(group,delta),accumarray(group,1));
        row = table(x.condition(1),width,method,mean(delta),ci(1),ci(2), ...
            'VariableNames',{'condition','slots','method','deltaPd','low','high'});
        pairs = [pairs;row]; %#ok<AGROW>
    end
end
end

function v = ratio(a,b)
v = NaN;
if b>0, v = a/b; end
end

function v = dbRatio(a,b)
v = 10*log10(ratio(a,b));
if b==0 && a>0, v = Inf; end
end
