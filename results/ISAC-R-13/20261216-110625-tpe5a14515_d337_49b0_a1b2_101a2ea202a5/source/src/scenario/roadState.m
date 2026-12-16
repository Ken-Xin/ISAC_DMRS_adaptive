function g = roadState(s,t)
% §5.1–5.2. Antenna coordinates use a road-fixed east/north/up frame.
a = s.a0+t*s.va;
b = s.b0+t*s.vb;
link = char(s.q.link);
if link(1)=='A', g.tx = a; else, g.tx = b; end
if link(2)=='A'
    g.rx = a;
    g.left = [0 1 0];
else
    g.rx = b;
    g.left = [-sin(s.yawB) cos(s.yawB) 0];
end
g.elements = g.rx+s.offset*g.left;
g.p = s.p+t*s.velocity;
g.bodies = struct('name',{},'origin',{},'R',{},'dims',{});
switch s.group
    case "C"
        v = s.truck(3)/3.6;
        g.bodies = body("T",s.truck(1:2)+[v*t 0],pi*(v<0),[13 2.6 3]);
    case "F"
        for j=1:numel(s.events.turnStart)
            [pos,yaw] = turn(t,s.events.turnStart(j),j);
            g.bodies(j) = body("L"+j,pos,yaw,[5 2 1.6]);
        end
    case "G"
        g.bodies = body("V",[50+16*(s.id=="G4") 3.25],0,[5 2 1.6]);
end
end

function v = body(name,xy,yaw,dims)
v.name = name;
v.origin = [xy 0];
v.R = [cos(yaw) -sin(yaw) 0;sin(yaw) cos(yaw) 0;0 0 1];
v.dims = dims;
end

function [pos,yaw] = turn(t,start,j)
% Clamp arc length, then continue along the endpoint tangent.
centres = [64 7.5;45.75 -10.75];
distance = (t-start)*10/3.6;
arc = min(max(distance,0),7.5*pi/2);
angle = pi*(j==1)+arc/7.5;
yaw = angle+pi/2;
pos = centres(j,:)+7.5*[cos(angle) sin(angle)]+(distance-arc)*[cos(yaw) sin(yaw)];
end
