function s = roadCase(id,x,y,vx,vy,mode,layouts)
s.id = string(id);
s.labels = s.id;
s.p = [x y 1.5];
s.velocity = [vx vy 0];
s.layouts = layouts;
s.speeds = mode;
s.railStart = 32;
s.truck = []; % [x y signed km/h]
end
