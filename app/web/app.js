let state=null, land=null, lastJobStatus=null;
const $=id=>document.getElementById(id);
const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function notice(message,error=false){$('notice').textContent=message;$('notice').classList.toggle('error',error);}
async function api(path,data){const r=await fetch('/api/'+path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-ART-Client':'local'},body:JSON.stringify(data)});const v=await r.json();if(!r.ok)throw Error(v.error||'Request failed');if(path!=='state')$('latestPlot').replaceChildren();
 if(!state && v.job)lastJobStatus=v.job.status;
 state=v;render();return v;}
async function act(fn){try{await fn();}catch(e){notice(e.message,true);}}
function options(id,values){const old=$(id).value;$(id).replaceChildren(...values.map(v=>new Option(v,v)));if(values.map(String).includes(old))$(id).value=old;}
function render(){
 refreshCounts();
 $('engine').textContent=state.matlabAvailable?'● MATLAB installed':'○ MATLAB not found';$('workers').max=state.cores;
 $('stationCount').textContent=state.stations.length+' stations loaded';
 $('stations').innerHTML=state.stations.map(s=>`<div class="station-row"><b>${esc(s.id)}</b><span>${s.lat.toFixed(4)}°, ${s.lon.toFixed(4)}° · ${s.ellh.toFixed(2)} m</span></div>`).join('');
 $('atmosphereList').innerHTML=state.atmosphere.map(f=>`<li>${esc(f.name)}</li>`).join('')||'<li>No atmospheric files selected</li>';
 options('station',[...new Set(state.results.map(r=>r.station))].sort());options('parameter',Object.keys(state.parameters));updateAngles();drawMap();
 $('provenance').textContent=state.source;$('overview').textContent=state.results.length?'Loaded observation records':'No results loaded';
 const epochs=[...new Set(state.results.map(r=>r.time))].sort();
 $('stats').innerHTML=`<div><strong>${state.results.length}</strong><span>records</span></div><div><strong>${epochs.length}</strong><span>epochs</span></div><div><strong>${new Set(state.results.map(r=>r.station)).size}</strong><span>stations</span></div>`;
 $('rows').innerHTML=state.results.slice(0,50).map(r=>`<tr><td>${esc(r.time.replace('T',' ').replace('+00:00',''))}</td><td>${esc(r.station)}</td><td>${r.el}°</td><td>${r.az}°</td><td>${r.values.ZWD.toFixed(4)}</td><td>${r.values.SWD.toFixed(4)}</td></tr>`).join('');
 const j=state.job; $('run').disabled=!!j&&['queued','running'].includes(j.status);
 const busy=$('run').disabled;
 for(const id of ['reset','manual','full','sample','verification','clearAtmosphere'])$(id).disabled=busy;
 $('clearResults').disabled=busy||(!j&&!state.results.length);
 $('downloadStations').hidden=!state.stations.length;
 $('plot').disabled=!state.results.length;
 if(!j){lastJobStatus=null;$('jobStatus').textContent='No calculation started';$('log').textContent='MATLAB messages will appear here.';}
 if(j){$('jobStatus').textContent=j.status.toUpperCase()+' · '+j.id;$('log').textContent=(j.error?j.error+'\n':'')+(j.log||'Preparing isolated calculation folder…');
 if(j.status!==lastJobStatus&&j.status==='succeeded'){notice('Calculation completed. '+j.rows+' result records are ready in Output & Plots.');alert('Calculation completed. Results are ready.');}
 if(j.status!==lastJobStatus&&j.status==='failed')notice(j.error,true);lastJobStatus=j.status;}
}
function updateAngles(){const rows=state.results.filter(r=>r.station===$('station').value);options('elevation',[...new Set(rows.map(r=>r.el))].sort((a,b)=>a-b));updateAzimuth();$('directions').hidden=!['STD','SHD','SWD'].includes($('parameter').value);}
function updateAzimuth(){const rows=state.results.filter(r=>r.station===$('station').value&&r.el===Number($('elevation').value));options('azimuth',['All azimuths',...[...new Set(rows.map(r=>r.az))].sort((a,b)=>a-b)]);}
function drawMap(){if(!state)return;const project=([lon,lat])=>[(lon+180)/360*1000,(90-lat)/180*450];let svg='';for(let lon=-180;lon<=180;lon+=30){const x=project([lon,0])[0];svg+=`<line class="gridline" x1="${x}" x2="${x}" y1="0" y2="450"/>`;}for(let lat=-60;lat<=60;lat+=30){const y=project([0,lat])[1];svg+=`<line class="gridline" x1="0" x2="1000" y1="${y}" y2="${y}"/>`;}
 if(land)for(const f of land.features){let polys=f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates;for(const poly of polys){const d=poly.map(ring=>ring.map((p,i)=>(i?'L':'M')+project(p).join(',')).join(' ')+'Z').join(' ');svg+=`<path d="${d}"/>`;}}
 for(const s of state.stations){const [x,y]=project([s.lon,s.lat]);svg+=`<g data-station="${esc(s.id)}"><circle class="marker ${s.id===$('station').value?'selected':''}" cx="${x}" cy="${y}" r="7"><title>${esc(s.id)} · ${s.ellh.toFixed(2)} m</title></circle><text text-anchor="${x>875?'end':'start'}" x="${x+(x>875?-12:12)}" y="${y<26?y+24:y-10}">${esc(s.id)}</text></g>`;}$('map').innerHTML=svg;for(const el of $('map').querySelectorAll('[data-station]'))el.onclick=()=>{const id=el.dataset.station;if(state.results.some(r=>r.station===id)){$('station').value=id;updateAngles();drawMap();notice('Selected station: '+id);}else notice(id+' has no loaded output records yet.');};}
async function upload(input,kind){const files=[...input.files];for(let i=0;i<files.length;i++){const f=files[i];notice('Loading '+f.name+'…');const content=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=reject;reader.readAsDataURL(f);});await api('upload',{name:f.name,kind,content,replace:kind==='results'&&i===0});}notice(files.length+' file(s) loaded.');input.value='';}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{document.querySelectorAll('nav button').forEach(x=>x.classList.toggle('active',x===b));document.querySelectorAll('.tab').forEach(x=>x.hidden=x.id!==b.dataset.tab);});
function fullSettings(){
 $('elevations').value='3, 3.3, 4, 5, 7, 10';
 $('azimuths').value='0, 45, 90, 135, 180, 225, 270, 315';
 $('parallel').checked=false;syncMode();refreshCounts();
}
$('full').onclick=()=>act(async()=>{await api('full',{});fullSettings();notice('960 saved ART records loaded. Select Output & Plots to explore all five stations.');document.querySelector('[data-tab=output]').click();});
 $('sample').onclick=()=>act(async()=>{await api('sample',{});fullSettings();notice('Bundled example loaded: 5 stations, 4 epochs, 3° elevation and 0° azimuth. These are existing results.');});
 $('verification').onclick=()=>act(async()=>{await api('verification',{});$('elevations').value='3, 10';$('azimuths').value='0, 90';$('parallel').checked=false;syncMode();refreshCounts();notice('Verified regional case loaded: ARTU, 4 epochs, 2 elevations and 2 azimuths. This small case can be recalculated on this computer.');});
 $('stationFile').onchange=e=>act(()=>upload(e.target,'station'));$('atmosphereFiles').onchange=e=>act(()=>upload(e.target,'atmosphere'));$('resultFiles').onchange=e=>act(()=>upload(e.target,'results'));
 $('clearAtmosphere').onclick=()=>act(()=>api('clear-atmosphere',{}));
 $('stationForm').onsubmit=e=>{e.preventDefault();act(async()=>{const s=Object.fromEntries(new FormData(e.target));await api('stations',{stations:e.submitter?.value==='only'?[s]:[...state.stations,s]});notice('Working stations saved. Check atmospheric coverage and angles before running MATLAB.');e.target.reset();});};
 $('station').onchange=()=>{updateAngles();drawMap();};$('parameter').onchange=updateAngles;$('elevation').onchange=updateAzimuth;

