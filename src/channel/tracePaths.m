function r = tracePaths(g,b,s,c,z,present)
% §5.3–5.4. One row per path to receiver b. Gain excludes carrier phase.
a = g.tx;
r.ref = norm(a-g.rx);
r.kind = [1;2]; % direct, pedestrian, then rail
r.length = [norm(a-b);norm(a-g.p)+norm(b-g.p)];
r.gain = complex(zeros(2,1));
free = sqrt(c.txW)*c.lambda/(4*pi);
point = free/sqrt(4*pi);
if ~s.mono
    r.gain(1) = free/max(eps,r.length(1));
end
if present
    product = norm(a-g.p)*norm(b-g.p);
    cosine = min(1,max(-1,dot(a-g.p,b-g.p)/product));
    rcs = 10^((-1.37-1.5*(1-cosine))/20)*z.p;
    r.gain(2) = point*rcs/product;
end
if s.reflect
    d1 = vecnorm(z.rail-a,2,2);
    d2 = vecnorm(z.rail-b,2,2);
    ix = 2+(1:size(z.rail,1));
    r.length(ix,1) = d1+d2;
    r.gain(ix,1) = (point*z.railGain)./max(d1.*d2,eps);
    r.kind(ix,1) = 3;
end
r.relative = r.length-r.ref;
r.delay = r.length/c.light;
r.field = r.gain.*exp(-2i*pi*r.relative/c.lambda);
end
