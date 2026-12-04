/**
 * Lemon Studio — a photographic 2.5D relight.
 *
 * Pipeline per frame:
 *   relight (HDR half-float RT) -> bright pass -> blur H -> blur V -> composite
 *
 * Everything the lights touch comes from the photograph: the cutout gives the
 * silhouette, its luminance high-pass gives the pores, the silhouette's
 * distance transform gives the dome, and the low-frequency illuminant is
 * divided back out so the new lights are not fighting the original capture.
 */
import * as THREE from 'three';
import GUI from 'lil-gui';
import {
  QUAD_VERT, RELIGHT_FRAG, BRIGHT_FRAG, BLUR_FRAG, COMPOSITE_FRAG,
} from './shaders.js';
import { DEFAULT, PRESETS, PRESET_NAMES, TONE_MAPS } from './presets.js';

const canvas = document.getElementById('app');
const loadingEl = document.getElementById('loading');
const fpsEl = document.getElementById('fps');
const hintEl = document.getElementById('hint');

/* ------------------------------------------------------------------ state */

const state = {
  ...DEFAULT,
  source: 'best',
  preset: 'Studio',
};

/* --------------------------------------------------------------- renderer */

const renderer = new THREE.WebGLRenderer({
  canvas, antialias: false, alpha: false, powerPreference: 'high-performance',
  preserveDrawingBuffer: true,   // lets "save PNG" grab the exact frame
});
renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
renderer.debug.checkShaderErrors = true;

const scene = new THREE.Scene();
const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
quad.frustumCulled = false;
scene.add(quad);

/* --------------------------------------------------------------- uniform */

const V3 = () => new THREE.Vector3();
const C = () => new THREE.Color();

const U = {
  // framing
  uRes: { value: new THREE.Vector2(1, 1) },
  uImageAspect: { value: 1 },
  uFit: { value: 0 },
  uZoom: { value: 1 },
  uPan: { value: new THREE.Vector2() },
  // textures
  uAlbedo: { value: null },
  uNrma: { value: null },
  uDome: { value: null },
  uHsit: { value: null },
  // lights
  uLightDir: { value: [V3(), V3(), V3()] },
  uLightColor: { value: [C(), C(), C()] },
  uLightIntensity: { value: [0, 0, 0] },
  uLightSize: { value: [0, 0, 0] },
  uWrap: { value: 0 },
  // environment
  uAmbient: { value: 0 },
  uAmbientColor: { value: C() },
  uAmbientTop: { value: C() },
  uReflect: { value: 0 },
  uBgColor: { value: C() },
  uBgLevel: { value: 1 },
  uBackdrop: { value: 0 },
  // skin
  uDomeAmount: { value: 0 },
  uPores: { value: 0 },
  uRough: { value: 0 },
  uWaxy: { value: 0 },
  uSss: { value: 0 },
  uRim: { value: 0 },
  uSheen: { value: 0 },
  uAo: { value: 0 },
  uSat: { value: 1 },
  uSssColor: { value: C() },
  uRimColor: { value: C() },
  uSheenColor: { value: C() },
  uTint: { value: C() },
  uDelight: { value: 0 },
  uDeGlare: { value: 0 },
};

const relightMat = new THREE.ShaderMaterial({
  vertexShader: QUAD_VERT,
  fragmentShader: RELIGHT_FRAG,
  uniforms: {
    uRes: U.uRes, uImageAspect: U.uImageAspect, uFit: U.uFit, uZoom: U.uZoom,
    uPan: U.uPan, uAlbedo: U.uAlbedo, uNrma: U.uNrma, uDome: U.uDome, uHsit: U.uHsit,
    uLightDir: U.uLightDir, uLightColor: U.uLightColor,
    uLightIntensity: U.uLightIntensity, uLightSize: U.uLightSize,
    uWrap: U.uWrap, uAmbient: U.uAmbient, uAmbientColor: U.uAmbientColor,
    uAmbientTop: U.uAmbientTop, uReflect: U.uReflect,
    uBgColor: U.uBgColor, uBgLevel: U.uBgLevel, uBackdrop: U.uBackdrop,
    uDomeAmount: U.uDomeAmount, uPores: U.uPores, uRough: U.uRough, uWaxy: U.uWaxy,
    uSss: U.uSss, uRim: U.uRim, uSheen: U.uSheen, uAo: U.uAo, uSat: U.uSat,
    uSssColor: U.uSssColor, uRimColor: U.uRimColor, uSheenColor: U.uSheenColor,
    uTint: U.uTint, uDelight: U.uDelight, uDeGlare: U.uDeGlare,
  },
  depthTest: false, depthWrite: false,
});

