function hit = blocked(a,b,bodies,ignore)
% Segment vs oriented box, including the height interval [0,H].
hit = false;
for j=1:numel(bodies)
    if j==ignore, continue, end
    v = bodies(j);
    lo = [-v.dims(1:2)/2 0];
    hi = [v.dims(1:2)/2 v.dims(3)];
    origin = (a-v.origin)*v.R;
    step = (b-a)*v.R;
    parallel = abs(step)<1e-12;
    if any(parallel & (origin<lo | origin>hi)), continue, end
    use = ~parallel;
    enter = (lo(use)-origin(use))./step(use);
    leave = (hi(use)-origin(use))./step(use);
    if max([0 min(enter,leave)]) < min([1 max(enter,leave)])
        hit = true;
        return
    end
end
end
