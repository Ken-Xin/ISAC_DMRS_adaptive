function [report,folder] = runPhase1(action,source)
% ISAC-R-13: runPhase1("plan"), runPhase1("quick"), runPhase1("run").
% Resume the exact saved configuration with runPhase1("resume",folder).
arguments
    action (1,1) string {mustBeMember(action,["plan","quick","run","resume"])} = "quick"
    source (1,1) string = ""
end
assert((action=="resume")==(source~=""),'Only resume takes a saved Phase 1 folder.');
if action=="plan"
    report = runFastStudy("plan",struct('phase1',"quick"));
    folder = "";
    disp(report);
    return
end
if action=="resume"
    saved = load(fullfile(source,'study.mat'),'options');
    assert(isfield(saved.options,'phase1'),'Select a Phase 1 study folder.');
    mode = saved.options.phase1;
    [~,folder] = runFastStudy("resume",source);
else
    mode = action;
    [~,folder] = runFastStudy("run",struct('phase1',mode));
end
report = readtable(fullfile(folder,'summary.csv'),'TextType','string');
assert(height(report)==56 && all(report.link=="AA" & report.scene=="A1") && ...
    isequal(unique(report.speed(report.noiseMode=="thermal")),[40;60;80]) && ...
    isequal(unique(report.speed(report.noiseMode=="reference")),40));
report = sortrows(report,{'noiseMode','speed','rb','spacing','slots','method'});
disp(report(:,{'noiseMode','speed','method','rb','spacing','slots','nYes','pdPresence','pdPosition', ...
    'pdDoppler','pfa','positionRmseM','dopplerRmseHz'}));
if mode=="quick"
    fprintf('Pilot only: 20 evaluation pairs. One false alarm changes Pfa by 5 percentage points.\n');
end
fprintf('Summary: %s\n',fullfile(folder,'summary.csv'));
end
