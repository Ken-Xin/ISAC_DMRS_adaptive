function [row,peaks] = measureWindow(o,result,truth,method,c,present)
% §5.9. Threshold-independent association, one human per scenario.
r = truth.centre;
peaks = result.candidates;
row.maxScore = result.maxScore;
row.pilotRE = o.pilotCount;
row.payloadRE = numel(o.t)-o.pilotCount;
row.positionScore = -Inf;
row.positionErrorM = NaN;
row.positionErrorHz = NaN;
row.unobservable = result.nonObservable;
row.candidateCount = size(peaks,1);
row.pScore = -Inf;
row.confusionScore = -Inf;
row.ambiguousScore = -Inf;
row.errorM = NaN;
row.errorHz = NaN;
row.pathM = r.relative(2);
row.doppler = r.hz(2);
row.txBlocked = r.block(2,1);
row.rxBlocked = r.block(2,2);
row.backgroundVisible = any(r.gain(3:end)~=0);
row.pPower = abs(r.gain(2))^2;
row.backgroundMeanW = sum(abs(r.gain(3:end)).^2);
row.frontBackAmbiguity = true; % 1-D aperture
% Assign the best eligible peak only after scoring. A peak matching both P
% and a background path is marked ambiguous.
hasP = false(size(peaks,1),1);
if present, hasP = inside(peaks,r,2,c); end
hasOther = false(size(hasP));
active = find(r.kind==3 & r.gain~=0);
if ~isempty(active)
    % Each row of 'peaks' is tested once against the active background paths.
    for j=1:size(peaks,1)
        hasOther(j) = any(inside(peaks(j,:),r,active,c));
    end
end
% Position matching ignores Doppler. Select one peak by score alone, then
% assess its Doppler error. Do not choose a weaker peak using true velocity.
if present
    spatial = @(idx) abs(peaks(:,1)-r.relative(idx))<=c.matchM & ...
        (c.rx==1 | abs(peaks(:,3)-r.u(idx))<=c.matchU);
    eligible = spatial(2);
    for k=find(eligible).'
        if any(abs(peaks(k,1)-r.relative(active))<=c.matchM & ...
                (c.rx==1 | abs(peaks(k,3)-r.u(active))<=c.matchU))
            eligible(k) = false;
        end
    end
    ids = find(eligible);
    if ~isempty(ids)
        [row.positionScore,whichPeak] = max(peaks(ids,4));
        best = peaks(ids(whichPeak),:);
        row.positionErrorM = best(1)-r.relative(2);
        if ~c.delayOnly, row.positionErrorHz = best(2)-r.hz(2); end
    end
end
ambiguous = hasP & hasOther;
uniqueP = hasP & ~hasOther;
if any(uniqueP)
    indices = find(uniqueP);
    [row.pScore,j] = max(peaks(indices,4));
    chosen = peaks(indices(j),:);
    row.errorM = chosen(1)-r.relative(2);
    if ~c.delayOnly, row.errorHz = chosen(2)-r.hz(2); end
end
if any(ambiguous), row.ambiguousScore = max(peaks(ambiguous,4)); end
if any(hasOther & ~hasP), row.confusionScore = max(peaks(hasOther & ~hasP,4)); end
peaks = [peaks double(hasP) double(hasOther)];
% Apply the SAME projection to each diagnostic component. Ideal subtraction
% is an oracle control, never used by the four normal methods.
[~,~,ti] = unique(o.t);
post = zeros(size(o.parts),'like',o.parts);
for k=1:4
    post(:,:,k) = projectDirect(o.parts(:,:,k),o.d,ti,method);
end
if method=="ideal", post(:,:,1) = 0; end
row.directBefore = mean(abs(o.parts(:,:,1)).^2,'all');
row.directAfter = mean(abs(post(:,:,1)).^2,'all');
row.pBefore = mean(abs(o.parts(:,:,2)).^2,'all');
row.pAfter = mean(abs(post(:,:,2)).^2,'all');
if method=="monoClutter" || (isfield(c,'compareRail') && c.compareRail)
    row.railBefore = mean(abs(o.parts(:,:,3)).^2,'all');
    row.railAfter = mean(abs(post(:,:,3)).^2,'all');
end
row.signal = NaN;
row.interference = NaN;
if present
    m = (1:c.rx)-(c.rx+1)/2;
    nu = r.hz(2)*(~c.delayOnly);
    target = exp(2i*pi*(-o.f*r.relative(2)/c.light+(o.t-o.t(1))*nu+m*r.u(2)/2));
    template = projectDirect(target,o.d,ti,method).*sqrt(o.weight);
    post = post.*sqrt(o.weight);
    norm2 = sum(abs(template).^2,'all');
    if norm2>numel(template)*c.minEnergyRatio
        output = template(:)'*reshape(post,[],4)/sqrt(norm2);
        row.signal = abs(output(2))^2;
        row.interference = sum(abs(output([1 3 4])).^2);
    else
        row.signal = 0;
        row.interference = 0;
    end
end
end

function ok = inside(x,r,idx,c)
ok = abs(x(:,1)-r.relative(idx))<=c.matchM;
if ~c.delayOnly, ok = ok & abs(x(:,2)-r.hz(idx))<=c.matchHz; end
if c.rx>1, ok = ok & abs(x(:,3)-r.u(idx))<=c.matchU; end
end
