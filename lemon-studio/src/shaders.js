/**
 * Shaders for Lemon Studio.
 *
 * The whole look is one "2.5D relight" pass: the photograph supplies colour and
 * micro relief, a silhouette-derived dome field supplies macro form, and the
 * lights do the rest. Everything renders into a linear HDR target, then bloom
 * + grading happen on the way to the screen.
 */

export const QUAD_VERT = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}
`;

/* ------------------------------------------------------------------ relight */

export const RELIGHT_FRAG = /* glsl */ `
precision highp float;

varying vec2 vUv;

uniform vec2  uRes;
uniform float uImageAspect;
uniform float uFit;        // 0 = contain, 1 = cover
uniform float uZoom;
uniform vec2  uPan;

uniform sampler2D uAlbedo;  // rgb colour, a cutout
uniform sampler2D uNrma;    // rg micro normal, b cavity ao
uniform sampler2D uDome;    // rgb dome normal
uniform sampler2D uHsit;    // r illuminant, g pore height, b thickness

uniform vec3  uLightDir[3];
uniform vec3  uLightColor[3];
uniform float uLightIntensity[3];
uniform float uLightSize[3];

uniform float uWrap;
uniform float uAmbient;
uniform vec3  uAmbientColor;
uniform vec3  uAmbientTop;
uniform float uReflect;

uniform vec3  uBgColor;
uniform float uBgLevel;
uniform float uBackdrop;

uniform float uDomeAmount;
uniform float uPores;
uniform float uRough;
uniform float uWaxy;
uniform float uSss;
uniform float uRim;
uniform float uSheen;
uniform float uAo;
uniform float uSat;
uniform vec3  uSssColor;
uniform vec3  uRimColor;
uniform vec3  uSheenColor;
uniform vec3  uTint;
uniform float uDelight;
uniform float uDeGlare;

const vec3 LUM = vec3(0.2126, 0.7152, 0.0722);
const float PI = 3.14159265359;

float saturate(float x) { return clamp(x, 0.0, 1.0); }

// Map the screen onto image space, honouring fit / zoom / pan.
vec2 imageUv() {
  float viewAspect = uRes.x / max(uRes.y, 1.0);
  float fitW, fitH;
  if (uFit < 0.5) {                       // contain
    if (viewAspect > uImageAspect) { fitH = uRes.y; fitW = fitH * uImageAspect; }
    else                          { fitW = uRes.x; fitH = fitW / uImageAspect; }
  } else {                                // cover
    if (viewAspect > uImageAspect) { fitW = uRes.x; fitH = fitW / uImageAspect; }
    else                          { fitH = uRes.y; fitW = fitH * uImageAspect; }
  }
  vec2 px = vUv * uRes;
  vec2 centre = uRes * 0.5 + uPan * uRes.y;
  vec2 imgPx = (px - centre) / max(uZoom, 0.02) + vec2(fitW, fitH) * 0.5;
  return imgPx / vec2(fitW, fitH);
}

float fresnelSchlick(float cosTheta, float f0) {
  return f0 + (1.0 - f0) * pow(1.0 - cosTheta, 5.0);
}

// GGX specular. The size term widens the lobe so a big soft box reads as a
// broad sheen rather than a pinpoint.
vec3 ggx(vec3 N, vec3 V, vec3 L, vec3 lightColor, float intensity, float rough, float size) {
  float r = clamp(rough + size * 0.45, 0.025, 1.0);
  vec3 H = normalize(L + V);
  float ndh = saturate(dot(N, H));
  float ndl = saturate(dot(N, L));
  float ndv = saturate(dot(N, V));
  float a = r * r;
  float d = ndh * ndh * (a * a - 1.0) + 1.0;
  float D = (a * a) / max(PI * d * d, 1e-5);
  float vis = 0.5 / max(mix(2.0 * ndl * ndv, ndl + ndv, r), 1e-3);
  float F = fresnelSchlick(saturate(dot(H, V)), 0.045);
  return lightColor * intensity * (D * vis * F) * ndl;
}

// A soft box seen in the reflection vector: this is what makes citrus look wet.
vec3 softBox(vec3 R, vec3 L, vec3 lightColor, float intensity, float size) {
  float t = saturate(dot(R, L));
  float edge = mix(0.9985, 0.955, saturate(size));
  float blob = smoothstep(edge, 1.0, t);
  return lightColor * intensity * blob * blob;
}

