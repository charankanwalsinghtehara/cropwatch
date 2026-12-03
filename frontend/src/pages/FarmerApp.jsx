import { useEffect, useMemo, useRef, useState } from 'react'
import { NavLink, Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { MapContainer, TileLayer, Marker, Polygon, Circle, Popup, useMap, useMapEvents } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet.heat'
import '@geoman-io/leaflet-geoman-free'
import { Bell, Camera, ChevronRight, CircleGauge, LayoutDashboard, LogOut, Map as MapIcon, Menu, Mic, Radar, ScanLine, Satellite, ShieldCheck, Sprout, Square, UserRound, Volume2, X } from 'lucide-react'
import { api } from '../api/client'
import { useAuth } from '../context/AuthContext'

const menu = [
  ['dashboard','Dashboard',LayoutDashboard],['map','Outbreak Map',MapIcon],['report','Report issue',ScanLine],
  ['farms','My farms',Sprout],['scan','AI crop scan',Camera],['voice','Voice assistant',Mic],
  ['satellite','Satellite monitor',Satellite],['notifications','Notifications',Bell],
  ['guidance','Guidance',CircleGauge],['profile','My identity',UserRound],
]

export default function FarmerApp() {
  const auth=useAuth(), navigate=useNavigate()
  const [open,setOpen]=useState(false)
  async function logout(){await auth.logout();navigate('/')}
  return <div className="app-shell">
    <aside className={open?'sidebar open':'sidebar'}>
      <NavLink className="brand" to="/app/dashboard"><span className="brand-mark"><Sprout/></span><span><b>Crop</b>Watch</span></NavLink>
      <nav>{menu.map(([key,label,Icon])=><NavLink key={key} to={`/app/${key}`} className={({isActive})=>isActive?'nav-item active':'nav-item'}><Icon/><span>{label}</span></NavLink>)}
      {auth.is_staff&&<NavLink to="/app/officer" className={({isActive})=>isActive?'nav-item active':'nav-item'}><ShieldCheck/><span>Officer review</span></NavLink>}</nav>
      <button className="logout" onClick={logout}><LogOut/> Sign out</button>
    </aside>
    <main className="workspace">
      <header className="topbar"><button className="mobile-menu" onClick={()=>setOpen(!open)}>{open?<X/>:<Menu/>}</button><div><p className="eyebrow">COMMUNITY INTELLIGENCE</p><h1>CropWatch</h1></div><div className="top-profile"><span>{auth.profile?.farmer_id||auth.username}</span><b>{(auth.profile?.farmer_name||auth.username||'F').slice(0,1)}</b></div></header>
      <Routes>
        <Route index element={<Navigate to="dashboard" replace/>}/>
        <Route path="dashboard" element={<Dashboard/>}/>
        <Route path="map" element={<OutbreakMap/>}/>
        <Route path="report" element={<ReportPage/>}/>
        <Route path="farms" element={<FarmsPage/>}/>
        <Route path="scan" element={<ScanPage/>}/>
        <Route path="voice" element={<VoicePage/>}/>
        <Route path="satellite" element={<SatellitePage/>}/>
        <Route path="notifications" element={<NotificationsPage/>}/>
        <Route path="guidance" element={<GuidancePage/>}/>
        <Route path="profile" element={<ProfilePage/>}/>
        <Route path="officer" element={auth.is_staff?<OfficerPage/>:<Navigate to="../dashboard" replace/>}/>
      </Routes>
    </main>
  </div>
}

function PageHeader({eyebrow,title,action}){return <div className="page-header"><div><p className="eyebrow">{eyebrow}</p><h2>{title}</h2></div>{action}</div>}
function Metric({label,value}){return <article className="metric"><span>{label}</span><b>{value}</b></article>}
function Empty({text}){return <div className="empty"><Sprout/><p>{text}</p></div>}

function Dashboard(){
  const [data,setData]=useState(null)
  useEffect(()=>{api.get('/api/dashboard/').then(r=>setData(r.data)).catch(()=>setData({summary:{},recent_reports:[]}))},[])
  const s=data?.summary||{}
  return <section className="page">
    <div className="dashboard-hero"><div><p className="eyebrow">FIELD OVERVIEW</p><h2>Good to see you.</h2><p>Monitor fields and keep community reports evidence-led.</p></div></div>
    <div className="metric-grid"><Metric label="Submitted reports" value={s.submitted_reports||0}/><Metric label="Active alerts" value={s.active_clusters||0}/><Metric label="Registered farms" value={s.registered_fields||0}/><Metric label="Notifications" value={s.alerts||0}/></div>
    <div className="dashboard-grid"><article className="panel-card"><PageHeader eyebrow="RECENT ACTIVITY" title="Your reports"/>{(data?.recent_reports||[]).length?data.recent_reports.map(r=><div className="list-row" key={r.id}><span className={`severity ${r.severity}`}/><div><b>{r.crop_type} · {r.suspected_issue}</b><small>{r.verification_status}</small></div><ChevronRight/></div>):<Empty text="No reports submitted yet."/>}</article><article className="panel-card"><PageHeader eyebrow="QUICK ACTIONS" title="What do you need?"/><div className="quick-grid"><NavLink to="/app/report"><Camera/><b>Report issue</b></NavLink><NavLink to="/app/scan"><ScanLine/><b>Scan crop</b></NavLink><NavLink to="/app/farms"><Sprout/><b>Add field</b></NavLink><NavLink to="/app/map"><Radar/><b>Open map</b></NavLink></div></article></div>
  </section>
}

const severityColors={low:'#39FF88',moderate:'#FFB020',elevated:'#FF8A34',high:'#FF4545'}
function HeatLayer({points}) {
  const map=useMap()
  useEffect(()=>{
    if(!L.heatLayer)return
    const heat=L.heatLayer(points,{radius:32,maxZoom:17,blur:22,gradient:{0.3:'#39FF88',0.55:'#FFB020',0.75:'#FF8A34',1:'#FF4545'}}).addTo(map)
    return()=>map.removeLayer(heat)
  },[map,points])
  return null
}
function TileStatus({setTileError}) {
  useMapEvents({tileerror:()=>setTileError(true),tileload:()=>setTileError(false)})
  return null
}
function OutbreakMap(){
  const [reports,setReports]=useState([]),[fields,setFields]=useState([]),[clusters,setClusters]=useState([])
  const [crop,setCrop]=useState(''),[severity,setSeverity]=useState(''),[village,setVillage]=useState(''),[issue,setIssue]=useState(''),[statusFilter,setStatusFilter]=useState('')
  const [demo,setDemo]=useState(null),[tileError,setTileError]=useState(false),[timeline,setTimeline]=useState(4),[playing,setPlaying]=useState(false)
  const [layers,setLayers]=useState({reports:true,clusters:true,heat:false,fields:true,zones:true})
  async function load(){
    const params=new URLSearchParams();if(crop)params.set('crop',crop);if(severity)params.set('severity',severity)
    Promise.all([api.get(`/api/reports/?${params}`),api.get('/api/fields/'),api.get('/api/clusters/detect/'),api.get('/api/demo/status/')]).then(([r,f,c,d])=>{
      let mapped=r.data.reports||[];if(village)mapped=mapped.filter(x=>(x.village||'').toLowerCase().includes(village.toLowerCase()));if(issue)mapped=mapped.filter(x=>(x.suspected_issue||'').toLowerCase().includes(issue.toLowerCase()));if(statusFilter)mapped=mapped.filter(x=>(x.verification_status||'')===statusFilter)
      setReports(mapped);setFields(f.data.fields||[]);setClusters(c.data.clusters||[]);setDemo(d.data)
    }).catch(()=>{})
  }
  useEffect(()=>{load()},[crop,severity,village,issue,statusFilter])
  useEffect(()=>{if(!playing)return;const timer=setInterval(()=>setTimeline(v=>{if(v>=4){setPlaying(false);return 4}return v+1}),1400);return()=>clearInterval(timer)},[playing])
  const ordered=useMemo(()=>[...reports].sort((a,b)=>new Date(a.created_at)-new Date(b.created_at)),[reports])
  const visibleCount=timeline===0?1:timeline===1?3:timeline===2?6:timeline===3?9:12
  const replayReports=ordered.slice(0,visibleCount)
  const center=useMemo(()=>replayReports[0]?[replayReports[0].latitude,replayReports[0].longitude]:[30.7049,76.7189],[replayReports])
  async function seedDemo(){await api.post('/api/demo/seed/');await load()}
  async function clearDemo(){await api.post('/api/demo/clear/');await load()}
  function toggleLayer(name){setLayers(v=>({...v,[name]:!v[name]}))}
  const steps=['First report','Similar reports','Concentration','Cluster threshold','Notifications & review']
  return <section className="page map-page">
    <PageHeader eyebrow="GEOGRAPHIC INTELLIGENCE" title="Outbreak map" action={<div className="map-actions"><button className="button ghost" onClick={seedDemo}>Load DEMO</button><button className="button ghost" onClick={clearDemo}>Clear DEMO</button></div>}/>
    {demo?.demo_active&&<div className="demo-banner"><b>DEMO MODE</b><span>Greenfield Agriculture Village, Punjab · Synthetic reports · Simulated notifications</span></div>}
    <div className="map-filters"><select value={crop} onChange={e=>setCrop(e.target.value)}><option value="">All crops</option><option>Wheat</option><option>Rice</option><option>Maize</option></select><select value={severity} onChange={e=>setSeverity(e.target.value)}><option value="">All severity</option><option value="low">Low</option><option value="moderate">Moderate</option><option value="elevated">Elevated</option><option value="high">High</option></select><input value={village} onChange={e=>setVillage(e.target.value)} placeholder="Village"/><input value={issue} onChange={e=>setIssue(e.target.value)} placeholder="Pest or disease"/><select value={statusFilter} onChange={e=>setStatusFilter(e.target.value)}><option value="">Any verification</option><option value="reported">Reported</option><option value="potential">Potential</option><option value="verified">Verified</option><option value="resolved">Resolved</option></select></div>
    <div className="map-toolbar-row"><label><input type="checkbox" checked={layers.reports} onChange={()=>toggleLayer('reports')}/> Reports</label><label><input type="checkbox" checked={layers.clusters} onChange={()=>toggleLayer('clusters')}/> Clusters</label><label><input type="checkbox" checked={layers.heat} onChange={()=>toggleLayer('heat')}/> Density</label><label><input type="checkbox" checked={layers.fields} onChange={()=>toggleLayer('fields')}/> Fields</label><label><input type="checkbox" checked={layers.zones} onChange={()=>toggleLayer('zones')}/> Risk zones</label></div>
    {tileError&&<div className="tile-error">Map tiles could not load. Report and cluster details remain available. Check internet access or tile provider availability.</div>}
    <div className="map-shell"><MapContainer center={center} zoom={13} scrollWheelZoom minZoom={3}>
      <TileLayer eventHandlers={{tileerror:()=>setTileError(true),load:()=>setTileError(false)}} attribution="&copy; OpenStreetMap contributors" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/>
      <TileStatus setTileError={setTileError}/>
      {layers.fields&&fields.map(f=>f.boundary?.coordinates&&<Polygon key={f.id} positions={f.boundary.coordinates[0].map(p=>[p[1],p[0]])} pathOptions={{color:'#20D9E8',weight:2,fillOpacity:.08}}><Popup><b>{f.field_name}</b><br/>Approx. {f.area_hectares} ha{f.is_demo?' · DEMO':''}</Popup></Polygon>)}
      {layers.heat&&<HeatLayer points={replayReports.map(r=>[r.latitude,r.longitude,r.severity==='high'?1:r.severity==='elevated'?0.75:r.severity==='moderate'?0.5:0.25])}/>}
      {layers.reports&&replayReports.map(r=><Marker key={r.id} position={[r.latitude,r.longitude]} icon={L.divIcon({className:'crop-marker',html:`<span style="background:${severityColors[r.severity]||'#20D9E8'}"></span>`,iconSize:[22,22],iconAnchor:[11,11]})}><Popup><b>{r.crop_type} · {r.suspected_issue}</b><br/>Report ID: {r.id}<br/>Severity: {r.severity}<br/>Village: {r.village||'Not supplied'}<br/>{new Date(r.created_at).toLocaleString()}<br/>{r.verification_status}{r.is_demo?' · DEMO':''}<br/>{r.symptoms||'No symptom summary'}</Popup></Marker>)}
      {layers.clusters&&timeline>=3&&clusters.map(c=><Circle key={c.id} center={[c.latitude,c.longitude]} radius={c.radius_km*1000} pathOptions={{color:c.status==='verified'?'#39FF88':'#FF4545',dashArray:'8 8',fillOpacity:.08}}><Popup><b>{c.is_demo?'DEMO ':''}Potential cluster</b><br/>Report count: {c.report_count}<br/>{c.crop_type} · {c.suspected_issue}<br/>Status: {c.status}</Popup></Circle>)}
      {layers.zones&&replayReports.length>0&&<Circle center={[replayReports[0].latitude,replayReports[0].longitude]} radius={650} pathOptions={{color:'#FFB020',weight:1,dashArray:'5 8',fillOpacity:.03}}/>}
    </MapContainer></div>
    <div className="timeline-panel"><button className="button ghost" onClick={()=>setPlaying(!playing)}>{playing?'Pause':'Play'}</button><button className="button ghost" onClick={()=>{setPlaying(false);setTimeline(0)}}>Restart</button><input type="range" min="0" max="4" value={timeline} onChange={e=>setTimeline(Number(e.target.value))}/><b>{steps[timeline]}</b></div>
  </section>
}

function ReportMapPicker({location,setLocation}){
  function ClickPicker(){useMapEvents({click:e=>setLocation({latitude:e.latlng.lat.toFixed(6),longitude:e.latlng.lng.toFixed(6)})});return location.latitude?<Marker position={[Number(location.latitude),Number(location.longitude)]}/>:null}
  return <div className="report-map"><MapContainer center={[30.7049,76.7189]} zoom={13}><TileLayer attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/><ClickPicker/></MapContainer></div>
}

function ReportPage(){
  const [fields,setFields]=useState([]),[photos,setPhotos]=useState([]),[voiceNote,setVoiceNote]=useState(null)
  const [location,setLocation]=useState({latitude:'',longitude:''}),[transcript,setTranscript]=useState('')
  const [error,setError]=useState(''),[success,setSuccess]=useState('')
  const recorderRef=useRef(null),chunksRef=useRef([])
  useEffect(()=>{api.get('/api/fields/').then(r=>setFields(r.data.fields||[])).catch(()=>{})},[])
  function gps(){if(!navigator.geolocation){setError('Geolocation unavailable');return}navigator.geolocation.getCurrentPosition(p=>setLocation({latitude:p.coords.latitude.toFixed(6),longitude:p.coords.longitude.toFixed(6)}),()=>setError('Could not access GPS'),{enableHighAccuracy:true})}
  function listen(){const R=window.SpeechRecognition||window.webkitSpeechRecognition;if(!R){setError('Speech recognition unavailable. Typed text remains available.');return}const r=new R();r.lang=document.querySelector('#report-language')?.value||'en-IN';r.interimResults=true;r.onresult=e=>setTranscript([...e.results].map(x=>x[0].transcript).join(' '));r.onerror=e=>setError(`Recognition stopped: ${e.error}`);r.start()}
  async function record(){if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder){setError('Voice recording unavailable');return}try{const stream=await navigator.mediaDevices.getUserMedia({audio:true});const rec=new MediaRecorder(stream);chunksRef.current=[];rec.ondataavailable=e=>chunksRef.current.push(e.data);rec.onstop=()=>{setVoiceNote(new Blob(chunksRef.current,{type:rec.mimeType||'audio/webm'}));stream.getTracks().forEach(t=>t.stop())};rec.start();recorderRef.current=rec}catch{setError('Microphone permission denied')}}
  function stop(){if(recorderRef.current?.state==='recording')recorderRef.current.stop()}
  async function submit(e){e.preventDefault();setError('');setSuccess('');const data=new FormData(e.target);if(!location.latitude||!location.longitude){setError('Use GPS or select a point on the map');return}data.set('latitude',location.latitude);data.set('longitude',location.longitude);data.set('client_key',crypto.randomUUID());data.set('voice_transcription',transcript);photos.forEach(p=>data.append('photos',p));if(voiceNote)data.set('voice_note',voiceNote,'voice-note.webm');try{await api.post('/api/reports/',data);setSuccess('Report submitted and saved successfully');e.target.reset();setPhotos([]);setVoiceNote(null);setTranscript('')}catch(err){setError(err.response?.data?.error||'Report submission failed')}}
  return <section className="page"><div className="form-shell"><PageHeader eyebrow="FIELD OBSERVATION" title="Report a crop problem"/><form onSubmit={submit}>
    <div className="form-grid"><label>Crop *<select name="crop_type" required><option value="">Select crop</option><option>Wheat</option><option>Rice</option><option>Maize</option><option>Cotton</option></select></label><label>Suspected pest/disease *<input name="suspected_issue" required/></label><label>Severity *<select name="severity" required><option value="">Select severity</option><option value="low">Low</option><option value="moderate">Moderate</option><option value="elevated">Elevated</option><option value="high">High</option></select></label><label>Associated farm<select name="associated_field"><option value="">No field selected</option>{fields.map(f=><option key={f.id} value={f.id}>{f.field_name}</option>)}</select></label></div>
    <div className="form-grid"><label>Village / locality<input name="village" placeholder="Village or approximate area"/></label></div>
    <label>Symptoms<textarea name="symptoms" rows="3"/></label><label>Additional observations<textarea name="description" rows="3"/></label>
    <div className="voice-report"><div className="voice-report-head"><div><b>Voice-assisted description</b><small>Review transcription before submitting.</small></div><select id="report-language"><option value="en-IN">English</option><option value="hi-IN">Hindi</option><option value="pa-IN">Punjabi</option></select></div><textarea value={transcript} onChange={e=>setTranscript(e.target.value)} rows="4" placeholder="Speak or type observations..."/><button type="button" className="button ghost" onClick={listen}><Mic/> Start listening</button></div>
    <div className="location-card"><div><b>Report location</b><p>{location.latitude?`${location.latitude}, ${location.longitude}`:'GPS or map point required'}</p></div><button type="button" className="button ghost" onClick={gps}>Use my location</button></div><ReportMapPicker location={location} setLocation={setLocation}/>
    <div className="upload-grid"><div className="upload-card"><label htmlFor="photos"><Camera/><b>Photographs</b><small>JPEG, PNG or WebP · up to 5</small></label><input id="photos" type="file" accept="image/jpeg,image/png,image/webp" capture="environment" multiple onChange={e=>setPhotos([...e.target.files].slice(0,5))}/>{photos.length>0&&<div className="photo-list">{photos.map(p=><span key={p.name}>{p.name}</span>)}</div>}</div><div className="upload-card voice-note-card"><b>Optional voice note</b><div className="voice-actions"><button type="button" className="button ghost" onClick={record}><Mic/> Record</button><button type="button" className="button ghost" onClick={stop}><Square/> Stop</button>{voiceNote&&<button type="button" className="button ghost" onClick={()=>setVoiceNote(null)}>Remove</button>}</div></div></div>
    {error&&<p className="form-error">{error}</p>}{success&&<p className="form-success">{success}</p>}<button className="button primary full" type="submit">Submit report</button>
  </form></div></section>
}

