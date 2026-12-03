import * as T from 'three'
import {OrbitControls} from '/three/examples/jsm/controls/OrbitControls.js'
import {STLLoader} from '/three/examples/jsm/loaders/STLLoader.js'

const $ = s => document.querySelector(s)
const message = text => $('#status').textContent = text
async function request(url, options) {
  const response = await fetch(url, options)
  const data = await response.json()
  if (!response.ok) throw Error(data.detail || 'Request failed')
  return data
}
$('form').onsubmit = async event => {
  event.preventDefault()
  $('button').disabled = true
  message('Uploading object…')
  try {
    const job = await request('/runs',{method:'POST',body:new FormData(event.target)})
    location.search = '?run='+job.id
  } catch (error) {
    message(error.message)
    $('button').disabled = false
  }
}
const id = new URLSearchParams(location.search).get('run')
if (id) poll().catch(error=>message(error.message))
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
  message(log.points.toLocaleString()+' points · '+log.seconds+' s simulated · '+log.wall_seconds+' s processing')
  $('#cloud').href = url+'/scan.ply'
  $('#report').href = url+'/scan.json'
  $('section').hidden = false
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
  scene.add(new T.LineSegments(new T.EdgesGeometry(hall,25),
    new T.LineBasicMaterial({color:0x7892aa,transparent:true,opacity:.36})))
  scene.add(new T.Mesh(object,new T.MeshStandardMaterial({color:0xe2a762,side:T.DoubleSide})))
  const conflicts = new Set(log.collisions.flatMap(e=>e.parts))
  const heads = log.stations.map((s,i)=>{
    const base = new T.Group()
    base.applyMatrix4(new T.Matrix4().set(...s.display_pose.flat()))
    const rotating = hardware(equipment.head,conflicts.has(s.name+' scanner'))
    const rays = []
    for(let a=-60;a<=240;a+=3){
      const t=a*Math.PI/180
      rays.push(0,0,0,0,-8*Math.cos(t),8*Math.sin(t))
    }
    const field = new T.BufferGeometry()
    field.setAttribute('position',new T.Float32BufferAttribute(rays,3))
    if(!s.stopped) rotating.add(new T.LineSegments(field,new T.LineBasicMaterial({color:0x58efef,transparent:true,opacity:.32})))
    base.add(rotating)
    const alert = log.collisions.some(e=>e.parts.some(p=>p.startsWith(s.name+' ')))
    if(alert) base.add(new T.Mesh(new T.SphereGeometry(.65,12,8),new T.MeshBasicMaterial({color:0xff3232,wireframe:true})))
    scene.add(base,hardware(equipment.mounts[i],conflicts.has(s.name+' mount')))
    $('#camera').add(new Option(s.name+' · RTC360'))
    return rotating
  })
  function focus(){
    const i=$('#camera').selectedIndex-1
    if(i<0){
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
  let playing=true, elapsed=0, last=performance.now()
  $('#play').onclick=()=>{
    playing=!playing
    $('#play').textContent=playing?'Pause':'Play'
  }
  renderer.setAnimationLoop(now=>{
    if(playing) elapsed=(elapsed+Math.max(0,now-last)*.005)%log.seconds
    last=now
    heads.forEach((h,i)=>h.rotation.z=log.stations[i].stopped?0:Math.PI*elapsed/log.seconds)
    $('#time').textContent=elapsed.toFixed(1)+' / '+log.seconds+' s · 5× replay'
    if(canvas.width!==canvas.clientWidth || canvas.height!==canvas.clientHeight){
      renderer.setSize(canvas.clientWidth,canvas.clientHeight,false)
      camera.aspect=canvas.width/canvas.height
      camera.updateProjectionMatrix()
    }
    renderer.render(scene,camera)
  })
}
