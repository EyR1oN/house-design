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
      vec2 footprint=max(abs(pExt.xz-vec2(11.03,.73))-vec2(.55,.15),vec2(0));
      float seatShade=(1.-smoothstep(.0,.34,length(footprint)))*(1.-smoothstep(-.48,-.22,pExt.y));
      float upExt=clamp(.5+.5*roomNormal.y,0.,1.);
      float sunExt=max(dot(roomNormal,normalize(vec3(.41,.52,-.88))),0.);
      float shelterExt=1.-.34*float(pExt.y<2.83 && (pExt.z> -2.18 || (pExt.z< -12.3 && pExt.x>7.38 && pExt.x<10.60)));
      ambient=mix(.68,1.,lowExt)*(.86+.14*upExt);
      ambient*=1.-.42*seatShade;
      day=(vec3(.81,.87,.96)+sunExt*vec3(.66,.54,.39))*shelterExt;
      evening=vec3(.062,.101,.19)*(.62+.68*upExt);
      vec3 warmExt=vec3(2.8,1.74,.82)*poolExt*(1.-electricalMode);
      day+=warmExt*.25;
      evening+=warmExt;
      vec3 lit = totalDiffuse`);
  }

  function prepare(root,level,Batch,solid){
    let seed=107+level;
    const random=()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296);
    const tau=Math.PI*2;
    // Share facade finishes within a floor without touching any indoor material.
    const skins=new Map();
    for(const part of root.children){
      if(!/^(R_L[12]_FACADE_|R30_|R_L1_ENTRY_COLUMN)/.test(part.name))continue;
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
    // One folded ribbon per blade. Keep groups local for view culling.
    function tuft(b,x,y,h,r,t,count,flower=false,detail=null){
      for(let j=0;j<count;j++){
        const start=b.indices.length;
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
        if(flower && j%6===0){
          const u=x+dx*reach,v=y+dy*reach;
          b.lathe(u,v,h+rise-8,[[3,0],[14,37],[8,83],[0,104]],j%4?0xa298b7:0xd5c799,5);
        }
        if(detail && j>=Math.ceil(count*.24))detail.push(...b.indices.splice(start));
      }
    }
    function planter(id,x,y,h,r,label){
      const b=new Batch();
      b.lathe(x,y,h,[[0,0],[r*.73,0],[r*.76,12],[r,305],[r-4,311],[r-16,311],[r-20,283]],0x756458,24);
      b.lathe(x,y,h+283,[[r-19,0],[0,0]],0x4b4133);
      tuft(b,x,y,h+282,r*1.32,415,110,true);
      add(b,id,label,'obstacle');
    }
    if(level===2){
      planter('Front',11552,1400,-19,149,'Кашпо · балкон кабінету');
      planter('Rear',7675,12980,-19,154,'Кашпо · балкон спальні');
      return;
    }
    planter('Terrace',6860,13250,-20,158,'Кашпо · тераса');
    const path=new Batch();
    // A continuous walking surface under the recessed paver joints.
    const run=(x0,x1,y0,y1,nx,ny)=>{
      const w=(x1-x0)/nx,d=(y1-y0)/ny;
      path.box((x0+x1)/2,(y0+y1)/2,-518,x1-x0,y1-y0,34,0x786f63);
      for(let i=0;i<nx;i++)for(let j=0;j<ny;j++)
        path.box(x0+(i+.5)*w,y0+(j+.5)*d,-485,w-6,d-6,5,[0xb6ae9f,0xc2b9a7,0xbdb4a5,0xb1ac9f][Math.floor(random()*4)]);
    };
    run(11870,13100,-1100,13560,2,23);
    run(10790,11870,12400,13560,2,2);
    run(8780,10100,-3080,-1100,2,3);
    add(path,'Walk','Садова доріжка · ескіз','surface');
    function bed(id,x,y,stepX,stepY,count){
      const detail=[],stones=[];
      const b=new Batch(),w=stepX?stepX*count:685,d=stepY?stepY*count:685;
      const u=x+stepX*(count-1)/2,v=y+stepY*(count-1)/2;
      b.box(u,v,-512,w,d,63,0x605746);
      for(const sign of [-1,1]){
        b.box(u+sign*w/2,v,-490,16,d,58,0x514e48);
        b.box(u,v+sign*d/2,-490,w,16,58,0x514e48);
      }
      for(let i=0;i<count;i++){
        const a=x+stepX*i,c=y+stepY*i;
        tuft(b,a+random()*100-50,c+random()*100-50,-450,280,350+random()*315,74,i%2===0,detail);
        // Offset smaller tussocks and ground cover so a border has depth
        // from eye level as well as from a balcony.
        for(const s of [-1,1]){
          const px=a+s*175,py=c-s*157;
          tuft(b,px,py,-450,143,157+random()*110,23,false,detail);
          for(let j=0;j<15;j++){
            const angle=j*2.4,dx=Math.cos(angle),dy=Math.sin(angle);
            const reach=65+random()*76,z=-423+random()*86;
            const k=b.point(px,py,-447,0x465137);
            b.point(px+dx*reach*.53-dy*26,py+dy*reach*.53+dx*26,z,0x829156);
            b.point(px+dx*reach,py+dy*reach,z-17,0x9fa270);
            b.point(px+dx*reach*.53+dy*26,py+dy*reach*.53-dx*26,z-14,0x718551);
            b.quad(k,k+1,k+2,k+3);
          }
        }
        const start=b.indices.length;
        for(let j=0;j<9;j++){
          const k=22+random()*43;
          b.lathe(a+random()*488-244,c+random()*480-240,-454,[[k,0],[k*.9,17],[k*.54,29],[0,33]],
            [0xa1917b,0xd1c7ae,0x817a6d][j%3],6);
        }
        stones.push(...b.indices.splice(start));
      }
      // Prefix ranges of one static index buffer. No additional draw calls,
      // geometry swaps or allocations while moving between the house and garden.
      const far=b.indices.length,mid=far+detail.length;
      b.indices=b.indices.concat(detail,stones);
      const m=add(b,id,'Злаки та камінь · ескіз');
      m.onBeforeRender=(_renderer,_scene,camera,geometry)=>{
        const p=camera.position;
        const dx=Math.max(0,Math.abs(p.x-u*.001)-w*.0005);
        const dz=Math.max(0,Math.abs(p.z+v*.001)-d*.0005);
        const d2=dx*dx+dz*dz+(p.y+.24)**2;
        geometry.setDrawRange(0,d2>24?far:d2>13?mid:geometry.index.count);
      };
    }
    bed('Entry',5800,-893,595,0,5);
    bed('Side',11405,2720,0,597,16);
    bed('Border',13530,-655,0,590,9);
    bed('Back',6250,14100,606,0,7);
    // Slatted timber bench beside the entry, clear of the steps.
    const bench=new Batch();
    for(let i=0;i<5;i++)bench.box(11060,-629-83*i,-55,1220,75,38,0xa16d45);
    for(const x of [10580,11540]){
      for(const y of [-655,-935])bench.box(x,y,-479,43,43,394,0x3e3c39);
      bench.box(x,-795,-85,45,375,30,0x3e3c39);
    }
    add(bench,'Seat','Лавка біля входу · ескіз','obstacle');
  }
  window.HOUSE_YARD={prepare,shade,sync,lights};
})();