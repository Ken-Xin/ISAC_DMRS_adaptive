function [pos,sigma,visible,angle] = vehicleScatter(v,a,b,c)
% §5.4.2. Linear mean RCS before random multipliers. Rows: front,left,rear,right,roof.
L = v.dims(1); W = v.dims(2); H = v.dims(3);
local = [L/2 0 H/2;0 W/2 H/2;-L/2 0 H/2;0 -W/2 H/2;0 0 H];
normal = [1 0 0;0 1 0;-1 0 0;0 -1 0;0 0 1]*v.R.';
if c.vehiclePoints==1, local = [0 0 H/2]; end
pos = v.origin+local*v.R.';
ut = (a-pos)./max(vecnorm(a-pos,2,2),eps);
ur = (b-pos)./max(vecnorm(b-pos,2,2),eps);
visible = true(size(pos,1),1);
if c.vehiclePoints==5 && c.visibleFaces
    visible = sum(normal.*ut,2)>1e-10 & sum(normal.*ur,2)>1e-10;
end
bisector = (ut+ur)*v.R;
mag = vecnorm(bisector,2,2);
visible = visible & mag>1e-12;
h = bisector./max(mag,eps);
phi = mod(atan2d(h(:,2),h(:,1)),360);
theta = acosd(max(-1,min(1,h(:,3))));
beta = acosd(max(-1,min(1,sum(ut.*ur,2))));
angle = [phi theta beta];
% TR 38.901 v19.3.0 Tables 7.9.2.1-4 and -5
centres = [0 40.54 71.75 29.13;90 26.90 79.70 44.42; ...
    180 36.32 79.65 36.73;270 26.90 79.70 44.42;0 Inf 0 18.13];
if c.vehiclePoints==1
    idx = 1+mod(floor((phi+45)/90),4);
    if theta<30, idx = 5; end
    param = [15.52 8.45;20.75 13.68;14.56 7.50;20.75 13.68;21.26 14.19];
else
    idx = (1:5)';
    param = [14.99 14.91;20.60 20.52;13.90 13.82;20.60 20.52;21.12 21.05];
end
p = centres(idx,:);
cap = param(idx,2);
az = mod(phi-p(:,1)+180,360)-180;
loss = min(12*(az./p(:,2)).^2,cap)+min(12*((theta-p(:,3))./p(:,4)).^2,cap);
s1 = max(param(idx,1)-min(loss,cap),11.25);
sigma = visible.*10.^((s1-3*sind(beta/2).^2+c.vehicleDB)/10);
end
