function runMonoExtras(out)
% ISAC-R-13: stress-test the frozen gate on a new road and then reduce pilots.
arguments
    out (1,1) string = fullfile(fileparts(mfilename('fullpath')),'results','ISAC-R-13','B-mono-first-20261217-2023')
end
runMonoFirst(out,[60 100],6,3);
% Separate folders also isolate the steering bank if the RE counts coincide.
runMonoFirst(fullfile(out,'d2'),60,1:5,2);
disp('ISAC-R-13 extra recordings finished');
end
