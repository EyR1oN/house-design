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
    const shot=name=>page.screenshot({path:'.local-preview/dim-'+process.argv[2]+'-'+name+'.png'});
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
    await page.waitForFunction(()=>window.VIEWER_READY);
    await shot('home');
    await click('#measure-toggle');
    assert(await page.isVisible('#tape'));
    assert(!await page.isVisible('#dims'));
    await shot('start');
    await page.keyboard.press('m');
    assert(!await page.isVisible('#tape'));
    await page.keyboard.press('m');
    assert(await page.isVisible('#tape'));
    await click('#t-back');
    await shot('wall');
    assert.match(await page.innerText('#d-list'),/1500 × 1530/);
    await click('#d-raw');
    assert.match(await page.innerText('#d-list'),/центр 170/);
    await click('#d-options');
    await page.fill('[name=floor]','155');
    await shot('options');
    await click('#d-form [type=submit]');
    assert.match(await page.innerText('#d-list'),/центр 205/);
    await click('#d-clean');
    assert.match(await page.innerText('#d-list'),/центр 50/);
    await page.selectOption('#d-floor','2');
    assert.match(await page.innerText('#d-levels'),/3,080/);
    if(mobile){
      await page.setViewportSize({width:844,height:390});
      await page.waitForTimeout(500);
      await shot('wide');
      await page.setViewportSize({width:320,height:568});
      await page.waitForTimeout(500);
      await shot('small');
    }
    const audit=await page.evaluate(()=>{
      const el=id=>document.getElementById(id);
      function select(id,i){const s=el(id);s.selectedIndex=i;s.dispatchEvent(new Event('change'));}
      let count=0,points=0;
      for(let f=0;f<2;f++){
        select('d-floor',f);
        for(let r=0;r<el('d-room').length;r++){
          select('d-room',r);
          for(let w=0;w<el('d-wall').length;w++){
            select('d-wall',w);
            count++;
            points+=el('d-list').querySelectorAll('button').length;
            if(/NaN|undefined/.test(el('dims').innerHTML)||el('dims').scrollWidth>el('dims').clientWidth+1)
              throw Error('Invalid sheet '+el('d-wall').value);
          }
        }
      }
      return {count,points};
    });
    console.log('Sheets',audit);
    assert.equal(audit.points,65);
    await page.selectOption('#d-floor','1');
    await click('#d-ruler');
    const viewport=await page.locator('#viewport canvas').boundingBox();
    const point=async (x,y)=>{
      const xy=[viewport.x+x*viewport.width,viewport.y+y*viewport.height];
      if(mobile) await page.touchscreen.tap(...xy);else await page.mouse.click(...xy);
    };
    await point(.47,.47);await point(.55,.55);
    assert(await page.locator('#tape-line').isVisible());
    assert.equal(await page.locator('#tape-line circle').count(),2);
    await shot('ruler');
    console.log(await page.innerText('#tape-msg'));
    assert.match(await page.innerText('#tape-msg'),/мм/);
    await click('#t-clear');
    // Check a 300 mm interval against the actual kitchen wall at X=10.4.
    await click('#t-snap');
    const pixels=await page.evaluate(()=>{
      const {camera,controls,Vector3,markDirty}=window.VIEWER_TEST;
      window.HOUSE_ELECTRICAL_MODE.setActive(true);
      controls.target.set(10.4,.66,-5.2);
      camera.position.set(9.2,.66,-5.2);
      controls.update();
      camera.updateMatrixWorld(true);
      markDirty();
      return [-5.35,-5.05].map(z=>{
        const p=new Vector3(10.4,.66,z).project(camera);
        return [(p.x+1)/2,(1-p.y)/2];
      });
    });
    await page.waitForTimeout(800);
    for(const xy of pixels)await point(...xy);
    const dist=await page.innerText('#tape-msg');
    console.log('Reference',dist);
    assert(Math.abs(parseInt(dist)-300)<7);
    await page.selectOption('#t-mode','auto');
    await point(.5,.5);
    console.log('Wall',await page.innerText('#tape-msg'));
    await shot('wall3d');
    assert.match(await page.innerText('#tape-msg'),/Довжина/);
    await click('#t-back');
    assert.equal(await page.inputValue('#d-room'),'Кухня');
    assert.equal(await page.inputValue('#d-wall'),'0');
    await click('#d-next');
    await shot('column');
    await click('#d-next');
    await shot('narrow');
    await page.selectOption('#d-floor','2');
    await page.selectOption('#d-room','Хол');
    await shot('hall');
    await click('#d-close');
    const aim=async (eye,target)=>{
      await page.evaluate(({eye,target})=>{
        const {camera,controls,markDirty}=window.VIEWER_TEST;
        controls.target.set(...target);camera.position.set(...eye);
        controls.update();camera.updateMatrixWorld(true);markDirty();
      },{eye,target});
      await page.waitForTimeout(550);
      await point(.5,.5);
      console.log(await page.innerText('#tape-msg'));
    };
    await aim([6.8,.55,-2.25],[8.335,.3,-2.25]);
    await shot('socket');
    assert.match(await page.innerText('#tape-msg'),/E1_001/);
    assert.match(await page.innerText('#tape-msg'),/300 від підлоги/);
    await click('#t-base');
    assert.match(await page.innerText('#tape-msg'),/455 від бетону/);
    await click('#t-base');
    await click('#t-back');
    assert.equal(await page.inputValue('#d-room'),'Передпокій');
    await click('#d-pick');
    await aim([6.95,1.1,-2.45],[8.335,.9,-2.45]);
    await shot('switch900');
    assert.match(await page.innerText('#tape-msg'),/E1_024/);
    assert.match(await page.innerText('#tape-msg'),/900 від підлоги/);
    await aim([9,1.5,-5.2],[10.4,1.5,-5.2]);
    await shot('window');
    assert.match(await page.innerText('#tape-msg'),/1500 × 1530/);
    await page.evaluate(()=>window.VIEWER_TEST.setCut(false));
    await aim([8.3,1.4,-5.2],[9.18,2.83,-5.3]);
    assert.match(await page.innerText('#tape-msg'),/L1_052/);
    // Also look up at the lamp, as in walking mode.
    await page.evaluate(()=>{window.VIEWER_TEST.controls.maxPolarAngle=Math.PI;});
    await aim([8.3,1.4,-5.2],[9.18,2.83,-5.3]);
    await shot('fixture');
    assert.match(await page.innerText('#tape-msg'),/L1_052/);
    assert.match(await page.innerText('#tape-msg'),/1215.*1375/s);
    await click('#t-base');
    assert.match(await page.innerText('#tape-msg'),/1220.*1380/s);
    await shot('fixture-raw');
    await click('#t-base');
    await page.selectOption('#t-mode','levels');
    await aim([8.4,1.6,-6],[8.6,0,-6.1]);
    await shot('levels');
    assert.equal(await page.locator('#tape-line circle').count(),1);
    await page.evaluate(()=>window.VIEWER_TEST.showFloor(2));
    await page.selectOption('#t-mode','light');
    await aim([10.1,4.7,-11.32],[11.395,4.5,-11.32]);
    await shot('sconce');
    assert.match(await page.innerText('#tape-msg'),/L2_061/);
    assert.match(await page.innerText('#tape-msg'),/1300 від підлоги/);
    await aim([9.3,4.55,-2.05],[9.28,5.84,-1.39]);
    assert.match(await page.innerText('#tape-msg'),/L2_063/);
    await page.selectOption('#t-mode','electric');
    await aim([7.85,4.4,-10],[7.85,4.1,-8.525]);
    await shot('switch900-upper');
    assert.match(await page.innerText('#tape-msg'),/E2_027/);
    assert.match(await page.innerText('#tape-msg'),/900 від підлоги/);
    await aim([10.1,4.15,-11.32],[11.394,3.88,-11.32]);
    assert.match(await page.innerText('#tape-msg'),/E2_028/);
    assert.match(await page.innerText('#tape-msg'),/680 від підлоги/);
    assert.match(await page.innerText('#tape-msg'),/над тумбою 200/);
    await shot('upper');
    const marker=page.locator('#tape-line circle');
    const before=Number(await marker.getAttribute('cx'));
    await page.evaluate(()=>{
      const {camera,controls,markDirty}=window.VIEWER_TEST;
      camera.position.z+=.35;
      controls.target.z+=.35;
      controls.update();markDirty();
    });
    await page.waitForTimeout(600);
    assert(Math.abs(Number(await marker.getAttribute('cx'))-before)>10);
    await page.evaluate(()=>window.HOUSE_ELECTRICAL_MODE.setActive(false));
    await page.selectOption('#t-mode','object');
    const table=await page.evaluate(()=>{
      const {Box3,models,Vector3}=window.VIEWER_TEST;
      const bounds=new Box3().setFromObject(models[2].children.find(n=>n.name.startsWith('LIB_Bedroom_Nightstand_11')),true);
      return bounds.getCenter(new Vector3()).toArray();
    });
    await aim([table[0]-.95,table[1]+.3,table[2]],table);
    await shot('furniture');
    assert.match(await page.innerText('#tape-msg'),/габарити/);
    await page.evaluate(()=>window.VIEWER_TEST.showFloor(1));
    await click('#t-end');
    await click('#walk-toggle');
    await page.waitForFunction(()=>window.HOUSE_WALK.active);
    await click('#measure-toggle');
    await point(.5,.5);
    await shot('walk');
    if(mobile){
      await page.setViewportSize({width:844,height:390});
      await page.waitForTimeout(500);
      await shot('walk-wide');
      assert(await page.isVisible('#joystick'));
    }
    assert(await page.isVisible('#walk-toggle'));
    await click('#t-end');
    await click('#walk-toggle');
    assert.deepEqual(errors,[]);
    console.log('PASS dimensions', process.argv[2]);
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
