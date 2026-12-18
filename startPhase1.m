function startPhase1()
% Run the A1 pilot and the independent main study unattended on one Mac.
root = string(fileparts(mfilename('fullpath')));
stamp = string(datetime('now','Format','yyyyMMdd-HHmmss'));
parent = fullfile(root,'results','ISAC-R-13',"phase1-"+stamp);
assert(~isfolder(parent),'This launch already exists.');
mkdir(parent);
logFile = fullfile(parent,'status.txt');
fprintf('Phase 1: %s\n',parent);
try
    for mode=["quick","run"]
        record(logFile,mode+" started");
        dest = fullfile(parent,mode);
        runFastStudy("run",struct('phase1',mode),dest);
        a = readtable(fullfile(dest,'summary.csv'),'TextType','string');
        verifyReport(a,mode);
        record(logFile,mode+" checked, 56 summary rows");
    end
    record(logFile,"complete");
catch err
    record(logFile,"failed "+string(getReport(err,'extended','hyperlinks','off')));
    rethrow(err)
end
end

function verifyReport(a,mode)
n = 20;
if mode=="run", n = 100; end
keys = {'noiseMode','speed','rb','spacing','slots','method'};
assert(height(a)==56 && height(unique(a(:,keys)))==56);
assert(all(a.scene=="A1" & a.link=="AA" & a.nYes==n & a.nNo==n));
assert(nnz(a.noiseMode=="thermal")==42 && nnz(a.noiseMode=="reference")==14);
assert(all(a.speed(a.noiseMode=="reference")==40));
assert(isequal(unique(a.speed),[40;60;80]));
assert(all(a.pfa>=0 & a.pfa<=1 & a.pdDoppler>=0 & a.pdDoppler<=a.pdPosition & ...
    a.pdPosition<=a.pdPresence & a.pdPresence<=1));
assert(nnz(a.method=="monoData")==28 && nnz(a.method=="mono")==28 && ...
    all((a.payloadRE>0)==(a.method=="monoData")));
% A complete, valid run continues even if the research hypothesis fails.
end

function record(file,message)
fid = fopen(file,'a','n','UTF-8');
assert(fid>=0,'Cannot open Phase 1 log.');
cleanup = onCleanup(@()fclose(fid));
fprintf(fid,'%s  %s\n',string(datetime('now')),message);
end
