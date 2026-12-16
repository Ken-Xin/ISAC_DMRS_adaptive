function ci = driveBootstrap(numer,denom)
% Grouped counts or paired differences. Keep entire trajectories together.
n = numel(numer);
if n<2, ci = [NaN NaN]; return, end
stream = RandStream('mt19937ar','Seed',1309);
estimates = zeros(1000,1);
for first = 1:50:1000
    draws = randi(stream,n,n,50);
    estimates(first:first+49) = (sum(numer(draws),1)./sum(denom(draws),1)).';
end
estimates = sort(estimates);
ci = estimates([25 975]);
end
