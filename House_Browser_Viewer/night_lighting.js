// Visual preview only. Actual motion sensors operate independently by room.
(() => {
  const api = window.VIEWER_TEST;
  const anchor = document.querySelector('#electrical-toggle');
  if (!api?.PointLight || !anchor) return;

  const button = document.createElement('button');
  button.id = 'night-toggle';
  button.type = 'button';
  button.className = 'wide';
  button.textContent = 'Нічне підсвічування';
  button.title = 'Показати весь нічний маршрут одночасно';
  button.setAttribute('aria-pressed', 'false');
  anchor.before(button);
  const fixtures = [];
  const normal = { N: [0,0,-1], S: [0,0,1], E: [1,0,0], W: [-1,0,0] };
  let daytime;

  function collect() {
    for (const root of [api.models[1], api.models[2]]) {
      root.traverse(node => {
        if (!node.isMesh || !node.userData.night_diffuser) return;
        const {night_strip, night_face} = node.userData;
        const offset = new api.Vector3(...normal[night_face]).multiplyScalar(night_strip ? .04 : .12);
        offset.y -= night_strip ? .05 : .025;
        const light = new api.PointLight(0xffb461, night_strip ? .56 : .36, 1.26, 1.8);
        light.position.copy(root.worldToLocal(node.getWorldPosition(new api.Vector3()).add(offset)));
        const lit = node.material.clone();
        lit.emissive.setHex(0xffbf76);
        lit.emissiveIntensity = 6;
        fixtures.push({root, node, light, lit, unlit: node.material});
      });
    }
  }

  button.addEventListener('click', () => {
    if (!window.VIEWER_READY) return;
    if (!fixtures.length) collect();
    const {renderer, scene} = api;
    const night = !daytime;
    if (night) {
      daytime = {
        exposure: renderer.toneMappingExposure,
        background: scene.background,
        lights: scene.children.filter(n => n.isLight).map(n => [n, n.intensity])
      };
      if (scene.background?.isColor) scene.background = scene.background.clone().setHex(0x171e2e);
      renderer.toneMappingExposure *= .28;
      for (const [light, intensity] of daytime.lights) light.intensity = intensity * .32;
    } else {
      renderer.toneMappingExposure = daytime.exposure;
      scene.background = daytime.background;
      for (const [light, intensity] of daytime.lights) light.intensity = intensity;
      daytime = null;
    }
    for (const {root, node, light, lit, unlit} of fixtures) {
      node.material = night ? lit : unlit;
      if (night) root.add(light);
      else root.remove(light);
    }
    button.setAttribute('aria-pressed', String(night));
    button.textContent = night ? 'Повернути денне світло' : 'Нічне підсвічування';
    api.markDirty();
  });
})();
