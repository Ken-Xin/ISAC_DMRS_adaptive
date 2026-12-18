function comparison = summarizeB2Windows(folder)
% Recover candidate counts independently of the optional rail-power diagnostics.
stats = readtable(fullfile(folder,'job1','summary.csv'),'TextType','string');
assert(all(stats.scene=="B2" & stats.method=="monoClutter" & stats.noiseMode=="thermal" & ...
    stats.nCalibration==99 & stats.nYes==stats.nNo));
stats.nCandidates = zeros(height(stats),1);
stats.windowThreshold = nan(height(stats),1);
for id = unique(stats.condition).'
    ev = readtable(fullfile(folder,'job1',id,'evaluation.csv'),'TextType','string');
    for k = find(stats.condition==id).'
        yes = ev(ev.slots==stats.slots(k) & ev.phase=="present",:);
        assert(height(yes)==stats.nYes(k) && all(yes.gamma==yes.gamma(1)));
        stats.nCandidates(k) = nnz(isfinite(yes.pScore));
        stats.windowThreshold(k) = yes.gamma(1);
        assert(nnz(yes.pScore>yes.gamma)==stats.nMatched(k));
    end
end
stats.candidateRate = stats.nCandidates./stats.nYes;
comparison = sortrows(stats(:,{'speed','durationMs','nCandidates','nYes','candidateRate', ...
    'nMatched','pd','nAlarm','nNo','pfa','windowThreshold','condition', ...
    'method','railSuppressionDB','pedestrianLossDB'}),{'speed','durationMs'});
writetable(comparison,fullfile(folder,'B2_windows_comparison.csv'));
disp(comparison);
end
