// One selection for the visible geometry, its actions and its measurements.
(() => {
  const api=window.VIEWER_TEST, dim=window.HOUSE_DIMENSIONS, circuits=window.HOUSE_CIRCUITS;
  const wiring=window.HOUSE_WIRING;
  const carousel='LIB_F69_Drainer';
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
        const id=dim.fixture(part,mesh) || part.userData.point_id || part.name.match(/^E\d_\d+_(?:SOCKET|SWITCH|PANEL|HOB_CONNECTION|FAN_POINT)/)?.[0];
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
    if(item.node?.name==='LIB_F69_Accent'){
      item.node=item.node.parent.getObjectByName('LIB_Dining_Console_Top') || item.node;
    }
    if(item.node?.name.startsWith('LIB_Dining_Ceramics_')) {
      const table=window.HOUSE_TABLES.state==='guests'?'Console':'Leaf';
      item.node=item.node.parent.getObjectByName('LIB_Dining_'+table+'_Top') || item.node;
    }
    const p=circuits.devices.get(item.id);
    if(p) {
      if(!devices)indexDevices();
      item.index=circuits.keyIndex(p,item.hit);
      item.name=p.name;
      item.device=p;
      item.targets=devices.get(p.id)||[];
      if(!item.lamp && !item.w && !item.node && item.mesh) {
        const c=new api.Box3().setFromObject(item.mesh).getCenter(new api.Vector3());
        item.lamp={floor:p.floor,x:Math.round(c.x*1000),y:Math.round(-c.z*1000),
          h:Math.round((c.y-(p.floor-1)*3.2)*1000),led:true};
      }
    } else if(item.node?.userData.label_uk) {
      const {cabinet_group:id,cabinet_motion:motion,label_uk}=item.node.userData;
      item.members=id?item.node.parent.children.filter(n=>n.userData.cabinet_group===id):[item.node];
      item.targets=item.members;
      item.name=label_uk;
      if(item.node.userData.carousel_pivot || item.node.userData.carousel_case){
        item.action='cabinet';
        item.cabinet=carousel;
      }else if(motion){
        item.action='cabinet';
        item.cabinet=id || item.node.name;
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
    const appliance=item.node?.name.match(/^LIB_Laundry_(Washer|Dryer)_/)?.[1] ||
      ({LIB_F69_OvenBody:'LIB_F69_Oven',LIB_F69_DishBody:'LIB_F69_Dishwasher',
        LIB_F69_MWBody:'LIB_F69_MW',LIB_F69_SinkBin:'LIB_F69_Waste',LIB_F69_Siphon:'LIB_F69_Waste',
        LIB_Yard_Pier2:'LIB_Yard_Gate',LIB_Yard_Pier3:'LIB_Yard_Gate',LIB_Yard_Pier1:'LIB_Yard_Wicket'})[item.node?.name];
    if(appliance){item.action='cabinet';item.cabinet=appliance;}
    if(item.part?.userData.install){
      item.targets=[item.part];item.name=item.t.caption;
    }
    if(item.part?.userData.sash){
      item.action='cabinet';
      item.name=item.part.userData.label_uk;
      item.cabinet=item.part.name;
      item.targets=[item.part];
    }
    if(item.part?.userData.door_leaf){
      // Measure the actual wall opening even when the slab is swung out.
      const {cabinet_group:id,label_uk}=item.part.userData;
      item.name=label_uk;
      item.action='cabinet';
      item.cabinet=id || item.part.name;
      if(id)item.targets=item.part.parent.children.filter(n=>n.userData.cabinet_group===id);
    }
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
    trackAim();
    for(const {mesh,copy} of marks) {
      let visible=true;
      for(let n=mesh;n;n=n.parent)if(!n.visible){visible=false;break;}
      copy.visible=visible;
      copy.matrix.copy(mesh.matrixWorld);
      copy.matrixWorldNeedsUpdate=true;
    }
  }
  function keyParts(parts,p,index) {
    if(p?.keys?.length!==2)return parts;
    const center=new api.Vector3();
    return parts.filter(mesh=>mesh.name.includes('_rocker') &&
      circuits.keyIndex(p,new api.Box3().setFromObject(mesh,true).getCenter(center))===index);
  }
  function highlight(){
    clearMarks();
    if(current) {
      const self=keyParts(current.targets,current.device,current.index);
      tint(self,0x1bd3aa,.27);
      const target=current.device && circuits.controls(current.device)[current.index];
      if(target)for(const id of target.related) {
        const p=circuits.devices.get(id);
        tint(keyParts(devices.get(id)||[],p,circuits.linkedKey(p,target)),0xffc451,.5);
      }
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
      <div id="i-note"></div><div id="wire-note" hidden></div>
      <div id="i-tools"><button id="i-measure" aria-pressed="false">
        ${$('measure-toggle').querySelector('svg').outerHTML}Розміри</button>
        <button id="i-route" hidden>Траса</button>
        <button id="i-base" hidden></button><button id="i-config" hidden>Шари</button>
      </div>
      <div id="tape-msg" aria-live="polite"></div>
      <form id="i-form" hidden>
        <div>Чистові розміри враховують готову підлогу, оздоблення стін і стелю. Чорнові рахуються від бетону та стін до оздоблення. Нижче вкажіть товщину шарів і висоту контрольної лінії в мм.</div>
        <label>Підлога<input name="floor" type="number" required min="0" max="500"></label>
        <label>Стіна<input name="wall" type="number" required min="0" max="50"></label>
        <label>Стеля<input name="ceiling" type="number" required min="0" max="500"></label>
        <label>Контроль<input name="mark" type="number" required min="100" max="2000"></label>
        <button type="submit">Застосувати · мм</button></form>
      <div id="work-info" hidden></div>
      <div id="survey" hidden>
        <div id="survey-result"></div>
        <button id="i-survey">Внести фактичний замір</button>
        <form id="survey-form" hidden>
          <section id="survey-inputs"></section>
          <p>Укажіть фактичні розміри після оздоблення. Для точки міряйте до центра. Сірі числа — проєкт. Збереження в цьому браузері.</p>
          <div><button type="submit">Зберегти</button><button type="button" id="survey-clear">Стерти замір</button></div>
        </form>
      </div>
      <details id="survey-files" hidden><summary>Перенести заміри</summary>
        <div><button id="survey-out">Зберегти JSON</button><button id="survey-in">Додати з файлу</button></div>
        <input type="file" hidden id="survey-file" accept=".json,application/json">
        <p id="survey-status" role="status">Лише фактичні заміри. Наявні записи не замінюються.</p>
      </details>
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
  // Service view lasts only while inspecting the outlet. Restore the drawer
  // before the global furniture toggle snapshots each object's visibility.
  let detached;
  function restoreDrawer(){
    if(!detached)return;
    detached.visible=true;
    detached=null;
    window.HOUSE_WALK?.refreshDining();
    api.markDirty();
  }
  function inspectOvenOutlet(node){
    const id='E1_008_SOCKET', device=circuits.devices.get(id);
    const w=dim.walls.find(w=>w.points.some(p=>p.id===id));
    if(!devices)indexDevices();
    if(!device || !w || !devices.has(id))return;
    detached=node;
    node.visible=false;
    window.HOUSE_WALK?.refreshDining();
    select({id,w,t:w.points.find(p=>p.id===id),device,index:0,name:device.name,targets:devices.get(id)});
  }
  window.addEventListener('housebeforevisibility',restoreDrawer);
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
        const label=keys.length>1?(i?'Права · ':'Ліва · ')+key.name:key.remote?'Пульт LED':key.fan?'Вентилятор':p.keys?key.name:p.group==='STAIR_LIGHT'?'Обидва бра':'Світло';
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
      if(detached)action('Повернути шухляду',close);
      if(keys[index]?.fan)note+='  Умовний стан вентилятора.';
    } else if(kind==='cabinet') {
      const key=current.cabinet;
      const opened=window.HOUSE_CABINETS.open(key);
      const text=key.startsWith('Curtain_')?(opened?'Розсунути штори':'Засунути штори'):
        current.part?.userData.sash?(opened?'Закрити вікно':'Провітрити'):(opened?'Закрити':'Відкрити');
      action(text,()=>{
        window.HOUSE_CABINETS.toggle(key);
        update();
      }).className='i-primary';
      if(key===carousel && opened){
        const spin=action('Повернути на 90°',()=>{
          window.HOUSE_CABINETS.turn();
          update();
        });
        spin.disabled=!window.HOUSE_CABINETS.canTurn();
        // The crosshair moves from the front to the dishes as the corner opens.
        // Keep the same primary action on the front, the case and the tray.
        spin.dataset.shortcut='2';
      }
      if(key==='LIB_F69_OvenBase' && opened && !window.HOUSE_CABINETS.busy)
        action('Зняти шухляду для доступу до розетки',()=>inspectOvenOutlet(node));
      if(key==='LIB_F69_Waste')action('Доступ до розетки посудомийки',()=>{
        const panel=node.parent.getObjectByName('LIB_Sink_Access');
        if(!window.HOUSE_CABINETS.open(panel.name))window.HOUSE_CABINETS.toggle(panel.name);
        select({node:panel,name:panel.userData.label_uk,floor:1,action:'cabinet',cabinet:panel.name,
          members:[panel],targets:[panel]});
      });
    } else if(kind) {
      const boiler=kind==='boiler', opened=boiler?window.HOUSE_BOILER.open:window.HOUSE_TABLES.state===kind;
      const label=boiler?(opened?'Закрити шафу':'Відкрити шафу'):
        opened?'Скласти':kind==='daily'?'Розкласти · 3 місця':'Розкласти · 4 стільці й диван';
      action(label,()=>{
        if(boiler)window.HOUSE_BOILER.toggle();
        else window.HOUSE_TABLES.toggle(kind);
        update();
      }).className='i-primary';
    }
    wiring.select(p,index,current.showRoute);
    $('i-route').hidden=!p?.xyz;
    $('i-route').setAttribute('aria-pressed',String(wiring.active));
    $('i-route').textContent=p?.kind==='PANEL'?'Проводка':'Траса';
    $('wire-note').hidden=!p?.xyz;
    $('wire-note').textContent=p?wiring.detail(p,index)+(wiring.active && p.xyz?' · Ескіз, не для монтажу':''):'';
    $('i-note').textContent=note.trim();

    $('i-tools').hidden=!(node || w || current.lamp || p?.xyz);
    $('i-measure').hidden=!(node || w || current.lamp);
    $('i-measure').setAttribute('aria-pressed',String(measuring));
    $('i-base').hidden=$('i-config').hidden=!measuring || !!node;
    $('i-base').textContent=rough?'Чорнові':'Чистові';
    $('i-base').title=rough?'Показати розміри після оздоблення':'Показати розміри до оздоблення';
    if(!measuring)$('i-form').hidden=true;
    if(wiring.active && measuring && w && !current.o && !['Балкони','Фасад'].includes(w.room)){
      $('wire-note').hidden=false;
      $('wire-note').textContent+=($('wire-note').textContent?' · ':'')+
        'Підлога ±0,000 · контроль +'+dim.params[floor()].mark+' мм';
    }
    if(measuring)dim.measure(current,rough);else dim.clear();
    $('survey').hidden=!measuring;
    if(measuring)showSurvey();
    $('survey-files').hidden=$('survey').hidden;
    const info=$('work-info');
    info.textContent=!measuring?'':
      current.t?.zone?'Зона котла за 3D-моделлю. Точки підключення визначає проєктант.':
      current.t?.kind==='SERVICE'?'Орієнтир підключення. Траси труб поки не визначені.':
      p?.xyz && p.kind!=='PANEL'?wiring.breakdown(p,index):'';
    info.hidden=!info.textContent;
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
    $('survey-form').hidden=true;
    $('survey-files').open=false;
    $('survey-status').textContent='Лише фактичні заміри. Наявні записи не замінюються.';
    $('work-info').hidden=$('survey-files').hidden=true;
    panel.scrollTop=0;
  }
  function close(){
    restoreDrawer();
    hover=down=current=null;
    wiring.select(null);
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
  function toggleTape(keepAim=false){
    restoreDrawer();
    if(ruling){close();return;}
    if(!keepAim)window.HOUSE_WALK.release();
    show();
    current=null;
    wiring.select(null);
    $('wire-note').hidden=$('survey').hidden=$('i-form').hidden=true;
    measuring=false;
    ruling=true;
    body.classList.add('measuring');
    ruler.setAttribute('aria-pressed','true');
    $('i-type').textContent='Рулетка · мм';
    $('i-title').textContent=keepAim?'Пробіл · позначити точку':'Виберіть дві точки в 3D';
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
  ruler.onclick=()=>toggleTape();
  $('i-route').onclick=()=>{
    current.showRoute=!current.showRoute;
    update();
  };
  window.addEventListener('wiretoggle',()=>{
    if(current?.device?.xyz)current.showRoute=wiring.active;
    update();
  });
  const formSurvey=$('survey-form'),work=window.HOUSE_WORK;
  function showSurvey(){
    const spec=work.fields(current);
    if(!spec?.fields.length){$('survey').hidden=true;return;}
    const record=work.read(spec.id);
    const result=[];
    $('survey-inputs').replaceChildren();
    for(const [key,label,expected] of spec.fields){
      const value=record?.[key];
      if(Number.isInteger(value)){
        const delta=value-expected;
        result.push(label+' '+value+' мм ('+(delta>0?'+':'')+delta+' мм до проєкту)');
      }
      const row=document.createElement('label');
      const input=document.createElement('input');
      input.name=key;input.type='number';input.min=0;input.max=30000;input.step=1;
      input.placeholder=String(expected);input.inputMode='numeric';
      input.required=!!current.t && key==='height';
      if(Number.isInteger(value))input.value=value;
      row.append(label+', мм',input);
      $('survey-inputs').append(row);
    }
    $('survey-result').textContent=result.length?'Факт · '+result.join(' · '):'';
    $('i-survey').textContent=result.length?'Змінити замір':'Внести фактичний замір';
    $('survey-clear').hidden=!result.length;
  }
  $('i-survey').onclick=()=>{
    formSurvey.hidden=!formSurvey.hidden;
    if(!formSurvey.hidden)formSurvey.scrollIntoView({block:'nearest'});
    api.markDirty();
  };
  function saveSurvey(record){
    const key=work.prefix+work.fields(current).id;
    try{
      if(record)localStorage.setItem(key,JSON.stringify(record));
      else localStorage.removeItem(key);
      formSurvey.hidden=true;
      update();
      api.markDirty();
    }catch{$('survey-result').textContent='Браузер заблокував збереження.';}
  }
  formSurvey.onsubmit=e=>{
    e.preventDefault();
    const record={};
    for(const input of $('survey-inputs').querySelectorAll('input')){
      if(input.value!=='')record[input.name]=input.valueAsNumber;
    }
    if(!Object.keys(record).length){$('survey-result').textContent='Внесіть хоча б один замір.';return;}
    saveSurvey(record);
  };
  $('survey-clear').onclick=()=>saveSurvey(null);
  $('survey-out').onclick=()=>{
    try{
      const data=work.pack();
      if(!data.records.length){$('survey-status').textContent='Збережених замірів поки немає.';return;}
      const a=document.createElement('a');
      a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
      a.download='house-survey.json';a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),5000);
      $('survey-status').textContent='Експортовано замірів · '+data.records.length;
    }catch{$('survey-status').textContent='Не вдалося зчитати заміри.';}
  };
  $('survey-in').onclick=()=>$('survey-file').click();
  $('survey-file').onchange=async e=>{
    const file=e.target.files[0];
    if(!file)return;
    try{
      if(file.size>1000000)throw Error('large');
      const data=JSON.parse(await file.text()),added=work.merge(data);
      if(current)update();
      $('survey-status').textContent='Додано '+added+' із '+data.records.length+'. Наявні заміри збережено.';
    }catch{$('survey-status').textContent='Файл не вдалося прочитати. Оберіть JSON з цього переглядача.';}
    e.target.value='';
  };
  window.addEventListener('plumbingtoggle',()=>{
    resetAim();
    if(current?.t?.kind==='SERVICE' && !work.active)close();
  });
  $('i-close').onclick=close;
  $('i-measure').onclick=()=>{measuring=!measuring;update();};
  $('i-base').onclick=()=>{rough=!rough;update();};
  $('i-config').onclick=()=>{
    const form=$('i-form');
    form.hidden=!form.hidden;
    api.markDirty();
    if(!form.hidden){
      for(const [k,v] of Object.entries(dim.params[floor()]))form.elements[k].value=v;
      form.scrollIntoView({block:'nearest'});
    }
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
    select(identify(e));
  },true);

  function select(item){
    if(item?.id!=='E1_008_SOCKET')restoreDrawer();
    if(!item){close();return;}
    show();
    current=item;
    measuring=!!(item.node || item.w || item.lamp);
    item.showRoute=!!item.device?.xyz;
    update();
  }
  // The crosshair and the mouse use the same hit test, including wall clipping,
  // grouped cabinets, hidden furniture and individual switch keys.
  function centerPointer(){
    const r=canvas.getBoundingClientRect();
    api.camera.updateMatrixWorld(true);
    return {pointerType:'mouse',clientX:r.left+r.width/2,clientY:r.top+r.height/2};
  }
  const aim=()=>identify(centerPointer());
  function sameItem(a,b){
    if(!a || !b)return false;
    if(a.t?.kind==='SERVICE' || b.t?.kind==='SERVICE')return a.part===b.part;
    if(a.device || b.device)return !!a.device && a.device===b.device && a.index===b.index;
    if(a.node || b.node)return a.members?.[0]===b.members?.[0];
    return a.w===b.w && a.o===b.o && a.levels===b.levels;
  }
  const shortcuts=[
    ['R','Розміри й траса під прицілом'],['Пробіл','Дія або світло'],['1 / 2','Ліва / права клавіша'],
    ['2','Повернути відкриту карусель'],
    ['Z','Розміри'],['T','Траса точки'],['C','Чистові / чорнові'],['X','Закрити картку'],
    ['B','Меблі'],['V','Проводка поверху'],['G','Сантехніка'],['N','День / ніч'],['P','Прогулянка / вихід'],
    ['M','Рулетка · Пробіл для точки'],['WASD','Рух'],['Q / E','Поворот'],['Esc / F','Курсор / огляд']
  ];
  $('viewport').insertAdjacentHTML('beforeend',`
    <div id="aim-tip" hidden></div><div id="key-status" role="status" hidden></div>
    <section id="key-guide" hidden aria-label="Керування з клавіатури">
      <div class="i-head"><strong>Клавіші</strong><button aria-label="Закрити довідку">H ×</button></div>
      ${shortcuts.map(([key,label])=>'<div><kbd>'+key+'</kbd>'+label+'</div>').join('')}
    </section>`);
  const guide=$('key-guide'), tip=$('aim-tip'), status=$('key-status');
  guide.querySelector('button').onclick=()=>guide.hidden=true;
  let statusTimer,aimTimer,lastView='';
  function feedback(text){
    clearTimeout(statusTimer);
    status.textContent=text;
    status.hidden=false;
    statusTimer=setTimeout(()=>status.hidden=true,1500);
  }
  // Only inspect after the camera settles. Never raycast the whole house every frame.
  function trackAim(){
    const cam=api.camera;
    if(!window.HOUSE_WALK.looking || current || ruling){
      clearTimeout(aimTimer);
      tip.hidden=true;
      lastView='';
      return;
    }
    const view=[...cam.position.toArray(),...cam.quaternion.toArray(),cam.fov].join('/');
    if(lastView===view)return;
    lastView=view;
    clearTimeout(aimTimer);
    tip.hidden=true;
    aimTimer=setTimeout(()=>{
      if(!window.HOUSE_WALK.looking || current || ruling)return;
      const item=aim();
      if(!item?.action && !item?.device)return;
      const keys=item.device?circuits.controls(item.device):[];
      const action=item.cabinet===carousel?
        (window.HOUSE_CABINETS.open(carousel)?'Пробіл · закрити　2 · повернути':'Пробіл · відкрити'):
        keys.length>1?'1 / 2 · клавіші':item.action || keys.length?'Пробіл · дія':'R · розміри й траса';
      tip.textContent=item.name+'　'+action;
      tip.hidden=false;
    },140);
  }
  const modes={
    KeyG:['plumbing-toggle','Сантехніку приховано','Сантехніка · блакитні точки води й зливу, охриста — котел'],
    KeyB:['electrical-toggle','Меблі видно','Меблі сховано'],
    KeyV:['wiring-toggle','Проводку сховано','Проводку видно'],
    KeyN:['night-toggle','День','Ніч']
  };
  const tools={KeyZ:'i-measure',KeyT:'i-route',KeyC:'i-base'};
  document.addEventListener('keydown',e=>{
    if(e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || e.isComposing ||
      e.target.closest?.('input,select,textarea,[contenteditable]') ||
      document.querySelector('.settings-open,#photos.open,dialog[open]') || !window.VIEWER_READY)return;
    const code=e.code, looking=window.HOUSE_WALK.looking;
    if(code==='Space' && !looking && e.target.closest?.('button,a'))return;
    const local=code==='KeyR' || code==='Space' || code==='Digit1' || code==='Digit2' || tools[code];
    const tapePoint=looking && ruling && code==='Space';
    if(local && !tapePoint && ((!looking && !current) || ruling))return;
    if(!(local || modes[code] || ['KeyM','KeyH','KeyX','KeyP','Escape'].includes(code)))return;
    if(code==='Escape' && guide.hidden && panel.hidden)return;
    e.preventDefault();
    if(e.repeat)return;
    if(code==='KeyH'){guide.hidden=!guide.hidden;return;}
    if(!guide.hidden){guide.hidden=true;if(code==='Escape')return;}
    if(code==='Escape' || code==='KeyX'){close();return;}
    if(code==='KeyM'){if(!ruler.disabled)toggleTape(looking);return;}
    if(tapePoint){
      const hit=dim.pick(centerPointer(),true);
      if(hit)dim.tape(hit);
      return;
    }
    if(code==='KeyP'){$('walk-toggle').click();return;}
    if(modes[code]){
      const [id,off,on]=modes[code], button=$(id);
      if(button.disabled){feedback('Недоступно в цьому режимі');return;}
      if(code==='KeyV' && current?.device?.xyz)close();
      button.click();
      feedback(button.getAttribute('aria-pressed')==='true'?on:off);
      return;
    }
    const item=looking?aim():current;
    if(!item){close();feedback('Наведіть приціл на предмет');return;}
    const same=sameItem(current,item);
    if(code==='KeyR'){
      if(same && measuring && (!item.device?.xyz || current.showRoute))close();
      else select(item);
      return;
    }
    if(tools[code]){
      if(!same){
        select(item);
        if(code==='KeyZ' || code==='KeyT' && item.showRoute)return;
      }
      const tool=$(tools[code]);
      if(!tool.hidden)tool.click();
      else feedback(code==='KeyT'?'Для цього предмета немає траси':'Спершу відкрийте розміри');
      return;
    }
    const i=code==='Digit2'?1:code==='Digit1'?0:item.index || 0;
    if(!same)select(item);
    const action=code==='Space' && item.cabinet===carousel?actions.querySelector('.i-primary'):actions.children[i];
    if(action)action.click();
    else if(code!=='Space')feedback('Немає такої клавіші');
  });
  function resetAim(){
    guide.hidden=tip.hidden=true;
    clearTimeout(aimTimer);
    lastView='';
  }
  for(const event of ['housefloor','housevisibility','housesettings','housepose','blur'])window.addEventListener(event,resetAim);
  $('walk-toggle').addEventListener('click',resetAim);
  window.addEventListener('houselook',()=>{if(ruling)$('i-title').textContent='Пробіл · позначити точку';});
  $('photos-button').addEventListener('click',resetAim);
  for(const id of ['photos-button','walk-toggle','reset'])$(id).addEventListener('click',close,true);
  $('rooms').addEventListener('change',close);
  window.addEventListener('houselook',resetHover);
  for(const event of ['housefloor','housevisibility'])window.addEventListener(event,close);
  window.addEventListener('housepose',()=>{if(current?.action)update();});
  window.addEventListener('lightpreset',update);
  window.addEventListener('lightmaperror',()=>{$('i-note').textContent='Не вдалося завантажити карту освітлення.';});
  window.HOUSE_INSPECT={sync};
})();
