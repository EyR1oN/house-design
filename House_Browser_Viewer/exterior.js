// Concept landscape, independent of the surveyed building and electrical catalogue.
// Coordinates use the same plan millimetres as interior.js.
(() => {
  const lights={value:new Float32Array(4)};
  const fixtures=['L1_103','L1_104','L2_127','L2_130'];
  function sync(enabled){lights.value.set(fixtures.map(id=>Number(enabled(id))))}
  function shade(shader){
    shader.uniforms.outdoorOn=lights;
    shader.fragmentShader='uniform vec4 outdoorOn;\n'+shader.fragmentShader.replace('vec3 lit = totalDiffuse',`
      // Restrict each pool to the exterior face and landing on its own storey.
      vec3 pExt=roomPosition;
      vec3 deltaExt=pExt.y<2.82
        ? (pExt.z > -6. ? pExt-vec3(8.968,2.50,-1.42) : pExt-vec3(6.68,1.87,-12.45))
        : (pExt.z > -6. ? pExt-vec3(11.37,5.17,-1.93) : pExt-vec3(10.376,5.17,-12.45));
      float powerExt=pExt.y<2.82 ? (pExt.z > -6. ? outdoorOn.x : outdoorOn.y)
                                    : (pExt.z > -6. ? outdoorOn.w : outdoorOn.z);
      float rExt=dot(deltaExt,deltaExt);
      float poolExt=powerExt*(1.-smoothstep(5.,16.,rExt))/(.36+rExt);
      poolExt*=.21+.79*(1.-smoothstep(-.18,.88,deltaExt.y));
      float lowExt=smoothstep(-.51,.40,pExt.y);
      float upExt=clamp(.5+.5*roomNormal.y,0.,1.);
      float sunExt=max(dot(roomNormal,normalize(vec3(.41,.52,-.88))),0.);
      float shelterExt=1.-.34*float(pExt.y<2.83 && (pExt.z> -2.18 || (pExt.z< -12.3 && pExt.x>7.38 && pExt.x<10.60)));
      ambient=mix(.68,1.,lowExt)*(.86+.14*upExt);
      // Contact at the plinth, with the open forecourt outside the porch shade.
      vec2 edgeExt=max(max(vec2(5.3,-12.36)-pExt.xz,pExt.xz-vec2(10.94,.337)),vec2(0));
      float wallDist=length(edgeExt);
      ambient*=mix(.62+.38*smoothstep(.0,1.35,wallDist),1.,lowExt);
      // Soft contact on the paving, without adding a shadow map or extra passes.
      vec2 carEdge=abs(pExt.xz-vec2(13.10,-3.2315))-vec2(.68,1.94);
      float underCar=1.-smoothstep(.03,.53,length(max(carEdge,vec2(0.))));
      float fenceEdge=min(15.16-pExt.x,min(pExt.z+16.06,3.53-pExt.z));
      ambient*=mix((1.-.69*underCar)*(.68+.32*smoothstep(0.,.43,fenceEdge)),1.,smoothstep(-.475,-.435,pExt.y));
      shelterExt=mix(max(shelterExt,smoothstep(.65,1.8,wallDist)),shelterExt,lowExt);
      day=(vec3(.81,.87,.96)+sunExt*vec3(.66,.54,.39))*shelterExt;
      evening=vec3(.062,.101,.19)*(.62+.68*upExt);
      vec3 warmExt=vec3(2.8,1.74,.82)*poolExt*(1.-electricalMode);
      day+=warmExt*.25;
      evening+=warmExt;
      vec3 lit = totalDiffuse`);
  }

  // Tileable linear-colour textures, including the joints. Two ground meshes
  // use a constant triangle count regardless of the number of blocks.
  function cover(mesh,paved,random){
    const api=window.VIEWER_TEST;
    const w=paved?768:384,h=384;
    const pixels=new Uint8Array(w*h*4);
    function field(n){
      const grid=Array.from({length:n*n},()=>random()-.5);
      const at=(x,y)=>grid[(y%n)*n+x%n];
      return (x,y)=>{
        const u=x*n/w,v=y*n/h,i=Math.floor(u),j=Math.floor(v);
        const row=k=>at(i,k)*(i+1-u)+at(i+1,k)*(u-i);
        return row(j)*(j+1-v)+row(j+1)*(v-j);
      };
    }
    const patches=field(6),tufts=field(39),blades=field(149);
    const stones=Array.from({length:64},()=>.86+random()*.25);
    const tone=paved?[127,117,101]:[49,74,22];
    for(let y=0,i=0;y<h;y++)for(let x=0;x<w;x++){
      let v;
      if(paved){
        const row=Math.floor(y/48),u=(x+48*(row%2))%w;
        const seam=Math.min(u%96,95-u%96,y%48,47-y%48);
        v=stones[row*8+Math.floor(u/96)]*(.94+.12*random());
        if(seam===0)v*=.48;
        else if(seam===1)v*=1.08;
      }else{
        v=.55+.90*random()+.23*patches(x,y)+.31*tufts(x,y)+.4*blades(x,y);
      }
      for(const c of tone)pixels[i++]=Math.round(c*v);
      pixels[i++]=255;
    }
    const map=new api.DataTexture(pixels,w,h);
    map.wrapS=map.wrapT=1000;
    map.generateMipmaps=true;
    map.minFilter=1008;
    map.magFilter=1006;
    map.anisotropy=2;
    map.needsUpdate=true;
    const {uv,position}=mesh.geometry.attributes;
    for(let i=0;i<uv.count;i++)
      uv.setXY(i,(position.getX(i)-5.3)/(paved?2.4:1.78),(-position.getZ(i)-6.1)/(paved?1.2:1.54));
    uv.needsUpdate=true;
    const mat=mesh.material=mesh.material.clone();
    mat.name=paved?'Yard greige paving':'Yard grass';
    mat.userData.outside=true;
    mat.color.setHex(0xffffff);
    mat.map=map;
    mat.normalMap=mat.roughnessMap=mat.metalnessMap=null;
    mat.roughness=.94;
    mat.metalness=0;
  }

  function prepare(root,level,Batch,solid){
    let seed=107+level;
    const random=()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296);
    // Share facade finishes within a floor without touching any indoor material.
    // The proposed finish supersedes the approach tiles. Keep stair geometry.
    for(const id of ['Entry_Approach_Pavers','Entry_Side_Path','Entry_Paved_Approach',
                     'Terrace_Approach','Terrace_Approach_Tile']){
      root.getObjectByName('R30_'+id)?.removeFromParent();
    }
    const skins=new Map();
    for(const part of root.children){
      if(part.name==='LIB_Yard_Walk'||part.name==='LIB_Yard_Lawn'){
        cover(part,part.name==='LIB_Yard_Walk',random);
        continue;
      }
      if(!/^(R_L[12]_FACADE_|R30_|R_L1_ENTRY_COLUMN|LIB_Yard_)/.test(part.name))continue;
      part.traverse(m=>{
        const mat=m.material;
        if(!mat?.isMeshStandardMaterial)return;
        if(!skins.has(mat)){
          const ext=mat.clone();
          ext.userData.outside=true;
          if(/GOBI/.test(mat.name))ext.color.setHex(0xe7dfd1);
          if(/ICELAND/.test(mat.name))ext.color.setHex(0xc2b39f);
          if(/DIAMOND/.test(mat.name))ext.color.setHex(0x625c55);
          skins.set(mat,ext);
        }
        m.material=skins.get(mat);
      });
    }
    const finish=solid.clone();
    finish.userData.outside=true;finish.side=2;finish.roughness=.82;
    const add=(b,id,label,nav='ignore')=>{
      const mesh=b.mesh(finish);
      mesh.name='LIB_Yard_'+id;
      Object.assign(mesh.userData,{viewer_exterior_navigation:nav,label_uk:label,proposal:true});
      root.add(mesh);
      return mesh;
    };
    if(level!==2)return;
    // One folded ribbon per blade. Keep groups local for view culling.
    function tuft(b,x,y,h,r,t,count){
      for(let j=0;j<count;j++){
        const a=j*2.4,dx=Math.cos(a),dy=Math.sin(a),w=5+random()*11;
        const reach=r*(.25+random()*.75),rise=t*(1.1-reach/r*.6+random()*.18);
        const c=[0x536546,0x96a062,0x858851,0x5a7351,0xb3a569][j%5];
        let prev;
        for(const f of [0,.44,.77,1]){
          const d=reach*(.22+.78*f*f),z=h+rise*(1.55*f-.55*f*f);
          const k=w*(1-f*f*.97);
          const i=b.point(x+dx*d-dy*k,y+dy*d+dx*k,z,c,0,0,.41+f*.59);
          b.point(x+dx*d+dy*k,y+dy*d-dx*k,z,c,0,0,.48+f*.50);
          if(prev!==undefined)b.quad(prev,prev+1,i+1,i);
          prev=i;
        }
        if(j%6===0){
          const u=x+dx*reach,v=y+dy*reach;
          b.lathe(u,v,h+rise-8,[[3,0],[14,37],[8,83],[0,104]],j%4?0xa298b7:0xd5c799,5);
        }
      }
    }
    function planter(id,x,y,h,r,label){
      const b=new Batch();
      b.lathe(x,y,h,[[0,0],[r*.73,0],[r*.76,12],[r,305],[r-4,311],[r-16,311],[r-20,283]],0x756458,24);
      b.lathe(x,y,h+283,[[r-19,0],[0,0]],0x4b4133);
      tuft(b,x,y,h+282,r*1.32,415,110);
      add(b,id,label,'obstacle');
    }
    planter('Front',11552,1400,-19,149,'Кашпо · балкон кабінету');
    planter('Rear',7675,12980,-19,154,'Кашпо · балкон спальні');
  }
  window.HOUSE_YARD={prepare,shade,sync,lights};
})();
