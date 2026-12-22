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
  vec4 tWorld = modelMatrix * vec4(transformed, 1.0);
  vThemeWorld = tWorld.xyz;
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
): void {
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uThemeTime = time;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nuniform float uThemeTime;\nvarying vec3 vThemeWorld;')
      .replace('#include <project_vertex>', `${WORLD_POS_VERT}\n#include <project_vertex>`);
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <common>',
      '#include <common>\nuniform float uThemeTime;\nvarying vec3 vThemeWorld;',
    );
    edit(shader);
  };
  mat.customProgramCacheKey = () => `theme-${key}`;
}

function water(mat: THREE.MeshStandardMaterial): void {
  // Rough enough that the low sun's glitter stays a soft path, not a blown-out patch under bloom.
  mat.roughness = 0.22;
  mat.metalness = 0.05;
  mat.envMapIntensity = 1.4;
  patch(mat, 'water', (shader) => {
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
        reflectedLight.directSpecular *= 0.45;`,
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `#include <color_fragment>
        {
          vec2 p = vThemeWorld.xz;
          float c = sin(p.x * 1.7 + uThemeTime * 1.1) * sin(p.y * 1.3 - uThemeTime * 0.9);
          diffuseColor.rgb *= 0.93 + 0.12 * c;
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
  });
}

/** Gives one exported scenery material its look and motion, by its name. */
export function upgradeThemeMaterial(material: THREE.Material): void {
  const mat = material as THREE.MeshStandardMaterial;
  if (!mat.isMeshStandardMaterial || mat.userData.themeUpgraded) return;
  mat.userData.themeUpgraded = true;
  const kind = mat.name.replace(/^Theme /, '').replace(/\.\d+$/, '');
  switch (kind) {
    case 'water':
      water(mat);
      break;
    case 'leaf':
      sway(mat, 'leaf', 0.018, 0.09, 1.6);
      break;
    case 'cloth':
      sway(mat, 'cloth', 0.05, 0.18, 4.2);
      break;
    case 'metal':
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
