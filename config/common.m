function c = common(rb,dmrs)
c.rb = rb;
c.dmrs = dmrs;
c.light = 299792458;
c.fc = 5.9e9;
c.lambda = c.light/c.fc;
c.scsHz = 30000;
c.slot = 0.0005;
c.mcs = 10;
c.txW = 1;                  % power of one active slot at the reference level
c.noiseFigureDB = 7;
c.temperatureK = 290;
c.rx = 4;
c.railN = 4096;
c.railDB = 20;
end
