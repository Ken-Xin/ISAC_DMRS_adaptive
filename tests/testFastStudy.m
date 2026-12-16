function tests = testFastStudy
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

function testPlan(t)
p = runFastStudy("plan");
verifyEqual(t,accumarray(p.job,1).',[1260 420 420 420 420 600]);
verifyEqual(t,numel(unique(p.bundle)),2700);
verifyEqual(t,unique(p.rx),4);
verifyEqual(t,sum(p.generations),36720000);
verifyEqual(t,nnz(p.example),14);
paired = ismember(p.job,[4 5]);
verifyTrue(t,all(p.dmrs(p.bundle(paired))==3));
verifyTrue(t,all(p.spacing(p.bundle(paired))==1));
verifyTrue(t,all(p.windows(paired)=="40"));
verifyFalse(t,any(p.example(paired)));
verifyError(t,@()runFastStudy("plan",struct('timeline',true)),'ISAC:FastOptions');
end

function testMacSchedule(t)
first = runMac(1,"plan");
second = runMac(2,"plan");
verifyEqual(t,[sum(first.conditions) sum(second.conditions)],[126 135]);
verifyEqual(t,[sum(first.waveforms) sum(second.waveforms)],[1308000 1400000]);
verifyEqual(t,numel(unique([first.id;second.id])),31);
first = runMac(1,"plan",1:4);
second = runMac(2,"plan",1:4);
verifyEqual(t,[sum(first.conditions) sum(second.conditions)],[203 207]);
allRows = [first;second];
verifyEqual(t,sort(allRows.id),compose("M%02d",(1:45).'));
verifyEqual(t,accumarray(allRows.stage,allRows.conditions),[201;60;60;89]);
verifyEqual(t,sum(allRows.waveforms),4260000);
end

function testFixedHardware(t)
options = struct('links',"AA",'layouts',"front", ...
    'speeds',40,'scenes',["A1","B2","C4","D1","G4"]);
[p,settings] = fastPlan(options);
verifyEqual(t,unique(p.job).',1:6);
verifyTrue(t,all(p.rx==4) && all([settings(p.job).vehiclePoints]==5));
verifyEqual(t,height(p),7*5+1+3+1+3);
verifyEqual(t,sum(p.generations),76000*5+8000*8);
for scene=options.scenes
    a = p(p.scene==scene & p.job~=6,:);
    verifyEqual(t,sort(a.dmrs).',[2 3 3 3 3 3 4]);
    verifyEqual(t,unique(a.rb).',[20 30 40]);
    verifyEqual(t,unique(a.spacing).',[1 2 4]);
    verifyTrue(t,all(a.windows(a.job==1)=="1,8,40,100"));
    verifyTrue(t,all(p.bundle(a.bundle)==a.bundle));
end
options.scenes = "A1";
a = runFastStudy("plan",options);
verifyEqual(t,height(a),7);
verifyEqual(t,numel(unique(a.bundle)),5);
end

function testTapBank(t)
% No 5G Toolbox needed for this check. Drive a guarded synthetic slot
% through the original and compiled paths with identical scatter and noise.
tx.fs = 30.72e6;
tx.lengths = [1112 repmat(1096,1,13)];
tx.slot = 39;
tx.time = tx.slot*0.0005;
n = sum(tx.lengths);
tx.wave = exp(1i*(1:n)'.^2/173);
tx.wave(end-1023:end) = 0;
ids = ["A1","B2","B3","B1","C3","C4","D1","E1","F2","G1"];
links = ["AB","AB","BB","BA","AB","AA","AB","BA","AB","BA"];
for k=1:numel(ids)
    c = common();
    c.scenes = ids(k);
    c.links = links(k);
    if ids(k)=="B3", c.railN = 8192; c.rx = 1; end
    if ids(k)=="B1", c.background = "none"; end
    if ids(k)=="C4", c.vehiclePoints = 1; c.matchVehiclePower = true; end
    if ids(k)=="D1", c.rx = 2; end
    p = experimentPlan(c);
    s = buildScenario(table2struct(p(1,:)),c);
    c.referenceW = c.txW;
    draws = {scatteringDraw(s,c,13),scatteringDraw(s,c,113)};
    bank = prepareTapBank(s,c,tx,tx.slot,draws);
    for j=1:numel(draws)
        seed = 800+j;
        [both,variance] = applyTapBank(tx,s,c,bank,1,j,true,seed);
        for present=[true false]
            [y,parts,nv] = applyChannel(tx,s,c,draws{j},present,seed);
            if ~present
                both(:,:,2) = 0;
                verifyEqual(t,applyTapBank(tx,s,c,bank,1,j,false,seed),both,'AbsTol',1e-17);
            end
            verifyEqual(t,variance,nv);
            for part=1:4
                ref = parts(:,:,part);
                diff = both(:,:,part)-ref;
                verifyLessThanOrEqual(t,norm(diff(:)),1e-10*max(norm(ref(:)),1e-20));
            end
            verifyEqual(t,sum(both,3),y,'AbsTol',1e-16);
        end
    end
end
end

function testSparseAndPairEndToEnd(t)
% Short real UWICORE/5G Toolbox comparison. No results in the study tree.
opts = struct('scenes',"A1",'layouts',"front",'speeds',30,'links',"AB", ...
    'nCalibration',2,'nEvaluation',2,'saveExamples',false,'makeFigures',false);
[p,settings] = fastPlan(opts);
rows = p(p.bundle==find(p.job==1 & p.dmrs==3),:);
configs = settings(rows.job);
for j=1:3, configs(j).windows = 8; end
configs(1).dmrs = 3;
root = string(tempname);
mkdir(root);
cleanup = onCleanup(@()rmdir(root,'s'));
folders = fullfile(root,"fast"+(1:3));
for j=1:3
    mkdir(folders(j));
    q = table2struct(experimentPlan(configs(j)));
    conditions(j) = q; %#ok<AGROW>
end
timing = runFastBundle(conditions,configs,folders,[true false false]);
verifyEqual(t,timing.generated,32);
for j=1:3
    ref = fullfile(root,"reference"+j);
    mkdir(ref);
    expected = runCondition(conditions(j),configs(j),ref);
    actual = load(fullfile(folders(j),'completed.mat'));
    verifyEqual(t,actual.summary.nTB,repmat(16/configs(j).spacing,4,1));
    for metric=["pd","pfa","nFailed","goodputMbps","bler","nMatched","nAlarm"]
        verifyEqual(t,actual.summary.(metric),expected.(metric), ...
            sprintf('spacing=%d, summary.%s',configs(j).spacing,metric));
    end
    for name=["windows","communication","evaluation","thresholds"]
        left = readtable(fullfile(folders(j),name+".csv"),'TextType','string');
        right = readtable(fullfile(ref,name+".csv"),'TextType','string');
        label = sprintf('spacing=%d, %s.csv',configs(j).spacing,name);
        assertEqual(t,left.Properties.VariableNames,right.Properties.VariableNames,label);
        if name=="communication"
            assertEqual(t,left.waveform,right.waveform,[label ' waveform IDs and order']);
        elseif name=="windows" || name=="evaluation"
            assertEqual(t,left.windowID,right.windowID,[label ' window IDs and order']);
        end
        for field=string(left.Properties.VariableNames)
            context = sprintf('%s, column=%s',label,field);
            if isnumeric(left.(field))
                verifyEqual(t,left.(field),right.(field),'RelTol',1e-8,'AbsTol',1e-18,context);
            else
                verifyEqual(t,left.(field),right.(field),context);
            end
        end
    end
    if j==1
        peaks = readtable(fullfile(folders(j),'candidates.csv'),'TextType','string');
        verifyTrue(t,all(contains(peaks.windowID,"-000001-")));
        verifyTrue(t,isfile(fullfile(folders(j),'examples','present-000001','window-8.mat')));
        verifyFalse(t,isfolder(fullfile(folders(j),'examples','absent-000002')));
    else
        verifyFalse(t,isfile(fullfile(folders(j),'candidates.csv')));
        verifyFalse(t,isfolder(fullfile(folders(j),'examples')));
    end
end
end
