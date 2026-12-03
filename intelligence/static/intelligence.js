const $ = (s, root=document) => root.querySelector(s);
const $$ = (s, root=document) => [...root.querySelectorAll(s)];

let reports = [], fields = [], clusters = [];
let reportLayer, fieldLayer, zoneLayer, clusterLayer;
let map, fieldMap, fieldPolygon, drawnItems;
let selectedPhotos = [], mediaRecorder, audioChunks = [], voiceBlob;
let speechRecognition, speakingEnabled = false;

function csrfToken() {
  return document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
}
function postForm(url, formData) {
  return fetch(url, {method:'POST', headers:{'X-CSRFToken':csrfToken()}, body:formData});
}
function toast(message) {
  const el=$('#toast'); el.textContent=message; el.classList.add('show');
  setTimeout(()=>el.classList.remove('show'), 2600);
}
function speak(text) {
  if (!speakingEnabled || !('speechSynthesis' in window)) return;
  speechSynthesis.cancel();
  speechSynthesis.speak(new SpeechSynthesisUtterance(text));
}

if (window.lucide) lucide.createIcons();

$$('.nav-item').forEach(button=>button.addEventListener('click',()=>{
  $$('.nav-item').forEach(n=>n.classList.remove('active'));
  button.classList.add('active');
  $$('.panel').forEach(p=>p.classList.remove('active'));
  const name=button.dataset.panel;
  $('#'+(name==='map'?'map':name)+'Panel')?.classList.add('active');
  const titles={map:'Outbreak Map',reports:'Create a Report',fields:'My Fields',alerts:'Community Alerts',guidance:'Crop Guidance'};
  $('#pageTitle').textContent=titles[name];
  if(name==='map') setTimeout(()=>map?.invalidateSize(),100);
  if(name==='fields') setTimeout(()=>fieldMap?.invalidateSize(),100);
  if(window.innerWidth<760) $('.sidebar').classList.remove('open');
}));
$$('[data-open-report]').forEach(b=>b.addEventListener('click',()=>$('.nav-item[data-panel="reports"]').click()));
$('#menuButton').addEventListener('click',()=>$('.sidebar').classList.toggle('open'));
$('#speakToggle').addEventListener('click',()=>{
  speakingEnabled=!speakingEnabled;
  $('#speakToggle').style.color=speakingEnabled?'var(--green)':'';
  toast(speakingEnabled?'Spoken feedback enabled':'Spoken feedback disabled');
  if(speakingEnabled) speak('Voice feedback is enabled');
});

function initMap() {
  map=L.map('map',{zoomControl:true}).setView([30.7049,76.7189],13);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{
    maxZoom:19, attribution:'&copy; OpenStreetMap contributors'
  }).addTo(map);
  reportLayer=L.markerClusterGroup();
  fieldLayer=L.featureGroup();
  zoneLayer=L.featureGroup();
  clusterLayer=L.featureGroup();
  map.addLayer(reportLayer); map.addLayer(fieldLayer); map.addLayer(zoneLayer); map.addLayer(clusterLayer);
  map.on('click',e=>{
    if($('.nav-item[data-panel="reports"]').classList.contains('active')){
      $('#latitude').value=e.latlng.lat.toFixed(6); $('#longitude').value=e.latlng.lng.toFixed(6);
      $('#locationText').textContent=`Selected map point: ${e.latlng.lat.toFixed(5)}, ${e.latlng.lng.toFixed(5)}`;
    }
  });
  refreshData();
}

