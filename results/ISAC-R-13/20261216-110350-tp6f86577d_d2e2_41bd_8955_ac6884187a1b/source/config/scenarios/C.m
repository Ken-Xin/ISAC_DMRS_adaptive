function s = C(~)
moving = [30 40 50 60];
both = ["front","between"];
s(1) = roadCase("C1",56,6.5,0,0,moving,both);
s(2) = roadCase("C2",56,6.5,1.5,0,moving,both);
s(3) = roadCase("C3",60,6.5,0,0,moving,"between");
s(4) = roadCase("C4",56,6.5,0,-1.5,moving,both);
s(1).truck = [20 -3.25 -30];
s(2).truck = [56 -3.25 -30];
s(3).truck = [60 -3.25 -30];
s(4).truck = [48 3.25 10];
end
