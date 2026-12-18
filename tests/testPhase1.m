function tests = testPhase1
tests = functiontests(localfunctions);
end

function setupOnce(t)
root = fileparts(fileparts(mfilename('fullpath')));
t.TestData.oldPath = path;
addpath(root,genpath(fullfile(root,'src')),genpath(fullfile(root,'config')), ...
    fullfile(root,'fast'),fullfile(root,'vendor','uwicore'));
end

function teardownOnce(t)
path(t.TestData.oldPath);
end

function testPlanAndMethods(t)
p = runPhase1("plan");
verifyEqual(t,p.noiseMode,[repmat("thermal",15,1);repmat("reference",5,1)]);
verifyEqual(t,p.speed,[repmat([40;60;80],5,1);repmat(40,5,1)]);
verifyEqual(t,nnz(p.calibrationSource==p.condition),10);
verifyTrue(t,all(p.mono & p.scene=="A1" & p.link=="AA" & p.methods==2));
verifyEqual(t,sum(p.generations),50040);
verifyEqual(t,numel(unique(p.bundle)),12);
verifyEqual(t,unique(p.rb),[20;30;40]);
verifyEqual(t,unique(p.spacing),[1;2;4]);
sparseRows = p.spacing>1;
verifyTrue(t,all(p.generations(sparseRows)==0 & p.windows(sparseRows)=="40"));
verifyEqual(t,p.speed(p.bundle),p.speed);
verifyEqual(t,p.noiseMode(p.bundle),p.noiseMode);
verifyTrue(t,all(p.rb==40 | p.spacing==1));
[p,c] = phase1Plan("run");
verifyEqual(t,sum(p.generations),432000);
verifyEqual(t,sensingMethods(true,c(1)),["mono","monoData"]);
verifyEqual(t,sensingMethods(false,c(1)),"jointProjection");
verifyEqual(t,sensingMethods(true,common()),"monoData");
verifyError(t,@()studySettings(struct('nCalibration',98)),'ISAC:CalibrationSize');
end

function testNoise(t)
c = common();
verifyEqual(t,10*log10(noisePower(c,NaN))+30,-95.39,'AbsTol',0.01);
a = noisePower(c,NaN);
c.rb = 20;
verifyEqual(t,noisePower(c,NaN),a/2,'RelTol',1e-12);
c.noiseMode = "reference";
c.referenceW = 1;
verifyEqual(t,10*log10(noisePower(c,10))+30,-59.91,'AbsTol',0.01);
end

function testCalibration(t)
c = common();
for n=[99 100 1000]
    w = table;
    w.maxScore = (1:n).';
    w.rep = w.maxScore;
    w.phase = repmat("calibration",n,1);
    w.present = false(n,1);
    w.slots = 8*ones(n,1);
    w.method = repmat("monoData",n,1);
    w.condition = repmat("C000001",n,1);
    w.calibrationID = w.condition+"-monoData-8";
    a = calibrate(w,c);
    verifyEqual(t,a.windowThreshold,ceil((n+1)*0.99));
    verifyEqual(t,a.driveThreshold,a.windowThreshold);
end
end

