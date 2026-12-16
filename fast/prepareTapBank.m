function bank = prepareTapBank(s,c,tx,slots,draws)
% Compile the reference tracePaths / applyChannel FIR for a bounded batch.
% Geometry and visibility do not depend on the scatter draw or hypothesis.
% The only changing quantities are the column multipliers below. Columns
% 1,2 are direct and pedestrian. Columns 3:end belong to background paths.
z = draws{1};
z.p = 1;
z.car(:) = 1;
if s.group=="B", z.railGain(:) = 1; end
g = roadState(s,0);
switch s.group
    case "B"
        weights = cellfun(@(x)x.railGain(:),draws,'UniformOutput',false);
    case {"C","F","G"}
        weights = cellfun(@(x)reshape(x.car(1:c.vehiclePoints,1:numel(g.bodies)),[],1), ...
            draws,'UniformOutput',false);
    otherwise
        weights = repmat({1},size(draws)); % fixed wall, or no background
end
weights = horzcat(weights{:});
bank.fs = tx.fs;
bank.lengths = tx.lengths;
bank.lags = -13:76;
bank.knots = unique([0 cumsum(tx.lengths)]);
bank.slots = slots;
bank.coefficients = cell(1,numel(slots));
bank.pedestrian = cellfun(@(x)x.p,draws);
if ~isnan(c.pedDBsm), bank.pedestrian = exp(1i*angle(bank.pedestrian)); end
R = numel(bank.lags);
K = numel(bank.knots);
% Layout: [lag, component, antenna, knot]. Store only nonzero lag rows.
for i=1:numel(slots)
    direct = complex(zeros(R,2,c.rx,K));
    row = cell(c.rx,K);
    background = cell(c.rx,K);
    for k=1:K
        state = roadState(s,slots(i)*c.slot+bank.knots(k)/tx.fs);
        for m=1:c.rx
            paths = tracePaths(state,state.elements(m,:),s,c,z,true);
            samples = paths.relative*tx.fs/c.light;
            assert(all(samples>=-1 & samples<=64),'Path beyond FIR support.');
            % Unit scatter fields include the carrier phase, attenuation,
            % face visibility, matched truck scale and blockage from §5.4.
            [idx,taps] = tapWeights(samples,paths.field,bank.lags(1));
            for path=1:2
                direct(idx(path,:),path,m,k) = taps(path,:).';
            end
            if numel(samples)<=2, continue, end
            assert(numel(samples)==size(weights,1)+2,'Unexpected path order.');
            lags = idx(3:end,:);
            lo = min(lags,[],'all');
            hi = max(lags,[],'all');
            % One column per reflection point; multiply by the independent
            % complex scatter draws together. No spatial downsampling.
            op = complex(zeros(hi-lo+1,size(weights,1)));
            linear = lags-lo+1+(0:size(weights,1)-1)'*(hi-lo+1);
            op(linear) = taps(3:end,:);
            row{m,k} = (lo:hi).'+R*((m-1)+c.rx*(k-1));
            background{m,k} = op*weights;
        end
    end
    bank.coefficients{i} = struct('direct',direct,'row',vertcat(row{:}), ...
        'background',vertcat(background{:}));
end
end

function [idx,taps] = tapWeights(samples,field,firstLag)
% Same 25-point Blackman-windowed fractional delay as applyChannel.
index = floor(samples)+(-12:12);
d = index-samples;
w = ones(size(d));
nz = d~=0;
w(nz) = sin(pi*d(nz))./(pi*d(nz));
w = w.*(0.42+0.5*cos(pi*d/13)+0.08*cos(2*pi*d/13));
taps = field.*(w./sum(w,2));
idx = index-firstLag+1;
end
