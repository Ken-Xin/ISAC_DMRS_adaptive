function [plan,configs] = fastPlan(options)
% One row per reception. The two sparse schedules reuse the dense DM-RS 3 data.
allowed = ["nCalibration","nEvaluation","seed","makeFigures","saveExamples", ...
    "scenes","links","speeds","layouts","snrDB","railN","railDB"];
assert(isscalar(options) && isstruct(options) && ...
    all(ismember(string(fieldnames(options)),allowed)), ...
    'ISAC:FastOptions','Only study filters, trial counts, seed, output and rail settings may be overridden.');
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
