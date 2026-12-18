// One world-space light lookup per surface. All rooms share one WebGL2 texture.
(() => {
  const api = window.VIEWER_TEST;
  const night = { value: 0 };
  const electrical = { value: 0 };
  const volume = { value: null };
  const origin = { value: new api.Vector3() };
  const scale = { value: new api.Vector3() };
  const emitters = [];
  const ceiling = /^(WEB_)?(lampada|R3 LED warm dimmable diffuser)$/;
  const bulb = /^(Stair sconces - unlit bulb|Emmision\.001)$/;

  async function load() {
    const response = await fetch('__LIGHT_VOLUME__');
    if (!response.ok) throw Error('Missing room light map');
    const stream = response.body.pipeThrough(new DecompressionStream('gzip'));
    const data = await new Response(stream).arrayBuffer();
    const [w, h, d] = new Uint32Array(data, 0, 3);
    const [x, y, z, step] = new Float32Array(data, 12, 4);
    const planes = new Uint8Array(data, 28);
    const count = w * h * d;
    if (!step || planes.length !== count * 4) throw Error('Invalid room light map');
    const pixels = new Uint8Array(planes.length);
    for (let channel = 0; channel < 4; channel++) {
      const offset = channel * count;
      for (let i = 0; i < count; i++) pixels[4 * i + channel] = planes[offset + i];
    }
    origin.value.set(x, y, z);
    scale.value.set(1 / (w * step), 1 / (h * step), 1 / (d * step));
    const texture = new api.Data3DTexture(pixels, w, h, d);
    texture.magFilter = texture.minFilter = 1006; // THREE.LinearFilter
    texture.needsUpdate = true;
    return texture;
  }

  // Begin decoding while the models load. Keep the original renderer as a fallback.
  const pending = load().catch(error => {
    console.warn('Room lighting unavailable', error);
    return null;
  });

  const uniforms = `
    uniform highp sampler3D roomField;
    uniform vec3 roomOrigin, roomScale;
    uniform float nightMode, electricalMode, fixture;
  `;
  const lighting = `
    vec3 roomNormal = normal * mat3(viewMatrix);
    vec3 roomPosition = cameraPosition - vViewPosition * mat3(viewMatrix);
    vec3 coord = (roomPosition + .064 * roomNormal - roomOrigin) * roomScale;
    vec4 field = texture(roomField, clamp(coord, 0.0, 1.0));
    vec3 edge = min(coord, 1.0 - coord);
    float inside = smoothstep(0.0, .035, min(edge.x, min(edge.y, edge.z)));
    float furnished = inside * (1.0 - electricalMode);
    float ambient = mix(1.0, .14 + .86 * field.r * (.68 + .32 * field.r), furnished);
    vec3 sky = vec3(.85, .92, 1.02) + field.g * vec3(2.35, 2.09, 1.78);
    vec3 lamp = field.b * vec3(1.32, .95, .59);
    vec3 day = mix(vec3(1.05), sky + lamp, furnished);
    // Blue stores ceiling lights, living-room strips and the hood. Alpha
    // stores the extra lamps used at night, including wall sconces and task lights.
    float ceilingLight = field.b * inside;
    float localLight = field.a * smoothstep(0.0, .015, min(edge.x, min(edge.y, edge.z)));
    vec3 moon = vec3(.104, .15, .25);
    vec3 artificial = ceilingLight * vec3(3.3, 2.42, 1.65) + localLight * vec3(2.6, 1.55, .72);
    vec3 evening = moon + artificial + inside * vec3(.16, .13, .105);
    // Neutral fill keeps sockets readable without shadows from hidden furniture.
    evening = mix(evening, moon + inside * vec3(.76, .55, .36), electricalMode);
    vec3 lit = totalDiffuse * mix(day, evening, nightMode) * ambient;
    lit += totalSpecular * mix(vec3(1.0), .2 + evening * .54, nightMode) * (.28 + .72 * ambient);
    vec3 emission = totalEmissiveRadiance + vec3(2.9, 2.4, 1.72) * fixture;
    vec3 outgoingLight = lit + emission;
  `;

  function shade(shader) {
    if (this.name === 'WEB_LIBRARY_PBR_Oak_Floor') {
      shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>', `
        #include <map_fragment>
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.41, .33, .25), .34);
      `);
    }
    Object.assign(shader.uniforms, {
      roomField: volume, roomOrigin: origin, roomScale: scale,
      nightMode: night, electricalMode: electrical,
      fixture: { value: ceiling.test(this.name) ? 1 : 0 }
    });
    shader.fragmentShader = uniforms + shader.fragmentShader.replace(
      'vec3 outgoingLight = totalDiffuse + totalSpecular + totalEmissiveRadiance;', lighting
    );
    if (this.name === 'WEB_lamp_mat.004') {
      // The shade, arm and base use one material. Light only the underside of the head.
      shader.fragmentShader = shader.fragmentShader.replace('vec3 outgoingLight = lit + emission;', `
        vec3 head = roomPosition - deskHead;
        float lens = (1.0 - smoothstep(.046, .06, length(head.xz))) * step(-.06, head.y)
                   * max(smoothstep(.04, .52, -roomNormal.y), 1.0 - smoothstep(-.032, -.012, head.y));
        vec3 outgoingLight = lit + emission + lens * nightMode * vec3(5.5, 4.35, 3.1);
      `);
      shader.fragmentShader = 'uniform vec3 deskHead;\n' + shader.fragmentShader;
      shader.uniforms.deskHead = { value: this.userData.deskHead };
    }
  }

  async function prepare(...roots) {
    volume.value = await pending;
    const materials = new Set();
    let ground, oak;
    for (const root of roots) {
      root.updateMatrixWorld(true);
      root.traverse(mesh => {
        if (!mesh.isMesh) return;
        // The hood shares its enamel with non-lighting parts of the kitchen.
        if (mesh.name.startsWith('R15_Hood_Underside_Light')) {
          mesh.material = mesh.material.clone();
          mesh.material.userData.hoodLight = true;
        }
        if (mesh.name.startsWith('LIB_Office_Task_Lamp_') || mesh.name === 'LIB_Child_Task_Lamp') {
          mesh.material = mesh.material.clone();
          mesh.geometry.computeBoundingBox();
          // Identify the shade in lamp space before turning it with the desk.
          const bounds = mesh.geometry.boundingBox;
          const head = bounds.getCenter(new api.Vector3());
          head.x = bounds.min.x + .064;
          head.y = bounds.max.y - .074;
          mesh.material.userData.deskHead = head.applyMatrix4(mesh.matrixWorld);
        }
        for (const material of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
          if (!material.isMeshStandardMaterial) continue;
          materials.add(material);
          // These two exports supply greyscale height images in the RGB normal
          // slot. Sampling them as directions creates black flecks and glints.
          const part = mesh.parent.name + ' ' + mesh.name;
          if (/LIB_(Dining_Table_|Laundry_Washer_)/.test(part)) material.normalMap = null;
          if (material.name === 'Oak Natural') {
            material.roughnessMap = material.metalnessMap = null;
            material.roughness = .58;
          }
          if (material.name === 'WEB_LIBRARY_PBR_Oak_Floor') oak = material;
          if (material.name === 'WEB_DESIGN_LightOak' && mesh.parent.name === 'PART_R_L1_FLOOR') ground = mesh;
        }
      });
    }
    if (ground && oak?.map) {
      // The ground floor has empty UVs. Match the 2 m boards upstairs without
      // modifying the shared light-oak finish on other objects.
      const {uv, position} = ground.geometry.attributes;
      for (let i = 0; i < uv.count; i++) uv.setXY(i, -position.getZ(i) / 2, 1 - position.getX(i) / 2);
      uv.needsUpdate = true;
      ground.material = oak.clone();
      materials.add(ground.material);
    }
    for (const material of materials) {
      // Keep the microwave's thin glass layers visually separate.
      if (material.name === 'WEB_Vidro.001') {
        material.polygonOffset = true;
        material.polygonOffsetUnits = -6;
      }
      // A shared fabric normal map needs this adjustment once per material.
      if (material.name === 'Fabric' && material.normalMap) material.normalScale.multiplyScalar(.35);
      if (material.name === 'FabricDenim003_3K') {
        // Exported roughness averages 0.02, producing mirror-like flashes on folds.
        material.roughnessMap = null;
        material.roughness = .86;
        material.normalScale.multiplyScalar(.45);
      }
      if (volume.value) {
        material.onBeforeCompile = shade;
        const key = material.name === 'WEB_LIBRARY_PBR_Oak_Floor' ? 'room-oak'
          : material.userData.deskHead ? 'room-desk' : 'room-field';
        material.customProgramCacheKey = () => key;
      }
      // The library's reading sconces use a very high emission intended for Blender.
      if (material.name === 'Emmision.001') material.emissiveIntensity = 0;
      // Refraction on the small sconce covers would force a second scene pass.
      const shadeGlass = material.transmission && material.name === 'Procedural glass material for every use';
      if (shadeGlass) {
        material.transmission = 0;
        material.transparent = true;
        material.opacity = .22;
        material.depthWrite = false;
        material.forceSinglePass = true;
        material.roughness = .24;
      }
      let strength = 0;
      if (shadeGlass) strength = 4.5;
      if (bulb.test(material.name)) strength = 12;
      if (material.userData.hoodLight) strength = 5;
      if (!volume.value && ceiling.test(material.name)) strength = 4;
      if (strength) {
        emitters.push({material, strength, shadeGlass, color: material.emissive.clone(),
          intensity: material.emissiveIntensity, opacity: material.opacity});
      }
      if (/(Oak_Floor|Warm_Stone|Warm_Plaster)$/.test(material.name) && material.map) {
        material.map.anisotropy = 2;
      }
    }
    api.markDirty();
  }

  window.HOUSE_LIGHTING = {
    prepare,
    get ready() { return !!volume.value; },
    setNight(active) {
      night.value = Number(active);
      for (const {material, strength, shadeGlass, color, intensity, opacity} of emitters) {
        if (active) material.emissive.setHex(0xffce91);
        else material.emissive.copy(color);
        material.emissiveIntensity = active ? strength : intensity;
        if (shadeGlass) material.opacity = active ? .62 : opacity;
      }
    },
    setElectrical(active) { electrical.value = Number(active); }
  };
})();
