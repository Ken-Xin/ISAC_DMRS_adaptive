function [plan,folder] = runExperiment(action,options)
% ISAC-R-13. runExperiment() lists physical receptions without any simulation.
% [plan,folder] = runExperiment("run",struct("scenes","A1","links","AB", ...
%     "layouts","front","speeds",30,"windows",1));
% runExperiment("plot",folder) redraws a completed run from saved files.
arguments
    action (1,1) string {mustBeMember(action,["plan","run","resume","plot"])} = "plan"
    options = struct()
end
root = fileparts(fileparts(fileparts(mfilename('fullpath'))));
oldPath = path;
restore = onCleanup(@() path(oldPath));
addpath(genpath(fullfile(root,'config')),genpath(fullfile(root,'src')));
if action=="plot"
    folder = string(options);
    plan = readtable(fullfile(folder,'conditions.csv'),'TextType','string');
    generateAllFigures(folder);
    return
end
folder = "";
if action=="resume"
    folder = string(options);
    saved = load(fullfile(folder,'config.mat'),'c','manifest');
    c = saved.c;
    manifest = saved.manifest;
    assert(strcmp(manifest.matlab,version),'Use the original MATLAB version.');
    verifySources(root,folder);
else
    c = studySettings(options);
end
plan = experimentPlan(c);
if action=="plan", return, end
vendor = fullfile(root,'vendor','uwicore');
assert(isfolder(vendor),'Install the UWICORE revision listed in README.md.');
versionID = gitInfo(vendor,'rev-parse HEAD');
assert(versionID==c.release && gitInfo(vendor,'status --porcelain --untracked-files=no')=="", ...
    'UWICORE version or tracked files differ from the study baseline.');
addpath(vendor,'-begin');
assert(exist('nrOFDMModulate','file')~=0 && exist('nrSidelinkIndices','file')~=0, ...
    '5G Toolbox or UWICORE is unavailable.');
if action=="run"
    [folder,manifest] = beginRun(root,c,versionID);
end
assert(isscalar(plan.condition) || c.calibrationFrom=="", ...
    'Frozen thresholds must be applied one reception condition at a time.');
plan.status = repmat("pending",height(plan),1);
plan.reason = strings(height(plan),1);
summaries = cell(height(plan),1);
for k=1:height(plan)
    q = table2struct(removevars(plan(k,:),{'status','reason'}));
    destination = fullfile(folder,q.condition);
    if isfile(fullfile(destination,'completed.mat'))
        saved = load(fullfile(destination,'completed.mat'),'summary','condition');
        assert(isequaln(saved.condition,q),'Condition changed since previous run.');
        summaries{k} = saved.summary;
        plan.status(k) = "complete";
    end
end
writetable(plan,fullfile(folder,'conditions.csv'));
for k=find(plan.status=="pending").'
    condition = table2struct(removevars(plan(k,:),{'status','reason'}));
    destination = fullfile(folder,condition.condition);
    work = string(tempname(folder));
    mkdir(work);
    fprintf('[%d/%d] %s %s %s\n',k,height(plan),condition.scene,condition.layout,condition.link);
    started = tic;
    try
        summary = runCondition(condition,c,work);
        summary.elapsedSeconds = repmat(toc(started),height(summary),1);
        save(fullfile(work,'completed.mat'),'summary','condition');
        assert(~isfolder(destination),'Condition directory already exists.');
        movefile(work,destination);
        summaries{k} = summary;
        plan.status(k) = "complete";
    catch exception
        plan.status(k) = "failed";
        plan.reason(k) = string(exception.message);
        writetable(plan,fullfile(folder,'conditions.csv'));
        manifest.status = "failed";
        saveManifest(folder,manifest);
        rethrow(exception)
    end
    writetable(plan,fullfile(folder,'conditions.csv'));
end
writetable(vertcat(summaries{:}),fullfile(folder,'summary.csv'));
manifest.status = "complete";
saveManifest(folder,manifest);
if c.makeFigures, generateAllFigures(folder); end
end

function [folder,manifest] = beginRun(root,c,versionID)
parent = fullfile(root,'results','ISAC-R-13');
if ~isfolder(parent), mkdir(parent); end
[~,suffix] = fileparts(tempname(parent));
folder = fullfile(parent,string(datetime('now','Format','yyyyMMdd-HHmmss'))+"-"+suffix);
mkdir(folder);
manifest.issue = "ISAC-R-13";
manifest.config = c;
manifest.matlab = version;
manifest.toolboxes = ver;
manifest.uwicore = versionID;
manifest.revision = gitInfo(root,'rev-parse HEAD');
manifest.localChanges = gitInfo(root,'status --short');
manifest.units = "metre, second, Hz, W, km/h, probability 0..1";
manifest.seeds = "seed+100000*(rep-1)+1000000000*calibration; bits +slot, scatter +99999, noise +2000000000+slot";
manifest.status = "running";
saveManifest(folder,manifest);
save(fullfile(folder,'config.mat'),'c','manifest');
% Retain exact local code, including untracked MATLAB sources.
mkdir(fullfile(folder,'source','tests','reference'));
for file = ["src","config","tests/reference/runExperiment.m"]
    copyfile(fullfile(root,file),fullfile(folder,'source',file));
end
end

function verifySources(root,folder)
for sub = ["src","config","tests/reference/runExperiment.m"]
    local = fullfile(root,sub);
    if isfolder(local)
        files = dir(fullfile(local,'**','*.m'));
    else
        files = dir(local);
    end
    for k=1:numel(files)
        here = fullfile(files(k).folder,files(k).name);
        there = fullfile(folder,'source',extractAfter(string(here),strlength(string(root))+1));
        assert(isfile(there) && strcmp(fileread(here),fileread(there)), ...
            'Source changed; start a fresh run: %s',here);
    end
end
end

function value = gitInfo(folder,args)
% Only local, fixed Git arguments enter this helper.
[status,out] = system(sprintf('git -C "%s" %s',folder,args));
assert(status==0,'Cannot read Git metadata.');
value = strtrim(string(out));
end

function saveManifest(folder,data)
fid = fopen(fullfile(folder,'manifest.json'),'w','n','UTF-8');
assert(fid>=0,'Cannot write manifest.');
cleanup = onCleanup(@() fclose(fid));
fprintf(fid,'%s\n',jsonencode(data,'PrettyPrint',true));
end
