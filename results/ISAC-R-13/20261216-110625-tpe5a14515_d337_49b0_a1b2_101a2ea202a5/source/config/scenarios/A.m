function s = A(~)
moving = [30 40 50 60];
both = ["front","between"];
s(1) = roadCase("A1",56,6.5,0,0,moving,both);
s(2) = roadCase("A2",56,6.5,1.5,0,moving,both);
s(3) = roadCase("A3",56,6.5,0,-1.5,moving,both);
end
