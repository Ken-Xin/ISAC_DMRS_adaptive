function [comparison,folder] = runB2Speed()
% ISAC-R-13. Reuse the matched 40 km/h pilot when its raw trials are available.
root = fileparts(mfilename('fullpath'));
parent = fullfile(root,'results','ISAC-R-13');
baseline = fullfile(parent,'rail-pilot-20261217-154520');
speeds = [40 60 80];
reuse = isfile(fullfile(baseline,'job1','C000001','evaluation.csv')) && ...
    isfile(fullfile(baseline,'job1','summary.csv'));
if reuse, speeds = [60 80]; end
stamp = string(datetime('now','Format','yyyyMMdd-HHmmss'));
[plan,folder] = runFastStudy("run",struct('railPilot',speeds),fullfile(parent,"B2-speed-"+stamp));
assert(all(plan.status=="complete"));
sources = folder;
if reuse, sources = [string(baseline) folder]; end
tables = cell(numel(sources),1);
for j = 1:numel(sources)
    job = fullfile(sources(j),'job1');
    stats = readtable(fullfile(job,'summary.csv'),'TextType','string');
    stats = stats(stats.scene=="B2",:);
    assert(all(stats.noiseMode=="thermal" & stats.method=="mono" & stats.rb==40 & ...
        stats.dmrs==3 & stats.nYes==20 & stats.nNo==20 & stats.nCalibration==99));
    [~,name] = fileparts(sources(j));
    stats.source = repmat(name,height(stats),1);
    stats.nCandidates = zeros(height(stats),1);
    for k = 1:height(stats)
        ev = readtable(fullfile(job,stats.condition(k),'evaluation.csv'),'TextType','string');
        trials = ev(ev.phase=="present" & ev.slots==stats.slots(k),:);
        assert(height(trials)==20 && all(isfinite(trials.pScore) | trials.pScore==-Inf));
        stats.nCandidates(k) = nnz(isfinite(trials.pScore));
    end
    stats.candidateRate = stats.nCandidates./stats.nYes;
    tables{j} = stats(:,{'speed','durationMs','nCandidates','nYes','candidateRate', ...
        'nMatched','pd','nAlarm','nNo','pfa','source','condition'});
end
comparison = sortrows(vertcat(tables{:}),{'speed','durationMs'});
assert(isequal(comparison.speed,[40;40;60;60;80;80]) && ...
    isequal(comparison.durationMs,[4;50;4;50;4;50]));
writetable(comparison,fullfile(folder,'B2_speed_comparison.csv'));
disp(comparison);
end