const brightMat = new THREE.ShaderMaterial({
  vertexShader: QUAD_VERT, fragmentShader: BRIGHT_FRAG,
  uniforms: { uScene: { value: null }, uThreshold: { value: 1 } },
  depthTest: false, depthWrite: false,
});

const blurMat = new THREE.ShaderMaterial({
  vertexShader: QUAD_VERT, fragmentShader: BLUR_FRAG,
  uniforms: { uTex: { value: null }, uDir: { value: new THREE.Vector2() } },
  depthTest: false, depthWrite: false,
});

const compMat = new THREE.ShaderMaterial({
  vertexShader: QUAD_VERT, fragmentShader: COMPOSITE_FRAG,
  uniforms: {
    uScene: { value: null }, uBloom: { value: null },
    uBloomAmount: { value: 0.2 }, uExposure: { value: 1 }, uToneMap: { value: 3 },
    uContrast: { value: 1 }, uSat: { value: 1 }, uVignette: { value: 0.3 },
    uGrain: { value: 0.012 }, uTime: { value: 0 },
  },
  depthTest: false, depthWrite: false,
});

/* ------------------------------------------------------------ rendertargets */

const rtOpts = {
  type: THREE.HalfFloatType,
  minFilter: THREE.LinearFilter,
  magFilter: THREE.LinearFilter,
  depthBuffer: false,
  stencilBuffer: false,
  colorSpace: THREE.LinearSRGBColorSpace,
};

let rtScene = new THREE.WebGLRenderTarget(1, 1, rtOpts);
let rtBright = new THREE.WebGLRenderTarget(1, 1, rtOpts);
let rtA = new THREE.WebGLRenderTarget(1, 1, rtOpts);
let rtB = new THREE.WebGLRenderTarget(1, 1, rtOpts);

const size = new THREE.Vector2();

function resize() {
  const dpr = Math.min(window.devicePixelRatio || 1, state.maxPixelRatio);
  renderer.setPixelRatio(dpr * state.renderScale);
  renderer.setSize(window.innerWidth, window.innerHeight, false);
  renderer.getDrawingBufferSize(size);

  const w = Math.max(1, Math.floor(size.x));
  const h = Math.max(1, Math.floor(size.y));
  rtScene.setSize(w, h);

  const bw = Math.max(1, Math.floor(w / 4));
  const bh = Math.max(1, Math.floor(h / 4));
  rtBright.setSize(bw, bh);
  rtA.setSize(bw, bh);
  rtB.setSize(bw, bh);

  U.uRes.value.set(w, h);
}

window.addEventListener('resize', () => { resize(); });

/* ------------------------------------------------------------- asset load */

const texLoader = new THREE.TextureLoader();
const texCache = new Map();

function loadTex(url, srgb = false) {
  const key = url + (srgb ? '|s' : '');
  if (texCache.has(key)) return Promise.resolve(texCache.get(key));
  return new Promise((resolve, reject) => {
    texLoader.load(url, (t) => {
      t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      t.minFilter = THREE.LinearFilter;
      t.magFilter = THREE.LinearFilter;
      t.generateMipmaps = false;
      t.wrapS = THREE.ClampToEdgeWrapping;
      t.wrapT = THREE.ClampToEdgeWrapping;
      t.anisotropy = 1;
      t.needsUpdate = true;
      texCache.set(key, t);
      resolve(t);
    }, undefined, reject);
  });
}

let metaIndex = {};
let currentAspect = 1;

async function applySource(name) {
  loadingEl.classList.remove('done');
  const dir = `assets/${name}`;
  const [albedo, nrma, dome, hsit] = await Promise.all([
    loadTex(`${dir}/albedo.png`, true),
    loadTex(`${dir}/nrma.png`),
    loadTex(`${dir}/dome.png`),
    loadTex(`${dir}/hsit.png`),
  ]);
  U.uAlbedo.value = albedo;
  U.uNrma.value = nrma;
  U.uDome.value = dome;
  U.uHsit.value = hsit;

  const meta = metaIndex[name];
  if (meta) {
    currentAspect = meta.aspect;
    U.uImageAspect.value = meta.aspect;
    if (hudSrc) {
      hudSrc.textContent = `${meta.source} · ${meta.width}×${meta.height} · cutout`
        + ` · ${(meta.coverage * 100).toFixed(0)}% subject`;
    }
  }
  loadingEl.classList.add('done');
}

