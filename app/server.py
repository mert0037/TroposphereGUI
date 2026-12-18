"""Local browser interface to the unchanged ART MATLAB solver."""
import sys, os, json, math, re, shutil, threading, subprocess, uuid, mimetypes
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
from datetime import datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parents[1]
# A project virtual environment supplies dependencies on other computers.
if sys.prefix == sys.base_prefix:
    sys.path.insert(0, str(ROOT / '.deps'))
import numpy as np
from scipy.io import loadmat, savemat
ART = ROOT.parent / 'ART'
RUNTIME = ROOT / 'runtime'
UPLOADS = RUNTIME / 'uploads'
UPLOADS.mkdir(parents=True, exist_ok=True)
MATLAB = Path(os.environ.get('ART_MATLAB', r'C:\Program Files\MATLAB\R2023a\bin\matlab.exe'))
PARAMS = {'STD': (17,'m'), 'SHD': (18,'m'), 'SWD': (19,'m'),
          'ZTD': (14,'m'), 'ZHD': (15,'m'), 'ZWD': (16,'m'),
          'Temperature': (26,'°C'), 'Total Pressure': (27,'hPa'), 'Water Vapor Pressure': (28,'hPa')}
LOCK = threading.RLock()
STATE = {'stations': [], 'results': [], 'source': 'No results loaded', 'atmosphere': [], 'job': None}

def validate_stations(stations):
    if not isinstance(stations, list) or not stations: raise ValueError('Load at least one station.')
    out=[]
    for s in stations:
        name=str(s['id']).strip()
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,8}',name): raise ValueError('Station ID: 1–8 letters, digits, underscores or hyphens.')
        item={'id':name, **{k:float(s[k]) for k in ('lat','lon','ellh')}}
        if not all(math.isfinite(item[k]) for k in ('lat','lon','ellh')): raise ValueError('Coordinates must be finite.')
        if not -90<item['lat']<90 or not -180<=item['lon']<=360: raise ValueError('Latitude must be between -90 and 90; longitude between -180 and 360.')
        item['lon']=(item['lon']+180)%360-180
        if name in [v['id'] for v in out]: raise ValueError('Duplicate station ID: '+name)
        out.append(item)
    return out

def read_stations(path):
    try: data=loadmat(path,simplify_cells=True)['stat']
    except NotImplementedError: raise ValueError('Save the station file in MATLAB using save(filename,"stat","-v7"). Atmospheric v7.3 files remain supported by MATLAB.')
    return validate_stations([data] if isinstance(data,dict) else list(data))

def save_stations(stations, path):
    data=np.empty((1,len(stations)),dtype=[(k,object) for k in ('id','lat','lon','ellh')])
    for i,s in enumerate(stations):
        for k in data.dtype.names: data[k][0,i]=s[k]
    savemat(path, {'stat':data})

def parse_results(paths):
    records=[]; seen={}
    for path in paths:
        for n,line in enumerate(Path(path).read_text(encoding='utf-8-sig',errors='replace').splitlines(),1):
            line=line.strip()
            if not line or line.startswith('%'): continue
            tokens=line.split()
            if len(tokens)!=29: raise ValueError(f'{Path(path).name}:{n}: expected 29 columns, found {len(tokens)}.')
            values=[v if i in (7,10) else float(v) for i,v in enumerate(tokens)]
            if not all(math.isfinite(values[i]) for i in (1,2,3,4,5,6,8,9,*range(14,29))): raise ValueError(f'{Path(path).name}:{n}: missing result values.')
            stamp=datetime(int(values[2]),1,1,tzinfo=timezone.utc)+timedelta(days=values[3]-1,hours=values[4],minutes=values[5],seconds=values[6])
            az=round(math.degrees(values[8])%360,6); el=round(math.degrees(values[9]),6)
            row={'station':values[7], 'time':stamp.isoformat(), 'az':az, 'el':el,
                 'values':{key:values[idx] for key,(idx,unit) in PARAMS.items()}}
            key=(row['station'],row['time'],az,el)
            if key in seen:
                if row!=seen[key]: raise ValueError('Conflicting duplicate results; load a consistent set of epochs.')
                continue
            seen[key]=row;records.append(row)
    if not records: raise ValueError('No ART data rows found.')
    return sorted(records,key=lambda r:(r['time'],r['station'],r['az'],r['el']))

