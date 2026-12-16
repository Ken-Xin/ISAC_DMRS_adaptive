function result = scorePedestrian(h,d,f,t,method,c)
% §5.8.3. No object identity, target position or path powers are inputs.
% Steering model: exp(-j2π f L/c + j2π nu t + jπ m u).
% With orthogonal P, (Ps)'Ph=s'Ph. Denominator is ||s||² - ||(I-P)s||².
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
power = numel(h);
energy = power;
switch method
    case "jointProjection"
        energy = power-abs(correlate(d)).^2/power;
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
numerator = abs(correlate(residual)).^2;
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
result.maxScore = max(scores(:));
result.nonObservable = nnz(~isfinite(scores));
result.score = scores;
result.axes = struct('lengthM',L,'dopplerHz',nu,'direction',u);

    function value = correlate(x)
        % Keep the actual sparse DM-RS pattern, including holes at PSCCH.
        beams = x*conj(space);
        value = complex(zeros(numel(L),numel(nu),numel(u)));
        for kBeam=1:numel(u)
            samples = sparse(fi,ti,beams(:,kBeam),numel(freq),numel(times));
            value(:,:,kBeam) = (delay'*samples)*conj(time);
        end
    end
end