/* ------------------------------------------------------------ state -> GPU */

const lightKeys = ['key', 'fill', 'rim'];
const scratchDir = [V3(), V3(), V3()];

function syncUniforms() {
  U.uFit.value = state.fit === 'cover' ? 1 : 0;
  U.uZoom.value = state.zoom;
  U.uPan.value.set(state.panX, state.panY);
  U.uImageAspect.value = currentAspect;

  for (let i = 0; i < 3; i++) {
    const k = lightKeys[i];
    const az = THREE.MathUtils.degToRad(state[`${k}Azimuth`]);
    const el = THREE.MathUtils.degToRad(state[`${k}Elevation`]);
    const ce = Math.cos(el);
    scratchDir[i].set(ce * Math.sin(az), Math.sin(el), ce * Math.cos(az)).normalize();
    U.uLightDir.value[i].copy(scratchDir[i]);
    U.uLightColor.value[i].set(state[`${k}Color`]);
    U.uLightIntensity.value[i] = state[`${k}Intensity`];
    U.uLightSize.value[i] = state[`${k}Size`];
  }

  U.uWrap.value = state.wrap;
  U.uAmbient.value = state.ambient;
  U.uAmbientColor.value.set(state.ambientColor);
  U.uAmbientTop.value.set(state.ambientTop);
  U.uReflect.value = state.reflect;
  U.uBgColor.value.set(state.bgColor);
  U.uBgLevel.value = state.bgLevel;
  U.uBackdrop.value = state.backdrop;

  U.uDomeAmount.value = state.dome;
  U.uPores.value = state.pores;
  U.uRough.value = state.rough;
  U.uWaxy.value = state.waxy;
  U.uSss.value = state.sss;
  U.uRim.value = state.edgeGlow;
  U.uSheen.value = state.sheen;
  U.uAo.value = state.ao;
  U.uSat.value = state.sat;
  U.uSssColor.value.set(state.sssColor);
  U.uRimColor.value.set(state.edgeColor);
  U.uSheenColor.value.set(state.sheenColor);
  U.uTint.value.set(state.tint);
  U.uDelight.value = state.delight;
  U.uDeGlare.value = state.deGlare;

  compMat.uniforms.uBloomAmount.value = state.bloom;
  compMat.uniforms.uExposure.value = state.exposure;
  compMat.uniforms.uToneMap.value = state.toneMapping;
  compMat.uniforms.uContrast.value = state.contrast;
  compMat.uniforms.uSat.value = state.satPost;
  compMat.uniforms.uVignette.value = state.vignette;
  compMat.uniforms.uGrain.value = state.grain;
  brightMat.uniforms.uThreshold.value = state.bloomThreshold;
}

/* ------------------------------------------------------------------ render */

const elapsed = { t0: performance.now() };
let frames = 0, fpsClock = performance.now(), fpsValue = 0;

function frame(now) {
  syncUniforms();

  // 1. relight -> HDR
  quad.material = relightMat;
  renderer.setRenderTarget(rtScene);
  renderer.render(scene, camera);

  // 2. bloom chain
  if (state.bloom > 0.0005) {
    brightMat.uniforms.uScene.value = rtScene.texture;
    quad.material = brightMat;
    renderer.setRenderTarget(rtBright);
    renderer.render(scene, camera);

    const bw = rtBright.width, bh = rtBright.height;
    const rad = state.bloomRadius;

    blurMat.uniforms.uTex.value = rtBright.texture;
    blurMat.uniforms.uDir.value.set(rad / bw, 0);
    quad.material = blurMat;
    renderer.setRenderTarget(rtA);
    renderer.render(scene, camera);

    blurMat.uniforms.uTex.value = rtA.texture;
    blurMat.uniforms.uDir.value.set(0, rad / bh);
    renderer.setRenderTarget(rtB);
    renderer.render(scene, camera);

    compMat.uniforms.uBloom.value = rtB.texture;
  } else {
    compMat.uniforms.uBloom.value = rtBright.texture;
  }

  // 3. composite -> screen
  compMat.uniforms.uScene.value = rtScene.texture;
  compMat.uniforms.uTime.value = (now - elapsed.t0) / 1000;
  quad.material = compMat;
  renderer.setRenderTarget(null);
  renderer.render(scene, camera);

  // fps
  frames++;
  if (now - fpsClock > 500) {
    fpsValue = Math.round((frames * 1000) / (now - fpsClock));
    frames = 0;
    fpsClock = now;
    fpsEl.textContent = `${fpsValue} fps`;
  }
  requestAnimationFrame(frame);
}

