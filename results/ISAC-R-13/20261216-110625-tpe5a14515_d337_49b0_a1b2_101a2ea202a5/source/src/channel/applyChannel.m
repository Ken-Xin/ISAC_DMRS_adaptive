function [y,parts,noiseW] = applyChannel(tx,s,c,z,present,seed)
% §5.6. Interpolate the complex, time-varying FIR between knots.
% 14th OFDM symbol is a zero guard. The fractional filter support is inside
% that guard, so processing one slot at a time does not reset an active tail.
x = tx.wave;
N = numel(x);
fs = tx.fs;
half = 12;
maxDelay = 64;
lags = -half-1:maxDelay+half;
assert(tx.lengths(end)>max(lags) && all(x(end-max(lags)+1:end)==0), ...
    'A zero guard longer than the FIR tail is required.');
padded = [zeros(max(lags),1);x;zeros(-min(lags),1)];
knots = unique([0 cumsum(tx.lengths)]);
parts = complex(zeros(N,c.rx,4));
for k=1:numel(knots)
    state = roadState(s,tx.time+knots(k)/fs);
    taps = complex(zeros(numel(lags),3,c.rx));
    for m=1:c.rx
        paths = tracePaths(state,state.elements(m,:),s,c,z,present);
        samples = paths.relative*fs/c.light;
        assert(all(samples>=-1 & samples<=maxDelay),'Path beyond FIR support.');
        for group = 1:3
            use = paths.kind==group & paths.gain~=0;
            if any(use)
                taps(:,group,m) = delayTaps(samples(use),paths.field(use),half,lags);
            end
        end
    end
    if k>1
        rows = (knots(k-1)+1:knots(k))';
        frac = (0:numel(rows)-1)'/numel(rows);
        active = any(reshape(taps~=0 | previous~=0,numel(lags),[]),2);
        if any(active)
            input = padded(rows+max(lags)-lags(active));
            for m=1:c.rx
                v = input*previous(active,:,m);
                w = input*taps(active,:,m);
                parts(rows,m,1:3) = reshape(v+(w-v).*frac,[],1,3);
            end
        end
    end
    previous = taps;
end
bw = c.rb*12*c.scsHz;
switch c.noiseMode
    case "reference"
        noiseW = c.referenceW*(c.lambda/(4*pi*40))^2*10^(-s.q.snrDB/10);
    case "thermal"
        noiseW = 1.380649e-23*c.temperatureK*bw*10^(c.noiseFigureDB/10);
    case "off"
        noiseW = 0;
end
% Complex baseband samples occupy fs, while the specified noise is in-band.
stream = RandStream('mt19937ar','Seed',seed);
w = randn(stream,N,2,c.rx);
parts(:,:,4) = sqrt(noiseW*fs/bw/2)*reshape(complex(w(:,1,:),w(:,2,:)),N,c.rx);
y = sum(parts,3);
end

function taps = delayTaps(samples,field,half,lags)
% Windowed sinc. Accumulate over path delays before filtering the waveform.
index = floor(samples)+(-half:half);
d = index-samples;
sincWeight = ones(size(d));
nz = d~=0;
sincWeight(nz) = sin(pi*d(nz))./(pi*d(nz));
w = sincWeight.*(0.42+0.5*cos(pi*d/(half+1))+0.08*cos(2*pi*d/(half+1)));
value = field.*(w./sum(w,2));
taps = accumarray(index(:)-lags(1)+1,value(:),[numel(lags) 1],@sum,0);
end
