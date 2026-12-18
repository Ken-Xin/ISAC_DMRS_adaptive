function methods = sensingMethods(mono,c)
% The planner and both execution paths must agree on receiver count and order.
if mono
    switch c.monoReference
        case "dmrs"
            methods = "mono";
            if isfield(c,'speedClutter') && c.speedClutter
                methods = "monoClutter";
            elseif isfield(c,'compareRail') && c.compareRail
                methods = ["mono","monoClutter"];
            end
        case "data"
            methods = "monoData";
        case "both"
            methods = ["mono","monoData"];
    end
else
    methods = "jointProjection";
    if c.compareSuppression
        methods = ["none","delayLS","spatialNull","jointProjection"];
        if c.rx==1, methods(methods=="spatialNull") = []; end
    end
    if c.idealReference, methods(end+1) = "ideal"; end
end
end