function FarmsPage(){
  const [fields,setFields]=useState([]),[boundary,setBoundary]=useState(null),[status,setStatus]=useState('')
  const [form,setForm]=useState({field_name:'',crop_type:'Wheat',sowing_date:'',irrigation:''})
  async function load(){try{const r=await api.get('/api/fields/');setFields(r.data.fields||[])}catch{setStatus('Could not load saved fields')}}
  useEffect(()=>{load()},[])
  function onBoundary(value){setBoundary(value);setStatus(value?'Field boundary drawn — ready to save':'Boundary removed')}
  async function submit(e){
    e.preventDefault()
    if(!boundary){setStatus('Draw a field boundary before saving');return}
    try{await api.post('/api/fields/',{...form,boundary});setBoundary(null);setStatus('Field boundary saved successfully');setForm({field_name:'',crop_type:'Wheat',sowing_date:'',irrigation:''});await load()}
    catch(err){setStatus(err.response?.data?.error||'Could not save field')}
  }
  async function remove(id){if(confirm('Delete this field?')){try{await api.delete(`/api/fields/${id}/`);await load();setStatus('Field deleted')}catch{setStatus('Could not delete field')}}}
  return <section className="page">
    <PageHeader eyebrow="GEOSPATIAL RECORD" title="My farms"/>
    <div className="farms-grid">
      <div className="panel-card"><FieldDrawMap onBoundary={onBoundary}/></div>
      <form className="panel-card" onSubmit={submit}>
        <h3>Add a farm</h3>
        <label>Farm name<input value={form.field_name} onChange={e=>setForm({...form,field_name:e.target.value})} required/></label>
        <label>Crop<select value={form.crop_type} onChange={e=>setForm({...form,crop_type:e.target.value})}><option>Wheat</option><option>Rice</option><option>Maize</option><option>Cotton</option></select></label>
        <label>Sowing date<input type="date" value={form.sowing_date} onChange={e=>setForm({...form,sowing_date:e.target.value})}/></label>
        <label>Irrigation<select value={form.irrigation} onChange={e=>setForm({...form,irrigation:e.target.value})}><option value="">Not specified</option><option>Canal</option><option>Drip</option><option>Sprinkler</option><option>Rain-fed</option></select></label>
        {status&&<p className={status.toLowerCase().includes('could not')||status.toLowerCase().includes('before')||status.toLowerCase().includes('couldn')?'form-error':'form-success'}>{status}</p>}
        <button className="button primary full">Save boundary</button>
      </form>
    </div>
    <div className="field-list">{fields.map(f=><article key={f.id}><div><b>{f.field_name}</b><p>{f.crop_type} · approx. {f.area_hectares} ha · {f.farm_id}</p></div><button onClick={()=>remove(f.id)}>Delete</button></article>)}</div>
  </section>
}

