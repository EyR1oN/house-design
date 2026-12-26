// Capture the six rooms once in the offline viewer. Run after moving a mirror,
// changing the room layout or changing the daylight/night presets.
const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const fs=require('node:fs/promises');
const path=require('node:path');
const dir=path.resolve(__dirname,'../House_Browser_Viewer');
(async()=>{
  const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL||'msedge',headless:true,
    args:['--enable-webgl','--ignore-gpu-blocklist','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try {
    const p=await browser.newPage({viewport:{width:1024,height:768}});
    p.setDefaultTimeout(120000);
    p.on('console',m=>{if(m.type()==='error')console.error(m.text().slice(0,400));});
    await p.goto(pathToFileURL(path.join(dir,'House_Viewer.html')).href);
    await p.waitForFunction(()=>window.VIEWER_READY && HOUSE_LIGHTING.ready);
    await p.click('#walk-toggle');
    await p.waitForFunction(()=>HOUSE_WALK.active);
    for(const preset of ['day','night']){
      const {data,locations}=await p.evaluate(night=>{
        if(night)document.querySelector('#night-toggle').click();
        HOUSE_GRAPHICS.reflect();
        const {renderer,scene,camera,models,Box3,Vector3,garden}=VIEWER_TEST;
        const rooms=HOUSE_REFLECTIONS.views;
        const size=768, atlas=document.createElement('canvas'),locations=[];
        atlas.width=3*size;atlas.height=2*size;
        const ctx=atlas.getContext('2d');
        const eye=camera.clone();
        eye.near=.015;eye.fov=120;eye.aspect=1;eye.updateProjectionMatrix();
        renderer.setPixelRatio(1);
        renderer.setSize(size,size,false);
        for(const item of scene.children){
          if(!item.isLight && item!==garden && !Object.values(models).includes(item))item.visible=false;
        }
        scene.updateMatrixWorld(true);
        for(const [index,[id,x,z]] of rooms.entries()){
          const node=scene.getObjectByName(id);
          let face;
          node.traverse(o=>{
            if(/^(WEB_Mirror\.001|F70_mirror|R12 Polished makeup mirror)$/.test(o.material?.name))face=o;
          });
          if(!face)throw Error(id);
          const bounds=new Box3().setFromObject(face,true);
          bounds.getCenter(eye.position);
          const normal=new Vector3(x,0,z);
          eye.position.addScaledVector(normal,Math.abs(bounds.getSize(new Vector3()).dot(normal))*.5+.025);
          eye.lookAt(eye.position.clone().add(normal));
          locations.push([id,...eye.position.toArray()]);
          renderer.render(scene,eye);
          if(renderer.getContext().getError())throw Error('WebGL error '+id);
          ctx.drawImage(renderer.domElement,index%3*size,Math.floor(index/3)*size);
        }
        return {data:atlas.toDataURL('image/webp',.9),locations};
      },preset==='night');
      if(!data.startsWith('data:image/webp;base64,'))throw Error('WebP encoding failed');
      const raw=Buffer.from(data.split(',')[1],'base64');
      console.log(preset,raw.length,locations);
      await fs.writeFile(path.join(dir,'mirrors-'+preset+'.webp'),raw);
    }
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
