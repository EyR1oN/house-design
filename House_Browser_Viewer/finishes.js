// All finishes reuse the GLB's colour maps. One small, tileable detail map
// supplies micro-relief at real-world scales, without adding geometry.
(() => {
  const api = window.VIEWER_TEST;
  const buttons = document.querySelectorAll('[data-quality]');
  const storage = 'house.graphics.v1';
  const profiles = new Map();
  const mirrors = new Map();
  const night = {value:0};
  const detail = {value:null};
  const touch = matchMedia('(pointer:coarse)').matches;
  let high = !touch;
  try {
    const preference = localStorage.getItem(storage);
    if (['base','high'].includes(preference)) high = preference==='high';
  } catch {} // Storage is optional for an offline file.

  function detailMap() {
    const size=256, pixels=new Uint8Array(size*size*4);
    let seed=3751;
    const random=()=>((seed=Math.imul(1664525,seed)+1013904223|0)>>>0)/4294967296;
    const lerp=(a,b,t)=>a+(b-a)*t*t*(3-2*t);
    function noise(period) {
      const n=size/period, grid=Float32Array.from({length:n*n},random);
      const read=(x,y)=>grid[(y%n)*n+(x%n)];
      return (x,y)=>{
        const u=x/period,v=y/period,i=Math.floor(u),j=Math.floor(v);
        return lerp(lerp(read(i,j),read(i+1,j),u-i),lerp(read(i,j+1),read(i+1,j+1),u-i),v-j);
      };
    }
    const mid=noise(8), small=noise(2), broad=noise(32);
    for (let y=0,i=0;y<size;y++) for (let x=0;x<size;x++) {
      const fine=random();
      pixels[i++]=255*fine;
      pixels[i++]=255*(.5*small(x,y)+.3*mid(x,y)+.2*fine);
      pixels[i++]=255*(.68*broad(x,y)+.32*mid(x,y));
      const thread = ((x>>2)+(y>>2))%2 ? x : y;
      pixels[i++]=255*(.67-.31*Math.cos(thread*Math.PI/2)-.28*fine);
    }
    const map=new api.DataTexture(pixels,size,size);
    map.wrapS=map.wrapT=1000; // RepeatWrapping
    map.generateMipmaps=true;
    map.minFilter=1008; // LinearMipmapLinearFilter
    map.magFilter=1006;
    map.needsUpdate=true;
    return map;
  }

  const mirrorNames = /^(WEB_Mirror\.001|F70_mirror|R12 Polished makeup mirror)$/;
  function finish(m,node) {
    const name=m.name;
    if (m.userData.outside && /GOBI|ICELAND|DIAMOND|stucco/.test(name)) return 'stucco';
    if (m.userData.outside && /greige paving/.test(name)) return 'tile';
    if (name==='WEB_glass') return 'glass';
    if (name==='WEB_R3 clear shower glass') return 'shower';
    if (/^(F69_glass|R45 Smoked glass|WEB_Vidro\.001)$/.test(name)) return 'smoke';
    if (name==='F69_ivory') return node.name==='Walls' ? 'wall' : 'plaster';
    if (name==='F69_stone') {
      if (m.userData.floorShadow || node.name==='Bath_Wall_Cladding') return 'tile';
      return 'stone';
    }
    if (/^(F69_oak|WEB_LIBRARY_PBR_Oak_Floor)$/.test(name)) return 'wood';
    if (/^(F69_(linen|moss|oat|clay|rug)|Fabric|FabricDenim003_3K)$/.test(name)) return 'cloth';
    if (/^(F69_milk|WEB_porcelain white|WEB_Ceramic Glazed|R45 Porcelain)$/i.test(name)) return 'ceramic';
    if (/^(F74_(mist|fog|shell|putty|porcini|mushroom|fern)|F70_(sage|thyme|celadon)|F69_case)$/.test(name)) return 'satin';
    if (/chrome|brushed (used )?(steel|metal)|brass|F69_(steel|bronze)|F74_pewter/i.test(name)) return 'metal';
  }

  const relief = {
    wall:`
      diffuseColor.rgb *= 1.0 + .072*grain.y + .062*cloud;
      float h = world.y - 3.2 * step(3.1,world.y);
      float feather = max(.0008, fwidth(h));
      float upright = 1.0-smoothstep(.04,.09,abs(wn.y));
      if (world.x<6.51 && world.z < -7.01 && world.y>2.8) upright=0.;
      float base = (1.0-smoothstep(.069-feather,.069+feather,h))*step(.0,h)*upright;
      float reveal = 1.0-smoothstep(.001,.002+feather,abs(h-.071));
      diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.82,.75,.65),base*.9);
      diffuseColor.rgb *= 1.0 - upright*reveal*.40*min(1.,.004/feather);
      float lip = 1.0-smoothstep(.0006,.003+feather,abs(h-.066));
      diffuseColor.rgb *= 1.0+base*lip*.12*min(1.,.004/feather)-.15*base*(1.-smoothstep(0.,.012,h));
      roughnessFactor = mix(.85,.49,base);
      bump = grain.y*.00054 + cloud*.00063;`,
    stucco:`
      diffuseColor.rgb *= .96+.14*grain.x+.09*grain.y+.073*cloud;
      roughnessFactor=.86;
      bump=grain.x*.00081+grain.y*.00096+cloud*.00053;`,
    plaster:`
      diffuseColor.rgb *= 1.0+.068*grain.y+.05*cloud;
      roughnessFactor = .84;
      bump=grain.y*.00048;`,
    satin:`
      diffuseColor.rgb *= 1.0+.035*grain.x+.035*cloud;
      roughnessFactor=.53+grain.y*.095;
      bump=grain.y*.00019;`,
    wood:`
      // Use the very same grain as the albedo, including on moving fronts.
      diffuseColor.rgb *= 1.0+.036*grain.y+.10*(tone-.52);
      roughnessFactor=clamp(.55+.14*(tone-.44)+grain.y*.09,.38,.69);
      bump=(tone-.5)*.00095 + grain.y*.00012;`,
    stone:`
      diffuseColor.rgb *= 1.0+.045*grain.y+.054*cloud;
      roughnessFactor=.395+.12*grain.y+.06*cloud;
      bump=(tone-.5)*.00068+grain.y*.00029;`,
    tile:`
      vec2 face = abs(wn.y)>.7 ? world.xz : vec2(abs(wn.x)>.7 ? world.z:world.x,
                                                world.y-3.2*step(3.1,world.y));
      // A visual 60 cm module only, not part of the measuring geometry.
      vec2 seam = abs(fract(face/.60+.5)-.5)*.60;
      vec2 width = max(fwidth(face),vec2(.0006));
      vec2 grout = (1.0-smoothstep(vec2(.00075),.0014+width,seam))*min(vec2(1.),.003/width);
      float line = max(grout.x,grout.y);
      diffuseColor.rgb *= (1.0+.055*grain.y+.065*cloud)*(1.0-.37*line);
      roughnessFactor=.45+.12*grain.y+.25*line;
      bump=(tone-.5)*.00056+grain.y*.00029-line*.0009;`,
    cloth:`
      float weave = texture2D(fineDetail, coordFine*1.73).a-.5;
      diffuseColor.rgb *= 1.0+.14*weave+.11*grain.x+.09*cloud;
      roughnessFactor=.89+.12*grain.y;
      bump=.00068*weave+.00032*grain.x+.00042*(tone-.5);`,
    ceramic:`
      roughnessFactor=.21+.043*grain.y;
      bump=.000055*grain.y;`,
    metal:`
      roughnessFactor=clamp(roughnessFactor*.80+.055*grain.x,.15,.40);
      metalnessFactor=max(.79,metalnessFactor);
      bump=.000058*grain.y;`
  };

  function applySurface(shader,kind) {
    if (kind==='glass' || kind==='shower' || kind==='smoke') {
      // Transparent architectural panes and opaque appliance glass have
      // distinct grazing-angle responses. No transmission framebuffer.
      shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>',`
        float edgeLight = pow(1.-clamp(abs(dot(normal,normalize(vViewPosition))),0.,1.),3.);
        ${kind!=='smoke' ? `
          outgoingLight = vec3(.54,.67,.69)*(.40+.34*(1.-nightMode))
                        + totalSpecular*(.65+.38*edgeLight);
          diffuseColor.a = .062+.25*edgeLight+.055*nightMode;
          ${kind==='shower' ? `
            // The horizontal polished edges keep their height as the leaves fold.
            vec2 pos = (cameraPosition - vViewPosition * mat3(viewMatrix)).xy;
            float rim = min(pos.y-.037,2.027-pos.y);
            float bevel = 1.-smoothstep(.002,.004+fwidth(rim),rim);
            outgoingLight = mix(outgoingLight,vec3(.19,.32,.32),bevel);
            diffuseColor.a += .052+.39*bevel;
          ` : ''}
        ` : `
          outgoingLight += vec3(.043,.049,.053)*edgeLight;
        `}
        #include <opaque_fragment>`);
      return;
    }
    const detailCode = relief[kind];
    if (!detailCode) return;
    shader.uniforms.fineDetail=detail;
    shader.vertexShader='varying vec3 localFinish;\n'+shader.vertexShader.replace('#include <begin_vertex>',
      '#include <begin_vertex>\nlocalFinish=position;');
    shader.fragmentShader='varying vec3 localFinish; uniform sampler2D fineDetail;\n'+
      shader.fragmentShader.replace('#include <normal_fragment_maps>',`
        #include <normal_fragment_maps>
        {
          vec3 world = cameraPosition - vViewPosition * mat3(viewMatrix);
          vec3 wn = normal * mat3(viewMatrix);
          vec2 coordFine = (localFinish.xy + localFinish.z*vec2(.716,-.827))*3.7;
          vec4 grain = texture2D(fineDetail,coordFine)-.5;
          float cloud = texture2D(fineDetail,coordFine*.203).b-.5;
          float tone = .5;
          #ifdef USE_MAP
            tone = dot(sampledDiffuseColor.rgb,vec3(.299,.587,.114));
          #endif
          float bump=0.;
          ${detailCode}
          // Screen derivatives reuse the existing samples for relief.
          vec3 dx=-dFdx(vViewPosition), dy=-dFdy(vViewPosition);
          vec3 a=cross(dy,normal), b=cross(normal,dx);
          float det=dot(dx,a);
          vec3 grad=(a*dFdx(bump)+b*dFdy(bump))*sign(det);
          normal=normalize(normal-grad/max(abs(det),.00000001));
        }`);
    if (kind==='cloth') shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>',`
      float fuzz = pow(max(0.,1.0-abs(dot(normal,normalize(vViewPosition)))),3.0);
      outgoingLight += .115*fuzz*sqrt(max(vec3(0.),outgoingLight));
      #include <opaque_fragment>`);
  }

  function gardenShader(shader) {
    // Use the project's panorama. Bring the horizon down to eye level and
    // add a receding grass plane below it, in the original sphere draw.
    shader.uniforms.outsideNight=night;
    shader.uniforms.grassNoise=detail;
    shader.vertexShader='varying vec3 gardenPos;\n'+shader.vertexShader.replace('#include <begin_vertex>',
      '#include <begin_vertex>\ngardenPos=(modelMatrix*vec4(position,1.)).xyz;');
    shader.fragmentShader='uniform float outsideNight; uniform sampler2D grassNoise; varying vec3 gardenPos;\n'+
      shader.fragmentShader.replace('#include <map_fragment>',`
        vec3 ray = normalize(gardenPos-cameraPosition);
        // Anchor the tree belt to level ground instead of bending the lawn
        // around the viewer when walking out onto the terrace.
        float pitch = ray.y/max(.001,length(ray.xz));
        float elevation = .66 - .41*atan(pitch+(cameraPosition.y+.49)/14.);
        diffuseColor *= texture2D(map,vec2(vMapUv.x,clamp(elevation,.005,.995)));
        vec2 ground = cameraPosition.xz + ray.xz*(cameraPosition.y+.49)/max(.005,-ray.y);
        vec3 grass = texture2D(grassNoise,ground*vec2(.83,1.32)).rgb-.5;
        float broad = texture2D(grassNoise,ground*.081).b-.5;
        vec3 lawn = vec3(.219,.295,.093)*(1.+.36*grass.x+.27*grass.y+.37*grass.z+.58*broad);
        vec2 rim = max(max(vec2(5.3,-12.36)-ground,ground-vec2(11.,.32)),vec2(0.));
        lawn *= .56+.44*smoothstep(0.,2.4,length(rim));
        vec3 original = diffuseColor.rgb;
        vec3 trees = max(vec3(0.),original*vec3(.95,1.01,.96)-.018);
        vec3 sky = mix(trees, original*vec3(.86,.94,1.04),smoothstep(.02,.29,ray.y));
        vec3 landscape = mix(sky,lawn,smoothstep(.665,.81,elevation));
        vec3 dusk = landscape*vec3(.024,.040,.082) + vec3(.002,.004,.009);
        diffuseColor.rgb = mix(landscape,dusk,outsideNight);
      `);
  }

  function updateProfile(m,p) {
    // Three caches the previous program's sampler bindings per material.
    // Release the binding table when switching between 2D+volume and volume
    // shaders. The shared texture objects and the GLB meshes remain alive.
    m.dispose();
    m.onBeforeCompile = high ? p.enhance : p.original;
    m.customProgramCacheKey = high ? p.key : p.baseKey;
    if (p.kind==='glass' || p.kind==='shower') {
      m.depthWrite = high ? false : p.depth;
      m.forceSinglePass = high || p.single;
      m.roughness = high ? .13 : p.rough;
    }
    if (m.map && p.anisotropy) {
      m.map.anisotropy = high ? Math.min(4,api.renderer.capabilities.getMaxAnisotropy()) : p.anisotropy;
      m.map.needsUpdate=true;
    }
    m.needsUpdate=true;
  }

  function register(m,kind) {
    if (!kind || profiles.has(m)) return;
    const original=m.onBeforeCompile, baseKey=m.customProgramCacheKey;
    const signature=baseKey.call(m)+'-finish-'+kind;
    const profile={
      kind, original, baseKey, depth:m.depthWrite, single:m.forceSinglePass, rough:m.roughness,
      anisotropy:['wood','tile','stone','cloth'].includes(kind) ? m.map?.anisotropy : 0,
      key:()=>signature,
      enhance(shader,renderer){
        original.call(this,shader,renderer);
        if (kind==='garden') gardenShader(shader);
        else applySurface(shader,kind);
      }
    };
    profiles.set(m,profile);
    updateProfile(m,profile);
  }

  function prepare(roots) {
    if (!window.HOUSE_LIGHTING.ready) return;
    if (api.garden) register(api.garden.material,'garden');
    for (const root of roots) {
      root.traverse(mesh=>{
        if (!mesh.isMesh || !mesh.material.isMeshStandardMaterial) return;
        let node=mesh;
        while (node.parent && node.parent!==root) node=node.parent;
        const m=mesh.material;
        if (mirrors.has(mesh)) return;
        if (mirrorNames.test(m.name)) {
          const faces=window.HOUSE_REFLECTIONS.register(mesh,node);
          if (!faces) return;
          const silver=mesh.material;
          for (const part of faces) {
            const original=part===mesh?m:part.material;
            mirrors.set(part,{base:original,high:silver});
            part.material=high?silver:original;
          }
          return;
        }
        const kind=finish(m,node);
        if (!kind) return;
        // Separate wall tiles from stone countertops that share a GLB finish.
        if (kind==='tile' || kind==='wall') {
          mesh.material=m.clone();
          mesh.material.onBeforeCompile=m.onBeforeCompile;
          mesh.material.customProgramCacheKey=m.customProgramCacheKey;
        }
        register(mesh.material,kind);
      });
    }
  }

  function select(value) {
    high=value==='high';
    if (high && !detail.value) detail.value = detailMap();
    for (const button of buttons) button.setAttribute('aria-pressed',String(button.dataset.quality===value));
    for (const [m,p] of profiles) updateProfile(m,p);
    for (const [mesh,pair] of mirrors) mesh.material=pair[value];
    if (!high) {
      window.HOUSE_REFLECTIONS.release();
      detail.value?.dispose();
      detail.value=null;
    }
    api.markDirty();
  }

  function reflect() {
    const walk=window.HOUSE_WALK?.active;
    const landscape=api.garden;
    night.value=Number(document.body.classList.contains('night'));
    if (landscape && walk) {
      landscape.visible=high || !night.value;
      landscape.scale.y=high ? 18 : 35;
      landscape.position.y=high ? 1.45 : 3;
    }
    if (high && walk) window.HOUSE_REFLECTIONS.update(night.value);
    else window.HOUSE_REFLECTIONS.release();
  }
  buttons.forEach(button=>button.addEventListener('click',()=>{
    const next=button.dataset.quality;
    if ((next==='high')===high) return;
    select(next);
    try {localStorage.setItem(storage,next);} catch {}
  }));
  select(high?'high':'base');
  window.HOUSE_GRAPHICS={prepare,reflect,get quality(){return high?'high':'base';}};
})();