function FieldDrawMap({onBoundary}) {
  function DrawControls() {
    const map=useMap()
    useEffect(()=>{
      if(!map.pm) return
      map.pm.addControls({
        position:'topleft',
        drawMarker:false,
        drawCircleMarker:false,
        drawPolyline:false,
        drawRectangle:false,
        drawCircle:false,
        drawText:false,
        drawPolygon:true,
        editMode:true,
        dragMode:false,
        cutPolygon:false,
        rotateMode:false,
        removalMode:true,
      })
      function created(e) {
        map.pm.getGeomanLayers().forEach(layer=>{
          if(layer !== e.layer) map.removeLayer(layer)
        })
        onBoundary(e.layer.toGeoJSON().geometry)
      }
      function edited() {
        const layer=map.pm.getGeomanLayers()[0]
        if(layer) onBoundary(layer.toGeoJSON().geometry)
      }
      map.on('pm:create',created)
      map.on('pm:edit',edited)
      map.on('pm:remove',()=>onBoundary(null))
      return ()=>{
        map.off('pm:create',created)
        map.off('pm:edit',edited)
        map.off('pm:remove')
        if(map.pm) map.pm.removeControls()
      }
    },[map,onBoundary])
    return null
  }
  return <MapContainer center={[30.7049,76.7189]} zoom={14} scrollWheelZoom>
    <TileLayer attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/>
    <DrawControls/>
  </MapContainer>
}

