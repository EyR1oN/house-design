(() => {
  const $ = id => document.getElementById(id);
  const api = window.VIEWER_TEST;
  const body = document.body;
  const compact = matchMedia('(max-width:820px),(max-height:540px),(pointer:coarse)');
  const paths = {
    house: 'M3 10 12 3l9 7v10h-6v-7H9v7H3z M12 3v5l9 7',
    ruler: 'M2 15 15 2l7 7L9 22z M6 11l3 3m0-6 2 2m1-5 3 3',
    pin: 'M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z M15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
    settings: 'M3 7h3m4 0h11M3 17h11m4 0h3M10 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0m8 10a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
    close: 'm6 6 12 12M6 18 18 6',
    photos: 'M4 4h16a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1ZM3 16l5-5 5 5 3-3 5 5M16 8a1 1 0 1 0 0 .01',
    focus: 'M3 9V4h5m8 0h5v5m0 6v5h-5m-8 0H3v-5m13-3a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
    camera: 'M3 7h4l2-3h6l2 3h4v13H3ZM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
    expand: 'M3 9V3h6M15 3h6v6M3 15v6h6m6 0h6v-6',
    panel: 'M3 4h18v16H3zM10 4v16',
    fold: 'M3 4h18v16H3zM9 4v16m8-11-3 3 3 3',
    walk: 'M14 4a1.6 1.6 0 1 1-3.2 0 1.6 1.6 0 1 1 3.2 0M5 12l2-4 5-1 3 5 4 1M12 7l-2 7 5 3 1 5m-6-8-2 5-4 2',
    back: 'M20 12H4m7-7-7 7 7 7',
    look: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Zm13 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
    moon: 'M21 13A9 9 0 1 1 11 3a7.5 7.5 0 0 0 10 10Z',
    bolt: 'M14 2 4 14h7l-1 8 10-12h-7Z',
    table: 'M3 6h18v4H3zM5 10v10m14-10v10M12 6v4'
  };
  function icon(name) {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="'+paths[name]+'"/></svg>';
  }
  for (const el of document.querySelectorAll('[data-icon]')) {
    el.insertAdjacentHTML('afterbegin', icon(el.dataset.icon));
    if (el.getAttribute('aria-label')) el.title = el.getAttribute('aria-label');
  }
  function decorate(id, name) {
    const el = $(id);
    if (!el.querySelector('svg')) el.insertAdjacentHTML('afterbegin',icon(name));
  }
  function decorateButtons() {
    decorate('walk-toggle',body.classList.contains('walk-mode') ? 'back' : 'walk');
    decorate('night-toggle','moon');
    decorate('electrical-toggle','bolt');
    decorate('leaf-toggle','table');
    decorate('dining-toggle','table');
    body.classList.toggle('night', $('night-toggle').getAttribute('aria-pressed') === 'true');
  }
  const labels = new MutationObserver(decorateButtons);
  for (const id of ['walk-toggle','night-toggle','electrical-toggle','leaf-toggle','dining-toggle']) {
    labels.observe($(id), {childList:true});
  }
  decorateButtons();

  function sheet(open) {
    const previous = body.classList.contains('settings-open');
    if (open === previous) return;
    window.dispatchEvent(new Event('housesettings'));
    body.classList.toggle('settings-open', open);
    $('settings-toggle').setAttribute('aria-expanded',String(open));
    $('veil').hidden = !open;
    for (const id of ['dock','viewport']) $(id).inert = open;
    document.querySelector('nav').inert = open;
    if (open) $('settings').scrollTop = 0;
    $(open ? 'dismiss' : 'settings-toggle').focus({preventScroll:true});
  }
  $('veil').onclick = $('dismiss').onclick = () => sheet(false);
  $('settings-toggle').onclick = () => sheet(true);
  $('fold').onclick = () => body.classList.add('folded');
  $('unfold').onclick = () => body.classList.remove('folded');
  const toolbar = document.querySelector('nav');
  function layout() {
    sheet(false);
    body.classList.toggle('compact',compact.matches);
    body.classList.remove('folded');
    for (const id of ['capture','expand']) {
      const el = $(id);
      if (compact.matches) $('actions').append(el);
      else toolbar.insertBefore(el,$('settings-toggle'));
      el.querySelector('span')?.remove();
      if (compact.matches) el.insertAdjacentHTML('beforeend','<span>'+el.title+'</span>');
    }
  }
  layout();
  compact.addEventListener('change',layout);
  $('expand').hidden = !document.fullscreenEnabled;
  $('expand').onclick = async () => {
    sheet(false);
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  };
  document.addEventListener('fullscreenchange', () => {
    const el = $('expand');
    el.title = document.fullscreenElement ? 'Згорнути екран' : 'На весь екран';
    el.setAttribute('aria-label',el.title);
    if (el.querySelector('span')) el.querySelector('span').textContent = el.title;
  });
  $('capture').addEventListener('click', () => sheet(false));
  $('leaf-toggle').addEventListener('click', () => sheet(false));
  $('dining-toggle').addEventListener('click', () => sheet(false));

  function setupBoilerCabinet() {
    const button = document.createElement('button');
    button.id = 'boiler-toggle';
    button.className = 'wide';
    button.innerHTML = icon('panel') + 'Відкрити шафу котла';
    button.setAttribute('aria-pressed', 'false');
    $('modes').append(button);
    const ground = document.querySelector('[data-floor="1"]');
    function showControl() {
      button.hidden = body.classList.contains('electrical-mode') ||
        !(ground.classList.contains('active') || body.classList.contains('walk-mode'));
    }
    const observer = new MutationObserver(showControl);
    for (const el of [ground, body]) observer.observe(el, {attributes:true, attributeFilter:['class']});
    showControl();

    const axis = new api.Vector3(0, 1, 0);
    // Limit the swing so the pulls stay clear of the window and tall unit.
    const maxSwing = 86 * Math.PI / 180;
    const parts = [];
    let frame = 0, fraction = 0, target = 0;
    function pose(value) {
      fraction = value;
      for (const {node, pivot, angle, position, rotation} of parts) {
        const turn = Math.sign(angle) * Math.min(Math.abs(angle), maxSwing) * fraction;
        node.position.copy(position).sub(pivot).applyAxisAngle(axis, turn).add(pivot);
        node.quaternion.copy(rotation);
        node.rotateOnWorldAxis(axis, turn);
      }
      api.models[1].updateMatrixWorld(true);
      api.markDirty();
    }
    button.onclick = () => {
      if (!window.VIEWER_READY || !api.models[1]) return;
      if (!parts.length) api.models[1].traverse(node => {
        const hinge = node.userData.boiler_hinge;
        if (hinge) parts.push({node, pivot:new api.Vector3().fromArray(hinge), angle:hinge[3],
          position:node.position.clone(), rotation:node.quaternion.clone()});
      });
      if (!parts.length) return;
      sheet(false);
      cancelAnimationFrame(frame);
      target = 1 - target;
      button.setAttribute('aria-pressed', String(Boolean(target)));
      button.lastChild.textContent = target ? 'Закрити шафу котла' : 'Відкрити шафу котла';
      const from = fraction, start = performance.now();
      const duration = Math.max(1, 550 * Math.abs(target - from));
      function step(now) {
        const t = Math.max(0, Math.min(1, (now - start) / duration));
        pose(from + (target - from) * t * t * (3 - 2 * t));
        frame = t < 1 ? requestAnimationFrame(step) : 0;
      }
      if (matchMedia('(prefers-reduced-motion: reduce)').matches) step(start + duration);
      else frame = requestAnimationFrame(step);
    };
    // Build the walking collision grid from the final door positions.
    $('walk-toggle').addEventListener('click', () => {
      if (!frame) return;
      cancelAnimationFrame(frame);
      frame = 0;
      pose(target);
    }, true);
  }
  setupBoilerCabinet();

  function gallery(open) {
    document.querySelector('main').inert = open;
    if (open) $('photos').scrollTop = 0;
    $(open ? 'close-photos' : 'photos-button').focus({preventScroll:true});
  }
  $('photos-button').addEventListener('click', () => gallery(true));
  $('close-photos').addEventListener('click', () => gallery(false));
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    if ($('photos').classList.contains('open')) $('close-photos').click();
    else sheet(false);
  });
  function tips() {
    $('tips').textContent = body.classList.contains('walk-mode')
      ? 'WASD · рух　 Q / E · поворот　 Миша · огляд　 Esc · курсор'
      : 'Ліва кнопка · обертання　 Права · зсув　 Коліщатко · масштаб';
  }
  new MutationObserver(tips).observe(body,{attributes:true,attributeFilter:['class']});
  tips();
  // Fit the selected room after rotating a phone without resetting the walk camera.
  const portrait = matchMedia('(orientation:portrait)');
  portrait.addEventListener('change', () => requestAnimationFrame(() => requestAnimationFrame(() => {
    if (window.VIEWER_READY && !body.classList.contains('walk-mode')) api.fit($('rooms').value);
  })));
})();