def snapshot():
    with LOCK:
        job=dict(STATE['job']) if STATE['job'] else None
        if job:
            config_path=RUNTIME/'jobs'/job['id']/'config.json'
            if config_path.exists(): job['settings']=json.loads(config_path.read_text('utf8'))
            log=RUNTIME/'jobs'/job['id']/'matlab.log'
            job['log']=log.read_text(encoding='utf-8',errors='replace')[-12000:] if log.exists() else ''
        inspection=RUNTIME/'inspection.json'
        diagnostics=json.loads(inspection.read_text(encoding='utf-8-sig')) if inspection.exists() else {}
        return {**STATE, 'job':job, 'diagnostics':diagnostics, 'parameters':{k:v[1] for k,v in PARAMS.items()},
                'matlabAvailable':MATLAB.exists(), 'cores':os.cpu_count(), 'artAvailable':ART.exists()}

def angles(values,lo,hi):
    if not isinstance(values,list) or not 1<=len(values)<=360: raise ValueError('Enter a nonempty angle list (maximum 360).')
    vals=sorted(set(float(v) for v in values))
    if any(not math.isfinite(v) or not lo<=v<=hi for v in vals): raise ValueError(f'Angles must be between {lo} and {hi} degrees.')
    return sorted(set(round(v,6) for v in vals))

def global_nc_hours(path):
    """Recognize the legacy ECMWF classic NetCDF grid independently of its filename."""
    from scipy.io import netcdf_file
    with open(path,'rb') as stream:
        if stream.read(3)!=b'CDF': return None
    with netcdf_file(path,'r',mmap=False) as nc:
        v=nc.variables
        if not {'longitude','latitude','level','time','q','z','t'}.issubset(v):
            raise ValueError('Expected ART pressure levels: longitude, latitude, level, time, q, z, t.')
        if not (np.array_equal(v['longitude'][:],np.arange(360)) and np.array_equal(v['latitude'][:],np.arange(90,-91,-1))):
            return None
        if list(nc.dimensions)!=['longitude','latitude','level','time']:
            raise ValueError('Unexpected ART NetCDF dimension order.')
        if not v['time'].units.startswith(b'hours since 1900-01-01 00:00:00'):
            raise ValueError('Expected hours since 1900-01-01 00:00:00.')
        if v['level'].units not in (b'millibars',b'hPa',b'mbar'):
            raise ValueError('Expected pressure levels in hPa.')
        for key,unit in [('q',b'kg kg**-1'),('t',b'K'),('z',b'm**2 s**-2')]:
            field=v[key]
            if field.dimensions!=('time','level','latitude','longitude') or field.units!=unit:
                raise ValueError('Unexpected dimensions or units for '+key)
            if hasattr(field,'_FillValue') and np.any(field[:]==field._FillValue):
                raise ValueError('Missing grid values in '+key)
        return v['time'][:].tolist()

