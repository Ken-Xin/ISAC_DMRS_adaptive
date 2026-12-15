function results = runSensingPilotStudy()
% ISAC-R-13: deterministic pilot-domain study of echo separation.
% Communication decoding and independent receiver synchronization are outside this study.
root = fileparts(mfilename('fullpath'));
originalPath = path;
cleanup = onCleanup(@() path(originalPath));
addpath(fullfile(root, 'vendor', 'uwicore'));

c = 299792458;
fc = 5.9e9;
lambda = c/fc;
scs = 30e3;
carrier = nrCarrierConfig('SubcarrierSpacing', 30, 'NSizeGrid', 40);
info = nrOFDMInfo(carrier);
lengths = double(info.SymbolLengths(:).');
cp = double(info.CyclicPrefixLengths(:).');
symbolTimes = (cumsum([0 lengths(1:13)]) + (lengths(1:14)+cp(1:14))/2)/info.SampleRate;
slotSeconds = 0.5e-3;
slotCounts = [1 8 40 100];
rxCounts = [1 2 4];
signedSpeedDifferences = [-60 -30 0 10 20 30 45 60 80];
scenes = ["A1" "A2" "B1" "B2" "B3" "C1" "C2" "C3"];
rows = cell(numel(scenes)*numel(signedSpeedDifferences)*3*numel(slotCounts)*numel(rxCounts), 21);
row = 0;

for dmrs = 2:4
    % Use UWICORE's actual pilot locations, including PSCCH exclusions.
    [~,re] = nrSidelinkIndices(zeros(480,14), struct('DMRSLength',dmrs), ...
        struct('TimeResourcePSCCH',3,'FreqResourcePSCCH',10));
    [k,l] = ind2sub([480 14], double(re));
    freq = (k-241)*scs;
    for slots = slotCounts
        times = symbolTimes(l(:));
        t = reshape(times(:) + (0:slots-1)*slotSeconds, [], 1);
        f = repmat(freq(:),slots,1);
        groups = l(:) + (0:slots-1)*14;
        [~,~,group] = unique(groups(:));
        counts = accumarray(group,1);
        for speed = signedSpeedDifferences
            for scene = scenes
                [tx,rx,target,clutter,target0,clutter0] = trajectories(scene,speed,t);
                direct = vecnorm(tx-rx,2,2);
                for nRx = rxCounts
                    % ULA along x. Reference each element to direct-path phase
                    % at the array center, assuming ideal common timing and CFO.
                    offsets = ((0:nRx-1)-(nRx-1)/2)*lambda/2;
                    response = @(p) pathResponse(tx,rx,p,offsets,direct,fc,f,c);
                    los = response([]);
                    echo = response(target);
                    echoResidual = removeDirect(echo,los,group,counts);
                    % Linear decomposition measures cancellation loss. The
                    % separate components are available only to the diagnostics.
                    rcs = 10^(-10/10);
                    targetRatio = pointPowerRatio(tx(1,:),rx(1,:),target(1,:),rcs);
                    clutterRatioDb = NaN; delayGapNs = NaN; dopplerGapHz = NaN;
                    coherence = NaN; residualCoherence = NaN;
                    outputSignalToClutterDb = [NaN NaN NaN];
                    if ~isempty(clutter)
                        clutterEcho = response(clutter);
                        clutterResidual = removeDirect(clutterEcho,los,group,counts);
                        % Nominal +20 dB pre-cancellation clutter-to-target ratio.
                        clutterRatioDb = 10*log10(targetRatio)+20;
                        delayGapNs = 1e9*abs(target0(1)-clutter0(1))/c;
                        dopplerGapHz = abs(target0(2)-clutter0(2))/lambda;
                        coherence = similarity(echo,clutterEcho);
                        residualCoherence = similarity(echoResidual,clutterResidual);
                        % Known-target matched filter for diagnosis only.
                        overlap = abs(echoResidual(:)'*clutterResidual(:));
                        outputSignalToClutterDb = 20*log10(norm(echoResidual,'fro')^2/overlap) ...
                            - [10 20 30];
                    end
                    % A1/B/C all use an estimated complex coefficient per
                    % symbol and antenna; no target or clutter template is fitted.
                    directResidual = removeDirect((1+0.3i)*los,los,group,counts);
                    row = row+1;
                    rows(row,:) = {scene,speed,30+speed,30,nRx,dmrs,slots,slots*slotSeconds*1e3, ...
                        max(t)-min(t),numel(t),10*log10(targetRatio),clutterRatioDb, ...
                        delayGapNs,dopplerGapHz,coherence,residualCoherence, ...
                        norm(echoResidual,'fro')^2/norm(echo,'fro')^2, ...
                        norm(directResidual,'fro')/norm(los,'fro'), ...
                        outputSignalToClutterDb(1),outputSignalToClutterDb(2),outputSignalToClutterDb(3)};
                end
            end
        end
    end
end

results = cell2table(rows,'VariableNames', ...
    {'scenario','signedSpeedDifferenceKmh','txSpeedKmh','rxSpeedKmh','rxAntennas', ...
    'dmrsSymbols','slots','windowMs','pilotSpanSeconds','pilotREs','targetToDirectDb', ...
    'clutterToDirectDb','delayGapNs','dopplerGapHz','echoCoherence', ...
    'residualEchoCoherence','targetPowerRetained','directOnlyResidualRatio', ...
    'outputSignalToClutterAt10Db','outputSignalToClutterAt20Db','outputSignalToClutterAt30Db'});
assert(row==size(rows,1) && max(results.directOnlyResidualRatio)<1e-12);
assert(all(results.targetPowerRetained>=0 & results.targetPowerRetained<=1+1e-12));
output = fullfile(root,'results','sensing-pilot-study');
if ~isfolder(output), mkdir(output); end
writetable(results,fullfile(output,'diagnostics.csv'));
disp(results(results.scenario=="C2" & results.signedSpeedDifferenceKmh==30 & ...
    results.dmrsSymbols==3, {'rxAntennas','windowMs','echoCoherence','residualEchoCoherence','targetPowerRetained'}));
end

function [tx,rx,target,clutter,targetGeometry,clutterGeometry] = trajectories(scene,speed,t)
txVelocity = [(30+speed)/3.6,0];
rxVelocity = [30/3.6,0];
tx = t*txVelocity;
rx = [40,0]+t*rxVelocity;
targetPosition = [20,15];
targetVelocity = [0,0];
if endsWith(scene,"2"), targetVelocity = [0,1.5]; end
target = targetPosition+t*targetVelocity;
targetGeometry = pathGeometry(targetPosition,targetVelocity,txVelocity,rxVelocity);
clutter = [];
clutterGeometry = [];
switch scene
    case "B1", position = [20,-40]; velocity = [0,0];
    case {"B2","B3"}, position = [22,-15]; velocity = [0,0];
    case "C1", position = [18,38]; velocity = [50/3.6,0];
    case "C2", position = [22,16]; velocity = [-55/3.6,0];
    case "C3", position = [22,15]; velocity = [30/3.6,0];
    otherwise, return
end
clutter = position+t*velocity;
clutterGeometry = pathGeometry(position,velocity,txVelocity,rxVelocity);
end

function g = pathGeometry(position,velocity,txVelocity,rxVelocity)
a = position;
b = position-[40,0];
g = [norm(a)+norm(b), dot(a/norm(a),velocity-txVelocity) + ...
    dot(b/norm(b),velocity-rxVelocity)];
end

function h = pathResponse(tx,rx,point,offsets,direct,fc,f,c)
h = zeros(size(tx,1),numel(offsets));
for i = 1:numel(offsets)
    element = rx+[offsets(i),0];
    if isempty(point)
        length = vecnorm(tx-element,2,2);
    else
        length = vecnorm(tx-point,2,2)+vecnorm(point-element,2,2);
    end
    h(:,i) = exp(-2i*pi*(fc+f).*(length-direct)/c);
end
end

function residual = removeDirect(y,a,group,counts)
residual = y;
for i = 1:size(y,2)
    perSymbol = accumarray(group,conj(a(:,i)).*y(:,i))./counts;
    residual(:,i) = y(:,i)-a(:,i).*perSymbol(group);
end
end

function ratio = pointPowerRatio(tx,rx,p,sigmaM2)
ratio = sigmaM2*sum((tx-rx).^2)/(4*pi*sum((tx-p).^2)*sum((rx-p).^2));
end

function value = similarity(a,b)
value = abs(a(:)'*b(:))/(norm(a(:))*norm(b(:)));
end
