function s = buildScenario(q,c)
% §3. All times in seconds from the start of one drive.
id = char(q.scene);
factory = str2func(id(1));
items = factory(c);
s = items([items.id]==q.scene);
s.group = string(id(1));
s.q = q;
s.a0 = [80*(q.layout=="between") 0 1.6];
s.b0 = [40 0 1.6];
v = q.speed/3.6;
s.va = [v 0 0];
s.vb = s.va;
s.yawB = 0;
s.duration = c.driveSeconds;
s.deadline = NaN;
s.events = struct;
switch q.scene
    case {"A3","C4"}
        s.duration = (6.5-c.approachEndY)/1.5;
    case {"B4","D5"}
        lastY = -5.625;
        if q.scene=="D5", lastY = -9.75; end
        s.duration = (s.p(2)-lastY)/1.5;
        s.events.laneCentre = s.p(2)/1.5;
    case {"E1","E2","E3","E4"}
        s.b0 = [80 -3.25 1.6];
        s.vb = [-v 0 0];
        s.yawB = pi;
        s.events.carsPass = 80/(2*v);
        s.events.bPassesP = (80-s.p(1))/(v+1.5);
        s.deadline = s.events.bPassesP;
        s.duration = max(s.events.carsPass,s.deadline)+c.afterPass;
    case {"F1","F2"}
        s.events.turnStart = [6.5 3.25]/(10/3.6);
        if q.scene=="F1", s.events.turnStart = s.events.turnStart(1); end
        s.events.turnEnd = s.events.turnStart+7.5*pi/2/(10/3.6);
        s.duration = max(s.events.turnEnd)+c.afterTurn;
    case "G1"
        s.events.G123 = [0 1.5 3];
        s.duration = 3;
    case "G4"
        s.events.frontArrives = 29.5/v;
        s.events.laneEdge = 3.275/1.5;
        s.deadline = min(s.events.frontArrives,s.events.laneEdge);
        s.duration = s.deadline+c.afterDeadline;
end
s.reflect = ismember(q.background,["full","reflection"]);
s.shadow = ismember(q.background,["full","shadow"]);
s.offset = ((1:c.rx)'-(c.rx+1)/2)*c.lambda/2;
end
