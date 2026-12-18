function s = B(c)
moving = [30 40 50 60];
both = ["front","between"];
s(1) = roadCase("B1",56,2.375,0,0,moving,both);
s(1).railStart = 8;
speedsB2 = moving;
speedsB2 = [speedsB2 intersect([80 100],c.speeds)];
s(2) = roadCase("B2",56,2.375,1.5,0,speedsB2,both);
s(3) = roadCase("B3",56,2.375,0,0,moving,both);
s(4) = roadCase("B4",56,2.375,0,-1.5,0,"front");
end
