function [summary,folder] = runRailPilot()
% ISAC-R-13. Compare walking and stationary pedestrians beside the same rail.
root = fileparts(mfilename('fullpath'));
stamp = string(datetime('now','Format','yyyyMMdd-HHmmss'));
destination = fullfile(root,'results','ISAC-R-13',"rail-pilot-"+stamp);
[plan,folder] = runFastStudy("run",struct('railPilot',true),destination);
assert(all(plan.status=="complete"));
summary = readtable(fullfile(folder,'job1','summary.csv'),'TextType','string');
summary = sortrows(summary,{'scene','durationMs'});
assert(isequal(summary.scene,["B2";"B2";"B3";"B3"]) && ...
    isequal(summary.durationMs,[4;50;4;50]) && all(summary.noiseMode=="thermal") && ...
    all(summary.nYes==20 & summary.nNo==20 & summary.nCalibration==99));
summary.nAmbiguous = round(summary.ambiguousRate.*summary.nYes);
writetable(summary,fullfile(folder,'summary.csv'));
disp(summary(:,{'scene','durationMs','nMatched','nAlarm','nAmbiguous','pd','pfa','ambiguousRate'}));
end
