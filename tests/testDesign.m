function tests = testDesign
% ISAC-R-13. Run manually later with runtests("tests/testDesign.m").
tests = functiontests(localfunctions);
end

function setupOnce(testCase)
root = fileparts(fileparts(mfilename('fullpath')));
testCase.TestData.oldPath = path;
addpath(root,fullfile(root,'tests','reference'),genpath(fullfile(root,'config')),genpath(fullfile(root,'src')));
end

function teardownOnce(testCase)
path(testCase.TestData.oldPath);
end

function testDecodeLinkRecord(t)
tx = struct('slot',0,'time',0,'seed',1,'tbs',80,'dataRE',100,'coded',200);
for count = [12 24]
    r.pilot = (1:count).';
    row = decodeLink(zeros(12,14,4),r,tx);
    verifyEqual(t,row.pilotRE,count);
    verifyTrue(t,row.tbFail);
    verifyEqual(t,row.delivered,0);
end
end

function testCounts(t)
p = runExperiment("plan");
verifyEqual(t,height(p),420);
verifyEqual(t,nnz(p.mono),186);
verifyEqual(t,sum(p.methods),1122);
verifyEqual(t,numel(unique(split(join(p.labels,","),","))),26);
expected = [84 88 100 92 16 8 32];
for k=1:7
    verifyEqual(t,nnz(startsWith(p.scene,char(64+k))),expected(k));
end
end

function testA1(t)
c = common();
layouts = ["front","between","front"];
links = ["AB","AB","BB"];
expected = [33.646 314.85;2.135 6.36;34.540 303.88];
for j=1:3
    s = scene("A1",layouts(j),links(j),c);
    z = scatteringDraw(s,c,1);
    truth = pathTruth(s,0,c,z,true,true);
    verifyEqual(t,truth.centre.relative(2),expected(j,1),'AbsTol',0.001);
    verifyEqual(t,abs(truth.centre.hz(2)),expected(j,2),'AbsTol',0.02);
    g = truth.state;
    verifyEqual(t,diff(g.elements(:,2)),repmat(c.lambda/2,3,1),'AbsTol',1e-12);
end
end

function testVehicleAndWall(t)
c = common();
s = scene("C3","between","AB",c);
g = roadState(s,0);
[x,power,mask] = vehicleScatter(g.bodies,g.tx,g.rx,c);
verifyEqual(t,find(mask),4);
verifyEqual(t,x(4,:),[60 -1.95 1.5],'AbsTol',1e-11);
verifyEqual(t,10*log10(power(4)),17.30,'AbsTol',0.03);
[point,~,inside] = wallReflection(g.tx,g.rx,c);
verifyTrue(t,inside);
verifyEqual(t,point,[60 9 1.6],'AbsTol',1e-12);
[~,~,inside] = wallReflection(g.tx,g.tx,c);
verifyFalse(t,inside);
end

function testOcclusion(t)
c = common();
s = scene("G1","front","AB",c);
mask = [false true;true true;false false];
for k=1:3
    g = roadState(s,(k-1)*1.5);
    verifyEqual(t,[blocked(g.tx,g.p,g.bodies,0) blocked(g.rx,g.p,g.bodies,0)],mask(k,:));
end
s = scene("C4","front","AB",c);
g = roadState(s,0);
verifyTrue(t,blocked(g.rx,g.p,g.bodies,0));
end

function testRail(t)
c = common();
s = scene("B2","front","AB",c);
coarse = scatteringDraw(s,c,7);
c.railN = 8192;
fine = scatteringDraw(s,c,7);
verifyEqual(t,coarse.rail(1,1),32.00390625);
verifyEqual(t,coarse.eta,fine.eta);
verifyEqual(t,coarse.railGain,fine.railGain(1:2:end)+fine.railGain(2:2:end),'AbsTol',1e-11);
end

function testProjection(t)
c = common();
c.rx = 2;
c.lengthGrid = [0 30];
c.dopplerGrid = [-100 0 100];
c.directionGrid = [0 0.5];
f = [-3;0;3;-3;3]*1e6;
time = [0;0;0;1;1]*1e-3;
ti = [1;1;1;2;2];
d = exp(1i*f*[0 1e-9]);
h = reshape(complex(1:10,11:20),5,2);
for method=["none","delayLS","spatialNull","jointProjection"]
    z = projectDirect(h,d,ti,method);
    verifyEqual(t,projectDirect(z,d,ti,method),z,'AbsTol',1e-11);
    if method=="none"
        verifyEqual(t,z,h);
    else
        verifyLessThan(t,norm(projectDirect(d,d,ti,method),'fro'),1e-11);
    end
    a = scorePedestrian(h,d,f,time,method,c);
    for j=1:numel(a.score)
        [k,l,m] = ind2sub(size(a.score),j);
        template = exp(2i*pi*(-f*c.lengthGrid(k)/c.light+time*c.dopplerGrid(l) ...
            +[-0.5 0.5]*c.directionGrid(m)/2));
        out = projectDirect(template,d,ti,method);
        if norm(out,'fro')^2<=numel(out)*c.minEnergyRatio
            verifyEqual(t,a.score(j),-Inf);
        else
            direct = abs(out(:)'*z(:))^2/sum(abs(out(:)).^2);
            verifyEqual(t,a.score(j),direct,'RelTol',1e-7,'AbsTol',1e-7);
        end
    end
end
end

function s = scene(id,layout,link,c)
options = struct('scenes',id,'layouts',layout,'links',link);
plan = runExperiment("plan",options);
s = buildScenario(table2struct(plan(1,:)),c);
end
