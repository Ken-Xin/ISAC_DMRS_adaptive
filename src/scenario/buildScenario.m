function s = buildScenario(speed,mono,c)
% A transmits. Both cars travel in the same direction, 40 m apart.
s.mono = mono;
s.v = [speed/3.6 0 0];
s.offset = ((1:c.rx)'-(c.rx+1)/2)*c.lambda/2;
s.reflect = true;
s.railStart = 32;
% Placeholders for background generation. Each trial supplies its own target.
s.p = [56 2.375 1.5];
s.velocity = [1.5 0 0];
end