function ScanPage(){
  const [fields,setFields]=useState([]),[preview,setPreview]=useState(''),[result,setResult]=useState(null),[history,setHistory]=useState([]),[error,setError]=useState(''),[phase,setPhase]=useState('')
  useEffect(()=>{api.get('/api/fields/').then(r=>setFields(r.data.fields||[])).catch(()=>{});api.get('/api/ai/analyses/').then(r=>setHistory(r.data.analyses||[])).catch(()=>{})},[])
  async function submit(e){
    e.preventDefault();setError('');setResult(null)
    const data=new FormData(e.target)
    if(!data.get('image')?.size){setError('Select a crop photograph');return}
    setPhase('Uploading photograph')
    try{
      setPhase('Validating image')
      const r=await api.post('/api/ai/analyze/',data,{onUploadProgress:p=>{if(p.loaded&&p.total)setPhase(`Uploading photograph ${Math.round(p.loaded/p.total*100)}%`)}})
      setPhase('Preparing result');setResult(r.data.analysis)
      setHistory(h=>[r.data.analysis,...h])
    }catch(err){
      const status=err.response?.status
      if(status===503){setResult({processing_status:'model_unavailable',result:{status:'model_unavailable',message:err.response?.data?.analysis?.result?.message||'No verified local AI model is configured.'},predicted_label:'',confidence:null})}
      setError(err.response?.data?.error||err.response?.data?.analysis?.result?.message||'Scan could not be submitted')
    }finally{setPhase('')}
  }
  async function feedback(analysisId,value){await api.post(`/api/ai/analyses/${analysisId}/feedback/`,{feedback:value});setHistory(h=>h.map(a=>a.id===analysisId?{...a,feedback:value}:a));if(result?.id===analysisId)setResult({...result,feedback:value})}
  return <section className="page"><div className="form-shell">
    <PageHeader eyebrow="AI CROP ASSISTANT" title="Identify a pest or disease"/>
    <form onSubmit={submit}>
      <div className="form-grid"><label>Crop<select name="crop_type"><option value="">Unknown</option><option>Wheat</option><option>Rice</option><option>Maize</option><option>Cotton</option></select></label><label>Field<select name="farm"><option value="">No field</option>{fields.map(f=><option key={f.id} value={f.id}>{f.field_name}</option>)}</select></label></div>
      <label>Symptoms<textarea name="symptoms" rows="3"/></label>
      <label className="upload-zone" htmlFor="scan-image"><Camera/><b>Take or upload photograph</b><small>JPEG, PNG or WebP · 10 MB maximum</small></label>
      <input id="scan-image" name="image" type="file" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={e=>{const f=e.target.files[0];if(f){if(f.size>10*1024*1024){setError('Image exceeds 10 MB');e.target.value='';return}setPreview(URL.createObjectURL(f));setError('')}}}/>
      {preview&&<img className="preview" src={preview} alt="Crop scan preview"/>}
      {phase&&<p className="form-message">{phase}</p>}
      {error&&<p className="form-error">{error}</p>}
      <button className="button primary full" type="submit">Analyze photograph</button>
    </form>
    {result&&<article className="analysis-result">
      {result.processing_status==='model_unavailable'?<><p className="eyebrow">MODEL UNAVAILABLE</p><h3>No verified inference result</h3><p>{result.result?.message||'No verified local AI model is configured.'}</p></>:<>
      <p className="eyebrow">{result.prediction_category==='model_prediction'? 'PRELIMINARY MODEL IDENTIFICATION':'IDENTIFICATION'}</p>
      <h3>{result.result?.identification?.common_name||result.predicted_label||'Identification pending'}</h3>
      {result.scientific_name&&<p><b>Scientific name:</b> {result.scientific_name}</p>}
      {result.confidence!=null&&<p><b>Model confidence:</b> {Math.round(result.confidence*100)}%</p>}
      <div className="severity-badge">{result.result?.severity||'UNASSESSED'}</div>
      <p className="muted">{result.result?.severity_note}</p>
      {result.result?.knowledge&&<div className="knowledge-result">
        {result.result.knowledge.affected_crops?.length>0&&<p><b>Affected crops:</b> {result.result.knowledge.affected_crops.join(', ')}</p>}
        {result.result.knowledge.symptoms&&<p><b>Symptoms:</b> {result.result.knowledge.symptoms}</p>}
        {result.result.knowledge.crop_damage&&<p><b>Crop damage:</b> {result.result.knowledge.crop_damage}</p>}
        {result.result.knowledge.lifecycle&&<p><b>Lifecycle:</b> {result.result.knowledge.lifecycle}</p>}
        {result.result.knowledge.spread_mechanisms&&<p><b>Spread:</b> {result.result.knowledge.spread_mechanisms}</p>}
        {result.result.knowledge.prevention&&<p><b>Prevention:</b> {result.result.knowledge.prevention}</p>}
        {result.result.knowledge.integrated_pest_management&&<p><b>Integrated management:</b> {result.result.knowledge.integrated_pest_management}</p>}
        {result.result.knowledge.safe_management_recommendations&&<p><b>Safe next steps:</b> {result.result.knowledge.safe_management_recommendations}</p>}
        {result.result.knowledge.reference&&<p><b>Reference:</b> {result.result.knowledge.reference.organization} — <a href={result.result.knowledge.reference.url} target="_blank" rel="noreferrer">{result.result.knowledge.reference.title}</a></p>}
      </div>}
      <p className="muted">{result.result?.disclaimer}</p>
      {result.id&&<div className="voice-actions"><button type="button" className="button ghost" onClick={()=>feedback(result.id,'correct')}>Result seems correct</button><button type="button" className="button ghost" onClick={()=>feedback(result.id,'incorrect')}>Result seems incorrect</button></div>}
      </>}
    </article>}
    {history.length>0&&<div className="analysis-history"><h3>Analysis history</h3>{history.map(a=><button key={a.id} className="history-row" onClick={()=>setResult(a)}><span>{a.predicted_label||'Model unavailable'}</span><small>{new Date(a.created_at).toLocaleString()} · {a.expert_verification_status}</small></button>)}</div>}
  </div></section>
}

