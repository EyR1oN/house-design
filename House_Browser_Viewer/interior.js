// Small viewer-only additions. Plan coordinates below are in millimetres from
// the same datum as the survey. Keep the library GLBs and survey unchanged.
(() => {
  const a=window.VIEWER_TEST;
  const vector=()=>new a.Vector3();
  const tau=2*Math.PI;
  const ivory=0xe9e1d0, sage=0x798571, oak=0xb48355, clay=0xb46546,
    sand=0xc9b398, ink=0x373a3a, steel=0x969995, denim=0x546576;
  // Batch all small objects in a drawer or on one shelf into a single draw.
  class Batch {
    xyz=[]; colors=[]; uv=[]; indices=[];
    point(x,y,h,color,u=0,v=0,shade=1){
      this.xyz.push(x*.001,h*.001,-y*.001);
      this.uv.push(u,v);
      for(const shift of [16,8,0])this.colors.push(shade*Math.pow(((color>>shift)&255)/255,2.2));
      return this.xyz.length/3-1;
    }
    quad(p,q,r,s){this.indices.push(p,q,r,p,r,s);}
    box(x,y,h,w,d,t,c=ivory){
      const p=[];
      for(let k=0;k<8;k++)p.push([x+(k&1?w:-w)/2,y+(k&2?d:-d)/2,h+(k&4?t:0)]);
      for(const face of [[0,2,3,1],[4,5,7,6],[0,1,5,4],[3,2,6,7],[1,3,7,5],[2,0,4,6]]){
        this.quad(...face.map((k,i)=>this.point(...p[k],c,i===1||i===2?1:0,i>1?1:0,k&4?1:.84)));
      }
    }
    lathe(x,y,h,profile,c,n=16){
      let last;
      for(const [r,z] of profile){
        const row=[];
        for(let i=0;i<n;i++)row.push(this.point(x+r*Math.cos(tau*i/n),y+r*Math.sin(tau*i/n),h+z,c,0,0,z===0?.77:1));
        if(last)for(let i=0;i<n;i++){
          const j=(i+1)%n;
          this.quad(last[i],last[j],row[j],row[i]);
        }
        last=row;
      }
    }
    jar(x,y,h,r,t,c){
      this.lathe(x,y,h,[[0,0],[r-3,0],[r,4],[r,t-15],[r-5,t-9],[0,t-9]],c);
      this.lathe(x,y,h+t-9,[[r-2,0],[r-2,10],[r-5,12],[0,12]],oak);
      this.lathe(x,y,h+t*.32,[[r+.4,0],[r+.4,t*.32]],ivory);
    }
    stack(x,y,h,r,count,c){
      for(let i=0;i<count;i++)this.lathe(x,y,h+13*i,[[0,0],[r*.58,0],[r,23],[r,27],[r*.6,7],[0,7]],c,24);
    }
    mesh(material){
      const geom=new a.Geometry();
      for(const [key,arr,d] of [['position',this.xyz,3],['color',this.colors,3],['uv',this.uv,2]]){
        geom.setAttribute(key,new a.Attribute(new Float32Array(arr),d));
      }
      geom.setIndex(this.indices);
      geom.computeVertexNormals();
      const mesh=new a.Mesh(geom,material);
      mesh.userData.viewer_exterior_navigation='ignore';
      return mesh;
    }
  }

  function prepare(root,level){
    root.updateMatrixWorld(true);
    const get=id=>root.getObjectByName(id);
    const mats=new Map();
    root.traverse(o=>{if(o.material)mats.set(o.material.name,o.material)});
    const solid=mats.get('F69_oak').clone();
    solid.name='Interior ceramics and wood';
    solid.vertexColors=true;solid.color.setHex(0xffffff);
    solid.map=solid.normalMap=solid.roughnessMap=solid.metalnessMap=null;
    solid.metalness=.055;solid.roughness=.54;
    function place(parent,mesh,name,display){
      mesh.name=name;
      if(parent!==root){
        const inverse=parent.matrixWorld.clone().invert().multiply(root.matrixWorld);
        mesh.geometry.applyMatrix4(inverse);
      }
      mesh.userData.contents=display;
      if(display)mesh.visible=false;
      parent.add(mesh);
      return mesh;
    }
    function furnish(id,build,display){
      const parent=get(id);
      if(!parent){console.warn('Missing storage '+id);return;}
      const b=new Batch();
      build(b);
      place(parent,b.mesh(solid),'Stored_'+id,display);
    }
    if(level===1){
      ground(furnish,get);
      const books=new Batch();
      for(const [x,y,h,w,d,c] of [[8430,10160,445,191,258,clay],[8437,10153,470,176,240,sage]]){
        books.box(x,y,h,w,d,3,c);
        books.box(x,y,h+3,w-6,d-7,19,ivory);
        books.box(x,y,h+22,w,d,3,c);
        books.box(x-w/2+2,y,h+3,4,d,19,c);
        books.box(x,y+40,h+25,w*.58,16,1,sand);
      }
      books.lathe(8701,9988,445,[[0,0],[60,0],[91,36],[90,40],[84,40],[56,8],[0,8]],sage,32);
      const accent=place(root,books.mesh(solid),'LIB_Coffee_Accent');
      accent.userData.label_uk='Книги й кераміка';
      accent.userData.dining_stow=true;
    }
    else {upper(furnish);bathHooks(root,solid,mats);}
    windows(root,level,solid);
    curtains(root,level,solid,mats);
    trim(root,solid);
    window.HOUSE_YARD.prepare(root,level,Batch,solid);
    window.HOUSE_WORK.prepare(root,level,Batch);
    root.updateMatrixWorld(true);
  }

  function ground(furnish,get){
    // The rubber gasket and the drum stay in the case. Only the glazed
    // front and ring swing. Both hinges are on the left facing the column.
    for(const [machine,glass,hinge,label] of [
      ['Washer','Window',3.682,'Пральна машина'],['Dryer','Glass',3.702,'Сушарка']
    ]){
      for(const end of ['',glass]){
        const part=get('LIB_Laundry_'+machine+'_Door'+end+'_PREPARED');
        if(end)part.traverse(m=>{
          if(!m.isMesh)return;
          m.material=m.material.clone();
          m.material.color.setHex(0x647580);
          Object.assign(m.material,{transparent:true,opacity:.36,depthWrite:false});
        });
        Object.assign(part.userData,{label_uk:label,cabinet_group:machine,
          cabinet_motion:[9.708,hinge,0,0,1,0,-1.54]});
      }
    }
    // Separate the pull-out and its handle from the fixed carcass by
    // their position on the front, independent of GLB primitive order.
    const cabinet=get('LIB_Understair_Drawer_Cabinet'), basket=new a.Group();
    basket.name='LIB_Storage_Basket';
    Object.assign(basket.userData,{label_uk:'Висувний кошик · комора',cabinet_motion:[.235,0,0,0,0,0,0]});
    cabinet.parent.add(basket);
    for(const child of cabinet.children.slice()){
      const bounds=new a.Box3().setFromObject(child,true);
      if(bounds.max.x>5.825 && bounds.min.y>.07 && bounds.max.y<.65)basket.attach(child);
    }
    furnish('LIB_Kitchen_Oven_Housing_Shelf5',b=>{
      for(let i=0;i<3;i++){
        b.jar(8832+182*i,4423,2000,69,210-i*19,[clay,sage,ivory][i]);
        b.stack(8832+182*i,4423,2310,79,4,ivory);
      }
    },['LIB_F69_Tall']);
    const drawer=(id,build)=>furnish('LIB_F69_'+id,build,['LIB_F69_'+id]);
    for(const [id,x,y,h] of [['Bar02',7969,6937,740],['Bar12',8739,6937,740]]){
      drawer(id,b=>{
        for(let k=1;k<5;k++)b.box(x+134*k,y+206,h,7,406,53,oak);
        for(let i=0;i<5;i++)for(let j=0;j<2;j++){
          const u=x+35+134*i+59*j;
          b.box(u,y+155,h+3,14,215,10,i>2?oak:steel);
          if(i===0||i===3){
            for(let p=-1;p<=1;p++)b.box(u+p*13,y+295,h+3,6,70,7,steel);
            b.box(u,y+259,h+3,34,17,8,steel);
          }else if(i===1)b.box(u+8,y+299,h+3,30,138,5,steel);
          else b.lathe(u,y+282,h+3,[[0,0],[23,4],[25,10],[22,10],[0,4]],steel);
        }
      });
    }
    drawer('Bar00',b=>{
      b.lathe(8120,7145,146,[[0,0],[86,0],[86,62],[69,88],[68,161],[0,161]],sage,24);
      b.lathe(8120,7145,307,[[67,0],[69,10],[32,17],[27,30],[0,30]],ink);
      for(let j=0;j<3;j++)b.jar(8460,7010+127*j,146,50,163,[sand,clay,ivory][j]);
    });
    for(const [id,x,h] of [['Bar01',8305,448],['Bar10',9075,146]]){
      drawer(id,b=>{
        b.stack(x-159,7152,h,143,7,ivory);
        b.stack(x+144,7152,h,104,6,sage);
      });
    }
    drawer('Bar11',b=>{
      for(let k=0;k<3;k++)b.box(9045,7152,448+k*22,510-40*k,326-25*k,22,[oak,sand,oak][k]);
      b.box(9297,7152,492,125,95,22,oak);
    });
    drawer('Pan1',b=>{
      for(const y of [6355,6630]){
        b.lathe(9936,y,450,[[0,0],[91,0],[128,50],[125,51],[90,6],[0,6]],ink,28);
        b.box(10120,y,487,174,29,19,oak);
      }
    });
    drawer('Pan2',b=>{for(let i=0;i<6;i++)b.jar(9874,6240+99*i,736,39,81,[clay,sage,sand][i%3])});
    drawer('OvenBase',b=>{
      for(let i=0;i<3;i++){
        const h=149+34*i;
        b.box(9020,4360,h,462,314,5,ink);
        for(const sign of [-1,1]){
          b.box(9020+sign*229,4360,h,5,314,31,steel);
          b.box(9020,4360+sign*155,h,452,5,31,steel);
        }
      }
    });
    for(const [id,h] of [['Cold1',1077],['Cold0',173]]){
      furnish('LIB_F69_ColdLiner',b=>{
        for(let i=0;i<4;i++){
          const x=8120+i*128;
          if(h>800)b.jar(x,4260,h,47,152,[ivory,sage,clay,sand][i]);
          else {
            b.box(x,4170,h,118,266,83,sand);
            b.box(x,4170,h+83,121,268,12,sage);
          }
        }
      },['LIB_F69_'+id]);
    }
    furnish('LIB_F69_ColdCase',b=>{
      b.stack(8160,4270,2458,109,5,sand);b.stack(8460,4270,2458,111,6,ivory);
    },['LIB_F69_Cold2']);
    for(const [id,h] of [['Keys0',127],['Keys1',461]]){
      furnish('LIB_F70_'+id,b=>{
        for(const y of [1680,2000,2230]){
          b.box(5840,y,h,285,185,95,sand); b.box(5840,y,h+95,292,190,14,sage);
          b.box(5987,y,h+39,3,71,18,ink);
        }
      },['LIB_F70_'+id]);
    }
    furnish('LIB_F70_WardrobeCase1',b=>{
      for(const h of [409,744,1079,1414])for(let i=0;i<3;i++)
        b.box(5800,2620,h+i*51,328,274,51,[sand,ivory,sage][i]);
    },['LIB_F70_Wardrobe10']);
    furnish('LIB_F70_WCcase',b=>{
      for(let i=0;i<4;i++)b.jar(5780+103*i,6886,1792,39,125+i%2*40,i%2?sage:ivory);
    },['LIB_F70_WCfront']);
    for(const [i,h] of [1430,1730,2030].entries()){
      furnish('R11_Side_Pantry_Shelf_'+['142','172','202'][i],b=>{
        for(let j=0;j<4;j++)b.jar(8580+132*j,3654,h,50,144+24*(j%2),[clay,sage,sand][(i+j)%3]);
      },['Pantry0','Pantry1']);
    }
  }

  // The finished return opposite the upper vanity is at plan Y=7110.
  // Keep the hardware selectable separately from the hanging textile.
  function bathHooks(root,solid,mats){
    const rail=new Batch(), wall=7110, height=1450;
    for(const x of [9460,9780,10100]){
      // Revolve a stepped wall rosette, narrow neck and raised retaining lip.
      const start=rail.xyz.length;
      rail.lathe(x,0,0,[[24,0],[24,4],[22,6],[10,6],[8,9],[8,43],
        [10,46],[16,46],[17,48],[17,53],[15,55],[0,55]],0x323331,24);
      for(let i=start;i<rail.xyz.length;i+=3){
        const z=rail.xyz[i+2];
        rail.xyz[i+2]=rail.xyz[i+1]-wall*.001;
        rail.xyz[i+1]=height*.001-z;
      }
    }
    const metal=solid.clone();
    metal.metalness=.55;metal.roughness=.37;
    const hooks=rail.mesh(metal);
    hooks.name='LIB_Upper_Bath_Hooks';
    hooks.userData.label_uk='Гачки для рушників';
    root.add(hooks);
    const cloth=new Batch(),cols=40;
    const rows=[0,.024,.08,.18,.32,.55,.82,.92,.93,.96,.975,.99,1];
    for(const [r,t] of rows.entries())for(let i=0;i<=cols;i++){
      const u=i/cols*2-1;
      const phase=u*11+.42*Math.sin(t*5+u*3);
      const fold=Math.sin(phase)+.32*Math.sin(2*phase);
      const x=9460+u*(12+125*(1-Math.exp(-4*t)))+t*7;
      const y=wall-32-t*10+fold*(2+14*Math.sqrt(t));
      const h=1459-605*t-69*u*u*(1-t)-t*(18*Math.cos(4*u)+10*fold);
      const k=cloth.point(x,y,h,r===8||r===10?0xece1c5:0x939874,(u+1)/2,t,.85+.14*Math.cos(phase));
      if(i&&r)cloth.quad(k-cols-2,k-cols-1,k,k-1);
    }
    const fabric=mats.get('F69_oat').clone();
    fabric.vertexColors=true;fabric.side=2;
    const towel=cloth.mesh(fabric);
    towel.name='LIB_Upper_Bath_Hand_Towel';
    towel.userData.label_uk='Рушник на гачку';
    root.add(towel);
  }

  function upper(furnish){
    function inside(id,build){
      const key='LIB_F74_'+id;
      furnish(key,build,[key]);
    }
    for(const [name,x,y] of [['ChildNight',5704,425],['NightA',11194,8780],['NightB',11194,11320]]){
      inside(name+'Box',b=>{
        b.box(x,y,313,188,136,19,clay);
        b.box(x,y,332,154,114,22,ivory);
        b.box(x,y,354,155,115,4,sage);
      });
    }
    for(let row=0;row<2;row++)for(let col=0;col<2;col++){
      inside('Print'+col+row,b=>{
        const h=154+row*364;
        for(let i=0;i<2;i++){
          const y=3500-690*col+301*i;
          for(const offset of [0,67])b.lathe(11085,y,h+offset,[[30,0],[118,0],[118,6],[30,6],[30,0]],ink,24);
          b.lathe(11085,y,h+6,[[30,0],[102,0],[102,61],[30,61],[30,0]],[clay,sage,ivory,denim][col*2+row],24);
        }
      });
      inside('Gym'+col+row,b=>{
        for(let i=0;i<3;i++)b.box(8688,3080+580*col,154+row*276+i*43,201,380,43,[ivory,sage,sand][i]);
      });
      inside('Closet'+col+row,b=>{
        for(let j=0;j<4;j++)b.box(6180+191*j,4645+2030*col,99+row*258,159,297,103,[denim,ivory,sage,sand][j]);
      });
    }
    for(let i=0;i<2;i++){
      inside('Basin'+i,b=>{
        for(let j=0;j<3;j++)b.jar(9460,5694+106*j,376+177*i,39,93,[sage,ivory,sand][j]);
        for(let j=0;j<2;j++)b.box(9960,5775,376+177*i+j*42,195,274,42,j?sand:ivory);
      });
      inside('West'+i,b=>{
        for(let j=0;j<3;j++)for(let k=0;k<3;k++)b.box(5770,5410+j*250,106+i*262+k*48,292,201,48,[ivory,sage,denim][k]);
      });
      for(let j=0;j<3;j++){
        const key='Vanity74_'+i+'_'+j;
        furnish('R12_Vanity_Drawer_Base_'+i+'_'+j,b=>{
          for(let k=0;k<3;k++)b.jar(6770+k*84,10845+i*800,100+j*210,34,90,[sand,ivory,clay][k]);
        },[key]);
      }
    }
  }

  function windows(root,level,solid){
    const group=root.getObjectByName('PART_R_L'+level+'_WINDOWS');
    const glass=group.children.find(o=>o.material?.name==='WEB_glass');
    const geom=glass.geometry, pos=geom.attributes.position;
    const local=root.matrixWorld.clone().invert().multiply(glass.matrixWorld);
    const indices=geom.index?.array || Array.from({length:pos.count},(_,i)=>i);
    const fixed=[];
    for(let k=0;k<indices.length;k+=36){
      const ids=Array.from(indices.slice(k,k+36));
      const bounds=new a.Box3();
      for(const i of ids)bounds.expandByPoint(vector().fromBufferAttribute(pos,i).applyMatrix4(local));
      const {min,max}=bounds;
      const side=max.x-min.x<.03, front=min.z>-.1;
      // Retain the stairwell and the fixed lights beside glazed doors.
      if((!front && !side) || (side && min.y<.5)){fixed.push(...ids);continue;}
      const x=(min.x+max.x)*500, y=-(min.z+max.z)*500;
      const w=(side?max.z-min.z:max.x-min.x)*1000,h=(max.y-min.y)*1000;
      const bottom=min.y*1000, tilt=Math.asin(Math.min(.135,132/h));
      const leaf=new a.Group(), frame=new Batch(),pane=new Batch();
      const label=side?(level===1?'Кухня':'Ванна'):(level===1?'Передпокій':'Дитяча');
      leaf.name='LIB_Sash_'+level+'_'+k/36;
      leaf.userData={label_uk:'Вікно · '+label,sash:true,viewer_fixed_finish:true,
        cabinet_motion:[x/1000,y/1000,min.y,side?0:1,0,side?1:0,side?tilt:-tilt]};
      const box=(b,u,v,z,du,dv,dz,c)=>b.box(x+(side?v:u),y+(side?u:v),bottom+z,
         side?dv:du,side?du:dv,dz,c);
      box(pane,0,0,18,w-36,14,h-36,ivory);
      const walnut=0x473a34;
      for(const s of [-1,1]){
        box(frame,(w/2-9)*s,0,0,18,48,h,walnut);
        box(frame,0,0,s<0?0:h-18,w-36,48,18,walnut);
      }
      const at=Math.min(h*.5,1070);
      const u=(k%72?-1:1)*(w/2-10);
      box(frame,u,side?-29:29,at-26,22,12,52,ink);
      box(frame,u,side?-45:45,at-9,15,32,18,steel);
      box(frame,u,side?-59:59,at-89,15,15,101,ink);
      const glazed=pane.mesh(glass.material),trim=frame.mesh(solid);
      for(const m of [glazed,trim]){
        m.userData.viewer_clip_with_walls=true;
        m.userData.viewer_fixed_finish=true;
        leaf.add(m);
      }
      root.add(leaf);
    }
    // Leave the original combined pane geometry out of both picking and rendering.
    const remainder=geom.clone();
    remainder.setIndex(fixed);
    glass.geometry=remainder;
  }

  const tracks=[
    // Floor, room, start/end, track position, drop, crossing door, pull-in.
    [1,'Вітальня',6840,9350,11747,2860,'TerraceDoor',310],
    [2,'Спальня',7600,10480,11760,2660,'BalconyREAR',292],
    [2,'Кабінет',235,2400,10364,2660,'BalconyFRONT',205],
    [2,'Дитяча',5860,8030,225,2660,null,202]
  ];
  function curtains(root,level,solid,mats){
    for(const n of root.children.slice()){
      if(/^LIB_(F70_(Drape|CurtainRail)|Curtain_Bedroom|Office_Curtain)/.test(n.name))root.remove(n);
    }
    tracks.forEach(([floor,label,start,end,offset,height,door,stack],index)=>{
      if(level!==floor)return;
      const side=index===2,id='Curtain_'+index;
      const rail=new Batch(),mid=(start+end)/2;
      rail.box(side?offset:mid,side?mid:offset,height-3,side?39:end-start+22,side?end-start+22:39,
        (level===1?2890:2690)-height,ivory);
      rail.box(side?offset:mid,side?mid:offset,height-6,side?13:end-start,side?end-start:13,4,ink);
      const bar=rail.mesh(solid);
      bar.name='LIB_Track_'+index;bar.userData.label_uk='Карниз · '+label;
      root.add(bar);
      const linen=mats.get('F69_oat').clone();
      linen.vertexColors=true;linen.side=2;
      for(const direction of (index===0?[-1]:[1,-1])){
        const length=(end-start)/(index===0?1:2);
        const b=new Batch(),steps=Math.round(length/103)*10;
        const levels=[22,29,65,height*.33,height*.65,height-72,height-54,height-9];
        for(let i=0;i<=steps;i++){
          const u=i/steps,t=u*length,angle=i*tau/10;
          for(const [j,h] of levels.entries()){
            const drape=1-h/height;
            const phase=angle+.28*drape*Math.sin(angle*.17);
            const fold=Math.sin(phase)*(30+7*drape)+4*Math.sin(phase*2);
            const tint=(.86+.14*Math.cos(phase))*(j===1||j===5?.85:1);
            const k=b.point(side?fold:t,side?t:fold,h+drape**5*3*Math.sin(angle*.5),
              index===3?0xd1dfc9:0xfffaf6,t/1000,h/1000,tint);
            if(i&&j)b.quad(k-levels.length-1,k-1,k,k-levels.length);
          }
        }
        const panel=b.mesh(linen);
        panel.name='LIB_Drape_'+index+'_'+(direction>0?'A':'B');
        const anchor=direction>0?start:end;
        panel.position.set((side?offset:anchor)/1000,0,-(side?anchor:offset)/1000);
        panel.userData={...panel.userData,label_uk:'Штори · '+label,cabinet_group:id,
          curtain:index,door,side,stack:direction*stack/length,extended:direction,
          cabinet_motion:[0,0,0,0,0,0,0]};
        panel.scale[side?'z':'x']=panel.userData.stack;
        root.add(panel);
      }
    });
  }

  function trim(root,solid){
    const joints=new Batch();
    for(const frame of root.children){
      if(!/^LIB_Door_.*_Frame$/.test(frame.name))continue;
      const bounds=new a.Box3().setFromObject(frame,true);
      const center=root.worldToLocal(bounds.getCenter(vector())),size=bounds.getSize(vector());
      const wide=size.x>size.z;
      const w=1000*Math.max(size.x,size.z),depth=1000*Math.min(size.x,size.z);
      const bead=(s,h,length,height)=>joints.box(center.x*1000+(wide?s:0),-center.z*1000+(wide?0:s),h,
        wide?length:depth+1.4,wide?depth+1.4:length,height,0x604735);
      for(const sign of [-1,1])bead(sign*(w/2-14),1,3,2095);
      bead(0,2096,w-25,3);
    }
    const reveals=joints.mesh(solid);
    reveals.name='LIB_Door_Reveals';
    reveals.userData.viewer_fixed_finish=true;
    reveals.userData.viewer_clip_with_walls=true;
    reveals.raycast=()=>{};
    root.add(reveals);
    // A shared feathered contact strip follows each moving passage leaf.
    const width=64,pixels=new Uint8Array(width*width*4);
    for(let y=0;y<width;y++)for(let x=0;x<width;x++){
      const u=x/31.5-1,v=y/31.5-1;
      const edge=Math.max(0,Math.abs(u)-.79);
      pixels.set([255,255,255,Math.round(93*Math.exp(-v*v*4.8-edge*edge*92))],4*(y*width+x));
    }
    const map=new a.DataTexture(pixels,width,width);
    map.minFilter=map.magFilter=1006;map.needsUpdate=true;
    const mat=new a.HighlightMaterial({transparent:true,map,color:0x433425,depthWrite:false,side:2});
    for(const leaf of root.children){
      if(!leaf.name.startsWith('LIB_Door_') || !leaf.name.endsWith('_Leaf') || leaf.userData.cabinet_group)continue;
      const rect=new a.Box3().setFromObject(leaf,true);
      const center=rect.getCenter(vector()),size=rect.getSize(vector());
      root.worldToLocal(center);
      const b=new Batch(),wide=size.x>size.z;
      const w=wide?size.x/2+.069:.099,d=wide?.099:size.z/2+.069;
      const x=center.x,y=-center.z;
      for(const [u,v] of [[0,0],[1,0],[1,1],[0,1]]){
        b.point((x+(u*2-1)*w)*1000,(y+(v*2-1)*d)*1000,5,ivory,wide?u:v,wide?v:u);
      }
      b.quad(0,1,2,3);
      const strip=b.mesh(mat);
      strip.name='Contact_'+leaf.name;
      strip.userData.contactLeaf=leaf.name;
      strip.raycast=()=>{};
      strip.userData.viewer_fixed_finish=true;
      root.add(strip);
    }
  }
  window.HOUSE_INTERIOR={prepare};
})();
