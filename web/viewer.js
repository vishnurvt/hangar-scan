import * as T from 'three'
import {OrbitControls} from '/three/examples/jsm/controls/OrbitControls.js'
import {STLLoader} from '/three/examples/jsm/loaders/STLLoader.js'

const $ = s => document.querySelector(s)
function message(text, error=false) {
  $('#status').hidden=false
  $('#status').classList.toggle('warning',error)
  $('#status').textContent=text
}
const file = $('input[type=file]')
const sources = {
  pipe: '2.3 m wide · Open bore and two flanges',
  block: '45 cm long · Rotated 32° off axis',
  aircraft: '68.3 m long · About 427 MB at high density',
  '': 'Position the STL in metres, Z up. The floor center is (0, 0, 0).'
}
$('#source').onchange = () => {
  const value=$('#source').value
  file.hidden=file.disabled=Boolean(value)
  $('#hint').textContent=sources[value]
}
$('#density').onchange = () => {
  const [seconds,range]={low:[25,130], medium:[50,130], high:[100,65]}[$('#density').value]
  $('#duration').textContent=seconds+' s simulated sweep · '+range+' m range'
}
$('#source').onchange()
$('#density').onchange()
async function request(url, options) {
  const response = await fetch(url, options)
  const data = await response.json()
  if (!response.ok) throw Error(data.detail || 'Request failed')
  return data
}
$('form').onsubmit = async event => {
  event.preventDefault()
  $('button[type=submit]').disabled = true
  message('Preparing scan…')
  try {
    const body=new FormData(event.target)
    if (!file.disabled) body.delete('example')
    const job = await request('/runs',{method:'POST',body})
    location.search = '?run='+job.id
  } catch (error) {
    message(error.message,true)
    $('button[type=submit]').disabled = false
  }
}
const id = new URLSearchParams(location.search).get('run')
if (id) poll().catch(error=>message(error.message,true))
async function poll() {
  const url = '/runs/'+encodeURIComponent(id)
  let log
  while (true) {
    log = await request(url)
    if (log.status === 'complete') break
    if (log.status === 'failed') throw Error('Scan failed. Check the STL and try again.')
    message(log.status === 'queued' ? 'Queued or preparing the scene…' :
      log.stations.length+' of 8 stations complete. You can return to this URL.')
    await new Promise(resolve=>setTimeout(resolve,2000))
  }
  message(log.points.toLocaleString()+' points · '+log.seconds+' s sweep\n'+log.wall_seconds+' s processing')
  $('#runTitle').textContent='Reconstruction · '+log.density+' density'
  $('#cloud').href = url+'/scan.ply'
  $('#report').href = url+'/scan.json'
  $('#example').hidden = true
  $('section').hidden = false
  $('#events').classList.toggle('warning',log.collisions.length>0)
  $('#events').textContent = log.collisions.length ?
    log.collisions.map(e=>e.seconds+' s · '+e.parts.join(' / ')).join('\n') : 'No clearance conflicts detected.'
  await replay(url,log)
}

function hardware(data,warning) {
  const g = new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(data.vertices.flat(),3))
  g.setAttribute('color',new T.Uint8BufferAttribute(data.colors.flat(),3,true))
  g.computeVertexNormals()
  return new T.Mesh(g,new T.MeshStandardMaterial({vertexColors:!warning,color:warning?0xff2424:0xffffff}))
}