function readAngles(id) {
 const field=$(id), elevation=id==='elevations';
 const tokens=field.value.split(/[\s,;]+/).filter(Boolean);
 const values=[...new Set(tokens.map(Number))];
 const valid=tokens.length && tokens.every(t=>/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(t))
   && values.every(n=>elevation ? n>=3 && n<90 : n>=0 && n<360);
 field.setCustomValidity(valid?'':(elevation?'Enter elevations from 3° up to, but excluding, 90°.':'Enter azimuths from 0° up to, but excluding, 360°.'));
 $(id+'Count').textContent=valid?'✓ '+values.length+' selected':'Check angles';
 return values;
}
function refreshCounts(){
 const el=readAngles('elevations'),az=readAngles('azimuths');
 const n=state?.stations.length||0;
 const sample=state?.atmosphere.length===1 && ['AN20250801UT00STP006GRD1000RNG024.mat','AN20250801UT00STP006GRD1000RNG024.nc'].includes(state.atmosphere[0].name);
 $('plan').textContent=!n?'Load or enter a station.':!$('elevations').validity.valid||!$('azimuths').validity.valid?'Check the angle lists.':
 n+' station(s) × '+az.length+' azimuths × '+el.length+' elevations'+(sample?' × 4 epochs = '+n*az.length*el.length*4+' expected records':' = '+n*az.length*el.length+' records per epoch');
}
for(const id of ['elevations','azimuths']) $(id).oninput=refreshCounts;
function syncMode(){
 const parallel=$('parallel').checked;
 const workers=$('workers');
 workers.disabled=!parallel;
 workers.required=parallel;
 workers.value=parallel?Math.min(4,state?.cores||1):1;
 $('modeNote').textContent=parallel
   ? 'Requires Parallel Computing Toolbox. More workers use more memory. Maximum workers: '+(state?.cores||1)+'.'
   : 'Serial mode · 1 worker. Enable parallel processing to change the worker count.';
}
$('parallel').onchange=syncMode;
syncMode();refreshCounts();
$('run').onclick=()=>act(async()=>{
 const elevations=readAngles('elevations'),azimuths=readAngles('azimuths');
 if(!['elevations','azimuths','workers'].every(id=>$(id).reportValidity()))return;
 const parallel=$('parallel').checked;
 await api('run',{elevations,azimuths,workers:parallel?Number($('workers').value):1,mode:parallel?'parallel':'serial'});
 notice('MATLAB calculation queued. Follow the activity log below.');
});
 $('plot').onclick=()=>act(async()=>{const station=$('station').value,param=$('parameter').value,slant=['STD','SHD','SWD'].includes(param),el=Number($('elevation').value),az=$('azimuth').value;let rows=state.results.filter(r=>r.station===station&&(!slant||r.el===el&&(az==='All azimuths'||r.az===Number(az))));if(!rows.length)throw Error('No records match this selection.');const groups={};for(const r of rows){const group=slant?r.az+'° azimuth':param;groups[group]??={};const old=groups[group][r.time];if(old!==undefined&&Math.abs(old-r.values[param])>0.0002)throw Error('Repeated epoch values disagree. Review the selected result files.');groups[group][r.time]=r.values[param];}
 const series=Object.entries(groups).map(([name,data])=>({name,points:Object.entries(data).sort().map(([time,value])=>({time,value}))}));const title=station+' · '+param+(slant?' · '+el+'° outgoing elevation':'');
 const key=crypto.randomUUID();localStorage.setItem('art-plot-'+key,JSON.stringify({series,title,station,param,unit:state.parameters[param],source:state.source}));
 const url='plot.html?id='+key;const link=document.createElement('a');link.href=url;link.target='_blank';link.textContent='Reopen latest plot ↗';$('latestPlot').replaceChildren(link);
 const w=window.open(url,'_blank','width=1100,height=740');if(!w)notice('Use Reopen latest plot to view the chart.');else notice('Plot opened in a separate window.');
 });
