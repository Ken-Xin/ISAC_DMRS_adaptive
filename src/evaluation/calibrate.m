function thresholds = calibrate(w,c)
% §5.9.4. Empirical inverse CDF, strict score > threshold.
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
    b.windowThreshold = cutoff(a.maxScore,c.pfa);
    b.driveThreshold = cutoff(maxima,c.pfa);
    b.source = "local";
    records{j} = b;
end
thresholds = struct2table([records{:}]);
end

function v = cutoff(scores,pfa)
sorted = sort(scores);
v = sorted(ceil((1-pfa)*numel(sorted)));
end
