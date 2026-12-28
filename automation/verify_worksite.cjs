// Verify layout, project vs observed measurements, data exchange and exterior controls.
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
   const aim=async(eye,target)=>{
     await p.evaluate(({eye,target})=>{
       const a=VIEWER_TEST;
       a.camera.position.set(...eye);a.camera.lookAt(...target);a.camera.updateMatrixWorld(true);a.markDirty();
     },{eye,target});
     const r=await p.locator('#viewport canvas').boundingBox();
     const xy=[r.x+r.width/2,r.y+r.height/2];
     if(phone)await p.touchscreen.tap(...xy);else await p.mouse.click(...xy);
     await p.waitForSelector('#inspect',{timeout:12000});
     console.log(await p.innerText('#i-title'));
   };
   const shot=async name=>p.screenshot({path:'.local-preview/work-'+process.argv[2]+'-'+name+'.png'});
   const toggle=async id=>{
     if(!phone)return p.keyboard.press({'plumbing-toggle':'g','electrical-toggle':'b','wiring-toggle':'v'}[id]);
     await click('#settings-toggle');
     await click('#'+id);
     if(await p.getAttribute('#settings-toggle','aria-expanded')==='true')await click('#dismiss');
   };
   const state=()=>p.evaluate(()=>[HOUSE_WORK.active,HOUSE_ELECTRICAL_MODE.active,HOUSE_WIRING.active]);
   assert.equal(await p.locator('#work-toggle').count(),0);
   assert.equal(await p.innerText('#plumbing-toggle'),'Сантехніка');
   assert.deepEqual(await state(),[false,false,false]);
   await toggle('plumbing-toggle');
   assert.deepEqual(await state(),[true,false,false]);
   const n=await p.evaluate(()=>{
     const a=VIEWER_TEST;
     const pins=[...a.models[1].children,...a.models[2].children].filter(m=>m.userData.install && m.visible);
     const path=a.models[1].getObjectByName('LIB_Yard_Walk');
     return [pins.length,pins.find(m=>m.userData.install.t.zone)?.userData.install.w.room,path.userData.viewer_exterior_navigation];
   });
   const blocked=await p.evaluate(()=>{
     const check=HOUSE_WALK.positionAllowed;
     const bad=[];
     const a=VIEWER_TEST,root=a.models[1];
     const box=k=>new a.Box3().setFromObject(root.getObjectByName('LIB_Yard_'+k),true);
     const paved=box('Walk'),grass=box('Lawn');
     if(Math.abs(paved.max.x-15.3)>.001 || Math.abs(paved.min.x-5.3)>.001||
        Math.abs(paved.max.z-3.8)>.001 || Math.abs(grass.min.z+16.2)>.001||
        Math.abs(paved.min.z+6.1)>.001||paved.min.z!==grass.max.z||
        Math.abs((paved.max.x-paved.min.x)*(paved.max.z-grass.min.z)-200)>.001||
        paved.max.x!==grass.max.x||paved.min.x!==grass.min.x)bad.push('plot');
     if(root.children.some(o=>/^LIB_Yard_(Entry|Seat|Side|Border|Back|Terrace)$/.test(o.name)))bad.push('decor');
     const car=box('Elantra'),side=box('Right');
     if(Math.abs(car.max.z-car.min.z-4.505)>.001 || Math.abs(car.max.y-car.min.y-1.48)>.001 ||
       side.min.x-car.max.x<1 || car.min.x-10.937<1 || car.min.z< -6.10)bad.push('parking');
     if(check(13.1,-3,-.48)!==null || check(15.13,-6,-.48)!==null)bad.push('solid obstacles');
     for(let i=-20;i<=168;i++){
       const z=1-i*.1;
       if(check(11.55,z,-.48)===null || check(14.62,z,-.48)===null)bad.push(z);
     }
     const gate='LIB_Yard_Gate',wicket='LIB_Yard_Wicket',c=HOUSE_CABINETS;
     if(check(13.1,3.44,-.48)!==null || check(6.92,3.65,-.48)!==null)bad.push('closed');
     c.toggle(gate);
     c.toggle(wicket);
     if(box('Gate').max.x>box('Pier2').max.x || box('Gate').min.x<box('Pier1').max.x ||
       box('Gate').intersectsBox(box('Wicket')) || check(6.92,3.65,-.48)===null ||
       check(13.1,3.44,-.48)===null)bad.push('opened');
     c.toggle(wicket);
     c.toggle(gate);
     for(let i=0;i<30;i++){
       if(check(12.48-.1*i,-12.93,-.48)===null)bad.push(i);
     }
     return bad;
   });
   assert.deepEqual(blocked,[]);
   assert.deepEqual(n,[10,'Кухня','surface']);
   await aim([8.56,1.56,-5.72],[10.30,1.41,-4.275]);
   assert.match(await p.innerText('#i-title'),/Котел/);
   await shot('boiler');
   assert(await p.evaluate(()=>!VIEWER_TEST.models[1].getObjectByName('Utility_P1_BOILER_CONNECTION_ZONE').material.depthTest));
   assert(await p.evaluate(()=>{
     const w=HOUSE_WORK,root=VIEWER_TEST.models[1];
     return !w.overlay(root.getObjectByName('Utility_P1_WASHER_WATER_DRAIN'),VIEWER_TEST.camera);
   }));
   await toggle('plumbing-toggle');
   assert(!await p.isVisible('#inspect'));
   assert.deepEqual(await state(),[false,false,false]);
   await toggle('electrical-toggle');
   await toggle('wiring-toggle');
   await toggle('plumbing-toggle');
   assert.deepEqual(await state(),[true,true,true]);
   await toggle('plumbing-toggle');
   assert.deepEqual(await state(),[false,true,true]);
   await toggle('wiring-toggle');
   assert.deepEqual(await state(),[false,true,false]);
   await aim([6.8,.55,-2.25],[8.335,.3,-2.25]);
   assert.match(await p.innerText('#work-info'),/горизонталь/);
   await shot('point');
   if(phone)assert(await p.evaluate(()=>document.getElementById('inspect').getBoundingClientRect().bottom<innerHeight/2));
   await click('#i-survey');
   await p.fill('#survey-form input[name=height]','305');
   await p.fill('#survey-form input[name=left]','500');
   await click('#survey-form button[type=submit]');
   assert.match(await p.innerText('#survey-result'),/305.*\+5/);
   const data=await p.evaluate(()=>HOUSE_WORK.pack());
   assert.equal(data.records.length,1);
   await click('#survey-files summary');
   const [download]=await Promise.all([p.waitForEvent('download'),click('#survey-out')]);
   assert.equal(download.suggestedFilename(),'house-survey.json');
   assert.deepEqual(JSON.parse(require('node:fs').readFileSync(await download.path(),'utf8')),data);
   await p.setInputFiles('#survey-file',await download.path());
   await p.waitForFunction(()=>document.querySelector('#survey-status').textContent.includes('Додано 0'));
   await click('#i-close');
   await aim([9.74,4.68,-5.965],[9.78,4.52,-7.11]);
   assert.match(await p.innerText('#i-title'),/Виступ під полицею/);
   assert.match(await p.innerText('#tape-msg'),/Довжина 1179 · висота 2640/);
   assert.match(await p.innerText('#tape-msg'),/контроль \+1000/);
   assert(await p.isVisible('#i-survey'));
   await shot('wall');
   await click('#i-close');
   await toggle('electrical-toggle');
   assert.deepEqual(await state(),[false,false,false]);
   await aim([8.33,1.38,-5.65],[8.27,.767,-6.89]);
   await shot('furniture');
   assert.equal(await p.locator('#survey-inputs input').count(),3);
   assert.match(await p.innerText('#tape-msg'),/до площин стін моделі/);
   await toggle('plumbing-toggle');
   assert.deepEqual(await state(),[true,false,false]);
   assert(await p.isVisible('#i-survey'));
   await toggle('plumbing-toggle');
   await click('#i-close');
   assert.deepEqual(await state(),[false,false,false]);
   const result=await p.evaluate(()=>{
     const w=HOUSE_WORK,data=w.pack();
     localStorage.removeItem(w.prefix+data.records[0].id);
     const count=w.merge(data);
     let bad=false;
     try{w.merge({...data,records:[{id:'x',values:{height:-30}}]})}catch{bad=true}
     HOUSE_LIGHTING.setNight(true);
     const night=[...HOUSE_YARD.lights.value];
     HOUSE_LIGHTING.setLights(['L1_104'],false);
     return [count,bad,night,[...HOUSE_YARD.lights.value],w.pack()];
   });
   assert.deepEqual(result,[1,true,[1,1,1,1],[1,0,1,1],data]);
   await p.reload();await p.waitForFunction(()=>window.VIEWER_READY);
   assert.deepEqual(await p.evaluate(()=>HOUSE_WORK.pack()),data);
   assert.deepEqual(errors,[]);
   console.log('PASS worksite',process.argv[2]);
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
