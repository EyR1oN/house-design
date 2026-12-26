  // Catalogue coordinates are in Blender XY, millimetres. The viewer uses
  // Y for elevation and translates the upper model by 3.2 metres.
  const alongY = w => 'EW'.includes(w.face);
  const base = f => (f-1)*3200;
  const V = (w,u,h,d=w.plane) => vector().set(alongY(w)?d:u,base(w.floor)+h,alongY(w)?-u:-d).multiplyScalar(.001);
  const station = (w,p) => 1000*(alongY(w)?-p.z:p.x);
  const depth = (w,p) => 1000*(alongY(w)?p.x:-p.z);
  const sides = {N:-1,S:1,W:-1,E:1};
  const coordSign = w => alongY(w)?sides[w.face]:-sides[w.face];
  const ids = new Map(walls.flatMap(w=>w.points.map(t=>[t.id,{w,t}])));
  const electricalNode = name => ids.get(name.match(/^E\d_\d+_(?:SOCKET|SWITCH|PANEL|HOB_CONNECTION|FAN_POINT)/)?.[0]);
  const objects = /^(?:LIB_|Kitchen_|R15_|Wardrobe_Slider_|R9_Tower_|R11_Side_|R12_(?:Vanity_|Round_Mirror_)|R7_(?:Gas_Boiler|Boiler_)|R\d+_(?:Kitchen|Dining|Laundry|Office|Hood))/;
  const structure = /^(?:Walls|R7_TV_Continuous_Plaster|Bath_Wall_Cladding)/;
  const frames = /^(?:PART_R_L\d_(?:WINDOWS|DOORS)|LIB_Door_|.*(?:Sill|Glazing|Glazed))/i;
  const floors = /^(?:PART_R_L\d_FLOOR|R18_Ceiling)/;
  const mm = n => Math.round(1000*Math.abs(n));
  const lights=__LIGHT_POINTS__;
  const lampByKey=new Map(lights.map(p=>[p.mesh || p.id,p]));
  const indoor=w=>!['Фасад','Балкони'].includes(w.room);
  function lampPoint(node) {
    const key=node.userData.point_id || node.name.match(/^(?:LIB_Flush_)?(L[12]_\d+)/)?.[1];
    return lampByKey.get(key || node.name);
  }
  // Open-ring fixtures have air between the diffuser and mounting plate.
  // Select the whole fixture through these gaps, but never through a nearer surface.
  function ceilingHit(query,limit) {
    let best=null;
    for(const floor of [1,2]) {
      const root=api.models[floor];
      if(!root?.visible || root.parent!==api.scene)continue;
      const boxes=new Map();
      for(const child of root.children) {
        if(!child.visible)continue;
        const lamp=lampPoint(child);
        if(lamp?.face!=='CEILING_OR_FIXTURE')continue;
        if(!boxes.has(lamp))boxes.set(lamp,new api.Box3());
        boxes.get(lamp).expandByObject(child);
      }
      for(const [lamp,box] of boxes) {
        const p=query.ray.intersectBox(box,vector());
        if(!p)continue;
        const distance=p.distanceTo(query.ray.origin);
        if(distance>=query.near && distance<limit) {
          limit=distance;
          best={lamp};
        }
      }
    }
    return best;
  }
  function lampAt(node,group,floor) {
    const p=lampPoint(node);
    if(p && p.floor===floor) {
      if(p.face==='CEILING_OR_FIXTURE')return {lamp:p};
      const u='EW'.includes(p.face)?p.y:p.x, d='EW'.includes(p.face)?p.x:p.y;
      const w=group.find(w=>w.face===p.face && Math.abs(w.plane-d)<2 && u>=w.a && u<=w.b);
      if(w)return {w,t:{...p,u,depth:d,kind:'SCONCE'}};
      // The porch is recessed from the side facade. Its own jambs are
      // the useful references, rather than the ends of the inside wall.
      const entry=group.flatMap(w=>w.openings).find(o=>o.id==='L1_ENTRY_DOOR');
      if(p.id==='L1_103' && entry)return {lamp:p,entry};
    }
    const portable=/^LIB_(Office|Child)_Task_Lamp/.test(node.name);
    const led=/^(R3_LED_|R15_Hood_Underside_Light_)/.test(node.name);
    if(portable || led) {
      const c=new api.Box3().setFromObject(node,true).getCenter(vector());
      return {lamp:{floor,x:mm(c.x),y:mm(c.z),h:mm(c.y)-base(floor),portable,led}};
    }
  }
  function measureLamp(item) {
    const {lamp:p,entry}=item;
    item.workRefs=[];
    const {floor,x,y,h}=p;
    const point=(a,b,z=h)=>vector().set(a,base(floor)+z,-b).multiplyScalar(.001);
    marker=point(x,y);
    if(entry) {
      item.workRefs.push(['height','Від рівня поверху',h]);
      span(marker,point(x,entry.a),y-entry.a);
      span(marker,point(x,entry.b),entry.b-y);
      span(marker,point(x,y,0),h,blue);
      describe('Бра · Ґанок',[`Від рівня поверху ${h}`,`до країв входу ${y-entry.a} і ${entry.b-y}`],'За моделлю · мм');
      return;
    }
    // For a non-rectangular room intersect finite wall spans along each
    // axis. Ignore facade planes and walls that face away from the centre.
    const refs=walls.filter(w=>w.floor===floor && indoor(w)).flatMap(w=>{
      const u=alongY(w)?y:x;
      const dist=coordSign(w)*((alongY(w)?x:y)-w.plane);
      return u>=w.a && u<=w.b && dist>0?[{w,u,dist}]:[];
    }).sort((a,b)=>a.dist-b.dist);
    const parts=[];
    for(const axis of [true,false]) {
      const r=refs.find(({w})=>alongY(w)===axis);
      if(!r)continue;
      const {w,u,dist}=r;
      const trim=raw()?0:params[floor].wall;
      span(marker,V(w,u,h,w.plane+coordSign(w)*trim),dist-trim,axis?green:blue);
      if(!p.portable && !p.led)item.workRefs.push([axis?'x':'y',w.title,dist-params[floor].wall]);
      parts.push(`${w.title} · ${dist-trim}`);
    }
    const name=p.portable?'Настільна лампа':p.led?'LED':'Стельовий світильник';
    const note=p.portable || p.led?'Центр моделі':`Центр ${p.id}`;
    describe(name+' · '+(refs[0]?.w.room || floor+' поверх'),parts,
      note+(raw()?' · до стін моделі, мм':' · з оздобленням, попередньо · мм'));
  }

  function modelNode(mesh) {
    let n=mesh;
    while(n.parent && !Object.values(api.models).includes(n.parent) && n.parent!==api.scene)n=n.parent;
    return n;
  }
  // Match both sides of an opening, including the leaf when swung out.
  function openingAt(group,hit,name) {
    const matches=[];
    for(const w of group) for(const o of w.openings) {
      const side=coordSign(w)*(depth(w,api.camera.position)-w.plane);
      const d=Math.abs(depth(w,hit)-w.plane);
      const u=station(w,hit), h=hit.y*1000-base(w.floor);
      const leaf=name.startsWith('LIB_Door_'+o.id);
      if(!leaf && (u<o.a-55 || u>o.b+55 || h<o.bottom-60 || h>o.top+60 || d>620))continue;
      matches.push({w,o,score:(leaf?-3000:0)+(side<0?1200:0)+d+Math.max(0,o.a-u,u-o.b)*6});
    }
    return matches.sort((a,b)=>a.score-b.score)[0];
  }
  function wallAt(group,hit,dir) {
    const n=hit.face.normal.clone().transformDirection(hit.object.matrixWorld);
    if(n.dot(dir)>0)n.negate();
    if(Math.abs(n.y)>.5)return;
    const face=Math.abs(n.x)>Math.abs(n.z)?(n.x>0?'E':'W'):(n.z>0?'S':'N');
    return group.filter(w=>w.face===face && station(w,hit.point)>=w.a-2 && station(w,hit.point)<=w.b+2)
      .map(w=>({w,d:Math.abs(depth(w,hit.point)-w.plane)}))
      .sort((a,b)=>a.d-b.d).find(i=>i.d<180)?.w;
  }
  function resolve(hit,dir,root,event) {
    const node=modelNode(hit.object), name=node.name, pos=hit.point;
    if(root===api.models[3])return;
    const floor=root===api.models[2]?2:1;
    if(node.userData.install)return node.userData.install;
    const group=walls.filter(w=>w.floor===floor);
    const lamp=lampAt(node,group,floor);
    if(lamp)return lamp;
    const match=electricalNode(name);
    if(match)return match;
    if(structure.test(name)) {
      const w=wallAt(group,hit,dir);
      if(!w)return;
      {
        // Only enlarge tap targets on the same visible wall, never across a corner.
        const rect=canvas.getBoundingClientRect(), target=pos.clone().project(api.camera);
        let best=event.pointerType==='touch'?24:12, near;
        for(const t of w.points) {
          const p=V(w,t.u,t.h,t.depth);
          const device=root.getObjectByName(t.id);
          if(p.distanceTo(pos)>.30 || !device?.visible)continue;
          let visible=false;
          device.traverseVisible(n=>{
            if(n.isMesh && !n.material.clippingPlanes?.some(plane=>plane.distanceToPoint(p)<0))visible=true;
          });
          if(!visible)continue;
          p.project(api.camera);
          const d=Math.hypot((p.x-target.x)*rect.width/2,(p.y-target.y)*rect.height/2);
          if(d<best){best=d;near=t;}
        }
        if(near)return {w,t:near};
      }
      return {w};
    }
    if(frames.test(name) || node.userData.sash) {
      const m=openingAt(group,pos,name);
      if(m)return m;
      if(node.userData.door_leaf || node.userData.sash)return {node,floor};
      return;
    }
    if(floors.test(name)) {
      // Nearest point on an inward-facing finite wall run, not its infinite plane.
      const choices=group.filter(w=>!['Фасад','Балкони'].includes(w.room) &&
        coordSign(w)*(depth(w,pos)-w.plane)>=-1).map(w=>{
        const u=Math.max(w.a,Math.min(w.b,station(w,pos)));
        return {w,u,d:Math.hypot(station(w,pos)-u,depth(w,pos)-w.plane)};
      });
      const nearest=choices.sort((a,b)=>a.d-b.d)[0];
      if(nearest)return {...nearest,levels:true,pos};
    }
    if(objects.test(name))return {node,floor};
  }

  // Measurements are created only on selection or when the datum changes.
  // Keep the endpoints in world space while the user moves the camera.
  let lines=[], marker=null, selected=null;
  const green='#095847', blue='#174b76', amber='#924708';
  const span=(a,b,value,color=green)=>lines.push({a,b,value,color});
  function describe(title,parts,note='') {
    const el=$('tape-msg'), head=document.createElement('strong'), text=document.createElement('div');
    head.textContent=title;
    text.textContent=parts.join('  ·  ');
    el.replaceChildren(head,text);
    if(note) {
      const hint=document.createElement('small');
      hint.textContent=note;
      el.append(hint);
    }
  }
  function measureObject(item) {
    const {node,members=[node],name,floor}=item;
    const box=new api.Box3();
    for(const part of members)if(part.visible)box.expandByObject(part,true);
    if(box.isEmpty())return;
    const {min,max}=box, size=box.getSize(vector()), eye=api.camera.position;
    const A=vector().set(eye.x>(min.x+max.x)/2?max.x:min.x,min.y,eye.z>(min.z+max.z)/2?max.z:min.z);
    const B=A.clone(); B.x=min.x+max.x-A.x;
    const C=A.clone(); C.z=min.z+max.z-A.z;
    const D=A.clone(); D.y=max.y;
    span(A,B,mm(size.x)); span(A,C,mm(size.z)); span(A,D,mm(size.y),blue);
    const parts=[`По підлозі ${mm(size.x)} × ${mm(size.z)}`,`Висота ${mm(size.y)}`];
    item.workRefs=[['width','Розмір X',mm(size.x)],['depth','Розмір Y',mm(size.z)],['height','Висота',mm(size.y)]];
    if(window.HOUSE_WORK.active && !node.userData.proposal && floor<=2){
      const c=box.getCenter(vector()),z0=base(floor)*.001, p=params[floor];
      const h=Math.round((min.y-z0)*1000);
      if(h>1){
        span(A,vector().set(A.x,z0,A.z),h,amber);
        parts.push(`Низ від підлоги ${h}`);
      }
      // From each nearest edge to an inward-facing finite wall, never
      // through a door opening or to an imaginary extension of a wall.
      for(const axis of [true,false]){
        const u=Math.round((axis?-c.z:c.x)*1000);
        const refs=walls.filter(w=>w.floor===floor && indoor(w) && alongY(w)===axis &&
          u>=w.a && u<=w.b && !w.openings.some(o=>u>o.a && u<o.b && o.bottom<c.y*1000-base(floor) && o.top>c.y*1000-base(floor)))
          .map(w=>{
            const sign=coordSign(w),edge=axis?(sign>0?min.x:max.x):(sign>0?-max.z:-min.z);
            const d=sign*(edge*1000-w.plane);
            return {w,d,edge,sign};
          }).filter(r=>r.d>=-1).sort((a,b)=>a.d-b.d)[0];
        if(!refs)continue;
        const {w,d,edge}=refs;
        const value=Math.max(0,Math.round(d)),elev=c.y*1000-base(floor);
        if(value>0)span(V(w,u,elev,edge*1000),V(w,u,elev),value,amber);
        parts.push(`${w.title} · ${value}`);
      }
    }
    describe(name+' · габарити, мм',parts,window.HOUSE_WORK.active?
      (node.userData.proposal?'Ескіз благоустрою':'Поточне положення · до площин стін моделі'):'');
  }
  function surfaceBelow(w,t) {
    const root=api.models[w.floor];
    const choices=[];
    for(const n of root.children) {
      if(!/^LIB_(?:Kitchen_(?:Base_|Peninsula_Top)|Office_Desk_\d$|Child_Desk$|F74_(?:Night[AB]|ChildNight)$)/.test(n.name))continue;
      const box=new api.Box3().setFromObject(n,true);
      if(box.isEmpty())continue;
      const h=Math.round(box.max.y*1000)-base(w.floor);
      if(t.h<=h || t.h-h>600)continue;
      const anchor=V(w,t.u,h);
      // Allow space behind the nightstand. The centre must still fall
      // within the actual width of the top when seen from the room.
      const axis=alongY(w)?'z':'x';
      if(anchor[axis]<box.min[axis] || anchor[axis]>box.max[axis] ||
          box.distanceToPoint(anchor)>.25)continue;
      const title=/Desk/.test(n.name)?'столом':/Night/.test(n.name)?'тумбою':'стільницею';
      choices.push({h,title});
    }
    return choices.sort((a,b)=>b.h-a.h)[0];
  }
  function dimClean(w){
    const ext=!indoor(w);
    const paramsFor=params[w.floor];
    const trim=ext?0:paramsFor.wall;
    const side=c=>c==='i'?trim:c==='o'?-trim:0;
    return {width:w.b-w.a-side(w.ends[0])-side(w.ends[1]),height:(w.floor===1?2900:2700)-(ext?0:paramsFor.ceiling)};
  }
  function measureWall(s) {
    const {w,t,o}=s;
    const work=window.HOUSE_WORK.active;
    const clean=dimClean(w);
    const {a,b,top,bottom,p,width,external,points:catalog}=layout();
    const L=reverse(w)?b:a, R=reverse(w)?a:b, mid=(a+b)/2;
    const v=(u,h)=>V(w,u,h);
    const title=`${w.room} · ${w.title}`, datum=external || w.room.startsWith('Сходи')?'від рівня поверху':raw()?'від бетону':'від підлоги';
    const hint=external?'За моделлю · мм':'Попередньо · мм';
    if(!s.levels && !external && !o && (work || window.HOUSE_WIRING?.active)) {
      const station=t?.u ?? mid;
      for(const [h,color] of [[0,green],[p.mark,blue]]) {
        let lo=a,hi=b;
        for(const gap of w.openings)if(gap.bottom<=h && gap.top>h) {
          if(gap.b<=station)lo=Math.max(lo,gap.b);
          else if(gap.a>=station)hi=Math.min(hi,gap.a);
          else hi=lo;
        }
        if(hi>lo)span(v(lo,h),v(hi,h),h?'+'+h+' мм':'±0,000',color);
      }
    }
    if(t) {
      const pt=V(w,t.u,t.h,t.depth);
      marker=pt;
      const left=Math.abs(t.u-L), right=Math.abs(t.u-R);
      const origin=w.room.startsWith('Сходи')?0:bottom;
      span(pt,V(w,t.u,origin,t.depth),t.h-origin,blue);
      span(pt,V(w,L,t.h,t.depth),left);
      span(pt,V(w,R,t.h,t.depth),right);
      const details=[`${t.h-origin} ${datum}`,`ліворуч ${left}`,`праворуч ${right}`];
      if(work){
        const rise=p.mark-t.h;
        if(!external && Math.abs(rise)>1){
          const u=t.u+(t.u<=mid?1:-1)*Math.min(125,width/4);
          span(v(u,t.h),v(u,p.mark),Math.abs(rise),amber);
          details.push(`${rise>0?'Нижче':'Вище'} контрольної на ${Math.abs(rise)}`);
        }
        const drop=Math.abs(t.depth-w.plane);
        if(drop>1 && t.kind==='SERVICE')details.push(`Від площини стіни ${drop}`);
        const actual=window.HOUSE_WORK.read(t.id);
        if(Number.isInteger(actual?.height)){
          const edge=w.ends[reverse(w)?1:0];
          const datumX=(reverse(w)?w.b:w.a)+(reverse(w)?-1:1)*(edge==='i'?1:edge==='o'?-1:0)*(external?0:p.wall);
          const x=actual.left==null?t.u:datumX+(reverse(w)?-1:1)*actual.left;
          const fact=V(w,x,actual.height,t.depth);
          span(pt,fact,null,amber);
          span(fact.clone().add(vector().set(.036,.036,0)),fact.clone().sub(vector().set(.036,.036,0)),null,amber);
          span(fact.clone().add(vector().set(0,-.036,.036)),fact.clone().sub(vector().set(0,-.036,.036)),null,amber);
        }
      }
      const edges=w.openings.flatMap(g=>[g.a,g.b].map(u=>({g,u,d:Math.abs(t.u-u)})))
        .filter(e=>t.u<e.g.a || t.u>e.g.b).sort((i,j)=>i.d-j.d);
      if(edges.length) {
        const e=edges[0], y=t.h+160>top?t.h-160:t.h+160;
        span(pt,v(t.u,y),null,amber);
        span(v(t.u,y),v(e.u,y),e.d,amber);
        details.push((e.g.kind==='WINDOW'?'до вікна ':'до дверей ')+e.d);
      }
      // A desk, nightstand or work surface directly below the fitting.
      // Use its modelled top even when the electrician filter hides it.
      if(t.kind==='SERVICE'){
        describe(t.caption,details,'Ескіз · мм · уточнити з майстром на місці');
        return;
      }
      const surface=t.kind==='SCONCE'?null:surfaceBelow(w,t);
      if(surface) {
        const u=t.u+(mid>=t.u?1:-1)*Math.min(180,width*.3);
        span(pt,v(u,t.h),null,amber);
        span(v(u,t.h),v(u,surface.h),t.h-surface.h,amber);
        details.push(`над ${surface.title} ${t.h-surface.h}`);
      }
      const check=catalog.find(i=>i.id===t.id)?.bad;
      describe(`${symbols[t.kind]}${t.modules>1?' × '+t.modules:''} · ${w.room} · ${t.id.slice(0,6)}`,details,
        (check?'Перевірити · мм':hint)+' · до центра блоку');
    } else if(o) {
      const height=o.top-o.bottom, opening=o.b-o.a, left=Math.min(Math.abs(L-o.a),Math.abs(L-o.b));
      s.workRefs=[['width','Ширина прорізу',opening],['height','Висота прорізу',height]];
      const y=o.bottom+height*.42;
      span(v(o.a,o.top),v(o.b,o.top),opening);
      span(v(o.a,o.bottom),v(o.a,o.top),height,blue);
      span(v(o.b,o.bottom),v(o.b,o.top),null);
      span(v(o.a,o.bottom),v(o.b,o.bottom),null);
      for(const [i,j] of [[a,o.a],[b,o.b]])if(i!==j)span(v(i,y),v(j,y),Math.abs(i-j),amber);
      const parts=[`${opening} × ${height}`,`ліворуч ${left}`,`праворуч ${width-left-opening}`];
      if(o.bottom>bottom) {
        span(v(o.b,bottom),v(o.b,o.bottom),o.bottom-bottom,blue);
        parts.push(`низ ${o.bottom-bottom}`);
      }
      describe(symbols[o.kind]+' · '+w.room,parts,hint+' · проріз за моделлю');
    } else if(s.levels) {
      s.workRefs=[['height','Чиста висота',clean.height],['build','Шар підлоги',p.floor]];
      const u=Math.min(b,Math.max(a,s.u)), x=u>mid?a:b;
      // The level bands represent estimated build-up, not new model geometry.
      if(!external){
        for(const [lo,hi] of [[-p.floor,0],[top,w.floor===1?2900:2700]]) {
          if(hi>lo)lines.push({band:[v(u,lo),v(x,lo),v(x,hi),v(u,hi)]});
        }
      }
      marker=s.pos;
      const h=s.pos.y*1000-base(w.floor);
      const ref=h>top/2?top:0;
      const projected=V(w,station(w,s.pos),ref,depth(w,s.pos));
      if(projected.distanceTo(v(u,ref))>.06)span(projected,v(u,ref),number(ref)+' м',green);
      for(const [h,color] of [[-p.floor,amber],[0,green],[p.mark,blue],[top,amber]]) {
        span(v(u,h),v(x,h),number(h)+' м',color);
      }
      span(v(u,-p.floor),v(u,0),p.floor,amber);
      span(v(u,0),v(u,top),top,blue);
      describe(`${w.floor} поверх · підлога ±0,000`, [`бетон −${p.floor}`,`контроль +${p.mark}`,`стеля ${top}`],hint);
    } else {
      s.workRefs=[['width','Довжина стіни',clean.width],['height','Чиста висота',clean.height]];
      const y=work?Math.min(top-50,p.mark+350):Math.min(1000,top/2);
      span(v(a,y),v(b,y),width);
      span(v(mid,bottom),v(mid,top),top-bottom,blue);
      for(const g of w.openings)span(v(g.a,g.top),v(g.b,g.top),g.b-g.a,amber);
      if(work && indoor(w)){
        span(v(a,top),v(b,top),number(top)+' м',amber);
        // Keep floor and ceiling datums on the selected face, including the return.
        for(const pnt of w.points){
          if(pnt.h<=top)span(v(pnt.u,pnt.h),v(pnt.u,p.mark),Math.abs(pnt.h-p.mark),blue);
        }
      }
      describe(title,[`Довжина ${width}`,`висота ${top-bottom}`,`прорізів ${w.openings.length}`],
        work&&indoor(w)?hint+' · відлік від ±0,000 · контроль +'+p.mark:hint);
    }
  }

  const overlay=$('tape-line');
  // Clip in camera space before perspective division. A corner can be
  // behind the eye while the selected outlet is still in front of us.
  function render() {
    if(!mode || (!lines.length && !marker))return;
    if(selected?.node && !selected.node.visible){clear();return;}
    const cam=api.camera, W=overlay.clientWidth, H=overlay.clientHeight;
    const screen=p=>p.clone().applyMatrix4(cam.matrixWorldInverse);
    function pixel(p) {
      p.applyMatrix4(cam.projectionMatrix);
      return {x:(p.x+1)*W/2,y:(1-p.y)*H/2};
    }
    const used=[];
    // Position measurements along their actual line, outside the floating card.
    const view=overlay.getBoundingClientRect(), card=$('inspect').getBoundingClientRect();
    const behindCard=(x,y,width)=>x+width/2+5>card.left-view.left && x-width/2-5<card.right-view.left &&
      y+15>card.top-view.top && y-15<card.bottom-view.top;
    let index=0;
    function paint(type,attrs,label) {
      let el=overlay.children[index++];
      if(!el || el.localName!==type) {
        const n=document.createElementNS(ns,type);
        if(el)el.replaceWith(n);else overlay.append(n);
        el=n;
      }
      for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
      if(label!=null && el.textContent!==String(label))el.textContent=label;
    }
    const labels=[];
    for(const line of lines) {
      if(line.band) {
        const ps=line.band.map(screen);
        if(ps.every(p=>p.z < -cam.near)) {
          const pairs=ps.map(pixel).map(p=>[p.x,p.y].join(','));
          paint('polygon',{points:pairs.join(' '),fill:'#ffb949',opacity:.36});
        }
        continue;
      }
      const {color,value}=line;
      const a=screen(line.a), b=screen(line.b), near=-cam.near;
      if(a.z>=near && b.z>=near)continue;
      if(a.z>=near)a.lerp(b,(near-a.z)/(b.z-a.z));
      if(b.z>=near)b.lerp(a,(near-b.z)/(a.z-b.z));
      const A=pixel(a), B=pixel(b);
      let lo=0, hi=1;
      const dx=B.x-A.x, dy=B.y-A.y, len=Math.hypot(dx,dy);
      if(len<1)continue;
      for(const [d,k] of [[-dx,A.x],[dx,W-A.x],[-dy,A.y],[dy,H-A.y]]) {
        if(d===0){if(k<0)hi=-1;}
        else if(d<0)lo=Math.max(lo,k/d);
        else hi=Math.min(hi,k/d);
      }
      if(hi<=lo)continue;
      const x=t=>A.x+dx*t,y=t=>A.y+dy*t;
      let d=`M${x(lo)} ${y(lo)}L${x(hi)} ${y(hi)}`;
      for(const t of [lo,hi]) {
        if(t!==0 && t!==1)continue;
        const u=dy/len*6,v=dx/len*6;
        d+=`M${x(t)-u} ${y(t)+v}l${2*u} ${-2*v}`;
      }
      paint('path',{d,stroke:'white','stroke-width':4,fill:'none'});
      paint('path',{d,stroke:color,'stroke-width':2,fill:'none'});
      if(value==null)continue;
      const width=String(value).length*7.8+16;
      if((hi-lo)*len<Math.min(width+6,Math.abs(dx/len)*width+34))continue;
      // A phone card can cover most of a long dimension. Try a fixed inset
      // from either visible endpoint if proportional placements are blocked.
      const inset=Math.min(.5,(32+Math.abs(dx/len)*width/2)/((hi-lo)*len));
      for(const k of [.5,.33,.67,.2,.8,inset,1-inset]) {
        const t=lo+(hi-lo)*k, X=x(t),Y=y(t);
        if(behindCard(X,Y,width) || X<width/2+2 || X>W-width/2-2 || Y<14 || Y>H-14 ||
           used.some(o=>Math.abs(X-o.X)<(width+o.width)/2+4 && Math.abs(Y-o.Y)<26))continue;
        const box={X,Y,width,color,value};
        labels.push(box); used.push(box);
        break;
      }
    }
    for(const {X,Y,width,color,value} of labels) {
      paint('rect',{x:X-width/2,y:Y-11,width,height:22,rx:7,fill:color,stroke:'white'});
      paint('text',{x:X,y:Y+4.5,'text-anchor':'middle',fill:'white'},value);
    }
    for(const pos of mode==='tape'?points.map(p=>p.pos):marker?[marker]:[]) {
      const p=screen(pos);
      if(p.z>=-cam.near)continue;
      const {x,y}=pixel(p);
      paint('circle',{cx:x,cy:y,r:6,fill:green,stroke:'white','stroke-width':2});
    }
    while(overlay.children.length>index)overlay.lastChild.remove();
  }
  function fixture(node,mesh) {
    if(node.name.startsWith('R3_LED_Living_'))return 'Living_LED';
    if(node.name.startsWith('R3_LED_Closet_'))return 'L2_114';
    if(mesh.material.name==='WEB_R3 LED warm dimmable diffuser')return 'Bedroom_LED';
    if(node.name.startsWith('R15_Hood_Underside_Light'))return 'Hood';
    if(/^LIB_(Child_Task_Lamp|Office_Task_Lamp_[12])$/.test(node.name))return node.name;
    return lampPoint(node)?.id;
  }
