# Metal signs for the on-screen display

`client/public/ui/*.webp`: signs with 3D letters, 3D figures for the timers, and the plates that `styles.css` cuts in nine
with `border-image`. The look comes from the title sign of the trailer.

Needs Blender as a Python module (`pip install bpy pillow fonttools brotli`, Python 3.13). `FONT_DIR/bs.ttf` is the
weight 800 file of the npm package `@fontsource/big-shoulders-display`, converted from woff2 with fontTools.

```sh
python gog_ui.py FONT_DIR raw your-move     # one picture; without a name it lists them all
python pack.py raw ../../../client/public/ui
```

`raw/title.png` is the trailer's own title picture (1920x1080). To add a sign, put it in `SIGNS` in `gog_ui.py`, in `HEIGHT`
in `pack.py` and in `SIGNS` in `client/src/ui/Metal.tsx`.

The fonts in `client/public/fonts` (Big Shoulders Display and Inter) are under the SIL Open Font License.