function severityColor(s) {
  return {low:'#39ff88',moderate:'#ffb020',elevated:'#ff8a34',high:'#ff4545'}[s]||'#20d9e8';
}
function markerIcon(report) {
  const color=severityColor(report.severity);
  return L.divIcon({
    className:'crop-marker',
    html:`<div style="width:28px;height:28px;border-radius:50% 50% 50% 8%;background:${color};border:3px solid #07111f;transform:rotate(-45deg);box-shadow:0 0 18px ${color}55"><span style="display:block;width:8px;height:8px;border-radius:50%;background:#07111f;position:absolute;left:7px;top:7px"></span></div>`,
    iconSize:[28,28],iconAnchor:[14,28]
  });
}
function similarCount(report) {
  return reports.filter(r=>r.id!==report.id && r.crop_type===report.crop_type &&
    r.suspected_issue===report.suspected_issue &&
    haversineKm(report.latitude,report.longitude,r.latitude,r.longitude)<=2).length;
}
function haversineKm(lat1,lon1,lat2,lon2) {
  const R=6371, p1=lat1*Math.PI/180,p2=lat2*Math.PI/180,dp=(lat2-lat1)*Math.PI/180,dl=(lon2-lon1)*Math.PI/180;
  const a=Math.sin(dp/2)**2+Math.cos(p1)*Math.cos(p2)*Math.sin(dl/2)**2;
  return 2*R*Math.asin(Math.sqrt(a));
}
function openReport(report) {
  $('#reportModal').hidden=false;
  const photo=report.photos?.[0];
  $('#modalContent').innerHTML=`
    <p class="eyebrow">${report.is_demo?'DEMO REPORT':'COMMUNITY OBSERVATION'}</p>
    <h2>${escapeHtml(report.crop_type)} · ${escapeHtml(report.suspected_issue)}</h2>
    ${photo?`<img class="detail-photo" src="${photo.url}" alt="Report evidence">`:''}
    <div class="detail-grid" style="margin-top:10px">
      <div><span>Severity</span><b>${report.severity}</b></div>
      <div><span>Status</span><b>${report.verification_status}</b></div>
      <div><span>Crop</span><b>${escapeHtml(report.crop_type)}</b></div>
      <div><span>Similar nearby</span><b>${similarCount(report)}</b></div>
    </div>
    <p><b>Symptoms</b><br>${escapeHtml(report.symptoms||'No symptoms entered')}</p>
    <p><b>Observations</b><br>${escapeHtml(report.description||'No additional observations')}</p>
    <p class="muted">${new Date(report.created_at).toLocaleString()} · ${report.latitude.toFixed(4)}, ${report.longitude.toFixed(4)}</p>
    ${report.voice_notes?.length?`<audio controls src="${report.voice_notes[0].url}" style="width:100%"></audio>`:''}`;
  speak(`Report details: ${report.crop_type}, suspected ${report.suspected_issue}, severity ${report.severity}. This is not a confirmed diagnosis.`);
}
function escapeHtml(value) {
  const d=document.createElement('div'); d.textContent=value||''; return d.innerHTML;
}

async function refreshData() {
  const crop=$('#cropFilter')?.value||'', issue=$('#issueFilter')?.value||'', severity=$('#severityFilter')?.value||'';
  const params=new URLSearchParams(); if(crop)params.set('crop',crop); if(severity)params.set('severity',severity);
  const [reportRes,fieldRes,notifyRes,guidanceRes,clusterRes] = await Promise.all([
    fetch('/api/reports/?'+params).then(r=>r.json()),
    fetch('/api/fields/').then(r=>r.json()),
    fetch('/api/notifications/').then(r=>r.json()),
    fetch('/api/guidance/').then(r=>r.json()),
    fetch('/api/clusters/detect/').then(r=>r.json())
  ]);
  reports=reportRes.reports||[]; fields=fieldRes.fields||[];
  clusters=clusterRes.clusters||[];
  if(issue)reports=reports.filter(r=>r.suspected_issue.toLowerCase().includes(issue.toLowerCase()));
  renderMap(); renderFieldsSelect(); renderNotifications(notifyRes.notifications||[]); renderGuidance(guidanceRes.guidance||[]);
  $('#reportMetric').textContent=reports.length;
  $('#clusterMetric').textContent=clusters.length;
  const counts={}; reports.forEach(r=>counts[r.suspected_issue]=(counts[r.suspected_issue]||0)+1);
  const top=Object.entries(counts).sort((a,b)=>b[1]-a[1])[0];
  $('#highIssue').textContent=top?`${top[0]} · ${top[1]} reports`:'No observations';
  $('#alertCount').textContent=(notifyRes.notifications||[]).filter(n=>!n.is_read).length;
}

