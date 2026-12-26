// Run twice with identical viewport and renderer. Timings include a synchronous
// pixel read for GPU completion. Software rendering is not device FPS.
const {chromium}=require('playwright'),{pathToFileURL}=require('node:url');
const assert=require('node:assert/strict'),fs=require('node:fs');
(async()=>{
 const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL||'msedge',args:[
 '--enable-webgl','--ignore-gpu-blocklist','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 try{
 const page=await browser.newPage({viewport:{width:640,height:400}});
 page.setDefaultTimeout(150000);
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(-300));});
 await page.goto(pathToFileURL(process.argv[2]||'House_Browser_Viewer/House_Viewer.html').href);
 await page.waitForFunction(()=>window.VIEWER_READY&&HOUSE_LIGHTING.ready);
 await page.keyboard.press('p');
 await page.waitForFunction(()=>HOUSE_WALK.active&&HOUSE_REFLECTIONS.ready);
 const views=[
 ['entry',[7.33,1.54,-1.38],[5.61,1.36,-1.9]],
 ['kitchen',[7.15,1.58,-6.96],[9.56,1.14,-4.8]],
 ['living',[7.19,1.6,-7.5],[10,1.2,-10.74]],
 ['stairs',[5.94,2.64,-11.3],[5.99,3.23,-8.4]],
 ['landing',[6.0,4.19,-8.06],[6,2.7,-10.4]],
 ['bedroom',[7.61,4.67,-9.9],[11.25,4.42,-10.05]],
 ['bath',[9.24,4.67,-6.99],[9.84,4.61,-5.49]],
 ['office',[9.75,4.67,-3.71],[8.4,4.55,-3.37]]];
 fs.mkdirSync('.local-preview',{recursive:true});
 const results=[];
 for(const [name,eye,to] of views){
   const {img,...report}=await page.evaluate(({eye,to})=>{
     const {camera,scene,renderer:r}=VIEWER_TEST,gl=r.getContext();
     const pixel=new Uint8Array(4),original=r.render;
     let passes=0,calls=0,tri=0,img;const times=[];
     r.render=function(...args){passes++;return original.apply(this,args)};
     try{
       for(let n=-1;n<4;n++){
         camera.position.set(...eye);camera.position.x+=Math.max(n,0)*.025;
         camera.lookAt(...to);camera.rotateY(Math.max(n,0)*.045);camera.updateMatrixWorld(true);
         const t=performance.now();
         HOUSE_GRAPHICS.reflect();r.render(scene,camera);
         gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
         if(n<0){img=r.domElement.toDataURL();continue;}
         times.push(Math.round(performance.now()-t));calls+=r.info.render.calls;tri+=r.info.render.triangles;
       }
     }finally{r.render=original;}
     return {img,passes,tri,calls,times,error:gl.getError()};
   },{eye,to});
   fs.writeFileSync('.local-preview/'+(process.argv[3]||'walk')+'-'+name+'.png',Buffer.from(img.split(',')[1],'base64'));
   assert.equal(report.passes,5);assert.equal(report.error,0);assert(report.tri>0);
   console.log(name,JSON.stringify(report));results.push(report);
 }
 const times=results.flatMap(r=>r.times).sort((a,b)=>a-b);
 console.log('median, p95 (ms)',times[16],times[30],'total draw calls',results.reduce((s,r)=>s+r.calls,0));
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
