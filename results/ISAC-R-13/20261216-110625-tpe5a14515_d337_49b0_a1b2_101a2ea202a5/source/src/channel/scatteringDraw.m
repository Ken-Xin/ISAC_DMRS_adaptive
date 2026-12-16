function z = scatteringDraw(s,c,seed)
% §5.4. A draw is constant for an entire drive, across antennas and waveforms.
stream = RandStream('mt19937ar','Seed',seed);
z.p = multiplier(stream,3.94,1);
z.car = reshape(multiplier(stream,3.41,10),5,2);
z.scale = ones(1,2);
g = roadState(s,0);
if c.matchVehiclePower
    for j=1:numel(g.bodies)
        ref = c;
        ref.visibleFaces = true;
        ref.vehiclePoints = 5;
        ref.vehicleDB = 0;
        target = meanVehiclePower(g.bodies(j),g,ref);
        actual = meanVehiclePower(g.bodies(j),g,c);
        if actual==0 && target>0, error('No active path for power matching.'); end
        z.scale(j) = sqrt(target/max(realmin,actual));
    end
end
if s.group~="B", return, end
% §5.4.3. Calibrate with a fixed fine grid and mean human power at B2.
a = [0 0 1.6]; b = [40 0 1.6]; p = [56 2.375 1.5];
cosBeta = dot(a-p,b-p)/(norm(a-p)*norm(b-p));
human = 10^((-1.37-1.5*(1-cosBeta))/10)/(norm(a-p)*norm(b-p))^2;
fine = 8192;
dx = 32/fine;
ref = rail(32,fine);
z.eta = human*10^(c.railDB/10)/(dx*sum(weights(ref,a,b)));
field = (randn(stream,fine,1)+1i*randn(stream,fine,1))/sqrt(2);
if c.railSingle
    z.rail = rail(s.railStart,1);
    total = z.eta*dx*sum(weights(rail(s.railStart,fine),g.tx,g.rx));
    z.railGain = sqrt(total/weights(z.rail,g.tx,g.rx))*sum(field)/sqrt(fine);
else
    z.rail = rail(s.railStart,c.railN);
    ratio = fine/c.railN;
    draw = sum(reshape(field,ratio,[]),1).'/sqrt(ratio);
    z.railGain = sqrt(z.eta*32/c.railN)*draw;
end
end

function v = multiplier(stream,sd,n)
db = sd*randn(stream,n,1)-log(10)*sd^2/20;
v = 10.^(db/20).*exp(2i*pi*rand(stream,n,1));
end

function p = meanVehiclePower(body,g,c)
[x,sigma] = vehicleScatter(body,g.tx,g.rx,c);
p = sum(sigma.*weights(x,g.tx,g.rx));
end

function x = rail(start,n)
x = [start+((0:n-1)'+0.5)*32/n repmat([3.125 0.60],n,1)];
end

function w = weights(x,a,b)
w = 1./max(sum((x-a).^2,2).*sum((x-b).^2,2),realmin);
end
