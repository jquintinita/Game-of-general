import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
const r = new THREE.WebGLRenderer({ alpha: true, antialias: true, preserveDrawingBuffer: true }); r.setSize(860, 860); r.toneMapping = THREE.ACESFilmicToneMapping; document.body.append(r.domElement);
const s = new THREE.Scene(); s.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment()).texture; const d = new THREE.DirectionalLight('#ffe2b0', 3); d.position.set(-2, 3, 4); s.add(d);
new GLTFLoader().load('/army_spy.glb', (g) => { s.add(g.scene); const b = new THREE.Box3().setFromObject(g.scene), h = b.max.y - b.min.y, c = new THREE.PerspectiveCamera(20, 1, .01, 100);
  c.position.set(-h * .35, b.min.y + h * .8, h * 2.2); c.lookAt(0, b.min.y + h * .68, 0); r.render(s, c); (window as any).png = r.domElement.toDataURL('image/png'); });
