# Chibi pieces

The 60 soldiers in the game: 15 ranks in the uniforms of 4 branches (`army`, `navy`, `marines`, `airforce`).

| File | What it does |
| --- | --- |
| `general5_smooth.py` | The figure itself: face, body, hands, cloth, materials, studio and baking. |
| `gog_smooth.py` | The uniform of every rank and branch. Writes detailed figures and pictures. |
| `gog_game.py` | The game version: about 6,000 triangles, baked textures, a skeleton and the moves. |
| `pack.mjs` | Shrinks the game versions for the web and brightens dark cloth a little. |
| `lineup.py` | Group pictures of the detailed figures. |

Needs Blender as a Python module (`pip install bpy pillow`, Python 3.13) and, for `pack.mjs`, the npm packages named at
the top of that file.

```sh
python gog_game.py spy navy raw --poses    # one piece, with pictures of its moves
./build_all.sh raw                         # all 60, four at a time (about 25 minutes on 4 cores)
node pack.mjs raw ../../../client/public/models
```

The frames of the punches, kicks and stabs match `CLIP_BLOWS` in `client/src/scene/anim.ts`; change both together.
