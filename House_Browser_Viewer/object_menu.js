// One selection for the visible geometry, its actions and its measurements.
(() => {
  const api=window.VIEWER_TEST, dim=window.HOUSE_DIMENSIONS, circuits=window.HOUSE_CIRCUITS;
  const canvas=api.renderer.domElement, body=document.body, $=id=>document.getElementById(id);
  const kinds={SOCKET:'Розетка',SWITCH:'Вимикач',PANEL:'Щиток',HOB_CONNECTION:'Підключення',
    LIGHT_POINT:'Світло',LOCAL:'Світло',FAN_POINT:'Вентиляція'};
  // Keep 3D nodes separate for hinges and collisions. Only the selection is grouped.
  const furniture=[
    ['LIB_Dining_Leaf_', 'Відкидний столик','daily'],
    ['LIB_Dining_Console_', 'Стіл-консоль','guests'],
    ['LIB_Kitchen_Boiler_', 'Шафа котла','boiler'],
    ['LIB_Kitchen_Peninsula_', 'Півострів'],
    ['LIB_Ground_WC_Overtoilet_Cabinet_', 'Шафа над унітазом'],
    ['R9_Tower_', 'Шафа для пральної машини й сушарки'],
    ['R11_Side_', 'Шафа для запасів'],
    ['R12_Round_Mirror_', 'Дзеркало'],
    ['Wardrobe_Slider_', 'Розсувні двері гардеробної'],
    ['LIB_Kitchen_Dry_Storage_', 'Шафа для запасів'],
    ['LIB_Kitchen_Coffee_', 'Кавова зона'],
    ['LIB_Kitchen_Oven_Housing_', 'Колона духовки'],
    ['LIB_Laundry_Linen_Upper', 'Верхня шафа пральні'],
    ['LIB_Laundry_Linen_', 'Тумба пральні'],
    ['LIB_Laundry_Washer_', 'Пральна машина'],
    ['LIB_Laundry_Dryer_', 'Сушарка'],
    ['LIB_Bedroom_Makeup_Vanity_', 'Туалетний столик'],
    ['LIB_Entry_Wardrobe_', 'Шафа передпокою'],
    ['LIB_Bedroom_Wardrobe_', 'Шафа спальні'],
    ['LIB_Closet_West_', 'Секція гардеробної'],
    ['LIB_PortablePower_', 'Зарядна станція'],
    ['LIB_Robot_1_', 'Робот-пилосос'],['LIB_Robot_2_', 'Робот-пилосос'],
    ['LIB_Ground_Round_Vanity_', 'Умивальник з тумбою'],
    ['R15_', 'Шафа витяжки']
  ];
  function family(node) {
    if(node.name.startsWith('R12_Vanity_'))return furniture.find(([prefix])=>prefix==='LIB_Bedroom_Makeup_Vanity_');
    if(node.name.startsWith('R15_Hood_Underside_Light'))return;
    return furniture.find(([prefix])=>node.name.startsWith(prefix));
  }
  const titles=[
    [/Kitchen_Base_Sink/,'Тумба під мийкою'],[/Kitchen_Base_Hob/,'Тумба під плитою'],
    [/Kitchen_Base_Return/,'Кухонна тумба'],[/Dishwasher/,'Посудомийна машина'],
    [/Fridge_(Housing|Upper)/,'Шафа холодильника'],[/Fridge/,'Холодильник'],
    [/Microwave/,'Мікрохвильовка'],[/Oven/,'Духовка'],[/Kitchen_Hob/,'Варильна поверхня'],
    [/Sink/,'Мийка'],[/Coffee_Table/,'Журнальний столик'],[/Chair/,'Крісло'],[/Desk/,'Робочий стіл'],
    [/Sofa/,'Диван'],[/Nightstand/,'Приліжкова тумба'],[/Bed($|_\d)/,'Ліжко'],
    [/Mirror/,'Дзеркало'],[/Wardrobe|Closet|Cabinet/,'Шафа'],[/Vanity/,'Умивальник'],
    [/Shelf/,'Полиця'],[/TV/,'Телевізор'],[/Toilet/,'Унітаз'],[/Bench/,'Лавка'],
    [/Boiler/,'Котел'],[/WORKTOP/,'Стільниця'],[/Tub/,'Ванна'],[/Shower/,'Душова']
  ];
  let devices;
  function indexDevices(){
    devices=new Map();
    for(const root of [api.models[1],api.models[2]]) for(const part of root.children) {
      part.traverse(mesh=>{
        if(!mesh.isMesh)return;
        const id=dim.fixture(part,mesh) || part.userData.point_id || part.name.match(/^E\d_\d+_(?:SOCKET|SWITCH|PANEL|HOB_CONNECTION)/)?.[0];
        if(!circuits.devices.has(id))return;
        if(!devices.has(id))devices.set(id,[]);
        devices.get(id).push(mesh);
      });
    }
  }
  function identify(e){
    const item=dim.pick(e);
    if(!item)return;
    // Place settings move with the active table but do not count towards its dimensions.
    if(item.node?.name.startsWith('LIB_Dining_Ceramics_')) {
      const table=window.HOUSE_TABLES.state==='guests'?'Console':'Leaf';
      item.node=item.node.parent.getObjectByName('LIB_Dining_'+table+'_Top') || item.node;
    }
    const p=circuits.devices.get(item.id);
    if(p) {
      if(!devices)indexDevices();
      const dx='EW'.includes(p.face)?p.xyz?.[2]-item.hit?.z:item.hit?.x-p.xyz?.[0];
      item.index=p.keys?.length===2 && ('NW'.includes(p.face)?-dx:dx)>0?1:0;
      item.name=p.name;
      item.device=p;
      item.targets=devices.get(p.id)||[];
      if(!item.lamp && !item.w && !item.node && item.mesh) {
        const c=new api.Box3().setFromObject(item.mesh).getCenter(new api.Vector3());
        item.lamp={floor:p.floor,x:Math.round(c.x*1000),y:Math.round(-c.z*1000),
          h:Math.round((c.y-(p.floor-1)*3.2)*1000),led:true};
      }
    } else if(item.node) {
      const group=family(item.node);
      item.members=group?item.node.parent.children.filter(n=>family(n)===group):[item.node];
      item.targets=item.members;
      item.name=group?.[1] || titles.find(([regex])=>regex.test(item.node.name))?.[1] || 'Предмет';
      item.action=group?.[2];
    } else if(item.w) {
      item.name=item.levels?'Рівні підлоги й стелі':item.o?(item.o.kind==='WINDOW'?'Вікно':'Двері'):item.w.title;
      // A single exported wall or window mesh can span an entire floor.
      item.targets=item.part?.name.startsWith('LIB_Door_')?[item.part]:[];
    } else return;
    return item;
  }

  // Translucent copies share geometry. They sit outside model roots, so neither
  // picking, measurements nor first-person navigation see them.
  const marks=[];
  // Reuse the three tints across pointer moves, including multi-part cabinetry.
  const tints=new Map();
  function materialFor(planes,color,opacity){
    if(!tints.has(planes))tints.set(planes,new Map());
    const palette=tints.get(planes);
    if(!palette.has(color))palette.set(color,new api.HighlightMaterial({
      color,opacity,transparent:true,depthWrite:false,side:2,polygonOffset:true,
      polygonOffsetFactor:-1,polygonOffsetUnits:-2,clippingPlanes:planes
    }));
    return palette.get(color);
  }
  function clearMarks(){
    for(const {copy} of marks) {
      copy.removeFromParent();
    }
    marks.length=0;
  }
  function tint(nodes,color,opacity){
    for(const node of nodes)node.traverseVisible(mesh=>{
      if(!mesh.isMesh)return;
      const material=materialFor(mesh.material.clippingPlanes || null,color,opacity);
      const copy=new mesh.constructor(mesh.geometry,material);
      copy.matrixAutoUpdate=false;
      copy.renderOrder=5;
      copy.name='Selection';
      api.scene.add(copy);
      marks.push({mesh,copy});
    });
  }
  function sync(){
    for(const {mesh,copy} of marks) {
      let visible=true;
      for(let n=mesh;n;n=n.parent)if(!n.visible){visible=false;break;}
      copy.visible=visible;
      copy.matrix.copy(mesh.matrixWorld);
      copy.matrixWorldNeedsUpdate=true;
    }
  }
  function highlight(){
    clearMarks();
    if(current) {
      tint(current.targets,0x1bd3aa,.27);
      const target=current.device && circuits.controls(current.device)[current.index];
      if(target)for(const id of target.related)tint(devices.get(id)||[],0xffc451,.5);
    }
    if(hover && hover.targets[0]!==current?.targets[0])tint(hover.targets,0x59e6ca,.34);
    canvas.classList.toggle('pointable',!!hover);
    api.markDirty();
  }
  body.insertAdjacentHTML('beforeend',`
    <section id="inspect" data-design-status="PROPOSED" hidden aria-label="Вибраний предмет">
      <div class="i-head"><div><small id="i-type"></small><strong id="i-title"></strong></div>
        <button id="i-close" aria-label="Закрити">×</button></div>
      <div id="i-actions"></div>
      <div id="i-note"></div>
      <div id="i-tools"><button id="i-measure" aria-pressed="false">
        ${$('measure-toggle').querySelector('svg').outerHTML}Розміри</button>
        <button id="i-base" hidden></button><button id="i-config" hidden>Шари</button>
      </div>
      <div id="tape-msg" aria-live="polite"></div>
      <form id="i-form" hidden>
        <label>Підлога<input name="floor" type="number" required min="0" max="500"></label>
        <label>Стіна<input name="wall" type="number" required min="0" max="50"></label>
        <label>Стеля<input name="ceiling" type="number" required min="0" max="500"></label>
        <label>Контроль<input name="mark" type="number" required min="100" max="2000"></label>
        <button type="submit">Застосувати · мм</button></form>
    </section>`);
  const panel=$('inspect'), actions=$('i-actions'), ruler=$('measure-toggle');
  let current,hover,down,ruling=false,measuring=false,rough=false,snap=true,resume=false;
  const floor=()=>current?.w?.floor || current?.lamp?.floor || current?.device?.floor || current?.floor;
  function action(label,handler,on){
    const b=document.createElement('button');
    b.textContent=label;
    if(on!==undefined)b.setAttribute('aria-pressed',String(on));
    b.onclick=handler;
    actions.append(b);
    return b;
  }
  function update(){
    if(!current)return;
    const {name,device:p,w,node,index,action:kind}=current;
    $('i-type').textContent=(p?kinds[p.kind]:w?w.room:'Габарити')+' · '+floor()+' поверх'+(p?' · Проєкт':'');
    $('i-title').textContent=name;
    actions.replaceChildren();
    let note='';
    if(p){
      const keys=circuits.controls(p);
      keys.forEach((key,i)=>{
        const label=keys.length>1?(i+1)+' · '+key.name:key.fan?'Вентилятор':'Світло';
        const b=action(label,()=>{
          current.index=i;
          key.toggle();
          update();
        },key.on);
        b.classList.toggle('picked',keys.length>1 && index===i);
        b.title=key.on?'Вимкнути':'Увімкнути';
        b.setAttribute('aria-label',label+' · '+b.title);
        const state=document.createElement('small');
        state.textContent=key.on?'Увімк.':'Вимк.';
        b.append(state);
      });
      note=circuits.detail(p,index);
      if(keys.some(k=>k.pending))note+='  LED · прив’язку уточнити.';
      if(keys[index]?.fan)note+='  Умовний стан вентилятора.';
    } else if(kind) {
      const boiler=kind==='boiler', opened=boiler?window.HOUSE_BOILER.open:window.HOUSE_TABLES.state===kind;
      const label=boiler?(opened?'Закрити шафу':'Відкрити шафу'):
        opened?'Скласти':kind==='daily'?'Розкласти · 3 місця':'Розкласти · 6 місць';
      action(label,()=>{
        if(boiler)window.HOUSE_BOILER.toggle();
        else window.HOUSE_TABLES.toggle(kind);
        update();
      }).className='i-primary';
    }
    $('i-note').textContent=note.trim();
    $('i-tools').hidden=!(node || w || current.lamp);
    $('i-measure').setAttribute('aria-pressed',String(measuring));
    $('i-base').hidden=$('i-config').hidden=!measuring || !!node;
    $('i-base').textContent=rough?'Чорнові':'Чистові';
    if(!measuring)$('i-form').hidden=true;
    if(measuring)dim.measure(current,rough);else dim.clear();
    highlight();
  }
  function show(){
    if(panel.hidden) {
      resume=$('auto').checked;
      if(resume)$('auto').click();
      panel.hidden=false;
      body.classList.add('inspecting');
    }
    hover=null;
    $('i-form').hidden=true;
    panel.scrollTop=0;
  }
  function close(){
    hover=down=current=null;
    if(!panel.hidden) {
      panel.hidden=true;
      if(resume && !$('auto').checked && !window.HOUSE_WALK.active)$('auto').click();
    }
    measuring=ruling=false;
    ruler.setAttribute('aria-pressed','false');
    body.classList.remove('inspecting','measuring');
    dim.clear();
    highlight();
  }
  function toggleTape(){
    if(ruling){close();return;}
    window.HOUSE_WALK.release();
    show();
    current=null;
    measuring=false;
    ruling=true;
    body.classList.add('measuring');
    ruler.setAttribute('aria-pressed','true');
    $('i-type').textContent='Рулетка · мм';
    $('i-title').textContent='Виберіть дві точки в 3D';
    $('i-note').textContent='';
    $('i-tools').hidden=true;
    actions.replaceChildren();
    const snapButton=action('До вершин',()=>{
      snap=!snap;
      dim.setSnap(snap);
      snapButton.setAttribute('aria-pressed',String(snap));
    },snap);
    action('Очистити',dim.clear);
    dim.clear();
    highlight();
  }
  ruler.setAttribute('aria-pressed','false');
  ruler.title='Рулетка · M';
  ruler.onclick=toggleTape;
  $('i-close').onclick=close;
  $('i-measure').onclick=()=>{measuring=!measuring;update();};
  $('i-base').onclick=()=>{rough=!rough;update();};
  $('i-config').onclick=()=>{
    const form=$('i-form');
    form.hidden=!form.hidden;
    api.markDirty();
    if(!form.hidden)for(const [k,v] of Object.entries(dim.params[floor()]))form.elements[k].value=v;
  };
  $('i-form').onsubmit=e=>{
    e.preventDefault();
    const data=Object.fromEntries([...new FormData(e.target)].map(([k,v])=>[k,Number(v)]));
    const saved=dim.save(floor(),data);
    e.target.hidden=true;
    update();
    if(!saved)$('i-note').textContent='Збереження у браузері недоступне.';
  };

  let hoverTimer, pointer;
  function resetHover(){
    clearTimeout(hoverTimer);
    hoverTimer=null;
    if(hover){hover=null;highlight();}
  }
  function available(){
    return window.VIEWER_READY && !window.HOUSE_WALK.looking && !document.pointerLockElement &&
      !body.classList.contains('settings-open') && !$('photos').classList.contains('open');
  }
  canvas.addEventListener('pointermove',e=>{
    if(down && Math.hypot(e.clientX-down.x,e.clientY-down.y)>6)down=null;
    if(e.pointerType!=='mouse' || e.buttons || ruling || !available())return;
    pointer=e;
    if(hoverTimer)return;
    hoverTimer=setTimeout(()=>{
      hoverTimer=null;
      if(!available() || down || ruling)return;
      const next=identify(pointer);
      if(next?.targets[0]===hover?.targets[0] && next?.id===hover?.id && !!next===!!hover)return;
      hover=next;
      highlight();
    },80);
  },true);
  canvas.addEventListener('pointerleave',resetHover);
  canvas.addEventListener('pointerdown',e=>{
    resetHover();
    down=available() && e.isPrimary && e.button===0?{id:e.pointerId,x:e.clientX,y:e.clientY}:null;
  },true);
  canvas.addEventListener('pointercancel',()=>down=null,true);
  canvas.addEventListener('pointerup',e=>{
    const start=down;
    down=null;
    if(!start || start.id!==e.pointerId || !available() ||
       Math.hypot(e.clientX-start.x,e.clientY-start.y)>6)return;
    if(ruling){
      const hit=dim.pick(e,true);
      if(hit)dim.tape(hit);
      return;
    }
    const item=identify(e);
    if(!item){close();return;}
    show();
    current=item;
    measuring=!item.device && !item.action;
    update();
  },true);

  document.addEventListener('keydown',e=>{
    if(e.defaultPrevented || e.repeat || e.altKey || e.ctrlKey || e.metaKey ||
      e.target.closest('input,select,textarea') || document.querySelector('.settings-open,#photos.open'))return;
    if(e.key==='Escape')close();
    if(e.code==='KeyM' && !ruler.disabled)toggleTape();
  });
  for(const id of ['photos-button','walk-toggle','reset'])$(id).addEventListener('click',close,true);
  $('rooms').addEventListener('change',close);
  window.addEventListener('houselook',resetHover);
  for(const event of ['housefloor','housevisibility'])window.addEventListener(event,close);
  window.addEventListener('housepose',()=>{if(current?.action)update();});
  window.addEventListener('lightpreset',update);
  window.addEventListener('lightmaperror',()=>{$('i-note').textContent='Не вдалося завантажити карту освітлення.';});
  window.HOUSE_INSPECT={sync};
})();
