function art_web_run
% Adapter for isolated web jobs; the upstream ART solver is unchanged.
cfg = jsondecode(fileread('config.json'));
if strcmp(cfg.mode,'parallel')
    assert(license('test', 'Distrib_Computing_Toolbox'), ...
        'Parallel Computing Toolbox is not available. Select serial mode or enable your university toolbox license.');
end
addpath(fullfile(pwd,'INPUT','NETCDF'));
ncFiles = dir(fullfile('INPUT','NETCDF','*.nc'));
if ~isempty(ncFiles)
    % ART expects the legacy pressure-level names and packed variables.
    for k = 1:numel(ncFiles)
        info = ncinfo(fullfile(ncFiles(k).folder,ncFiles(k).name));
        names = {info.Variables.Name};
        assert(all(ismember({'longitude','latitude','level','time','q','z','t'},names)), ...
            'Unsupported NetCDF schema: expected longitude, latitude, level, time, q, z, t.');
        assert(all(cellfun(@isvarname,names)), 'Invalid NetCDF variable names.');
        for v = 1:numel(info.Variables)
            attributes = {info.Variables(v).Attributes.Name};
            attributes(strcmp(attributes,'_FillValue')) = [];
            assert(all(cellfun(@isvarname,attributes)), 'Unsupported NetCDF attribute names.');
        end
    end
    readnetcdf({ncFiles.name});
end
files = dir(fullfile('INPUT','MAT','*.mat'));
assert(~isempty(files),'No atmospheric MAT files found.');
for k = 1:numel(files)
    s = load(fullfile(files(k).folder,files(k).name));
    assert(all(isfield(s,{'longitude','latitude','level','time','q','z','t','dim'})), ...
        'Unsupported atmospheric MAT schema.');
    assert(contains(string(s.time.units),'hours since 1900-01-01'), ...
        'ART requires time in hours since 1900-01-01.');
    for field = {'q','z','t'}
        assert(all(isfield(s.(field{1}),{'val','scale_factor','add_offset'})), ...
            'ART expects packed q, z and t with scale_factor and add_offset.');
    end
    spacing = abs(double(s.latitude.val(2))-double(s.latitude.val(1)));
    assert(any(abs(spacing-[0.25,1,5])<1e-9), 'No bundled geoid for this grid resolution.');
    addpath(fullfile(pwd,'CODE'));
    workers = 1;
    if strcmp(cfg.mode,'parallel'), workers = cfg.workers; end
    % Conservative estimate for simultaneous dense arrays; not a benchmark.
    estimatedBytes = numel(s.longitude.val)*numel(s.latitude.val)* ...
        numel(calcinterpgridheights)*8*10*workers;
    [~,systemMemory] = memory;
    if isfield(cfg,'batch') && cfg.batch
        clear s
        continue
    end
    if numel(s.longitude.val)*spacing<360 || (numel(s.latitude.val)-1)*spacing<180
        points=load('INPUT/STAT/stations.mat');
        for pt=points.stat
            assert(pt.lat>min(s.latitude.val) && pt.lat<max(s.latitude.val) && ...
                mod(pt.lon,360)>=min(s.longitude.val) && mod(pt.lon,360)<max(s.longitude.val), ...
                'Station outside regional data. Load the global ART inputs.');
        end
    end
    assert(estimatedBytes < double(systemMemory.PhysicalMemory.Available)*0.8, ...
        ['Insufficient free RAM for this global grid and worker count. ', ...
        'Use a suitable regional dataset or a higher-memory computer.']);
    clear s
end
if strcmp(cfg.mode,'parallel')
    run_parallel('*.mat','stations.mat',cfg.azimuths(:)',cfg.elevations(:)',cfg.workers);
elseif isfield(cfg,'batch') && cfg.batch
    station_batches(files,cfg);
else
    run('*.mat','stations.mat',cfg.azimuths(:)',cfg.elevations(:)');
end
end
