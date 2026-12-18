"""Compare a completed ART NetCDF job to the bundled 2025-08-01 reference."""
import sys, json, hashlib, itertools, csv
from pathlib import Path
import numpy as np
import h5py
from scipy.io import netcdf_file
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'app'))
import server
job=root/'runtime/jobs'/sys.argv[1]
nc,=(job/'INPUT/NETCDF').glob('*.nc')
mat=job/'INPUT/MAT'/nc.with_suffix('.mat').name
ref=server.ART/'INPUT/MAT/AN20250801UT00STP006GRD1000RNG024.mat'
def check(ok,message):
    if not ok: raise ValueError(message)
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
check(digest(nc)==digest(server.ART/'INPUT/NETCDF'/nc.name),'Upload differs from source')
with netcdf_file(nc,'r',mmap=False) as raw,h5py.File(mat) as converted,h5py.File(ref) as reference:
    for key in ['longitude','latitude','level','time','q','z','t']:
        field=raw.variables[key]
        values=field[:]
        for obj in [converted,reference]:
            stored=obj[key+'/val'][()]
            if values.ndim==1:stored=stored.flatten()
            check(np.array_equal(values,stored),key+' data mismatch')
            check(''.join(map(chr,obj[key+'/units'][()].flatten()))==field.units.decode(),key+' units mismatch')
            if key in ['q','z','t']:
                for attr in ('add_offset','scale_factor'):
                    check(obj[key+'/'+attr][()].item()==getattr(field,attr),key+' '+attr)
    print('NetCDF, converted MAT and reference MAT match: coordinates, time, levels, packed fields, units, scales and offsets.',flush=True)
if '--input-only' in sys.argv:sys.exit()
def rows(directory):
    return {(r['station'],r['time'],r['az'],r['el']):r['values'] for r in server.parse_results(sorted(directory.glob('*.art')))}
actual=rows(job/'OUTPUT')
baseline=rows(root/'results/full_verification')
expected=set(itertools.product(['ARTU','BADG','BAKO','BHR4','BOGT'],['2025-08-01T%02d:00:00+00:00'%h for h in (0,6,12,18)],range(0,360,45),[3,3.3,4,5,7,10]))
check(actual.keys()==baseline.keys()==expected,'Coverage mismatch')
check(sum(1 for f in (job/'OUTPUT').glob('*.art') for line in f.read_bytes().splitlines() if line.strip() and not line.lstrip().startswith(b'%'))==960,'Duplicate rows')
diff={k:max(abs(actual[i][k]-baseline[i][k]) for i in actual) for k in server.PARAMS}
print(diff)
check(not any(diff.values()),'Results differ')
with (job/'comparison.csv').open('w',newline='',encoding='utf-8-sig') as f:
    writer=csv.writer(f)
    writer.writerow(['station','UTC','azimuth_deg','elevation_deg',*[k+'_'+v[1] for k,v in server.PARAMS.items()],'max_delay_difference_m'])
    for i in sorted(actual):
        writer.writerow([*i,*[actual[i][k] for k in server.PARAMS],max(abs(actual[i][k]-baseline[i][k]) for k in ['ZTD','ZHD','ZWD','STD','SHD','SWD'])])
(job/'validation.json').write_text(json.dumps(dict(job=job.name,sha256=digest(nc),records=len(actual),max_absolute_differences=diff),indent=2))
