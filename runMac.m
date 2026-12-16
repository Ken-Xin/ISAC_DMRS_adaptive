function assignments = runMac(machine,action,stages)
% ISAC-R-13. Run the rows assigned to one Mac in config/experiments.csv.
%   runMac(1,"plan")       Check the schedule without generating signals.
%   runMac(1)              Start or continue stages 1 and 2 on Mac 1.
%   runMac(2,"run",1:4)    Start or continue all stages on Mac 2.
arguments
    machine (1,1) double {mustBeMember(machine,[1 2])}
    action (1,1) string {mustBeMember(action,["plan","run","plot"])} = "run"
    stages (1,:) double {mustBeMember(stages,1:4),mustBeNonempty} = [1 2]
end
root = string(fileparts(mfilename('fullpath')));
schedule = readtable(fullfile(root,'config','experiments.csv'), ...
    'TextType','string','Encoding','UTF-8');
assert(numel(unique(schedule.id))==height(schedule) && ...
    all(ismember(schedule.mac,[1 2])) && all(ismember(schedule.stage,1:4)), ...
    'Invalid ID, Mac or stage in config/experiments.csv.');
assignments = schedule(schedule.mac==machine & ismember(schedule.stage,stages),:);
assert(~isempty(assignments),'No assignments for this selection.');
parent = fullfile(root,'results','ISAC-R-13',"Mac"+machine);
assignments.folder = fullfile(parent,assignments.id);

% Check every row before starting the first expensive calculation.
oldPath = path;
cleanup = onCleanup(@()path(oldPath));
addpath(genpath(fullfile(root,'config')),genpath(fullfile(root,'src')),fullfile(root,'fast'));
settings = cell(height(assignments),1);
for k = 1:height(assignments)
    row = assignments(k,:);
    settings{k} = struct('scenes',row.scene,'layouts',row.layout, ...
        'links',split(row.links,"|").','speeds',row.speedKmh,'seed',row.seed, ...
        'nCalibration',100,'nEvaluation',100,'makeFigures',false,'saveExamples',false);
    p = fastPlan(settings{k});
    assert(height(p)==row.conditions && numel(unique(p.bundle))==row.bundles && ...
        sum(p.generations)==row.waveforms && all(p.scene==row.scene) && ...
        isequal(sort(unique(p.link)),sort(settings{k}.links(:))), ...
        'Check the assignments for %s in config/experiments.csv.',row.id);
end
fprintf('Mac %d | %d assignments | %d conditions | %d waveforms\n',machine, ...
    height(assignments),sum(assignments.conditions),sum(assignments.waveforms));
if action=="plan"
    disp(assignments(:,{'id','stage','scene','layout','speedKmh','links','conditions'}));
    return
end

for k = 1:height(assignments)
    row = assignments(k,:);
    folder = row.folder;
    fprintf('\nMac %d [%d/%d] %s | %s %s %d km/h | %s\n', ...
        machine,k,height(assignments),row.id,row.scene,row.layout,row.speedKmh,row.links);
    if action=="plot"
        assert(isfile(fullfile(folder,'manifest.json')),'Missing study: %s',folder);
        progress = jsondecode(fileread(fullfile(folder,'manifest.json')));
        assert(strcmp(progress.status,'complete'),'Study still incomplete: %s',folder);
        runFastStudy("plot",folder);
    elseif isfile(fullfile(folder,'study.mat'))
        saved = load(fullfile(folder,'study.mat'),'options');
        assert(isequaln(saved.options,settings{k}),'Settings differ for %s.',row.id);
        runFastStudy("resume",folder);
    else
        runFastStudy("run",settings{k},folder);
    end
end
fprintf('\nMac %d finished. %s\n',machine,parent);
end
