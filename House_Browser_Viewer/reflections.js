// A single off-axis view through the actual mirror opening. The near plane
// clips the back of its wall. No reflection pass in a cutaway or a wiring view.
(() => {
  const api = window.VIEWER_TEST;
  const {renderer,scene,camera,Vector3} = api;
  // Interior side, then the room bounds (x and plan y, metres). Several mirrors
  // share a material in the export. Never render a reflection through a wall.
  const rooms = {
    LIB_F70_Niche:            [ 1, 0, 5.49,8.61, .2,3.93],
    LIB_Ground_Vanity_Mirror: [ 1, 0, 5.49,7.12, 4,7.02],
    LIB_Office_Fitness_Mirror:[ 1, 0, 8.46,11.4,.2,5.36],
    LIB_Closet_Full_Mirror:   [-1, 0, 5.49,6.91,4.1,7.03],
    LIB_Upper_Bath_Mirror:    [ 0,-1, 8.29,11.4,5.5,7.37],
    R12_Round_Mirror_Glass:   [ 1, 0, 6.62,11.4,7.5,11.84]
  };
  const mirrors = [];
  const previousEye = new Vector3();
  let stale=true;
  const invalidate=()=>{stale=true;};
  for (const event of ['housepose','lightpreset','housevisibility','webglcontextrestored']) {
    (event==='webglcontextrestored'?renderer.domElement:window).addEventListener(event,invalidate);
  }
  const virtual = camera.clone();
  const local = new Vector3(), toward = new Vector3(), view = camera.projectionMatrix.clone();
  let target, last, lastTime = -Infinity, timer, disabled = false;

  function register(mesh, node, root) {
    const config = rooms[node.name];
    if (!config) return;
    const [x,z] = config;
    const center = new Vector3();
    const surface = {mesh,root,config,center,normal:new Vector3(x,0,z),
      reflection:{value:null},projection:{value:view},amount:{value:0}};
    // The library inserts grey indicator rectangles in the reflective face.
    // Their geometry closes the face, so let them share the silvered finish.
    surface.faces=[mesh];
    node.traverse(item=>{
      if (/^WEB_Mirror(Indicator|Glow)\.001$/.test(item.material?.name)) surface.faces.push(item);
    });
    mirrors.push(surface);
    const m = mesh.material;
    // Independent uniforms, even for the four exported copies of WEB_Mirror.
    const hook = m.onBeforeCompile, key = m.customProgramCacheKey();
    mesh.material = m.clone();
    mesh.material.customProgramCacheKey = ()=>key+'-mirror';
    mesh.material.onBeforeCompile = function(shader,r) {
      hook.call(this,shader,r);
      Object.assign(shader.uniforms,{mirrorImage:surface.reflection, mirrorView:surface.projection,
        mirrorAmount:surface.amount});
      shader.fragmentShader = 'uniform sampler2D mirrorImage; uniform mat4 mirrorView; uniform float mirrorAmount;\n' +
        shader.fragmentShader.replace('#include <opaque_fragment>', `
          if (mirrorAmount > .0) {
            vec3 p = cameraPosition - vViewPosition * mat3(viewMatrix);
            vec4 q = mirrorView * vec4(p,1.);
            vec2 uv = .5+.5*q.xy/q.w;
            vec3 reflected = texture2D(mirrorImage,clamp(uv,0.,1.)).rgb;
            outgoingLight = mix(outgoingLight, reflected * vec3(.93,.956,.946), mirrorAmount);
          }
          #include <opaque_fragment>`);
    };
    return surface.faces;
  }

  function measure(m) {
    const box = new api.Box3().setFromObject(m.mesh,true);
    const size = box.getSize(new Vector3());
    box.getCenter(m.center);
    m.width = m.normal.x ? size.z : size.x;
    m.height = size.y;
    m.center.addScaledVector(m.normal,.5*(m.normal.x ? size.x : size.z));
  }

  function current() {
    if (!window.HOUSE_WALK?.active || window.HOUSE_ELECTRICAL_MODE?.active || disabled) return;
    const eye = camera.position;
    camera.updateMatrixWorld();
    for (const m of mirrors) {
      const [,,left,right,front,back] = m.config;
      if (eye.x<left || eye.x>right || -eye.z<front || -eye.z>back ||
          !m.mesh.visible || !m.root.visible || eye.y<m.root.position.y || eye.y>m.root.position.y+3) continue;
      if (!m.width) measure(m);
      m.distance = toward.subVectors(eye,m.center).dot(m.normal);
      if (m.distance<.05) continue;
      local.copy(m.center).applyMatrix4(camera.matrixWorldInverse);
      const radius = .5*Math.hypot(m.width,m.height);
      const top = Math.tan(camera.fov*Math.PI/360);
      if (local.z >= radius || Math.abs(local.y)>-local.z*top + radius*Math.hypot(top,1) ||
          Math.abs(local.x)>-local.z*top*camera.aspect+radius*Math.hypot(top*camera.aspect,1)) continue;
      return m;
    }
  }

  function release() {
    clearTimeout(timer);
    if (last) {
      last.amount.value = 0;
      last.reflection.value = null;
      last = null;
    }
    target?.dispose();
    target = null;
  }

  function update() {
    const m = current();
    const now = performance.now();
    if (m!==last) {
      if (last) {last.amount.value=0; last.reflection.value=null;}
      stale=true;
      last = m;
      lastTime = -Infinity;
    }
    // Rotation alone cannot change the view from the reflected eye.
    if (!m || (!stale && previousEye.equals(camera.position))) return;
    // Limit updates while moving. Request one final frame at rest.
    const delay = (matchMedia('(pointer:coarse)').matches ? 66 : 40) - (now-lastTime);
    clearTimeout(timer);
    if (delay>0) {
      timer = setTimeout(api.markDirty, Math.ceil(delay)+1);
      return;
    }
    lastTime = now;
    const previous = renderer.getRenderTarget();
    const hidden = [];
    try {
      if (!target) {
        const small = matchMedia('(pointer:coarse)').matches;
        const hdr = renderer.extensions.has('EXT_color_buffer_float');
        target = new api.RenderTarget(small?320:512,small?448:704,{
          type:hdr ? 1016 : 1009, // HalfFloatType or UnsignedByteType
          generateMipmaps:false, stencilBuffer:false
        });
      }
      virtual.position.copy(camera.position).addScaledVector(m.normal,-2*m.distance);
      virtual.lookAt(toward.copy(virtual.position).add(m.normal));
      virtual.updateMatrixWorld();
      local.copy(m.center).applyMatrix4(virtual.matrixWorldInverse);
      const near = m.distance+.004, k = near/m.distance;
      virtual.projectionMatrix.makePerspective(
        (local.x-m.width/2)*k, (local.x+m.width/2)*k,
        (local.y+m.height/2)*k, (local.y-m.height/2)*k, near, camera.far
      );
      virtual.projectionMatrixInverse.copy(virtual.projectionMatrix).invert();
      view.multiplyMatrices(virtual.projectionMatrix, virtual.matrixWorldInverse);
      // Avoid both feedback and reflected measuring/selection overlays.
      for (const item of scene.children) {
        if (!item.visible || item.isLight || item===api.garden || Object.values(api.models).includes(item)) continue;
        hidden.push(item);
        item.visible=false;
      }
      for (const face of m.faces) {
        if (face.visible) {hidden.push(face);face.visible=false;}
      }
      renderer.setRenderTarget(target);
      renderer.render(scene,virtual);
      m.reflection.value=target.texture;
      m.amount.value=.984;
      previousEye.copy(camera.position);
      stale=false;
    } catch (error) {
      disabled=true;
      console.warn('Mirror preview unavailable',error);
    } finally {
      renderer.setRenderTarget(previous);
      for (const item of hidden) item.visible=true;
      if (disabled) release();
    }
  }
  window.HOUSE_REFLECTIONS = {register,update,release,invalidate};
})();
