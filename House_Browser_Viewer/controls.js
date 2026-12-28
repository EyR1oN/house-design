(() => {
  const $ = id => document.getElementById(id);
  const api = window.VIEWER_TEST;
  const body = document.body;
  const compact = matchMedia('(max-width:820px),(max-height:540px),(pointer:coarse)');
  const paths = {
    house: 'M3 10 12 3l9 7v10h-6v-7H9v7H3z M12 3v5l9 7',
    ruler: 'M2 15 15 2l7 7L9 22z M6 11l3 3m0-6 2 2m1-5 3 3',
    pin: 'M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z M15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
    settings: 'M3 7h3m4 0h11M3 17h11m4 0h3M10 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0m8 10a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
    close: 'm6 6 12 12M6 18 18 6',
    photos: 'M4 4h16a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1ZM3 16l5-5 5 5 3-3 5 5M16 8a1 1 0 1 0 0 .01',
    focus: 'M3 9V4h5m8 0h5v5m0 6v5h-5m-8 0H3v-5m13-3a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
    camera: 'M3 7h4l2-3h6l2 3h4v13H3ZM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
    expand: 'M3 9V3h6M15 3h6v6M3 15v6h6m6 0h6v-6',
    panel: 'M3 4h18v16H3zM10 4v16',
    fold: 'M3 4h18v16H3zM9 4v16m8-11-3 3 3 3',
    walk: 'M14 4a1.6 1.6 0 1 1-3.2 0 1.6 1.6 0 1 1 3.2 0M5 12l2-4 5-1 3 5 4 1M12 7l-2 7 5 3 1 5m-6-8-2 5-4 2',
    back: 'M20 12H4m7-7-7 7 7 7',
    look: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Zm13 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
    moon: 'M21 13A9 9 0 1 1 11 3a7.5 7.5 0 0 0 10 10Z',
    bolt: 'M14 2 4 14h7l-1 8 10-12h-7Z'
  };
  function icon(name) {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="'+paths[name]+'"/></svg>';
  }
  for (const el of document.querySelectorAll('[data-icon]')) {
    el.insertAdjacentHTML('afterbegin', icon(el.dataset.icon));
    if (el.getAttribute('aria-label')) el.title = el.getAttribute('aria-label');
  }
  function decorate(id, name) {
    const el = $(id);
    if (!el.querySelector('svg')) el.insertAdjacentHTML('afterbegin',icon(name));
  }
  function decorateButtons() {
    decorate('walk-toggle',body.classList.contains('walk-mode') ? 'back' : 'walk');
    decorate('night-toggle','moon');
    decorate('electrical-toggle','bolt');

    body.classList.toggle('night', $('night-toggle').getAttribute('aria-pressed') === 'true');
  }
  const labels = new MutationObserver(decorateButtons);
  for (const id of ['walk-toggle','night-toggle','electrical-toggle']) {
    labels.observe($(id), {childList:true});
  }
  decorateButtons();

  function sheet(open) {
    const previous = body.classList.contains('settings-open');
    if (open === previous) return;
    if (open) window.HOUSE_WALK.release();
    window.dispatchEvent(new Event('housesettings'));
    body.classList.toggle('settings-open', open);
    $('settings-toggle').setAttribute('aria-expanded',String(open));
    $('veil').hidden = !open;
    for (const id of ['dock','viewport']) $(id).inert = open;
    document.querySelector('nav').inert = open;
    if (open) $('settings').scrollTop = 0;
    $(open ? 'dismiss' : 'settings-toggle').focus({preventScroll:true});
  }
  window.addEventListener('wiretoggle',()=>sheet(false));
  window.addEventListener('plumbingtoggle',()=>sheet(false));
  $('veil').onclick = $('dismiss').onclick = () => sheet(false);
  $('settings-toggle').onclick = () => sheet(true);
  $('fold').onclick = () => body.classList.add('folded');
  $('unfold').onclick = () => body.classList.remove('folded');
  const toolbar = document.querySelector('nav');
  function layout() {
    sheet(false);
    body.classList.toggle('compact',compact.matches);
    body.classList.remove('folded');
    for (const id of ['capture','expand']) {
      const el = $(id);
      if (compact.matches) $('actions').append(el);
      else toolbar.insertBefore(el,$('settings-toggle'));
      el.querySelector('span')?.remove();
      if (compact.matches) el.insertAdjacentHTML('beforeend','<span>'+el.title+'</span>');
    }
  }
  layout();
  compact.addEventListener('change',layout);
  $('expand').hidden = !document.fullscreenEnabled;
  $('expand').onclick = async () => {
    sheet(false);
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  };
  document.addEventListener('fullscreenchange', () => {
    const el = $('expand');
    el.title = document.fullscreenElement ? 'Згорнути екран' : 'На весь екран';
    el.setAttribute('aria-label',el.title);
    if (el.querySelector('span')) el.querySelector('span').textContent = el.title;
  });
  $('capture').addEventListener('click', () => sheet(false));

  // One entry per movable front, including its handle and stored contents.
  function setupCabinets() {
    const units=new Map(), moving=new Set();
    const cornerID='LIB_F69_Drainer';
    let frame=0;
    const reduced=matchMedia('(prefers-reduced-motion: reduce)');
    // Exclude concealed parts from both draw submission and raycasts. Leave
    // the object hierarchy intact for dimensions and walk collision bounds.
    const interiors=[];
    function registerContents(root){
      root.traverse(mesh=>{
        const ids=mesh.userData.contents;
        if(ids)interiors.push({ids,parts:[mesh]});
      });
      const keys={
        Jars:['Store00','Store10'], ColdLiner:['Cold0','Cold1'],
        DishBody:['Dishwasher'], OvenBody:['Oven'], MWBody:['MW']
      };
      for(const node of root.children){
        if(!node.name.startsWith('LIB_F69_'))continue;
        const id=node.name.slice(8);
        const drawer=node.userData.cabinet_motion?.[6]===0;
        const lined=/^(Cold[01]|Dishwasher)$/.test(id);
        const ids=keys[id] || (drawer || lined?[(node.userData.cabinet_group || node.name).slice(8)]:null);
        if(!ids)continue;
        const parts=node.children.filter(mesh=>{
          const mat=mesh.material?.name;
          if(!mat || mesh.userData.contents)return false;
          if(id==='DishBody')return mat==='F69_milk';
          if(id==='OvenBody'||id==='MWBody')return mat==='F69_steel';
          if(keys[id])return true;
          if(id.startsWith('Media'))return mat==='F69_case';
          return mat!=='F69_oak' && mat!=='F69_bronze';
        });
        interiors.push({ids:ids.map(id=>'LIB_F69_'+id),parts});
      }
    }
    function contents(){
      if(window.HOUSE_ELECTRICAL_MODE?.active)return;
      for(const {ids,parts} of interiors){
        const visible=ids.some(id=>units.get(id)?.value>0);
        for(const mesh of parts)mesh.visible=visible;
      }
    }
    window.addEventListener('housefloor',index);
    window.addEventListener('housevisibility',contents);
    const indexed=new WeakSet();
    function index(){
      for(const root of [api.models[1],api.models[2]]){
        if(!root || indexed.has(root))continue;
        indexed.add(root);
        indexModel(root);
      }
    }
    function indexModel(root){
      for(const node of root.children){
        const {cabinet_motion:m,cabinet_group,boiler_hinge:h}=node.userData;
        if(!m && !h)continue;
        const id=h?'boiler':cabinet_group || node.name;
        if(!units.has(id))units.set(id,{value:0,target:0,parts:[],door:!!node.userData.door_leaf});
        // Source displacements are Blender XYZ. Hinge axes are already in viewer space.
        const angle=h?Math.sign(h[3])*Math.min(Math.abs(h[3]),86*Math.PI/180):m[6];

        const delta=h?new api.Vector3().fromArray(h):new api.Vector3(m[0],m[2],-m[1]);
        units.get(id).parts.push({node,angle,position:node.position.clone(),rotation:node.quaternion.clone(),
          delta,
          axis:h?new api.Vector3(0,1,0):new api.Vector3(m[3],m[4],m[5])});
      }
      const tray=root.children.find(n=>n.userData.carousel_pivot);
      if(tray){
        // Index the carrier alongside its single front, irrespective of export order.
        const corner=units.get(cornerID);
        const front=corner.parts[0];
        const [dx,dy]=front.node.userData.carousel_inset;
        front.inset=new api.Vector3(dx,0,-dy);
        corner.corner=true;
        corner.direction=1;
        corner.parts.push({node:tray,position:tray.position.clone(),rotation:tray.quaternion.clone(),
          delta:front.delta,axis:front.axis,angle:front.angle});
        interiors.push({ids:[cornerID],parts:[tray]});
      }
      for(const mesh of root.children){
        const id=mesh.userData.contactLeaf;
        if(id && units.has(id))units.get(id).contact=mesh;
      }
      registerContents(root);
      contents();
    }
    function pose(unit,value){
      unit.value=value;
      // 0 = flush, then retract into the missing quadrant. Stops 1, 2 and 3
      // present the three loaded sectors. Reversals follow the same path.
      const slide=unit.corner?Math.min(1,value/.25):0;
      const turns=unit.corner && value<1?Math.max(0,(value-.25)/.75):value;
      for(const {node,angle,position,rotation,delta,axis,inset} of unit.parts){
        const data=node.userData;
        if(data.curtain!=null){
          node.scale[data.side?'z':'x']=data.stack+(data.extended-data.stack)*value;
          window.HOUSE_LIGHTING.setCurtain(data.curtain,value);
        }
        node.position.copy(position);
        if(angle){
          if(inset)node.position.addScaledVector(inset,slide);
          const radians=angle*turns;
          // Keep the exact closed position even when the leaf has a nonzero GLB offset.
          if(radians)node.position.sub(delta).applyAxisAngle(axis,radians).add(delta);
          // A folding leaf rotates about the moving hinge on its neighbour.
          if(data.fold_parent){
            const base=unit.parts.find(p=>p.node.name===data.fold_parent);
            const joint=delta.clone().sub(base.delta).applyAxisAngle(base.axis,base.angle*value).add(base.delta);
            node.position.add(joint.sub(delta));
          }
          if(unit.contact){
            const contact=unit.contact;
            contact.quaternion.setFromAxisAngle(axis,angle*value);
            contact.position.copy(delta).multiplyScalar(-1).applyQuaternion(contact.quaternion).add(delta);
            contact.updateMatrixWorld(true);
          }
          node.quaternion.copy(rotation);
          node.rotateOnWorldAxis(axis,radians);
        }else node.position.addScaledVector(delta,value);
        node.updateMatrixWorld(true);
      }
    }
    function step(now){
      frame=0;
      let finished=false;
      for(const unit of moving){
        const t=unit.duration?Math.min(1,Math.max(0,(now-unit.start)/unit.duration)):1;
        const eased=t*t*(3-2*t);
        pose(unit,t===1?unit.target:unit.from+(unit.target-unit.from)*eased);
        if(t===1){moving.delete(unit);finished=true;}
      }
      contents();
      if(finished){
        window.HOUSE_WALK?.refreshDining();
        window.dispatchEvent(new Event('housepose'));
      }
      api.markDirty();
      if(moving.size)frame=requestAnimationFrame(step);
    }
    function move(unit,target,start){
      if(unit.corner && !target)unit.direction=1;
      unit.from=unit.value;
      unit.target=target;
      unit.start=start;
      const distance=Math.abs(target-unit.value);
      unit.duration=reduced.matches?0:unit.corner?
        Math.min(1480,(Math.min(target,unit.value)<1?800:580)*distance):
        (unit.parts[0].node.name==='LIB_Yard_Gate'?1850:420)*distance;
      moving.add(unit);
      return start+unit.duration;
    }
    // Adjacent drawers opening across the same internal corner must clear first.
    const corners=[
      ['LIB_F74_Suite0','LIB_F74_Suite1'],['LIB_F74_Suite2','LIB_F74_Suite3'],
      ['LIB_F74_Junior0','LIB_F74_Junior1'],['LIB_F74_West','LIB_F74_Closet'],
      ['LIB_F69_Pan','LIB_F69_Bar1'],['LIB_F69_MW','boiler'],['Pantry0','Pantry1'],['LIB_F69_Oven','LIB_F69_Waste'],
      ['LIB_F69_Oven',cornerID],['LIB_F69_Waste',cornerID]
    ];
    function conflicts(a,b){
      return corners.some(group=>group.some(p=>a.startsWith(p) &&
        group.some(q=>p!==q && b.startsWith(q))));
    }
    function toggle(id){
      if(!window.VIEWER_READY)return;
      index();
      const unit=units.get(id);
      if(!unit || (!unit.door && !unit.parts[0].node.userData.sash &&
        !id.startsWith('LIB_Yard_') && window.HOUSE_ELECTRICAL_MODE?.active))return;
      sheet(false);
      const now=performance.now();
      const target=unit.target?0:1;
      let start=now;
      // The balcony and terrace start open (target=0). Retract fabric
      // before moving a door through the track, and vice versa.
      const crossing=unit.parts[0].node.userData.door;
      if(crossing && target===1){
        const leaf=units.get(crossing);
        if(leaf && (leaf.value!==1 || leaf.target!==1))start=move(leaf,1,now);
      }
      if(unit.door && target===0)for(const track of units.values()){
        if(track.parts[0].node.userData.door===id && (track.value || track.target))
          start=Math.max(start,move(track,0,now));
      }
      if(target>unit.target)for(const [key,other] of units){
        if(key===id || !(other.target || other.value) || !conflicts(id,key))continue;
        start=Math.max(start,move(other,0,now));
      }
      move(unit,target,start);
      if(frame)cancelAnimationFrame(frame);
      step(now);
    }
    // The saved walkthrough has open passage doors and closed cabinet fronts.
    function open(id){
      index();
      const unit=units.get(id);
      return unit?.door ? !unit.target : !!unit?.target;
    }
    function canTurn(){
      const unit=units.get(cornerID);
      return !!unit?.corner && unit.value>=1 && !moving.has(unit)
        && !window.HOUSE_ELECTRICAL_MODE?.active;
    }
    function turn(){
      if(!canTurn())return;
      const now=performance.now();
      const unit=units.get(cornerID);
      // The fourth sector is the facade itself, so shuttle between 1 and 3.
      if(unit.value===3)unit.direction=-1;
      if(unit.value===1)unit.direction=1;
      move(unit,unit.value+unit.direction,now);
      if(frame)cancelAnimationFrame(frame);
      step(now);
    }
    window.HOUSE_CABINETS={toggle,open,turn,canTurn,get busy(){return !!moving.size;}};
    window.HOUSE_BOILER={toggle:()=>toggle('boiler'),get open(){return open('boiler')}};
  }
  setupCabinets();

  function gallery(open) {
    document.querySelector('main').inert = open;
    if (open) $('photos').scrollTop = 0;
    $(open ? 'close-photos' : 'photos-button').focus({preventScroll:true});
  }
  $('photos-button').addEventListener('click', () => gallery(true));
  $('close-photos').addEventListener('click', () => gallery(false));
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || event.defaultPrevented) return;
    if ($('photos').classList.contains('open')) $('close-photos').click();
    else if(body.classList.contains('settings-open')) {sheet(false);event.preventDefault();}
  });
  function tips() {
    $('tips').textContent = body.classList.contains('walk-mode')
      ? body.classList.contains('looking') ? 'WASD · рух　 R · розміри й траса　 Пробіл · дія　 Esc · курсор　 H · клавіші' : 'Оберіть предмет　 F · огляд　 H · клавіші'
      : 'Клік · вибрати　 Перетягування · обертати　 Коліщатко · масштаб　 H · клавіші';
  }
  new MutationObserver(tips).observe(body,{attributes:true,attributeFilter:['class']});
  tips();
  // Fit the selected room after rotating a phone without resetting the walk camera.
  const portrait = matchMedia('(orientation:portrait)');
  portrait.addEventListener('change', () => requestAnimationFrame(() => requestAnimationFrame(() => {
    if (window.VIEWER_READY && !body.classList.contains('walk-mode')) api.fit($('rooms').value);
  })));
})();
