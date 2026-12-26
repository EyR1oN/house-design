// Preview all lights together. This does not change electrical circuit assignments.
(() => {
  const api = window.VIEWER_TEST;
  const anchor = document.querySelector('#electrical-toggle');
  if (!api || !anchor) return;

  const button = document.createElement('button');
  button.id = 'night-toggle';
  button.type = 'button';
  button.className = 'wide';
  button.textContent = 'Нічний режим';
  button.title = 'Показати будинок уночі з усіма ввімкненими світильниками';
  button.setAttribute('aria-pressed', 'false');
  anchor.before(button);
  const {renderer, scene} = api;
  let daytime;

  button.addEventListener('click', () => {
    if (!window.VIEWER_READY) return;
    const night = !daytime;
    if (night) {
      daytime = {exposure: renderer.toneMappingExposure, background: scene.background};
      if (scene.background?.isColor) scene.background = scene.background.clone().setHex(0x101c34);
      if (!window.HOUSE_LIGHTING.ready) renderer.toneMappingExposure *= .68;
    } else {
      renderer.toneMappingExposure = daytime.exposure;
      scene.background = daytime.background;
      daytime = null;
    }
    if (api.garden) api.garden.visible = !night;
    window.HOUSE_LIGHTING.setNight(night);
    button.setAttribute('aria-pressed', String(night));
    document.body.classList.toggle('night', night);
    api.markDirty();
  });
})();
