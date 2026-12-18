function runSimpleStudy(out)
% ISAC-R-13. A slot is self-contained. Tx, propagation, and noise seeds
% match runMonoFirst, including when the second block changes its grid.
arguments
    out (1,1) string = fullfile(fileparts(mfilename('fullpath')),'results','ISAC-R-13','B-simple-20261218-0051')
end
if ~isfolder(out), mkdir(out); end
% Independent trials on unseen road geometries, then waveform controls.
for speed=[60 100]
    if speed==100
        generateBlock(out,100,1:3,4,40,17);
    end
    for road=10:12
        generateBlock(out,speed,road,2,40,1);
        generateBlock(out,speed,road,4,40,17);
    end
end
for speed=[60 100]
    generateBlock(out,speed,10:12,3,40,17);
end
% Extra weak rail and a tight clearance: robustness diagnostics.
for road=13:14
    generateBlock(out,60,road,2,40,1);
    generateBlock(out,60,road,4,40,17);
    generateBlock(out,60,road,3,40,17);
end
disp('ISAC-R-13 simple study complete');
end

function generateBlock(out,speeds,roads,dmrs,rb,first)
folder=fullfile(out,"rb"+rb+"_d"+dmrs);
if ~isfolder(folder), mkdir(folder); end
base=fileparts(mfilename('fullpath'));
original=path; cleanup=onCleanup(@()path(original));
addpath(genpath(fullfile(base,'config')),genpath(fullfile(base,'src')),fullfile(base,'fast'));
addpath(fullfile(base,'vendor','uwicore'),'-begin');
if ~isfolder(out), mkdir(out); end
% start x, y at x=48, slope, height, power change (dB)
layouts=[32 2.85 0 .60 0;32 3.55 0 .60 0;32 3.20 0 .60 0; ...
    31.6 3.065 0 .60 0;32.4 3.38 .006 .64 1;31 3.92 -.012 .70 2;31.9 3.14 -.004 .58 1; ...
    32.2 3.58 .009 .65 0;32 3.20 0 .6 -Inf; ...
    31.7 3.11 .005 .63 1;32.5 3.61 -.010 .57 -1;32 3.20 0 .60 -Inf; ...
    31.7 3.11 .005 .63 -14;32.1 2.89 -.005 .60 2];
dev=[52.4 1.82 1.5 1.5;56 2.375 1.5 1.5;60.6 2.12 1.4 -1.2];
hold=[50.32 1.68 1.49 -1.38;53.47 2.31 1.35 .83;55.89 2.17 1.57 1.56;...
    58.23 1.94 1.63 -1.78;61.07 2.54 1.43 1.22];
