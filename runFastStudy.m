function [plan,folder] = runFastStudy(action,options,outputFolder)
% ISAC-R-13. Run one study or redraw its figures. Use runMac for the two-Mac schedule.
arguments
    action (1,1) string {mustBeMember(action,["plan","benchmark","run","resume","plot"])} = "plan"
    options = struct()
    outputFolder (1,1) string = ""
end
assert(outputFolder=="" || action=="run",'Only a new run accepts an output folder.');
root = string(fileparts(mfilename('fullpath')));
oldPath = path;
cleanup = onCleanup(@()path(oldPath));
addpath(genpath(fullfile(root,'config')),genpath(fullfile(root,'src')),fullfile(root,'fast'));
folder = "";
if action=="plot"
    folder = string(options);
    plan = readtable(fullfile(folder,'plan.csv'),'TextType','string');
    plotJobs(folder,unique(plan.job));
    return
end
if action=="resume"
    folder = string(options);
    state = load(fullfile(folder,'study.mat'),'options','manifest');
    assert(strcmp(state.manifest.matlab,version) && ~state.manifest.benchmark, ...
        'Resume only a production study in the original MATLAB version.');
    snapshot(root,folder,true);
    options = state.options;
end
[plan,configs] = fastPlan(options);
if action=="plan"
    fprintf('%d conditions, %d bundles, %d transmitted waveforms\n', ...
        height(plan),numel(unique(plan.bundle)),sum(plan.generations));
    return
end
vendor = fullfile(root,'vendor','uwicore');
assert(isfolder(fullfile(vendor,'.git')),'Install UWICORE in vendor/uwicore as described in README.md.');
assert(gitRead(vendor,"rev-parse HEAD")==configs(1).release && ...
    gitRead(vendor,"status --porcelain --untracked-files=no")=="", ...
    'UWICORE does not match the study release.');
addpath(vendor,'-begin');
assert(exist('nrOFDMModulate','file')~=0 && exist('nrSidelinkIndices','file')~=0, ...
    '5G Toolbox or UWICORE is unavailable.');
if action=="benchmark"
    assert(isempty(fieldnames(options)),'Benchmark uses the complete job list.');
    [sample,counts] = benchmarkSample(plan);
    counts.setupTwiceHours = zeros(height(counts),1);
    counts.linearHours = zeros(height(counts),1);
    configs = reducedCounts(configs);
    plan.generations = plan.generations/100*configs(1).nEvaluation;
else
    sample = unique(plan.bundle);
end
if action~="resume"
    folder = outputFolder;
    if folder==""
        parent = fullfile(root,'results','ISAC-R-13');
        [~,suffix] = fileparts(tempname);
        stamp = string(datetime('now','Format','yyyyMMdd-HHmmss'));
        folder = fullfile(parent,"fast-"+stamp+"-"+suffix);
    end
    assert(~isfolder(folder) && ~isfile(folder),'Output already exists: %s',folder);
    % Assemble the entire initial checkpoint before publishing its directory.
    destination = folder;
    parent = fileparts(destination);
    if parent=="", parent = string(pwd); end
    if ~isfolder(parent), mkdir(parent); end
    folder = string(tempname(parent));
    mkdir(folder);
    manifest.issue = "ISAC-R-13";
    manifest.matlab = version;
    manifest.benchmark = action=="benchmark";
    manifest.toolboxes = ver;
    manifest.uwicore = configs(1).release;
    manifest.revision = "source snapshot";
    if isfile(fullfile(root,'.git','HEAD'))
        [status,revision] = system(sprintf('git -C "%s" rev-parse --verify HEAD',root));
        if status==0, manifest.revision = strtrim(string(revision)); end
    end
    manifest.seeds = "seed+100000*(rep-1)+1e9*calibration; bits +slot, scatter +99999, noise +2e9+slot";
    manifest.detail = "First evaluation pair at example=true only";
    manifest.status = "running";
    save(fullfile(folder,'study.mat'),'options','manifest','configs','sample');
    snapshot(root,folder,false);
    if manifest.benchmark
        plan.example(:) = false;
        plan.sampled = ismember(plan.bundle,sample);
    end
    writetable(plan,fullfile(folder,'plan.csv'));
    for job=unique(plan.job).'
        sub = jobFolder(folder,job);
        mkdir(sub);
        c = configs(job);
        save(fullfile(sub,'config.mat'),'c','manifest');
    end
    movefile(folder,destination);
    folder = destination;
