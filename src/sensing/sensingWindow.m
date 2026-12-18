function o = sensingWindow(block,method,speedKmh,c)
% The two mono receivers use identical samples on the pilot subset.
o.pilotCount = sum([block.pilotCount]);
if (method=="mono" || method=="monoClutter") && numel(block(1).t)>block(1).pilotCount
    for j=1:numel(block)
        ix = 1:block(j).pilotCount;
        for field=["t","f","h","d","weight"]
            block(j).(field) = block(j).(field)(ix,:);
        end
        block(j).parts = block(j).parts(ix,:,:);
    end
end
o.t = vertcat(block.t);
o.f = vertcat(block.f);
o.d = vertcat(block.d);
o.h = vertcat(block.h);
o.parts = cat(1,block.parts);
o.weight = vertcat(block.weight);
if method~="monoData", o.weight(:) = 1; end
% A slot holds DM-RS first, then payload REs. Use absolute symbol times.
[o.t,order] = sort(o.t);
o.f = o.f(order);
o.d = o.d(order,:);
o.h = o.h(order,:);
o.parts = o.parts(order,:,:);
o.weight = o.weight(order);
if method=="monoClutter"
    o.d = stationaryBasis(o.t,o.f,speedKmh,c);
end
end

function basis = stationaryBasis(t,f,speedKmh,c)
% Front-looking monostatic receiver. Fit a constant and a linear trend
% after derotation, separately for each subcarrier and receive antenna.
% Centring at each tone's actual DM-RS times makes the two columns orthogonal.
[~,~,group] = unique(f);
count = accumarray(group,1);
centre = accumarray(group,t)./count;
dt = t-centre(group);
ss = accumarray(group,dt.^2);
assert(all(ss>0),'Stationary clutter fit needs repeated DM-RS observations.');
doppler = 2*(speedKmh/3.6)*(c.fc+f)/c.light;
carrier = exp(2i*pi*doppler.*dt);
constant = carrier./sqrt(count(group));
slope = carrier.*dt./sqrt(ss(group));
rows = (1:numel(t)).';
basis = sparse([rows;rows],[group;group+numel(count)],[constant;slope]);
end
