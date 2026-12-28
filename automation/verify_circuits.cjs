// Run against build_site.py output with Playwright, or pass 'offline' for the embedded viewer.
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');
const mobile = process.argv[2] === 'phone';
const target = process.argv[3] || '.site-dist';
const root = path.resolve(target);
(async()=>{
  const browser = await chromium.launch({channel:process.env.BROWSER_CHANNEL||'msedge',headless:true,
    args:['--enable-webgl','--ignore-gpu-blocklist','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try {
    const page = await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1366,height:810},
      isMobile:mobile,hasTouch:mobile});
    const errors=[];
    page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});
    page.setDefaultTimeout(120000);
    const click=s=>mobile?page.tap(s):page.click(s);
    const shot=name=>page.screenshot({path:'.local-preview/object-'+process.argv[2]+'-'+name+'.png'});
    if (target==='offline') {
      await page.goto(pathToFileURL(path.resolve('House_Browser_Viewer/House_Viewer.html')).href);
    } else {
      await page.route('https://viewer.test/**',route=>{
        const name=new URL(route.request().url()).pathname;
        const file=path.resolve(root,'.'+(name==='/'?'/index.html':name));
        return file.startsWith(root+path.sep)?route.fulfill({path:file}):route.abort();
      });
      await page.goto('https://viewer.test/');
    }
    await page.waitForFunction(()=>window.VIEWER_READY || window.VIEWER_ERROR || !window.HOUSE_INSPECT);
    assert(await page.evaluate(()=>!!window.HOUSE_INSPECT && window.VIEWER_READY));
    page.setDefaultTimeout(20000);
    const wait=ms=>page.waitForTimeout(ms);
    const title=()=>page.innerText('#i-title');
    const tap=async(x=.5,y=.5)=>{
      const b=await page.locator('#viewport canvas').boundingBox();
      const pos=[b.x+x*b.width,b.y+y*b.height];
      if(mobile)await page.touchscreen.tap(...pos);else await page.mouse.click(...pos);
    };
    async function aim(eye,target) {
      await page.evaluate(({eye,target})=>{
        const a=VIEWER_TEST;
        a.controls.maxPolarAngle=Math.PI;
        a.controls.minDistance=.2;
        a.controls.target.set(...target);
        a.camera.position.set(...eye);
        a.controls.update();
        a.camera.updateMatrixWorld(true);
        a.markDirty();
      },{eye,target});
      await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done(true)))));
      await tap();
      console.log(await page.locator('#i-title').textContent());
    }
    const center=name=>page.evaluate(name=>{
      const a=VIEWER_TEST;
      return new a.Box3().setFromObject(a.models[1].getObjectByName(name),true).getCenter(new a.Vector3()).toArray();
    },name);
    const close=()=>click('#i-close');
    const run=async(selector='#i-actions .i-primary')=>{
      assert.equal(await page.locator('#i-actions .i-primary').count(),1,await title());
      await page.evaluate(()=>{
        window.poseDone=false;
        window.addEventListener('housepose',()=>requestAnimationFrame(()=>requestAnimationFrame(()=>{
          window.poseDone=true;
        })),{once:true});
      });
      await click(selector);
      await page.waitForFunction(()=>window.poseDone);
    };
    await wait(600);
    await shot('start');
    const routes=await page.evaluate(()=>{
      const errors=[], points=[...HOUSE_CIRCUITS.devices.values()].filter(p=>p.xyz && p.kind!=='PANEL');
      const stairs=['L1_097','L2_096','E1_094_SWITCH','E2_050_SWITCH'];
      for(const p of points)for(let k=0;k<(p.keys?.length || 1);k++){
        const line=HOUSE_WIRING.route(p,k);
        if(!line.flat().every(Number.isFinite) || line.some((v,i)=>i &&
          v.filter((x,j)=>Math.abs(x-line[i-1][j])>.00001).length!==1))errors.push(p.id);
        const paired=stairs.includes(p.id) && k===0;
        const panel=paired?1:p.floor;
        const end=line.at(-1), expected=HOUSE_CIRCUITS.devices.get(panel===1?'E1_106_PANEL':'E2_146_PANEL').xyz;
        if(end.some((x,j)=>Math.abs(x-expected[j]-(j===1?(panel-1)*3.2:0))>.001))errors.push(p.id);
        if(p.id==='E1_021_SOCKET'){
          for(let i=1;i<line.length;i++){
            const [x,y,z]=line[i-1], [X,Y,Z]=line[i];
            if(Math.min(x,X)<6.62 && Math.max(x,X)>6.49 && Math.min(y,Y)<2.1 &&
               Math.min(z,Z)<-7.98 && Math.max(z,Z)>-8.68)errors.push('storage doorway');
          }
        }
        if(p.keys){
          const control=HOUSE_CIRCUITS.controls(p)[k];
          const others=points.filter(q=>q!==p && q.keys?.some(group=>group.includes(p.keys[k][0])));
          for(const q of others){
            const index=HOUSE_CIRCUITS.linkedKey(q,control);
            if(!control.related.includes(q.id) || q.keys[index]?.join()!==p.keys[k].join())errors.push('link '+p.id);
          }
          if(p.keys.length===2 && HOUSE_CIRCUITS.keyIndex(p,{x:line[0][0],z:line[0][2]})!==k)
            errors.push('rocker '+p.id);
        }
        if(paired){
          const ids=HOUSE_CIRCUITS.controls(p)[k].related;
          if(ids.length!==3 || !stairs.every(id=>id===p.id || ids.includes(id)))errors.push('group '+p.id);
          // No segment may enter the open flight, including long spans with both ends outside.
          for(let i=1;i<line.length;i++){
            const [x,,z]=line[i-1], [X,,Z]=line[i];
            if(Math.min(z,Z)<-7.41 && Math.max(z,Z)>-11.83 &&
               Math.min(x,X)<6.49 && Math.max(x,X)>5.53)errors.push('through stairs '+p.id);
          }
        }
      }
      return [points.length,errors,VIEWER_TEST.models[1].children.some(n=>n.name.startsWith('E1_019'))];
    });
    console.log('Routes',routes);
    assert(routes[0]>70 && !routes[1].length && !routes[2]);
    const basket=await page.evaluate(()=>{
      const a=VIEWER_TEST;
      const box=new a.Box3().setFromObject(a.models[1].getObjectByName('LIB_Understair_Basket'),true);
      return [...box.min.toArray(),...box.max.toArray()];
    });
    assert(basket.every((v,i)=>Math.abs(v-[5.56,.001,-10.37,5.84,.251,-10.03][i])<.002));
    async function wiring(){
      if(mobile)await click('#settings-toggle');
      await click('#wiring-toggle');
      await wait(350);
    }
    await wiring();
    await shot('routes');
    const palette=await page.locator('#wire-key button:not(#wire-off)').evaluateAll(nodes=>
      nodes.map(n=>getComputedStyle(n,'::before').backgroundColor));
    assert.equal(new Set(palette).size,3);
    await click('#wire-key button:first-of-type');
    await wait(400);
    assert.equal(await page.evaluate(()=>VIEWER_TEST.scene.children.filter(n=>n.name==='Route').length),1);
    await shot('sockets');
    await wiring();
    assert.equal(await page.locator('#leaf-toggle,#dining-toggle,#wire-pick,#boiler-toggle,#dims').count(),0);
    await page.evaluate(()=>VIEWER_TEST.setCut(false));
    await page.evaluate(()=>{
      const {Box3,models}=VIEWER_TEST;
      const bounds=(floor,name)=>{
        // Three.js strips periods from imported names.
        const node=models[floor].getObjectByName(name) || models[floor].getObjectByName(name.replaceAll('.',''));
        if(!node)throw Error('Missing '+name);
        return new Box3().setFromObject(node,true);
      };
      const at=(a,b)=>{if(Math.abs(a-b)>.0002)throw Error('Elevation '+a+' vs '+b)};
      for(const n of ['LIB_Laundry_Washer_Feet_PREPARED','LIB_Laundry_CableSide','R9_Tower_Side_3.288',
          'R11_Side_Pantry_Side_8.499','R11_Side_Pantry_Side_9.121'])at(bounds(1,n).min.y,0);
      const kit=bounds(1,'R7_Laundry_Stacking_Kit');
      at(bounds(1,'LIB_Laundry_Washer_Top_PREPARED').max.y,kit.min.y);
      at(bounds(1,'LIB_Laundry_Dryer_Back_PREPARED').min.y,kit.max.y);
      const top=models[2].position.y;
      const bath=bounds(2,'LIB_Upper_Bath_Tub');
      at(bath.min.y,top);
      at(bath.min.z,-7.37);at(bath.max.z,-5.5);
      at(bath.max.x,bounds(2,'LIB_F74_Glaze').min.x);
      const infill=bounds(2,'R_L2_STAIR_INFILL');
      at(infill.min.y,top-.3);at(infill.max.y,top);at(infill.min.z,-7.41018);
    });
    await aim([6.74,.91,-4.162],[7.816,.9,-4.162]);
    const pressed=async id=>(await page.getAttribute('#'+id,'aria-pressed'))==='true';
    assert(await pressed('i-measure') && await pressed('i-route'));
    assert(!await pressed('wiring-toggle'));
    await shot('switch');
    assert.match(await page.innerText('#i-actions button:first-child'),/Ліва · Вітальня/);
    assert.match(await page.innerText('#i-actions button:last-child'),/Права · Кухня/);
    assert.equal(await page.locator('#i-actions button').count(),2);
    assert(await page.evaluate(()=>HOUSE_LIGHTING.enabled('L1_054')));
    await click('#i-actions button:first-child');
    assert(!await page.evaluate(()=>HOUSE_LIGHTING.enabled('L1_054')));
    assert(await page.evaluate(()=>HOUSE_LIGHTING.enabled('L1_052')));
    await shot('dimensions');
    const label=await page.locator('#tape-line text').filter({hasText:'900'}).boundingBox();
    const card=await page.locator('#inspect').boundingBox();
    assert(label && (label.y+label.height<card.y || label.x+label.width<card.x));
    assert.match(await page.innerText('#tape-msg'),/900 від підлоги/);
    await click('#i-base');
    assert.match(await page.innerText('#tape-msg'),/1040 від бетону/);
    await click('#i-base');
    await click('#i-measure');
    assert(!await pressed('i-measure') && await pressed('i-route'));
    await click('#i-route');
    assert(!await pressed('i-route'));
    await close();
    await aim([7.5,.92,-10.64],[6.65,.9,-10.64]);
    assert(await pressed('i-measure') && await pressed('i-route'));
    await shot('tv-switch');
    assert.match(await page.innerText('#i-actions button:first-child'),/Ліва · Кухня/);
    assert.equal(await page.getAttribute('#i-actions button:last-child','aria-pressed'),'false');
    await click('#i-actions button:first-child');
    assert(!await page.evaluate(()=>HOUSE_LIGHTING.enabled('L1_052')));
    await close();
    // Try a real pick and reversal on both touch and desktop, then cycle every
    // movable module without rendering ~30 animations in the smoke test.
    await aim([8.14,.72,-4.82],[9.75,.72,-4.82]);
    assert.equal(await title(),'Кутова сушка');
    const home=await center('LIB_F69_Drainer');
    const rotor=()=>page.evaluate(()=>VIEWER_TEST.models[1].getObjectByName('LIB_F69_Carousel').matrix.toArray());
    const start=await rotor();
    assert.equal(await page.locator('#i-actions button').count(),1);
    await run();
    const openFront=await center('LIB_F69_Drainer');
    assert(openFront[2]>home[2]+.35 && openFront[0]>9.35);
    assert.notDeepEqual(await rotor(),start);
    await run('#i-actions button:has-text("Повернути на 90°")');
    assert.notDeepEqual(await rotor(),start);
    assert.notDeepEqual(await center('LIB_F69_Drainer'),openFront);
    await shot('corner-carousel');
    await run();
    await page.waitForFunction(()=>!HOUSE_CABINETS.busy);
    assert.deepEqual(await rotor(),start);
    assert.deepEqual(await center('LIB_F69_Drainer'),home);
    await close();
    await page.emulateMedia({reducedMotion:'reduce'});
    const checked=await page.evaluate(()=>{
      const root=VIEWER_TEST.models[1], checks=new Set();
      const box=n=>new VIEWER_TEST.Box3().setFromObject(n,true);
      for(const n of root.children){
        if(!n.userData.cabinet_motion || n.userData.door_leaf || n.userData.revision===70 ||
           !/^(LIB_F69_|R15_Hood_)/.test(n.name))continue;
        const id=n.userData.cabinet_group || n.name;
        const before=box(n), ctrl=HOUSE_CABINETS;
        ctrl.toggle(id);
        const after=box(n);
        if(!ctrl.open(id) || before.equals(after) || after.min.x<6 || after.max.x>10.41 ||
          after.min.y<0 || after.max.y>2.9 || after.max.z>-3.91 || after.min.z< -11.83)
          throw Error('Invalid open pose '+n.name);
        ctrl.toggle(id);
        if(!box(n).equals(before) || ctrl.open(id))throw Error('Invalid return '+n.name);
        checks.add(id);
      }
      const ctrl=HOUSE_CABINETS;
      // Test the exposed return only. The perpendicular filler extends to
      // the hob and would make an overall bounding box misleading here.
      const corner=root.getObjectByName('LIB_Kitchen_Peninsula_BlindCorner');
      const edge=box(root.getObjectByName('LIB_F69_Bar12')).max.z;
      const point=new VIEWER_TEST.Vector3();
      let front=-Infinity;
      corner.traverse(n=>{
        if(!n.isMesh)return;
        const pos=n.geometry.attributes.position;
        for(let i=0;i<pos.count;i++){
          point.fromBufferAttribute(pos,i).applyMatrix4(n.matrixWorld);
          if(point.x<9.745)front=Math.max(front,point.z);
        }
      });
      if(Math.abs(edge-front)>.0005)throw Error('Peninsula alignment');
      ctrl.toggle('LIB_F69_Bar10');
      ctrl.toggle('LIB_F69_Pan0');
      if(ctrl.open('LIB_F69_Bar10'))throw Error('Corner collision');
      ctrl.toggle('LIB_F69_Pan0');
      for(const [first,second] of [['Drainer','Oven'],['Waste','Oven'],['Drainer','OvenBase']]){
        ctrl.toggle('LIB_F69_'+first);
        ctrl.toggle('LIB_F69_'+second);
        if(ctrl.open('LIB_F69_'+first))throw Error('Conflict '+first+' / '+second);
        ctrl.toggle('LIB_F69_'+second);
      }
      const waste='LIB_F69_Waste';
      {
        const id='LIB_F69_Drainer';
        ctrl.toggle(waste);
        ctrl.toggle(id);
        if(ctrl.open(waste)||!ctrl.open(id))throw Error('Sink door did not close');
        ctrl.toggle(waste);
        if(!ctrl.open(waste)||ctrl.open(id))throw Error('Corner did not retract');
        ctrl.toggle(waste);
      }
      const ground=new Map();
      for(const n of root.children){
        if(!n.userData.cabinet_motion || /^(LIB_F69_|R15_Hood_)/.test(n.name))continue;
        const id=n.userData.cabinet_group || n.name;
        if(!ground.has(id))ground.set(id,[]);
        ground.get(id).push(n);
      }
      for(const [id,group] of ground){
        const home=group.map(box);
        const door=!!group[0].userData.door_leaf;
        assertPose(ctrl.open(id)===door,'Initial pose');
        ctrl.toggle(id);
        if(id.startsWith('LIB_Ground_Round_Vanity_Drawer_'))
          assertPose(box(group[0]).min.x > home[0].min.x+.11,'Vanity must extend into the room');
        assertPose(ctrl.open(id)!==door && group.every((n,i)=>!box(n).equals(home[i])),'Moving group');
        ctrl.toggle(id);
        if(group[0].userData.door)ctrl.toggle(group[0].userData.door);
        assertPose(ctrl.open(id)===door && group.every((n,i)=>box(n).equals(home[i])),'Restored pose');
        function assertPose(ok,what){if(!ok)throw Error(what+' '+id);}
      }
      // Check the original assemblies and the additional viewer mechanisms separately.
      for(const id of ['Washer','Dryer','Curtain_0','LIB_Storage_Basket','ShowerFold','LIB_Sink_Access',
                       'LIB_Yard_Gate','LIB_Yard_Wicket'])
        if(!ground.delete(id))throw Error('Missing '+id);
      const sashes=[...ground.keys()].filter(k=>k.startsWith('LIB_Sash_'));
      if(sashes.length!==4 || ground.size-sashes.length!==25)throw Error('Ground mechanisms: '+ground.size);
      return checks.size;
    });
    assert.equal(checked,28);
    const upper=await page.evaluate(()=>{
      const {models,Box3}=VIEWER_TEST, ctrl=HOUSE_CABINETS;
      const ids=new Set(), doors=new Set();
      const bounds=node=>new Box3().setFromObject(node,true);
      const find=id=>models[2].getObjectByName(id);
      const center=id=>bounds(find(id)).getCenter(new VIEWER_TEST.Vector3());
      const panel=center('LIB_F74_Screen'), tv=center('LIB_Bedroom_TV');
      if(Math.hypot(panel.y-tv.y,panel.z-tv.z)>.001)throw Error('Misaligned TV panel');
      for(const [id,y] of [['NightA',8.78],['NightB',11.32],['ChildNight',.425]]){
        if(Math.abs(center('LIB_F74_'+id).z+y)>.001)throw Error('Misaligned nightstand '+id);
      }
      const face=id=>{
        let largest=0,material;
        find(id).traverse(n=>{
          if(!n.isMesh)return;
          const size=bounds(n).getSize(new VIEWER_TEST.Vector3());
          if(size.x*size.y>largest){largest=size.x*size.y;material=n.material;}
        });
        return material;
      };
      if(face('LIB_F74_Junior0')!==face('LIB_F74_Junior1'))throw Error('Different child wardrobe finishes');
      for(const id of ['LIB_Office_Task_Lamp_1','LIB_Office_Task_Lamp_2','LIB_Child_Task_Lamp','LIB_Child_Task_Lamp_Desk']){
        const lamp=find(id), mat=lamp.material;
        if(!mat.userData.taskOn || !bounds(lamp).containsPoint(mat.userData.deskHead) ||
           mat.userData.fixtureId!==id)throw Error('Check task lamp '+id);
      }
      for(const n of models[2].children){
        if(!n.userData.cabinet_motion)continue;
        const id=n.userData.cabinet_group || n.name;
        if(ids.has(id))continue;
        ids.add(id);
        const door=!!n.userData.door_leaf;
        if(door)doors.add(id);
        const members=models[2].children.filter(p=>(p.userData.cabinet_group||p.name)===id);
        const initial=members.map(bounds);
        if(ctrl.open(id)!==door)throw Error('Unexpected upper state '+id);
        ctrl.toggle(id);
        if(ctrl.open(id)===door || members.some((p,i)=>bounds(p).equals(initial[i])))
          throw Error('Stationary upper component '+id);
        if(id.startsWith('Balcony')){
          const pane=bounds(n).getSize(new VIEWER_TEST.Vector3());
          if(Math.min(pane.x,pane.z)>.05)throw Error('Misaligned balcony '+id);
        }
        ctrl.toggle(id);
        if(n.userData.door)ctrl.toggle(n.userData.door);
        if(ctrl.open(id)!==door || members.some((p,i)=>!bounds(p).equals(initial[i])))
          throw Error('Upper assembly failed to return '+id);
      }
      for(const [first,next] of [['Suite0','Suite1'],['Suite2','Suite3'],['Junior0','Junior1'],['West0','Closet00']]){
        const a='LIB_F74_'+first,b='LIB_F74_'+next;
        ctrl.toggle(a);ctrl.toggle(b);
        if(ctrl.open(a) || !ctrl.open(b))throw Error('Conflicting fronts '+a+' '+b);
        ctrl.toggle(b);
      }
      return [ids.size,doors.size];
    });
    assert.deepEqual(upper,[38+3+3+3,7]); // sashes, curtain tracks and the three bed drawers
    await page.emulateMedia({reducedMotion:'no-preference'});
    await aim([7.35,1.42,-5.47],[6.83,1.25,-5.018]);
    assert.equal(await title(),'Двері душової');
    await run();
    assert(!await page.evaluate(()=>HOUSE_CABINETS.open('LIB_Door_L1_WC_DOOR_Leaf')));
    await run();
    assert(await page.evaluate(()=>HOUSE_CABINETS.open('LIB_Door_L1_WC_DOOR_Leaf')));
    await close();
    await aim([9.7,1.6,-5.96],[9.808,1.62,-4.62]);
    await shot('boiler');
    assert.equal(await title(),'Шафа котла');
    assert(await pressed('i-measure') && await page.isHidden('#i-route'));
    const hinge=()=>page.evaluate(()=>{
      const parts=[];
      VIEWER_TEST.models[1].traverse(n=>{if(n.userData.boiler_hinge)parts.push(n.quaternion.toArray())});
      return parts;
    });
    const closed=await hinge();
    await run();
    assert.notDeepEqual(await hinge(),closed);
    await shot('open');
    assert(await page.evaluate(()=>HOUSE_BOILER.open));
    await run();
    assert.deepEqual(await hinge(),closed);
    await close();
    for (const [part,layout] of [['Leaf','folded'],['Console','guests']]) {
      const pt=await center('LIB_Dining_'+part+'_Top');
      console.log(part,pt);
      await aim([pt[0]-.13,pt[1]+1.28,pt[2]-.25],pt);
      assert.match(await page.innerText('#tape-msg'),/габарити/);
      await shot(part);
      await run();
      assert.equal(await page.evaluate(()=>HOUSE_TABLES.state),layout);
      if(layout==='guests')await page.evaluate(()=>{
        const root=VIEWER_TEST.models[1];
        const chairs=root.children.filter(n=>n.name.startsWith('LIB_Dining_Chair_')&&n.visible);
        if(chairs.length!==4)throw Error('Check guest seats');
        const leaf=new VIEWER_TEST.Box3().setFromObject(root.getObjectByName('LIB_Dining_Console_WingL'),true);
        if(leaf.min.z< -9.43 || Math.abs(leaf.min.x-8.32)>.001 || Math.abs(leaf.max.x-9.12)>.001)throw Error('Check console rotation');
      });
      assert.notDeepEqual(await center('LIB_Dining_'+part+'_Top'),pt);
      await close();
    }
    if(mobile)await click('#settings-toggle');
    await click('#electrical-toggle');
    if(mobile)await click('#dismiss');
    await aim([6.8,.55,-2.25],[8.335,.3,-2.25]);
    assert(await pressed('i-route') && await pressed('i-measure'));
    await wait(500);
    await shot('route');
    assert.match(await page.innerText('#wire-note'),/Підлога ±0,000/);
    assert.match(await page.innerText('#wire-note'),/Загальні розетки/);
    assert(await page.evaluate(()=>VIEWER_TEST.scene.children.some(n=>n.name==='Route')));
    await click('#i-survey');
    await page.fill('#survey-form input[name=height]','305');
    await click('#survey-form button[type=submit]');
    await close();
    assert(!await page.evaluate(()=>HOUSE_WIRING.active));
    await tap();
    assert.match(await page.innerText('#survey-result'),/305.*\+5/);
    await click('#i-survey');
    await click('#survey-clear');
    assert(await page.evaluate(()=>HOUSE_WIRING.active));
    await close();
    await wiring();
    await click('#wire-key button:first-of-type');
    await tap();
    await click('#i-route');
    assert(!await pressed('i-route') && await pressed('wiring-toggle'));
    await close();
    assert(await page.evaluate(()=>HOUSE_WIRING.active));
    assert.equal(await page.getAttribute('#wire-key button:first-of-type','aria-pressed'),'true');
    await wiring();
    await aim([8.3,1.4,-5.2],[9.18,2.83,-5.5]);
    assert(await pressed('i-route') && await pressed('i-measure'));
    console.log(await page.innerText('#tape-msg'));
    assert.match(await page.innerText('#tape-msg'),/L1_052/);
    await shot('lamp');
    await close();
    await click('#measure-toggle');
    await tap(.46,.47);await tap(.58,.51);
    assert.match(await page.innerText('#tape-msg'),/мм/);
    await close();
    await page.evaluate(()=>VIEWER_TEST.showFloor(2));
    const toggleFurniture=()=>page.evaluate(()=>document.querySelector('#electrical-toggle').click());
    assert(await pressed('electrical-toggle'));
    await toggleFurniture();
    await aim([10.95,4.54,-9.11],[10.95,4.44,-8.05]);
    assert.match(await title(),/Розсувні дверцята/);
    await run();
    assert(await page.evaluate(()=>HOUSE_CABINETS.open('LIB_F74_Suite0')));
    await run();
    await close();
    await toggleFurniture();
    await aim([10.62,4.03,-11.32],[11.39,3.88,-11.32]);
    assert.match(await page.innerText('#tape-msg'),/над тумбою 200/);
    await close();
    await aim([7.7,4.45,-5.4],[7.0355,4.1,-6.04]);
    assert.equal(await title(),'Гардеробна');
    {
      const shelf=await page.evaluate(()=>HOUSE_LIGHTING.enabled('L2_114'));
      await click('#i-actions button');
      assert.equal(await page.evaluate(()=>HOUSE_LIGHTING.enabled('L2_114')),shelf);
      await close();
    }
    await aim([7.85,4.4,-10],[7.85,4.1,-8.525]);
    assert.equal(await page.locator('#i-actions button').count(),1);
    await click('#i-base');
    assert.match(await page.innerText('#tape-msg'),/985 від бетону/);
    await click('#i-base');
    const led=await page.evaluate(()=>HOUSE_LIGHTING.enabled('Bedroom_LED'));
    await click('#i-actions button');
    assert.equal(await page.evaluate(()=>HOUSE_LIGHTING.enabled('Bedroom_LED')),led);
    await shot('bedroom');
    await close();
    await aim([10.1,4.7,-11.32],[11.395,4.5,-11.32]);
    await shot('sconce');
    assert.equal(await title(),'Ліве бра');
    await close();
    await click('#walk-toggle');
    await page.waitForFunction(()=>window.HOUSE_WALK.active);
    const angles=()=>page.evaluate(()=>VIEWER_TEST.camera.rotation.toArray().slice(0,2));
    if(!mobile){
      assert(await page.evaluate(()=>HOUSE_WALK.looking));
      await page.mouse.move(620,390);
      await page.keyboard.press('Escape');
      if(await page.evaluate(()=>!!document.pointerLockElement))await page.evaluate(()=>document.exitPointerLock());
      await page.waitForFunction(()=>!HOUSE_WALK.looking);
      const before=await angles();
      await page.mouse.move(885,145,{steps:3});
      assert.deepEqual(await angles(),before);
      await click('#settings-toggle');await click('#dismiss');
      await shot('cursor');
      await tap();
      assert(await page.isVisible('#inspect'));
      const selected=await title();
      await page.mouse.move(560,180);
      assert.deepEqual(await angles(),before);
      await click('#resume-look');
      await page.mouse.move(670,340,{steps:3});
      assert.notDeepEqual(await angles(),before);
      assert.equal(await title(),selected);
      assert(await page.isVisible('#inspect'));
      await page.keyboard.press('f');
      await page.waitForFunction(()=>!HOUSE_WALK.looking);
      await close();
      await page.keyboard.press('f');
      const key=code=>page.keyboard.press(code);
      const look=async(eye,target)=>{
        await page.evaluate(({eye,target})=>{
          const a=VIEWER_TEST;
          a.camera.position.set(...eye);
          a.camera.lookAt(...target);
          a.camera.updateMatrixWorld(true);
          a.markDirty();
        },{eye,target});
        await wait(400);
      };
      await key('h');
      assert(await page.isVisible('#key-guide'));
      await shot('keys');
      await key('h');
      if(await pressed('electrical-toggle'))await key('b');
      await look([6.06,3.22,-9.56],[6,3.03,-7.41]);
      await shot('stair-fix');
      await key('b');
      assert(await pressed('electrical-toggle'));
      assert(await page.evaluate(()=>VIEWER_TEST.models[2].getObjectByName('R_L2_STAIR_INFILL').visible));
      await shot('stair-empty');
      await key('b');
      await key('v');
      assert(await pressed('wiring-toggle'));
      await key('v');
      await key('n');
      assert(await pressed('night-toggle'));
      await key('n');
      const lights=()=>page.evaluate(()=>['L1_097','L2_096','L2_069'].map(id=>HOUSE_LIGHTING.enabled(id)));
      const [stairsOn,upperOn,hallOn]=await lights();
      assert.equal(stairsOn,upperOn);
      await look([6.18,2.31,-11.48],[5.505,2.67,-10.7]);
      await key('r');
      assert.equal(await title(),'Нижнє бра сходів');
      assert.match(await page.innerText('#wire-note'),/Щиток 1/);
      await key('z');
      await look([6.34,2.23,-11.57],[5.5,3.23,-9.95]);
      await shot('stair-pair');
      await key('x');
      await look([6.55,1.42,-11.01],[6.542,.9,-11.819]);
      await key('Space');
      assert.deepEqual(await lights(),[!stairsOn,!stairsOn,hallOn]);
      await key('x');
      await look([6.73,4.49,-7.91],[6.7475,4.1,-7.167]);
      await key('Space');
      assert.deepEqual(await lights(),[stairsOn,stairsOn,hallOn]);
      assert.match(await page.innerText('#wire-note'),/Щиток 1/);
      await key('2');
      assert.deepEqual(await lights(),[stairsOn,stairsOn,!hallOn]);
      assert.match(await page.innerText('#wire-note'),/Щиток 2/);
      await key('2');
      await key('x');
      await look([6.74,.91,-4.162],[7.816,.9,-4.162]);
      await page.waitForSelector('#aim-tip');
      await shot('aim');
      await key('r');
      await shot('keyboard-switch');
      assert.equal(await title(),'Вхід на кухню');
      assert(await pressed('i-measure') && await pressed('i-route'));
      await key('t');await key('z');
      assert(!await pressed('i-measure') && !await pressed('i-route'));
      await key('r');await key('c');
      assert.match(await page.innerText('#tape-msg'),/1040 від бетону/);
      await key('c');
      const kitchen=()=>page.evaluate(()=>HOUSE_LIGHTING.enabled('L1_052'));
      const wasOn=await kitchen();
      await key('1');assert.equal(await kitchen(),wasOn);
      await key('2');assert.notEqual(await kitchen(),wasOn);
      await key('x');
      assert(!await page.isVisible('#inspect'));
      await look([9.7,1.6,-5.96],[9.808,1.62,-4.62]);
      await key('Space');
      assert(await page.evaluate(()=>HOUSE_BOILER.open && HOUSE_WALK.looking));
      await wait(820);
      await key('x');
      await key('m');
      assert(await page.evaluate(()=>HOUSE_WALK.looking));
      await key('Space');
      await look([6.74,.91,-4.162],[7.816,.9,-4.162]);
      await key('Space');
      assert.match(await page.innerText('#tape-msg'),/мм/);
      await key('m');
      const table=await center('LIB_Dining_Console_Top');
      const layout=await page.evaluate(()=>HOUSE_TABLES.state);
      await look([table[0]-.13,table[1]+1.28,table[2]-.25],table);
      await key('Space');
      assert.notEqual(await page.evaluate(()=>HOUSE_TABLES.state),layout);
      await key('p');
      await page.waitForFunction(()=>!HOUSE_WALK.active);
    }else{
      await wiring();
      assert.equal(await page.evaluate(()=>HOUSE_WALK.floor),2);
      await page.setViewportSize({width:844,height:390});
      await wait(600);await tap(.42,.44);
      await shot('wide');
      assert(await page.isVisible('#inspect'));
      assert(!await page.evaluate(()=>HOUSE_WALK.looking));
      assert(await page.isVisible('#joystick'));
    }
    assert.deepEqual(errors,[]);
    console.log('PASS object selection',process.argv[2]);
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