function renderMap() {
  if(!map)return;
  reportLayer.clearLayers(); fieldLayer.clearLayers(); zoneLayer.clearLayers(); clusterLayer.clearLayers();
  reports.forEach(r=>{
    const marker=L.marker([r.latitude,r.longitude],{icon:markerIcon(r)});
    marker.bindPopup(`<b>${escapeHtml(r.crop_type)} · ${escapeHtml(r.suspected_issue)}</b><br>${r.severity} severity${r.is_demo?' · DEMO':''}`);
    marker.on('click',()=>openReport(r));
    reportLayer.addLayer(marker);
  });
  fields.forEach(f=>{
    if(f.boundary?.coordinates) {
      const ring=f.boundary.coordinates[0].map(p=>[p[1],p[0]]);
      L.polygon(ring,{color:'#20d9e8',weight:2,fillColor:'#20d9e8',fillOpacity:.08})
        .bindPopup(`<b>${escapeHtml(f.field_name)}</b><br>${f.area_hectares} ha approximate`).addTo(fieldLayer);
    }
  });
  for(const [color,radius] of [['#39ff88',650],['#ffb020',1250],['#ff4545',2200]]) {
    if(reports.length) L.circle([reports[0].latitude,reports[0].longitude],{radius,color,weight:1,fillOpacity:.025,dashArray:'6 8'}).addTo(zoneLayer);
  }
  clusters.forEach(c=>{
    L.circle([c.latitude,c.longitude],{radius:c.radius_km*1000,color:'#ff4545',weight:2,fillOpacity:.08,dashArray:'8 8'})
      .bindPopup(`<b>Potential cluster · DEMO</b><br>${escapeHtml(c.crop_type)} / ${escapeHtml(c.suspected_issue)}<br>${c.report_count} reports`).addTo(clusterLayer);
  });
}

function renderFieldsSelect() {
  const select=$('#fieldSelect'); if(!select)return;
  const current=select.value;
  select.innerHTML='<option value="">No field selected</option>'+fields.map(f=>`<option value="${f.id}">${escapeHtml(f.field_name)}</option>`).join('');
  if(current)select.value=current;
}
function renderNotifications(items) {
  $('#notificationList').innerHTML=items.length?items.map(n=>`
    <div class="notification-item"><span class="dot ${n.is_demo?'amber':'green'}"></span><div><b>${escapeHtml(n.title)}</b><p>${escapeHtml(n.message)}</p><small class="muted">${n.is_demo?'SIMULATED · ':' '}${new Date(n.created_at).toLocaleString()}</small></div></div>`).join(''):'<p class="muted">No notifications have been recorded.</p>';
}
function renderGuidance(items) {
  $('#guidanceList').innerHTML=items.length?items.map(g=>`
    <article class="guidance-card"><p class="eyebrow">${escapeHtml(g.verification_status)}</p><h3>${escapeHtml(g.crop_type)} · ${escapeHtml(g.pest_or_disease)}</h3><p><b>Monitoring:</b> ${escapeHtml(g.monitoring||g.symptoms_summary)}</p><p><b>Prevention:</b> ${escapeHtml(g.prevention)}</p><p><b>Treatment guidance:</b> ${escapeHtml(g.treatment_guidance||'Consult a local agricultural extension officer.')}</p><small class="muted">Source: ${escapeHtml(g.source||'Not supplied')}</small></article>`).join(''):'<p class="muted">No guidance entries are available. Consult a local agricultural extension officer.</p>';
}