t=tic; slots=(first-1):31;
for speed=speeds
    c=studySettings(struct('scenes',"B2",'links',["AA" "AB"],'layouts',"front",'speeds',speed,...
        'noiseMode',"thermal",'monoReference',"data",'dmrs',dmrs,'rb',rb,'windows',32,'nCalibration',99,...
        'nEvaluation',100,'makeFigures',false,'saveExamples',false));
    c.referenceW=c.txW;
    q=table2struct(experimentPlan(c)); ia=find([q.mono]); ib=find(~[q.mono]);
    q(ia).snrDB=NaN; q(ib).snrDB=NaN;
    a=buildScenario(q(ia),c); b=buildScenario(q(ib),c);
    r=linkResources(q(ia),c);
    init=generateTx(r,0,c,1001);
    pilot=double(r.pilot(:)); nP=numel(pilot);
    data=double(r.data(init.n2+1:end)); nD=numel(data);
    index=[pilot;data(:)];
    [k,sym]=ind2sub([12*c.rb 14],index);
    freq=(k-1-6*c.rb)*c.scsHz;
    mids=(cumsum(init.lengths)-512)/init.fs; time=reshape(mids(sym),[],1);
    bins=floor((k-1)*16/(12*rb))+1;
    tbs=init.tbs;
    nd=numel(index);
    [PA,FA,NA]=pack(bins,freq,time,nP,speed,c);
    [DA,FD,ND]=pack(bins,freq,time,nd,speed,c);
    [~,~,u]=unique(sym(1:nP));
    map=sparse((1:numel(u))',u,1);
    PB=full(PA-(PA*map)*diag(1./sum(map,1))*map');
    for road=roads
        file=fullfile(folder,"v"+speed+"_r"+road+"_d"+dmrs+".mat");
        if isfile(file), continue, end
        layout=layouts(road,:);
        msg(folder,speed,road,0,toc(t));
        if road>=10
            % Cross distance, lateral offset and signed longitudinal motion.
            [xx,yy,uu]=ndgrid([50.9,55.4,58.9,62.1],[1.84,2.49],[.35,-1.32]);
            truth=repelem([xx(:),yy(:),1.52+0*xx(:),uu(:)],2,1);
            nPos=size(truth,1); n=nPos;
        elseif road<=3
            % Development first, then train and calibration. All disjoint.
            nPos=12; n=69; truth=repelem(dev,4,1);
        else
            nPos=50; n=50; truth=repelem(hold,10,1);
        end
        nTypes=3; % A pilot, A pilot+known payload, B pilot
        seeds=71231+1e5*(10000+100*road+(1:n));
        draws=arrayfun(@(z)scatteringDraw(a,c,z+99999),seeds,'UniformOutput',false);
        for i=1:n
            rail=draws{i}.rail; rail(:,1)=rail(:,1)+layout(1)-32;
            rail(:,2)=layout(2)+(rail(:,1)-48)*layout(3); rail(:,3)=layout(4);
            draws{i}.rail=rail;
            draws{i}.railGain=draws{i}.railGain*10^(layout(5)/20);
        end
        A=prepareTapBank(a,c,init,slots,draws);
        B=prepareTapBank(b,c,init,slots,draws);
        X=complex(zeros(16,4,32,n,nTypes,'single'));
        Y=complex(zeros(16,4,32,nPos,2,nTypes,'single'));
        err=zeros(2,3);
        linkCheck=nan(n,3,3);
        for i=1:n
            pair=i<=nPos;
            if pair && (i==1 || any(truth(i,:)~=truth(i-1,:)))
                for j=1:2
                    h=a; if j==2, h=b; end
                    h.reflect=false; h.p=truth(i,1:3); h.velocity=[truth(i,4) 0 0];
                    walk{j}=prepareTapBank(h,c,init,slots,draws);
                    h.velocity=[0 0 0];
                    still{j}=prepareTapBank(h,c,init,slots,draws);
                end
            end
            for m=first:32
                tap=m-first+1;
                slot=m-1; tx=generateTx(r,slot,c,seeds(i)+slot);
                ns=seeds(i)+2e9+slot;
                assert(tx.n2==init.n2 && tx.tbs==tbs);
                [pa,noiseW]=applyTapBank(tx,a,c,A,tap,i,false,ns);
                pb=applyTapBank(tx,b,c,B,tap,i,false,ns+5e4);
                xa=pa(:,:,1)+pa(:,:,3)+pa(:,:,4);
                xb=pb(:,:,1)+pb(:,:,3)+pb(:,:,4);
                if pair
                    va=applyTapBank(tx,a,c,walk{1},tap,i,true,ns);
                    sa=applyTapBank(tx,a,c,still{1},tap,i,true,ns);
                    vb=applyTapBank(tx,b,c,walk{2},tap,i,true,ns+5e4);
                    sb=applyTapBank(tx,b,c,still{2},tap,i,true,ns+5e4);
                    xa=[xa,xa+va(:,:,2),xa+sa(:,:,2)];
                    xb=[xb,xb+vb(:,:,2),xb+sb(:,:,2)];
                end
                obs=nrOFDMDemodulate(tx.carrier,[xa,xb]*tx.rms,'Nfft',1024);
                flat=reshape(obs,12*c.rb*14,[]);
                w=size(xa,2);
                ha=flat(index,1:w)./[tx.pilot(:);tx.payload(:)];
                hb=flat(pilot,w+1:end)./tx.pilot(:);
                if m==17
                    % Decode the first potential reply-window slot at B.
                    for arm=1:(1+2*pair)
                        cols=w+4*(arm-1)+(1:4);
                        zcheck=decodeLink(obs(:,:,cols),r,tx);
                        linkCheck(i,arm,:)=[zcheck.tbFail,zcheck.sci1Fail,zcheck.sci2Fail];
                    end
                end
                if i==1 && m==first
                    for j=1:2
                        z=a; val=xa; hh=ha;
                        if j==2, z=b; val=xb; hh=hb; end
                        z.p=truth(1,1:3);
                        for arm=1:3
                            z.velocity=[truth(1,4)*(arm==2) 0 0];
                            [ref,parts]=applyChannel(tx,z,c,draws{1},arm>1,ns+5e4*(j-1));
                            [~,rx]=receiveGrid(tx,ref,parts,r,z,c);
                            cols=4*arm-3:4*arm;
                            err(j,arm)=max(norm(ref-val(:,cols),'fro')/norm(ref,'fro'),...
                                norm(rx.h-hh(:,cols),'fro')/norm(rx.h,'fro'));
                        end
                    end
                    assert(max(err,[],'all')<1e-8);
                end
                rotp=exp(-2i*pi*(2*speed/3.6)*(c.fc+FA)*tx.time/c.light);
                rotd=exp(-2i*pi*(2*speed/3.6)*(c.fc+FD)*tx.time/c.light);
                z=cat(3,(PA*ha(1:nP,:)).*rotp,(DA*ha).*rotd,(PB*hb).*rotp);
                X(:,:,m,i,:)=reshape(z(:,1:4,:),16,4,1,1,3);
                if pair, Y(:,:,m,i,:,:)=reshape(z(:,5:end,:),16,4,1,1,2,3); end
            end
            if mod(i,10)==0 || i==n, msg(folder,speed,road,i,toc(t)); end
        end
        save(file+".tmp.mat",'first','rb','linkCheck','tbs','X','Y','truth','nPos','nP','nD','freq','time','FA','FD','NA','ND','PA','DA','PB',...
            'layout','road','speed','dmrs','seeds','err','noiseW','-v7');
        movefile(file+".tmp.mat",file);
        clear A B X Y walk still
    end
end
end
function [compress,fb,counts]=pack(bin,f,t,n,speed,c)
bin=bin(1:n); f=f(1:n); t=t(1:n);
counts=accumarray(bin,1); fb=accumarray(bin,f)./counts;
assert(numel(counts)==16 && all(counts>0));
rotate=exp(-2i*pi*(2*speed/3.6)*(c.fc+f)/c.light.*t);
compress=sparse(bin,(1:n)',rotate./sqrt(counts(bin)),16,n);
end
function msg(out,v,r,i,t)
fid=fopen(fullfile(out,'progress.log'),'a');
f=onCleanup(@()fclose(fid));
fprintf(fid,'%s v%d r%d %d %.1f s\n',string(datetime('now')),v,r,i,t);
end