/* --------------------------------------------------------------------- GUI */

const gui = new GUI({ title: 'Lemon Studio' });
gui.domElement.style.setProperty('--width', '276px');
gui.domElement.classList.add('lemon-gui');

const refresh = () => gui.controllersRecursive().forEach((c) => c.updateDisplay());

function folder(title) {
  const f = gui.addFolder(title);
  f._keys = [];
  return f;
}

function num(f, key, min, max, step, label) {
  f.add(state, key, min, max, step).name(label || key);
  f._keys.push(key);
}

function col(f, key, label) {
  f.addColor(state, key).name(label || key);
  f._keys.push(key);
}

function resetButton(f) {
  if (!f._keys.length) return;
  f.add({
    reset() {
      for (const k of f._keys) state[k] = DEFAULT[k];
      refresh();
      syncUniforms();
    },
  }, 'reset').name('↺ reset');
}

/* --- preset ------------------------------------------------------------- */
const fPreset = folder('preset');
fPreset.add(state, 'preset', PRESET_NAMES).name('preset').onChange((name) => {
  applyPreset(name, false);
});
let reelTimer = null;
const reelCtl = fPreset.add({
  reel() { toggleReel(); },
}, 'reel').name('▶ play / stop reel (Esc)');

fPreset.add({
  copy() {
    const json = JSON.stringify(state);
    navigator.clipboard?.writeText(json).then(
      () => toast('settings copied'),
      () => window.prompt('copy settings JSON', json),
    );
  },
}, 'copy').name('copy JSON');

fPreset.add({
  save() {
    canvas.toBlob((blob) => {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `lemon-${state.source}-${state.preset.replace(/\s+/g, '-')}.png`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 4000);
      toast('frame saved');
    }, 'image/png');
  },
}, 'save').name('save PNG');

fPreset.add({
  paste() {
    const apply = (txt) => {
      try {
        const obj = JSON.parse(txt);
        Object.assign(state, DEFAULT, obj);
        state.preset = PRESET_NAMES.includes(obj.preset) ? obj.preset : 'Custom';
        refresh(); syncUniforms();
        if (obj.source && obj.source !== state.source) selectSource(obj.source);
        toast('settings pasted');
      } catch (e) {
        toast('could not parse pasted JSON');
      }
    };
    if (navigator.clipboard?.readText) {
      navigator.clipboard.readText().then(apply, () => {
        const t = window.prompt('paste settings JSON', '');
        if (t) apply(t);
      });
    } else {
      const t = window.prompt('paste settings JSON', '');
      if (t) apply(t);
    }
  },
}, 'paste').name('paste JSON');

/* --- source ------------------------------------------------------------- */
const fSource = folder('source');
const hudSrc = document.getElementById('hudSrc');
let sourceCtl = null;

function selectSource(name) {
  state.source = name;
  if (sourceCtl) sourceCtl.updateDisplay();
  applySource(name).catch((e) => {
    console.error(e);
    hintEl.textContent = 'failed to load ' + name;
    hintEl.classList.add('show');
  });
}

/* --- lights ------------------------------------------------------------- */
function lightFolder(parent, key, label) {
  const f = parent.addFolder(label);
  f._keys = [];
  f.add(state, `${key}Intensity`, 0, 8, 0.01).name('intensity');
  f.add(state, `${key}Azimuth`, -180, 180, 0.5).name('azimuth');
  f.add(state, `${key}Elevation`, -89, 89, 0.5).name('elevation');
  f.add(state, `${key}Size`, 0, 1, 0.01).name('size (soft)');
  f.addColor(state, `${key}Color`).name('color');
  f._keys.push(`${key}Intensity`, `${key}Azimuth`, `${key}Elevation`, `${key}Size`, `${key}Color`);
  resetButton(f);
  return f;
}

const fLights = folder('lights');
fLights.add(state, 'followCursor').name('follow cursor');
fLights.add(state, 'wrap', 0, 1, 0.01).name('diffuse wrap');
fLights._keys.push('followCursor', 'wrap');
lightFolder(fLights, 'key', 'Key');
lightFolder(fLights, 'fill', 'Fill');
lightFolder(fLights, 'rim', 'Rim / back');
resetButton(fLights);

