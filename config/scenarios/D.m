function s = D(c)
moving = [30 40 50 60];
both = ["front","between"];
s(1) = roadCase("D1",56,6.5,0,0,moving,both);
s(2) = roadCase("D2",60,6.5,0,0,moving,"between");
s(3) = roadCase("D3",60,6.5,1.5,0,moving,"between");
s(4) = roadCase("D4",56,6.5,1.5,0,moving,both);
if c.stopD4, s(4) = roadCase("D4",56,6.5,1.5,0,0,"front"); end
s(5) = roadCase("D5",56,6.5,0,-1.5,0,"front");
end
