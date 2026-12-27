// Proposed controls. Selection never changes the light.
(() => {
  const light=window.HOUSE_LIGHTING;
  const rows=__DEVICES__;
  const controllers=new Map();
  const extra = [
    ['Living_LED','LED вітальні',1],['Bedroom_LED','LED спальні',2],
    ['Hood','Світло витяжки',1],['LIB_Child_Task_Lamp','Лампа біля дитячого ліжка',2],
    ['LIB_Child_Task_Lamp_Desk','Лампа на письмовому столі',2],
    ['LIB_Office_Task_Lamp_1','Лампа біля балкона',2],['LIB_Office_Task_Lamp_2','Лампа біля входу',2]
  ];
  for (const [id,name,floor] of extra) rows.push({id,name,floor,kind:id.endsWith('LED')?'LIGHT_POINT':'LOCAL'});
  const devices = new Map(rows.map(p=>[p.id,p]));
  for (const p of rows) {
    p.keys?.forEach((key,index)=>{
      for (const id of key) {
        if (!controllers.has(id)) controllers.set(id,[]);
        controllers.get(id).push({source:p,index,key});
      }
    });
  }

  const keyFor=(p,i)=>p.keys?.[i] || controllers.get(p.id)?.[0].key || [p.id];
  // A shared load has one state, even when selected via either fixture or either switch.
  function related(p,key) {
    const links=controllers.get(key[0]) || [];
    return [...key,...links.map(l=>l.source.id)].filter(id=>id!==p.id);
  }
  function controls(p) {
    if(!['SWITCH','LIGHT_POINT','LOCAL','FAN_POINT'].includes(p.kind))return [];
    return (p.keys || [keyFor(p,0)]).map(key=>({
      name:key.includes('L1_097')?'Сходи':devices.get(key[0]).name,
      on:light.enabled(key[0]),
      toggle:()=>light.setLights(key,!light.enabled(key[0])),
      remote:key.some(id=>id.endsWith('LED') || id==='L2_114'),
      fan:key[0].endsWith('FAN_POINT'),
      loads:key,
      related:related(p,key)
    }));
  }
  function detail(p,i) {
    if (p.id.endsWith('LED') || p.id==='L2_114')return 'Керування з пульта';
    if (p.kind==='SOCKET')return 'Гнізд · '+p.modules + (['WET_ROOM_REVIEW','DISHWASHER'].includes(p.group)?' · місце уточнити':'');
    if (!p.keys && p.kind!=='LIGHT_POINT')return '';
    const key=keyFor(p,i);
    if(key.includes('L1_097'))return 'Обидва бра разом · внизу й лівою клавішею вгорі';
    const links=(controllers.get(key[0])||[]).filter(l=>l.source!==p);
    const places=links.map(l=>l.source.name+(l.source.keys.length>1?(l.index?' · права':' · ліва'):''));
    return places.length?(p.keys?'Також · ':'Вимикач · ')+places.join(', '):'';
  }
  // Identify the physical key by its position as seen from the room. The
  // order in which rocker meshes were exported varies between switches.
  function keyIndex(p,point){
    if(p.keys?.length!==2 || !point)return 0;
    const offset='EW'.includes(p.face)?p.xyz[2]-point.z:point.x-p.xyz[0];
    return ('NW'.includes(p.face)?-offset:offset)>0?1:0;
  }
  function linkedKey(p,control){
    return p.keys?.findIndex(key=>key.includes(control.loads[0])) ?? 0;
  }
  window.HOUSE_CIRCUITS={devices,controls,detail,keyIndex,linkedKey};
})();
