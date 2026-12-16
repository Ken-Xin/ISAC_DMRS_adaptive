function [parts,noiseW] = applyTapBank(tx,s,c,bank,i,draw,present,seed)
% §5.6. Same filtering and noise sequence as applyChannel. For a pair,
% compute all four parts once; the caller zeros only part 2 for P-.
assert(tx.slot==bank.slots(i) && tx.fs==bank.fs && isequal(tx.lengths,bank.lengths));
lags = bank.lags;
knots = bank.knots;
R = numel(lags);
K = numel(knots);
a = bank.coefficients{i};
h = complex(zeros(R,3,c.rx,K));
h(:,1,:,:) = a.direct(:,1,:,:);
if present
    h(:,2,:,:) = a.direct(:,2,:,:).*bank.pedestrian(draw);
end
if ~isempty(a.row)
    bg = complex(zeros(R,c.rx,K));
    bg(a.row) = a.background(:,draw);
    h(:,3,:,:) = reshape(bg,R,1,c.rx,K);
end
x = tx.wave;
N = numel(x);
assert(tx.lengths(end)>max(lags) && all(x(end-max(lags)+1:end)==0), ...
    'A zero guard longer than the FIR tail is required.');
padded = [zeros(max(lags),1);x;zeros(-min(lags),1)];
parts = complex(zeros(N,c.rx,4));
for k=2:K
    previous = h(:,:,:,k-1);
    taps = h(:,:,:,k);
    rows = (knots(k-1)+1:knots(k))';
    frac = (0:numel(rows)-1)'/numel(rows);
    active = any(reshape(taps~=0 | previous~=0,R,[]),2);
    if any(active)
        input = padded(rows+max(lags)-lags(active));
        for m=1:c.rx
            v = input*previous(active,:,m);
            w = input*taps(active,:,m);
            parts(rows,m,1:3) = reshape(v+(w-v).*frac,[],1,3);
        end
    end
end
assert(c.noiseMode=="reference" && c.energySlots==0);
bw = c.rb*12*c.scsHz;
noiseW = c.referenceW*(c.lambda/(4*pi*40))^2*10^(-s.q.snrDB/10);
stream = RandStream('mt19937ar','Seed',seed);
w = randn(stream,N,2,c.rx);
parts(:,:,4) = sqrt(noiseW*tx.fs/bw/2)*reshape(complex(w(:,1,:),w(:,2,:)),N,c.rx);
end
