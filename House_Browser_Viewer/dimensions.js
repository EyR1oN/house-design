(() => {
  'use strict';
  const walls = __WALLS__;
  const api = window.VIEWER_TEST;
  const $ = id => document.getElementById(id);
  const canvas = api.renderer.domElement;
  const defaults = () => ({floor:120, wall:5, ceiling:60, mark:1000});
  const key = 'house.dimensions.1';
  const limits = {floor:500, wall:50, ceiling:500, mark:2000};
  const params = {1:defaults(), 2:defaults()};
  const valid = p => p && Object.entries(limits).every(([k,max]) =>
    Number.isInteger(p[k]) && p[k] >= (k === 'mark' ? 100 : 0) && p[k] <= max);
  let persistent = true;
  try {
    const saved = JSON.parse(localStorage.getItem(key));
    for (const n of [1,2]) if (valid(saved?.[n])) params[n] = saved[n];
  } catch { persistent = false; }
  let wall = walls[0], focus = null;
  const symbols = {SCONCE:'Бра', SOCKET:'Розетка', SWITCH:'Вимикач', PANEL:'Щиток', HOB_CONNECTION:'Плита',
    DOOR:'Двері', GLAZED_DOOR:'Скляні двері', WINDOW:'Вікно'};
  const level = () => Number(document.querySelector('[data-floor].active').dataset.floor);
  const opt = (value,text) => new Option(text, value);
  const byRoom = () => walls.filter(w => w.floor === wall.floor && w.room === wall.room);
  const byFloor = () => walls.filter(w => w.floor === wall.floor);
  const reverse = w => 'NW'.includes(w.face);
  const number = n => (n > 0 ? '+' : n === 0 ? '±' : '−') + (Math.abs(n)/1000).toFixed(3).replace('.',',');
  const roomKeys = {kitchen:'Кухня', living:'Вітальня', entry:'Передпокій', bedroom:'Спальня',
    office:'Кабінет', wardrobe:'Гардеробна', child:'Дитяча', laundry:'Пральня'};

  document.body.insertAdjacentHTML('beforeend', `
    <dialog id="dims" aria-labelledby="dim-title">
      <div class="d-top">
        <h2 id="dim-title">Розміри</h2>
        <button id="d-options" title="Параметри поверху">${$('settings-toggle').querySelector('svg').outerHTML}Рівні</button>
        <button id="d-close" aria-label="Закрити креслення">×</button>
      </div>
      <div class="d-content">
        <div class="d-bar">
          <button id="d-ruler">${$('measure-toggle').querySelector('svg').outerHTML}Рулетка 3D</button>
          <button id="d-pick">До моделі 3D</button>
        </div>
        <div class="d-select">
          <select id="d-floor" aria-label="Поверх креслення"><option value="1">1 поверх</option><option value="2">2 поверх</option></select>
          <select id="d-room" aria-label="Приміщення"></select>
          <div class="d-strip">
            <button id="d-prev" aria-label="Попередня стіна">‹</button>
            <select id="d-wall" aria-label="Стіна"></select>
            <button id="d-next" aria-label="Наступна стіна">›</button>
          </div>
        </div>
        <div id="d-print-name"></div>
        <div class="d-main">
          <section class="d-paper">
            <div class="d-heading">
              <div class="d-switch"><button id="d-clean" aria-pressed="true">Чистові</button><button id="d-raw" aria-pressed="false">Чорнові</button></div>
              <span id="d-size"></span>
            </div>
            <svg id="d-view" role="img" aria-label="Фронтальна розгортка стіни"></svg>
            <div id="d-levels"></div>
          </section>
          <section class="d-info">
            <div class="d-caption">На стіні · мм <button id="d-print">Друк / PDF</button></div>
            <div id="d-list"></div>
          </section>
        </div>
        <div class="d-note">
          <span class="d-blue">● За проєктом</span>　<span class="d-amber">● Попередньо</span>　<span class="d-red">● Перевірити</span>
          <p id="d-help"></p>
          <p>Ескіз без натурних замірів. Перед монтажем перевірити розміри та електроточки на об’єкті.</p>
        </div>
      </div>
    </dialog>
    <dialog id="d-config" aria-labelledby="d-param-title">
      <form id="d-form">
        <div class="d-top"><h2 id="d-param-title">Рівні</h2><button type="button" id="d-cancel" aria-label="Скасувати">×</button></div>
        <div class="d-fields">
          <strong class="d-amber">Попередні значення · мм</strong>
          <label>Від бетону до чистої підлоги<input name="floor" type="number" min="0" max="500" required inputmode="numeric"></label>
          <button type="button" id="d-model"></button>
          <label>Оздоблення кожної стіни<input name="wall" type="number" min="0" max="50" required inputmode="numeric"></label>
          <label>Опускання стелі<input name="ceiling" type="number" min="0" max="500" required inputmode="numeric"></label>
          <label>Контрольна лінія від чистої підлоги<input name="mark" type="number" min="100" max="2000" required inputmode="numeric"></label>
          <p class="d-note">Чиста підлога — фіксований нуль поверху. Змінюються розрахунки креслення, геометрія 3D залишається проєктною. Враховуйте тільки майбутні шари поверх штукатурки.</p>
          <div class="d-bar"><button type="button" id="d-default">Початкові</button><button type="submit">Застосувати</button></div>
        </div>
      </form>
    </dialog>
    <div id="tape" hidden>
      <div id="tape-msg" role="status"></div>
      <div class="d-bar">
        <select id="t-mode" aria-label="Що виміряти">
          <option value="auto">Усе</option>
          <option value="electric">Електрика</option>
          <option value="light">Світло</option>
          <option value="wall">Стіни</option>
          <option value="opening">Прорізи</option>
          <option value="object">Меблі</option>
          <option value="levels">Рівні</option>
          <option value="tape">Рулетка</option>
        </select>
        <button id="t-base" title="Змінити основу вимірів">Чистові</button>
        <button id="t-options" aria-label="Налаштувати рівні" title="Рівні"></button>
        <button id="t-back" title="Креслення стіни для друку">Друк</button>
        <button id="t-snap" aria-pressed="true">Прив’язка</button>
        <button id="t-clear" title="Скинути вимір" aria-label="Скинути вимір">↺</button>
        <button id="t-end" aria-label="Закінчити вимірювання">×</button>
      </div>
    </div>`);
  $('viewport').insertAdjacentHTML('beforeend','<svg id="tape-line" hidden aria-hidden="true"></svg>');
  const dialog = $('dims'), config = $('d-config'), form = $('d-form');
  const raw = () => $('d-raw').getAttribute('aria-pressed') === 'true';
  function fields(p) {
    for (const k of Object.keys(limits)) form.elements[k].value = p[k];
  }
  $('d-options').onclick = () => {
    const n = wall.floor, layer = n === 1 ? 140 : 85;
    $('d-param-title').textContent = `Рівні · ${n} поверх`;
    fields(params[n]);
    $('d-model').textContent = `Підставити шар з 3D · ${layer} мм`;
    $('d-model').onclick = () => form.elements.floor.value = layer;
    config.showModal();
  };
  $('d-default').onclick = () => fields(defaults());
  $('d-cancel').onclick = () => config.close();
  form.onsubmit = event => {
    event.preventDefault();
    const p = Object.fromEntries([...new FormData(form)].map(([k,v]) => [k, Number(v)]));
    if (!valid(p)) return;
    params[wall.floor] = p;
    try { localStorage.setItem(key, JSON.stringify(params)); persistent = true; }
    catch { persistent = false; }
    config.close();
    draw();
    if (!dialog.open) refresh();
  };
  $('d-close').onclick = () => dialog.close();
  $('d-print').onclick = () => window.print();
  window.addEventListener('beforeprint',()=>{if(dialog.open)draw();});
  window.addEventListener('afterprint',()=>{if(dialog.open)draw();});
  function choose(w, selected = null) {
    wall = w;
    focus = selected;
    $('d-floor').value = wall.floor;
    const rooms = [...new Set(byFloor().map(i => i.room))];
    $('d-room').replaceChildren(...rooms.map(r => opt(r,r)));
    $('d-room').value = wall.room;
    const group = byRoom();
    $('d-wall').replaceChildren(...group.map((i,n) => opt(n, `${n+1}. ${i.title}`)));
    $('d-wall').value = group.indexOf(wall);
    draw();
  }
  $('d-floor').onchange = e => choose(walls.find(w => w.floor === +e.target.value));
  $('d-room').onchange = e => choose(byFloor().find(w => w.room === e.target.value));
  $('d-wall').onchange = e => choose(byRoom()[+e.target.value]);
  function step(offset) {
    const group = byRoom();
    choose(group[(group.indexOf(wall)+offset+group.length)%group.length]);
  }
  $('d-next').onclick = () => step(1);
  $('d-prev').onclick = () => step(-1);
  for (const id of ['d-clean','d-raw']) $(id).onclick = () => {
    $('d-clean').setAttribute('aria-pressed',String(id === 'd-clean'));
    $('d-raw').setAttribute('aria-pressed',String(id === 'd-raw'));
    draw();
  };
  function show(w, point) {
    dialog.showModal();
    choose(w,point);
    dialog.scrollTop = 0;
  }
  function initialWall() {
    const f = Math.min(level(),2), room = $('rooms').value;
    const name = room === 'bath' ? (f === 1 ? 'Душова' : 'Ванна') : roomKeys[room];
    return walls.find(i => i.floor === f && i.room === name) ||
      (wall.floor === f ? wall : walls.find(i => i.floor === f));
  };

  // All measurements are in the facing view, from its left edge. The
  // finished floor stays fixed. The raw substrate lies below this datum.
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

  const svg = $('d-view');
  const ns = 'http://www.w3.org/2000/svg';
  function shape(parent, tag, attrs, content) {
    const n = document.createElementNS(ns,tag);
    for (const [k,v] of Object.entries(attrs)) n.setAttribute(k,v);
    if (content != null) n.textContent = content;
    parent.append(n);
    return n;
  }
  function draw() {
    if (!dialog.open) return;
    const {p,external,height,top,bottom,width,points,openings} = layout();
    // Do not present a finish allowance as a surveyed site dimension.
    $('d-size').className=raw() && !external?'d-blue':'d-amber';
    points.sort((a,b)=>a.x-b.x || a.h-b.h);
    const offset = wall.floor === 1 ? 0 : 3200;
    const W = svg.clientWidth, H = svg.clientHeight;
    if (!W || !H) return;
    const scale = Math.min((W-102)/width,(H-105)/(height-bottom));
    const L = (W-width*scale)/2, R = W-L;
    const X = u => L+u*scale;
    const Y = v => H/2+6+((height+bottom)/2-v)*scale;
    const ink='#425b62', blue='#2e6393', green='#126650', gold='#a15a10';
    const line = (x,y,u,v,color=ink,dash='') =>
      shape(svg,'line',{x1:x,y1:y,x2:u,y2:v,stroke:color,'stroke-dasharray':dash});
    const box = (x,y,w,h,fill,stroke=ink) =>
      shape(svg,'rect',{x,y,width:w,height:h,fill,stroke});
    const text = (x,y,t,color=ink,rotate=false) =>
      shape(svg,'text',{x,y,fill:color,'text-anchor':'middle',transform:rotate?`rotate(-90 ${x} ${y})`:''},t);
    const hdim = (a,b,y,t,color) => {
      line(a,y,b,y,color);
      for(const x of [a,b])line(x-3,y+4,x+3,y-4,color);
      text((a+b)/2,y-6,t,color);
    };
    const vdim = (y,z,x,t,color) => {
      line(x,y,x,z,color);
      for(const u of [y,z])line(x-4,u+3,x+4,u-3,color);
      text(x-6,(y+z)/2,t,color,true);
    };
    svg.replaceChildren();
    $('d-size').textContent = `${width} × ${top-bottom} мм`;
    box(L,Y(height),R-L,(height-bottom)*scale,'#fffef9');
    if (top<height) box(L,Y(height),R-L,(height-top)*scale,'#eedcbe','none');
    if (bottom<0) box(L,Y(0),R-L,-bottom*scale,'#eedcbe','none');
    hdim(L,R,Y(height)-17,width,blue);
    vdim(Y(top),Y(bottom),L-21,top-bottom,blue);
    $('d-print-name').textContent = wall.floor+' поверх · '+wall.room+' · '+wall.title+
      (raw()?' · Чорнові':' · Чистові')+' · мм';
    const list = $('d-list');
    list.replaceChildren();
    function item(title,desc,status,selected,action) {
      const row=document.createElement(action?'button':'div');
      row.className='d-row '+status;
      if(action) {
        row.setAttribute('aria-pressed',String(selected));
        row.onclick=action;
      }
      const name=document.createElement('strong'), detail=document.createElement('span');
      name.textContent=title;
      detail.textContent=desc;
      row.append(name,detail);
      list.append(row);
    }
    for(const o of openings.sort((a,b)=>a.x-b.x)) {
      const x=X(o.x), y=Y(Math.min(o.top,height)), h=Y(Math.max(0,o.bottom))-y;
      const w=o.width*scale, glass=o.kind!=='DOOR';
      box(x,y,w,h,glass?'#dceaf4':'#f3efe8',blue);
      if (o.kind!=='WINDOW') {
        line(x,y+h,x+w,y+h/2,blue,'4 4');
        line(x+w,y+h/2,x,y,blue,'4 4');
      }
      if(w>44 && h>35) text(x+w/2,y+h*.32,o.width,blue);
      const desc = `Зліва ${o.x} · справа ${width-o.x-o.width} · низ ${o.bottom-bottom} · верх ${o.top-bottom}`;
      item(`${symbols[o.kind]} · ${o.width} × ${o.top-o.bottom}`,desc+
        (o.stair?' · на два поверхи':'')+(o.inferred?' · уточнити проріз':''),o.inferred?'d-amber':'d-blue');
    }
    line(L-6,Y(0),R+6,Y(0),green);
    line(L,Y(p.mark),R,Y(p.mark),green,'6 5');
    if(width*scale>96)text((L+R)/2,Y(p.mark)-6,`+${p.mark}`,green);
    text((L+R)/2,Y(bottom)+16,number(offset+bottom)+' м',green);
    const active = points.find(t=>t.id===focus) || points[0];
    for(const t of points) {
      const selected = active===t, x=X(t.x), y=Y(t.h), color=t.bad?'#ac3526':gold;
      const id=t.id.slice(0,6);
      const pick=()=>{focus=t.id;draw();};
      const label = symbols[t.kind]+(t.modules>1?' × '+t.modules:'');
      item(`${id} · ${label}${t.bad?' · перевірити':''}`,
        `Зліва ${t.x} · справа ${width-t.x} · центр ${t.h-bottom}`+
        (t.id==='E1_010_SOCKET'?' · тимчасово за цоколем':''),
        t.bad?'d-red':'d-amber',selected,()=>{
          pick();
          list.querySelector('[aria-pressed=true]').focus({preventScroll:true});
          if(svg.getBoundingClientRect().top < 0) svg.scrollIntoView({block:'center'});
        });
      if(selected) {
        const below = Y(bottom);
        line(x,y,R+22,y,color,'3 3');
        line(x,y,x,below,color,'3 3');
        const side=t.x*scale>54 || t.x>=width/2;
        const start=side?L:x, end=side?x:R;
        if(end-start>36)hdim(start,end,below+41,side?t.x:width-t.x,color);
        if(below-y>42) vdim(y,below,R+28,t.h-bottom,color);
        else text(R+24,y-7,t.h-bottom,color);
      }
    }
    // Draw the selected point last, with a larger transparent target.
    for(const t of [...points].sort((a,b)=>Number(a===active)-Number(b===active))) {
      const x=X(t.x), y=Y(t.h), color=t.bad?'#ac3526':gold;
      const g=shape(svg,'g',{'class':'d-hotspot',transform:`translate(${x} ${y})`});
      shape(g,'circle',{r:13,fill:'transparent'});
      if(t===active)shape(g,'circle',{r:10,fill:'none',stroke:color,'stroke-width':2});
      shape(g,t.kind==='SWITCH'?'rect':'circle',{x:-5,y:-5,width:10,height:10,r:5,fill:color,stroke:'white'});
      shape(g,'title',{},t.id);
      g.onclick=()=>{focus=t.id;draw();list.querySelector('[aria-pressed=true]').scrollIntoView({block:'nearest'});};
    }
    if(!list.children.length)item('Глуха стіна','Без прорізів і точок у відомості','d-blue');
    const levels = ['Чиста підлога '+number(offset)+' м', 'Контроль '+number(offset+p.mark)+' м'];
    if(!external)levels.push('Бетон '+number(offset-p.floor)+' м');
    $('d-levels').replaceChildren(...levels.map(t=>{
      const span=document.createElement('span');
      span.textContent=t;
      return span;
    }));
    $('d-help').textContent=(external?'Фасад від рівня поверху, відстані від країв ділянки. ':
      (raw()?'Висота від бетону. Відступи від чорнових країв стіни. ':'Висота від готової підлоги. Відступи від чистових країв стіни. '))+
      'Розміри прорізів за моделлю без перерахунку укосів. '+(persistent?'Рівні зберігаються на цьому пристрої.':'Збереження недоступне · лише цей сеанс.');
  }
  new ResizeObserver(draw).observe(svg);

  // Picking uses the same rays and triangles as the embedded Three.js build.
  // Ignore clipped fragments, hidden furniture and gestures used for orbiting.
  let mode = '', points = [], down, resumeAuto, snap = true;
  const vector = () => new api.Vector3();
  function intersect(event, probeOnly=false) {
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
    const hit=hits.sort((a,b)=>a.distance-b.distance).find(h=>h.face && !clipped(h,h.point));
    if(!probeOnly && ['auto','light','electric'].includes(mode)) {
      const lamp=ceilingHit(query,hit?.distance ?? query.far);
      if(lamp)return lamp;
    }
    if(!hit) return null;
    if(mode!=='tape') {
      const node=modelNode(hit.object);
      if(probeOnly)return electricalNode(node.name);
      const selection=resolve(hit,dir,node.parent,event);
      if(mode!=='electric' || selection)return selection;
      // At overview scale an outlet may be smaller than a fingertip. A
      // second ray through its centre must actually reach that device.
      const radius=event.pointerType==='touch'?22:12;
      const near=[];
      for(const {w,t} of ids.values()){
        const root=api.models[w.floor];
        if(!root?.visible || root.parent!==api.scene)continue;
        const p=V(w,t.u,t.h,t.depth).project(camera);
        if(Math.abs(p.z)>1)continue;
        const d=Math.hypot((p.x-x)*rect.width/2,(p.y-y)*rect.height/2);
        if(d<radius)near.push({p,d,t});
      }
      for(const {p,t} of near.sort((a,b)=>a.d-b.d).slice(0,2)) {
        const probe=intersect({clientX:rect.left+(1+p.x)*rect.width/2,
          clientY:rect.top+(1-p.y)*rect.height/2},true);
        if(probe?.t===t)return probe;
      }
      return null;
    }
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
  function refresh(){
    if(!mode)return;
    $('t-back').disabled=!!selected?.node || !!selected?.levels || !!selected?.lamp || selected?.t?.kind==='SCONCE';
    $('t-base').disabled=!!selected?.node;
    $('t-base').textContent=raw()?'Чорнові':'Чистові';
    if(mode==='tape')return;
    lines=[]; marker=null;
    overlay.replaceChildren();
    if(selected?.lamp) {
      wall=walls.find(w=>w.floor===selected.lamp.floor);
      measureLamp(selected);
    } else if(selected?.w) {
      wall=selected.w;
      focus=selected.t?.id || null;
      measureWall(selected);
    } else if(selected?.node){
      wall=walls.find(w=>w.floor===selected.floor);
      measureObject(selected.node,selected.floor);
    }
    else describe('Розміри 3D · мм',['Оберіть '+tags[mode]],'За моделлю · без натурних замірів');
    render();
  }
  function clear(){
    selected=down=marker=null;
    points=[];lines=[];
    overlay.replaceChildren();
    wall=initialWall();focus=null;
    if(mode==='tape')$('tape-msg').textContent='Позначте першу точку на моделі';
    else refresh();
  }
  function stop(){
    if(!mode)return;
    mode=''; down=selected=marker=null; points=[];lines=[];
    overlay.setAttribute('hidden','');
    overlay.replaceChildren();
    $('tape').hidden=true;
    document.body.classList.remove('measuring');
    $('measure-toggle').setAttribute('aria-pressed','false');
    if(resumeAuto && !$('auto').checked && !document.body.classList.contains('walk-mode'))$('auto').click();
  }
  function start(next){
    if(!mode){
      resumeAuto=$('auto').checked;
      if(resumeAuto)$('auto').click();
      if(document.pointerLockElement===canvas)document.exitPointerLock();
      document.body.classList.add('measuring');
      $('measure-toggle').setAttribute('aria-pressed','true');
      overlay.removeAttribute('hidden');
      $('tape').hidden=false;
    }
    mode=next;
    $('t-back').disabled=false;
    $('t-mode').value=next;
    $('t-snap').hidden=next!=='tape';
    $('t-base').hidden=$('t-options').hidden=next==='tape';
    clear();
  }
  const toggle=$('measure-toggle');
  toggle.setAttribute('aria-keyshortcuts','M');
  toggle.setAttribute('aria-pressed','false');
  toggle.title='Розміри · M (Ь)';
  toggle.insertAdjacentHTML('beforeend','<kbd aria-hidden="true">M</kbd>');
  toggle.onclick=()=>mode?stop():start('auto');
  document.addEventListener('keydown',e=>{
    if(e.code!=='KeyM' || e.repeat || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey ||
       e.target.closest?.('input,select,textarea,[contenteditable]') ||
       document.querySelector('dialog[open],#photos.open,.settings-open'))return;
    e.preventDefault();
    toggle.click();
  });
  $('t-mode').onchange=e=>{start(e.target.value); e.target.blur();};
  $('t-base').onclick=()=>{$(raw()?'d-clean':'d-raw').click();refresh();};
  $('t-options').innerHTML=$('settings-toggle').querySelector('svg').outerHTML;
  $('t-options').onclick=()=>{
    window.dispatchEvent(new Event('housesettings'));
    $('d-options').click();
  };
  $('d-pick').onclick=()=>dialog.close();
  $('d-ruler').onclick=()=>{dialog.close();start('tape');};
  $('t-back').onclick=()=>{
    window.dispatchEvent(new Event('housesettings'));
    show(wall,focus);
  };
  dialog.onclose=()=>{
    if(!selected?.w){wall=initialWall();focus=null;}
    refresh();
  };
  $('t-end').onclick=stop;
  $('t-clear').onclick=clear;
  $('t-snap').onclick=()=>{
    snap=!snap;$('t-snap').setAttribute('aria-pressed',String(snap));
  };
  canvas.addEventListener('pointerdown',e=>{
    if(mode)down=e.isPrimary && e.button===0 ? {id:e.pointerId,x:e.clientX,y:e.clientY}:null;
  },true);
  canvas.addEventListener('pointermove',e=>{
    if(down && Math.hypot(e.clientX-down.x,e.clientY-down.y)>6)down=null;
  },true);
  canvas.addEventListener('pointercancel',()=>down=null,true);
  canvas.addEventListener('pointerup',e=>{
    if(!mode || !down || down.id!==e.pointerId)return;
    const {x,y}=down;
    down=null;
    if(Math.hypot(e.clientX-x,e.clientY-y)>6)return;
    const pick=intersect(e), msg=$('tape-msg');
    if(!pick){
      clear();
      msg.textContent=mode==='tape'?'Торкніться видимої поверхні':'Оберіть '+tags[mode]+' на моделі';
      return;
    }
    if(mode!=='tape'){
      selected=pick;
      refresh();
      return;
    }
    if(points.length===2)points=[];
    points.push(pick);
    marker=pick.pos; lines=[];
    const label=pick.snapped?'Вершина':'Поверхня';
    if(points.length===1)msg.textContent=label+' · позначте другу точку';
    else {
      const delta=pick.pos.clone().sub(points[0].pos);
      msg.innerHTML=`<b>${mm(delta.length())} мм</b> · по підлозі ${mm(Math.hypot(delta.x,delta.z))} · по висоті ${mm(delta.y)}`;
      span(points[0].pos,pick.pos,mm(delta.length()));
    }
    render();
  },true);
  window.addEventListener('housefloor',()=>{if(mode)clear();});
  $('photos-button').addEventListener('click',stop,true);
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape' && mode && !document.querySelector('dialog[open]'))stop();
  });
})();
