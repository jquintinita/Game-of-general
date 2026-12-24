import * as THREE from 'three';
import { LOW_QUALITY } from './quality.ts';

/**
 * Landmark scenery materials. Each theme .glb has one material per kind, named "Theme <kind>"
 * (see KINDS in assets/blender/gog_themes.py). Colours come from vertex colours; here each kind
 * gets its look and motion:
 *
 *   matte, gloss  plain (as exported)
 *   water         ripples and sun sparkle (normal perturbation, no extra geometry)
 *   leaf          sways in the wind, more the higher it is
 *   cloth         flutters (flags, awnings, sails)
 *   metal         metallic shine from the scene environment
 *   glass         see-through
 *   glow          steady light in its own vertex colour
 *   flame         flickering light in its own vertex colour
 *
 * All animated kinds share one time uniform, advanced by `tickThemeMaterials`.
 */

const time = { value: 0 };

/** Advance scenery animation. Call once per frame while landmark scenery is shown. */
export function tickThemeMaterials(dt: number): void {
  time.value = (time.value + dt) % 3600;
}

const WORLD_POS_VERT = /* glsl */ `
  #ifdef USE_INSTANCING
    vec4 tWorld = modelMatrix * instanceMatrix * vec4(transformed, 1.0);
  #else
    vec4 tWorld = modelMatrix * vec4(transformed, 1.0);
  #endif
  vThemeWorld = tWorld.xyz;
`;

/** World-space value noise, for the hand-painted grain over every matte surface. */
const NOISE_GLSL = /* glsl */ `
  float gHash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
  float gNoise(vec3 x) {
    vec3 i = floor(x); vec3 f = fract(x); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(gHash(i), gHash(i + vec3(1,0,0)), f.x), mix(gHash(i + vec3(0,1,0)), gHash(i + vec3(1,1,0)), f.x), f.y),
               mix(mix(gHash(i + vec3(0,0,1)), gHash(i + vec3(1,0,1)), f.x), mix(gHash(i + vec3(0,1,1)), gHash(i + vec3(1,1,1)), f.x), f.y), f.z);
  }
`;

/**
 * Matte painted finish (Joseph's map guide, 2026-12-22): broad brush blotches plus fine grain
 * over the albedo, so flat colours read as hand-painted rather than plastic.
 */
const GRAIN_FRAG = /* glsl */ `
  {
    // Low-frequency painted variation only (no photographic noise).
    vec3 gw = vThemeWorld;
    float blot = gNoise(gw * 0.45) - 0.5;
    float stroke = gNoise(gw * vec3(1.6, 3.2, 1.6)) - 0.5;
    diffuseColor.rgb *= 1.0 + blot * 0.14 + stroke * 0.08;
  }
`;

/** Wind sway in object space, scaled by height above the ground (y = 0 after lifting). */
function swayChunk(amp: number, cap: number, freq: number): string {
  return /* glsl */ `
  {
    vec4 sw = modelMatrix * vec4(transformed, 1.0);
    float h = max(sw.y - 0.35, 0.0);
    float a = min(h * ${amp.toFixed(4)}, ${cap.toFixed(4)});
    float ph = sw.x * 0.35 + sw.z * 0.27;
    float gust = 0.65 + 0.35 * sin(uThemeTime * 0.37 + sw.x * 0.05);
    vec3 off = vec3(
      sin(uThemeTime * ${freq.toFixed(3)} + ph) + 0.35 * sin(uThemeTime * ${(freq * 2.7).toFixed(3)} + ph * 3.1),
      0.0,
      cos(uThemeTime * ${(freq * 0.83).toFixed(3)} + ph * 1.3)
    ) * a * gust;
    // Back to object space (scenery may be turned or mirrored).
    transformed += (inverse(mat3(modelMatrix)) * off);
  }
`;
}

