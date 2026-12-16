function plotDetectionTime(folder,item,c)
if ~c.timeline, error('ISAC:Skip','Requires a multi-window drive.'); end
a = readtable(fullfile(folder,'drives.csv'),'TextType','string');
a = a(a.slots==item.slots,:);
tiledlayout(2,1);
nexttile
hold on
for method=unique(a.method).'
    b = a(a.method==method,:);
    t = sort(b.firstDetection(isfinite(b.firstDetection)));
    % Missed drives stay in the denominator to the end.
    stairs([0;t;max(b.endTime)],[0;(1:numel(t))';numel(t)]/height(b), ...
        'DisplayName',method,'LineWidth',1.5);
end
model = load(fullfile(folder,'scenario.mat'),'s');
for key=string(fieldnames(model.s.events)).'
    for time=model.s.events.(key)
        xline(time,':',key,'HandleVisibility','off');
    end
end
if isfinite(a.deadline(1)), xline(a.deadline(1),'--','Deadline','HandleVisibility','off'); end
xlabel('Elapsed time [s]'); ylabel('Cumulative detection probability');
ylim([0 1]); grid on; legend('Location','eastoutside');
nexttile
e = readtable(fullfile(folder,'evaluation.csv'),'TextType','string');
e = e(e.slots==item.slots & e.phase=="present",:);
hold on
for method=unique(e.method).'
    b = e(e.method==method,:);
    [idx,time] = findgroups(b.time);
    if startsWith(item.scene,["F","C"])
        y = b.confusionScore>b.gamma;
        ylabel('Vehicle confusion probability');
    else
        y = b.pScore>b.gamma;
        ylabel('Detection probability per window');
    end
    plot(time,splitapply(@mean,y,idx),'DisplayName',method);
end
xlabel('Elapsed time [s]'); ylim([0 1]); grid on
legend('Location','eastoutside');
end