def run_job(config, stations, inputs, job):
    folder=RUNTIME/'jobs'/job['id']
    try:
        folder.mkdir(parents=True)
        for d in ('CODE','UNDULATIONS'): shutil.copytree(ART/d,folder/d)
        for name in ('run_parallel.m','run.m'): shutil.copy2(ART/name,folder/name)
        for d in ('MAT','STAT','NETCDF'): (folder/'INPUT'/d).mkdir(parents=True)
        (folder/'OUTPUT').mkdir()
        shutil.copy2(ART/'INPUT/NETCDF/readnetcdf.m',folder/'INPUT/NETCDF/readnetcdf.m')
        save_stations(stations,folder/'INPUT/STAT/stations.mat')
        for item in inputs:
            src=Path(item['path']);sub='NETCDF' if src.suffix.lower()=='.nc' else 'MAT'
            shutil.copy2(src,folder/'INPUT'/sub/src.name)
        (folder/'config.json').write_text(json.dumps(config),encoding='utf-8')
        shutil.copy2(ROOT/'src/matlab/art_web_run.m',folder/'art_web_run.m')
        # Avoid a zero-length first ray segment at an exact grid height.
        ray=folder/'CODE/raytracer.m'
        body=ray.read_bytes().replace(b'find(geomhst>=h)',b'find(geomhst>h)')
        ray.write_bytes(body)
        if config.get('batch'):
            marker=b'geomh_max = max(max(geomh(:,:,1)));'
            if marker not in body: raise ValueError('Unsupported ART top-height calculation.')
            ray.write_bytes(body.replace(marker,b'geomh_max = global_top(iep);'))
            shutil.copy2(ROOT/'src/matlab/station_batches.m',folder/'station_batches.m')
            guard=folder/'CODE/horizontal_interp.m'
            code=guard.read_bytes()
            marker=b'% determines the four surrounding grid points'
            if marker not in code: raise ValueError('Unsupported ART interpolation routine for station batches.')
            guard.write_bytes(code.replace(marker,b"assert(lati>min(geodlat) && lati<max(geodlat) && loni>=min(geodlon) && loni<max(geodlon),'Ray outside station grid');"+bytes([10])+marker))
        with LOCK: job['status']='running'
        with open(folder/'matlab.log','w',encoding='utf-8') as log:
            proc=subprocess.run([str(MATLAB),'-batch','art_web_run'],cwd=folder,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        if proc.returncode: raise ValueError('MATLAB failed. See the calculation log below.')
        records=parse_results(sorted((folder/'OUTPUT').glob('*.art')))
        from itertools import product
        expected_times={r['time'] for r in records}
        if config.get('batch'):
            import h5py
            mat_path=folder/'INPUT/MAT'/Path(inputs[0]['path']).with_suffix('.mat').name
            with h5py.File(mat_path) as source:
                if 'nc_hours' in config and source['time/val'][()].flatten().tolist()!=config['nc_hours']:
                    raise ValueError('NetCDF timestamps changed during conversion.')
                expected_times={(datetime(1900,1,1,tzinfo=timezone.utc)+timedelta(hours=float(h))).isoformat() for h in source['time/val'][()].flatten()}
        required=set(product((s['id'] for s in stations),expected_times,config['azimuths'],config['elevations']))
        actual={(r['station'],r['time'],r['az'],r['el']) for r in records}
        if actual!=required: raise ValueError('Missing or unexpected station, epoch or direction in ART output.')
        expected=len(stations)*len(config['azimuths'])*len(config['elevations'])
        epochs={r['time'] for r in records}
        if len(records)!=expected*len(epochs): raise ValueError('Output row count does not match the requested station/angle combinations.')
        with LOCK:
            STATE['results']=records;STATE['source']='Calculated locally · '+job['id'];job['status']='succeeded';job['rows']=len(records)
    except Exception as e:
        with LOCK: job['status']='failed';job['error']=str(e)
    finally:
        with LOCK:
            job['finished']=datetime.now(timezone.utc).isoformat()
        if folder.exists(): (folder/'status.json').write_text(json.dumps(job,indent=2),encoding='utf-8')

class Handler(BaseHTTPRequestHandler):
    def reply(self,obj,status=200):
        body=json.dumps(obj,ensure_ascii=False,allow_nan=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=='/api/state': return self.reply(snapshot())
        if path=='/api/stations/download': target=RUNTIME/'stations.mat'
        else:
            target=(ROOT/'app/web'/('index.html' if path=='/' else path.lstrip('/'))).resolve()
            if not target.is_relative_to(ROOT/'app/web'): return self.reply({'error':'Not found'},404)
        if not target.is_file(): return self.reply({'error':'Not found'},404)
        body=target.read_bytes();self.send_response(200);self.send_header('Content-Type',mimetypes.guess_type(target.name)[0] or 'application/octet-stream');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_POST(self):
        try:
            if self.headers.get('X-ART-Client')!='local': raise ValueError('Local application header required.')
            origin=self.headers.get('Origin')
            if origin and origin not in ('http://127.0.0.1:8765','http://localhost:8765'): raise ValueError('Origin not allowed.')
            length=int(self.headers.get('Content-Length','0'))
            if length>700*1024*1024: raise ValueError('File exceeds 512 MB per-upload limit.')
            data=json.loads(self.rfile.read(length))
            route=urlsplit(self.path).path
            with LOCK:
                if STATE['job'] and STATE['job']['status'] in ('queued','running'):
                    raise ValueError('Wait for the current calculation before changing inputs or results.')
                if route=='/api/reset':
                    STATE.update(stations=[], atmosphere=[], results=[], job=None, source='No results loaded')
                elif route=='/api/clear-results':
                    STATE.update(results=[], job=None, source='No results loaded')
                elif route=='/api/manual':
                    inputs=[{'name':p.name,'path':str(p)} for p in (ART/'INPUT/MAT').glob('AN20250801UT00STP006GRD1000RNG024.mat')]
                    if not inputs: raise ValueError('ART sample atmosphere not found. Load an atmospheric file.')
                    STATE.update(stations=[], atmosphere=inputs, results=[], job=None, source='No results loaded')
                elif route=='/api/sample':
                    STATE['stations']=read_stations(ART/'INPUT/STAT/stat.mat')
                    save_stations(STATE['stations'],RUNTIME/'stations.mat')
                    STATE['results']=parse_results(sorted((ART/'OUTPUT/sample').glob('*.art')))
                    STATE['source']='Bundled ART samples · not a new calculation'
                    STATE['atmosphere']=[{'name':p.name,'path':str(p)} for p in (ART/'INPUT/MAT').glob('*.mat')]
                elif route=='/api/full':
                    rows=parse_results(sorted((ROOT/'results/full_verification').glob('*.art')))
                    from itertools import product
                    ids=['ARTU','BADG','BAKO','BHR4','BOGT']
                    times=['2025-08-01T%02d:00:00+00:00'%hour for hour in (0,6,12,18)]
                    keys=set(product(ids,times,range(0,360,45),[3,3.3,4,5,7,10]))
                    if {(r['station'],r['time'],r['az'],r['el']) for r in rows} != keys:
                        raise ValueError('The saved five-station dataset is incomplete.')
                    STATE['stations']=read_stations(ROOT/'data/full_verification/stations.mat')
                    save_stations(STATE['stations'],RUNTIME/'stations.mat')
                    STATE['results']=rows
                    STATE['source']='Saved five-station case · ART serial calculation · 1 Aug 2025'
                    STATE['atmosphere']=[{'name':p.name,'path':str(p)} for p in (ART/'INPUT/MAT').glob('AN20250801UT00STP006GRD1000RNG024.mat')]
                elif route=='/api/verification':
                    folder=ROOT/'data/verification'
                    STATE['stations']=read_stations(folder/'stations.mat')
                    save_stations(STATE['stations'],RUNTIME/'stations.mat')
                    STATE['results']=parse_results(sorted((ROOT/'results/regional_verification').glob('*.art')))
                    STATE['source']='Verified regional calculation · ARTU only · original ART serial solver'
                    STATE['atmosphere']=[{'name':'verification_region.mat','path':str(folder/'verification_region.mat')}]
                elif route=='/api/stations':
                    stations=validate_stations(data['stations'])
                    if STATE['job'] and STATE['job']['status'] in ('queued','running'): raise ValueError('Wait for the current calculation.')
                    STATE['results']=[]; STATE['source']='Station list changed. Run a new calculation.'
                    save_stations(stations,RUNTIME/'stations.mat');STATE['stations']=stations
                elif route=='/api/upload':
                    import base64
                    name=data['name'];kind=data['kind']
                    if Path(name).name!=name or not re.fullmatch(r'[\w. -]+',name): raise ValueError('Unsupported filename.')
                    ext=Path(name).suffix.lower()
                    if ext not in {'station':['.mat'],'atmosphere':['.mat','.nc'],'results':['.art']}.get(kind,[]): raise ValueError('Unsupported file type.')
                    dest=UPLOADS/uuid.uuid4().hex;dest.mkdir();file=dest/name
                    decoded=base64.b64decode(data['content'],validate=True)
                    if len(decoded)>512*1024*1024: raise ValueError('File exceeds 512 MB per-upload limit.')
                    file.write_bytes(decoded)
                    if kind=='station':
                        stations=read_stations(file);save_stations(stations,RUNTIME/'stations.mat');STATE['stations']=stations
                    elif kind=='atmosphere':
                        if any(Path(x['name']).stem==Path(name).stem for x in STATE['atmosphere']): raise ValueError('Duplicate atmospheric basename. Load either its MAT or NetCDF version, not both.')
                        STATE.update(results=[],source='Atmosphere changed. Run MATLAB to calculate new results.')
                        STATE['atmosphere'].append({'name':name,'path':str(file)})
                    else:
                        rows=parse_results([file]);existing=[] if data.get('replace') else STATE['results']
                        combined={}
                        for r in existing+rows:
                            key=(r['station'],r['time'],r['az'],r['el'])
                            if key in combined and r!=combined[key]: raise ValueError('Conflicting duplicate epoch. Start a fresh result selection.')
                            combined[key]=r
                        STATE['results']=list(combined.values());STATE['source']='Imported ART results'
                elif route=='/api/clear-atmosphere':
                    STATE.update(atmosphere=[],results=[],source='Atmosphere cleared. Load new input and run MATLAB.')
                elif route=='/api/run':
                    if STATE['job'] and STATE['job']['status'] in ('queued','running'): raise ValueError('A calculation is already running.')
                    if not MATLAB.exists(): raise ValueError('MATLAB executable not found.')
                    stations=validate_stations(STATE['stations']);inputs=list(STATE['atmosphere'])
                    if not inputs: raise ValueError('Load atmospheric files first.')
                    config={'azimuths':angles(data['azimuths'],0,359.999999),'elevations':angles(data['elevations'],3,89.999999),'workers':int(data['workers']), 'mode':data.get('mode','serial')}
                    config['batch']=config['mode']=='serial' and len(inputs)==1 and Path(inputs[0]['path']).parent==ART/'INPUT/MAT' and Path(inputs[0]['path']).name=='AN20250801UT00STP006GRD1000RNG024.mat'
                    if len(inputs)==1 and inputs[0]['name'].lower().endswith('.nc') and config['mode']=='serial':
                        hours=global_nc_hours(inputs[0]['path'])
                        if hours is not None:
                            config.update(batch=True,nc_hours=hours)
                    if config['mode'] not in ('serial','parallel'): raise ValueError('Invalid calculation mode.')
                    if not 1<=config['workers']<=os.cpu_count(): raise ValueError('Invalid worker count.')
                    job={'id':datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6],'status':'queued','started':datetime.now(timezone.utc).isoformat()}
                    STATE.update(job=job,results=[],source='Awaiting new calculation results')
                    threading.Thread(target=run_job,args=(config,stations,inputs,job),daemon=True).start()
                elif route=='/api/shutdown':
                    if STATE['job'] and STATE['job']['status'] in ('queued','running'): raise ValueError('Wait for the active calculation before closing the server.')
                    threading.Thread(target=self.server.shutdown,daemon=True).start()
                else: raise ValueError('Unknown request.')
                if route in ('/api/sample','/api/full','/api/verification','/api/stations','/api/upload','/api/clear-atmosphere'):
                    STATE['job']=None
                if route=='/api/upload' and kind=='station':
                    STATE.update(results=[],source='Station file changed. Run MATLAB for new results.')
            self.reply(snapshot())
        except Exception as e: self.reply({'error':str(e)},400)

if __name__=='__main__':
    # Working copies stay on disk. A new server starts with empty selections.
    print('ART local interface: http://127.0.0.1:8765',flush=True)
    ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()
