// Exercise actual object hits and check that every mechanism reverses.
// Usage: node automation/verify_interior.cjs [phone|desktop] [site path]
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
(async()=>{
 const phone=process.argv[2]==='phone';
 const b=await chromium.launch({channel:process.env.BROWSER_CHANNEL||'msedge',args:[
   '--enable-webgl','--ignore-gpu-blocklist','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 try{
   const p=await b.newPage({viewport:phone?{width:390,height:844}:{width:900,height:590},
     hasTouch:phone,isMobile:phone,reducedMotion:'reduce'});
   const errors=[];
   p.setDefaultTimeout(90000);
   p.on('pageerror',e=>{console.error(e.message);errors.push(e.message)});
   p.on('console',m=>{
     if(m.type()==='error'||/Missing storage|unavailable/i.test(m.text()))errors.push(m.text().slice(0,270));
   });
   if(process.argv[3]){
     const root=path.resolve(process.argv[3]);
     await p.route('https://viewer.test/**',route=>{
       const name=new URL(route.request().url()).pathname;
       const file=path.resolve(root,'.'+(name==='/'?'/index.html':name));
       return file.startsWith(root+path.sep)?route.fulfill({path:file}):route.abort();
     });
     await p.goto('https://viewer.test/');
   }else await p.goto(pathToFileURL('House_Browser_Viewer/House_Viewer.html').href);
   await p.waitForFunction(()=>window.VIEWER_READY || window.VIEWER_ERROR);
   assert(await p.evaluate(()=>!!window.VIEWER_READY && HOUSE_LIGHTING.ready));
   const click=selector=>phone?p.tap(selector):p.click(selector);
   await click('#walk-toggle');
   await p.waitForFunction(()=>HOUSE_WALK.active);
   if(!phone)await p.keyboard.press('f');
   const report=await p.evaluate(()=>{
     const {models,scene}=VIEWER_TEST,c=HOUSE_CABINETS;
     const units=new Map(),stock=[];
     const check=(v,msg)=>{if(!v)throw Error(msg)};
     for(const root of [models[1],models[2]])for(const node of root.children){
       const d=node.userData;
       node.traverse(o=>{if(o.userData.contents)stock.push(o)});
       if(!d.cabinet_motion&&!d.boiler_hinge)continue;
       const id=d.boiler_hinge?'boiler':d.cabinet_group||node.name;
       if(!units.has(id))units.set(id,[]);
       units.get(id).push(node);
     }
     check(units.get('LIB_Storage_Basket')?.[0].children.length===2,'empty or detached pull-out');
     const hooks=models[2].getObjectByName('LIB_Upper_Bath_Hooks');
     const hookBox=new VIEWER_TEST.Box3().setFromObject(hooks,true);
     check(Math.abs(hookBox.min.z+7.110)<.001 && Math.abs(hookBox.max.y-4.674)<.001 &&
       Math.abs(hookBox.max.x-hookBox.min.x-.688)<.001,'upper bath towel hook alignment');
     const original=new Map();
     scene.updateMatrixWorld(true);
     for(const parts of units.values())for(const part of parts)original.set(part,part.matrix.clone());
     const checkStock=()=>{
       for(const o of stock)check(o.visible===o.userData.contents.some(id=>c.open(id)),o.name);
     };
     checkStock();
     for(const [key,parts] of units){
       const state=c.open(key);
       c.toggle(key);
       check(c.open(key)!==state && !c.busy,key+' state');
       check(parts.some(n=>!n.matrix.equals(original.get(n))),key+' static');
       checkStock();
       c.toggle(key);
       if(key.startsWith('Curtain_') && parts[0].userData.door)c.toggle(parts[0].userData.door);
       checkStock();
       for(const n of parts)check(n.matrix.equals(original.get(n)),key+' not restored');
     }
     for(const [key,parts] of units)for(const n of parts)check(n.matrix.equals(original.get(n)),key+' drift');
     for(const [track,door] of [['Curtain_0','TerraceDoor'],['Curtain_1','BalconyREAR'],['Curtain_2','BalconyFRONT']]){
       c.toggle(track);
       check(!c.open(door)&&c.open(track),track+' blocks '+door);
       c.toggle(door);
       check(c.open(door)&&!c.open(track),door+' opens through fabric');
     }
     for(const [k,v] of [['LIB_F69_Pan1','LIB_F69_Bar11'],['LIB_F74_Junior0','LIB_F74_Junior1'],['LIB_F69_Drainer','LIB_F69_Waste']]){
       c.toggle(k);c.toggle(v);check(!c.open(k)&&c.open(v),k+' collision');c.toggle(v);
     }
     const bounds=n=>new VIEWER_TEST.Box3().setFromObject(n,true);
     const node=(f,id)=>models[f].getObjectByName(id);
     c.toggle('ShowerFold');
     for(const part of units.get('ShowerFold')){
       const b=bounds(part);
       check(b.min.x>6.21 && b.max.x<6.38 && b.min.z>-4.84 && b.max.z< -4.37,'Folded shower clearance');
     }
     c.toggle('ShowerFold');
     for(const id of ['ChildBed1','ChildBed2','ChildBed3']){
       c.toggle(id);
       check(units.get(id).length===3 && units.get(id).every(n=>bounds(n).max.x<7.12),'Bed clearance '+id);
       c.toggle(id);
     }
     for(const id of ['LIB_F74_Closet10','LIB_F74_Closet11']){
       c.toggle(id);
       check(bounds(node(2,id)).max.x<6.871,'Wardrobe mirror clearance');
       c.toggle(id);
     }
     check(bounds(node(2,'E2_048_SOCKET')).min.y>4.16,'Wardrobe outlet');
     check(bounds(node(2,'LIB_Child_Desk_Books')).max.x<8.13,'Desk books');
     const sconce=models[1].children.filter(n=>n.name.startsWith('L1_059'));
     check(sconce.length===6&&!node(1,'LIB_Ground_Flush_Storage'),'Storage sconce assembly');
     const fixture=sconce.reduce((box,n)=>box.union(bounds(n)),new VIEWER_TEST.Box3());
     check(Math.abs(fixture.max.x-6.49)<.001 && Math.abs(fixture.min.x-6.37)<.001 &&
       fixture.min.z> -8.936 && fixture.max.z< -8.814 &&
       Math.abs(fixture.min.y-1.41)<.001 && Math.abs(fixture.max.y-1.71)<.001,'Storage wall mount');
     const storageSwitch=HOUSE_CIRCUITS.controls(HOUSE_CIRCUITS.devices.get('E1_020_SWITCH'))[0];
     check(storageSwitch.loads.join(',')==='L1_059','Storage light independent of stairs');
     for(const id of ['L1_059','LIB_Child_Task_Lamp_Desk']){
       const device=HOUSE_CIRCUITS.devices.get(id);
       const control=id==='L1_059'?storageSwitch:HOUSE_CIRCUITS.controls(device)[0],state=HOUSE_LIGHTING.enabled(id);
       control.toggle();
       check(HOUSE_LIGHTING.enabled(id)!==state,'Light did not toggle '+id);
       control.toggle();
     }
     const count=prefix=>[...units.keys()].filter(k=>k.startsWith(prefix)).length;
     check(count('LIB_Sash_')===7 && count('Curtain_')===4 && stock.length>=30,'missing mechanisms');
     return {units:units.size,stored:stock.length,parts:original.size};
   });
   console.log(report);
   for(const [id,eye,target] of [
     ['ShowerFold',[5.94,1.51,-5.54],[6.05,1.32,-4.81]],
     ['ChildBed2',[7.01,3.90,-1.79],[6.49,3.51,-1.79]],
     ['LIB_Sink_Access',[9.22,.11,-5.56],[9.82,.05,-5.56]],
     ['LIB_F69_Waste',[9.17,.44,-5.41],[9.75,.45,-5.41]],
     ['LIB_F69_OvenBase',[8.88,.53,-5.52],[8.88,.22,-4.61]],
     ['Washer',[8.84,1.09,-3.28],[9.7,.44,-3.45]],
     ['Dryer',[8.84,1.49,-3.28],[9.7,1.32,-3.45]],
     ['LIB_Sash_1_2',[9.13,1.58,-5.34],[10.59,1.72,-5]],
     ['Curtain_3',[6.8,4.74,-2.24],[5.96,4.65,-.23]],
     ['LIB_F69_Bar02',[8.33,1.38,-5.65],[8.27,.767,-6.89]]
   ]){
     await p.evaluate(({eye,target})=>{
       const a=VIEWER_TEST;
       a.camera.position.set(...eye);a.camera.lookAt(...target);
       a.camera.updateMatrixWorld(true);a.markDirty();
     },{eye,target});
     const r=await p.locator('#viewport canvas').boundingBox();
     const xy=[r.x+r.width/2,r.y+r.height/2];
     if(phone)await p.touchscreen.tap(...xy);else await p.mouse.click(...xy);
     console.log(id,await p.locator('#i-title').textContent());
     const button='#i-actions .i-primary';
     assert.equal(await p.locator(button).count(),1,id);
     await click(button);
     assert(await p.evaluate(k=>HOUSE_CABINETS.open(k),id),id);
     if(id==='LIB_F69_Waste'){
       await click(button);
       await click('#i-actions button:nth-child(2)');
       assert(await p.evaluate(()=>HOUSE_CABINETS.open('LIB_Sink_Access')));
       await click(button);
       assert(!await p.evaluate(()=>HOUSE_CABINETS.open('LIB_Sink_Access')));
       await click('#i-close');
       continue;
     }
     if(id==='LIB_F69_OvenBase'){
       const drawerVisible=()=>p.evaluate(()=>VIEWER_TEST.models[1].getObjectByName('LIB_F69_OvenBase').visible);
       await click('#i-actions button:nth-child(2)');
       assert(!await drawerVisible());
       assert.match(await p.innerText('#tape-msg'),/E1_008/);
       await click('#i-actions button');
       assert(await drawerVisible());
       await p.evaluate(k=>HOUSE_CABINETS.toggle(k),id);
       continue;
     }
     await click(button);
     assert(!await p.evaluate(k=>HOUSE_CABINETS.open(k),id),id);
     await click('#i-close');
   }
   await p.emulateMedia({reducedMotion:'no-preference'});
   await p.evaluate(()=>HOUSE_CABINETS.toggle('Curtain_0'));
   await p.waitForFunction(()=>!HOUSE_CABINETS.busy);
   await p.evaluate(()=>HOUSE_CABINETS.toggle('TerraceDoor'));
   await p.waitForFunction(()=>!HOUSE_CABINETS.busy);
   assert(await p.evaluate(()=>HOUSE_CABINETS.open('TerraceDoor')&&!HOUSE_CABINETS.open('Curtain_0')
     && VIEWER_TEST.renderer.getContext().getError()===0));
   assert.deepEqual(errors,[]);
   console.log('PASS interior',process.argv[2]);
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