async function replay(url,log) {
  const loader = new STLLoader()
  const [hall,object,equipment] = await Promise.all([
    loader.loadAsync('/hangar'),loader.loadAsync(url+'/object.stl'),request(url+'/equipment')])
  const canvas = $('canvas')
  const renderer = new T.WebGLRenderer({canvas,antialias:true})
  const scene = new T.Scene()
  scene.background = new T.Color(0x111e2a)
  const camera = new T.PerspectiveCamera(43,1,.005,450)
  camera.up.set(0,0,1)
  const controls = new OrbitControls(camera,canvas)
  scene.add(new T.HemisphereLight(0xffffff,0xb8c6df,1.7))
  const sun = new T.DirectionalLight(0xffffff,2)
  sun.position.set(2,-3,5)
  scene.add(sun)
  const building = new T.LineSegments(new T.EdgesGeometry(hall,25),
    new T.LineBasicMaterial({color:0x7892aa,transparent:true,opacity:.36}))
  const target = new T.Mesh(object,new T.MeshStandardMaterial({
    color:0x89939c,side:T.DoubleSide,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:2}))
  scene.add(building,target)
  const palette=['#52dfff','#ff78be','#ffd65a','#86ef94','#b891ff','#ff9255','#39e7bf','#fff5ed']
  const mounts=[], fans=[]
  const conflicts = new Set(log.collisions.flatMap(e=>e.parts))
  const heads = log.stations.map((s,i)=>{
    const base = new T.Group()
    base.applyMatrix4(new T.Matrix4().set(...s.display_pose.flat()))
    const rotating = hardware(equipment.head,conflicts.has(s.name+' scanner'))
    const rays = []
    for(let a=-60;a<=240;a+=15){
      const t=a*Math.PI/180
      rays.push(0,0,0,0,-2*Math.cos(t),2*Math.sin(t))
    }
    const field = new T.BufferGeometry()
    field.setAttribute('position',new T.Float32BufferAttribute(rays,3))
    const fan=new T.LineSegments(field,new T.LineBasicMaterial({color:0x58efef,transparent:true,opacity:.48}))
    fans.push(fan)
    base.add(rotating,fan)
    const alert = log.collisions.some(e=>e.parts.some(p=>p.startsWith(s.name+' ')))
    if(alert) base.add(new T.Mesh(new T.SphereGeometry(.65,12,8),new T.MeshBasicMaterial({color:0xff3232,wireframe:true})))
    mounts.push(hardware(equipment.mounts[i],conflicts.has(s.name+' mount')))
    scene.add(base,mounts[i])
    const key=document.createElement('span')
    key.style.color=palette[i]
    key.textContent='● '+s.name+(s.stopped?' (stopped)':s.reason?' (unregistered)':'')
    $('#legend').append(key)
    $('#camera').add(new Option(s.name+' · RTC360'))
    return rotating
  })
  // Frame the uploaded model for display only. The server has finished registration.
  object.computeBoundingSphere()
  function focus(){
    const i=$('#camera').selectedIndex-2
    if(i===-2){
      const {center,radius}=object.boundingSphere
      controls.target.copy(center)
      const halfHeight=Math.tan(T.MathUtils.degToRad(camera.fov/2))
      const distance=1.1*radius/(halfHeight*Math.min(1,canvas.clientWidth/canvas.clientHeight))
      camera.position.set(.8,-1.3,.85).setLength(distance).add(center)
    } else if(i===-1){
      camera.position.set(82,-92,70)
      controls.target.set(0,0,8)
    } else {
      controls.target.copy(heads[i].parent.position)
      camera.position.copy(controls.target).add(new T.Vector3(-.38,-.55,.18))
    }
    controls.update()
  }
  $('#camera').onchange=focus
  focus()
  $('#time').textContent='Preparing preview…'
  const response=await fetch(url+'/preview.bin')
  if(!response.ok) throw Error('Could not load the measured point preview.')
  const data=await response.arrayBuffer()
  const bins=1000, histogram=new Uint32Array(data,0,bins)
  const rows=new Float32Array(data,bins*4)
  const xyz=[], colors=[], totals=[0], ends=[0]
  const shades=palette.map(c=>new T.Color(c))
  for(let b=0,j=0;b<bins;b++){
    while(j<rows.length && rows[j+4]===b){
      xyz.push(rows[j],rows[j+1],rows[j+2])
      colors.push(...shades[rows[j+3]].toArray())
      j+=5
    }
    totals.push(totals[b]+histogram[b])
    ends.push(j/5)
  }
  const geometry=new T.BufferGeometry()
  geometry.setAttribute('position',new T.Float32BufferAttribute(xyz,3))
  geometry.setAttribute('color',new T.Float32BufferAttribute(colors,3))
  const cloud=new T.Points(geometry,new T.PointsMaterial({vertexColors:true,size:2,sizeAttenuation:false}))
  scene.add(cloud)
  if(log.stations.some(s=>s.points && !s.registration))
    $('#note').textContent+=' Older run: timing is approximate and uses nominal mount positions.'
  $('#collisions').textContent=log.collisions.length
  const links=new T.LineSegments(new T.BufferGeometry(),new T.LineBasicMaterial({
    vertexColors:true,transparent:true,opacity:.42,depthWrite:false}))
  scene.add(links)
  let playing=false, progress=bins, last=performance.now(), previous=-1
  function update(){
    const b=Math.floor(progress)
    const finished=b===bins
    const angle=Math.PI*progress/bins
    heads.forEach((h,i)=>{
      h.visible=mounts[i].visible=$('#hardware').checked
      h.rotation.z=fans[i].rotation.z=log.stations[i].stopped?0:angle
      fans[i].visible=$('#planes').checked && !finished && !log.stations[i].stopped
    })
    building.visible=$('#hall').checked
    target.visible=$('#object').checked
    cloud.visible=$('#points').checked
    links.visible=$('#planes').checked && !finished
    $('#legend').hidden=!cloud.visible && !links.visible
    geometry.setDrawRange(0,ends[b])
    $('#timeline').value=b
    $('#time').textContent=(progress*log.seconds/bins).toFixed(1)+' / '+log.seconds+' s'
    $('#play').textContent=playing?'Pause':finished?'Replay':'Play'
    $('#active').textContent=(finished?0:log.stations.filter(s=>!s.stopped).length)+' / '+heads.length
    $('#count').textContent=totals[b].toLocaleString()
    $('#shown').textContent=(cloud.visible?ends[b]:0).toLocaleString()
    if(previous===b)return
    previous=b
    // Draw only actual recent returns. Never extend a beam through the object.
    const lines=[], tints=[], used=heads.map(()=>0)
    for(let k=ends[b]-1;k>=ends[Math.max(0,b-2)];k--){
      const i=rows[5*k+3]
      if(used[i]++>=5)continue
      lines.push(...heads[i].parent.position.toArray(),...xyz.slice(3*k,3*k+3))
      const color=shades[i].toArray()
      tints.push(...color,...color)
    }
    links.geometry.dispose()
    links.geometry=new T.BufferGeometry()
    links.geometry.setAttribute('position',new T.Float32BufferAttribute(lines,3))
    links.geometry.setAttribute('color',new T.Float32BufferAttribute(tints,3))
  }
  function seek(value,play){
    progress=value
    playing=play
    last=performance.now()
    update()
  }
  $('#play').onclick=()=>seek(progress===bins?0:progress,!playing)
  $('#restart').onclick=()=>seek(0,true)
  $('#end').onclick=()=>seek(bins,false)
  $('#timeline').oninput=e=>seek(Number(e.target.value),false)
  document.querySelectorAll('fieldset input').forEach(el=>el.onchange=update)
  update()
  renderer.setAnimationLoop(now=>{
    if(playing){
      progress=Math.min(bins,progress+Math.max(0,now-last)*Number($('#speed').value)/log.seconds)
      if(progress===bins)playing=false
      update()
    }
    last=now
    if(canvas.width!==canvas.clientWidth || canvas.height!==canvas.clientHeight){
      renderer.setSize(canvas.clientWidth,canvas.clientHeight,false)
      camera.aspect=canvas.width/canvas.height
      camera.updateProjectionMatrix()
    }
    renderer.render(scene,camera)
  })
}
