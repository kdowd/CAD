# Lemon Studio

An interactive relighting of a single lemon photograph, in the spirit of
[raspberry.luruke.com](https://raspberry.luruke.com/): a dark full-bleed canvas,
a settings panel down the right-hand side, presets, and an fps counter.

The difference is that there is no 3D model here. Everything comes out of one
photograph — `bestLemon.jpg` — which gets pulled apart into a cutout, a de-lit
albedo, a pore-relief normal field, a cavity-occlusion map and a silhouette
dome. Three movable lights plus bloom / depth-of-field-free grading do the rest.

![Studio preset](preview/studio.png)

## Run it

ES modules and textures need a real HTTP origin, so `file://` will not work:

```sh
cd lemon-studio
python3 -m http.server 8123
# open http://127.0.0.1:8123/
```

No build step, no network at runtime — three.js and lil-gui are vendored in
`vendor/`.

## Using it

- **drag** the canvas to swing the key light around the fruit
- **scroll** to zoom, **shift-drag** to pan
- **esc** stops the preset reel
- `follow cursor` turns the key light into a headlight that tracks the pointer
- every folder has its own **↺ reset**; `copy JSON` / `paste JSON` round-trip a
  whole look so you can keep one you like, and `save PNG` writes the exact frame

14 presets, from `Studio` through `Dark`, `Backlit`, `White`, `Golden hour`,
`Gloss`, `Neon`, `Lantern`, `Ember`, `Sunset`, `Graphite` to `Matte` — see
`preview/presets.png`.

### Console playground

`window.__lemon` is exposed for poking at the state directly:

```js
__lemon.set({ keyIntensity: 2.2, dome: 1.4, pores: 1.6 })
__lemon.applyPreset('Gloss')
__lemon.selectSource('third')
JSON.stringify(__lemon.state)      // paste into the panel to restore it
```

## How it works

### 1. Asset build (`tools/build_assets.py`)

Run it again if you change the source image or the thresholds:

```sh
python3 tools/build_assets.py
```

For each source it writes four packed textures plus `meta.json`:

| Texture | Channels | What it is |
|---|---|---|
| `albedo.png` | RGB + A | colour, and an anti-aliased cutout alpha |
| `nrma.png` | R,G = micro normal xy · B = cavity AO · A = glare | rind relief + baked-highlight mask |
| `dome.png` | RGB | inflated-silhouette normal (macro form) |
| `hsit.png` | R = illuminant · G = pore height · B = thickness | de-lighting + rim translucency |

The interesting bits:

- **Matte.** The white / checkerboard backdrop and the soft cast shadow are both
  achromatic, while the fruit, leaf and stem all carry colour — so saturation is
  the reliable cue, plus a border-connected flood fill and hole filling. Edges
  come from a signed distance field, and the white matte is subtracted out of
  the colour so there is no fringe.
- **De-lighting.** The low-frequency illuminant is divided back out
  (`de-light` slider), so a new light does not fight the studio lighting that is
  already baked into the photo.
- **De-glare.** A photo's specular highlight cannot move. Broad, desaturated
  bright zones are measured on a low-pass and stored so the shader can subtract
  them (`de-glare` slider) — the highlight you see is then the one being drawn.
- **Pore relief** is a median-filtered luminance high-pass, which is why the
  watermark printed across the source does not turn into fake bumps: the
  watermark is achromatic and thin, the pores are not.
- **Dome.** Derived from a blurred mask *squared*, not a distance transform — a
  distance transform turns the leaf into a sausage. Thin appendages stay flat,
  broad areas inflate.
- **Thickness** is the distance from the silhouette, used to concentrate
  transmission on the rim (the peel is centimetres thick in the middle).

### 2. Shading (`src/shaders.js`)

```
relight (half-float HDR)  ->  bright pass  ->  blur H  ->  blur V  ->  composite
```

The relight pass blends the flat plane, the dome normal and the micro normal,
then runs three lights (key / fill / rim) with wrapped diffuse, GGX specular, a
soft-box reflection lobe for the waxy sheen, rim translucency, velvet sheen and
a hemisphere ambient. The composite pass adds bloom, exposure, tone mapping
(Linear / Reinhard / ACES / Khronos PBR Neutral), saturation, contrast, vignette
and grain, then encodes sRGB.

Normal maps are authored for a y-up sampling axis to match the shader.

## The three sources

The `image` dropdown switches between the three lemon photos in the workspace,
each run through the same pipeline. `third` and `second` are the clean,
watermark-free images, but the originals are tiny (311×242 and 264×354 after
cropping), so they go soft when scaled up. `bestLemon.jpg` is the only
high-resolution one — and it is a **watermarked Adobe Stock comp**, so treat its
appearance here as a test asset rather than something to publish. Its watermark
is faintly visible across the rind under a strong specular.

## Files

```
index.html          shell, design tokens, lil-gui theme
src/main.js         renderer, passes, GUI, presets, pointer, console API
src/shaders.js      GLSL for relight / bloom / composite
src/presets.js      default state + the 14 presets
assets/<source>/    generated textures (rebuild with tools/build_assets.py)
vendor/             three.js 0.187, lil-gui 0.21
tools/build_assets.py   photo -> textures
tools/cdp.py            headless-Chrome screenshot/console harness used while building
tools/sheet.js          renders the 14-preset contact sheet in-page
```

## Where to tune next

Open threads from the first pass, roughly in order of payoff:

- **Preset intensities.** Every number in `src/presets.js` was tuned by eye against
  `Studio`. The warm/moody ones (`Lantern`, `Ember`, `Sunset`, `Neon`) are the
  weakest — a coloured key destroys the peel's yellow, so the rule that works is
  *white key, colour in the fill/rim/ambient*. Warm keys also clip the red
  channel first, so they need a lower `exposure` than the neutral presets.
- **`Backlit`.** Currently a stylisation: a 0.55 key for form plus a strong rim.
  There is no photographed shadow-side detail to reveal, so treat any further
  work here as art direction, not physics.
- **The specular character.** `rough` / `waxy` / `keySize` interact strongly —
  `rough` ~0.14 with `keySize` ~0.05 gives the broken glints across the pores;
  going much lower starts to look sparkly/noisy rather than waxy.
- **`de-glare` vs saturation.** Both fight the photograph's pale rind. If the
  upper-left still reads milky under a bright key, raise `de-glare` before
  raising `saturation` — the latter clips more readily.
- **Framing per source.** `zoom` 0.72 is tuned for `bestLemon`. The two AVIF
  sources have different aspect ratios and crop tighter, so they frame larger;
  a per-source default zoom would fix it.
- **Soft edges on the leaf.** The dome field keeps thin parts flat, which is
  right, but the leaf's own baked shading is still visible as a slight ridge.
  A gentler `sigma_body` in `tools/build_assets.py` would soften it.

Session-level working notes — environment quirks and the approaches that were
tried and rejected — are in [`../CONTEXT.md`](../CONTEXT.md).

Changing the look of the *photo itself* (matte thresholds, pore scale, glare
sensitivity) means re-running `python3 tools/build_assets.py`; changing the
shading or presets does not.

## Caveats

This is a relight of a photograph, not a render of an object. Turning the light
behind the fruit cannot invent the shadow detail that was never photographed, so
`Backlit` and `Lantern` are stylisations rather than physically correct
backlighting. The fps counter reads single digits under software rendering
(SwiftShader); on a real GPU this is a handful of full-screen passes and runs
easily at display rate.