function patch(
  mat: THREE.MeshStandardMaterial,
  key: string,
  edit: (shader: THREE.WebGLProgramParametersWithUniforms) => void,
  grain = true,
): void {
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uThemeTime = time;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nuniform float uThemeTime;\nvarying vec3 vThemeWorld;')
      .replace('#include <project_vertex>', `${WORLD_POS_VERT}\n#include <project_vertex>`);
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <common>',
      `#include <common>\nuniform float uThemeTime;\nvarying vec3 vThemeWorld;\n${NOISE_GLSL}`,
    );
    if (grain) {
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <alphamap_fragment>',
        `${GRAIN_FRAG}\n#include <alphamap_fragment>`,
      );
    }
    edit(shader);
  };
  mat.customProgramCacheKey = () => `theme-${key}`;
}

function water(mat: THREE.MeshStandardMaterial, glint: number): void {
  // Rough enough that the low sun's glitter stays a soft path, not a blown-out patch under bloom.
  mat.roughness = 0.22;
  mat.metalness = 0.05;
  mat.envMapIntensity = 1.4;
  patch(mat, `water-${glint}`, (shader) => {
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `#include <normal_fragment_maps>
        {
          vec2 p = vThemeWorld.xz;
          float t = uThemeTime;
          // Sum of travelling waves: derivatives give a world-space normal tilt.
          vec2 d = vec2(0.0);
          d += vec2(0.9, 0.4) * cos(dot(p, vec2(0.9, 0.4)) * 1.3 + t * 1.6) * 0.16;
          d += vec2(-0.5, 0.85) * cos(dot(p, vec2(-0.5, 0.85)) * 2.1 + t * 2.2) * 0.1;
          d += vec2(0.3, -0.95) * cos(dot(p, vec2(0.3, -0.95)) * 3.7 + t * 2.9) * 0.06;
          d += vec2(0.7, 0.7) * cos(dot(p, vec2(0.7, 0.7)) * 6.3 - t * 3.6) * 0.035;
          vec3 tilt = (viewMatrix * vec4(-d.x, 0.0, -d.y, 0.0)).xyz;
          // Only flat-ish water surfaces ripple; their sides stay put.
          float flat_ = smoothstep(0.6, 0.95, abs(dot(normal, (viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz)));
          normal = normalize(normal + tilt * flat_);
        }`,
      )
      .replace(
        '#include <lights_fragment_end>',
        // Dim the sun's direct glint on the water so its path glitters without glaring.
        /* glsl */ `#include <lights_fragment_end>
        reflectedLight.directSpecular *= ${(0.25 * glint).toFixed(4)};`,
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `#include <color_fragment>
        {
          vec2 p = vThemeWorld.xz;
          float c = sin(p.x * 1.7 + uThemeTime * 1.1) * sin(p.y * 1.3 - uThemeTime * 0.9);
          diffuseColor.rgb *= 0.93 + 0.12 * c;
          // Slightly desaturated toward blue-grey, like a painted miniature.
          float wl = dot(diffuseColor.rgb, vec3(0.299, 0.587, 0.114));
          diffuseColor.rgb = mix(diffuseColor.rgb, vec3(wl) * vec3(0.9, 1.0, 1.08), 0.28);
        }`,
      );
  });
}

function sway(mat: THREE.MeshStandardMaterial, key: string, amp: number, cap: number, freq: number): void {
  if (LOW_QUALITY) return;
  patch(mat, key, (shader) => {
    shader.vertexShader = shader.vertexShader.replace(
      '#include <begin_vertex>',
      `#include <begin_vertex>\n${swayChunk(amp, cap, freq)}`,
    );
  });
}

function light(mat: THREE.MeshStandardMaterial, key: string, flicker: boolean): void {
  mat.emissive.set('#ffffff');
  mat.emissiveIntensity = 1;
  mat.toneMapped = false;
  patch(mat, key, (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <emissivemap_fragment>',
      flicker
        ? /* glsl */ `#include <emissivemap_fragment>
        {
          vec3 w = vThemeWorld;
          float f = 0.78 + 0.14 * sin(uThemeTime * 13.0 + w.x * 7.0) + 0.08 * sin(uThemeTime * 23.0 + w.z * 5.0);
          totalEmissiveRadiance = diffuseColor.rgb * 1.7 * f;
        }`
        : /* glsl */ `#include <emissivemap_fragment>
        totalEmissiveRadiance = diffuseColor.rgb * 1.15;`,
    );
  }, false);
}

