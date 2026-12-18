function result = scorePedestrian(h,d,f,t,method,c,weight)
% §5.8.3. No object identity, target position or path powers are inputs.
% Steering model: exp(-j2π f L/c + j2π nu t + jπ m u).
% With orthogonal P, (Ps)'Ph=s'Ph. Denominator is ||s||² - ||(I-P)s||².
if nargin<7, weight = ones(size(f)); end
assert(iscolumn(weight) && numel(weight)==size(h,1) && all(isfinite(weight) & weight>0));
assert(method=="monoData" || all(weight==1),'Data weights require a known monostatic waveform.');
[times,~,ti] = unique(t);
[freq,~,fi] = unique(f);
L = c.lengthGrid;
nu = c.dopplerGrid;
if c.delayOnly, nu = 0; end
u = c.directionGrid;
if c.rx==1, u = 0; end
m = (1:c.rx)'-(c.rx+1)/2;
space = exp(1i*pi*m*u);
time = exp(2i*pi*(times-times(1))*nu);
delay = exp(-2i*pi*freq*L/c.light);
residual = projectDirect(h,d,ti,method);
% For h=Y/X, the matched sum is sum(conj(X).*Y.*conj(steering)).
% Inverse noise-variance weights prevent weak QAM symbols amplifying noise.
power = sum(weight)*c.rx;
energy = power;
% monoClutter filters the received grid before the ordinary mono search.
% Keep the same score scale, including at the notch, and recalibrate.
switch method
    case "jointProjection"
        [directMap,directSeries] = correlate(d);
        energy = power-abs(directMap).^2/power;
    case "delayLS"
        % The time and spatial steering phases cancel inside each group norm.
        count = accumarray(ti,1);
        loss = zeros(numel(L),1);
        for j=1:c.rx
            inner = delay'*sparse(fi,ti,d(:,j),numel(freq),numel(times));
            loss = loss+sum(abs(inner).^2./count.',2);
        end
        energy = power-loss;
    case "spatialNull"
        loss = sum(abs(conj(d)*space).^2,1)/c.rx;
        energy = reshape(power-loss,1,1,[]);
end
[matched,series] = correlate(residual.*weight);
numerator = abs(matched).^2;
mask = energy<=power*c.minEnergyRatio;
scores = numerator./max(energy,realmin);
scores(mask | ~isfinite(scores)) = -Inf;
% Strict inequality on the preceding neighbour breaks adjacent plateaus.
keep = isfinite(scores);
for dim=1:3
    if size(scores,dim)==1, continue, end
    before = circshift(scores,1,dim);
    after = circshift(scores,-1,dim);
    ix = {':',':',':'};
    ix{dim} = 1;
    before(ix{:}) = -Inf;
    ix{dim} = size(scores,dim);
    after(ix{:}) = -Inf;
    keep = keep & scores>before & scores>=after;
end
% Store the highest finite cell even for a perfectly flat plateau.
if ~any(keep(:)) && any(isfinite(scores(:)))
    [~,top] = max(scores(:));
    keep(top) = true;
end
idx = find(keep);
[i,j,k] = ind2sub([numel(L) numel(nu) numel(u)],idx);
result.candidates = [reshape(L(i),[],1) reshape(nu(j),[],1) reshape(u(k),[],1) reshape(scores(idx),[],1)];
% Keep the coarse map for plotting. Refine candidate scores before applying
% the threshold, including noise-only calibration and evaluation windows.
if c.refineHz>0 && numel(nu)>1 && ~isempty(idx)
    [~,top] = maxk(scores(idx),min(numel(idx),c.refinePeaks));
    for p = reshape(top,1,[])
        b = j(p);
        lo = (nu(max(1,b-1))+nu(b))/2;
        hi = (nu(b)+nu(min(end,b+1)))/2;
        fine = nu(b) + (ceil((lo-nu(b))/c.refineHz):floor((hi-nu(b))/c.refineHz))*c.refineHz;
        if isscalar(fine), continue, end
        basis = exp(-2i*pi*(times-times(1))*fine);
        normSq = power;
        switch method
            case "jointProjection"
                normSq = power-abs(directSeries(i(p),:,k(p))*basis).^2/power;
            case "delayLS"
                normSq = energy(i(p));
            case "spatialNull"
                normSq = energy(1,1,k(p));
        end
        v = abs(series(i(p),:,k(p))*basis).^2./max(normSq,realmin);
        v(normSq<=power*c.minEnergyRatio | ~isfinite(v)) = -Inf;
        [peak,best] = max(v);
        if peak>result.candidates(p,4)
            result.candidates(p,[2 4]) = [fine(best) peak];
        end
    end
end
result.maxScore = max([-Inf;result.candidates(:,4)]);
result.nonObservable = nnz(~isfinite(scores));
result.score = scores;
result.axes = struct('lengthM',L,'dopplerHz',nu,'direction',u);

    function [value,history] = correlate(x)
        % Delay compression per antenna first avoids a large RE x beam array.
        perRx = complex(zeros(numel(L),numel(times),c.rx));
        for antenna=1:c.rx
            samples = sparse(fi,ti,x(:,antenna),numel(freq),numel(times));
            if method=="monoData", samples = full(samples); end
            perRx(:,:,antenna) = delay'*samples;
        end
        history = reshape(reshape(perRx,[],c.rx)*conj(space),numel(L),numel(times),[]);
        value = complex(zeros(numel(L),numel(nu),numel(u)));
        for kBeam=1:numel(u)
            value(:,:,kBeam) = history(:,:,kBeam)*conj(time);
        end
    end
end
