function thresholds = calibrate(w,c)
% §5.9.4. One maximum per independent calibration drive for the drive cutoff.
assert(all(w.phase=="calibration" & ~w.present));
ids = unique(w.calibrationID);
records = cell(1,numel(ids));
for j=1:numel(ids)
    a = w(w.calibrationID==ids(j),:);
    tr = findgroups(a.rep);
    maxima = splitapply(@max,a.maxScore,tr);
    b.calibrationID = ids(j);
    b.method = a.method(1);
    b.slots = a.slots(1);
    b.condition = a.condition(1);
    b.nCalibration = height(a);
    b.nDrives = numel(maxima);
    b.pfa = c.pfa;
    [b.windowThreshold,b.windowRank] = cutoff(a.maxScore,c);
    [b.driveThreshold,b.driveRank] = cutoff(maxima,c);
    b.rankCorrection = c.rankCorrection;
    b.source = "local";
    records{j} = b;
end
thresholds = struct2table([records{:}]);
end

function [v,k] = cutoff(scores,c)
sorted = sort(scores);
n = numel(sorted);
k = ceil((1-c.pfa)*(n+double(c.rankCorrection)));
assert(k<=n,'ISAC:CalibrationSize','Not enough independent calibration scores for the target Pfa.');
v = sorted(k);
end
