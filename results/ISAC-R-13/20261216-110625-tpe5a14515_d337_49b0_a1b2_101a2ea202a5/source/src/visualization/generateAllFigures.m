function directory = generateAllFigures(folder,selection)
% §9. Read-only plotting. Select e.g. struct('scene',"B2",'speed',30).
arguments
    folder (1,1) string
    selection (1,1) struct = struct()
end
a = readtable(fullfile(folder,'summary.csv'),'TextType','string');
for name=string(fieldnames(selection)).'
    assert(ismember(name,string(a.Properties.VariableNames)),'Unknown selection column.');
    a = a(ismember(a.(name),selection.(name)),:);
end
assert(~isempty(a),'No matching rows.');
loadConfig = load(fullfile(folder,'config.mat'),'c');
c = loadConfig.c;
[~,suffix] = fileparts(tempname);
directory = fullfile(folder,'figures',suffix);
mkdir(directory);
save(fullfile(directory,'selection.mat'),'selection');
% Hold placement, speed, link and background fixed within each panel set.
[group,keys] = findgroups(a(:,{'scene','layout','speed','link','background'}));
for j=1:height(keys)
    block = a(group==j,:);
    label = join([block.scene(1),block.layout(1),string(block.speed(1))+"kmh", ...
        block.link(1),block.background(1)],"_");
    draw("detection",@()plotDetectionRate(block,c,false),"summary.csv");
    draw("timeWindow",@()plotDetectionRate(block,c,true),"summary.csv");
    draw("error",@()plotEstimationError(block),"summary.csv");
    draw("background",@()plotSuppression(block,true),"summary.csv");
    draw("suppression",@()plotSuppression(block,false),"summary.csv");
    draw("reliability",@()plotCommunication(block,false),"summary.csv");
    draw("efficiency",@()plotCommunication(block,true),"summary.csv");
    draw("tradeoff",@()plotTradeoff(block),"summary.csv");
    % Diagnostic plots use the closest available baseline, recorded in the index.
    cost = abs(block.dmrs-3)*1e6+abs(block.slots-40)*1e3+abs(block.snrDB-10);
    [~,idx] = min(cost);
    item = block(idx,:);
    sub = fullfile(folder,item.condition);
    id = item.condition+"/";
    label = label+"_"+item.condition+"_"+item.slots+"slots";
    draw("ROC",@()plotROC(sub,item),id+"evaluation.csv");
    draw("map",@()plotRangeDoppler(sub,item),id+"examples/present-000001/window-"+item.slots+".mat");
    draw("trajectory",@()plotTrajectory(sub),id+"examples/present-000001/truth.mat");
    draw("firstDetection",@()plotDetectionTime(sub,item,c),id+"drives.csv + evaluation.csv");
end

    function draw(kind,fn,input)
        f = figure('Visible','off','Color','white','Position',[100 100 1140 680]);
        cleanup = onCleanup(@() close(f));
        file = label+"_"+kind;
        note = "";
        axesText = "";
        shown = block;
        try
            set(groot,'CurrentFigure',f);
            fn();
            if input~="summary.csv"
                shown = block(block.condition==item.condition & block.slots==item.slots,:);
            end
            range = sprintf('N(P+) %d-%d, N(P-) %d-%d, Pfa %.3g-%.3g', ...
                min(shown.nYes),max(shown.nYes),min(shown.nNo),max(shown.nNo), ...
                min(shown.pfa),max(shown.pfa));
            titleLine = strrep(label,"_","  ")+"  "+c.noiseMode;
            sgtitle({char(titleLine),range},'Interpreter','none','FontSize',11);
            ax = findall(f,'Type','axes');
            for p=1:numel(ax)
                axesText = axesText+string(ax(p).XLabel.String)+" / "+string(ax(p).YLabel.String)+" | ";
            end
            path = fullfile(directory,file);
            exportgraphics(f,path+".png",'Resolution',180);
            exportgraphics(f,path+".pdf",'ContentType','vector');
            savefig(f,path+".fig");
        catch exception
            note = string(exception.message);
            if ~strcmp(exception.identifier,'ISAC:Skip')
                warning('ISAC:Plot','%s: %s',file,note);
                note = "error: "+note;
            end
        end
        row = table(folder,file,kind,input,axesText,join(unique(shown.condition),","), ...
            "window/drive per §8.1",note,'VariableNames', ...
            {'run','fileStem','plot','input','axes','conditions','aggregation','skipReason'});
        appendRows(fullfile(directory,'figure_index.csv'),row);
    end
end
