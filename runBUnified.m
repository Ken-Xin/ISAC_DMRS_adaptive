function runBUnified(out,speeds,links,nSlots,dmrs)
% ISAC-R-13. Generate complete, paired DM-RS observations for blind detection.
% The evaluation scenarios differ only by pedestrian contribution; no oracle
% components are passed to the detector. Time origin is the same for both cars.
arguments
    out (1,1) string
    speeds (1,:) double = [40 100 60 80]
    links (1,:) string = ["AA" "AB"]
    nSlots (1,1) double = 40
    dmrs (1,1) double = 3
end
root=fileparts(mfilename('fullpath'));
original=path; cleanup=onCleanup(@()path(original));
addpath(genpath(fullfile(root,'config')),genpath(fullfile(root,'src')),fullfile(root,'fast'));
addpath(fullfile(root,'vendor','uwicore'),'-begin');
if ~isfolder(out), mkdir(out); end
assert(ismember(nSlots,[8 16 24 32 40 60 80 100]));
for speed=speeds
    for link=links
        file=fullfile(out,link+"_"+speed+".mat");
        if isfile(file)
            meta=load(file,'nSlots','dmrs','speed','link');
            assert(meta.speed==speed && meta.link==link && meta.dmrs==dmrs && meta.nSlots==nSlots);
            continue
        end
        start=tic;
        fprintf('B2/B3 %s %d km/h\n',link,speed);
        c=studySettings(struct('scenes',"B2",'links',link,'layouts',"front",'speeds',speed, ...
            'noiseMode',"thermal",'monoReference',"dmrs",'dmrs',dmrs,'windows',nSlots, ...
            'nEvaluation',100,'nCalibration',99,'makeFigures',false,'saveExamples',false));
        c.referenceW=c.txW;
        q=table2struct(experimentPlan(c)); q.snrDB=NaN;
        s=buildScenario(q,c);
        stop=q; stop.scene="B3"; stop.labels="B3";
        s0=buildScenario(stop,c);
        assert(isequal(s0.p,s.p) && isequal(s0.velocity,[0 0 0]) && s.velocity(1)==1.5);
        pedOnly=s0; pedOnly.reflect=false;
        slots=0:nSlots-1;
        % Non-overlapping streams. Corresponding AA and AB use different receiver noise.
        nLearn=64; nDev=32; nCal=99; nTest=100;
        seeds=53179+1e5*[(0:nLearn-1)+4000 (0:nDev-1)+5000 (0:nCal-1)+6000 (0:nTest-1)+7000];
        phases=[ones(1,nLearn) 2*ones(1,nDev) 3*ones(1,nCal) 4*ones(1,nTest)];
        n=numel(seeds); r=linkResources(q,c);
        init=generateTx(r,0,c,seeds(1));
        idx=double(r.pilot(:)); [k,sym]=ind2sub([12*c.rb 14],idx);
        f=(k-1-6*c.rb)*c.scsHz;
        mids=(cumsum(init.lengths)-512)/init.fs; t0=reshape(mids(sym),[],1);
        bins=16; bin=floor((k-1)/(12*c.rb/bins))+1; counts=accumarray(bin,1);
        assert(all(counts>0) && numel(counts)==bins);
        % Project direct path over frequency per DM-RS symbol and antenna (AB).
        % Downconvert the predicted front Doppler. Do NOT erase static reflections.
        derot=exp(-2i*pi*(2*speed/3.6)*(c.fc+f)/c.light.*t0);
        compress=sparse(bin,(1:numel(k))',derot./sqrt(counts(bin)),bins,numel(k));
        if ~q.mono
            [~,~,u]=unique(sym);
            symMap=sparse((1:numel(u))',u,1);
            compress=full(compress-(compress*symMap)*diag(1./sum(symMap,1))*symMap');
        end
        % Save compressed samples for 0, B2 and B3, split into training / development /
        % calibration / locked test. P+ omitted on purely background training draws.
        X=complex(zeros(bins,c.rx,nSlots,n,'single'));
        Y=complex(zeros(bins,c.rx,nSlots,nDev+nTest,2,'single'));
        idsY=cumsum(phases==2 | phases==4);
        errs=[];
        for first=[1 97 196]
            ids=first:min(n,first+98);
            if first==1, ids=1:96; end
            if first==196, ids=196:n; end
            draws=arrayfun(@(b)scatteringDraw(s,c,b+99999),seeds(ids),'UniformOutput',false);
            bank=prepareTapBank(s,c,init,slots,draws);
            frozen=prepareTapBank(pedOnly,c,init,slots,draws);
            for j=1:numel(ids)
                i=ids(j); pair=phases(i)==2 || phases(i)==4;
                for b=1:nSlots
                    slot=b-1;
                    tx=generateTx(r,slot,c,seeds(i)+slot);
                    ns=seeds(i)+2e9+slot+5e4*(~q.mono);
                    [pieces,noiseW]=applyTapBank(tx,s,c,bank,b,j,pair,ns);
                    y=pieces(:,:,1)+pieces(:,:,3)+pieces(:,:,4);
                    if pair
                        pp=applyTapBank(tx,pedOnly,c,frozen,b,j,true,ns);
                        y=[y,y+pieces(:,:,2),y+pp(:,:,2)];
                    end
                    if i==nLearn+1 && b==1
                        for arm=1:3
                            ss=s; if arm==3, ss=s0; end
                            [ref,refParts]=applyChannel(tx,ss,c,draws{j},arm~=1,ns);
                            [~,obs]=receiveGrid(tx,ref,refParts,r,ss,c);
                            got=y(:,4*arm-3:4*arm);
                            errs(arm)=norm(ref-got,'fro')/norm(ref,'fro');
                            assert(errs(arm)<1e-8);
                            verify(:,:,arm)=obs.h;
                        end
                    end
                    grid=nrOFDMDemodulate(tx.carrier,y*tx.rms,'Nfft',1024);
                    flat=reshape(grid,12*c.rb*14,[]);
                    h=flat(idx,:)./tx.pilot(:);
                    if i==nLearn+1 && b==1
                        assert(norm(h(:)-verify(:))/norm(h(:))<1e-8);
                    end
                    h=compress*h;
                    h=h.*exp(-2i*pi*(2*speed/3.6)*(c.fc+accumarray(bin,f)./counts)/c.light*tx.time);
                    X(:,:,b,i)=h(:,1:4);
                    if pair, Y(:,:,b,idsY(i),:)=reshape(h(:,5:end),bins,4,1,1,2); end
                end
                if mod(i,20)==0 || i==n
                    logProgress(out,link,speed,i,toc(start));
                end
            end
            clear bank frozen
            if first==1
                devX=X(:,:,:,1:96); devY=Y(:,:,:,1:nDev,:);
                save(file+".tmp.mat",'devX','devY','compress','f','t0','counts','speed','link','nSlots','dmrs','errs','seeds','phases','-v7');
                movefile(file+".tmp.mat",file+".dev.mat");
                clear devX devY
            end
        end
        elapsed=toc(start);
        save(file+".tmp.mat",'X','Y','compress','f','t0','counts','speed','link','nSlots','dmrs','errs','seeds','phases','noiseW','elapsed','-v7');
        movefile(file+".tmp.mat",file);
        fprintf('Completed %s in %.1f seconds\n',file,toc(start));
    end
end
end

function logProgress(out,link,speed,i,elapsed)
fid=fopen(fullfile(out,'progress.log'),'a');
finish=onCleanup(@()fclose(fid));
fprintf(fid,'%s %s %d %d/295 %.2f s\n',string(datetime('now')),link,speed,i,elapsed);
end
