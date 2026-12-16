function appendRows(file,rows)
if isempty(rows), return, end
if isfile(file)
    writetable(rows,file,'WriteMode','append','WriteVariableNames',false);
else
    writetable(rows,file);
end
end
