function plan = experimentPlan(c)
% §3 and §4. One row per actual reception. Windows and processing share I/Q.
rows = {};
for group = 'ABCDEFG'
    make = str2func(group);
    scenes = make(c);
    for s = scenes
        if ~isempty(c.scenes) && ~any(ismember(split(s.labels,","),c.scenes))
            continue
        end
        for layout = s.layouts
            for speed = s.speeds
                for link = ["AB","BA","AA","BB"]
                    if (~isempty(c.links) && ~ismember(link,c.links)) || ...
                       (~isempty(c.layouts) && ~ismember(layout,c.layouts)) || ...
                       (~isempty(c.speeds) && ~ismember(speed,c.speeds))
                        continue
                    end
                    % Same B position for front and between; keep one BB.
                    if link=="BB" && layout=="between" && any(s.layouts=="front") && ...
                            (isempty(c.layouts) || any(c.layouts=="front"))
                        continue
                    end
                    for bg = unique(c.background,'stable')
                        if ~validBackground(group,bg,c.background), continue, end
                        for snr = c.snrDB
                            for pilots = c.dmrs
                                q.scene = s.id;
                                q.labels = s.labels;
                                q.layout = layout;
                                q.speed = speed;
                                q.link = link;
                                q.mono = link=="AA" || link=="BB";
                                q.background = bg;
                                q.snrDB = snr;
                                q.dmrs = pilots;
                                q.rb = c.rb;
                                q.rx = c.rx;
                                q.spacing = c.spacing;
                                q.windows = join(string(c.windows),",");
                                q.methods = 1 + (~q.mono)*(2+(c.rx>1)+c.idealReference);
                                q.condition = string(sprintf('C%06d',numel(rows)+1));
                                rows{end+1} = q; %#ok<AGROW>
                            end
                        end
                    end
                end
            end
        end
    end
end
assert(~isempty(rows),'No conditions match this selection.');
plan = struct2table([rows{:}]);
end

function yes = validBackground(group,bg,allModes)
if ismember(group,'AE')
    yes = bg==allModes(1);
elseif ismember(group,'BD')
    % No shadow-producing body here. Retain one copy of each reflection state.
    reflecting = ismember(allModes,["full","reflection"]);
    same = reflecting==ismember(bg,["full","reflection"]);
    yes = bg==allModes(find(same,1));
else
    yes = true;
end
end