function VoicePage(){const [text,setText]=useState(''),[language,setLanguage]=useState('en-IN'),[status,setStatus]=useState('Microphone support depends on browser');function listen(){const R=window.SpeechRecognition||window.webkitSpeechRecognition;if(!R){setStatus('Speech recognition unavailable');return}const r=new R();r.lang=language;r.interimResults=true;r.onstart=()=>setStatus('Listening...');r.onresult=e=>setText([...e.results].map(x=>x[0].transcript).join(' '));r.onerror=e=>setStatus(`Recognition stopped: ${e.error}`);r.start()}function speak(){if(!text||!window.speechSynthesis){setStatus('Enter text to read aloud');return}speechSynthesis.cancel();speechSynthesis.speak(new SpeechSynthesisUtterance(text))}return <section className="page"><div className="voice-shell"><div className="voice-orb"><Mic/></div><p className="eyebrow">VOICE ASSISTANT</p><h2>Talk to CropWatch</h2><label>Recognition language<select value={language} onChange={e=>setLanguage(e.target.value)}><option value="en-IN">English</option><option value="hi-IN">Hindi</option><option value="pa-IN">Punjabi</option></select></label><textarea value={text} onChange={e=>setText(e.target.value)} rows="5"/><p className="muted">{status}</p><div className="voice-actions"><button className="button primary" onClick={listen}><Mic/> Listen</button><button className="button ghost" onClick={speak}><Volume2/> Read text</button></div></div></section>}