/** How a map's main floor is drawn over the exported colours (reference renders, 2026-12-23). */
export type FloorStyle = 'pavers' | 'planks' | 'sand';
/** Where a map's pavers lie, in the viewer's frame: [x0, z0, x1, z1]. Open ground elsewhere. */
export type PavedArea = [number, number, number, number];
/** The open ground past the pavers. */
export type OpenGround = 'grass' | 'sand';

/**
 * Floor detail in world space, on upward-facing matte surfaces at the board's level only:
 * bevelled running-bond stone pavers, wood planks with gaps and grain, or wind-rippled sand.
 * Each style sets the colour, a normal tilt (so bevels and ripples catch the low sun), and
 * an occlusion term for the gaps.
 */
const FLOOR_GLSL = /* glsl */ `
  float fHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float floorMask(vec3 w, vec3 nw) {
  #if defined(FLOOR_SAND)
    // The beach rolls a little, so sand is taken over a taller band.
    return smoothstep(0.75, 0.9, nw.y) * (1.0 - smoothstep(0.2, 0.32, abs(w.y))) * (1.0 - smoothstep(26.0, 32.0, length(w.xz)));
  #else
    return step(0.9, nw.y) * (1.0 - smoothstep(0.05, 0.1, abs(w.y)));
  #endif
  }
  #if defined(FLOOR_SAND) || defined(PATCH_SAND)
  float sandHeight(vec2 p) {
    // Wind-scooped hollows, wider than deep, that meet in crisp broken crests.
    vec2 q = p * vec2(0.62, 1.05) + (vec2(gNoise(vec3(p * 0.8, 5.0)), gNoise(vec3(p * 0.8, 9.0))) - 0.5) * 0.9;
    vec2 c = floor(q);
    float d = 9.0;
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
      vec2 g = c + vec2(float(i), float(j));
      vec2 r = g + 0.15 + 0.7 * vec2(fHash(g), fHash(g + 17.3)) - q;
      d = min(d, dot(r, r));
    }
    return min(d, 1.0) * 0.46 + gNoise(vec3(p * 1.3, 7.0)) * 0.18;
  }
  // Small wind-blown dunes with a soft crest, and fine grain up close (matched to Joseph's
  // reference render of the Boracay beach, 2026-12-23).
  void sandPattern(vec2 p, out vec3 col, out vec2 tilt) {
    float hc = sandHeight(p);
    tilt = -vec2(sandHeight(p + vec2(0.05, 0.0)) - hc, sandHeight(p + vec2(0.0, 0.05)) - hc) / 0.05;
    float fine = 1.0 - smoothstep(0.012, 0.05, max(fwidth(p.x), fwidth(p.y)));
    float speck = fHash(floor(p * 45.0)) - 0.5;
    col = mix(vec3(0.48, 0.38, 0.275), vec3(0.67, 0.55, 0.415), smoothstep(0.05, 0.42, hc));
    col *= 1.0 + 0.12 * (gNoise(vec3(p * 0.5, 2.0)) - 0.5) + 0.16 * speck * fine;
  }
  #endif
  #if defined(PATCH_SAND)
  // Set by floorPattern: how much of this spot is open sand rather than stone.
  float floorSand = 0.0;
  // Beach sand, darker where the exported ground is (the wet edge of the sea, baked shade).
  void beachPattern(vec2 p, vec3 base, out vec3 col, out vec2 tilt) {
    sandPattern(p, col, tilt);
    float shade = clamp(dot(base, vec3(0.299, 0.587, 0.114)) / 0.8, 0.4, 1.0);
    col *= shade;
    tilt *= smoothstep(0.6, 0.95, shade);
  }
  #elif defined(FLOOR_PATCH)
  // Open ground: grass with worn, pebbly soil showing through, barest next to the paving.
  void groundPattern(vec2 p, float nearPaving, out vec3 col, out vec2 tilt) {
    float big = gNoise(vec3(p * 0.16, 3.0)) * 0.65 + gNoise(vec3(p * 0.55, 6.0)) * 0.35;
    float mid = gNoise(vec3(p * 1.9, 11.0));
    float bare = smoothstep(0.5, 0.62, big + (mid - 0.5) * 0.22 + nearPaving * 0.2);
    float fine = 1.0 - smoothstep(0.02, 0.09, max(fwidth(p.x), fwidth(p.y)));
    float blades = gNoise(vec3(p.x * 26.0, p.y * 11.0, 2.0)) - 0.5;
    vec3 grass = mix(vec3(0.17, 0.27, 0.06), vec3(0.3, 0.4, 0.11), gNoise(vec3(p * 0.7, 21.0)));
    grass *= 1.0 + 0.5 * blades * fine + 0.25 * (mid - 0.5);
    vec3 soil = mix(vec3(0.3, 0.19, 0.1), vec3(0.44, 0.3, 0.17), gNoise(vec3(p * 1.1, 31.0)));
    float pebble = step(0.955, fHash(floor(p * 9.0))) * (1.0 - smoothstep(0.25, 0.4, length(fract(p * 9.0) - 0.5)));
    soil = mix(soil * (1.0 + 0.2 * (fHash(floor(p * 40.0)) - 0.5) * fine), vec3(0.5, 0.45, 0.38), pebble * fine);
    col = mix(grass, soil, bare);
    float h0 = gNoise(vec3(p * 1.4, 8.0));
    tilt = -vec2(gNoise(vec3((p + vec2(0.1, 0.0)) * 1.4, 8.0)) - h0, gNoise(vec3((p + vec2(0.0, 0.1)) * 1.4, 8.0)) - h0) * 1.6;
  }
  #endif
  // Returns colour in rgb (or a multiplier for sand), tilt in world xz, occlusion in w.
  void floorPattern(vec2 p, vec3 base, out vec3 col, out vec2 tilt, out float occ) {
    tilt = vec2(0.0); occ = 1.0; col = base;
  #if defined(FLOOR_PAVERS)
    // Large light sandstone slabs in straight running-bond rows, thin mortar, soft bevels
    // (matched to Joseph's reference render of the Mayon terrace, 2026-12-23).
    vec2 sz = vec2(1.24, 0.62);
    float row = floor(p.y / sz.y);
    float off = mod(row, 2.0) * 0.5 + (fHash(vec2(row, 7.0)) - 0.5) * 0.18;
    float colI = floor(p.x / sz.x + off);
    vec2 f = vec2(fract(p.x / sz.x + off), fract(p.y / sz.y)) * sz;
    vec2 e = min(f, sz - f);
    float edge = min(e.x, e.y);
  #if defined(FLOOR_PATCH)
    // Whole slabs only: each one is laid or left out by where its centre falls.
    float facing = dot(p, vFloorAt) < 0.0 ? -1.0 : 1.0;
    float out_ = pavedDistance(vec2((colI + 0.5 - off) * sz.x, (row + 0.5) * sz.y) * facing);
    if (out_ + fHash(vec2(colI * 3.1, row * 1.7)) * 0.7 > 0.35) {
    #if defined(PATCH_SAND)
      beachPattern(p, base, col, tilt);
      floorSand = 1.0;
    #else
      groundPattern(p, 1.0 - smoothstep(0.0, 3.0, out_), col, tilt);
    #endif
      return;
    }
  #endif
    float h = fHash(vec2(colI, row));
    float h2 = fHash(vec2(colI + 5.3, row - 2.1));
    vec3 stone = mix(vec3(0.5, 0.48, 0.45), vec3(0.66, 0.63, 0.58), h);
    // A few warmer, sun-bleached or greyer slabs, and soft painted mottling.
    if (h2 > 0.85) stone *= vec3(1.04, 0.97, 0.9);
    else if (h2 < 0.12) stone *= vec3(0.9, 0.91, 0.93);
    stone *= 0.95 + 0.08 * (gNoise(vec3(p * 2.2, h * 9.0)) - 0.5) * 2.0;
    // Occasional shallow crack and a moss speck.
    float ridge = 1.0 - abs(gNoise(vec3(p * 1.8, h * 4.0)) * 2.0 - 1.0);
    stone *= 1.0 - 0.18 * smoothstep(0.965, 0.99, ridge) * step(0.6, h2);
    float speck = step(0.93, fHash(vec2(colI * 1.7, row * 2.3))) * (1.0 - smoothstep(0.05, 0.07, length(f - sz * vec2(0.3, 0.6))));
    stone = mix(stone, vec3(0.42, 0.55, 0.25), speck * 0.8);
    float mortar = 1.0 - smoothstep(0.016, 0.032, edge);
    float bevel = 1.0 - smoothstep(0.026, 0.085, edge);
    vec2 away = vec2(f.x < sz.x * 0.5 ? -1.0 : 1.0, f.y < sz.y * 0.5 ? -1.0 : 1.0);
    tilt = (e.x < e.y ? vec2(away.x, 0.0) : vec2(0.0, away.y)) * bevel * 0.4 * (1.0 - mortar);
    col = mix(stone, vec3(0.27, 0.25, 0.23), mortar);
    occ = 1.0 - 0.16 * bevel;
  #if defined(PATCH_SAND)
    // Sand blown over the outer slabs, filling their joints first.
    float rim = smoothstep(-2.4, 0.2, pavedDistance(p * facing));
    float drift = smoothstep(0.62, 0.8, gNoise(vec3(p * 0.9, 13.0)) * 0.7 + rim * 0.45 + (mortar + 0.5 * bevel) * 0.12);
    if (drift > 0.0) {
      vec3 sc; vec2 st;
      beachPattern(p, base, sc, st);
      col = mix(col, sc, drift);
      tilt = mix(tilt, st, drift);
      occ = mix(occ, 1.0, drift);
      floorSand = drift;
    }
  #endif
  #elif defined(FLOOR_PLANKS)
    float w = 0.4;
    float board = floor(p.x / w);
    float len = 2.4 + fHash(vec2(board, 1.0)) * 1.6;
    float shift = fHash(vec2(board, 2.0)) * len;
    float seg = floor((p.y + shift) / len);
    float fx = fract(p.x / w) * w;
    float fy = fract((p.y + shift) / len) * len;
    float ex = min(fx, w - fx);
    float ey = min(fy, len - fy);
    float h = fHash(vec2(board, seg));
    vec3 wood = mix(vec3(0.5, 0.3, 0.16), vec3(0.7, 0.45, 0.25), h);
    float grain = gNoise(vec3(p.x * 30.0, p.y * 1.2, h * 5.0));
    wood *= 0.86 + 0.22 * grain;
    float gap = 1.0 - smoothstep(0.012, 0.024, min(ex, ey));
    float round_ = 1.0 - smoothstep(0.02, 0.07, ex);
    tilt = vec2(fx < w * 0.5 ? -1.0 : 1.0, 0.0) * round_ * 0.45 * (1.0 - gap);
    col = mix(wood, vec3(0.1, 0.07, 0.05), gap);
    occ = 1.0 - 0.2 * round_;
  #elif defined(FLOOR_SAND)
    sandPattern(p, col, tilt);
  #endif
  }
`;

