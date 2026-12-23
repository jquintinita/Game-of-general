# Chibi pieces

The 60 soldiers in the game: 15 ranks in the uniforms of 4 branches (`army`, `navy`, `marines`, `airforce`). The same scripts make
the 4 commanders who stand beside the board and their pictures in the lobby; their rank is called `commander`.

| File | What it does |
| --- | --- |
| `general5_smooth.py` | The figure itself: face, body, hands, cloth, materials, studio and baking. |
| `gog_smooth.py` | The uniform of every rank and branch. Writes detailed figures and pictures. |
| `gog_game.py` | The game version: about 6,000 triangles, baked textures, a skeleton and the moves. |
| `pack.mjs` | Shrinks the game versions for the web and brightens dark cloth a little. |
| `thumbs.py` | Puts the commanders' cut-out pictures on the lobby's background colours. |
| `icons.py` | Crops the pieces' cut-out pictures for How to play and the setup rank list. |
| `lineup.py` | Group pictures of the detailed figures. |

Needs Blender as a Python module (`pip install bpy pillow`, Python 3.13) and, for `pack.mjs`, the npm packages named at
the top of that file.

```sh
python gog_game.py spy navy raw --poses    # one piece, with pictures of its moves
./build_all.sh raw                         # all 60, four at a time (about 25 minutes on 4 cores)
node pack.mjs raw ../../../client/public/models

python gog_game.py commander navy raw 10000 --poses                # a commander has more triangles
python gog_smooth.py commander navy thumbs/navy --thumb            # all 4 branches, then:
python thumbs.py thumbs ../../../client/public/avatars
python gog_smooth.py major navy icons/navy-major --icon             # all 60, about 6 s each at 4 at a time, then:
python icons.py icons ../../../client/public/pieces
```

The commanders' clips and the nodes `PropR`, `PropL`, `Pistol` and `Muzzle` are used by `client/src/scene/Commanders.tsx`;
their shots are on frames 10 and 19 of `Shoot`. The frames of the punches, kicks and stabs match `CLIP_BLOWS` in `client/src/scene/anim.ts`; change both together.