function initFieldMap() {
  fieldMap=L.map('fieldMap',{zoomControl:true}).setView([30.7049,76.7189],14);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; OpenStreetMap'}).addTo(fieldMap);
  drawnItems=new L.FeatureGroup(); fieldMap.addLayer(drawnItems);
  fieldMap.addControl(new L.Control.Draw({draw:{polyline:false,circle:false,rectangle:false,circlemarker:false,marker:false},edit:{featureGroup:drawnItems}}));
  fieldMap.on(L.Draw.Event.CREATED,e=>{
    drawnItems.clearLayers(); drawnItems.addLayer(e.layer); fieldPolygon=e.layer;
    updateFieldArea();
  });
  fieldMap.on(L.Draw.Event.EDITED,updateFieldArea);
}
function updateFieldArea() {
  if(!fieldPolygon)return;
  const ring=fieldPolygon.toGeoJSON().geometry.coordinates[0];
  const lat0=ring.reduce((s,p)=>s+p[1],0)/ring.length*Math.PI/180;
  const xs=ring.map(p=>p[0]*111320*Math.cos(lat0)), ys=ring.map(p=>p[1]*111320);
  let area=0; for(let i=0;i<ring.length-1;i++)area+=xs[i]*ys[i+1]-xs[i+1]*ys[i];
  const ha=Math.abs(area)/2/10000, acres=ha*2.47105;
  $('#areaText').textContent=`Approximate area: ${ha.toFixed(3)} hectares · ${acres.toFixed(3)} acres`;
  fieldPolygon._areaHa=ha;
}

$('#fieldForm').addEventListener('submit',async e=>{
  e.preventSubmit?.();
  e.preventDefault();
  if(!fieldPolygon){toast('Draw a field boundary first');return;}
  const data=Object.fromEntries(new FormData(e.target));
  data.boundary=fieldPolygon.toGeoJSON().geometry;
  const res=await fetch('/api/fields/',{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':csrfToken()},body:JSON.stringify(data)});
  const result=await res.json();
  if(!res.ok){toast(result.error||'Unable to save field');return;}
  toast('Field boundary saved');
  refreshData();
});

// Voice-to-text
function initSpeech() {
  const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!Recognition){$('#voiceStatus').textContent='Speech recognition is unavailable in this browser. Manual text remains available.';$('#micButton').disabled=true;return;}
  $('#micButton').addEventListener('click',()=>{
    if(speechRecognition){try{speechRecognition.stop();}catch{}return;}
    speechRecognition=new Recognition();
    speechRecognition.continuous=true;speechRecognition.interimResults=true;
    speechRecognition.lang=$('#voiceLanguage').value;
    $('#micButton').classList.add('listening');$('#micButton span').textContent='Stop listening';$('#voiceStatus').textContent='Listening… You may review and edit the text.';
    speechRecognition.onresult=e=>{
      let final='',interim='';
      for(let i=e.resultIndex;i<e.results.length;i++){if(e.results[i].isFinal)final+=e.results[i][0].transcript+' ';else interim+=e.results[i][0].transcript}
      if(final){$('#voiceText').value=(($('#voiceText').value+' '+final).trim())}
      $('#voiceStatus').textContent=interim?`Recognizing: ${interim}`:'Listening…';
    };
    speechRecognition.onerror=e=>{$('#voiceStatus').textContent=e.error==='not-allowed'?'Microphone permission was denied.':'Voice recognition stopped.';stopSpeech();};
    speechRecognition.onend=stopSpeech;
    try{speechRecognition.start();}catch{stopSpeech();$('#voiceStatus').textContent='Could not start voice recognition.';}
  });
}
function stopSpeech() {
  speechRecognition=null;$('#micButton')?.classList.remove('listening');
  if($('#micButton span'))$('#micButton span').textContent='Start listening';
}

// Photos
$('#photoInput').addEventListener('change',e=>{
  const allowed=['image/jpeg','image/png','image/webp'];
  for(const file of [...e.target.files].slice(0,5-selectedPhotos.length)){
    if(!allowed.includes(file.type)){toast(`${file.name}: unsupported format`);continue;}
    if(file.size>8*1024*1024){toast(`${file.name}: exceeds 8 MB`);continue;}
    selectedPhotos.push(file);
  }
  renderPhotos();
});
function renderPhotos() {
  $('#photoPreviews').innerHTML=selectedPhotos.map((f,i)=>`<div class="photo-preview"><img src="${URL.createObjectURL(f)}" alt="Photo ${i+1} preview"><button type="button" data-remove-photo="${i}" aria-label="Remove photo">×</button></div>`).join('');
  $$('[data-remove-photo]').forEach(b=>b.onclick=()=>{selectedPhotos.splice(Number(b.dataset.removePhoto),1);renderPhotos();});
}

// MediaRecorder
$('#recordVoice').addEventListener('click',async()=>{
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder){toast('Voice recording is unavailable in this browser');return;}
  try{
    const stream=await navigator.mediaDevices.getUserMedia({audio:true});
    mediaRecorder=new MediaRecorder(stream);audioChunks=[];
    mediaRecorder.ondataavailable=e=>audioChunks.push(e.data);
    mediaRecorder.onstop=()=>{
      voiceBlob=new Blob(audioChunks,{type:mediaRecorder.mimeType||'audio/webm'});
      $('#voicePlayback').src=URL.createObjectURL(voiceBlob);$('#voicePlayback').hidden=false;
      $('#deleteVoice').disabled=false;stream.getTracks().forEach(t=>t.stop());
    };
    mediaRecorder.start();$('#recordVoice').disabled=true;$('#stopVoice').disabled=false;
  }catch{toast('Microphone permission was denied');}
});
$('#stopVoice').addEventListener('click',()=>{if(mediaRecorder?.state==='recording')mediaRecorder.stop();$('#recordVoice').disabled=false;$('#stopVoice').disabled=true;});
$('#deleteVoice').addEventListener('click',()=>{voiceBlob=null;$('#voicePlayback').hidden=true;$('#voicePlayback').removeAttribute('src');$('#deleteVoice').disabled=true;toast('Voice note removed');});