function SatellitePage(){
  const [fields,setFields]=useState([]),[field,setField]=useState(null),[detail,setDetail]=useState(null),[notice,setNotice]=useState('Select a field to view its satellite imagery.')
  const [tileError,setTileError]=useState(false)
  useEffect(()=>{api.get('/api/fields/').then(r=>setFields(r.data.fields||[])).catch(()=>{})},[])
  async function select(id){
    const selected=fields.find(f=>String(f.id)===id)||null
    setField(selected)
    setTileError(false)
    if(!selected){setDetail(null);setNotice('Select a field to view its satellite imagery.');return}
    try{
      const r=await api.get(`/api/satellite/${id}/`)
      setDetail(r.data)
      setNotice(r.data.notice)
    }catch{
      setDetail(null)
      setNotice('Satellite information could not be loaded.')
    }
  }
  const center=field?.boundary?.coordinates?.[0]?.[0]
    ? [field.boundary.coordinates[0][0][1],field.boundary.coordinates[0][0][0]]
    : [30.7049,76.7189]
  const tileUrl=detail?.tile_url
  return <section className="page">
    <PageHeader eyebrow="SATELLITE FIELD INTELLIGENCE" title="Vegetation monitoring"/>
    <div className="satellite-grid">
      <div className="satellite-map-card">
        {tileError&&<div className="tile-error">Satellite imagery tiles could not load. The field boundary and details remain available.</div>}
        <MapContainer center={center} zoom={field?17:13} scrollWheelZoom>
          {tileUrl
            ? <TileLayer attribution={detail.provider||'Satellite imagery provider'} url={tileUrl} eventHandlers={{tileerror:()=>setTileError(true),load:()=>setTileError(false)}}/>
            : <TileLayer attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/>}
          {field?.boundary?.coordinates&&<Polygon positions={field.boundary.coordinates[0].map(p=>[p[1],p[0]])} pathOptions={{color:'#39FF88',weight:3,fillOpacity:.08}}/>}
        </MapContainer>
      </div>
      <article className="panel-card">
        <label>Select field<select onChange={e=>select(e.target.value)} value={field?.id||''}><option value="">Select a field</option>{fields.map(f=><option key={f.id} value={f.id}>{f.field_name}</option>)}</select></label>
        <h3>{field?.field_name||'No field selected'}</h3>
        {field&&<p className="muted">{field.crop_type||'Crop not specified'} · approx. {field.area_hectares} ha</p>}
        <p className="muted">{notice}</p>
        {detail?.observations?.length===0&&<p className="muted">Historical processed observations: unavailable. No synthetic NDVI values are shown.</p>}
        {detail?.provider&&<p className="muted">Imagery provider: {detail.provider}</p>}
        <p className="muted">NDVI requires processed Sentinel-2 or equivalent bands. It measures vegetation greenness and does not directly diagnose disease.</p>
      </article>
    </div>
  </section>
}

