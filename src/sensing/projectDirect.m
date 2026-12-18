function out = projectDirect(h,d,timeIndex,method)
% §5.8.2. Matrix layout is (active RE,antenna). No dense projection matrix.
switch method
    case {"none","mono","monoData","ideal"}
        out = h;
    case "monoClutter"
        % d holds orthonormal stationary components for this window.
        out = h-d*(d'*h);
    case "delayLS"
        out = h;
        for j=1:size(h,2)
            dotProduct = accumarray(timeIndex,conj(d(:,j)).*h(:,j),[],@sum);
            energy = accumarray(timeIndex,abs(d(:,j)).^2);
            alpha = dotProduct./energy;
            out(:,j) = h(:,j)-d(:,j).*alpha(timeIndex);
        end
    case "spatialNull"
        assert(size(h,2)>1);
        alpha = sum(conj(d).*h,2)./sum(abs(d).^2,2);
        out = h-d.*alpha;
    case "jointProjection"
        alpha = (d(:)'*h(:))/(d(:)'*d(:));
        out = h-d*alpha;
    otherwise
        error('Unknown projection.');
end
end