const FLOOR_DEFINE: Record<FloorStyle, string> = {
  pavers: 'FLOOR_PAVERS',
  planks: 'FLOOR_PLANKS',
  sand: 'FLOOR_SAND',
};

/** GLSL for the paved areas: how far a spot (viewer's frame) is outside them, negative inside. */
function pavedGlsl(areas: PavedArea[]): string {
  const f = (v: number) => v.toFixed(3);
  const rects = areas.map(
    ([x0, z0, x1, z1]) =>
      `d = min(d, max(max(${f(x0)} - v.x, v.x - ${f(x1)}), max(${f(z0)} - v.y, v.y - ${f(z1)})));`,
  );
  return `varying vec2 vFloorAt;\nfloat pavedDistance(vec2 v) { float d = 1e3; ${rects.join(' ')} return d; }`;
}

function addFloor(mat: THREE.MeshStandardMaterial, style: FloorStyle, paved?: PavedArea[], beyond: OpenGround = 'grass'): void {
  mat.defines = { ...(mat.defines ?? {}), [FLOOR_DEFINE[style]]: '', ...(paved ? { FLOOR_PATCH: '' } : {}), ...(paved && beyond === 'sand' ? { PATCH_SAND: '' } : {}) };
  const prev = mat.onBeforeCompile;
  mat.onBeforeCompile = (shader, renderer) => {
    prev.call(mat, shader, renderer);
    if (paved) {
      // Scenery model space is the viewer's frame turned half a circle, whichever side you play.
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec2 vFloorAt;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvFloorAt = -position.xz;');
    }
    shader.fragmentShader = shader.fragmentShader
      .replace('void main() {', `${paved ? pavedGlsl(paved) : ''}\n${FLOOR_GLSL}\nvoid main() {`)
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `#include <normal_fragment_maps>
        {
          vec3 nw = (vec4(normal, 0.0) * viewMatrix).xyz;
          float fm = floorMask(vThemeWorld, nw);
          if (fm > 0.0) {
            vec3 fc; vec2 ft; float fo;
            floorPattern(vThemeWorld.xz, vec3(1.0), fc, ft, fo);
            normal = normalize(normal + (viewMatrix * vec4(ft.x, 0.0, ft.y, 0.0)).xyz * fm);
          #if defined(FLOOR_SAND) && NUM_DIR_LIGHTS > 0
            // Lean towards the key light, which is low here, so lit sand is bright enough for
            // the long shadows of the pieces to read. The key is first: it casts the shadows.
            normal = normalize(normal + directionalLights[0].direction * 0.4 * fm);
          #elif defined(PATCH_SAND) && NUM_DIR_LIGHTS > 0
            normal = normalize(normal + directionalLights[0].direction * 0.4 * fm * floorSand);
          #endif
          }
        }`,
      )
      .replace(
        '#include <alphamap_fragment>',
        /* glsl */ `{
          vec3 nw0 = normalize((vec4(normalize(cross(dFdx(vViewPosition), dFdy(vViewPosition))), 0.0) * viewMatrix).xyz);
          float fm0 = floorMask(vThemeWorld, nw0);
          if (fm0 > 0.0) {
            vec3 fc; vec2 ft; float fo;
            floorPattern(vThemeWorld.xz, diffuseColor.rgb, fc, ft, fo);
          #if defined(FLOOR_SAND)
            diffuseColor.rgb = mix(diffuseColor.rgb, fc, fm0);
          #else
            // The exported floor's own stone layout is replaced, so its mortar lines don't
            // show through as a second grid.
            diffuseColor.rgb = mix(diffuseColor.rgb, fc * fo, fm0);
          #endif
          }
        }
        #include <alphamap_fragment>`,
      );
  };
  const key = mat.customProgramCacheKey();
  mat.customProgramCacheKey = () => `${key}-floor-${style}-${paved ? `${beyond}-${paved.join('_')}` : ''}`;
}

