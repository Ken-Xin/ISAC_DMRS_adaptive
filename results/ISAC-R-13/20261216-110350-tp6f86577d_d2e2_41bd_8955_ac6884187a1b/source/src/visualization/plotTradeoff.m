function plotTradeoff(t)
if all(isnan(t.goodputMbps)), error('ISAC:Skip','No communication link.'); end
metric = "pd";
if any(isfinite(t.deadlineRate)), metric = "deadlineRate"; end
hold on
for method=unique(t.method).'
    b = t(t.method==method,:);
    scatter(b.goodputMbps,b.(metric),52,b.dmrs,'filled','DisplayName',method);
    labels = " "+b.slots+" slots, "+b.snrDB+" dB";
    text(b.goodputMbps,b.(metric),labels,'FontSize',8);
end
bar = colorbar;
bar.Label.String = 'DM-RS symbols/slot';
xlabel('TB goodput [Mbps]'); ylabel(metric); ylim([0 1]);
grid on; legend('Location','eastoutside');
end
