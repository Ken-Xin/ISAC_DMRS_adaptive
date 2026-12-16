function r = tracePaths(g,b,s,c,z,present)
% §5.3–5.4. One row per path to receiver b. Gain excludes carrier phase.
a = g.tx;
r.ref = norm(a-g.rx);
r.pos = [a;g.p];
r.kind = [1;2];               % direct, pedestrian, then background
r.owner = [0;0];
r.length = [norm(a-b);norm(a-g.p)+norm(b-g.p)];
r.gain = complex(zeros(2,1));
r.block = false(2,2);
r.angles = nan(2,3);
r.visible = [~s.q.mono && c.direct;present];
r.block(1,1) = blocked(a,b,g.bodies,0);
r.block(2,:) = [blocked(a,g.p,g.bodies,0) blocked(b,g.p,g.bodies,0)];
free = sqrt(c.txW)*c.lambda/(4*pi);
point = free/sqrt(4*pi);
if r.visible(1)
    r.gain(1) = free/max(eps,r.length(1));
end
if present
    product = norm(a-g.p)*norm(b-g.p);
    cosine = min(1,max(-1,dot(a-g.p,b-g.p)/product));
    if isnan(c.pedDBsm)
        rcs = 10^((-1.37-1.5*(1-cosine))/20)*z.p;
    else
        rcs = 10^(c.pedDBsm/20)*exp(1i*angle(z.p));
    end
    r.gain(2) = point*rcs/product;
end
if s.reflect
    switch s.group
        case "B"
            r = append(r,z.rail,point*z.railGain,0,g,b,true(size(z.rail,1),1));
        case "D"
            [q,gamma,inside] = wallReflection(a,b,c);
            r = append(r,q,0,0,g,b,inside);
            r.gain(end) = free*gamma/r.length(end);
        otherwise
            for j=1:numel(g.bodies)
                [x,sigma,visible,angles] = vehicleScatter(g.bodies(j),a,b,c);
                mult = z.car(1:numel(sigma),j)*z.scale(j);
                r = append(r,x,point*sqrt(sigma).*mult,j,g,b,visible);
                r.angles(end-numel(sigma)+1:end,:) = angles;
            end
    end
end
if s.shadow
    n = sum(r.block,2);
    mask = n>0;  % avoids 0*Inf for complete blockage
    r.gain(mask) = r.gain(mask).*10.^(-c.shadowDB*n(mask)/20);
end
r.relative = r.length-r.ref;
r.delay = r.length/c.light;
r.field = r.gain.*exp(-2i*pi*r.relative/c.lambda);
end

function r = append(r,x,scale,owner,g,b,visible)
d1 = vecnorm(x-g.tx,2,2);
d2 = vecnorm(x-b,2,2);
ix = numel(r.length)+(1:size(x,1));
r.length(ix,1) = d1+d2;
r.gain(ix,1) = scale./max(d1.*d2,eps);
r.kind(ix,1) = 3;
r.pos(ix,:) = x;
r.owner(ix,1) = owner;
r.visible(ix,1) = visible;
r.angles(ix,:) = NaN;
r.block(ix,:) = false;
if numel(g.bodies)>1
    for k=1:size(x,1)
        r.block(ix(k),:) = [blocked(g.tx,x(k,:),g.bodies,owner) ...
                            blocked(b,x(k,:),g.bodies,owner)];
    end
end
end
