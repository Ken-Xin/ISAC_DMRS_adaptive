function [q,gamma,inside] = wallReflection(a,b,c)
% §5.4.4. Complex electric-field coefficient, applied once.
image = a;
image(2) = 18-a(2);
fraction = (9-image(2))/(b(2)-image(2));
q = image+fraction*(b-image);
inside = fraction>0 && fraction<1 && q(1)>=4 && q(1)<=c.wallEnd && q(3)>=0 && q(3)<=6;
ct = abs(a(2)-9)/norm(q-a);
kappa = 0.0462*(c.fc/1e9)^0.7822;
er = 5.24-1i*kappa/(2*pi*c.fc*8.8541878128e-12);
u = sqrt(er-1+ct^2);
if c.pol=="TE"
    gamma = (ct-u)/(ct+u);
else
    gamma = (er*ct-u)/(er*ct+u);
end
if ~inside, gamma = 0; end
end
