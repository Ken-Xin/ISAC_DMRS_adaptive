function [plan,configs] = fastPlan(options)
% ISAC-R-13: paired guardrail pilot, all requested windows share the same transmission.
if isfield(options,'railPilot')
    assert(isscalar(options) && isscalar(fieldnames(options)));
    compareRail = isequal(options.railPilot,"suppression");
    windows = [8 100];
    nEval = 20;
    if isstruct(options.railPilot)
        sweep = options.railPilot;
        scenes = "B2";
        speeds = sweep.speeds;
        windows = sweep.durationMs*2; % 0.5 ms slots
        nEval = sweep.nEvaluation;
        assert(isequal(speeds,unique(speeds)) && all(ismember(speeds,[40 60 80 100])));
        assert(isequal(windows,unique(windows)) && all(ismember(windows,[8 16 24 32 40 60 80 100])));
    elseif compareRail
        scenes = "B2";
        speeds = 40;
    elseif isequal(options.railPilot,true)
        scenes = ["B2","B3"];
        speeds = 40;
    else
        speeds = options.railPilot;
        assert(isequal(speeds,[60 80]) || isequal(speeds,[40 60 80]));
        scenes = "B2";
    end
    configs = studySettings(struct('scenes',scenes,'layouts',"front", ...
        'links',"AA",'speeds',speeds,'background',"full",'noiseMode',"thermal", ...
        'monoReference',"dmrs",'dmrs',3,'rb',40,'spacing',1,'rx',4, ...
        'windows',windows,'nCalibration',99,'nEvaluation',nEval,'seed',70013, ...
        'makeFigures',false,'saveExamples',false));
    if compareRail, configs.compareRail = true; end
    if isstruct(options.railPilot), configs.speedClutter = true; end
    plan = experimentPlan(configs);
    expectedScenes = repelem(scenes,numel(speeds));
    assert(isequal(plan.scene,expectedScenes(:)) && ...
        isequal(plan.speed,repmat(speeds(:),numel(scenes),1)) && all(plan.methods==1+compareRail));
    plan.snrDB(:) = NaN;
    plan.noiseMode = repmat(configs.noiseMode,height(plan),1);
    plan.job = ones(height(plan),1);
    plan.bundle = (1:height(plan)).';
    plan.example = false(height(plan),1);
    plan.nTx = repmat(max(configs.windows),height(plan),1);
    plan.generations = plan.nTx*(configs.nCalibration+configs.nEvaluation);
    if isstruct(options.railPilot) && isfield(sweep,'baseline')
        assert(height(plan)==1 && isscalar(windows) && nEval==80);
        configs.frozenB2 = b2Threshold(sweep.baseline,configs,plan);
        configs.seed = configs.seed + 20*1e5;
        plan.generations = plan.nTx*configs.nEvaluation;
    end
    return
end
% One row per reception. The two sparse schedules reuse the dense DM-RS 3 data.
if isfield(options,'phase1')
    assert(isscalar(options) && isscalar(fieldnames(options)));
    [plan,configs] = phase1Plan(options.phase1);
    return
end
% The full A-G schedule is a reproducibility control for M01-M45.
allowed = ["nCalibration","nEvaluation","seed","makeFigures","saveExamples", ...
    "scenes","links","speeds","layouts","snrDB","railN","railDB"];
assert(isscalar(options) && isstruct(options) && ...
    all(ismember(string(fieldnames(options)),allowed)), ...
    'ISAC:FastOptions','Only study filters, trial counts, seed, output and rail settings may be overridden.');
options.noiseMode = "reference";
options.monoReference = "dmrs";
options.compareSuppression = true;
options.refineHz = 0;
options.rankCorrection = false;
if ~isfield(options,'nCalibration'), options.nCalibration = 100; end
base = studySettings(options);
assert(base.rx==4 && base.vehiclePoints==5,'Expected four receivers and five vehicle points.');
main = base;
main.dmrs = [2 3 4];
main.windows = [1 8 40 100];
configs = repmat(base,1,6);
configs(1) = main;
configs(2).rb = 20;
configs(3).rb = 30;
configs(4).spacing = 2;
configs(5).spacing = 4;
configs(6).background = ["none","reflection","full","shadow"];
blocks = cell(size(configs));
for job = 1:numel(configs)
    a = experimentPlan(configs(job));
    if job==6
        % At DM-RS 3, job 1 already has full background for 40 slots.
        % A/E have no scatterers. For B/D reflection alone equals full.
        group = extractBefore(a.scene,2);
        keep = (ismember(group,["B","D"]) & a.background=="none") | ...
            (ismember(group,["C","F","G"]) & a.background~="full");
        a = a(keep,:);
        if isempty(a), continue, end
    end
    a.job = repmat(job,height(a),1);
    blocks{job} = a;
end
plan = vertcat(blocks{~cellfun(@isempty,blocks)});
plan.bundle = (1:height(plan)).';
source = find(plan.job==1 & plan.dmrs==3);
for job = [4 5]
    target = find(plan.job==job);
    keys = {'scene','layout','speed','link','background','snrDB','dmrs','rb','rx','methods'};
    assert(isequal(plan(source,keys),plan(target,keys)), ...
        'The dense source and the sparse schedules are not aligned.');
    plan.bundle(target) = source;
end
plan.example = false(height(plan),1);
if base.saveExamples
    % One deterministic example per available road family and sensing mode.
    [~,first] = unique(extractBefore(plan.scene(source),2)+string(plan.mono(source)),'stable');
    plan.example(source(first)) = true;
end
plan.nTx = zeros(height(plan),1);
for job = unique(plan.job).'
    c = configs(job);
    plan.nTx(plan.job==job) = ceil(max(c.windows)/c.spacing);
end
plan.generations = plan.nTx.*(base.nCalibration+base.nEvaluation) ...
    .*(plan.bundle==(1:height(plan)).');
end
