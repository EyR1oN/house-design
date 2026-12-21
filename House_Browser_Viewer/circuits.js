// Proposed controls. Selection never changes the light.
(() => {
  const light=window.HOUSE_LIGHTING;
  const rows=__DEVICES__;
  const controllers=new Map();
  const extra = [
    ['Living_LED','LED вітальні',1],['Bedroom_LED','LED спальні',2],
    ['Hood','Світло витяжки',1],['LIB_Child_Task_Lamp','Лампа в дитячій',2],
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
  function controls(p) {
    if(!['SWITCH','LIGHT_POINT','LOCAL','FAN_POINT'].includes(p.kind))return [];
    return (p.keys || [keyFor(p,0)]).map(key=>({
      name:key.includes('L1_097')?'Сходи':devices.get(key[0]).name,
      on:light.enabled(key[0]),
      toggle:()=>light.setLights(key,!light.enabled(key[0])),
      pending:key.some(id=>id.endsWith('LED') || id==='L2_114'),
      fan:key[0].endsWith('FAN_POINT'),
      related:p.keys?key:(controllers.get(p.id)||[]).map(l=>l.source.id)
    }));
  }
  function detail(p,i) {
    if (p.kind==='SOCKET')return 'Гнізд · '+p.modules + (['WET_ROOM_REVIEW','DISHWASHER'].includes(p.group)?' · місце уточнити':'');
    if (!p.keys && p.kind!=='LIGHT_POINT')return '';
    const key=keyFor(p,i);
    const links=(controllers.get(key[0])||[]).filter(l=>l.source!==p);
    const places=links.map(l=>l.source.name+(l.source.keys.length>1?' ('+(l.index+1)+')':''));
    return places.length?(p.keys?'Також · ':'Вимикач · ')+places.join(', '):'';
  }
  window.HOUSE_CIRCUITS={devices,controls,detail};
})();
