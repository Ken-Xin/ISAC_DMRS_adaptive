function plotEstimationError(t)
tiledlayout(2,1);
group = ["method","dmrs","slots"];
nexttile
studyCurve(t,"snrDB","rmseM","Reference SNR [dB]","Path RMSE [m]",group);
text(t.snrDB,t.rmseM,"  n="+string(t.nMatched));
if any(isfinite(t.rmseHz))
    nexttile
    studyCurve(t,"snrDB","rmseHz","Reference SNR [dB]","Doppler RMSE [Hz]",group);
end
end
