// Optional, in-scene setting-out aids. No measurements are sent to the server.
(() => {
  const api=window.VIEWER_TEST, dim=window.HOUSE_DIMENSIONS;
  const $=id=>document.getElementById(id);
  const points=__SERVICES__;
  const captions={
    SINK_WATER_DRAIN:'Мийка · вода й злив',DISHWASHER_WATER_DRAIN:'Посудомийка · вода й злив',
    WASHER_WATER_DRAIN:'Пральна машина · вода й злив',BASIN_WATER_DRAIN:'Умивальник · вода й злив',
    WC_SUPPLY:'Унітаз · вода',BATH_MIXER:'Ванна · змішувач',SHOWER_MIXER:'Душ · змішувач',
    BOILER_SERVICE_ZONE:'Котел · зона підключень'
  };
  const rooms={Kitchen:'Кухня',Ground_WC:'Душова',Laundry:'Пральня',Upper_Bath:'Ванна'};
  const button=document.createElement('button');
  button.className='wide';button.id='plumbing-toggle';button.setAttribute('aria-pressed','false');
  button.type='button';
  button.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M12 2C10 6 5 10 5 14a7 7 0 0 0 14 0c0-4-5-8-7-12ZM8.5 14a3.5 3.5 0 0 0 3.5 3.5"/></svg>Сантехніка';
  $('modes').append(button);
  const markers=[];
  let active=false;
  // Show services through cabinets in the current room, but keep the depth
  // test for other rooms and storeys. Use the same predicate for picking.
  function overlay(pin,camera){
    if(!window.HOUSE_WALK?.active)return true;
    const {floor,room}=pin.userData.install.w;
    if(window.HOUSE_WALK.floor!==floor)return false;
    const x=camera.position.x*1000,y=-camera.position.z*1000;
    return dim.walls.some(w=>w.floor===floor && w.room===room && w.face==='E' &&
      y>=w.a && y<=w.b && x>=w.plane) &&
      dim.walls.some(w=>w.floor===floor && w.room===room && w.face==='W' &&
      y>=w.a && y<=w.b && x<=w.plane);
  }
  function prepare(root,level,Batch){
    for(const p of points.filter(t=>t.level===level)){
      const x=Math.round(p.x_m*1000),y=Math.round(p.y_m*1000);
      const zone=p.type==='BOILER_SERVICE_ZONE';
      const walls=dim.walls.filter(w=>w.floor===level && w.room===rooms[p.room]).map(w=>{
        const [u,depth]='EW'.includes(w.face)?[y,x]:[x,y];
        return {w,u,depth,d:Math.abs(depth-w.plane)};
      }).filter(r=>r.u>=r.w.a && r.u<=r.w.b).sort((a,b)=>a.d-b.d);
      const {w,u,depth}=walls[0];
      const h=Math.round(p.height_aff_m*1000);
      const b=new Batch();
      b.lathe(0,0,-38,[[0,0],[24,8],[38,36],[24,67],[0,76]],0xffffff);
      const pin=b.mesh(new api.HighlightMaterial({color:zone?0xd47a17:0x0086ac,transparent:true,depthWrite:false}));
      pin.position.set(x/1000,h/1000,-y/1000);
      pin.name='Utility_'+p.id;
      pin.userData.viewer_fixed_finish=true;
      pin.userData.install={w,t:{id:p.id,h,u,depth,kind:'SERVICE',zone,caption:captions[p.type]}};
      pin.renderOrder=100;
      pin.onBeforeRender=(_renderer,_scene,camera)=>{
        pin.material.depthTest=!overlay(pin,camera);
      };
      pin.visible=active;
      root.add(pin);markers.push(pin);
    }
  }
  function toggle(value){
    if(active===value)return;
    active=value;
    button.setAttribute('aria-pressed',String(active));
    for(const pin of markers)pin.visible=active;
    window.dispatchEvent(new Event('plumbingtoggle'));
    api.markDirty();
  }
  button.onclick=()=>toggle(!active);
  button.title='Сантехніка · G';
  button.setAttribute('aria-description','Блакитні точки позначають воду та зливи, охриста — зону котла.');
  window.addEventListener('housefloor',e=>{
    button.disabled=e.detail===3;
    if(button.disabled)toggle(false);
  });
  // Retain existing point records. Other kinds have their own stable keys
  // and store the measured dimensions, never an inferred construction offset.
  const prefix='house.survey.1.';
  function fields(item){
    if(!item)return;
    const w=item.w,t=item.t,p=item.lamp;
    if(t){
      const left='NW'.includes(w.face)?w.b-t.u:t.u-w.a;
      const edge='NW'.includes(w.face)?w.ends[1]:w.ends[0];
      const trim=['Балкони','Фасад'].includes(w.room)?0:dim.params[w.floor].wall;
      return {id:t.id,fields:[['height','Центр від чистої підлоги',t.h],['left','Від лівого краю',left-(edge==='i'?trim:edge==='o'?-trim:0)]]};
    }
    if(item.o && item.workRefs)return {id:'opening.'+item.o.id,fields:item.workRefs};
    if(p?.id && item.workRefs)return {id:'lamp.'+p.id,fields:item.workRefs};
    if(item.node && item.workRefs && !item.node.userData.proposal && item.node.userData.curtain==null){
      const id=item.node.userData.cabinet_group || item.members?.[0]?.name || item.node.name;
      return {id:'object.'+item.floor+'.'+id,fields:item.workRefs};
    }
    if(w && item.workRefs)return {id:'span.'+[w.floor,w.face,w.plane,w.a,w.b,item.o?.id || (item.levels?'levels':'wall')].join('.'),fields:item.workRefs};
  }
  const validKey=s=>typeof s==='string' && /^[\w. -]{1,180}$/.test(s);
  function validate(record){
    const keys=['height','left','width','depth','x','y','ceiling','build'];
    return record && typeof record==='object' && !Array.isArray(record) &&
      Object.keys(record).every(k=>keys.includes(k) && (record[k]===null ||
        (Number.isInteger(record[k]) && record[k]>=0 && record[k]<=30000))) &&
      Object.values(record).some(Number.isInteger);
  }
  function read(id){
    try{const r=JSON.parse(localStorage.getItem(prefix+id));if(validate(r))return r;}catch{}
  }
  function pack(){
    const records=[];
    for(let i=0;i<localStorage.length;i++){
      const k=localStorage.key(i);
      if(!k?.startsWith(prefix))continue;
      const id=k.slice(prefix.length),values=read(id);
      if(values && validKey(id))records.push({id,values});
    }
    return {format:'house-survey-1',unit:'mm',records};
  }
  function merge(data){
    if(data?.format!=='house-survey-1'||data.unit!=='mm'||!Array.isArray(data.records) ||
       data.records.length>2500 || data.records.some(r=>!validKey(r?.id)||!validate(r.values)))throw Error('format');
    const added=[];
    try{
      for(const r of data.records){
        if(localStorage.getItem(prefix+r.id)!==null)continue;
        localStorage.setItem(prefix+r.id,JSON.stringify(r.values));added.push(r.id);
      }
    }catch(err){for(const id of added)localStorage.removeItem(prefix+id);throw err;}
    return added.length;
  }
  window.HOUSE_WORK={get active(){return active},prepare,overlay,fields,read,pack,merge,prefix,toggle};
})();