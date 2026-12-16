function plotDetectionRate(t,c,byTime)
tiledlayout(2,1);
nexttile
if byTime
    groups = ["method","dmrs","snrDB"];
    studyCurve(t,"durationMs","pd","Window [ms]","Detection probability",groups,"pdLow","pdHigh");
    ylim([0 1]);
    if any(isfinite(t.separation))
        nexttile
        studyCurve(t,"durationMs","separation","Window [ms]","Unambiguous separation",groups);
        ylim([0 1]);
    end
else
    groups = ["method","dmrs","slots"];
    studyCurve(t,"snrDB","pd","Reference SNR [dB]","Detection probability",groups,"pdLow","pdHigh");
    ylim([0 1]);
    nexttile
    studyCurve(t,"snrDB","pfa","Reference SNR [dB]","False alarm probability",groups,"faLow","faHigh");
    yline(c.pfa,'--','Target','HandleVisibility','off');
end
end
