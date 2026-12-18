function detail = replayB2Peaks(screen)
% ISAC-R-13. Replay the original P+ trials and audit the strongest peak.
% This does not change the detector or add any independent evaluations.
arguments
    screen (1,1) string
end
root = fileparts(mfilename('fullpath'));
oldPath = path;
clean = onCleanup(@()path(oldPath));
addpath(genpath(fullfile(root,'config')),genpath(fullfile(root,'src')),fullfile(root,'fast'));
addpath(fullfile(root,'vendor','uwicore'),'-begin');
plan = readtable(fullfile(screen,'plan.csv'),'TextType','string');
assert(isequal(plan.speed,[40;60;80;100]));
records = cell(1,160);
counter = 0;
for j=1:height(plan)
    folder = fullfile(screen,'job1',plan.condition(j));
    state = load(fullfile(folder,'scenario.mat'),'s','c');
    s = state.s;
    c = state.c;
    assert(c.speedClutter && c.nEvaluation==20 && c.seed==70013 && s.q.scene=="B2");
    ev = readtable(fullfile(folder,'evaluation.csv'),'TextType','string');
    r = linkResources(s.q,c);
    slots = 0:31;
    seeds = c.seed+(0:c.nEvaluation-1)*1e5;
    draws = arrayfun(@(v)scatteringDraw(s,c,v+99999),seeds,'UniformOutput',false);
    tx0 = generateTx(r,0,c,seeds(1));
    bank = prepareTapBank(s,c,tx0,slots,draws);
    for rep=1:c.nEvaluation
        buffer = cell(1,numel(slots));
        for slot=slots
            tx = generateTx(r,slot,c,seeds(rep)+slot);
            parts = applyTapBank(tx,s,c,bank,slot+1,rep,true,seeds(rep)+2e9+slot);
            [~,buffer{slot+1}] = receiveGrid(tx,sum(parts,3),parts,r,s,c);
        end
        for len=[24 32]
            prev = ev(ev.phase=="present" & ev.rep==rep & ev.slots==len,:);
            o = sensingWindow([buffer{1:len}],"monoClutter",s.q.speed,c);
            result = scorePedestrian(o.h,o.d,o.f,o.t,"monoClutter",c,o.weight);
            truth = pathTruth(s,(o.t(1)+o.t(end))/2,c,draws{rep},true,false);
            [~,peaks] = measureWindow(o,result,truth,"monoClutter",c,true);
            [score,k] = max(peaks(:,4));
            assert(height(prev)==1 && abs(score/prev.maxScore-1)<1e-7 && ...
                prev.scatterSeed==seeds(rep)+99999,'Replay differs from original draw.');
            a.speed = s.q.speed;
            a.durationMs = len/2;
            a.rep = rep;
            a.errorRoundTripM = peaks(k,1)-truth.centre.relative(2);
            a.errorU = peaks(k,3)-truth.centre.u(2);
            a.errorHz = peaks(k,2)-truth.centre.hz(2);
            a.peakHz = peaks(k,2);
            a.trueHz = truth.centre.hz(2);
            a.spatialMatch = abs(a.errorRoundTripM)<=c.matchM && abs(a.errorU)<=c.matchU;
            a.dopplerMatch = abs(a.errorHz)<=c.matchHz;
            a.railMatch = logical(peaks(k,6));
            a.above = score>prev.gamma;
            a.topHit = a.spatialMatch && a.dopplerMatch && ~a.railMatch && a.above;
            assert(a.topHit==logical(prev.hit && abs(prev.pScore/score-1)<1e-7));
            counter = counter+1;
            records{counter} = a;
        end
    end
    fprintf('Verified 12 and 16 ms peak scores at %d km/h.\n',s.q.speed);
end
detail = struct2table([records{:}]);
writetable(detail,fullfile(screen,'B2_peak_replay.csv'));
end
