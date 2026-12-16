function s = E(c)
for k = 1:4
    s(k) = roadCase("E"+k,56-16*c.altPosition,6.5,1.5,0,20+10*k,"opposing"); %#ok<AGROW>
end
end
