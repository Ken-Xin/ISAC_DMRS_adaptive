function truth = pathTruth(s,t,c,z,present,allElements)
% §5.3. Differentiation at the same path index keeps a hidden face from
% changing the derivative of its neighbours. Only the evaluator receives this.
dt = 1e-5;
g = roadState(s,t);
before = roadState(s,t-dt);
after = roadState(s,t+dt);
truth.time = t;
truth.state = g;
truth.centre = atReceiver(g.rx,before.rx,after.rx);
if allElements
    for m=1:c.rx
        truth.element(m) = atReceiver(g.elements(m,:),before.elements(m,:),after.elements(m,:));
    end
end
    function r = atReceiver(b,b0,b1)
        r = tracePaths(g,b,s,c,z,present);
        pre = tracePaths(before,b0,s,c,z,present);
        post = tracePaths(after,b1,s,c,z,present);
        r.hz = -(post.relative-pre.relative)/(2*dt*c.lambda);
        r.absoluteHz = -(post.length-pre.length)/(2*dt*c.lambda);
        d = r.pos-b;
        r.u = (d*g.left.')./max(vecnorm(d,2,2),eps);
    end
end
