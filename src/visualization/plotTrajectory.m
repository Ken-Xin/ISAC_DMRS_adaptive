function plotTrajectory(folder)
file = fullfile(folder,'examples','present-000001','truth.mat');
if ~isfile(file), error('ISAC:Skip','No saved trajectory.'); end
a = load(file,'s','trace');
states = [a.trace{:}];
hold on
lineXY(vertcat(states.tx),"TX");
if ~a.s.q.mono, lineXY(vertcat(states.rx),"RX"); end
lineXY(vertcat(states.p),"P");
for j=1:numel(states(1).bodies)
    pos = zeros(numel(states),3);
    for k=1:numel(states), pos(k,:) = states(k).bodies(j).origin; end
    lineXY(pos,states(1).bodies(j).name);
end
if a.s.group=="B"
    lineXY([a.s.railStart+[0;32] [3.125;3.125]],"Rail");
elseif a.s.group=="D"
    [~,root] = fileparts(folder);
    settings = load(fullfile(fileparts(folder),'config.mat'),'c');
    lineXY([4 9;settings.c.wallEnd 9],"Wall "+string(root));
end
if ~isempty(states(1).bodies)
    ix = false(numel(states),1);
    for k=1:numel(states)
        state = states(k);
        ix(k) = blocked(state.tx,state.p,state.bodies,0) || blocked(state.rx,state.p,state.bodies,0);
    end
    if any(ix)
        path = vertcat(states(ix).p);
        plot(path(:,1),path(:,2),'rx','DisplayName','Occluded P');
    end
end
g = states(1);
plot([g.tx(1) g.p(1) g.rx(1)],[g.tx(2) g.p(2) g.rx(2)],'k--','DisplayName','Initial path');
xlabel('East [m]'); ylabel('North [m]'); axis equal; grid on
legend('Location','eastoutside');
end

function lineXY(x,label)
plot(x(:,1),x(:,2),'-','Marker','o','MarkerIndices',1,'DisplayName',label,'LineWidth',2);
end
