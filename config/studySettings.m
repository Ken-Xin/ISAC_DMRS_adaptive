function c = studySettings(options)
c = common();
assert(isstruct(options) && isscalar(options));
for field = string(fieldnames(options)).'
    assert(isfield(c,field),'Unknown option: %s',field);
    assert(~ismember(field,["release","scsHz","fc","light","lambda","slot","mcs"]), ...
        'This study fixes %s.',field);
    v = options.(field);
    if isstring(c.(field)), v = string(v); end
    if islogical(c.(field)), assert(islogical(v) && isscalar(v)); end
    c.(field) = v;
end
for field = ["scenes","links","layouts","speeds","snrDB","windows","dmrs","background"]
    c.(field) = unique(reshape(c.(field),1,[]),'stable');
end
for field = ["lengthGrid","dopplerGrid","directionGrid","snrDB","windows","dmrs"]
    validateattributes(c.(field),{'numeric'},{'real','finite','nonempty','row'});
end
for field = ["nCalibration","nEvaluation","hopSlots","spacing","rb","rx","vehiclePoints","railN"]
    validateattributes(c.(field),{'numeric'},{'scalar','integer','positive'});
end
for field = ["lengthGrid","dopplerGrid","directionGrid"]
    assert(all(diff(c.(field))>0),'Search grids must be strictly increasing.');
end
assert(all(abs(c.directionGrid)<=1) && all(c.lengthGrid>=0));
validScenes = ["A"+(1:3) "B"+(1:4) "C"+(1:4) "D"+(1:5) "E"+(1:4) "F"+(1:2) "G"+(1:4)];
assert(all(ismember(c.scenes,validScenes)) && all(ismember(c.speeds,[0 30 40 50 60 70 80 100])));
assert(all(ismember(c.links,["AB","BA","AA","BB"])));
assert(all(ismember(c.layouts,["front","between","opposing"])));
assert(all(ismember(c.background,["full","reflection","shadow","none"])));
assert(ismember(c.rb,[20 30 40]) && ismember(c.rx,[1 2 4]));
assert(ismember(c.spacing,[1 2 4]) && all(ismember(c.dmrs,2:4)));
assert(all(ismember(c.windows,[1 8 16 24 32 40 60 80 100])));
assert(ismember(c.vehiclePoints,[1 5]) && ismember(c.railN,[4096 8192]));
assert(isscalar(c.pol) && ismember(c.pol,["TE","TM"]));
assert(isscalar(c.noiseMode) && ismember(c.noiseMode,["reference","thermal","off"]));
assert(isscalar(c.monoReference) && ismember(c.monoReference,["data","dmrs","both"]));
validateattributes(c.temperatureK,{'numeric'},{'scalar','real','finite','positive'});
validateattributes(c.noiseFigureDB,{'numeric'},{'scalar','real','finite','nonnegative'});
validateattributes(c.refinePeaks,{'numeric'},{'scalar','integer','positive','finite'});
validateattributes(c.refineHz,{'numeric'},{'scalar','real','finite','nonnegative'});
assert(isscalar(c.pfa) && c.pfa>0 && c.pfa<1);
if c.rankCorrection
    assert((c.nCalibration+1)*c.pfa>=1,'ISAC:CalibrationSize', ...
        'Increase nCalibration to at least ceil(1/pfa)-1.');
end
assert(isscalar(c.seed) && mod(c.seed,1)==0 && c.seed>=0 && c.seed<1e8);
assert(max(c.nEvaluation,c.nCalibration)<=10000);
validateattributes(c.energySlots,{'numeric'},{'scalar','real','finite','nonnegative'});
assert(c.energySlots==0 || (~c.timeline && isscalar(c.windows)), ...
    'Use a single window length without timeline for a fixed-energy contrast.');
assert(c.shadowDB>=0 && c.txW>0 && c.wallEnd>4 && c.approachEndY<6.5);
assert(c.matchM>0 && c.matchHz>0 && c.matchU>0 && c.minEnergyRatio>0);
if c.noiseMode~="reference"
    assert(isscalar(c.snrDB),'Use a single SNR placeholder for thermal or noiseless trials.');
end
end
