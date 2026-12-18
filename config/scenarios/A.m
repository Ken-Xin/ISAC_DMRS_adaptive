function s = A(c)
moving = [30 40 50 60];
both = ["front","between"];
% Higher speeds are explicit A1 stress tests, outside the 4-speed catalog.
speedsA1 = [moving reshape(intersect([70 80],c.speeds),1,[])];
s(1) = roadCase("A1",56,6.5,0,0,speedsA1,both);
s(2) = roadCase("A2",56,6.5,1.5,0,moving,both);
s(3) = roadCase("A3",56,6.5,0,-1.5,moving,both);
end