// Location
$('#useLocation').addEventListener('click',()=>{
  if(!navigator.geolocation){toast('Geolocation is unavailable');return;}
  navigator.geolocation.getCurrentPosition(p=>{
    $('#latitude').value=p.coords.latitude.toFixed(6);$('#longitude').value=p.coords.longitude.toFixed(6);
    $('#locationText').textContent=`GPS location: ${p.coords.latitude.toFixed(5)}, ${p.coords.longitude.toFixed(5)}`;
    map.setView([p.coords.latitude,p.coords.longitude],14);toast('Location captured');
  },()=>toast('Could not access location'),{enableHighAccuracy:true,timeout:10000});
});

// Offline drafts
const draftKey='cropwatch-report-draft';
function saveDraft() {
  const form=$('#reportForm'), data=Object.fromEntries(new FormData(form));
  delete data.photo; localStorage.setItem(draftKey,JSON.stringify(data));
}
$('#reportForm').addEventListener('input',saveDraft);
function restoreDraft() {
  try{const data=JSON.parse(localStorage.getItem(draftKey)||'{}');for(const [k,v] of Object.entries(data)){const el=$(`#reportForm [name="${k}"]`);if(el&&!['checkbox'].includes(el.type))el.value=v}}catch{}
}

// Report submission
$('#reportForm').addEventListener('submit',async e=>{
  e.preventDefault();
  const form=e.target;const data=new FormData(form);
  data.set('is_anonymous',form.is_anonymous?.checked?'true':'false');
  if(!data.get('latitude')||!data.get('longitude')){showFormError('Use your GPS location or select a point on the map.');return;}
  data.set('client_key',localStorage.getItem('cropwatch-client-key')||crypto.randomUUID());
  if(!localStorage.getItem('cropwatch-client-key'))localStorage.setItem('cropwatch-client-key',data.get('client_key'));
  selectedPhotos.forEach(p=>data.append('photos',p));
  if(voiceBlob){data.set('voice_note',voiceBlob,'voice-note.webm');data.set('voice_duration','0')}
  $('#formError').hidden=true;$('#formSuccess').hidden=true;
  const submit=$('#reportForm button[type="submit"]');submit.disabled=true;
  if(!navigator.onLine){saveDraft();showFormError('You are offline. Your draft and pending metadata are saved locally. Re-submit when connectivity returns.');submit.disabled=false;return;}
  try{
    const res=await postForm('/api/reports/',data);const result=await res.json();
    if(!res.ok)throw new Error(result.error||'Report could not be saved');
    $('#formSuccess').textContent=result.duplicate?'This report was already submitted; no duplicate was created.':'Report submitted successfully and saved to the CropWatch record.';
    $('#formSuccess').hidden=false;speak('Report submitted successfully');
    localStorage.removeItem(draftKey);localStorage.removeItem('cropwatch-client-key');
    form.reset();selectedPhotos=[];voiceBlob=null;renderPhotos();$('#voicePlayback').hidden=true;
    refreshData();
  }catch(err){saveDraft();showFormError(err.message+' Your draft remains saved locally.');speak('Report submission failed. Your draft remains saved.');}
  submit.disabled=false;
});
function showFormError(message){const e=$('#formError');e.textContent=message;e.hidden=false;speak(message);}

