function [comparison,directory] = compareStudies(folders,factor,filter)
% Compare one varied factor across saved runs, using the same replicate IDs.
% Example: compareStudies([dir4096 dir8192],"railN",struct('scene',"B2", ...
%    'layout',"front",'link',"AB",'speed',30,'slots',40,'dmrs',3,'snrDB',10))
arguments
    folders (1,:) string
    factor (1,1) string
    filter (1,1) struct
end
root = fileparts(mfilename('fullpath'));
oldPath = path;
cleanup = onCleanup(@() path(oldPath));
addpath(fullfile(root,'src','evaluation'));
assert(numel(folders)>=2);
assert(ismember(factor,["railDB","railN","railSingle","vehicleDB","vehiclePoints", ...
    "pol","wallEnd","rx","rb","spacing","shadowDB","visibleFaces","pedDBsm","scene","layout","speed"]));
tableParts = cell(size(folders));
reference = struct;
for j=1:numel(folders)
    folder = folders(j);
    config = load(fullfile(folder,'config.mat'),'c');
    c = config.c;
    a = readtable(fullfile(folder,'summary.csv'),'TextType','string');
    for field=string(fieldnames(filter)).'
        a = a(ismember(a.(field),filter.(field)),:);
    end
    assert(~isempty(a) && isscalar(unique(a.condition)) && isscalar(unique(a.slots)), ...
        'Select one reception and window duration per folder.');
    if isfield(c,factor), value = c.(factor); else, value = a.(factor)(1); end
    setting = string(value);
    row = a(:,{'condition','method','slots','pd','pdLow','pdHigh','pfa','scnrDB', ...
        'goodputMbps','efficiency','confusion','suppressionDB'});
    row.setting = repmat(setting,height(row),1);
    row.folder = repmat(folder,height(row),1);
    row.deltaPd = nan(height(row),1);
    row.low = row.deltaPd;
    row.high = row.deltaPd;
    row.deltaPowerDB = row.deltaPd;
    row.powerLowDB = row.deltaPd;
    row.powerHighDB = row.deltaPd;
    t = readtable(fullfile(folder,a.condition(1),'evaluation.csv'),'TextType','string');
    t = t(t.phase=="present" & t.slots==a.slots(1),:);
    key = a(1,{'scene','layout','link','speed','background','snrDB','dmrs','rb','rx','spacing','slots'});
    if ismember(factor,string(key.Properties.VariableNames)), key = removevars(key,factor); end
    opts = rmfield(c,intersect(string(fieldnames(c)),[factor,"scenes","links","speeds", ...
        "layouts","snrDB","dmrs","windows","makeFigures","saveExamples","calibrationFrom"]));
    if j==1
        reference.key = key;
        reference.options = opts;
        reference.eval = t;
    else
        assert(isequaln(key,reference.key) && isequaln(opts,reference.options), ...
            'Uncontrolled settings differ between the runs.');
    end
    for k=1:height(row)
        x = t(t.method==row.method(k),:);
        y = reference.eval(reference.eval.method==row.method(k),:);
        if isempty(y), continue, end
        assert(isequal([x.rep x.stopSlot x.scatterSeed],[y.rep y.stopSlot y.scatterSeed]), ...
            'Unpaired windows.');
        id = findgroups(x.rep);
        delta = double(x.pScore>x.gamma)-double(y.pScore>y.gamma);
        ci = driveBootstrap(accumarray(id,delta),accumarray(id,1));
        row.deltaPd(k) = mean(delta);
        row.low(k) = ci(1);
        row.high(k) = ci(2);
        if all(y.backgroundMeanW>0) && all(x.backgroundMeanW>0)
            numerator = accumarray(id,x.backgroundMeanW);
            denominator = accumarray(id,y.backgroundMeanW);
            ci = 10*log10(driveBootstrap(numerator,denominator));
            row.deltaPowerDB(k) = 10*log10(sum(numerator)/sum(denominator));
            row.powerLowDB(k) = ci(1);
            row.powerHighDB(k) = ci(2);
        end
    end
    tableParts{j} = row;
end
comparison = vertcat(tableParts{:});
settings = unique(comparison.setting,'stable');
assert(numel(settings)==numel(folders),'Specify distinct factor values.');
[~,suffix] = fileparts(tempname);
directory = fullfile(folders(1),'figures',"compare-"+suffix);
mkdir(directory);
writetable(comparison,fullfile(directory,'comparison.csv'));
save(fullfile(directory,'selection.mat'),'filter','factor','folders');
f = figure('Visible','off','Color','white','Position',[100 100 1050 810]);
closeFig = onCleanup(@() close(f));
tiledlayout(f,2,2);
for metric=["pd","scnrDB","goodputMbps","confusion"]
    nexttile
    hold on
    for method=unique(comparison.method).'
        b = comparison(comparison.method==method,:);
        [~,ix] = ismember(b.setting,settings);
        if metric=="pd"
            errorbar(ix,b.pd,b.pd-b.pdLow,b.pdHigh-b.pd,'o-','DisplayName',method);
        else
            plot(ix,b.(metric),'o-','DisplayName',method);
        end
    end
    xticks(1:numel(settings)); xticklabels(settings);
    xlabel(factor); ylabel(metric); grid on
    if all(isnan(comparison.(metric))), title('Not applicable'); end
    legend('Location','best','Interpreter','none');
end
base = fullfile(directory,"comparison-"+factor);
exportgraphics(f,base+".png",'Resolution',180);
exportgraphics(f,base+".pdf",'ContentType','vector');
savefig(f,base+".fig");
end
