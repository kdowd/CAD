/**
 * Studio state + lighting presets.
 *
 * A preset is a partial override of DEFAULT, so this stays readable and
 * "copy JSON" round-trips the whole state. Numbers are tuned against DEFAULT:
 * the key light sits around 1.0 because the de-lit lemon albedo is already
 * bright, and anything much above ~1.3 pushes the tone mapper into desaturation.
 */

export const DEFAULT = {
  // framing
  fit: 'contain',
  zoom: 0.72,
  panX: 0.0,
  panY: 0.0,

  // lights
  followCursor: false,
  keyIntensity: 0.95,
  keyColor: '#fff4e2',
  keyAzimuth: -46,
  keyElevation: 32,
  keySize: 0.05,
  fillIntensity: 0.18,
  fillColor: '#cfe0ff',
  fillAzimuth: 68,
  fillElevation: 10,
  fillSize: 0.8,
  rimIntensity: 0.6,
  rimColor: '#ffffff',
  rimAzimuth: 168,
  rimElevation: 30,
  rimSize: 0.45,
  wrap: 0.2,

  // environment
  ambient: 0.14,
  ambientColor: '#332f29',
  ambientTop: '#9a9488',
  reflect: 0.4,
  bgColor: '#12151b',
  bgLevel: 1.0,
  backdrop: 0.75,

  // skin
  delight: 0.25,
  deGlare: 1.2,
  dome: 1.05,
  pores: 0.9,
  rough: 0.14,
  waxy: 2.2,
  sss: 0.25,
  sssColor: '#ffcc66',
  edgeGlow: 0.45,
  edgeColor: '#ffe9b4',
  sheen: 0.1,
  sheenColor: '#fff2c8',
  ao: 0.7,
  sat: 1.15,
  tint: '#ffffff',

  // post
  exposure: 1.0,
  toneMapping: 3,
  bloom: 0.22,
  bloomThreshold: 1.05,
  bloomRadius: 1.0,
  vignette: 0.4,
  grain: 0.012,
  contrast: 1.08,
  satPost: 1.06,

  // performance
  renderScale: 1.0,
  maxPixelRatio: 2,
};

export const TONE_MAPS = {
  'Linear': 0,
  'Reinhard': 1,
  'ACES Filmic': 2,
  'PBR Neutral': 3,
};