// Filters/layers/timeline/demo
['cropFilter','issueFilter','severityFilter'].forEach(id=>$('#'+id).addEventListener('change',refreshData));
$('#layerToggle').addEventListener('click',()=>$('#layerMenu').classList.toggle('open'));
$$('[data-layer]').forEach(input=>input.addEventListener('change',()=>{
  const mapBy={reports:reportLayer,fields:fieldLayer,zones:zoneLayer,clusters:clusterLayer};
  if(input.checked)map.addLayer(mapBy[input.dataset.layer]);else map.removeLayer(mapBy[input.dataset.layer]);
}));
let replayTimer;
$('#timelinePlay').addEventListener('click',()=>{
  const range=$('#timelineRange');
  clearInterval(replayTimer);range.value=0;
  replayTimer=setInterval(()=>{
    if(Number(range.value)>=3){clearInterval(replayTimer);return}
    range.value=Number(range.value)+1;updateTimeline();
  },1200);
});
$('#timelineRange').addEventListener('input',updateTimeline);
function updateTimeline(){
  const d=Number($('#timelineRange').value);
  const labels=['Day 1 · First report','Day 2 · Similar reports','Day 3 · Potential cluster','Final · Alert view'];
  $('#timelineDay').textContent=labels[d];
  if(d===0){reportLayer.clearLayers();if(reports[0])reportLayer.addLayer(L.marker([reports[0].latitude,reports[0].longitude],{icon:markerIcon(reports[0])}))}
  else renderMap();
}
$('#detectClusters').addEventListener('click',async()=>{
  const res=await fetch('/api/clusters/detect/',{method:'POST',headers:{'X-CSRFToken':csrfToken()}});
  const result=await res.json();clusters=result.clusters||[];
  $('#clusterMetric').textContent=clusters.length;renderMap();toast(`${clusters.length} cluster result(s) generated`);
});
$('#seedDemo').addEventListener('click',async()=>{
  const res=await fetch('/api/demo/seed/',{method:'POST',headers:{'X-CSRFToken':csrfToken()}});
  if(!res.ok){toast('Could not load demo');return;}
  const result=await res.json();toast('Wheat Yellow Rust DEMO scenario loaded');speak('Demonstration wheat yellow rust scenario loaded');
  $('.nav-item[data-panel="map"]').click();refreshData();
});
$('#closeModal').addEventListener('click',()=>$('#reportModal').hidden=true);
$('.modal-backdrop').addEventListener('click',()=>$('#reportModal').hidden=true);

function updateNetwork(){
  const status=$('#networkStatus');status.classList.toggle('offline',!navigator.onLine);
  status.innerHTML=navigator.onLine?'<i data-lucide="wifi"></i> Online':'<i data-lucide="wifi-off"></i> Offline';
  if(window.lucide)lucide.createIcons();
  $('#offlineBadge').textContent=navigator.onLine?'Draft storage ready':'Offline draft mode';
}
window.addEventListener('online',()=>{updateNetwork();toast('Connection restored. Retry pending report submission.')});
window.addEventListener('offline',()=>{updateNetwork();saveDraft();toast('Offline — report draft can remain on this device')});

restoreDraft();initMap();initFieldMap();initSpeech();updateNetwork();
