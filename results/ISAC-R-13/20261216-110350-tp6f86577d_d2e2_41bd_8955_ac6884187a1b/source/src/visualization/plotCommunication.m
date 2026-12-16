function plotCommunication(t,efficiency)
if all(isnan(t.bler)), error('ISAC:Skip','Single-station sensing has no communication receiver.'); end
% The transport record is shared across sensing methods.
[~,first] = unique(t(:,{'condition','slots'}),'rows');
t = t(first,:);
if efficiency
    tiledlayout(2,1);
    nexttile
    studyCurve(t,"dmrs","goodputMbps","DM-RS symbols/slot","TB goodput [Mbps]",["snrDB","slots"]);
    nexttile
    studyCurve(t,"dmrs","efficiency","DM-RS symbols/slot","bit/s/Hz",["snrDB","slots"]);
else
    studyCurve(t,"snrDB","bler","Reference SNR [dB]","TB-BLER",["dmrs","slots"],"blerLow","blerHigh");
    ylim([0 1]);
end
end
