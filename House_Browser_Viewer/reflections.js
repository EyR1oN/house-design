// One texture lookup in the normal draw. Never render the house again for a
// mirror. bake_mirrors.cjs uses the same order and directions for its atlas.
(() => {
  const api = window.VIEWER_TEST;
  // Node, inward normal (x,z), approximate distance to the opposite surface.
  const views = [
    ['LIB_F70_Niche',             1, 0,2.7],
    ['LIB_Ground_Vanity_Mirror',  1, 0,1.55],
    ['LIB_Office_Fitness_Mirror', 1, 0,2.8],
    ['LIB_Closet_Full_Mirror',   -1, 0,.92],
    ['LIB_Upper_Bath_Mirror',     0,-1,1.62],
    ['R12_Round_Mirror_Glass',    1, 0,4.3]
  ];
  const urls = ['__MIRRORS_DAY__','__MIRRORS_NIGHT__'];
  const atlas = {value:null}, amount = {value:0};
  const surfaces = [];
  let preset = -1, pending;

  function register(mesh,node) {
    const index = views.findIndex(v=>v[0]===node.name);
    if (index<0) return;
    const [,x,z,depth] = views[index];
    const center = new api.Vector3();
    surfaces.push({mesh,center});
    // The indicator and glow rectangles close holes in the exported glass.
    const faces=[mesh];
    node.traverse(item=>{
      if (/^WEB_Mirror(Indicator|Glow)\.001$/.test(item.material?.name)) faces.push(item);
    });
    const m=mesh.material, hook=m.onBeforeCompile, key=m.customProgramCacheKey();
    mesh.material=m.clone();
    mesh.material.customProgramCacheKey=()=>key+'-silver';
    mesh.material.onBeforeCompile=function(shader,r){
      hook.call(this,shader,r);
      Object.assign(shader.uniforms,{
        mirrorImage:atlas,mirrorAmount:amount,mirrorCenter:{value:center},
        mirrorPlane:{value:new api.Vector3(x,z,depth)},
        mirrorCell:{value:[index%3,1-Math.floor(index/3)]}
      });
      // These captures already include exposure, tone mapping and sRGB output.
      shader.fragmentShader = `
        uniform sampler2D mirrorImage;
        uniform float mirrorAmount;
        uniform vec3 mirrorCenter, mirrorPlane;
        uniform vec2 mirrorCell;
      ` + shader.fragmentShader.replace('#include <colorspace_fragment>', `
        #include <colorspace_fragment>
        if (mirrorAmount > .0) {
          vec3 n=vec3(mirrorPlane.x,0.,mirrorPlane.y);
          vec3 right=vec3(-n.z,0.,n.x);
          vec3 incident=-vViewPosition*mat3(viewMatrix);
          vec3 offset=cameraPosition+incident-mirrorCenter;
          // Intersect the reflected ray with a plane across the room. The
          // captures have a 120 degree FOV. Fade before a neighbouring cell.
          vec3 hit=incident/max(.012,-dot(incident,n))+offset/mirrorPlane.z;
          vec2 p=vec2(dot(hit,right),hit.y)*.288675135;
          float edge=1.-smoothstep(.39,.48,max(abs(p.x),abs(p.y)));
          vec2 uv=(mirrorCell+.5+clamp(p,-.48,.48))/vec2(3.,2.);
          vec3 reflected=texture2D(mirrorImage,uv).rgb;
          gl_FragColor.rgb=mix(gl_FragColor.rgb,reflected*vec3(.962,.977,.972),edge*mirrorAmount);
        }`);
    };
    return faces;
  }

  function release(){
    if(preset<0)return;
    pending=null;
    preset=-1;
    amount.value=0;
    atlas.value?.dispose();
    atlas.value=null;
  }

  function update(night){
    if(window.HOUSE_ELECTRICAL_MODE?.active){release();return;}
    if(preset===night)return;
    if(preset<0){
      // Both floors now have their walk transforms, including the upper offset.
      for(const {mesh,center} of surfaces)new api.Box3().setFromObject(mesh,true).getCenter(center);
    }
    preset=night;
    const image=pending=new Image();
    image.onload=()=>{
      if(pending!==image)return;
      pending=null;
      atlas.value?.dispose();
      atlas.value=new api.Texture(image);
      atlas.value.needsUpdate=true;
      amount.value=.98;
      api.markDirty();
    };
    image.onerror=()=>{if(pending===image){release();console.warn('Mirror preview unavailable');}};
    image.src=urls[night];
  }
  window.HOUSE_REFLECTIONS={views,register,update,release,
    get ready(){return !!atlas.value && !pending;}
  };
})();
