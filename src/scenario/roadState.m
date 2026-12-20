function g = roadState(s,t)
g.tx = [0 0 1.6]+t*s.v;
g.rx = g.tx + [40*(~s.mono) 0 0];
g.elements = g.rx+s.offset*[0 1 0];
g.p = s.p+t*s.velocity;
end
