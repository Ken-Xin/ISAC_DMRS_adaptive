function plotRangeDoppler(folder,item)
file = fullfile(folder,'examples','present-000001',"window-"+item.slots+".mat");
if ~isfile(file), error('ISAC:Skip','No saved example.'); end
data = load(file,'snapshots','truth');
names = string(fieldnames(data.snapshots));
peak = 0;
for name=names.'
    peak = max(peak,max(data.snapshots.(name).score(:)));
end
if peak<=0, error('ISAC:Skip','No finite positive score.'); end
tiledlayout('flow');
for name=names.'
    a = data.snapshots.(name);
    score = max(a.score,[],3);
    db = 10*log10(max(score,peak*1e-9)/peak);
    nexttile
    imagesc(a.axes.lengthM,a.axes.dopplerHz,db.','AlphaData',isfinite(score.'));
    axis xy; clim([-90 0]); colorbar
    xlabel('Path length [m]'); ylabel('Doppler [Hz]');
    title(name+" [dB, shared peak]",'Interpreter','none');
    hold on
    plot(data.truth.centre.relative(2),data.truth.centre.hz(2),'wx','LineWidth',1.5);
end
end
