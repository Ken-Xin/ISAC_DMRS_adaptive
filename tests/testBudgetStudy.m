function tests = testBudgetStudy
tests = functiontests(localfunctions);
end

function setupOnce(testCase)
base = fileparts(fileparts(mfilename('fullpath')));
original = path;
testCase.addTeardown(@()path(original));
addpath(fullfile(base,'config'),genpath(fullfile(base,'src')),fullfile(base,'vendor','uwicore'));
end

function testGeometryAndNoise(testCase)
c = common(40,2);
a = buildScenario(60,true,c);
b = buildScenario(60,false,c);
g = roadState(b,0);
verifyEqual(testCase,g.rx-g.tx,[40 0 0]);
verifySize(testCase,g.elements,[4 3]);
z = scatteringDraw(a,c,101);
verifySize(testCase,z.rail,[4096 3]);
verifyEqual(testCase,z.rail(:,1),32+((1:4096)'-.5)/128);
verifyEqual(testCase,noisePower(c),2*noisePower(common(20,3)),'RelTol',1e-12);
paths = tracePaths(g,g.elements(1,:),b,c,z,false);
verifyGreaterThan(testCase,abs(paths.gain(1)),0);
verifyEqual(testCase,paths.gain(2),0);
end

function testWaveformAndReference(testCase)
% One slot per configuration. Production code checks the first slot of every file.
for pair = [40 2;40 3;40 4;20 3].'
    c = common(pair(1),pair(2));
    r = linkResources(c);
    tx = generateTx(r,16,c,1001);
    for mono = [true false]
        s = buildScenario(60,mono,c);
        z = scatteringDraw(s,c,101);
        bank = prepareTapBank(s,c,tx,16,{z});
        [ref,parts] = applyChannel(tx,s,c,z,true,102);
        fast = applyTapBank(tx,s,c,bank,1,1,true,102);
        verifyLessThan(testCase,norm(ref-sum(fast,3),'fro')/norm(ref,'fro'),1e-8);
        [grid,rx] = receiveGrid(tx,ref,parts,r,s,c);
        verifySize(testCase,rx.h,[numel(r.pilot)+mono*numel(tx.payload) c.rx]);
        if ~mono
            row = decodeLink(grid,r,tx);
            verifyClass(testCase,row.tbFail,'logical');
        end
    end
end
end
