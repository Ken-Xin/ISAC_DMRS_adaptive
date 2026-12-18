function t = b2Threshold(source,c,plan)
% Freeze the exact same speed/window/receiver threshold on new trials.
ref = load(fullfile(source,'completed.mat'),'thresholds','condition');
original = load(fullfile(source,'scenario.mat'),'c');
assert(original.c.nEvaluation==20 && original.c.nCalibration==99 && ...
    c.nEvaluation==80 && c.seed==original.c.seed && ismember(c.windows,original.c.windows));
expected = c;
expected.referenceW = expected.txW;
ignore = {'speeds','windows','nEvaluation'};
assert(isequaln(rmfield(original.c,ignore),rmfield(expected,ignore)));
for key = ["speed","scene","layout","link","mono","background","dmrs","rb","rx","spacing","methods"]
    assert(isequaln(ref.condition.(key),plan.(key)),'Different setting: %s',key);
end
t = ref.thresholds(ref.thresholds.slots==c.windows & ref.thresholds.method=="monoClutter",:);
assert(height(t)==1 && t.nCalibration==99 && t.windowRank==99);
t.source(:) = ref.condition.condition;
end

