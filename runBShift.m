function runBShift(out)
% ISAC-R-13 supplementary independent full-waveform test, not part of protocol.md.
% Same 100 new draws for original rail and 10 cm outward offset. Vary target
% at 5 off-grid positions and velocities, 20 random replicates per position.
arguments
    out (1,1) string
end
root=fileparts(mfilename('fullpath'));
original=path; cleanup=onCleanup(@()path(original));
addpath(genpath(fullfile(root,'config')),genpath(fullfile(root,'src')),fullfile(root,'fast'));
addpath(fullfile(root,'vendor','uwicore'),'-begin');
speed=80; nSlots=32; link="AB"; v=speed/3.6;
meta=load(fullfile(out,'AB_80.mat'),'speed','link','dmrs','f','compress','counts','seeds','nSlots');
assert(meta.speed==speed && meta.link==link && meta.dmrs==3 && meta.nSlots>=nSlots);
c=studySettings(struct('scenes',"B2",'links',link,'layouts',"front",'speeds',speed, ...
    'noiseMode',"thermal",'monoReference',"dmrs",'dmrs',3,'windows',nSlots, ...
    'nEvaluation',100,'nCalibration',99,'makeFigures',false,'saveExamples',false));
c.referenceW=c.txW;
q=table2struct(experimentPlan(c)); q.snrDB=NaN;
s=buildScenario(q,c);
r=linkResources(q,c); slots=0:nSlots-1;
seeds=53179+1e5*(9000:9294);
assert(isempty(intersect(meta.seeds,seeds)));
init=generateTx(r,0,c,seeds(1));
idx=double(r.pilot(:)); [k,~]=ind2sub([12*c.rb 14],idx);
assert(isequal((k-1-6*c.rb)*c.scsHz,meta.f));
freq=c.fc+accumarray(floor((k-1)/30)+1,meta.f)./meta.counts;
% x, y, height and signed road velocity. No locations are given to the receiver.
plan=[48.63 1.73 1.42 -1.35;52.87 2.61 1.65 .65;55.36 2.14 1.33 -1.85; ...
      59.17 2.52 1.54 1.17;63.41 1.92 1.58 -.82];
truth=repelem(plan,20,1); shift=.10;
clock=tic;
testfile=fullfile(out,'shift_test.mat');
learnfile=fullfile(out,'shift_background.mat');
if ~isfile(testfile)
    draws=arrayfun(@(n)scatteringDraw(s,c,n+99999),seeds(1:100),'UniformOutput',false);
    bg0=prepareTapBank(s,c,init,slots,draws);
    moved=offsetDraws(draws,shift);
    bg1=prepareTapBank(s,c,init,slots,moved);
    data=complex(zeros(16,4,nSlots,100,3,2,'single'));
    err=[];
    for j=1:5
        ids=(j-1)*20+(1:20);
        human=s; human.reflect=false; human.p=plan(j,1:3); human.velocity=[plan(j,4) 0 0];
        walking=prepareTapBank(human,c,init,slots,draws(ids));
        human.velocity=[0 0 0];
        still=prepareTapBank(human,c,init,slots,draws(ids));
        for l=1:numel(ids)
            i=ids(l);
            for kslot=1:nSlots
                slot=kslot-1; tx=generateTx(r,slot,c,seeds(i)+slot);
                ns=seeds(i)+2e9+slot+5e4;
                p=applyTapBank(tx,s,c,bg0,kslot,i,false,ns);
                b0=p(:,:,1)+p(:,:,3)+p(:,:,4);
                p=applyTapBank(tx,s,c,bg1,kslot,i,false,ns);
                b1=p(:,:,1)+p(:,:,3)+p(:,:,4);
                p=applyTapBank(tx,human,c,walking,kslot,l,true,ns); w=p(:,:,2);
                p=applyTapBank(tx,human,c,still,kslot,l,true,ns); z=p(:,:,2);
                y=[b0,b0+w,b0+z,b1,b1+w,b1+z];
                if l==1 && kslot==1
                    test=human; test.reflect=true; test.velocity=[plan(j,4) 0 0];
                    ref=applyChannel(tx,test,c,moved{i},true,ns);
                    err(j,1)=norm(ref-b1-w,'fro')/norm(ref,'fro');
                    test.velocity=[0 0 0];
                    ref=applyChannel(tx,test,c,draws{i},true,ns);
                    err(j,2)=norm(ref-b0-z,'fro')/norm(ref,'fro');
                    assert(all(err(j,:)<1e-8));
                end
                h=compressObservation(tx,y,idx,meta.compress,c,freq,v);
                data(:,:,kslot,i,:,:)=reshape(h,16,4,1,1,3,2);
            end
        end
        tick(out,'test',i,toc(clock));
    end
    save(testfile+".tmp.mat",'data','truth','err','seeds','shift','speed','-v7');
    movefile(testfile+".tmp.mat",testfile);
    clear bg0 bg1 data
end
if isfile(learnfile), return, end
background=complex(zeros(16,4,nSlots,195,'single'));
for first=[1 97]
    ids=first:min(first+95,195); if first==97, ids=97:195; end
    dr=arrayfun(@(n)scatteringDraw(s,c,n+99999),seeds(100+ids),'UniformOutput',false);
    batch=prepareTapBank(s,c,init,slots,offsetDraws(dr,shift));
    for j=1:numel(ids)
        i=ids(j);
        for kslot=1:nSlots
            slot=kslot-1; tx=generateTx(r,slot,c,seeds(100+i)+slot);
            p=applyTapBank(tx,s,c,batch,kslot,j,false,seeds(100+i)+2e9+slot+5e4);
            y=p(:,:,1)+p(:,:,3)+p(:,:,4);
            background(:,:,kslot,i)=compressObservation(tx,y,idx,meta.compress,c,freq,v);
        end
        if mod(i,20)==0 || i==195, tick(out,'learn',i,toc(clock)); end
    end
    clear batch
end
save(learnfile+".tmp.mat",'background','seeds','shift','speed','-v7');
movefile(learnfile+".tmp.mat",learnfile);
end
function moved=offsetDraws(draws,shift)
moved=draws;
for k=1:numel(draws)
    moved{k}.rail(:,2)=draws{k}.rail(:,2)+shift;
end
end
function h=compressObservation(tx,y,idx,compress,c,freq,v)
grid=nrOFDMDemodulate(tx.carrier,y*tx.rms,'Nfft',1024);
flat=reshape(grid,12*c.rb*14,[]);
h=compress*(flat(idx,:)./tx.pilot(:));
h=h.*exp(-2i*pi*2*v*freq/c.light*tx.time);
end
function tick(out,label,i,t)
fid=fopen(fullfile(out,'shift.log'),'a');
finish=onCleanup(@()fclose(fid));
fprintf(fid,'%s %s %d %.2f s\n',string(datetime('now')),label,i,t);
end