/* --- environment -------------------------------------------------------- */
const fEnv = folder('environment');
num(fEnv, 'ambient', 0, 3, 0.01, 'ambient');
col(fEnv, 'ambientColor', 'ambient colour (low)');
col(fEnv, 'ambientTop', 'ambient colour (high)');
num(fEnv, 'reflect', 0, 2, 0.01, 'reflections');
col(fEnv, 'bgColor', 'background');
num(fEnv, 'bgLevel', 0, 3, 0.01, 'background level');
num(fEnv, 'backdrop', 0, 2, 0.01, 'backdrop sweep');
resetButton(fEnv);

/* --- skin --------------------------------------------------------------- */
const fSkin = folder('skin');
num(fSkin, 'delight', 0, 1, 0.01, 'de-light');
num(fSkin, 'deGlare', 0, 1.5, 0.01, 'de-glare');
num(fSkin, 'dome', 0, 1.5, 0.01, 'roundness');
num(fSkin, 'pores', 0, 2, 0.01, 'pores strength');
num(fSkin, 'ao', 0, 1, 0.01, 'cavity ao');
num(fSkin, 'waxy', 0, 3, 0.01, 'waxy specular');
num(fSkin, 'rough', 0.02, 1, 0.01, 'roughness');
num(fSkin, 'sheen', 0, 1.5, 0.01, 'velvet sheen');
col(fSkin, 'sheenColor', 'sheen colour');
num(fSkin, 'sss', 0, 3, 0.01, 'translucency');
col(fSkin, 'sssColor', 'flesh colour');
num(fSkin, 'edgeGlow', 0, 3, 0.01, 'edge glow');
col(fSkin, 'edgeColor', 'edge colour');
num(fSkin, 'sat', 0, 2, 0.01, 'saturation');
col(fSkin, 'tint', 'tint');
resetButton(fSkin);

/* --- post --------------------------------------------------------------- */
const fPost = folder('post');
num(fPost, 'exposure', 0.1, 3, 0.01, 'exposure');
fPost.add(state, 'toneMapping', TONE_MAPS).name('tone mapping');
fPost._keys.push('toneMapping');
num(fPost, 'bloom', 0, 1.5, 0.01, 'bloom intensity');
num(fPost, 'bloomThreshold', 0, 3, 0.01, 'bloom threshold');
num(fPost, 'bloomRadius', 0.2, 4, 0.05, 'bloom radius');
num(fPost, 'vignette', 0, 1.5, 0.01, 'vignette');
num(fPost, 'grain', 0, 0.1, 0.001, 'grain');
num(fPost, 'contrast', 0.5, 1.6, 0.01, 'contrast');
num(fPost, 'satPost', 0, 2, 0.01, 'saturation');
resetButton(fPost);

/* --- camera ------------------------------------------------------------- */
const fCam = folder('camera');
fCam.add(state, 'fit', ['contain', 'cover']).name('fit');
fCam._keys.push('fit');
num(fCam, 'zoom', 0.4, 4, 0.01, 'zoom');
num(fCam, 'panX', -1, 1, 0.005, 'pan x');
num(fCam, 'panY', -1, 1, 0.005, 'pan y');
resetButton(fCam);

/* --- performance -------------------------------------------------------- */
const fPerf = folder('performance');
const QUALITY = {
  Ultra: { renderScale: 1.0, maxPixelRatio: 2 },
  High: { renderScale: 1.0, maxPixelRatio: 1.5 },
  Medium: { renderScale: 0.85, maxPixelRatio: 1.25 },
  Mobile: { renderScale: 0.7, maxPixelRatio: 1.0 },
};
const perfState = { quality: 'Ultra' };
fPerf.add(perfState, 'quality', Object.keys(QUALITY)).name('quality preset').onChange((q) => {
  Object.assign(state, QUALITY[q]);
  resize();
  refresh();
});
num(fPerf, 'renderScale', 0.4, 2, 0.05, 'render scale');
fPerf.controllers.at(-1).onFinishChange(() => resize());
num(fPerf, 'maxPixelRatio', 0.5, 3, 0.05, 'max pixel ratio');
fPerf.controllers.at(-1).onFinishChange(() => resize());
resetButton(fPerf);

/* --- presets ------------------------------------------------------------ */

function applyPreset(name, refreshGui = true) {
  const p = PRESETS.find((x) => x.name === name);
  if (!p) return;
  const src = state.source;
  Object.assign(state, DEFAULT, p.values);
  state.source = src;
  state.preset = name;
  if (refreshGui) refresh();
  syncUniforms();
}