/** Gives one exported scenery material its look and motion, by its name. */
export function upgradeThemeMaterial(material: THREE.Material, floor?: FloorStyle, paved?: PavedArea[], beyond?: OpenGround, glint = 1): void {
  const mat = material as THREE.MeshStandardMaterial;
  if (!mat.isMeshStandardMaterial || mat.userData.themeUpgraded) return;
  mat.userData.themeUpgraded = true;
  const kind = mat.name.replace(/^Theme /, '').replace(/\.\d+$/, '');
  switch (kind) {
    case 'water':
      water(mat, glint);
      break;
    case 'leaf':
      sway(mat, 'leaf', 0.018, 0.09, 1.6);
      break;
    case 'cloth':
      sway(mat, 'cloth', 0.05, 0.18, 4.2);
      break;
    case 'matte':
    case 'gloss':
      // Faceted low-poly props: split (flat) normals on the matte environment pieces.
      if (kind === 'matte') mat.flatShading = true;
      mat.roughness = Math.max(mat.roughness, kind === 'matte' ? 0.92 : 0.5);
      patch(mat, kind, () => {});
      if (kind === 'matte' && floor) addFloor(mat, floor, paved, beyond);
      break;
    case 'metal':
      patch(mat, 'metal', () => {});
      mat.metalness = 0.85;
      mat.roughness = 0.3;
      mat.envMapIntensity = 2.2;
      break;
    case 'glass':
      mat.transparent = true;
      mat.opacity = 0.42;
      mat.roughness = 0.05;
      mat.depthWrite = false;
      mat.envMapIntensity = 2;
      break;
    case 'glow':
      light(mat, 'glow', false);
      break;
    case 'flame':
      light(mat, 'flame', true);
      break;
  }
}