function NotificationsPage(){const [items,setItems]=useState([]);useEffect(()=>{api.get('/api/notifications/').then(r=>setItems(r.data.notifications||[])).catch(()=>{})},[]);return <section className="page"><PageHeader eyebrow="NOTIFICATION CENTRE" title="Community alerts"/>{items.length?<div className="notification-list">{items.map(n=><article key={n.id} className="notification"><span className={n.is_demo?'demo':'real'}>{n.is_demo?'DEMO':'IN-APP'}</span><div><b>{n.title}</b><p>{n.message}</p><small>{new Date(n.created_at).toLocaleString()}</small></div></article>)}</div>:<Empty text="No notifications have been recorded."/>}</section>}

function GuidancePage(){const [items,setItems]=useState([]),[query,setQuery]=useState('');useEffect(()=>{api.get('/api/guidance/').then(r=>setItems(r.data.guidance||[])).catch(()=>{})},[]);const filtered=items.filter(g=>`${g.crop_type} ${g.pest_or_disease}`.toLowerCase().includes(query.toLowerCase()));return <section className="page"><PageHeader eyebrow="AGRICULTURAL GUIDANCE" title="Reference library"/><input className="search" placeholder="Search crop or issue" value={query} onChange={e=>setQuery(e.target.value)}/><div className="guidance-grid">{filtered.map((g,i)=><article className="guidance-card" key={i}><p className="eyebrow">{g.verification_status}</p><h3>{g.crop_type} · {g.pest_or_disease}</h3><p><b>Symptoms:</b> {g.symptoms_summary}</p><p><b>Prevention:</b> {g.prevention}</p><p><b>Next step:</b> {g.treatment_guidance||'Consult a local agricultural expert.'}</p><small>Source: {g.source||'Not supplied'}</small></article>)}</div></section>}

