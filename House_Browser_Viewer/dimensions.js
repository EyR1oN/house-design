(() => {
  'use strict';
  const walls = __WALLS__;
  const api = window.VIEWER_TEST;
  const $ = id => document.getElementById(id);
  const canvas = api.renderer.domElement;
  // Build-up from the top of the concrete to the finished floor, in mm.
  const defaults = floor => ({floor, wall:5, ceiling:60, mark:1000});
  const key = 'house.dimensions.2';
  const limits = {floor:500, wall:50, ceiling:500, mark:2000};
  const params = {1:defaults(140), 2:defaults(85)};
  const valid = p => p && Object.entries(limits).every(([k,max]) =>
    Number.isInteger(p[k]) && p[k] >= (k === 'mark' ? 100 : 0) && p[k] <= max);

  try {
    const stored = localStorage.getItem(key);
    const saved = JSON.parse(stored ?? localStorage.getItem('house.dimensions.1'));
    // The old form saved both floors even when only one was edited.
    const example = defaults(120);
    for (const n of [1,2]) {
      if (!valid(saved?.[n])) continue;
      if (stored === null && Object.keys(example).every(k => saved[n][k] === example[k])) continue;
      params[n] = saved[n];
    }
  } catch { /* Storage disabled. Retain model defaults. */ }
  let wall = walls[0];
  const symbols = {FAN_POINT:'Вентиляція',SCONCE:'Бра', SOCKET:'Розетка', SWITCH:'Вимикач', PANEL:'Щиток', HOB_CONNECTION:'Електропідпал',
    DOOR:'Двері', GLAZED_DOOR:'Скляні двері', WINDOW:'Вікно'};
  const reverse = w => 'NW'.includes(w.face);
  const number = n => (n > 0 ? '+' : n === 0 ? '±' : '−') + (Math.abs(n)/1000).toFixed(3).replace('.',',');

  const ns='http://www.w3.org/2000/svg';
  $('viewport').insertAdjacentHTML('beforeend','<svg id="tape-line" hidden aria-hidden="true"></svg>');
  let unfinished=false;
  const raw=()=>unfinished;
  function layout() {
    const p = params[wall.floor], rough = raw();
    const external = ['Фасад','Балкони'].includes(wall.room);
    const trim = rough || external ? 0 : p.wall;
    const shift = sign => sign === 'i' ? trim : sign === 'o' ? -trim : 0;
    const a = wall.a + shift(wall.ends[0]), b = wall.b - shift(wall.ends[1]);
    const left = u => reverse(wall) ? b-u : u-a;
    const height = wall.floor === 1 ? 2900 : 2700;
    const top = height - (rough || external ? 0 : p.ceiling);
    const bottom = rough && !external ? -p.floor : 0;
    const points = wall.points.map(t => ({...t, x:left(t.u), bad:t.id==='E1_010_SOCKET' ||
      t.h>top || left(t.u)<0 || left(t.u)>b-a}));
    const openings = wall.openings.map(o => ({...o, x:Math.min(left(o.a),left(o.b)), width:o.b-o.a}));
    return {p, external, height, top, bottom, a, b, width:b-a, points, openings};
  }

  // Picking uses the same rays and triangles as the embedded Three.js build.
  // Ignore clipped fragments, hidden furniture and gestures used for orbiting.
  let mode = 'auto', points = [], snap = true;
  const vector = () => new api.Vector3();
  function intersect(event) {
    const rect = canvas.getBoundingClientRect(), camera = api.camera;
    const x=(event.clientX-rect.left)/rect.width*2-1;
    const y=1-(event.clientY-rect.top)/rect.height*2;
    const origin=camera.position.clone();
    const dir=vector().set(x,y,.5).unproject(camera).sub(origin).normalize();
    const ray = new api.Ray(origin,dir);
    const viewDepth = dir.dot(camera.getWorldDirection(vector()));
    const query = {ray, near:camera.near/viewDepth, far:camera.far/viewDepth}, hits=[];
    api.scene.updateMatrixWorld(true);
    for(const root of Object.values(api.models)) {
      if(!root?.visible || root.parent!==api.scene) continue;
      root.traverseVisible(node => {
        if(!node.isMesh)return;
        node.raycast(query,hits);
      });
    }
    const clipped = (hit,pt) => {
      const m = hit.object.material;
      const mat = Array.isArray(m)?m[hit.face.materialIndex]:m;
      return !mat.visible || mat.clippingPlanes?.some(p=>p.distanceToPoint(pt)<-.0001);
    };
    hits.sort((a,b)=>a.distance-b.distance);
    if(mode!=='tape' && window.HOUSE_WORK.active){
      const pin=hits.find(h=>h.object.userData.install && !clipped(h,h.point) && window.HOUSE_WORK.overlay(h.object,camera));
      if(pin){
        const part=pin.object, sel=part.userData.install;
        return {...sel,id:sel.t.id,part,mesh:part,hit:pin.point};
      }
    }
    const hit=hits.find(h=>h.face && (mode!=='tape' || !h.object.userData.install) && !clipped(h,h.point));
    if(mode!=='tape') {
      const gap=ceilingHit(query,hit?.distance ?? query.far);
      if(gap)return {lamp:gap.lamp,id:gap.lamp.id};
      if(!hit)return;
      const part=modelNode(hit.object);
      const sel=resolve(hit,dir,part.parent,event);
      const id=fixture(part,hit.object) || sel?.t?.id || part.userData.point_id;
      if(!sel && !id)return;
      return {...sel,id,part,mesh:hit.object,hit:hit.point};
    }
    if(!hit)return;
    if(snap) {
      const vertices=hit.object.geometry.attributes.position;
      let distance=event.pointerType==='touch'?18:11, nearest;
      // Only vertices on the visible plane, close to the picked surface.
      const inv=hit.object.matrixWorld.clone().invert();
      const local=hit.point.clone().applyMatrix4(inv);
      const v=vector(), temp=vector();
      for(let i=0;i<vertices.count;i++){
        v.fromBufferAttribute(vertices,i);
        if(Math.abs(temp.copy(v).sub(local).dot(hit.face.normal))>.00015) continue;
        v.applyMatrix4(hit.object.matrixWorld);
        if(v.distanceToSquared(hit.point)>.14 || clipped(hit,v))continue;
        temp.copy(v).project(camera);
        const d=Math.hypot((temp.x-x)*rect.width/2,(temp.y-y)*rect.height/2);
        if(d<distance){nearest=v.clone();distance=d;}
      }
      if(nearest)return {pos:nearest,snapped:true};
    }
    return {pos:hit.point,snapped:false};
  }
  /*__MEASURE_SCENE__*/
  function clear() {
    lines=[]; points=[]; selected=marker=null;
    overlay.replaceChildren();
    $('tape-msg').replaceChildren();
    overlay.setAttribute('hidden','');
  }

  function measure(item,rough=false) {
    clear();
    unfinished=rough;
    mode='auto';
    selected=item;
    if(item.lamp) measureLamp(item);
    else if(item.w) {wall=item.w;measureWall(item);}
    else if(item.node) measureObject(item);
    overlay.removeAttribute('hidden');
    render();
  }

  function tape(pick) {
    if(points.length===2)clear();
    points.push(pick);
    marker=pick.pos;
    lines=[];
    const msg=$('tape-msg');
    if(points.length===1)msg.textContent=(pick.snapped?'Вершина':'Поверхня')+' · виберіть другу точку';
    else {
      const delta=points[1].pos.clone().sub(points[0].pos);
      const dist=mm(delta.length());
      describe(dist+' мм',['По горизонталі '+mm(Math.hypot(delta.x,delta.z)), 'По висоті '+mm(delta.y)]);
      span(points[0].pos,points[1].pos,dist);
    }
    overlay.removeAttribute('hidden');
    render();
  }

  function save(floor,values) {
    if(!valid(values))return false;
    params[floor]=values;
    try {localStorage.setItem(key, JSON.stringify(params));} catch {return false;}
    return true;
  }
  window.HOUSE_DIMENSIONS={render,fixture,clear,measure,tape,params,save,
    walls,
    setSnap(value){snap=value;},
    pick(event,ruler=false) {
      mode=ruler?'tape':'auto';
      return intersect(event);
    }
  };
})();