else
    manifest = state.manifest;
    % A second call with the same plan leaves finished results untouched.
    targets = fullfile(jobFolder(folder,plan.job),plan.condition,'completed.mat');
    summaryFiles = fullfile(jobFolder(folder,unique(plan.job)),'summary.csv');
    if all(isfile(targets)) && all(isfile(summaryFiles)) && isfile(fullfile(folder,'manifest.json'))
        try
            progress = jsondecode(fileread(fullfile(folder,'manifest.json')));
            if strcmp(progress.status,'complete')
                fprintf('Already complete: %s\n',folder);
                return
            end
        catch
            % A write interrupted before the final status can be rebuilt from the checkpoints.
        end
    end
end
fprintf('Output: %s\n',folder);
saveProgress(folder,manifest,"running");
summaries = cell(height(plan),1);
plan.status = repmat("pending",height(plan),1);
if manifest.benchmark, plan.status(~plan.sampled) = "unsampled"; end
plan.elapsedSeconds = zeros(height(plan),1);
try
    for t=1:numel(sample)
        ix = find(plan.bundle==sample(t));
        assert(ix(1)==sample(t));
        rows = plan(ix,:);
        fields = {'scene','labels','layout','speed','link','mono','background', ...
            'snrDB','dmrs','rb','rx','spacing','windows','methods','condition'};
        conditions = table2struct(rows(:,fields));
        target = fullfile(jobFolder(folder,rows.job),rows.condition);
        done = isfile(fullfile(target,'completed.mat'));
        if ~all(done)
            fprintf('[%d/%d] job %d %s %s %s %d km/h DM-RS %d\n',t,numel(sample), ...
                rows.job(1),rows.scene(1),rows.layout(1),rows.link(1),rows.speed(1),rows.dmrs(1));
            work = string(tempname(folder));
            mkdir(work);
            staging = fullfile(work,"job"+rows.job);
            for j=1:numel(ix), mkdir(staging(j)); end
            start = tic;
            calibration = "";
            if isfield(options,'phase1') && all(rows.condition~=rows.calibrationSource)
                calibration = fullfile(jobFolder(folder,rows.job),rows.calibrationSource);
            end
            timing = runFastBundle(conditions,configs(rows.job),staging,rows.example,calibration);
            elapsed = toc(start);
            for j=1:numel(ix)
                if done(j), continue, end
                assert(~isfolder(target(j)),'Unexpected incomplete destination.');
                save(fullfile(staging(j),'completed.mat'),'elapsed','timing','-append');
                movefile(staging(j),target(j));
            end
            % Only temporary copies of already-committed siblings can remain.
            rmdir(work,'s');
            fprintf('  %.1f s, %d waveforms\n',elapsed,timing.generated);
        end
        for j=1:numel(ix)
            a = load(fullfile(target(j),'completed.mat'));
            assert(isequaln(a.condition,conditions(j)),'Saved condition differs from plan.');
            summary = a.summary;
            % Attribute wall time only once for the whole bundle.
            summary.elapsedSeconds = repmat(a.elapsed*(j==1),height(summary),1);
            summaries{ix(j)} = summary;
            plan.elapsedSeconds(ix(j)) = a.elapsed*(j==1);
        end
        plan.status(ix) = "complete";
        if isfield(options,'phase1')
            ready = plan.status=="complete";
            writetable(vertcat(summaries{ready}),fullfile(folder,'summary.csv'));
        end
        if (t==1 || mod(t,10)==0 || manifest.benchmark || t==numel(sample) || isfield(options,'phase1'))
            writetable(plan,fullfile(folder,'progress.csv'));
        end
        if manifest.benchmark
            % FIR setup repeated per batch of 100 draws. Matrix products
            % scale with batch size; report two scenarios, not statistical CIs.
            timing = a.timing;
            estimate = (timing.evaluation+timing.calibration)*100/configs(1).nEvaluation;
            fixed = max(0,a.elapsed-sum([timing.evaluation timing.calibration timing.bank]));
            counts.setupTwiceHours(t) = counts.bundles(t)*(estimate+2*timing.bank+fixed)/3600;
            counts.linearHours(t) = counts.bundles(t)*(estimate+ ...
                timing.bank*100/configs(1).nEvaluation+fixed)/3600;
            writetable(counts(1:t,:),fullfile(folder,'estimate.csv'));
        end
    end
    for job=unique(plan.job).'
        sub = jobFolder(folder,job);
        mask = plan.job==job;
        writetable(plan(mask,:),fullfile(sub,'conditions.csv'));
        ids = mask & plan.status=="complete";
        if any(ids), writetable(vertcat(summaries{ids}),fullfile(sub,'summary.csv')); end
    end
    saveProgress(folder,manifest,"complete");
