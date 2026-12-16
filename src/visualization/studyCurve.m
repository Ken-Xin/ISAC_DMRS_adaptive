function studyCurve(t,x,y,xLabel,yLabel,groups,low,high)
% Draw each series only at its observed x coordinates.
if isempty(t) || all(isnan(t.(y))), error('ISAC:Skip','No applicable data for %s.',y); end
keys = strings(height(t),1);
for name=groups
    keys = keys+" "+name+"="+string(t.(name));
end
hold on
for key=unique(keys).'
    v = sortrows(t(keys==key,:),x);
    if nargin==8
        errorbar(v.(x),v.(y),max(0,v.(y)-v.(low)),max(0,v.(high)-v.(y)), ...
            'o-','DisplayName',strtrim(key),'LineWidth',1.2);
    else
        plot(v.(x),v.(y),'o-','DisplayName',strtrim(key),'LineWidth',1.2);
    end
end
xlabel(xLabel); ylabel(yLabel); grid on
legend('Location','eastoutside','Interpreter','none');
end
