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
    const run=async()=>{
      assert.equal(await page.locator('#i-actions .i-primary').count(),1,await title());
      await page.evaluate(()=>{
        window.poseDone=false;
        window.addEventListener('housepose',()=>requestAnimationFrame(()=>requestAnimationFrame(()=>{
          window.poseDone=true;
        })),{once:true});
      });
      await click('#i-actions .i-primary');
      await page.waitForFunction(()=>window.poseDone);
    };
    await wait(600);
    await shot('start');
    assert.equal(await page.locator('#leaf-toggle,#dining-toggle,#wire-pick,#boiler-toggle,#dims').count(),0);
    await page.evaluate(()=>VIEWER_TEST.setCut(false));
    await aim([6.74,.91,-4.162],[7.816,.9,-4.162]);
    await shot('switch');
    assert.match(await page.innerText('#i-actions button:first-child'),/Кухня/);
    assert.match(await page.innerText('#i-actions button:last-child'),/Вітальня/);
    assert.equal(await page.locator('#i-actions button').count(),2);
    assert(await page.evaluate(()=>HOUSE_LIGHTING.enabled('L1_054')));
    await click('#i-actions button:nth-child(2)');
    assert(!await page.evaluate(()=>HOUSE_LIGHTING.enabled('L1_054')));
    assert(await page.evaluate(()=>HOUSE_LIGHTING.enabled('L1_052')));
    await click('#i-measure');
    await shot('dimensions');
    const label=await page.locator('#tape-line text').filter({hasText:'900'}).boundingBox();
    const card=await page.locator('#inspect').boundingBox();
    assert(label && (label.y+label.height<card.y || label.x+label.width<card.x));
    assert.match(await page.innerText('#tape-msg'),/900 від підлоги/);
    await close();
    await aim([9.7,1.6,-5.96],[9.808,1.62,-4.62]);
    await shot('boiler');
    assert.equal(await title(),'Шафа котла');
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
      await shot(part);
      await run();
      assert.equal(await page.evaluate(()=>HOUSE_TABLES.state),layout);
      assert.notDeepEqual(await center('LIB_Dining_'+part+'_Top'),pt);
      await close();
    }
    if(mobile)await click('#settings-toggle');
    await click('#electrical-toggle');
    if(mobile)await click('#dismiss');
    await aim([8.3,1.4,-5.2],[9.18,2.83,-5.3]);
    await click('#i-measure');
    console.log(await page.innerText('#tape-msg'));
    assert.match(await page.innerText('#tape-msg'),/L1_052/);
    await shot('lamp');
    await close();
    await click('#measure-toggle');
    await tap(.46,.47);await tap(.58,.51);
    assert.match(await page.innerText('#tape-msg'),/мм/);
    await close();
    await page.evaluate(()=>VIEWER_TEST.showFloor(2));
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
    }else{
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