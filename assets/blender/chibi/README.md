# Chibi pieces

The 60 soldiers in the game: 15 ranks in the uniforms of 4 branches (`army`, `navy`, `marines`, `airforce`), and the 4 commanders
who stand beside the board (their rank is called `commander`). The body follows Joseph's wireframe sheet with its planes rounded
off, and the uniforms follow the smooth set he approved before it.

| File | What it does |
| --- | --- |
| `gog_lowpoly.py` | Builds one piece: a light mesh, baked textures, the skeleton, the moves and the pictures. Start here. |
| `lowpoly_body.py` | The man without a uniform. Every point is a pixel of the wireframe sheet. |
| `lowpoly_parts.py` | Clothes, boots, helmet, rifle, pack, materials and the studio. |
| `gog_game.py` | The skeleton, the held things and the moves, shared by both styles. Run by itself it builds a smooth piece. |
| `gog_smooth.py` | The ranks, branch colours and small ornaments. Run by itself it writes the detailed smooth figure. |
| `general5_smooth.py` | The smooth figure: face, body, hands, cloth. |
| `pack.mjs` | Lightens the meshes, shrinks the pieces for the web and brightens dark cloth a little. |
| `icons.py`, `thumbs.py` | The pictures for How to play and the setup rank list, and the commanders in the lobby. |
| `lineup.py` | Group pictures of the detailed smooth figures. |

Needs Blender as a Python module (`pip install bpy pillow`, Python 3.13) and, for `pack.mjs`, the npm packages named at
the top of that file.

```sh
python gog_lowpoly.py spy navy raw --look      # shapes and colours only, a few seconds
python gog_lowpoly.py spy navy raw --poses     # the finished piece, with pictures of its moves
./build_all.sh raw                             # all 64, four at a time (about 50 minutes on 4 cores)

node pack.mjs raw ../../../client/public/models
python icons.py raw ../../../client/public/pieces
python thumbs.py raw ../../../client/public/avatars
```

Each part is a cage of a few quads. `rounded()` in `lowpoly_parts.py` divides it and pulls it back to its own points; the table
`ROUND` there says which parts become round and which edges stay visible. Rifles and other hard things are left as they are.

A piece has about 20,000 triangles in `raw` and 9,000 in the game (a commander 14,400). Phones cut that in half again, see
`lighten` in `client/src/scene/glbPieces.ts`. The cloth and the small badges are in its textures (2K in `raw`, 1K for the game).

The commanders' clips and the nodes `PropR`, `PropL`, `Pistol` and `Muzzle` are used by `client/src/scene/Commanders.tsx`;
their shots are on frames 10 and 19 of `Shoot`. The frames of the punches, kicks and stabs match `CLIP_BLOWS` in `client/src/scene/anim.ts`; change both together.
