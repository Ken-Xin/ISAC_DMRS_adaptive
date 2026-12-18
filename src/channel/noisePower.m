function watts = noisePower(c,snrDB)
% Total noise in the occupied band of one receiver. ADC scaling is separate.
switch c.noiseMode
    case "thermal"
        watts = 1.380649e-23*c.temperatureK*(12*c.rb*c.scsHz)*10^(c.noiseFigureDB/10);
    case "reference"
        watts = c.referenceW*(c.lambda/(4*pi*40))^2*10^(-snrDB/10);
    case "off"
        watts = 0;
    otherwise
        error('ISAC:Noise','Unknown noise mode.');
end
end