async function startWorkspace(manual=false){
 await api(manual?'manual':'reset',{});
 $('welcome').close();
 $('stationForm').reset();
 for(const id of ['stationFile','atmosphereFiles','resultFiles'])$(id).value='';
 fullSettings();
 document.querySelector('[data-tab=input]').click();
 notice(manual?'1 August 2025 atmosphere loaded. Enter a station and set the viewing angles.':'Workspace cleared. Saved files are unchanged.');
 if(manual)$('stationForm').querySelector('input').focus();
}
$('manual').onclick=()=>act(()=>startWorkspace(true));
$('reset').onclick=$('fresh').onclick=()=>act(()=>startWorkspace());
$('resume').onclick=()=>$('welcome').close();
$('clearResults').onclick=()=>act(async()=>{await api('clear-results',{});notice('Results cleared. Stations, atmosphere and angles retained.');});
act(async()=>{
 await api('state');
 const cfg=state.job?.settings;
 if(cfg){
   $('elevations').value=cfg.elevations.join(', ');
   $('azimuths').value=cfg.azimuths.join(', ');
   $('parallel').checked=cfg.mode==='parallel'; syncMode(); $('workers').value=cfg.workers; refreshCounts();
 }else if(state.source.startsWith('Verified regional')){
   $('elevations').value='3, 10'; $('azimuths').value='0, 90'; refreshCounts();
 }
 if(state.job&&['queued','running'].includes(state.job.status)){notice('A MATLAB calculation is in progress.');return;}
 if(state.job||state.results.length||state.stations.length||state.atmosphere.length){
   $('summary').textContent=state.stations.length+' stations, '+state.atmosphere.length+' atmospheric files, '+state.results.length+' records. '+state.source;
   $('welcome').showModal();
   notice('Previous selections loaded. Check the input angles before starting a new run.');
 }
});
fetch('land.json').then(r=>r.json()).then(v=>{land=v;drawMap();}).catch(()=>notice('Map outline unavailable; station coordinates remain available.',true));setInterval(()=>{if(state?.job&&['queued','running'].includes(state.job.status))act(()=>api('state'));},4000);
