import { useEffect, useMemo } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { ShaderPass } from 'three/examples/jsm/postprocessing/ShaderPass.js';

/**
 * Diorama finish: a soft, high-threshold bloom (only bright emissives such as muzzle flashes
 * glow) and a warm grade that lifts the shadows toward brown and adds a touch of saturation.
 */
const Grade = {
  uniforms: { tDiffuse: { value: null } },
  vertexShader: /* glsl */ `
    varying vec2 vUv;
    void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }
  `,
  fragmentShader: /* glsl */ `
    uniform sampler2D tDiffuse;
    varying vec2 vUv;
    void main() {
      vec4 t = texture2D(tDiffuse, vUv);
      vec3 c = t.rgb;
      float l = dot(c, vec3(0.299, 0.587, 0.114));
      c = mix(vec3(l), c, 1.16);
      c += vec3(0.045, 0.028, 0.012) * (1.0 - smoothstep(0.0, 0.55, l));
      // Warm golden midtones and a gentle S-curve for painterly contrast.
      c *= vec3(1.02, 1.0, 0.94);
      vec3 cc = clamp(c, 0.0, 1.0);
      c = mix(c, cc * cc * (3.0 - 2.0 * cc), 0.22);
      gl_FragColor = vec4(c, t.a);
    }
  `,
};

export function PostFX() {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  const camera = useThree((s) => s.camera);
  const size = useThree((s) => s.size);
  const composer = useMemo(() => {
    const target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 });
    const c = new EffectComposer(gl, target);
    c.addPass(new RenderPass(scene, camera));
    c.addPass(new UnrealBloomPass(new THREE.Vector2(256, 256), 0.2, 0.35, 6.0));
    c.addPass(new OutputPass());
    c.addPass(new ShaderPass(Grade));
    return c;
  }, [gl, scene, camera]);
  useEffect(() => {
    composer.setPixelRatio(gl.getPixelRatio());
    composer.setSize(size.width, size.height);
  }, [composer, gl, size.width, size.height]);
  useEffect(() => () => composer.dispose(), [composer]);
  // Priority 1 takes over rendering from react-three-fiber.
  useFrame(() => { if (!(window as any).__skip) composer.render(); }, 1);
  return null;
}
