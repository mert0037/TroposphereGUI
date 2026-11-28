let state=null, land=null, lastJobStatus=null;
const $=id=>document.getElementById(id);
const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function notice(message,error=false){$('notice').textContent=message;$('notice').classList.toggle('error',error);}
async function api(path,data){const r=await fetch('/api/'+path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-ART-Client':'local'},body:JSON.stringify(data)});const v=await r.json();if(!r.ok)throw Error(v.error||'Request failed');state=v;render();return v;}
async function act(fn){try{await fn();}catch(e){notice(e.message,true);}}
function options(id,values){const old=$(id).value;$(id).replaceChildren(...values.map(v=>new Option(v,v)));if(values.map(String).includes(old))$(id).value=old;}
function render(){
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
 if(j){$('jobStatus').textContent=j.status.toUpperCase()+' · '+j.id;$('log').textContent=(j.error?j.error+'\n':'')+(j.log||'Preparing isolated calculation folder…');
 if(j.status!==lastJobStatus&&j.status==='succeeded'){notice('Calculation completed. '+j.rows+' result records are ready in Output & Plots.');alert('Calculation completed. Results are ready.');}
 if(j.status!==lastJobStatus&&j.status==='failed')notice(j.error,true);lastJobStatus=j.status;}
}
function updateAngles(){const rows=state.results.filter(r=>r.station===$('station').value);options('elevation',[...new Set(rows.map(r=>r.el))].sort((a,b)=>a-b));updateAzimuth();$('directions').hidden=!['STD','SHD','SWD'].includes($('parameter').value);}
function updateAzimuth(){const rows=state.results.filter(r=>r.station===$('station').value&&r.el===Number($('elevation').value));options('azimuth',['All azimuths',...[...new Set(rows.map(r=>r.az))].sort((a,b)=>a-b)]);}
function drawMap(){if(!state)return;const project=([lon,lat])=>[(lon+180)/360*1000,(90-lat)/180*450];let svg='';for(let lon=-180;lon<=180;lon+=30){const x=project([lon,0])[0];svg+=`<line class="gridline" x1="${x}" x2="${x}" y1="0" y2="450"/>`;}for(let lat=-60;lat<=60;lat+=30){const y=project([0,lat])[1];svg+=`<line class="gridline" x1="0" x2="1000" y1="${y}" y2="${y}"/>`;}
 if(land)for(const f of land.features){let polys=f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates;for(const poly of polys){const d=poly.map(ring=>ring.map((p,i)=>(i?'L':'M')+project(p).join(',')).join(' ')+'Z').join(' ');svg+=`<path d="${d}"/>`;}}
 for(const s of state.stations){const [x,y]=project([s.lon,s.lat]);svg+=`<g data-station="${esc(s.id)}"><circle class="marker ${s.id===$('station').value?'selected':''}" cx="${x}" cy="${y}" r="6"><title>${esc(s.id)} · ${s.ellh.toFixed(2)} m</title></circle><text x="${x+10}" y="${y-9}">${esc(s.id)}</text></g>`;}$('map').innerHTML=svg;for(const el of $('map').querySelectorAll('[data-station]'))el.onclick=()=>{const id=el.dataset.station;if(state.results.some(r=>r.station===id)){$('station').value=id;updateAngles();drawMap();notice('Selected station: '+id);}else notice(id+' has no loaded output records yet.');};}
async function upload(input,kind){const files=[...input.files];for(let i=0;i<files.length;i++){const f=files[i];notice('Loading '+f.name+'…');const content=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=reject;reader.readAsDataURL(f);});await api('upload',{name:f.name,kind,content,replace:kind==='results'&&i===0});}notice(files.length+' file(s) loaded.');input.value='';}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{document.querySelectorAll('nav button').forEach(x=>x.classList.toggle('active',x===b));document.querySelectorAll('.tab').forEach(x=>x.hidden=x.id!==b.dataset.tab);});
 $('sample').onclick=()=>act(async()=>{await api('sample',{});notice('Bundled example loaded: 5 stations, 4 epochs, 3° elevation and 0° azimuth. These are existing results.');});
 $('verification').onclick=()=>act(async()=>{await api('verification',{});$('elevations').value='3, 10';$('azimuths').value='0, 90';$('mode').value='serial';$('workers').value=1;notice('Verified regional case loaded: ARTU, 4 epochs, 2 elevations and 2 azimuths. This small case can be recalculated on this computer.');});
 $('stationFile').onchange=e=>act(()=>upload(e.target,'station'));$('atmosphereFiles').onchange=e=>act(()=>upload(e.target,'atmosphere'));$('resultFiles').onchange=e=>act(()=>upload(e.target,'results'));
 $('clearAtmosphere').onclick=()=>act(()=>api('clear-atmosphere',{}));
 $('stationForm').onsubmit=e=>{e.preventDefault();act(async()=>{const s=Object.fromEntries(new FormData(e.target));await api('stations',{stations:[...state.stations,s]});notice('Station added and saved to runtime/stations.mat.');e.target.reset();});};
 $('station').onchange=()=>{updateAngles();drawMap();};$('parameter').onchange=updateAngles;$('elevation').onchange=updateAzimuth;
 $('run').onclick=()=>act(async()=>{const parse=id=>$(id).value.trim().split(/[\s,;]+/).map(Number);await api('run',{elevations:parse('elevations'),azimuths:parse('azimuths'),workers:Number($('workers').value),mode:$('mode').value});notice('MATLAB calculation queued. Follow the activity log below.');});
 $('plot').onclick=()=>act(async()=>{const station=$('station').value,param=$('parameter').value,slant=['STD','SHD','SWD'].includes(param),el=Number($('elevation').value),az=$('azimuth').value;let rows=state.results.filter(r=>r.station===station&&(!slant||r.el===el&&(az==='All azimuths'||r.az===Number(az))));if(!rows.length)throw Error('No records match this selection.');const groups={};for(const r of rows){const group=slant?r.az+'° azimuth':param;groups[group]??={};const old=groups[group][r.time];if(old!==undefined&&Math.abs(old-r.values[param])>0.0002)throw Error('Repeated epoch values disagree. Review the selected result files.');groups[group][r.time]=r.values[param];}
 const series=Object.entries(groups).map(([name,data])=>({name,points:Object.entries(data).sort().map(([time,value])=>({time,value}))}));const title=station+' · '+param+(slant?' · '+el+'° outgoing elevation':'');
 const key=crypto.randomUUID();localStorage.setItem('art-plot-'+key,JSON.stringify({series,title,station,param,unit:state.parameters[param],source:state.source}));
 const url='plot.html?id='+key;const link=document.createElement('a');link.href=url;link.target='_blank';link.textContent='Reopen latest plot ↗';$('latestPlot').replaceChildren(link);
 const w=window.open(url,'_blank','width=1100,height=740');if(!w)notice('Use Reopen latest plot to view the chart.');else notice('Plot opened in a separate window.');
 });
 act(()=>api('state'));fetch('land.json').then(r=>r.json()).then(v=>{land=v;drawMap();}).catch(()=>notice('Map outline unavailable; station coordinates remain available.',true));setInterval(()=>{if(state?.job&&['queued','running'].includes(state.job.status))act(()=>api('state'));},4000);