catch exception
    saveProgress(folder,manifest,"failed");
    rethrow(exception)
end
if manifest.benchmark
    fprintf('One Mac, excluding plots: %.1f h (fixed bank setup) / %.1f h (linear bank cost)\n', ...
        sum(counts.setupTwiceHours),sum(counts.linearHours));
elseif configs(1).makeFigures
    plotJobs(folder,unique(plan.job));
end
end

function directory = jobFolder(folder,job)
directory = fullfile(folder,"job"+string(job));
end

function plotJobs(folder,jobs)
for j=jobs(:).'
    sub = jobFolder(folder,j);
    if isfile(fullfile(sub,'summary.csv')), generateAllFigures(sub); end
end
end

function saveProgress(folder,manifest,status)
manifest.status = status;
fid = fopen(fullfile(folder,'manifest.json'),'w','n','UTF-8');
assert(fid>=0);
close = onCleanup(@()fclose(fid));
fprintf(fid,'%s\n',jsonencode(manifest,'PrettyPrint',true));
end

function value = gitRead(root,args)
[status,out] = system(sprintf('git -C "%s" %s',root,args));
assert(status==0,'Cannot read local Git metadata.');
value = strtrim(string(out));
end

function snapshot(root,folder,verify)
saved = fullfile(folder,'source');
if ~verify, mkdir(saved); end
for sub=["src","config","fast","runFastStudy.m","runMac.m","runPhase1.m","startPhase1.m"]
    local = fullfile(root,sub);
    backup = fullfile(saved,sub);
    if ~verify
        copyfile(local,backup);
    elseif isfolder(local)
        files = dir(fullfile(local,'**','*.m'));
        other = dir(fullfile(backup,'**','*.m'));
        assert(numel(files)==numel(other),'Source list changed.');
        for k=1:numel(files)
            file = fullfile(files(k).folder,files(k).name);
            % Use a path relative to the catalog returned by dir, including
            % on filesystems with different Unicode normalization of the root.
            relative = extractAfter(string(file),filesep+sub+filesep);
            assert(strcmp(fileread(file),fileread(fullfile(backup,relative))), ...
                'Source changed: %s',file);
        end
    else
        assert(strcmp(fileread(local),fileread(backup)),'Runner changed.');
    end
end
end

function configs = reducedCounts(configs)
for j=1:numel(configs)
    configs(j).nCalibration = 2;
    configs(j).nEvaluation = 2;
    configs(j).makeFigures = false;
    configs(j).saveExamples = false;
end
end

function [sample,counts] = benchmarkSample(plan)
% One source per road type, sensing mode and compute pattern. The additional
% controls are represented by a 40-slot, full-band, 4-RX example if available.
ix = find(plan.generations>0);
p = plan(ix,:);
road = repmat("other",height(p),1);
road(ismember(extractBefore(p.scene,2),["C","F","G"])) = "vehicle";
road(startsWith(p.scene,"B") & ismember(p.background,["full","reflection"])) = "rail";
pattern = repmat("control",height(p),1);
pattern(p.job==1 & p.dmrs==2) = "main2";
pattern(p.job==1 & p.dmrs==4) = "main4";
pattern(p.job==1 & p.dmrs==3) = "mainAndSpacing";
[group,counts] = findgroups(table(road,p.mono,pattern,'VariableNames',{'road','mono','pattern'}));
counts.bundles = accumarray(group,1);
sample = zeros(height(counts),1);
for i=1:height(counts)
    choices = find(group==i);
    cost = abs(p.dmrs(choices)-3)+abs(p.rb(choices)-40)+abs(p.rx(choices)-4) ...
        +10*abs(p.spacing(choices)-1)+5*(p.background(choices)~="full");
    [~,k] = min(cost);
    sample(i) = ix(choices(k));
end
counts.bundle = sample;
counts.scene = plan.scene(sample);
counts.link = plan.link(sample);
counts.job = plan.job(sample);
assert(sum(counts.bundles)==numel(ix));
end
