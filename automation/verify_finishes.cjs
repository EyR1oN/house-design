// Exercise both finish profiles and the reflection pass on either build.
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
const {pathToFileURL} = require('node:url');
const path = require('node:path');

(async()=>{
  const mobile=process.argv[2]==='phone';
  const root=process.argv[3];
  const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL||'msedge',headless:true,
    args:['--enable-webgl','--ignore-gpu-blocklist','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try {
    const page=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1200,height:750},
      isMobile:mobile,hasTouch:mobile});
    page.setDefaultTimeout(120000);
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('console',m=>{
      if (m.type()==='error' || m.text().includes('Mirror preview unavailable')) errors.push(m.text().slice(-400));
    });
    if (root) {
      const folder=path.resolve(root);
      await page.route('https://viewer.test/**',route=>{
        const name=new URL(route.request().url()).pathname;
        const file=path.resolve(folder,'.'+(name==='/'?'/index.html':name));
        return file.startsWith(folder+path.sep)?route.fulfill({path:file}):route.abort();
      });
      await page.goto('https://viewer.test/');
    } else await page.goto(pathToFileURL('House_Browser_Viewer/House_Viewer.html').href);
    await page.waitForFunction(()=>window.VIEWER_READY && HOUSE_LIGHTING.ready);
    const quality=()=>page.evaluate(()=>HOUSE_GRAPHICS.quality);
    const press=selector=>mobile?page.tap(selector):page.click(selector);
    const set=async value=>{
      await press('[data-quality="'+value+'"]');
      assert.equal(await quality(),value);
      assert.equal(await page.getAttribute('[data-quality="'+value+'"]','aria-pressed'),'true');
    };
    assert.equal(await quality(),mobile?'base':'high');
    if(mobile)await press('#settings-toggle');
    await set('high');
    await page.screenshot({path:'.local-preview/quality-'+process.argv[2]+'.png'});
    if(mobile)await press('#dismiss');
    await press('#walk-toggle');
    await page.waitForFunction(()=>HOUSE_WALK.active && HOUSE_REFLECTIONS.ready);
    const data=await page.evaluate(async()=>{
      const {renderer:r,scene,camera}=VIEWER_TEST;
      const original=r.render;
      let renders=0;
      r.render=function(s,c){
        if(c!==camera)renders++;
        return original.call(this,s,c);
      };
      const result=[];
      function frame(label) {
        const old=renders;
        camera.updateMatrixWorld();
        HOUSE_GRAPHICS.reflect();
        r.render(scene,camera);
        result.push([label,renders-old,r.info.render.triangles,r.getContext().getError()]);
      }
      try {
        for(const [label,eye,to] of [
          ['bath',[9.24,4.67,-6.99],[9.84,4.61,-5.49]],
          ['entry',[7.33,1.54,-1.38],[5.61,1.36,-1.9]],
          ['bedroom',[8.07,4.72,-10.91],[6.63,4.48,-11.27]],
          ['shower',[6.99,1.49,-5.38],[5.54,1.26,-5.26]],
          ['office',[9.75,4.67,-3.71],[8.4,4.55,-3.37]],
          ['closet',[6.19,4.67,-6.11],[6.89,4.58,-6.29]],
          ['kitchen',[7.15,1.58,-6.96],[9.56,1.14,-4.8]]
        ]) {
          camera.position.set(...eye);
          camera.lookAt(...to);
          frame(label);
          if(label==='bath'){
            camera.rotateY(.08);
            frame('rotation');
            // Repeated translation must not trigger a second draw or a
            // delayed frame at rest, even on a fast GPU.
            for(let i=0;i<4;i++){
              await new Promise(resolve=>setTimeout(resolve,75));
              camera.position.x+=.035;
              frame('step'+i);
            }
          }
        }
      } finally {r.render=original;}
      return result;
    });
    console.log(data);
    for(const [name,passes,triangles,error] of data){
      assert.equal(passes,0,name);
      assert(triangles>0 && !error,name);
    }
    if(!mobile)await page.keyboard.press('f');
    if(mobile)await page.setViewportSize({width:844,height:390});
    await press('#settings-toggle');
    await set('base');
    assert.equal(await page.evaluate(()=>HOUSE_REFLECTIONS.ready),false);
    await page.screenshot({path:'.local-preview/quality-walk-'+process.argv[2]+'.png'});
    assert.equal(await page.evaluate(()=>localStorage.getItem('house.graphics.v1')),'base');
    const glOK=async()=>assert.equal(await page.evaluate(()=>VIEWER_TEST.renderer.getContext().getError()),0);
    await glOK();
    await set('high');
    await glOK();
    await press('#night-toggle');
    await set('base');
    await glOK();
    await set('high');
    await press('#dismiss');
    await page.waitForTimeout(700);
    await page.waitForFunction(()=>document.body.classList.contains('night') && VIEWER_TEST.garden.visible && HOUSE_REFLECTIONS.ready,null,{timeout:30000});
    const final=await page.evaluate(()=>[HOUSE_GRAPHICS.quality,document.body.classList.contains('night'),VIEWER_TEST.garden.visible,VIEWER_TEST.renderer.getContext().getError()]);
    console.log('Night',final);
    assert.deepEqual(final,['high',true,true,0]);
    assert.deepEqual(errors,[]);
    console.log('PASS finishes',process.argv[2]);
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
