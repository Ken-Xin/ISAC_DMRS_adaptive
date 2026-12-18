function tests = testB2Suppression
tests = functiontests(localfunctions);
end

function setupOnce(t)
root = fileparts(fileparts(mfilename('fullpath')));
t.TestData.oldPath = path;
addpath(root,genpath(fullfile(root,'src')),genpath(fullfile(root,'config')),fullfile(root,'fast'));
end

function teardownOnce(t)
path(t.TestData.oldPath);
end

function testPairedPlan(t)
[p,c] = fastPlan(struct('railPilot',"suppression"));
verifyEqual(t,p.scene,"B2");
verifyEqual(t,p.speed,40);
verifyEqual(t,p.generations,11900);
verifyEqual(t,c.windows,[8 100]);
verifyEqual(t,sensingMethods(true,c),["mono","monoClutter"]);
original = fastPlan(struct('railPilot',true));
verifyEqual(t,original.methods,[1;1]);
end

function testStationaryFit(t)
% Two tones with different pilot counts and per-antenna complex gains.
c = common();
b.t = [0;0;0.001;0.002;0.003;0.003;0.005];
b.f = 1e6*[-6;6;-6;6;-6;6;-6];
b.pilotCount = numel(b.t);
b.weight = ones(size(b.t));
b.d = ones(numel(b.t),c.rx);
phase = exp(2i*pi*2*(40/3.6)*(c.fc+b.f).*b.t/c.light);
b.h = phase.*((b.f/1e6)*(1:c.rx)+1i*b.t*(4:-1:1));
b.parts = zeros(numel(b.t),c.rx,4);
o = sensingWindow(b,"monoClutter",40,c);
verifyEqual(t,full(o.d'*o.d),eye(4),'AbsTol',1e-12);
residual = projectDirect(o.h,o.d,[],"monoClutter");
verifyLessThan(t,norm(residual,'fro')/norm(o.h,'fro'),1e-12);
verifyEqual(t,projectDirect(o.h,b.d,[],"mono"),o.h);
end

function testDurationSweep(t)
opts.railPilot = struct('speeds',[40 60 80 100],'durationMs',[4 8 12 16 20 30 40 50],'nEvaluation',20);
[p,c] = fastPlan(opts);
verifyEqual(t,p.speed,[40;60;80;100]);
verifyEqual(t,c.windows,[8 16 24 32 40 60 80 100]);
verifyEqual(t,sensingMethods(true,c),"monoClutter");
verifyEqual(t,sum(p.generations),47600);
for i=1:4
    s = buildScenario(table2struct(p(i,:)),c);
    schedule = scheduleResources(s,c);
    verifyEqual(t,schedule.active,0:99);
end
end

function testSpeedCompensation(t)
c = common();
b.t = (0:99)'*c.slot;
b.f = zeros(size(b.t));
b.d = ones(size(b.t));
b.pilotCount = numel(b.t);
b.weight = ones(size(b.t));
b.parts = zeros(b.pilotCount,1,4);
for speed=[40 60 80 100]
    fd = 2*(speed/3.6)*c.fc/c.light;
    b.h = exp(2i*pi*fd*b.t);
    o = sensingWindow(b,"monoClutter",speed,c);
    verifyLessThan(t,norm(projectDirect(b.h,o.d,[],"monoClutter")),1e-10);
    walk = b.h.*exp(-2i*pi*(2*1.5/c.lambda)*b.t);
    verifyGreaterThan(t,norm(projectDirect(walk,o.d,[],"monoClutter"))/norm(walk),.95);
end
end

function testFrozenScreen(t)
% Simulate the metadata of a finished screen. No waveform generation required.
sweep = struct('speeds',[40 60 80 100],'durationMs',[4 8 12 16 20 30 40 50],'nEvaluation',20);
[p,c] = fastPlan(struct('railPilot',sweep));
c.referenceW = c.txW;
condition = table2struct(p(3,:));
thresholds = table([24;32],repmat("monoClutter",2,1),[99;99],[99;99],["local";"local"],[1;2], ...
    'VariableNames',{'slots','method','nCalibration','windowRank','source','windowThreshold'});
folder = string(tempname);
mkdir(folder);
clean = onCleanup(@()rmdir(folder,'s'));
save(fullfile(folder,'scenario.mat'),'c');
save(fullfile(folder,'completed.mat'),'condition','thresholds');
more = struct('speeds',80,'durationMs',16,'nEvaluation',80,'baseline',folder);
[p2,c2] = fastPlan(struct('railPilot',more));
verifyEqual(t,p2.generations,2560);
verifyEqual(t,c2.frozenB2.windowThreshold,2);
verifyEqual(t,c2.frozenB2.source,"C000003");
verifyEqual(t,c2.seed,2070013);
end