function ProfilePage(){const [profile,setProfile]=useState(null);useEffect(()=>{api.get('/api/profile/').then(r=>setProfile(r.data)).catch(()=>{})},[]);if(!profile)return <section className="page"><Empty text="Sign in to view your identity."/></section>;return <section className="page"><div className="identity-card"><p className="eyebrow">CROPWATCH IDENTIFICATION</p><div className="identity-top"><div><small>Farmer ID</small><h2>{profile.farmer_id}</h2></div><div className="avatar">{profile.farmer_name?.[0]||'F'}</div></div><h3>{profile.farmer_name}</h3><div className="identity-grid"><Metric label="Registered farms" value={profile.farm_count}/><Metric label="Submitted reports" value={profile.report_count}/><Metric label="Account status" value={profile.account_status}/></div><div className="verification-code"><small>SAFE VERIFICATION IDENTIFIER</small><b>{profile.farmer_id}</b></div></div></section>}

function OfficerPage(){const [reports,setReports]=useState([]),[clusters,setClusters]=useState([]);async function load(){const [r,c]=await Promise.all([api.get('/api/reports/'),api.get('/api/clusters/detect/')]);setReports(r.data.reports||[]);setClusters(c.data.clusters||[])}useEffect(()=>{load()},[]);async function reviewReport(id,action){try{await api.post(`/api/reports/${id}/review/`,{action});await load()}catch(err){alert(err.response?.data?.error||'Officer action failed')}}async function reviewCluster(id,action){try{await api.post(`/api/clusters/${id}/verify/`,{action});await load()}catch(err){alert(err.response?.data?.error||'Officer action failed')}}return <section className="page"><PageHeader eyebrow="OFFICER WORKSPACE" title="Verification queue"/><div className="officer-grid"><article className="panel-card"><h3>Reports requiring review</h3>{reports.filter(r=>r.verification_status==='reported'||r.verification_status==='potential').map(r=><div className="review-row" key={r.id}><div><b>{r.crop_type} · {r.suspected_issue}</b><p>{r.severity} severity · {r.verification_status}</p></div><button className="button ghost" onClick={()=>reviewReport(r.id,'verify')}>Verify</button><button className="button reject" onClick={()=>reviewReport(r.id,'reject')}>Reject</button></div>)}</article><article className="panel-card"><h3>Potential clusters</h3>{clusters.map(c=><div className="review-row" key={c.id}><div><b>{c.crop_type} · {c.suspected_issue}</b><p>{c.report_count} reports · {c.status}</p></div><button className="button ghost" onClick={()=>reviewCluster(c.id,'verify')}>Alert</button><button className="button reject" onClick={()=>reviewCluster(c.id,'resolve')}>Resolve</button></div>)}</article></div></section>}
