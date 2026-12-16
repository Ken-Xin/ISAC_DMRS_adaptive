function s = G(~)
% G2 and G3 are events within G1, not new initial states.
s(1) = roadCase("G1",56,6.5,0,-1.5,0,"front");
s(1).labels = "G1,G2,G3";
s(2) = roadCase("G4",72,4.9,0,-1.5,[30 40 50 60],["front","between"]);
end
