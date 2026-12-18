function [plan,configs] = phase1Plan(mode)
% ISAC-R-13: A1 AA. Change one factor at a time at the 20 ms reference.
arguments
    mode (1,1) string {mustBeMember(mode,["quick","run"])}
end
options = struct('scenes',"A1",'links',"AA",'layouts',"front",'speeds',[40 60 80], ...
    'dmrs',3,'rb',40,'spacing',1,'windows',40,'monoReference',"both", ...
    'makeFigures',false,'saveExamples',false,'nCalibration',1000, ...
    'nEvaluation',100,'seed',90013);
if mode=="quick"
    options.nCalibration = 99;
    options.nEvaluation = 20;
    options.seed = 70013;
end
base = studySettings(options);
configs = repmat(base,1,10);
blocks = cell(size(configs));
for offset=[0 5]
    configs(offset+1).windows = [8 40 100];
    configs(offset+2).rb = 20;
    configs(offset+3).rb = 30;
    configs(offset+4).spacing = 2;
    configs(offset+5).spacing = 4;
    for j=1:5
        job = offset+j;
        if offset==5
            configs(job).noiseMode = "reference";
            configs(job).speeds = 40;
        end
        c = configs(job);
        p = experimentPlan(c);
        n = numel(c.speeds);
        assert(isequal(p.speed,c.speeds(:)) && all(p.mono & p.link=="AA" & p.methods==2));
        p.job = repmat(job,n,1);
        p.bundle = offset*numel(base.speeds)+(j-1)*n+(1:n).';
        p.example = false(n,1);
        p.nTx = repmat(ceil(max(c.windows)/c.spacing),n,1);
        p.noiseMode = repmat(c.noiseMode,n,1);
        % With no pedestrian, A1 AA contains only AWGN at every speed.
        p.calibrationSource = repmat(p.condition(1),n,1);
        p.nCalibration = repmat(c.nCalibration,n,1);
        p.nEvaluation = repmat(c.nEvaluation,n,1);
        p.generations = p.nTx.*(c.nEvaluation+c.nCalibration*(p.calibrationSource==p.condition));
        if j>=4
            % Reuse the 40 RB source, retaining absolute time and silent slots.
            p.bundle = blocks{offset+1}.bundle;
            p.generations(:) = 0;
        end
        if c.noiseMode=="thermal", p.snrDB(:) = NaN; end
        blocks{job} = p;
    end
end
plan = vertcat(blocks{:});
end