function testWeightedOffGrid(t)
c = common();
c.rx = 1;
c.lengthGrid = 0;
c.dopplerGrid = 375:25:475;
time = (0:99)'*0.0005;
x = repmat([1+1i;3-3i;3+1i;1-3i]/sqrt(10),25,1);
y = x.*exp(2i*pi*435*time);
h = y./x;
f = zeros(size(time));
w = abs(x).^2;
a = scorePedestrian(h,ones(size(h)),f,time,"monoData",c,w);
[peak,best] = max(a.candidates(:,4));
verifyEqual(t,a.candidates(best,2),435);
verifyEqual(t,peak,sum(w),'RelTol',1e-11);
verifyGreaterThan(t,peak,max(a.score(:)));
c.refineHz = 0;
b = scorePedestrian(h,ones(size(h)),f,time,"monoData",c,w);
explicit = abs((x.*exp(2i*pi*time*c.dopplerGrid))'*y).^2/sum(w);
verifyEqual(t,b.score(:),explicit,'AbsTol',1e-10);
verifyEqual(t,b.maxScore,max(b.score(:)));
end

function testSeparateOutcomes(t)
[p,c] = phase1Plan("quick");
c = c(1);
s = buildScenario(table2struct(p(1,:)),c);
z = scatteringDraw(s,c,1);
truth = pathTruth(s,0,c,z,true,false);
r = truth.centre;
o.t = [0;0.0005];
o.f = zeros(2,1);
o.d = ones(2,c.rx);
o.parts = zeros(2,c.rx,4);
o.weight = ones(2,1);
o.pilotCount = 2;
result.candidates = [r.relative(2) r.hz(2)+80 r.u(2) 9; ...
    r.relative(2) r.hz(2) r.u(2) 4; 0 0 0 12];
result.maxScore = 12;
result.nonObservable = 0;
a = measureWindow(o,result,truth,"mono",c,true);
verifyEqual(t,a.positionScore,9);
verifyEqual(t,a.positionErrorHz,80,'AbsTol',1e-10);
verifyEqual(t,a.pScore,4);
verifyEqual(t,a.maxScore,12);
end

function testRealGridAndBundle(t)
% Toolbox integration smoke test. Artificial Pfa for just two calibration draws.
[p,configs] = phase1Plan("quick");
c = configs(1);
c.speeds = [40 80];
c.nCalibration = 2;
c.nEvaluation = 2;
c.pfa = 0.4;
c.windows = 8;
conditions = table2struct(experimentPlan(c));
q = conditions(1);
s = buildScenario(q,c);
r = linkResources(q,c);
tx = generateTx(r,0,c,100);
parts = complex(zeros(numel(tx.wave),c.rx,4));
parts(:,:,2) = repmat(tx.wave,1,c.rx);
[~,raw] = receiveGrid(tx,parts(:,:,2),parts,r,s,c);
a = sensingWindow(raw,"mono");
b = sensingWindow(raw,"monoData");
verifyEqual(t,numel(a.t),numel(r.pilot));
verifyEqual(t,numel(b.t),numel(a.t)+tx.dataRE);
verifyEqual(t,b.h,ones(size(b.h)),'AbsTol',1e-10);
verifyTrue(t,issorted(b.t));
verifyGreaterThan(t,max(b.weight)-min(b.weight),1);
% A bistatic receiver never sees the transmitter's payload reference.
s.q.mono = false;
s.q.link = "BA";
tx = rmfield(tx,'payload');
[~,bi] = receiveGrid(tx,parts(:,:,2),parts,r,s,c);
verifyEqual(t,numel(bi.t),numel(r.pilot));
folder = string(tempname);
mkdir(folder);
cleanup = onCleanup(@()rmdir(folder,'s'));
timing = runFastBundle(q,c,folder,false);
verifyEqual(t,timing.generated,32);
data = load(fullfile(folder,'completed.mat'),'summary');
v = data.summary;
verifyEqual(t,sort(v.method),["mono";"monoData"]);
verifyTrue(t,all(v.nYes==2 & v.nNo==2 & v.pdDoppler<=v.pdPosition & v.pdPosition<=v.pdPresence));
verifyEqual(t,v.payloadRE(v.method=="mono"),0);
verifyEqual(t,v.payloadRE(v.method=="monoData"),8*tx.dataRE);
verifyFalse(t,isfile(fullfile(folder,'communication.csv')));
verifyEqual(t,height(readtable(fullfile(folder,'thresholds.csv'))),2);
verifyEqual(t,height(readtable(fullfile(folder,'paired.csv'))),1);
second = fullfile(folder,"speed80");
mkdir(second);
timing = runFastBundle(conditions(2),c,second,false,folder);
verifyEqual(t,timing.generated,16);
shared = load(fullfile(second,'completed.mat'));
verifyEqual(t,shared.summary.speed,[80;80]);
verifyEqual(t,shared.thresholds.source,repmat(q.condition,2,1));
verifyEqual(t,shared.summary.pfa,v.pfa);
verifyEqual(t,p.noiseMode(1),"thermal");
end
