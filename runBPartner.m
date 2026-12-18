function runBPartner(out)
% AA companion to the independent 80 km/h test. Same target draws and TBs,
% independent front-end noise. Original (unshifted) guardrail only.
arguments
    out (1,1) string
end
dest=fullfile(out,'partner_test.mat');
if isfile(dest), return, end
root=fileparts(mfilename('fullpath'));
original=path; cleanup=onCleanup(@()path(original));
addpath(genpath(fullfile(root,'config')),genpath(fullfile(root,'src')),fullfile(root,'fast'));
addpath(fullfile(root,'vendor','uwicore'),'-begin');
meta=load(fullfile(out,'AA_80.mat'),'compress','counts','f','speed','seeds','dmrs','link');
pair=load(fullfile(out,'shift_test.mat'),'truth','seeds','speed');
seeds=pair.seeds(1:100); truth=pair.truth; speed=pair.speed;
assert(speed==80 && meta.speed==speed && meta.link=="AA" && meta.dmrs==3 && isempty(intersect(seeds,meta.seeds)));
c=studySettings(struct('scenes',"B2",'links',"AA",'layouts',"front",'speeds',speed, ...
    'noiseMode',"thermal",'monoReference',"dmrs",'dmrs',3,'windows',32, ...
    'nEvaluation',100,'nCalibration',99,'makeFigures',false,'saveExamples',false));
c.referenceW=c.txW;
q=table2struct(experimentPlan(c)); q.snrDB=NaN;
s=buildScenario(q,c);
r=linkResources(q,c);
init=generateTx(r,0,c,seeds(1)); idx=double(r.pilot(:));
[k,~]=ind2sub([12*c.rb 14],idx);
assert(isequal((k-1-6*c.rb)*c.scsHz,meta.f));
freq=c.fc+accumarray(floor((k-1)/30)+1,meta.f)./meta.counts;
draws=arrayfun(@(n)scatteringDraw(s,c,n+99999),seeds,'UniformOutput',false);
t=tic;
bank=prepareTapBank(s,c,init,0:31,draws);
data=complex(zeros(16,4,32,100,3,'single'));
err=zeros(5,2);
for j=1:5
    ids=(j-1)*20+(1:20);
    plan=truth(ids(1),:);
    assert(all(truth(ids,:)==plan,'all'));
    human=s; human.reflect=false; human.p=plan(1:3); human.velocity=[plan(4) 0 0];
    walk=prepareTapBank(human,c,init,0:31,draws(ids));
    human.velocity=[0 0 0];
    stop=prepareTapBank(human,c,init,0:31,draws(ids));
    for l=1:20
        i=ids(l);
        for b=1:32
            slot=b-1; ns=seeds(i)+2e9+slot;
            tx=generateTx(r,slot,c,seeds(i)+slot);
            p=applyTapBank(tx,s,c,bank,b,i,false,ns);
            bg=p(:,:,1)+p(:,:,3)+p(:,:,4);
            p=applyTapBank(tx,human,c,walk,b,l,true,ns); w=p(:,:,2);
            p=applyTapBank(tx,human,c,stop,b,l,true,ns); z=p(:,:,2);
            y=[bg,bg+w,bg+z];
            if l==1 && b==1
                test=human; test.reflect=true;
                ref=applyChannel(tx,test,c,draws{i},true,ns);
                err(j,1)=norm(ref-bg-z,'fro')/norm(ref,'fro');
                test.velocity=[plan(4) 0 0];
                ref=applyChannel(tx,test,c,draws{i},true,ns);
                err(j,2)=norm(ref-bg-w,'fro')/norm(ref,'fro');
                assert(all(err(j,:)<1e-8));
            end
            grid=nrOFDMDemodulate(tx.carrier,y*tx.rms,'Nfft',1024);
            flat=reshape(grid,12*c.rb*14,[]);
            h=meta.compress*(flat(idx,:)./tx.pilot(:));
            h=h.*exp(-2i*pi*2*(speed/3.6)*freq/c.light*tx.time);
            data(:,:,b,i,:)=reshape(h,16,4,1,1,3);
        end
    end
    fid=fopen(fullfile(out,'partner.log'),'a');
    fprintf(fid,'%s AA %d %.2f s\n',string(datetime('now')),i,toc(t));
    fclose(fid);
end
save(dest+".tmp.mat",'data','truth','err','seeds','speed','-v7');
movefile(dest+".tmp.mat",dest);
end
