(() => {
  const api = window.VIEWER_TEST;
  const walkButton = document.querySelector('#walk-toggle');
  if (!api || !api.models || !walkButton) return;

  const button = document.createElement('button');
  button.id = 'electrical-toggle';
  button.className = 'wide';
  button.type = 'button';
  button.textContent = 'Режим електрика';
  button.setAttribute('aria-pressed', 'false');
  document.querySelector('#modes').append(button);

  const help = document.createElement('p');
  help.id = 'electrical-help';
  help.setAttribute('data-design-status', 'PROPOSED');
  help.className = 'subtle';
  help.hidden = true;
  help.textContent = 'Показано стаціонарні світильники та запропоновані електроточки. Меблі й переносні лампи приховані.';
  button.insertAdjacentElement('afterend', help);

  const changedVisibility = new Map();
  let enabled = false;

  function keepByName(name) {
    if (!name) return null;
    if (/^LIB_(?:Office_Task_Lamp_[12]|Child_Task_Lamp)$/i.test(name)) return false;
    if (/^(?:Walls|PART_R_|PART_Electrical_|E[12]_)/i.test(name)) return true;
    if (/^LIB_.*(?:socket|switch|outlet|data|fan_point|connection)/i.test(name)) return true;
    if (/^(?:R_STAIR_|R3_Stair_|R3_LED_|R7_TV_|R18_Ceiling_)/.test(name)) return true;
    if (name === 'R_L2_STRUCTURAL_SLAB' || name === 'R_L2_SCREED') return true;
    // Built-in hood lights are fixed fixtures, unlike the two portable desk lamps.
    if (/^R15_Hood_Underside_Light_/i.test(name)) return true;
    if (name === 'Corner_LED_strip' || name === 'PART_DESIGN_Lighting_Decor') return true;
    if (/^LIB_Door_/i.test(name)) return true;
    if (/^LIB_.*(?:lamp|pendant|sconce|light|flush)/i.test(name)) return true;
    if (/^(?:LIB_|PART_DESIGN_)/.test(name)) return false;
    return null;
  }

  function hideFurniture(node) {
    if (changedVisibility.has(node)) return;
    changedVisibility.set(node, node.visible);
    node.visible = false;
  }

  function applyToModel(root) {
    if (!root || typeof root.traverse !== 'function') return;
    root.traverse(node => {
      if (node === root) return;
      const classify = part => {
        if (part.userData?.electrical_point || part.userData?.viewer_fixed_light) return true;
        if (part.userData?.viewer_fixed_finish || part.userData?.component_type === 'FLOOR_LAYER') return true;
        return keepByName(part.name);
      };
      let kind = classify(node);
      if (kind === null && node.parent) {
        let parent = node.parent;
        while (parent && kind === null) {
          kind = classify(parent);
          parent = parent.parent;
        }
      }
      if (kind === false || (kind === null && node.isMesh)) hideFurniture(node);
    });
  }

  function applyToLoadedModels() {
    const visited = new Set();
    for (const model of Object.values(api.models)) {
      if (!model || visited.has(model)) continue;
      visited.add(model);
      applyToModel(model);
    }
    api.markDirty?.();
  }

  function setEnabled(value) {
    enabled = value;
    window.HOUSE_LIGHTING?.setElectrical(enabled);
    if (enabled) {
      applyToLoadedModels();
    } else {
      for (const [node, visible] of changedVisibility) node.visible = visible;
      changedVisibility.clear();
      api.markDirty?.();
    }
    document.body.classList.toggle('electrical-mode', enabled);
    button.setAttribute('aria-pressed', String(enabled));
    button.textContent = 'Режим електрика';
    help.hidden = !enabled;
  }

  button.addEventListener('click', () => setEnabled(!enabled));
  window.HOUSE_ELECTRICAL_MODE = {
    get active() { return enabled; },
    setActive: setEnabled,
    applyToFloor(model) {
      if (enabled) applyToModel(model);
    },
  };
})();