export const PRESETS = [
  {
    name: 'Studio',
    values: {},
  },

  {
    // big soft box, high fill — the catalogue look
    name: 'Softbox',
    values: {
      keyIntensity: 0.85, keyAzimuth: -30, keyElevation: 46, keySize: 0.6,
      fillIntensity: 0.45, fillAzimuth: 74, fillElevation: 4, fillSize: 0.9,
      rimIntensity: 0.35, rimElevation: 44,
      ambient: 0.3, ambientColor: '#37332c', ambientTop: '#c6c0b2', reflect: 0.7,
      bgColor: '#171a20', bgLevel: 1.0, backdrop: 0.95,
      waxy: 1.4, rough: 0.3, pores: 0.8, sss: 0.2, edgeGlow: 0.3,
      bloom: 0.14, vignette: 0.25, contrast: 1.04,
    },
  },

  {
    name: 'Dark',
    values: {
      keyIntensity: 1.35, keyAzimuth: -60, keyElevation: 40, keySize: 0.02,
      fillIntensity: 0.06, rimIntensity: 0.9, rimElevation: 36, rimSize: 0.3,
      ambient: 0.05, reflect: 0.7,
      bgColor: '#000000', bgLevel: 0.15, backdrop: 0.15,
      waxy: 2.6, rough: 0.1, sss: 0.15, edgeGlow: 0.3,
      bloom: 0.3, bloomThreshold: 0.9, vignette: 0.6, exposure: 0.95,
    },
  },

  {
    name: 'Backlit',
    values: {
      // a rim reading, not a flat glow: a real key gives the form, the light
      // behind does the halo
      keyIntensity: 0.55, keyColor: '#ffeedd', keyAzimuth: -30, keyElevation: 28, keySize: 0.1,
      fillIntensity: 0.06, fillAzimuth: 70, fillElevation: 5,
      rimIntensity: 1.15, rimColor: '#ffd9a0', rimAzimuth: 178, rimElevation: 4, rimSize: 0.3,
      ambient: 0.05, reflect: 0.5,
      bgColor: '#05070a', bgLevel: 0.4, backdrop: 0.4,
      sss: 0.55, sssColor: '#ffb347', edgeGlow: 0.75, edgeColor: '#ffd98a',
      delight: 0.15, waxy: 1.6, rough: 0.16, sat: 1.1,
      bloom: 0.34, bloomThreshold: 0.98, vignette: 0.55, exposure: 0.95,
    },
  },

  {
    name: 'White',
    values: {
      keyIntensity: 1.15, keyAzimuth: -32, keyElevation: 44, keySize: 0.5,
      fillIntensity: 0.8, fillAzimuth: 70, fillElevation: 8, fillSize: 0.9,
      rimIntensity: 0.4, rimElevation: 40,
      ambient: 0.62, ambientColor: '#d5dbe4', ambientTop: '#ffffff', reflect: 0.45,
      bgColor: '#eef0f3', bgLevel: 1.18, backdrop: 0.45,
      sss: 0.18, edgeGlow: 0.18, waxy: 1.6, rough: 0.2, sat: 1.22,
      bloom: 0.05, vignette: 0.05, contrast: 1.0, satPost: 1.04, exposure: 1.02,
    },
  },

  {
    name: 'Golden hour',
    values: {
      // white key from the front-right so the camera sees a lit fruit, warm
      // fill and rim carry the hour
      keyIntensity: 1.15, keyColor: '#fff2e2', keyAzimuth: 46, keyElevation: 22, keySize: 0.4,
      fillIntensity: 0.45, fillColor: '#ffb066', fillAzimuth: -70, fillElevation: 8,
      rimIntensity: 0.9, rimColor: '#ffd9a0', rimAzimuth: 160, rimElevation: 10,
      ambient: 0.22, ambientColor: '#4a3524', ambientTop: '#a8845c', reflect: 0.5,
      bgColor: '#171009', bgLevel: 1.0, backdrop: 0.9,
      sss: 0.35, sssColor: '#ff9f3c', edgeGlow: 0.4, edgeColor: '#ffc46b',
      delight: 0.3, sat: 1.12, waxy: 1.9, rough: 0.16,
      bloom: 0.28, bloomThreshold: 1.02, vignette: 0.42, exposure: 1.0,
    },
  },

  {
    name: 'Candy',
    values: {
      keyIntensity: 1.0, keyColor: '#fff0f6', keyAzimuth: -20, keyElevation: 50, keySize: 0.25,
      fillIntensity: 0.4, fillColor: '#ffc6e2', fillAzimuth: 84, fillElevation: -6,
      rimIntensity: 0.9, rimColor: '#b9e6ff', rimAzimuth: 196, rimElevation: 34,
      ambient: 0.28, ambientColor: '#4a2f42', ambientTop: '#ffd9ec', reflect: 0.7,
      bgColor: '#1b0f18', bgLevel: 1.0, backdrop: 0.85,
      sat: 1.3, waxy: 2.4, rough: 0.1, sheen: 0.25, sheenColor: '#ffd9ec',
      bloom: 0.35, bloomThreshold: 0.95, vignette: 0.35,
    },
  },

  {
    name: 'Gloss',
    values: {
      keyIntensity: 1.3, keyAzimuth: -52, keyElevation: 34, keySize: 0.0,
      fillIntensity: 0.1, rimIntensity: 0.7,
      ambient: 0.1, reflect: 0.9,
      bgColor: '#08090b', bgLevel: 0.4, backdrop: 0.3,
      waxy: 3.0, rough: 0.06, pores: 1.15, sss: 0.15, sheen: 0.05,
      bloom: 0.24, bloomThreshold: 1.15, vignette: 0.48,
    },
  },

  {
    name: 'Neon',
    values: {
      keyIntensity: 0.8, keyColor: '#fff6ec', keyAzimuth: -60, keyElevation: 20, keySize: 0.2,
      fillIntensity: 0.4, fillColor: '#ff4fd8', fillAzimuth: 80, fillElevation: -6,
      rimIntensity: 0.9, rimColor: '#7ce8ff', rimAzimuth: 172, rimElevation: 40,
      ambient: 0.1, ambientColor: '#12204a', ambientTop: '#2e2470', reflect: 0.85,
      bgColor: '#04040c', bgLevel: 0.7, backdrop: 0.6,
      sat: 1.02, waxy: 2.2, rough: 0.08,
      edgeGlow: 0.5, edgeColor: '#7ce8ff',
      bloom: 0.42, bloomThreshold: 0.95, vignette: 0.55, exposure: 0.98,
    },
  },

  {
    name: 'Lantern',
    values: {
      // almost no key: the glow is transmission, so the centre stays dark
      keyIntensity: 0.15, keyAzimuth: 30, keyElevation: 55,
      fillIntensity: 0.06, rimIntensity: 0.25,
      ambient: 0.04, reflect: 0.15,
      bgColor: '#070505', bgLevel: 0.5, backdrop: 0.3,
      sss: 2.2, sssColor: '#ff9a2e', edgeGlow: 0.9, edgeColor: '#ffb347',
      delight: 0.2, waxy: 0.8, rough: 0.4, sat: 1.15,
      bloom: 0.42, bloomThreshold: 0.9, vignette: 0.55, exposure: 1.05,
    },
  },

  {
    name: 'Ember',
    values: {
      keyIntensity: 0.95, keyColor: '#ffe2c4', keyAzimuth: -46, keyElevation: 20,
      fillIntensity: 0.3, fillColor: '#c04a10', fillAzimuth: 80, fillElevation: 4,
      rimIntensity: 1.0, rimColor: '#ff6a2a', rimAzimuth: 165, rimElevation: 16,
      ambient: 0.12, ambientColor: '#241009', ambientTop: '#6b2a10', reflect: 0.5,
      bgColor: '#0a0503', bgLevel: 0.6, backdrop: 0.5,
      sss: 0.35, sssColor: '#ff6a1e', edgeGlow: 0.5, edgeColor: '#ff8a3c',
      sat: 1.05, delight: 0.3, waxy: 1.8, rough: 0.18,
      bloom: 0.34, bloomThreshold: 0.95, vignette: 0.58, exposure: 0.98,
    },
  },

  {
    name: 'Sunset',
    values: {
      keyIntensity: 1.1, keyColor: '#fff0d8', keyAzimuth: 52, keyElevation: 16, keySize: 0.4,
      fillIntensity: 0.5, fillColor: '#8ab0e0', fillAzimuth: -80, fillElevation: 26,
      rimIntensity: 1.0, rimColor: '#ffb289', rimAzimuth: 155, rimElevation: 8,
      ambient: 0.26, ambientColor: '#3d2436', ambientTop: '#c07a72', reflect: 0.55,
      bgColor: '#1a0f16', bgLevel: 1.05, backdrop: 0.95,
      sss: 0.35, sssColor: '#ff9330', edgeGlow: 0.45, edgeColor: '#ffc07a',
      waxy: 2.0, rough: 0.14, sat: 1.04,
      bloom: 0.28, bloomThreshold: 1.02, vignette: 0.42, exposure: 1.0,
    },
  },

  {
    name: 'Graphite',
    values: {
      keyIntensity: 1.05, keyColor: '#eef2f7', keyAzimuth: -55, keyElevation: 44, keySize: 0.1,
      fillIntensity: 0.3, fillColor: '#9fb0c4',
      rimIntensity: 0.8, rimColor: '#cfe0ff', rimElevation: 36,
      ambient: 0.24, ambientColor: '#22262c', ambientTop: '#8f9aa6', reflect: 0.75,
      bgColor: '#15171a', bgLevel: 1.0, backdrop: 0.5,
      sat: 0.45, tint: '#e9eef5', waxy: 2.4, rough: 0.1,
      bloom: 0.18, vignette: 0.4, contrast: 1.1, exposure: 0.98,
    },
  },

  {
    name: 'Matte',
    values: {
      keyIntensity: 1.05, keyAzimuth: -36, keyElevation: 48, keySize: 0.6,
      fillIntensity: 0.5, fillAzimuth: 72, fillElevation: 6, fillSize: 0.9,
      rimIntensity: 0.5, rimElevation: 42,
      ambient: 0.34, ambientColor: '#2f3640', ambientTop: '#a9b8c6', reflect: 0.05,
      bgColor: '#121417', bgLevel: 1.0, backdrop: 0.6,
      waxy: 0.0, rough: 0.7, pores: 1.3, sheen: 0.45, sss: 0.3,
      bloom: 0.05, vignette: 0.28,
    },
  },
];

export const PRESET_NAMES = PRESETS.map((p) => p.name);
