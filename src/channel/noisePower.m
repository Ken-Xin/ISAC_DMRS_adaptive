function watts = noisePower(c)
% In-band thermal noise per receive antenna.
watts = 1.380649e-23*c.temperatureK*(12*c.rb*c.scsHz)*10^(c.noiseFigureDB/10);
end
