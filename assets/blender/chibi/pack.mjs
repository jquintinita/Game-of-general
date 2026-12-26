/**
 * Gets the raw piece GLBs from gog_lowpoly.py ready for the web: lifts the dark cloth a little (the
 * game's evening light is dimmer than the studio), then shrinks textures, moves and geometry. A board piece
 * keeps about TRIANGLES triangles; a commander, seen up close, keeps more.
 *
 *   npm i --no-save @gltf-transform/core @gltf-transform/functions @gltf-transform/extensions sharp meshoptimizer
 *   node pack.mjs RAW_DIR OUT_DIR        RAW_DIR/army_spy.glb becomes OUT_DIR/army/spy.glb
 *   node pack.mjs RAW_DIR OUT_DIR navy   only the files whose names start with navy
 */
import { mkdirSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, resample, simplify, weld } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
import sharp from 'sharp';

const [raw, out, only = ''] = process.argv.slice(2);
/** Exponent on the 0..1 picture values: below 1 brightens the darks and leaves white alone. */
const LIFT = Number(process.env.LIFT ?? 0.78);
/** Largest side of the colour picture, and of the bumps, shine and metal pictures. */
const COLOUR = Number(process.env.COLOUR ?? 1024);
const DETAIL = Number(process.env.DETAIL ?? 512);
const TRIANGLES = Number(process.env.TRIANGLES ?? 9000);
const curve = Uint8Array.from({ length: 256 }, (_, i) => Math.round(255 * (i / 255) ** LIFT));

await Promise.all([MeshoptEncoder.ready, MeshoptSimplifier.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder });

for (const file of readdirSync(raw).filter((f) => f.endsWith('.glb') && f.startsWith(only))) {
  const [branch, rank] = file.slice(0, -4).split('_');
  const doc = await io.read(join(raw, file));
  for (const m of doc.getRoot().listMaterials()) {
    const base = m.getBaseColorTexture();
    if (base) {
      const { data, info } = await sharp(base.getImage())
        .resize(COLOUR, COLOUR)
        .removeAlpha()
        .raw()
        .toBuffer({ resolveWithObject: true });
      for (let i = 0; i < data.length; i++) data[i] = curve[data[i]];
      base.setImage(await sharp(data, { raw: info }).webp({ quality: 82 }).toBuffer());
    }
    for (const t of [m.getNormalTexture(), m.getMetallicRoughnessTexture()])
      if (t) t.setImage(await sharp(t.getImage()).resize(DETAIL, DETAIL).webp({ quality: 74 }).toBuffer());
  }
  const body = doc
    .getRoot()
    .listMeshes()
    .flatMap((m) => m.listPrimitives());
  const count = body.reduce((n, p) => n + p.getIndices().getCount() / 3, 0);
  const goal = rank === 'commander' ? TRIANGLES * 1.6 : TRIANGLES;
  // keepLeaves: the empty "FlagCloth" node marks where the game hangs its waving flag.
  await doc.transform(
    prune({ keepLeaves: true }),
    dedup(),
    weld(),
    simplify({ simplifier: MeshoptSimplifier, ratio: Math.min(1, goal / count), error: 0.004 }),
    resample(),
    meshopt({ encoder: MeshoptEncoder, level: 'high' }),
  );
  mkdirSync(join(out, branch), { recursive: true });
  const path = join(out, branch, `${rank}.glb`);
  await io.write(path, doc);
  const left = body.reduce((n, p) => n + p.getIndices().getCount() / 3, 0);
  console.log(
    path,
    count,
    'to',
    left,
    'triangles,',
    body.reduce((n, p) => n + p.getAttribute('POSITION').getCount(), 0),
    'points,',
    Math.round(statSync(path).size / 1024),
    'KB',
  );
}
