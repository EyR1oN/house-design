// Run with Playwright and an installed Chromium browser against the generated site.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');
const mode = process.argv[2] || 'phone';
const mobile = mode === 'phone';
const root = path.resolve(process.argv[3] || '.site-dist');

(async () => {
 const browser = await chromium.launch({channel:process.env.BROWSER_CHANNEL || 'msedge',headless:true,
    args:['--enable-webgl','--ignore-gpu-blocklist','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 try {
  const page = await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1366,height:810},
    hasTouch:mobile,isMobile:mobile,deviceScaleFactor:1});
  const errors = [];
  page.on('console',message=>{
    if (message.type()==='error' && /WebGL|Shader Error/i.test(message.text())) errors.push(message.text().slice(0,300));
  });
  page.on('pageerror',error=>{errors.push(error.message);console.error(error.message.slice(0,200))});
  page.setDefaultTimeout(120000);
  const snap = async name => {
    await page.waitForTimeout(280);
    await page.screenshot({path:'.local-preview/ui-'+mode+'-'+name+'.png'});
    console.log(name);
  };
  await page.route('https://viewer.test/**', route => {
    const name = new URL(route.request().url()).pathname;
    const file = path.resolve(root, '.'+(name==='/'?'/index.html':name));
    if (!file.startsWith(root+path.sep)) return route.abort();
    return route.fulfill({path:file});
  });
  await page.goto('https://viewer.test/',{waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>window.VIEWER_READY || window.VIEWER_ERROR);
  assert.equal(await page.evaluate(()=>window.VIEWER_ERROR), undefined);
  assert(await page.evaluate(()=>window.HOUSE_LIGHTING?.ready), 'Lighting volume failed to load');
  const foyer = await page.evaluate(()=>{
    const floor = window.VIEWER_TEST.models[1];
    const parts = [];
    floor.traverse(o=>parts.push(o.name));
    const position = name=>floor.getObjectByName(name).position.toArray().map(x=>Math.round(x*1000));
    return {
      stale:parts.filter(n=>/^(E1_(002_SOCKET|101_SWITCH|115_RESERVE|116_SOCKET|117_EV)|L1_133|LIB_Entry_Ready_)/.test(n)),
      block:position('E1_001_SOCKET'), laundry:position('E1_024_SWITCH'),
      panel:position('E1_106_PANEL'), porch:position('L1_103'), side:position('E1_099_SOCKET').map(mm=>Math.round(mm/10)),
      switches:parts.filter(n=>/^E1_(003|024|101)_SWITCH_rocker/.test(n)).length,
      leaf:position('LIB_Door_L1_LAUNDRY_DOOR_Door001_PREPARED')[2]
    };
  });
  assert.deepEqual(foyer, {
    stale:[], block:[8335,300,-2250], laundry:[8335,900,-2450],
    panel:[8385,1550,-560], porch:[8878,2500,-1420], side:[1094,42,-478], switches:3, leaf:-3315
  });
  // Verify the assembled viewer, including the hidden storey. Heights are floor-relative.
  const layout = await page.evaluate(() => {
    const {models} = window.VIEWER_TEST;
    const get = id => models[Number(id[1])].getObjectByName(id);
    const mm = id => get(id).position.toArray().map(v => Math.round(v * 1000));
    const removed = ['E1_015_SOCKET', 'E1_090_SWITCH', 'E1_091_SWITCH', 'L1_055',
      'E1_109_SOCKET', 'E2_046_SOCKET'];
    const first = mm('E1_094_SWITCH'), next = mm('E1_102_SWITCH');
    return {
      stale: removed.filter(get),
      basin: !!models[1].getObjectByName('LIB_Ground_Round_Vanity_Ceramic'),
      legacyVanity: !!models[1].getObjectByName('LIB_Ground_Compact_Vanity'),
      bathroom: ['L1_148', 'L2_150', 'E1_147_SWITCH', 'E2_149_SWITCH'].map(id => mm(id)[1]),
      lights: ['L1_097', 'L2_096'].map(id => mm(id)[1]),
      terrace: next.map((v, i) => v - first[i]),
      tv: ['E1_013_SOCKET', 'E2_032_SOCKET'].map(id => mm(id)[1]),
      power: ['E1_144_SOCKET', 'E2_145_SOCKET'].map(id => mm(id)[1]),
      dock: mm('E1_021_SOCKET').slice(1),
      panel: mm('E2_146_PANEL'), wardrobe: mm('E2_047_SWITCH').slice(1)
    };
  });
  assert.deepEqual(layout, {
    basin: true, legacyVanity: false, bathroom: [2090, 2200, 1120, 1120],
    stale: [], lights: [2670, 2000], terrace: [76, 0, 0], tv: [800, 960],
    power: [2350, 2330], dock: [240, -8330], panel: [8385, 1550, -7920], wardrobe: [900, -6040]
  });
  // Check the rendered solids, including window groups on the hidden floor.
  // R64 has four 20 mm thresholds at floor level and one stair sill on L1.
  const sills = await page.evaluate(()=>{
    const {models, Vector3} = window.VIEWER_TEST;
    return [1,2].map(level=>{
      const group = models[level].getObjectByName('PART_R_L'+level+'_WINDOWS');
      const corners = new Set();
      group.updateWorldMatrix(true, true);
      group.traverse(mesh=>{
        if (mesh.material?.name !== 'WEB_sill') return;
        const positions = mesh.geometry.attributes.position;
        for (let i=0; i<positions.count; i++) {
          const point = new Vector3().fromBufferAttribute(positions,i).applyMatrix4(mesh.matrixWorld);
          corners.add(point.toArray().map(v=>Math.round(v*1000)).join(','));
        }
      });
      return [...corners].map(key=>Number(key.split(',')[1])).sort((a,b)=>a-b);
    });
  });
  for (const [level, tops] of [[0,[0,970,1800,1900]], [1,[3200,3200,3200,4100]]]) {
    const heights = tops.flatMap(top=>[...Array(4).fill(top-(top===level*3200?20:25)), ...Array(4).fill(top)]).sort((a,b)=>a-b);
    const separation = sills[level].map((height,i)=>height-heights[i]);
    assert.equal(separation.length, heights.length);
    assert(separation.every(mm=>mm>=2 && mm<=6), 'Sill overlaps a reveal or obscures the frame');
  }
  await snap('start');
  const cameraNear = () => page.evaluate(()=>window.VIEWER_TEST.camera.near);
  assert(await cameraNear() > 1, 'Overview needs enough depth precision for paving and window sills');
  const click = selector=>mobile?page.tap(selector):page.click(selector);
  for (const [id, count] of [['leaf', 0], ['leaf', 3], ['dining', 6], ['dining', 0], ['leaf', 3]]) {
    if (mobile) await click('#settings-toggle');
    await click('#'+id+'-toggle');
    await page.waitForFunction(count => {
      const floor = window.VIEWER_TEST.models[1];
      const top = floor.getObjectByName('LIB_Dining_Leaf_Top');
      const end = floor.getObjectByName('LIB_Dining_Console_Top');
      const wing = floor.getObjectByName('LIB_Dining_Console_WingL');
      const leg = floor.getObjectByName('LIB_Dining_Console_LegLF');
      const chairs = floor.children.filter(o => o.visible && o.name.startsWith('LIB_Dining_Chair_'));
      return chairs.length === count && Math.abs(top.quaternion.x - (count === 3 ? 0 : -Math.SQRT1_2)) < 1e-5
        && Math.abs(wing.quaternion.z - (count === 6 ? 0 : Math.SQRT1_2)) < 1e-5
        && Math.abs(leg.quaternion.y - (count === 6 ? 0 : -Math.SQRT1_2)) < 1e-5
        && Math.abs(end.position.x - (count === 6 ? -1.77 : 0)) < 1e-5;
    }, count);
    assert.equal(await page.locator('#leaf-toggle').getAttribute('aria-pressed'), String(count === 3));
    assert.equal(await page.locator('#dining-toggle').getAttribute('aria-pressed'), String(count === 6));
    assert.equal(await page.evaluate(() => window.VIEWER_TEST.models[1]
      .getObjectByName('LIB_Living_Coffee_Table').visible), count !== 6);
  }
  const nightButton = page.locator('#night-toggle');
  assert.equal((await nightButton.textContent()).trim(), 'Нічний режим');
  if (mobile) await click('#settings-toggle');
  await click('#night-toggle');
  assert.equal(await nightButton.getAttribute('aria-pressed'), 'true');
  if (mobile) await click('#dismiss');
  await snap('night');
  if (mobile) await click('#settings-toggle');
  await click('#night-toggle');
  if (mobile) await click('#dismiss');
  if (mobile) {
    await click('#settings-toggle');
    await snap('settings');
    await click('#electrical-toggle');
    await click('#dismiss');
    await click('#settings-toggle');
    await click('#electrical-toggle');
    await click('#dismiss');
  } else {
    await click('#fold');
    await click('#unfold');
    await click('#photos-button');
    assert.equal(await page.locator('#photos-grid figure').count(),41);
    await click('#close-photos');
  }
  await click('#walk-toggle');
  await page.waitForFunction(()=>window.HOUSE_WALK.active);
  await snap('walk');
  const walkNear = await cameraNear();
  assert(walkNear > 0 && walkNear <= .10, 'Walk inherited the distant overview clip plane');
  const modeCheck = await page.evaluate(()=>{
    const {scene, renderer} = window.VIEWER_TEST;
    const button = document.querySelector('#night-toggle');
    const original = scene.background;
    button.click();
    let dynamicLights = 0, refractive = 0, sconces = 0, guides = 0, hood = 0;
    scene.traverse(node=>{
      if (node.isPointLight) dynamicLights++;
      if (node.userData.night_diffuser || /^L[12]_(13[3-9]|14[0-3])(_|$)/.test(node.name)) guides++;
      if (node.material?.transmission > 0) refractive++;
      if (node.material?.emissiveIntensity > 2) {
        if (/^(Stair sconces - unlit bulb|Emmision\.001)$/.test(node.material.name)) sconces++;
        if (node.name.startsWith('R15_Hood_Underside_Light')) hood++;
      }
    });
    const changed = scene.background !== original;
    button.click();
    return {changed, restored: scene.background === original, dynamicLights, refractive,
      sconces, guides, hood, shadows: renderer.shadowMap.enabled};
  });
  assert.deepEqual(modeCheck, {changed:true, restored:true, dynamicLights:0, refractive:0,
    sconces:10, guides:0, hood:2, shadows:false});
  const state=()=>page.evaluate(()=>{
    const c=window.VIEWER_TEST.camera;
    return {x:c.position.x,z:c.position.z,yaw:c.rotation.y,pitch:c.rotation.x};
  });
  const start=await state();
  if (mobile) {
    const cdp=await page.context().newCDPSession(page);
    const send=(type,touchPoints)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints});
    const {x,y,width:w}=await page.locator('#joystick').boundingBox();
    const thumb={x:x+w/2,y:y+w/2,id:1};
    const stick={...thumb,y:y+5};
    await send('touchStart',[thumb]);
    await send('touchMove',[stick]);
    await send('touchStart',[stick,{x:318,y:410,id:2}]);
    await send('touchMove',[stick,{x:247,y:438,id:2}]);
    await send('touchMove',[stick,{x:220,y:470,id:2}]);
    await page.waitForFunction(({yaw,x,z})=>{
      const c=window.VIEWER_TEST.camera;
      return Math.abs(c.rotation.y-yaw)>.1 && Math.hypot(c.position.x-x,c.position.z-z)>.02;
    },start,{timeout:15000});
    const moved=await state();
    console.log({start,moved});
    assert(Math.abs(moved.yaw-start.yaw)>.1 && Math.abs(moved.pitch-start.pitch)>.02);
    assert(Math.hypot(moved.x-start.x,moved.z-start.z)>.02);
    await send('touchCancel',[]);
    await page.waitForFunction(()=>!document.querySelector('#joystick i').style.transform);
    const stopped=await state();
    await page.waitForTimeout(260);
    assert.deepEqual(await state(),stopped);
    await page.setViewportSize({width:844,height:390});
    await snap('landscape');
    const cornerDistance = await page.evaluate(()=>{
      const {near, fov, aspect} = window.VIEWER_TEST.camera;
      const t = Math.tan(fov * Math.PI / 360);
      return near * Math.hypot(1, t, t * aspect);
    });
    assert(cornerDistance < .19, 'A wide viewport can clip through walls');
    await click('#settings-toggle');
    await snap('options');
    await click('#dismiss');
  } else {
    await page.keyboard.down('w');
    await page.waitForFunction(({x, z}) => {
      const p = window.VIEWER_TEST.camera.position;
      return Math.hypot(p.x - x, p.z - z) > .02;
    }, start, {timeout:15000});
    await page.keyboard.up('w');
    assert.notDeepEqual(await state(),start);
  }
  await click('#walk-toggle');
  await page.waitForFunction(()=>!window.HOUSE_WALK.active);
  await click('[data-floor="2"]');
  await page.waitForSelector('[data-floor="2"].active');
  if(mobile) {
    await page.setViewportSize({width:320,height:568});
    await snap('small');
  }
  await click('[data-floor="3"]');
  await page.waitForSelector('[data-floor="3"].active');
  await snap('roof');
  assert(await cameraNear() > 1, 'Roof did not restore overview depth precision');
  assert.deepEqual(errors,[]);
  console.log('PASS',mode);
 } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1});
