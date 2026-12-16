function [low,high] = rateInterval(values,rep)
% One Bernoulli per drive: Wilson. Otherwise resample whole independent drives.
if isempty(values), low = NaN; high = NaN; return, end
ids = findgroups(rep(:));
n = max(ids);
if n==numel(values)
    p = mean(values);
    z = 1.959963984540054;
    centre = (p+z^2/(2*n))/(1+z^2/n);
    half = z*sqrt(p*(1-p)/n+z^2/(4*n^2))/(1+z^2/n);
    low = max(0,centre-half);
    high = min(1,centre+half);
else
    counts = accumarray(ids,1);
    successes = accumarray(ids,double(values(:)));
    ci = driveBootstrap(successes,counts);
    low = ci(1);
    high = ci(2);
end
end
