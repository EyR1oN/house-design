// Conservative walk-through occlusion. Accept only two coplanar triangles which
// share a diagonal and cover a full rectangle. Never bridge an opening or guess
// the footprint of a floor from its bounds.
(() => {
  const api = window.VIEWER_TEST;
  const panels = [], candidates = [], hidden = [], active = [];
  const center = new api.Vector3();
  const axes = ['x','y','z'];

  function extract(mesh) {
    const {index,attributes:{position}} = mesh.geometry;
    const halves = new Map();
    const vertex = i => new api.Vector3().fromBufferAttribute(position,index ? index.getX(i) : i)
      .applyMatrix4(mesh.matrixWorld);
    for (let i=0; i<(index || position).count; i+=3) {
      const tri = [vertex(i),vertex(i+1),vertex(i+2)];
      const lo = tri[0].clone().min(tri[1]).min(tri[2]);
      const hi = tri[0].clone().max(tri[1]).max(tri[2]);
      const axis = axes.find(k=>hi[k] === lo[k]);
      if (!axis) continue;
      const [u,v] = axes.filter(k=>k!==axis);
      if ((hi[u]-lo[u])*(hi[v]-lo[v]) < 1.3) continue;
      if (!tri.every(p=>[u,v].every(k=>p[k]===lo[k] || p[k]===hi[k]))) continue;
      const corners = tri.map(p=>Number(p[u]===hi[u])+2*Number(p[v]===hi[v]));
      if (new Set(corners).size !== 3) continue;
      const missing = 6 - corners[0] - corners[1] - corners[2];
      const key = [...lo.toArray(),...hi.toArray()].join(',');
      if (halves.get(key) !== 3-missing) {
        halves.set(key,missing);
        continue;
      }
      halves.delete(key);
      panels.push({mesh,axis,u,v,lo,hi,area:(hi[u]-lo[u])*(hi[v]-lo[v])});
    }
  }

  function prepare() {
    for (const level of [1,2]) {
      api.models[level].traverse(mesh=>{
        if (!mesh.isMesh || mesh.isInstancedMesh || mesh.isSkinnedMesh) return;
        if ([mesh.name,mesh.parent?.name].some(name=>name==='Walls' || name==='R_L2_STRUCTURAL_SLAB')) {
          extract(mesh);
        } else {
          if (!mesh.geometry.boundingSphere) mesh.geometry.computeBoundingSphere();
          candidates.push(mesh);
        }
      });
    }
    panels.sort((a,b)=>b.area-a.area);
  }

  // Project the complete bounding sphere (enclosed in a cube) onto a panel.
  // Both extreme depths must project inside every edge, with a margin.
  function contained(k,eye,r,near,far,panel) {
    const d = center[k]-eye[k];
    const lo = eye[k]+(d-r)*(d<r ? near : far);
    const hi = eye[k]+(d+r)*(d> -r ? near : far);
    return lo > panel.lo[k]+.01 && hi < panel.hi[k]-.01;
  }

  api.scene.onBeforeRender = (_renderer,_scene,camera)=>{
    if (!window.HOUSE_WALK?.active || camera !== api.camera) return;
    if (!candidates.length) prepare();
    const eye = camera.position;
    active.length = 0;
    for (const panel of panels) {
      const wall = panel.mesh;
      if (!wall.visible || !wall.parent.visible || !wall.material.visible || wall.material.transparent ||
          wall.material.clippingPlanes?.length) continue;
      const distance = panel.lo[panel.axis] - eye[panel.axis];
      if (Math.abs(distance)<.15) continue;
      panel.sign = Math.sign(distance);
      panel.distance = Math.abs(distance);
      active.push(panel);
    }
    for (const mesh of candidates) {
      if (!mesh.visible || !mesh.layers.test(camera.layers)) continue;
      const sphere = mesh.geometry.boundingSphere;
      const r = sphere.radius * mesh.matrixWorld.getMaxScaleOnAxis();
      center.copy(sphere.center).applyMatrix4(mesh.matrixWorld);
      for (const panel of active) {
        const axis = panel.axis;
        const depth = (center[axis]-eye[axis])*panel.sign;
        const z = panel.distance;
        if (depth-r<=z+.01) continue;
        const near = z/(depth-r), far = z/(depth+r);
        if (!contained(panel.u,eye,r,near,far,panel) || !contained(panel.v,eye,r,near,far,panel)) continue;
        // Hide for this draw alone. Children, selection, routes and collisions
        // use their normal layers. Never change doors' or furniture's visibility.
        hidden.push(mesh,mesh.layers.mask);
        mesh.layers.mask = 0;
        break;
      }
    }
  };
  api.scene.onAfterRender = ()=>{
    for (let i=0;i<hidden.length;i+=2) hidden[i].layers.mask = hidden[i+1];
    hidden.length = 0;
  };
})();
