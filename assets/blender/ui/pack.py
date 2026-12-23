"""Crops and shrinks the pictures from gog_ui.py for the web.   python pack.py RAW_DIR OUT_DIR
RAW_DIR also holds title.png, the title sign of the trailer (1920x1080)."""
import sys

from PIL import Image

RAW, OUT = sys.argv[1:]
# height in pixels (about 3 times the size on screen)
HEIGHT = {
    "title": 420, "your-move": 160, "their-move": 160, "deploy": 110, "won": 260, "lost": 260, "split": 260,
    "victory": 460, "defeat": 460, "draw": 460, "plate": 360, "btn-green": 176, "btn-brass": 176, "btn-red": 176,
    "round": 144, "round-on": 144,
}
for name, h in HEIGHT.items():
    im = Image.open(f"{RAW}/{name}.png")
    im = im.crop(im.getchannel("A").point(lambda a: 255 * (a > 8)).getbbox())
    im = im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
    im.save(f"{OUT}/{name}.webp", quality=86, method=6)
    print(name, im.size)
# twelve cells of 80 units side by side; both colours are cut alike
for name in ("digits", "digits-red"):
    im = Image.open(f"{RAW}/{name}.png")
    unit = im.width / 1179
    half, mid = 480 * unit, im.height / 2
    im = im.crop(tuple(round(v) for v in (im.width / 2 - half, mid - 62 * unit, im.width / 2 + half, mid + 62 * unit)))
    im.resize((960, 124), Image.LANCZOS).save(f"{OUT}/{name}.webp", quality=88, method=6)
