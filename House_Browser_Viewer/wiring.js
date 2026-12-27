// Schematic paths in viewer coordinates. They describe endpoints, not cable lengths,
// protection devices, penetrations or a verified installation.
(() => {
  const api=window.VIEWER_TEST, dim=window.HOUSE_DIMENSIONS, circuits=window.HOUSE_CIRCUITS;
  const $=id=>document.getElementById(id), devices=circuits.devices;
  const panels=new Map(), wallOf=new Map();
  for(const p of devices.values())if(p.kind==='PANEL')panels.set(p.floor,p);
  for(const w of dim.walls)for(const t of w.points)wallOf.set(t.id,w);
  const power=p=>p.kind==='SOCKET'||p.kind==='HOB_CONNECTION';
  const names={
    GROUND_GENERAL:'Загальні розетки',FRIDGE:'Холодильник',OVEN:'Духовка',MICROWAVE:'Мікрохвильовка',
    DISHWASHER:'Посудомийка',HOB:'Електропідпал газової поверхні',HOOD:'Витяжка',MEDIA:'Медіатехніка',
    WASHER:'Пральна машина',DRYER:'Сушарка',WET_ROOM_REVIEW:'Волога зона · уточнити',
    BEDROOM_GENERAL:'Розетки спальні',BEDROOM_MEDIA:'Медіатехніка спальні',OFFICE_1:'Робочі місця',
    PRINTER:'3D-принтер',OFFICE_GENERAL:'Розетки кабінету',WARDROBE_GENERAL:'Гардеробна',
    UPPER_GENERAL:'Загальні розетки',UPPER_CHILD:'Дитяча',OUTDOOR_GENERAL:'Зовнішні розетки',
    BOILER:'Котел',NETWORK_POWER:'Мережеве обладнання',AC_LIVING:'Кондиціонер вітальні',
    AC_OFFICE:'Кондиціонер кабінету',KITCHEN_WORKTOP:'Робоча зона кухні'
  };
  const button=document.createElement('button');
  button.id='wiring-toggle';
  button.className='wide';
  button.setAttribute('aria-pressed','false');
  button.innerHTML=`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M6 5h9v14h3"/><circle cx="4" cy="5" r="2"/><circle cx="20" cy="19" r="2"/></svg>Проводка`;
  $('modes').append(button);
  $('viewport').insertAdjacentHTML('beforeend',`<div id="wire-key" hidden>
    <strong>Ескіз</strong><button>Розетки</button><button>Світло</button><button>Клавіші</button>
    <button id="wire-off" aria-label="Вимкнути проводку">×</button></div>`);
  let filter=-1;
  const filters=[...$('wire-key').querySelectorAll('button:not(#wire-off)')];
  function isolate(value){
    filter=value;
    filters.forEach((b,i)=>b.setAttribute('aria-pressed',String(filter===i)));
    api.markDirty();
  }
  filters.forEach((b,i)=>{
    b.setAttribute('aria-pressed','false');
    b.onclick=()=>isolate(filter===i?-1:i);
  });
  $('wire-off').onclick=()=>toggle(false);
  let overview=false, active=false, focus=null, index=0, shown='', floor=1;
  const meshes=[];
  const colors=[0x008dea,0xf08a00,0x9347df];
  const endpoint=p=>[p.xyz[0],p.xyz[1]+(p.floor-1)*3.2,p.xyz[2]];
  const compact=path=>path.filter((a,i)=>!i||a.some((v,j)=>Math.abs(v-path[i-1][j])>.00001));
  function drop(p,i) {
    let [x,y,z]=endpoint(p);
    const upper=p.floor===2;
    if(p.keys?.length===2 && i!=null){
      const offset=(i?1:-1)*rockerOffset;
      if('EW'.includes(p.face))z+=p.face==='W'?offset:-offset;
      else x+=p.face==='N'?-offset:offset;
    }
    const top=upper?5.865:2.865;
    const path=[[x,y,z]];
    let X=x,Z=z;
    // Move the drawn line slightly into the room so it remains visible on plaster.
    const w=wallOf.get(p.id);
    if(w) {
      const side='EW'.includes(w.face), u=(side?-z:x)*1000;
      const plane=w.plane/1000+('EN'.includes(w.face) ? .025 : -.025);
      if(side)X=plane;else Z=-plane;
      path.push([X,y,Z]);
      // Detour around the nearest jamb for points below a window.
      for(const gap of w.openings)if(gap.bottom>p.xyz[1]*1000 && gap.a<=u && gap.b>=u){
        const along=(u-gap.a<gap.b-u?gap.a-100:gap.b+100)/1000;
        if(side)Z=-along;else X=along;
        path.push([X,y,Z]);
      }
    }
    // Exterior transitions are schematic. Keep the ceiling runs inside the footprint.
    if(p.id==='E1_021_SOCKET'){
      // Go around the storage door on the solid wall at the head of the stairs.
      path.push([X,y,-7.435],[X,top,-7.435],[X,top,-7.0]);
      return path;
    }
    if(p.id==='L1_059'){
      // Join the switch riser on the other face of the same partition.
      const [sx,,sz]=drop(devices.get('E1_020_SWITCH')).at(-1);
      path.push([X,y,sz],[sx,y,sz],[sx,top,sz]);
      return path;
    }
    if(X>10.9 && !upper)X=10.37;
    if(Z< -12)Z=-11.79;
    if(p.id==='L2_130' || p.id==='E2_131_SOCKET')Z=-2.65;
    if(p.id==='L1_103')X=8.29;
    const [a,,b]=path.at(-1);
    if(X!==a || Z!==b){
      // Cross the envelope above openings, never at socket height in a room.
      path.push([a,top,b],[X,top,b]);
    }
    path.push([X,top,Z]);
    return path;
  }
  // One stair circuit. Both sconces meet on the solid side wall. Only turn
  // towards the panel beyond the landing, clear of the open stair flight.
  const low=devices.get('L1_097'), high=devices.get('L2_096');
  const bottom=devices.get('E1_094_SWITCH'), top=devices.get('E2_050_SWITCH');
  const stairPoints=[low,high,bottom,top];
  const stairKey=(p,i)=>stairPoints.includes(p) && (p!==top || i===0);
  const rockerOffset=.0375;
  function stairNetwork(){
    const end=drop(panels.get(1)).reverse();
    const [,y,pz]=end[0], trunk=7.635;
    const [lx,ly,lz]=endpoint(low), [hx,hy,hz]=endpoint(high);
    const wall=lx+.025;
    const [tx,ty,tz]=endpoint(top), left=tx+rockerOffset, landing=tz-.024;
    const join=[wall,y,hz], turn=[left,y,landing], feed=[trunk,y,landing];
    const [bx,by,bz]=endpoint(bottom), back=bz+.025;
    const supply=compact([feed,[trunk,y,pz],...end]);
    const shared=[join,[wall,y,landing],turn,feed];
    const branches=new Map([
      [low,[[lx,ly,lz],[wall,ly,lz],[wall,y,lz],join]],
      [high,[[hx,hy,hz],[wall,hy,hz],join]],
      [bottom,[[bx,by,bz],[bx,by,back],[bx,y,back],[trunk,y,back],feed]],
      [top,[[left,ty,tz],[left,ty,landing],turn]]
    ]);
    return {branches,shared,supply};
  }
  const stairs=stairNetwork();
  function route(p,i=0) {
    if(stairKey(p,i)){
      const branch=stairs.branches.get(p);
      const tail=stairs.shared.slice(stairs.shared.indexOf(branch.at(-1))+1);
      return [...branch,...tail,...stairs.supply.slice(1)];
    }
    const path=drop(p,i), end=drop(panels.get(p.floor)).reverse();
    const [x,y,z]=path.at(-1), [px,,pz]=end[0];
    // Pass beside the stair void and on the inside of the entry recess.
    const lane=power(p)?0:p.keys?-.055:.055;
    const trunk=(p.floor===1?7.58:7.66)+lane;
    if(x>10.4 && z> -2.6 && p.floor===2)path.push([10.36,y,z]);
    path.push([trunk,y,z],[trunk,y,pz],[px,y,pz],...end);
    return compact(path);
  }
  // Batch rectangular sections by colour. No raycast targets, shadows or per-frame rebuilds.
  function section(out,a,b,r) {
    const axis=a.findIndex((v,i)=>Math.abs(v-b[i])>.00001);
    if(axis<0)return;
    const corners=[];
    for(let k=0;k<8;k++){
      const pt=a.map((v,j)=>((k>>j)&1)?Math.max(v,b[j])+r:Math.min(v,b[j])-r);
      corners.push(pt);
    }
    for(const [i,j,k,l] of [[0,1,3,2],[4,5,7,6],[0,1,5,4],[2,3,7,6],[0,2,6,4],[1,3,7,5]])
      out.push(...corners[i],...corners[j],...corners[k],...corners[i],...corners[k],...corners[l]);
  }
  function draw(vertices,color,ghost=false){
    if(!vertices.length)return;
    const geo=new api.Geometry();
    geo.setAttribute('position',new api.Attribute(new Float32Array(vertices),3));
    const mat=new api.HighlightMaterial({color,side:2,transparent:true,opacity:ghost ? .36 : .94,
      depthWrite:false,depthTest:!ghost,toneMapped:false});
    const mesh=new api.Mesh(geo,mat);
    mesh.name=ghost?'RouteBehind':'Route';
    mesh.renderOrder=ghost?6:7;
    api.scene.add(mesh);
    meshes.push(mesh);
  }
  function clear(){
    for(const m of meshes){m.removeFromParent();m.geometry.dispose();m.material.dispose();}
    meshes.length=0;
  }
  function sync(){
    const walk=window.HOUSE_WALK.active;
    const f=walk?window.HOUSE_WALK.floor:floor;
    const selected=focus?.xyz?focus:null;
    const disabled=!walk && floor===3;
    if(button.disabled!==disabled)button.disabled=disabled;
    const key=active?[f,walk,selected?.id,index,filter].join('/'):'';
    if(key===shown)return;
    shown=key;
    clear();
    $('wire-key').hidden=!active || f===3 || !!selected;
    if(!active || f===3)return;
    const buffers=[[],[],[]], hidden=[[],[],[]];
    const isolated=selected && selected.kind!=='PANEL';
    const control=isolated?circuits.controls(selected)[index]:null;
    const chosen=new Set([selected?.id,...(control?.related || [])]);
    function drawPath(path,c){
      for(let i=1;i<path.length;i++){
        const a=path[i-1],b=path[i];
        section(buffers[c],a,b,isolated ? .009 : .011);
        if(!isolated)continue;
        const length=Math.hypot(...b.map((v,j)=>v-a[j]));
        const at=t=>b.map((v,j)=>a[j]+(v-a[j])*Math.min(1,t/length));
        for(let t=0;t<length;t+=.15)section(hidden[c],at(t),at(t+.085),.011);
      }
    }
    const stairSelection=isolated && stairKey(selected,index);
    const showStairs=isolated?stairSelection:(!selected || selected.floor===1);
    if(showStairs && (selected || filter!==0)){
      // Draw the common run once. In a first-floor cutaway stop the risers
      // at the slab instead of drawing them into the hidden upper storey.
      const cut=!walk && f===1;
      const switchesOnly=!selected && filter===2;
      drawPath(stairs.supply,switchesOnly?2:1);
      if(!switchesOnly)drawPath(stairs.shared,1);
      else drawPath(stairs.shared.slice(-2),2);
      for(const [device,branch] of stairs.branches){
        const c=device.keys?2:1;
        if(!selected && filter>=0 && filter!==c)continue;
        if(cut && device.floor===2){
          const [x,,z]=branch.at(-1);
          drawPath([[x,3.2,z],branch.at(-1)],c);
        }else drawPath(branch,c);
      }
    }
    if(!stairSelection)for(const p of devices.values()) {
      if(!p.xyz || p.kind==='PANEL' || (!walk && f!==p.floor))continue;
      if(isolated ? !chosen.has(p.id) : p.floor!==(selected?.floor || f))continue;
      if(p!==top && stairKey(p,0))continue;
      const c=power(p)?0:p.keys?2:1;
      if(!selected && filter>=0 && c!==filter)continue;
      const keyIndex=control?circuits.linkedKey(p,control):p===top?1:null;
      drawPath(route(p,keyIndex),c);
    }
    colors.forEach((c,i)=>{draw(hidden[i],c,true);draw(buffers[i],c);});
  }
  // An individual route temporarily takes the place of the floor overview.
  // Returning to the overview must preserve its filter and on/off state.
  function select(p,i=0,showRoute=true){
    focus=p;index=i;
    active=p?.xyz?showRoute:overview;
    api.markDirty();
  }
  function toggle(value){
    overview=active=value;
    if(!overview)isolate(-1);
    button.setAttribute('aria-pressed',String(overview));
    window.dispatchEvent(new Event('wiretoggle'));
    api.markDirty();
  }
  button.onclick=()=>toggle(!overview);
  window.addEventListener('housefloor',e=>{
    floor=e.detail;
    button.disabled=floor===3;
    if(floor===3)toggle(false);
  });
  function detail(p,i=0){
    if(!p.xyz)return '';
    if(p.kind==='PANEL')return 'Щиток · '+p.floor+' поверх · '+[...devices.values()].filter(q=>q.floor===p.floor && power(q)).length+' точок живлення';
    if(stairKey(p,i))return 'Сходи · Щиток 1 поверху';
    const group=power(p)?'Група · '+names[p.group]+' · ':'';
    return group+'Щиток '+p.floor+' поверху';
  }
  function breakdown(p,i){
    if(!p.xyz || p.kind==='PANEL')return detail(p,i);
    let horizontal=0,vertical=0;
    const path=route(p,i);
    for(let j=1;j<path.length;j++){
      const [x,y,z]=path[j],a=path[j-1];
      horizontal+=Math.hypot(x-a[0],z-a[2]);vertical+=Math.abs(y-a[1]);
    }
    return p.id+' · до щитка за ескізом · горизонталь '+Math.round(horizontal*1000)+
      ' мм · вертикаль '+Math.round(vertical*1000)+' мм · без запасу й спільних відгалужень';
  }
  window.HOUSE_WIRING={breakdown,select,sync,toggle,detail,route,get active(){return active;}};
})();