void main() {
  vec2 iuv = imageUv();

  vec3  albedo = texture2D(uAlbedo, iuv).rgb;
  float alpha  = texture2D(uAlbedo, iuv).a;
  vec4  nrma   = texture2D(uNrma, iuv);
  vec4  dome   = texture2D(uDome, iuv);
  vec4  hsit   = texture2D(uHsit, iuv);

  float illum = max(hsit.r * 2.0, 0.02);
  float thick = hsit.b;

  // --- form: blend a flat plane toward the inflated silhouette dome, then add
  //     the rind's micro relief on top. Both come from the photograph.
  vec3 nDome = normalize(dome.rgb * 2.0 - 1.0);
  vec3 nb = normalize(mix(vec3(0.0, 0.0, 1.0), nDome, saturate(uDomeAmount)));
  vec2 nm = nrma.rg * 2.0 - 1.0;
  vec3 N = normalize(nb + vec3(nm * uPores, 0.0));
  vec3 V = vec3(0.0, 0.0, 1.0);

  // --- de-light: divide out the studio lighting baked into the photo so the
  //     new lights are not fighting the old capture.
  // subtract the studio soft box baked into the photograph (nrma.a) so the
  // highlight we draw is ours and can actually move
  vec3 deglared = albedo / (1.0 + nrma.a * uDeGlare * 1.9);
  vec3 base = deglared / pow(illum, uDelight);
  base = clamp(base, 0.0, 6.0);
  base *= uTint;
  base = mix(vec3(dot(base, LUM)), base, uSat);

  float ao = mix(1.0, nrma.b, saturate(uAo));

  // --- ambient hemisphere
  vec3 amb = mix(uAmbientColor * 0.65, uAmbientTop, saturate(N.y * 0.5 + 0.5)) * uAmbient;

  vec3 diffuse = vec3(0.0);
  vec3 specacc = vec3(0.0);
  vec3 sssacc  = vec3(0.0);
  vec3 softacc = vec3(0.0);
  vec3 backacc = vec3(0.0);   // how much light is arriving from behind

  vec3 R = reflect(-V, N);
  float ndv = saturate(dot(N, V));
  float fres = fresnelSchlick(ndv, 0.04);

  for (int i = 0; i < 3; i++) {
    vec3 L = uLightDir[i];
    vec3 lc = uLightColor[i];
    float li = uLightIntensity[i];
    float ls = uLightSize[i];

    float ndl = dot(N, L);
    float diff = saturate((ndl + uWrap) / (1.0 + uWrap));
    diffuse += lc * li * diff;

    specacc += ggx(N, V, L, lc, li * uWaxy, uRough, ls);
    softacc += softBox(R, L, lc, li * uWaxy, ls);

    // Light bleeding through the peel. Concentrated on the rim: the peel is
    // centimetres thick in the middle and thin only near the silhouette, so a
    // broad term reads as a flat glowing blob instead of a backlit fruit.
    float thinEdge = pow(1.0 - thick, 3.5);
    float trans = pow(saturate(dot(-N, L)), 1.6) * (0.08 + 0.92 * thinEdge);
    sssacc += uSssColor * lc * li * trans;
    backacc += lc * li * pow(saturate(dot(-N, L)), 2.0);
  }

  vec3 ambientRefl = amb * fres * uReflect;

  // edge terms: rim light and the waxy bloom that citrus peel scatters
  // edge glow only where a light is actually behind the subject
  float edge = pow(1.0 - ndv, 3.0);
  vec3 rim = edge * uRim * (uRimColor * uAmbient * 0.4 + backacc * 0.9);
  vec3 sheen = uSheenColor * pow(1.0 - ndv, 5.0) * uSheen;

  vec3 col = base * ao * (amb + diffuse)
           + (specacc + softacc + ambientRefl) * (0.4 + 0.6 * ao)
           + sssacc * uSss
           + rim
           + sheen;

  // faint warm bounce into the shadow side — stops the dark side going grey
  col += base * uSssColor * uSss * 0.06 * (1.0 - saturate(dot(N, normalize(uLightDir[0]))));

  // --- backdrop: a studio sweep, so the subject sits in light rather than a void
  vec2 q = vUv - 0.5;
  q.x *= uRes.x / max(uRes.y, 1.0);
  float glow = exp(-dot(q, q) * 2.6);
  vec3 bg = uBgColor * uBgLevel * (1.0 + uBackdrop * ((vUv.y - 0.35) * 0.9 + glow * 0.85));

  gl_FragColor = vec4(mix(bg, col, alpha), 1.0);
}
`;

/* -------------------------------------------------------------------- bloom */

export const BRIGHT_FRAG = /* glsl */ `
precision highp float;
varying vec2 vUv;
uniform sampler2D uScene;
uniform float uThreshold;
void main() {
  vec3 c = texture2D(uScene, vUv).rgb;
  float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
  float k = max(l - uThreshold, 0.0) / max(l, 1e-4);
  gl_FragColor = vec4(c * k, 1.0);
}
`;

export const BLUR_FRAG = /* glsl */ `
precision highp float;
varying vec2 vUv;
uniform sampler2D uTex;
uniform vec2 uDir;      // texel-sized step * radius
void main() {
  vec3 sum = texture2D(uTex, vUv).rgb * 0.2270270270;
  sum += texture2D(uTex, vUv + uDir * 1.3846153846).rgb * 0.3162162162;
  sum += texture2D(uTex, vUv - uDir * 1.3846153846).rgb * 0.3162162162;
  sum += texture2D(uTex, vUv + uDir * 3.2307692308).rgb * 0.0702702703;
  sum += texture2D(uTex, vUv - uDir * 3.2307692308).rgb * 0.0702702703;
  gl_FragColor = vec4(sum, 1.0);
}
`;

/* ---------------------------------------------------------------- composite */

export const COMPOSITE_FRAG = /* glsl */ `
precision highp float;
varying vec2 vUv;
uniform sampler2D uScene;
uniform sampler2D uBloom;
uniform float uBloomAmount;
uniform float uExposure;
uniform int   uToneMap;
uniform float uContrast;
uniform float uSat;
uniform float uVignette;
uniform float uGrain;
uniform float uTime;

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

