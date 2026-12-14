const $=id=>document.getElementById(id);
const node=(tag,text,cls='')=>Object.assign(document.createElement(tag),{textContent:text,className:cls});
const get=async path=>{const response=await fetch(path);if(!response.ok)throw Error('Missing '+path);return response.json()};
const message=(text,error=false)=>{$('message').textContent=text;$('message').className=error?'error':''};
const sameKeys=(a,b)=>a && Object.keys(a).sort().join('|')===Object.keys(b).sort().join('|');
const key=r=>JSON.stringify([r.route,r.direction,r.id]);
const cache=new Map();
let spec,network,base,state,route='50',rows=[],selected,dirty=false;
const fresh=()=>({schema:spec.schema,dataset:spec.dataset,algorithm:spec.algorithm,name:'My scenario',route:'50',settings:{...base},history:[]});
async function load(id){
  if(typeof id!=='string'||!Object.hasOwn(network.routes,id))throw Error('Unknown route');
  if(!cache.has(id))cache.set(id,(await get('network/'+id+'.json')).map(r=>({...r,route:id})));
  return cache.get(id);
}
function check(s){
  if(!sameKeys(s,fresh())||['schema','dataset','algorithm'].some(k=>s[k]!==spec[k]))throw Error('Incompatible scenario version');
  if(typeof s.name!=='string'||!s.name.trim()||s.name.trim().length>100||!Array.isArray(s.history)||!sameKeys(s.settings,base))throw Error('Invalid scenario name, history or settings');
  for(const [k,f] of Object.entries(spec.fields)){
    const v=s.settings[k];
    if(!Number.isFinite(v)||v<f.min||v>f.max)throw Error(f.label+' must be between '+f.min+' and '+f.max);
  }
  for(const t of ['local','rapid'])if(s.settings[t+'-min']*(1+s.settings.tolerance/100)>s.settings[t+'-max']+1e-8)throw Error('The '+t+' trigger exceeds the maximum gap');
  if(s.settings['protect-pct']>s.settings['neighbor-logic-pct'])throw Error('Protected percentage exceeds the neighbor tier');
}
async function validate(s){
  check(s);
  if(s.route!=='all')await load(s.route);
  for(const e of s.history){
    if(!sameKeys(e,{id:1,route:1,direction:1,manual:1,note:1,at:1})||Object.values(e).some(x=>typeof x!=='string')||
       !['keep','remove','reset'].includes(e.manual)||e.note.length>1000||!Number.isFinite(Date.parse(e.at))||new Date(e.at).toISOString()!==e.at||
       (s.route!=='all'&&s.route!==e.route)||!(await load(e.route)).some(r=>key(r)===key(e)))throw Error('Invalid edit or unknown stop');
  }
}
let worker=null,results=null,signature='',activeEdits=new Map();
const fingerprint=()=>JSON.stringify([state.route,...Object.keys(base).map(k=>state.settings[k])]);
function cancel(label='Ready to run'){
  worker?.terminate();worker=null;results=null;signature='';
  $('runTitle').textContent=label;
  $('run').textContent='Run optimization';$('csv').hidden=true;
  $('progress').hidden=true;$('totals').replaceChildren();
}
function finalOf(r,manual){
  return manual==='remove'?'removed':manual==='keep'?'kept':r.algorithm;
}
function summarize(){
  if(!results)return;
  const ids=new Map();
  let count=0,changed=0,overrides=0,removals=0,protectedRemovals=0;
  for(const [route,data] of Object.entries(results))for(const r of data){
    const edit=activeEdits.get(JSON.stringify([route,r.direction,r.id]));
    const status=finalOf(r,edit?.manual);
    if(edit)overrides++;
    if(status==='removed')removals++;
    if(status==='removed'&&r.algorithm==='protected')protectedRemovals++;
    if(r.baseline!==r.algorithm)changed++;
    if(!ids.has(r.id))ids.set(r.id,new Set());
    ids.get(r.id).add(status);
    count++;
  }
  const totals={kept:0,protected:0,removed:0,reduced:0};
  for(const set of ids.values()){
    const status=set.has('removed')?(set.size>1?'reduced':'removed'):set.has('protected')?'protected':'kept';
    totals[status]++;
  }
  const metrics=node('div','','metrics');
  for(const [k,label] of Object.entries({kept:'Kept',protected:'Protected',removed:'Fully removed',reduced:'Reduced service'})){
    metrics.append(node('span',label+' '+totals[k].toLocaleString(),k));
  }
  $('runTitle').textContent=(state.route==='all'?'All routes':'Route '+state.route)+' · '+ids.size.toLocaleString()+' unique stops in scope';
  $('totals').replaceChildren(metrics,node('div',count.toLocaleString()+' directional decisions · '+changed.toLocaleString()+' algorithm changes vs. published · '+overrides+' manual overrides · '+removals.toLocaleString()+' final removals'+(protectedRemovals?' · ⚠ '+protectedRemovals+' protected removals':'')));
}
function run(){
  if(worker){cancel('Run canceled');draw();return}
  stand();
  try{check(state)}catch(e){message(e.message,true);return}
  cancel('Loading route data…');signature=fingerprint();draw();
  const fail=err=>{cancel('Run failed');draw();message(err,true)};
  try{
    const job=new Worker('./worker.mjs',{type:'module'});
    worker=job;$('run').textContent='Cancel run';$('progress').hidden=false;$('progress').value=0;
    job.onerror=e=>{if(worker===job)fail(e.message||'Unable to load the optimizer. Reload the page and try again.')};
    job.onmessage=({data})=>{
      if(job!==worker)return;
      if(data.error){fail(data.error);return}
      if(data.results){
        results=data.results;job.terminate();worker=null;
        $('progress').hidden=true;$('run').textContent='Run again';$('csv').hidden=false;
        stand();draw();return;
      }
      $('progress').value=data.done/data.total;
      $('runTitle').textContent='Completed '+data.done+' of '+data.total+' routes · '+data.id;
    };
    job.postMessage({settings:state.settings,route:state.route});
  }catch(e){fail(e.message)}
}
function exportResults(){
  if(!results)return;
  const csv=[['route','direction','stop_id','stop_name','published','algorithm','reason','rail','manual','final','note','warning']];
  for(const [route,data] of Object.entries(results))for(const r of data){
    const e=activeEdits.get(JSON.stringify([route,r.direction,r.id]));
    const final=finalOf(r,e?.manual);
    csv.push([route,r.direction,r.id,r.name,r.baseline,r.algorithm,r.reason,r.rail,e?.manual||'',final,e?.note||'',final==='removed'&&r.algorithm==='protected'?'Protected removal':'']);
  }
  function quote(v){
    const safe=/^\s*[=+@-]/.test(v)?"'"+v:v;
    return '"'+safe.replaceAll('"','""')+'"';
  }
  const a=node('a','');
  a.href=URL.createObjectURL(new Blob(['\uFEFF'+csv.map(row=>row.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
  a.download='sherman-'+state.route+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}

function stand(){
  state.name=$('name').value;
  for(const k in base)state.settings[k]=$(k).valueAsNumber;
  const s=state.settings,custom=Object.keys(base).some(k=>base[k]!==s[k]);
  const distance=type=>(s[type+'-min']*(1+s.tolerance/100)).toLocaleString('en-US',{maximumFractionDigits:2});
  $('hint').textContent=[s['local-min'],s['rapid-min'],s.tolerance].every(Number.isFinite)
    ?'With tolerance, removal review starts within '+distance('local')+' ft for local routes and '+distance('rapid')+' ft for express routes.'
    :'Enter both trigger distances and the tolerance to see the adjusted distances.';
  if(signature&&signature!==fingerprint()){cancel('Settings changed · Run again');draw()}
  try{
    check(state);
    message(results?'Optimization complete. Select a stop to review its decision. Save the JSON to reproduce this run.':custom?'Custom standards · Run optimization to replace the baseline preview.':'Sherman defaults · Changes stay in this tab until you save the scenario.');
  }catch(e){message(e.message,true)}
}
function draw(){
  const edits=new Map();
  for(const e of state.history)if(e.manual==='reset')edits.delete(key(e));else edits.set(key(e),e);
  activeEdits=edits;
  rows=cache.get(route).map((r,i)=>({...r,i,...results?.[route]?.[i]}));
  $('tag').textContent=(results?'Scenario results':'Published preview')+' + manual edits';
  const counts={kept:0,protected:0,removed:0};
  for(const r of rows){
    const e=edits.get(key(r));
    r.manual=e?.manual||null;r.note=e?.note||'';
    r.final=finalOf(r,r.manual);
    counts[r.final]++;
  }
  summarize();
  $('heading').textContent='Route '+route+' · '+network.routes[route].street.trim();
  $('counts').replaceChildren(...Object.entries(counts).map(([k,n])=>{
    const div=node('div',k[0].toUpperCase()+k.slice(1),k);div.prepend(node('strong',n));return div;
  }));
  $('summary').textContent=rows.length+' directional records · '+rows.filter(r=>r.manual).length+' manual on this route · '+edits.size+' in scenario. Select a stop to review.';
  const query=$('search').value.toLowerCase(),filter=$('filter').value.toLowerCase();
  const visible=rows.filter(r=>(!filter||(filter==='manual'?r.manual:r.final===filter))&&(r.id+' '+r.name).toLowerCase().includes(query));
  $('list').replaceChildren(...visible.map(r=>{
    const b=node('button','','row'),name=node('span',r.name);
    name.append(node('em',r.direction+' · #'+r.id+' · '+r.total.toFixed(1)+' weekday boardings + alightings'+(results&&r.algorithm!==cache.get(route)[r.i]?.algorithm?' · Changed':'')+(r.manual?' · Manual':'')));
    b.append(name,node('span',r.final,'badge '+r.final),node('span','›'));b.onclick=()=>edit(r);return b;
  }));
  if(!visible.length)$('list').textContent='No matching stops.';
}
function warn(){
  $('warning').textContent=$('decision').value==='remove'?
    (selected.algorithm==='protected'?'This overrides a protected stop. ':'')+'Check spacing, paired stops and other routes before adopting this change. Impacts are not recalculated yet.':'';
}
function edit(r){
  selected=r;$('identity').textContent='ROUTE '+route+' · '+r.direction+' · #'+r.id;
  $('stop').textContent=r.name;
  $('reason').textContent=(results?'Scenario · ':'Sherman default · ')+r.algorithm+' · '+r.reason.replaceAll('_',' ').toLowerCase()+(r.rail?' · '+r.rail:'')+(results?' · Published as '+cache.get(route)[r.i].algorithm:'');
  $('decision').value=r.manual||'reset';$('note').value=r.note;warn();$('edit').showModal();
}
async function show(s,id){
  const data=await load(id);
  state=s;route=id;rows=data;
  $('name').value=s.name;$('scope').value=s.route==='all'?'all':'single';$('route').value=id;
  for(const k in base)$(k).value=s.settings[k];
  $('search').value='';$('filter').value='';stand();draw();
}
// Presentation only. The versioned parameter keys and settings file stay unchanged.
const guidance={
  'local-min':['Local removal trigger','A local stop can be considered for removal when a remaining stop in the same direction is this close, after tolerance. One side of a pair can qualify both. A larger distance puts more stops up for review.'],
  'local-max':['Local gap after removal','The longest new gap allowed between remaining local stops. For example, removing a stop between two 800 ft gaps creates a 1,600 ft gap, above the 1,500 ft default. Existing oversized gaps have a limited exception.'],
  'rapid-min':['Express removal trigger','For X routes and J14, this is how close a remaining same-direction neighbor must be to trigger review. At the default 5% tolerance, 1,056 ft becomes 1,108.8 ft. Other safeguards still apply.'],
  'rapid-max':['Express gap after removal','The longest new gap allowed between remaining stops on X routes and J14. A larger limit permits wider spacing. Existing oversized gaps have a limited exception.'],
  'tolerance':['Extra trigger distance','Adds a percentage to both removal triggers. For example, 5% raises the local trigger from 660 to 693 ft. It leaves both maximum gaps unchanged. Set to 0 for the exact trigger distances.'],
  'asym-ft':['One-sided removal distance','One side of an opposite-direction pair may be removed on its own if its nearest remaining stop in that direction is protected and within this distance. Ridership, gap and shared-route checks still apply.'],
  'protect-pct':['Busiest stops to protect','Ranks locations on each route by average weekday boardings plus alightings. Opposite-direction pairs count together. The busiest 15% qualify by default if they also meet the daily minimum. Ties at the cutoff qualify.'],
  'min-protect-riders':['Minimum activity for protection','A top-ranked location needs at least this many weekday boardings plus alightings on average for ridership protection. At 10, six boardings and four alightings qualify. Transfer and terminal protections are independent.'],
  'neighbor-logic-pct':['Share checked against neighbors','Counts from the busiest location down, including protected locations in the percentage. With the defaults, the top 15% usually qualify for protection, the next 35% face the neighbor test, and the bottom 50% skip it.'],
  'ratio':['Neighbor comparison factor','Multiplies the busier original neighbor’s activity. At 1×, only a stop busier than both neighbors fails this comparison. At 0.8×, a busier neighbor with 100 daily boardings plus alightings sets the passing limit at 80.'],
  'low-volume':['Low-ridership exemption','Stops with fewer than this many average daily boardings and alightings combined automatically pass the neighbor ridership test, even if they are busier than both neighboring stops. All other protections and spacing requirements remain in effect. Set to 0 to disable.'],
  'transfer-radius':['Bus transfer radius','Protects a location when a qualifying stop on another bus route is within this straight-line distance. Routes sharing the same main street or an overlapping section are handled separately.'],
  'rail-radius-m':['Rail station radius','For each CTA or Metra station, protect the nearest stop per route and direction within this straight-line distance. Western & Blue Line is about 165 m from its station point. Zero turns off distance matching. Name protections remain.'],
  'max-dist':['Opposite stop pairing','The farthest apart two opposite-direction stops can be to count as one location. They must also have compatible names and be each other’s nearest eligible match. Pairing affects combined ridership and shared protection.']
};
let opened=null;
function dismissHelp(){
  if(!opened)return;
  opened.tip.hidden=true;
  opened.button.setAttribute('aria-expanded','false');
  opened=null;
}
document.addEventListener('keydown',e=>{if(e.key==='Escape')dismissHelp()});
document.addEventListener('pointerdown',e=>{if(opened&&!opened.wrap.contains(e.target))dismissHelp()});
function settingRow(k,f){
  const row=node('div','','standard');
  const label=node('label',f.label);
  label.htmlFor=k;
  const input=Object.assign(node('input',''),{id:k,type:'number',min:f.min,max:f.max,step:'any'});
  const wrap=node('div','','help-wrap');
  const button=node('button','i','info');
  button.type='button';
  button.setAttribute('aria-label','About '+f.label);
  button.setAttribute('aria-expanded','false');
  const tip=node('div','','explanation');
  tip.id=k+'-help';tip.hidden=true;
  tip.append(node('b',f.label),node('div',guidance[k][1]),node('span','Sherman default · '+f.default.toLocaleString('en-US')+' '+f.unit));
  button.setAttribute('aria-controls',tip.id);
  button.setAttribute('aria-describedby',tip.id);
  input.setAttribute('aria-describedby',tip.id);
  const show=()=>{
    if(opened?.button===button)return;
    dismissHelp();
    opened={button,wrap,tip,pinned:false};
    tip.hidden=false;
    button.setAttribute('aria-expanded','true');
    const rect=button.getBoundingClientRect();
    tip.classList.toggle('above',innerHeight-rect.bottom<tip.offsetHeight+16&&rect.top>innerHeight-rect.bottom);
  };
  button.onpointerenter=e=>{if(e.pointerType==='mouse')show()};
  button.onfocus=()=>{if(button.matches(':focus-visible'))show()};
  button.onclick=()=>{
    if(opened?.button===button&&opened.pinned){dismissHelp();return}
    show();opened.pinned=true;
  };
  wrap.onpointerleave=()=>{if(opened?.button===button&&!opened.pinned&&!button.matches(':focus-visible'))dismissHelp()};
  button.onblur=()=>{if(opened?.button===button)dismissHelp()};
  wrap.append(button,tip);
  row.append(label,wrap,input,node('em',f.unit));
  return row;
}

async function init(){
  [spec,network]=await Promise.all([get('settings.json'),get('network/manifest.json')]);
  if(network.dataset!==spec.dataset||network.algorithm!==spec.algorithm)throw Error('Network version mismatch');
  base=Object.fromEntries(Object.entries(spec.fields).map(([k,f])=>[k,f.default]));
  for(const id of Object.keys(network.routes).sort((a,b)=>a.localeCompare(b,'en',{numeric:true})))$('route').add(new Option(id,id));
  $('fields').append(node('p','Hover, focus or tap ⓘ for examples and defaults.','help-intro'));
  const groups=new Map();
  for(const [k,f] of Object.entries(spec.fields)){
    if(!groups.has(f.group)){
      const d=node('details','');d.open=!groups.size;d.append(node('summary',f.group));groups.set(f.group,d);$('fields').append(d);
    }
    f.label=guidance[k][0];
    groups.get(f.group).append(settingRow(k,f));
  }
  $('version').textContent=network.algorithm+' · '+network.dataset+' · 10,755 stop IDs';
  $('run').onclick=run;$('csv').onclick=exportResults;
  await show(fresh(),'50');$('app').hidden=false;
  $('app').oninput=e=>{if(e.target.type==='number'||e.target.id==='name'){dirty=true;stand()}};
  $('defaults').onclick=()=>{for(const k in base)$(k).value=base[k];dirty=true;stand()};
  $('reset').onclick=async()=>{if(!dirty||confirm('Discard this draft and restore Sherman defaults?')){cancel();await show(fresh(),'50');dirty=false}};
  $('route').onchange=$('scope').onchange=async()=>{
    const id=$('route').value,scope=$('scope').value==='all'?'all':id;
    if(scope!=='all'&&state.history.some(e=>e.route!==scope)){
      $('route').value=route;$('scope').value=state.route==='all'?'all':'single';message('Select all routes to keep your edits when switching routes.',true);return;
    }
    $('route').disabled=$('scope').disabled=$('run').disabled=true;
    try{await show({...state,route:scope},id);dirty=true}catch(e){$('route').value=route;$('scope').value=state.route==='all'?'all':'single';message(e.message,true)}finally{$('route').disabled=$('scope').disabled=$('run').disabled=false}
  };
  $('search').oninput=$('filter').onchange=()=>{draw();$('list').scrollTop=0};
  $('decision').onchange=warn;$('cancel').onclick=()=>$('edit').close();
  $('apply').onclick=()=>{
    const manual=$('decision').value;
    if(manual==='remove'&&selected.algorithm==='protected'&&!confirm('Override this protection for this route and direction?'))return;
    state.history.push({route,id:selected.id,direction:selected.direction,manual,note:$('note').value,at:new Date().toISOString()});
    dirty=true;$('edit').close();draw();stand();
  };
  $('open').onclick=()=>$('file').click();
  $('file').onchange=async()=>{
    const file=$('file').files[0];$('file').value='';if(!file)return;
    try{
      const s=JSON.parse(await file.text());await validate(s);
      if(dirty&&!confirm('Replace your unsaved draft?'))return;
      cancel();await show(s,s.route==='all'?(s.history.at(-1)?.route||'50'):s.route);dirty=false;
    }catch(e){message('Import failed. '+e.message,true)}
  };
  $('save').onclick=async()=>{
    try{
      stand();await validate(state);
      const a=node('a','');a.href=URL.createObjectURL(new Blob([JSON.stringify(state,null,2)],{type:'application/json'}));a.download='scenario.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);dirty=false;
    }catch(e){message(e.message,true)}
  };
  window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue=true}};
}
init().catch(e=>message(e.message,true));