function toggleReel() {
  if (reelTimer) {
    clearInterval(reelTimer);
    reelTimer = null;
    reelCtl.name('▶ play / stop reel (Esc)');
    return;
  }
  let i = PRESET_NAMES.indexOf(state.preset);
  if (i < 0) i = 0;
  reelCtl.name('■ stop reel (Esc)');
  reelTimer = setInterval(() => {
    i = (i + 1) % PRESET_NAMES.length;
    fPreset.controllers[0].setValue(PRESET_NAMES[i]);
  }, 3800);
}

window.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && reelTimer) toggleReel();
});

/* ------------------------------------------------------------------- toast */

let toastTimer = null;
function toast(msg) {
  hintEl.textContent = msg;
  hintEl.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    hintEl.classList.remove('show');
    hintEl.textContent = 'drag to move the light · scroll to zoom · shift-drag to pan';
  }, 1600);
}

/* --------------------------------------------------------------- pointer */

let dragging = false;
let mode = 'light';
let lastX = 0, lastY = 0;

canvas.addEventListener('pointerdown', (e) => {
  dragging = true;
  mode = e.shiftKey || e.button === 1 ? 'pan' : 'light';
  lastX = e.clientX; lastY = e.clientY;
  try { canvas.setPointerCapture(e.pointerId); } catch (_) {}
  canvas.classList.add('grabbing');
  hintEl.classList.remove('show');
});

canvas.addEventListener('pointerup', (e) => {
  dragging = false;
  canvas.classList.remove('grabbing');
  try { canvas.releasePointerCapture(e.pointerId); } catch (_) {}
});

canvas.addEventListener('pointermove', (e) => {
  if (dragging) {
    const dx = e.clientX - lastX;
    const dy = e.clientY - lastY;
    lastX = e.clientX; lastY = e.clientY;
    if (mode === 'pan') {
      state.panX += dx / window.innerHeight;
      state.panY -= dy / window.innerHeight;
    } else {
      state.keyAzimuth = wrapDeg(state.keyAzimuth - dx * 0.4);
      state.keyElevation = THREE.MathUtils.clamp(state.keyElevation + dy * 0.4, -89, 89);
    }
    refresh();
  } else if (state.followCursor) {
    const nx = (e.clientX / window.innerWidth) * 2 - 1;
    const ny = (e.clientY / window.innerHeight) * 2 - 1;
    state.keyAzimuth = wrapDeg(nx * 120);
    state.keyElevation = THREE.MathUtils.clamp(-ny * 70, -89, 89);
    refresh();
  }
});

canvas.addEventListener('wheel', (e) => {
  e.preventDefault();
  state.zoom = THREE.MathUtils.clamp(state.zoom * Math.exp(-e.deltaY * 0.0012), 0.4, 4);
  refresh();
}, { passive: false });

function wrapDeg(d) {
  return ((d + 180) % 360 + 360) % 360 - 180;
}

/* ------------------------------------------------------- console playground */

// Open devtools and poke at it:
//   __lemon.set({ keyIntensity: 2, dome: 1.2 })
//   __lemon.preset('Backlit')
//   JSON.stringify(__lemon.state)
window.__lemon = {
  state,
  DEFAULT,
  PRESETS,
  applyPreset,
  preset: (n) => applyPreset(n),
  selectSource,
  syncUniforms,
  refresh,
  set(obj) {
    Object.assign(state, obj);
    refresh();
    syncUniforms();
  },
};

/* -------------------------------------------------------------------- boot */

async function boot() {
  try {
    const res = await fetch('assets/index.json');
    metaIndex = await res.json();
  } catch (e) {
    console.warn('no assets/index.json', e);
  }

  const names = Object.keys(metaIndex);
  if (names.length) {
    state.source = names[0];
    sourceCtl = fSource.add(state, 'source', names).name('image');
    sourceCtl.onChange((name) => selectSource(name));
    sourceCtl.updateDisplay();
  }

  // on a phone the panel would sit on top of the subject, so start collapsed
  if (window.innerWidth < 720) gui.close();

  // always start from a known look
  applyPreset('Studio');
  state.source = names[0] || 'best';
  await applySource(state.source);
  resize();
  syncUniforms();
  requestAnimationFrame(frame);
  setTimeout(() => hintEl.classList.add('show'), 400);
  setTimeout(() => hintEl.classList.remove('show'), 6000);
}

boot().catch((e) => {
  console.error(e);
  loadingEl.textContent = 'failed: ' + e.message;
});