/**
 * Painted stone tile for the board squares: the same grain as the scenery, plus baked occlusion
 * that darkens each tile toward its chamfered rim so the gaps between tiles read as deep mortar.
 * `half` is half the tile's width in its own units.
 */
export function paintTile(mat: THREE.MeshStandardMaterial, half: number): void {
  mat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vThemeWorld;\nvarying vec3 vTileLocal;')
      .replace('#include <project_vertex>', `${WORLD_POS_VERT}\nvTileLocal = position;\n#include <project_vertex>`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vThemeWorld;\nvarying vec3 vTileLocal;\n${NOISE_GLSL}`)
      .replace(
        '#include <alphamap_fragment>',
        /* glsl */ `${GRAIN_FRAG}
        {
          vec3 tl = vTileLocal;
          float e = max(abs(tl.x), abs(tl.z)) / ${half.toFixed(4)};
          float corner = min(abs(tl.x), abs(tl.z)) / ${half.toFixed(4)};
          float low = smoothstep(0.02, -0.06, tl.y);
          vec3 gw = vThemeWorld;
          // Soft pitting and shallow hand-drawn cracks.
          float pit = smoothstep(0.68, 0.8, gNoise(gw * 5.5));
          float ridge = 1.0 - abs(gNoise(gw * vec3(2.3, 1.0, 2.3)) * 2.0 - 1.0);
          float crack = smoothstep(0.93, 0.985, ridge) * smoothstep(0.45, 0.6, gNoise(gw * 0.9 + 3.0));
          // Moss painted into the seams and chipped corners.
          float seam = smoothstep(0.74, 0.98, e);
          float moss = seam * smoothstep(0.42, 0.62, gNoise(gw * 1.7 + 11.0));
          moss = max(moss, smoothstep(0.86, 1.0, corner) * 0.7);
          // Lighter worn edge on the bevel top, then occlusion down into the gaps.
          float wear = smoothstep(0.86, 0.95, e) * (1.0 - smoothstep(0.95, 1.0, e)) * step(0.0, tl.y);
          diffuseColor.rgb *= 1.0 - pit * 0.1 - crack * 0.35;
          diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.36, 0.42, 0.2), moss * 0.55);
          diffuseColor.rgb *= 1.0 + wear * 0.1;
          diffuseColor.rgb *= 1.0 - 0.38 * smoothstep(0.9, 1.0, e) - 0.45 * low;
        }
        #include <alphamap_fragment>`,
      );
  };
  mat.customProgramCacheKey = () => 'painted-tile';
}

/** Warm timber with light grain streaks running along each plank's length (its local x). */
export function paintWood(mat: THREE.MeshStandardMaterial): void {
  mat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vThemeWorld;\nvarying vec3 vTileLocal;')
      .replace('#include <project_vertex>', `${WORLD_POS_VERT}\nvTileLocal = position;\n#include <project_vertex>`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vThemeWorld;\nvarying vec3 vTileLocal;\n${NOISE_GLSL}`)
      .replace(
        '#include <alphamap_fragment>',
        /* glsl */ `${GRAIN_FRAG}
        {
          vec3 gw = vThemeWorld;
          float streak = gNoise(vec3(vTileLocal.x * 2.0, vTileLocal.y * 40.0, vTileLocal.z * 40.0) + gw * 0.2);
          diffuseColor.rgb *= 0.9 + 0.16 * smoothstep(0.35, 0.75, streak);
          float e = max(abs(vTileLocal.x) * 2.0, max(abs(vTileLocal.y) * 2.0, abs(vTileLocal.z) * 2.0));
          diffuseColor.rgb *= 1.0 - 0.18 * smoothstep(0.85, 1.0, e);
        }
        #include <alphamap_fragment>`,
      );
  };
  mat.customProgramCacheKey = () => 'painted-wood';
}
