"""Commander picker pictures: puts the cut-outs that gog_lowpoly.py writes (DIR/BRANCH_commander_thumb.png)
on the picker's background colours.   python thumbs.py DIR OUT_DIR"""
import sys

from PIL import Image

SAGE, SLATE = ((178, 190, 158), (134, 148, 116)), ((166, 184, 212), (116, 136, 170))
for branch, (top, low) in dict(army=SAGE, navy=SLATE, marines=SAGE, airforce=SLATE).items():
    cut = Image.open(f"{sys.argv[1]}/{branch}_commander_thumb.png").convert("RGBA").resize((256, 272), Image.LANCZOS)
    back = Image.new("RGB", (1, 2))
    back.putdata([top, low])
    back = back.resize((256, 272), Image.BILINEAR).convert("RGBA")
    back.alpha_composite(cut)
    back.convert("RGB").save(f"{sys.argv[2]}/{branch}.webp", quality=84, method=6)
