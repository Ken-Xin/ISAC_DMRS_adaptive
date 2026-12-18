function [validation,out] = runB2Validation(screen)
% ISAC-R-13: a new paired sample at the selected duration, per speed.
% Keep all original 99-draw thresholds frozen. Seeds for evaluation draws 21:100.
arguments
    screen (1,1) string
end
state = jsondecode(fileread(fullfile(screen,'manifest.json')));
assert(string(state.status)=="complete" && strcmp(state.matlab,version));
pilot = summarizeB2Windows(screen);
assert(height(pilot)==32 && all(pilot.nYes==20 & pilot.nNo==20));
selected = pilot([],:);
for speed = [40 60 80 100]
    eligible = pilot(pilot.speed==speed & pilot.nAlarm==0 & pilot.nMatched>0,:);
    if isempty(eligible)
        % Report a separate comparison at 100 km/h, which had no passing arm.
        assert(speed==100);
        eligible = pilot(pilot.speed==speed & pilot.durationMs==16,:);
    end
    ranked = sortrows(eligible,{'nMatched','durationMs'},{'descend','ascend'});
    selected = [selected;ranked(1,:)]; %#ok<AGROW>
end
assert(~isempty(selected),'No candidate met the screening rule.');
stamp = string(datetime('now','Format','yyyyMMdd-HHmmss'));
out = fullfile(fileparts(screen),"B2-validation-"+stamp);
assert(~isfolder(out));
mkdir(out);
writetable(selected,fullfile(out,'selected.csv'));
validation = selected([],:);
for j=1:height(selected)
    a = selected(j,:);
    source = fullfile(screen,'job1',a.condition);
    sweep = struct('speeds',a.speed,'durationMs',a.durationMs,'nEvaluation',80,'baseline',source);
    destination = fullfile(out,"speed"+a.speed);
    [plan,folder] = runFastStudy("run",struct('railPilot',sweep),destination);
    assert(plan.status=="complete" && plan.generations==80*2*a.durationMs);
    more = summarizeB2Windows(folder);
    assert(height(more)==1 && more.speed==a.speed && more.durationMs==a.durationMs && ...
        more.windowThreshold==a.windowThreshold && more.nYes==80 && more.nNo==80);
    validation = [validation;more]; %#ok<AGROW>
    writetable(validation,fullfile(out,'independent80.csv'));
end
end

