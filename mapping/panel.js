function(el, x, data) {
  const map = this.getMap();
  const colors = {kept:'#128353', protected:'#1663bf', removed:'#cf393c', reduced:'#ffd239'};
  const control = L.control({position:'topright'});
  const box = L.DomUtil.create('div','cta-panel');
  control.onAdd = () => box;
  control.addTo(map);
  L.DomEvent.disableClickPropagation(box);
  L.DomEvent.disableScrollPropagation(box);
  const make = (parent, tag, text='', cls='') => {
    const item = document.createElement(tag);
    item.className = cls;
    item.textContent = text;
    parent.appendChild(item);
    return item;
  };
  const title = make(box,'button','Stop comparisons','cta-title');
  const body = make(box,'div','','cta-body');
  title.setAttribute('aria-expanded','true');
  title.onclick = () => {
    body.hidden = !body.hidden;
    title.setAttribute('aria-expanded',String(!body.hidden));
  };

  function section(name, n) {
    const group = make(body,'details');
    const head = make(group,'summary',name);
    make(head,'small',n);

    return group;
  }
  const sherman = section('Sherman Algorithm',data.routes.length+' routes');
  const hunder = section('Hunder Algorithm','');
  const cta = section('CTA Route 50 Consolidation','');
  sherman.open = true;
  const chosen = new Set();
  const active = new Set();
  const buttons = [];
  const dot = (parent,key) => {
    const d = make(parent,'i','','cta-dot');
    d.style.backgroundColor = colors[key];
  };
  function check(parent,label,change,keys=[]) {
    const line = make(parent,'label');
    const input = make(line,'input');
    input.type='checkbox';
    buttons.push(input);
    input.onchange = () => change(input.checked);
    make(line,'span',label);
    keys.forEach(k=>dot(line,k));
    return line;
  }
  function search(parent,hint) {
    const input = make(parent,'input','','cta-filter');
    input.type = 'search';
    input.placeholder = hint;
    input.setAttribute('aria-label',hint);
    const list = make(parent,'div','','cta-routes');
    input.oninput = () => {
      const q = input.value.trim().toLowerCase();
      for (const row of list.children) row.hidden = !row.textContent.toLowerCase().includes(q);
    };
    return list;
  }
  // Avoid map keyboard shortcuts while searching for a route.
  L.DomEvent.on(box, 'keydown', L.DomEvent.stopPropagation);
  const renderer = L.canvas({padding:0.3});
  const drawn = L.layerGroup().addTo(map);
  const actual = L.layerGroup().addTo(map);
  function marker(layer,row,state,popup) {
    L.circleMarker([row.lat,row.lon],{
      renderer, radius:5.5, weight:1.5, color:state==='reduced'?'#735500':'#fff',
      fillColor:colors[state],fillOpacity:0.95,opacity:1
    }).bindPopup(popup,{maxHeight:260,maxWidth:320}).addTo(layer);
  }
  function popup(place,heading) {
    const panel = document.createElement('div');
    panel.className = 'cta-card';
    make(panel,'small',heading+' · Stop '+place.id);
    make(panel,'strong',place.rows[0].name);
    for (const r of place.rows) {
      const line = make(panel,'div');
      dot(line,r.status);
      make(line,'b',r.route+' · '+r.direction+' · '+r.status);
      if (r.reason) make(line,'small',r.reason.replaceAll('_',' ').toLowerCase());
      if (r.walk!=null) make(line,'small','Added walk: '+Math.round(r.walk)+' ft');
      if (r.flags) make(line,'small',String(r.flags).replaceAll('_',' '));
    }
    return panel;
  }
  function paint() {
    drawn.clearLayers();
    if (!active.size && !chosen.size) return;
    for (const place of data.places) {
      const category = place.status==='protected'?'kept':place.status;
      const global = active.has(category);
      const rows = global ? place.rows : place.rows.filter(r=>chosen.has(r.route));
      if (!rows.length) continue;
      const states = new Set(rows.map(r=>r.status));
      const state = global ? place.status :
        states.has('removed') ? (states.size>1?'reduced':'removed') :
        states.has('protected') ? 'protected':'kept';
      marker(drawn,rows[0],state,()=>popup(place,'Sherman'+(place.status==='reduced'?' · Reduced service':'')));
    }
  }
  if (data.full) {
    const totals = {kept:0,removed:0,reduced:0};
    for (const place of data.places) totals[place.status==='protected'?'kept':place.status]++;
    for (const [key,label,keys] of [['kept','All Kept Stops',['kept','protected']],
      ['removed','All Removed Stops',['removed']],['reduced','Reduced Service Stops',['reduced']]]) {
      const line = check(sherman,label,on=>{on?active.add(key):active.delete(key);paint();},keys);
      make(line,'small',totals[key].toLocaleString('en-US'),'cta-count');
    }
  }
  const legend = make(sherman,'div','','cta-key');
  for (const key of ['kept','protected','removed','reduced']) {
    dot(legend,key);
    make(legend,'span',key);
  }
  const routes = search(sherman,'Find a route by number or name');
  for (const [id,name] of data.routes) {
    check(routes,(id+' '+name).trim(),on=>{on?chosen.add(id):chosen.delete(id);paint();});
  }
  const original = search(hunder,'Find a Hunder layer');
  const layers = [];
  for (const label of data.hunder) {
    const layer = map.layerManager.getLayerGroup(label,true);
    layers.push(layer);
    const line = check(original,label,on=>on?map.addLayer(layer):map.removeLayer(layer));
    line.firstChild.checked = map.hasLayer(layer);
  }
  if (data.actual.length) {
    for (const key of ['kept','removed']) {
      const group = L.layerGroup();
      check(cta,'50 Damen · '+(key==='kept'?'Kept':'Removed'),on=>{
        if (!on) return actual.removeLayer(group);
        if (!group.getLayers().length) {
          for (const r of data.actual.filter(r=>r.status===key)) {
            marker(group,r,key,()=>popup({id:r.id,rows:[{...r,route:'50'}]},'CTA · Damen'));
          }
        }
        actual.addLayer(group);
      },[key]);
    }
  } else make(cta,'p','CTA comparison disabled for this run.');
  function clear() {
    for (const button of buttons) button.checked=false;
    for (const layer of layers) if (map.hasLayer(layer)) map.removeLayer(layer);
    active.clear(); chosen.clear(); drawn.clearLayers(); actual.clearLayers();
    map.closePopup();
  }
  make(body,'button','Clear all layers','cta-clear').onclick = clear;
  map.on('clearcomparisons',clear);
}
