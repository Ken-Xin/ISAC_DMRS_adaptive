function plotROC(folder,item)
a = readtable(fullfile(folder,'evaluation.csv'),'TextType','string');
a = a(a.slots==item.slots,:);
hold on
for method=unique(a.method).'
    b = a(a.method==method,:);
    yes = b.pScore(b.phase=="present");
    no = b.maxScore(b.phase=="absent");
    % One step per distinct score. Equal scores cross together.
    scores = [yes;no];
    present = [true(size(yes));false(size(no))];
    use = isfinite(scores);
    if ~any(use), continue, end
    [~,~,group] = unique(-scores(use));
    hit = [0;cumsum(accumarray(group,double(present(use))))]/numel(yes);
    fa = [0;cumsum(accumarray(group,double(~present(use))))]/numel(no);
    line = stairs(fa,hit,'LineWidth',1.4,'DisplayName',method);
    plot(mean(no>b.gamma(1)),mean(yes>b.gamma(1)),'o','Color',line.Color,'HandleVisibility','off');
end
xlabel('False alarm probability'); ylabel('Detection probability');
axis([0 1 0 1]); grid on; legend('Location','southeast');
end
