import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RANKS, Rank } from '@gog/shared';

const FILE: Record<Rank, string> = {
  [Rank.Flag]: 'flag',
  [Rank.Private]: 'private',
  [Rank.Sergeant]: 'sergeant',
  [Rank.SecondLieutenant]: 'lt2',
  [Rank.FirstLieutenant]: 'lt1',
  [Rank.Captain]: 'captain',
  [Rank.Major]: 'major',
  [Rank.LieutenantColonel]: 'ltcolonel',
  [Rank.Colonel]: 'colonel',
  [Rank.OneStarGeneral]: 'general1',
  [Rank.TwoStarGeneral]: 'general2',
  [Rank.ThreeStarGeneral]: 'general3',
  [Rank.FourStarGeneral]: 'general4',
  [Rank.FiveStarGeneral]: 'general5',
  [Rank.Spy]: 'spy',
};

const SIZE = 512;
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setSize(SIZE, SIZE);
renderer.setClearColor(0x000000, 0);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.add(new THREE.HemisphereLight('#e8eeff', '#4a3826', 1.3));
const key = new THREE.DirectionalLight('#fff1dc', 2.6);
key.position.set(2.5, 4, 4);
scene.add(key);
const rim = new THREE.DirectionalLight('#9fb8ff', 1.0);
rim.position.set(-3, 2.5, -3);
scene.add(rim);
const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 100);
const loader = new GLTFLoader();

async function render(rank: Rank): Promise<string> {
  const gltf = await loader.loadAsync(`/models/${FILE[rank]}.glb`);
  const model = gltf.scene;
  const mixer = new THREE.AnimationMixer(model);
  const idle = gltf.animations.find((a) => a.name === 'Idle');
  if (idle) {
    mixer.clipAction(idle).play();
    mixer.update(0.01);
  }
  // Three-quarter front view, slightly from above; models face +Z.
  model.rotation.y = -0.45;
  scene.add(model);
  model.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(model);
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());
  const fit = Math.max(size.y, size.x * 1.05) * 0.5;
  const dist = fit / Math.tan(THREE.MathUtils.degToRad(15)) * 1.2;
  camera.position.set(center.x, center.y + dist * 0.22, center.z + dist);
  camera.lookAt(center);
  renderer.render(scene, camera);
  const url = renderer.domElement.toDataURL('image/png');
  scene.remove(model);
  return url;
}

(window as unknown as { renderAll: () => Promise<Record<string, string>> }).renderAll = async () => {
  const out: Record<string, string> = {};
  for (const r of RANKS) out[r.art] = await render(r.rank);
  return out;
};
