function [grid,o] = receiveGrid(tx,y,parts,r,s,c)
% §5.7. Centre delay and phase have already been removed in applyChannel.
% Undo only the deterministic transmit normalization. Keep absolute gains.
stack = [y reshape(parts,size(y,1),[])];
allGrids = nrOFDMDemodulate(tx.carrier,stack*tx.rms,'Nfft',1024);
grid = allGrids(:,:,1:c.rx);
idx = double(r.pilot(:));
x = tx.pilot(:);
o.pilotCount = numel(idx);
if s.q.mono && c.monoReference~="dmrs"
    payload = r.data(tx.n2+1:end);
    idx = [idx; double(payload(:))];
    x = [x; tx.payload(:)];
end
% Weighted LS uses the known transmitted magnitude, including nonconstant QAM.
o.weight = abs(x).^2;
[k,n] = ind2sub([12*c.rb 14],idx);
o.f = (k-1-6*c.rb)*c.scsHz;
mid = cumsum(tx.lengths)-1024/2;
o.t = tx.time+reshape(mid(n),[],1)/tx.fs;
flat = reshape(allGrids,12*c.rb*14,[]);
responses = flat(idx,:)./x;
o.h = responses(:,1:c.rx);
o.parts = reshape(responses(:,c.rx+1:end),[],c.rx,4);
o.d = ones(size(o.h));
if ~s.q.mono
    for t = unique(o.t).'
        ix = o.t==t;
        g = roadState(s,t);
        delta = vecnorm(g.elements-g.tx,2,2)-norm(g.tx-g.rx);
        o.d(ix,:) = exp(-2i*pi*(c.fc+o.f(ix))*delta.'/c.light);
    end
end
o.slot = tx.slot;
assert(all(isfinite(o.h),'all'),'Nonfinite pilot response.');
assert(norm(o.h-sum(o.parts,3),'fro')<=1e-10*max(1e-20,norm(o.parts(:))), ...
    'Mismatch between received and decomposed pilot grids.');
end
