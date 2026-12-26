// Offline WebGL regression: compare real frames with/without wall occlusion.
// Run from repository root after build_viewer.py with Playwright available.
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

(async()=>{
  const browser = await chromium.launch({
    channel:process.env.BROWSER_CHANNEL || 'msedge',headless:true,
    args:['--enable-webgl','--ignore-gpu-blocklist','--use-angle=swiftshader','--enable-unsafe-swiftshader']
  });
  try {
    const page = await browser.newPage({viewport:{width:800,height:500},reducedMotion:'reduce'});
    const errors = [];
    page.on('pageerror', error=>errors.push(error.message));
    page.on('console', msg=>{if (msg.type()==='error') errors.push(msg.text());});
    page.setDefaultTimeout(120000);
    await page.goto(pathToFileURL('House_Browser_Viewer/House_Viewer.html').href);
    await page.waitForFunction(()=>window.VIEWER_READY);
    await page.keyboard.press('p');
    await page.waitForFunction(()=>HOUSE_WALK.active && HOUSE_LIGHTING.ready);

    const views = [
      ['stairs',[5.94,2.64,-11.3],[5.99,3.23,-8.4]],
      ['landing',[6.0,4.19,-8.06],[6,2.7,-10.4]],
      ['kitchen',[7.15,1.58,-6.96],[9.56,1.14,-4.8]],
      ['bath',[8.92,4.73,-6.46],[11.26,4.42,-6.36]],
      ['bedroom',[7.61,4.67,-9.9],[11.25,4.42,-10.05]],
      ['living',[7.19,1.6,-7.5],[10,1.2,-10.74]]
    ];
    let saved = 0;
    for (const [label,eye,target] of views) {
      const result = await page.evaluate(({eye,target})=>{
        const {renderer,scene,camera} = VIEWER_TEST;
        const gl = renderer.getContext();
        const {drawingBufferWidth:w,drawingBufferHeight:h} = gl;
        camera.position.set(...eye);
        camera.lookAt(...target);
        camera.updateMatrixWorld(true);
        const draw = ()=>{
          renderer.render(scene,camera);
          const pixels = new Uint8Array(w*h*4);
          gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
          return {pixels, triangles:renderer.info.render.triangles};
        };
        const before = scene.onBeforeRender;
        const masks = [];
        scene.traverse(o=>masks.push([o,o.layers.mask]));
        let full;
        try {
          scene.onBeforeRender = ()=>{};
          full = draw();
        } finally {
          scene.onBeforeRender = before;
        }
        const culled = draw();
        // Subpixel coverage at a triangle edge can differ by a single MSAA
        // sample. Limit both the worst sample and total error over the frame.
        let changed = 0, peak = 0, total = 0;
        for (let i=0;i<full.pixels.length;i+=4) {
          let error = 0;
          for (let c=0;c<4;c++) error=Math.max(error,Math.abs(full.pixels[i+c]-culled.pixels[i+c]));
          if (error) changed++;
          peak = Math.max(peak,error);
          total += error;
        }
        return {
          full:full.triangles, culled:culled.triangles,
          changed,peak,total,
          restored:masks.every(([o,mask])=>o.layers.mask===mask),
          valid:gl.getError()===gl.NO_ERROR && full.pixels.some((value,i)=>i%4!==3 && value>0)
        };
      },{eye,target});
      console.log(label,result);
      assert(result.valid && result.restored && result.peak<=64 && result.total<=255, label);
      saved += result.full-result.culled;
    }
    assert(saved>0, 'No geometry skipped');
    assert.deepEqual(errors,[]);
  } finally {
    await browser.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
