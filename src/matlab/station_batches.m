function station_batches(files,cfg)
stations=load('INPUT/STAT/stations.mat');
addpath('CODE');
for f=1:numel(files)
    src=load(fullfile(files(f).folder,files(f).name));
    x=double(src.longitude.val); y=double(src.latitude.val);
    assert(isequal(x(:),(0:359)') && isequal(y(:),(90:-1:-90)'), 'Station batches require the global 1-degree ART grid.');
    % ART chooses the standard-atmosphere join from the entire source grid.
    egm=load('UNDULATIONS/EGM2008_World_1x1.mat');
    global_top=zeros(numel(src.time.val),1);
    for ep=1:numel(global_top)
        z=double(src.z.val(:,:,1,ep)).*src.z.scale_factor+src.z.add_offset;
        for j=1:numel(y)
            heights=geopot2geomh(z(:,j),src.latitude.val(j))+egm.geoid_grid(j,:)';
            global_top(ep)=max(global_top(ep),max(heights));
        end
    end
    for i=1:numel(stations.stat)
        stat=stations.stat(i);
        lat=stat.lat; lon=mod(stat.lon,360);
        assert(abs(lat)<75,'Station too close to the pole for regional processing.');
        span=ceil(asind(sind(12)/cosd(lat)))+2;
        assert(lon-span>=0 && lon+span<=359,'Station region crosses the longitude seam. Use global mode.');
        ix=find(abs(x-lon)<=span); iy=find(abs(y-lat)<=14);
        [~,mem]=memory;
        bytes=numel(ix)*numel(iy)*numel(calcinterpgridheights)*8*10;
        assert(bytes<0.8*double(mem.PhysicalMemory.Available),'Insufficient RAM for station region.');
        a=src; a.global_top=global_top;
        a.longitude.val=x(ix); a.latitude.val=y(iy);
        a.dim(1).length=numel(ix);a.dim(2).length=numel(iy);
        for key={'q','z','t'}
            a.(key{1}).val=src.(key{1}).val(ix,iy,:,:);
        end
        name=sprintf('part_%03d_%03d.mat',f,i);
        save(fullfile('INPUT','MAT',name),'-struct','a');
        save('INPUT/STAT/current.mat','stat');
        fprintf('Station %d of %d: %s\n',i,numel(stations.stat),stat.id);
        raytracer(name,'current.mat',cfg.azimuths(:)',cfg.elevations(:)');
    end
end
end
