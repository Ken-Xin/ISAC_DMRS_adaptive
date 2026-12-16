function schedule = scheduleResources(s,c)
% Absolute slot numbers include silent time. A partial final window is omitted.
lengths = c.windows;
if c.fixedCount
    lengths = (lengths-1)*c.spacing+1;
    assert(~c.timeline || mod(c.hopSlots,c.spacing)==0, ...
        'Align each fixed-count window to a transmitted slot.');
end
if c.timeline
    count = floor(s.duration/c.slot+1e-8);
else
    count = max(lengths);
end
schedule.total = count;
schedule.active = 0:c.spacing:count-1;
schedule.lengths = lengths;
schedule.ends = cell(size(lengths));
for j=1:numel(lengths)
    assert(count>=lengths(j),'Drive shorter than the observation window.');
    if c.timeline
        schedule.ends{j} = lengths(j):c.hopSlots:count;
    else
        schedule.ends{j} = lengths(j);
    end
end
% Every requested window must contain at least one transmitted slot.
if c.timeline
    assert(all(lengths>=c.spacing) || mod(c.hopSlots,c.spacing)==0, ...
        'A sparse schedule creates empty observation windows. Align the hop.');
end
end
