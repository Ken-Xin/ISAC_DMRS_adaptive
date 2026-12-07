function summary = runCommunicationBaseline
% Run one UWICORE Highway-LOS point and save the measured TB CRC results.

projectDir = fileparts(mfilename('fullpath'));
vendorDir = fullfile(projectDir, 'vendor', 'uwicore');
upstreamRevision = "8c2f55fd0c86878d15b97d9255b8dd3bab725e1a";
originalSource = fullfile(vendorDir, 'NRV2XSL-LinkLevelSimulator.m');
assert(isfile(originalSource), 'UWICORE is missing. See the README for setup.');
[gitStatus, revision] = system(['git -C ' shellQuote(vendorDir) ' rev-parse HEAD']);
assert(gitStatus == 0 && strcmp(strtrim(revision), upstreamRevision), ...
    'Check out the UWICORE revision specified in the README.');
[gitStatus, changes] = system(['git -C ' shellQuote(vendorDir) ' status --porcelain --untracked-files=no']);
assert(gitStatus == 0 && isempty(strtrim(changes)), 'UWICORE has local changes.');

toolbox = ver('5g');
assert(~isempty(toolbox), '5G Toolbox is required.');
carrier = nrCarrierConfig;
txGrid = nrResourceGrid(carrier);
txGrid(1,1) = 1 + 1i;
rxGrid = nrOFDMDemodulate(carrier, nrOFDMModulate(carrier, txGrid));
ofdmError = max(abs(rxGrid(:) - txGrid(:)));
assert(ofdmError < 1e-10, 'The OFDM round trip exceeded the error tolerance.');
fprintf('MATLAB %s, 5G Toolbox %s, OFDM max error %.3g\n', ...
    version('-release'), toolbox.Version, ofdmError);

channel = 'Highway-LOS';
dopplerHz = 383;
mcsIndex = 10;
scsKHz = 30;
dmrsSymbols = 3;
subchannels = 4;
snrDb = 8;
frames = 20;
seed = 0;

% Change only the experiment size, SNR, execution mode and result collection.
% The transmit, channel, synchronization and decoding operations are upstream.
temporaryDir = tempname;
mkdir(temporaryDir);
previousPath = path;
cleanup = onCleanup(@() cleanUp(previousPath, temporaryDir));
source = fileread(originalSource);
source = replaceOne(source, ...
    'function LinkLevelSimulator_V8(InputDopplerShift,MCSIndex,SCS,DMRS,InputChannelModel,NumSubchannels)', ...
    'function [TB_BLER,tbCRCError,TBS_out] = uwicoreBaseline(InputDopplerShift,MCSIndex,SCS,DMRS,InputChannelModel,NumSubchannels)');
source = replaceOne(source, 'close all', '');
source = replaceOne(source, 'simParameters.NFrames = 1;', ...
    sprintf('simParameters.NFrames = %d;', frames));
source = replaceOne(source, 'if simParameters.DebugSimulation', ...
    sprintf('simParameters.SNRIn = %.17g;\n\nif simParameters.DebugSimulation', snrDb));
source = replaceOne(source, 'parfor snrIdx = 1:numel(simParameters.SNRIn)', ...
    'for snrIdx = 1:numel(simParameters.SNRIn)');
source = replaceOne(source, "rng('default');", sprintf("rng(%d,'twister');", seed));
slotCount = 'NSlots = simLocal.NFrames * carrier.SlotsPerFrame / carrier.SlotsPerSubframe;';
source = replaceOne(source, slotCount, ...
    sprintf('%s\n    tbCRCError = false(NSlots,1);', slotCount));
source = replaceOne(source, '        TB_BLER(snrIdx) = TB_BLER(snrIdx) + TBerr;', ...
    sprintf('        tbCRCError(nslot+1) = logical(TBerr);\n        TB_BLER(snrIdx) = TB_BLER(snrIdx) + TBerr;'));
source = replaceOne(source, '%% Results', '%% Results (plots omitted by baseline runner)');
source = replaceOne(source, 'if ~simParameters.DebugSimulation', ...
    'if false % The caller saves the metrics.');
writelines(string(source), fullfile(temporaryDir, 'uwicoreBaseline.m'));
addpath(vendorDir, temporaryDir);

fprintf('Running %s, %d Hz doppler, MCS %d, %d kHz SCS, %d DM-RS, %g dB SNR\n', ...
    channel, dopplerHz, mcsIndex, scsKHz, dmrsSymbols, snrDb);
[bler, crcError, transportBlockBits] = uwicoreBaseline( ...
    dopplerHz, mcsIndex, scsKHz, dmrsSymbols, channel, subchannels);
assert(~isempty(crcError) && bler == mean(crcError), ...
    'UWICORE BLER does not match the per-block CRC outcomes.');

summary = struct('matlabRelease', version('-release'), 'toolboxVersion', toolbox.Version, ...
    'ofdmMaxError', ofdmError, 'uwicoreRevision', upstreamRevision, ...
    'channel', channel, 'dopplerHz', dopplerHz, 'mcsIndex', mcsIndex, ...
    'scsKHz', scsKHz, 'dmrsSymbols', dmrsSymbols, 'subchannels', subchannels, ...
    'snrDb', snrDb, 'frames', frames, 'seed', seed, ...
    'transportBlockBits', transportBlockBits, 'transportBlocks', numel(crcError), ...
    'crcFailures', nnz(crcError), 'tbBler', bler);
resultsDir = fullfile(projectDir, 'results', 'communication-baseline');
if ~isfolder(resultsDir)
    mkdir(resultsDir);
end
writetable(table((0:numel(crcError)-1)', crcError, ...
    'VariableNames', {'slot', 'tbCrcError'}), fullfile(resultsDir, 'crc.csv'));
writelines(jsonencode(summary, 'PrettyPrint', true), fullfile(resultsDir, 'summary.json'));
fprintf('TB CRC failures: %d/%d; TB-BLER: %.6f\n', ...
    summary.crcFailures, summary.transportBlocks, summary.tbBler);
end

function updated = replaceOne(source, oldText, newText)
assert(isscalar(strfind(source, oldText)), 'Unexpected UWICORE source: %s', oldText);
updated = strrep(source, oldText, newText);
end

function quoted = shellQuote(value)
quote = char(39);
quoted = [quote strrep(value, quote, [quote char(92) quote quote]) quote];
end

function cleanUp(previousPath, temporaryDir)
path(previousPath);
rmdir(temporaryDir, 's');
end
