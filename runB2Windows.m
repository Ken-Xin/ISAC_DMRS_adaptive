function [comparison,folder] = runB2Windows(speeds,durationMs,nEvaluation)
% ISAC-R-13. B2 walking, mono DM-RS, ego-speed suppression. Same seed for nested trials.
arguments
    speeds (1,:) double = [40 60 80 100]
    durationMs (1,:) double = [4 8 12 16 20 30 40 50]
    nEvaluation (1,1) double = 20
end
root = fileparts(mfilename('fullpath'));
stamp = string(datetime('now','Format','yyyyMMdd-HHmmss'));
destination = fullfile(root,'results','ISAC-R-13',"B2-ego-"+stamp);
sweep = struct('speeds',speeds,'durationMs',durationMs,'nEvaluation',nEvaluation);
[plan,folder] = runFastStudy("run",struct('railPilot',sweep),destination);
assert(all(plan.status=="complete"));
comparison = summarizeB2Windows(folder);
assert(isequal(comparison.speed,repelem(speeds(:),numel(durationMs))) && ...
    isequal(comparison.durationMs,repmat(durationMs(:),numel(speeds),1)));
assert(all(comparison.nYes==nEvaluation & comparison.nNo==nEvaluation));
end
