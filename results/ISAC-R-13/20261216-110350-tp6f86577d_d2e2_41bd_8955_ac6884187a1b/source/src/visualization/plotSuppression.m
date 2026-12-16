function plotSuppression(t,background)
tiledlayout(2,1);
if background
    if startsWith(t.scene(1),["A","E"]) || ismember(t.background(1),["none","shadow"])
        error('ISAC:Skip','No reflected background in this condition.');
    end
    groups = ["method","dmrs","slots"];
    nexttile
    studyCurve(t,"snrDB","scnrDB","Reference SNR [dB]","Output SCNR [dB]",groups);
    if startsWith(t.scene(1),["C","F"])
        nexttile
        studyCurve(t,"snrDB","confusion","Reference SNR [dB]","Vehicle confusion probability",groups);
    end
else
    t.methodIndex = double(categorical(t.method));
    names = categories(categorical(t.method));
    groups = ["snrDB","dmrs","slots"];
    nexttile
    studyCurve(t,"methodIndex","suppressionDB","Method","Direct suppression [dB]",groups);
    xticks(1:numel(names)); xticklabels(names);
    nexttile
    studyCurve(t,"methodIndex","pRetained","Method","Retained pedestrian power [fraction]",groups);
    xticks(1:numel(names)); xticklabels(names);
end
end