vec3 acesFilm(vec3 x) {
  return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}

// Khronos PBR Neutral — the transform the raspberry demo also exposes.
vec3 pbrNeutral(vec3 c) {
  const float startCompression = 0.76;
  float x = min(c.r, min(c.g, c.b));
  float offset = x < 0.08 ? x - 6.25 * x * x : 0.04;
  c -= offset;
  float peak = max(c.r, max(c.g, c.b));
  if (peak < startCompression) return max(c, 0.0);
  float d = 1.0 - startCompression;
  float newPeak = 1.0 - d * d / (peak + d - startCompression);
  c *= newPeak / max(peak, 1e-5);
  float g = 1.0 - 1.0 / (0.15 * (peak - newPeak) + 1.0);
  return max(mix(c, vec3(newPeak), g), 0.0);
}

vec3 toneMap(vec3 c) {
  if (uToneMap == 1) return clamp(c / (1.0 + c), 0.0, 1.0);          // Reinhard
  if (uToneMap == 2) return acesFilm(c);                             // ACES
  if (uToneMap == 3) return pbrNeutral(c);                           // PBR Neutral
  return clamp(c, 0.0, 1.0);                                         // Linear
}

vec3 linearToSRGB(vec3 c) {
  return mix(c * 12.92, 1.055 * pow(max(c, 0.0), vec3(1.0 / 2.4)) - 0.055,
             step(0.0031308, c));
}

void main() {
  vec3 scene = texture2D(uScene, vUv).rgb;
  vec3 bloom = texture2D(uBloom, vUv).rgb;

  vec3 c = scene + bloom * uBloomAmount;
  c *= uExposure;
  c = toneMap(c);

  float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
  c = mix(vec3(l), c, uSat);
  c = (c - 0.5) * uContrast + 0.5;

  vec2 q = vUv - 0.5;
  float vig = 1.0 - dot(q, q) * uVignette;
  c *= clamp(vig, 0.0, 1.0);

  // grain, scaled so it survives the sRGB encode in the shadows
  float n = hash(vUv * 1024.0 + uTime * 60.0) - 0.5;
  c += n * uGrain * (0.35 + 0.65 * (1.0 - l));

  gl_FragColor = vec4(linearToSRGB(clamp(c, 0.0, 1.0)), 1.0);
}
`;
