function [comparison,folder] = runB2Suppression()
% ISAC-R-13: matched DM-RS receivers on the same B2 waveforms.
root = fileparts(mfilename('fullpath'));
stamp = string(datetime('now','Format','yyyyMMdd-HHmmss'));
destination = fullfile(root,'results','ISAC-R-13',"B2-suppression-"+stamp);
opts = struct('railPilot',"suppression");
[plan,folder] = runFastStudy("run",opts,destination);
assert(height(plan)==1 && plan.status=="complete" && plan.methods==2);
stats = readtable(fullfile(folder,'job1','summary.csv'),'TextType','string');
stats = sortrows(stats,{'durationMs','method'});
assert(isequal(stats.method,["mono";"monoClutter";"mono";"monoClutter"]) && ...
    isequal(stats.durationMs,[4;4;50;50]) && all(stats.noiseMode=="thermal") && ...
    all(stats.nYes==20 & stats.nNo==20 & stats.nCalibration==99));
comparison = stats(:,{'durationMs','method','nCandidates','nYes','candidateRate', ...
    'nMatched','pd','nAlarm','nNo','pfa','railSuppressionDB','pedestrianLossDB','windowThreshold'});
writetable(comparison,fullfile(folder,'B2_suppression_comparison.csv'));
disp(comparison);
end
