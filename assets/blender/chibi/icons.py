"""How to play pictures: crops the cut-outs from `gog_smooth.py RANK BRANCH DIR/BRANCH-RANK --icon`
to one size, every man equally tall.   python icons.py DIR OUT_DIR"""
import os
import sys

from PIL import Image

W, H = 152, 240
ART = dict(general5="5-star-general", general4="4-star-general", general3="3-star-general", general2="2-star-general",
           general1="1-star-general", colonel="colonel", ltcolonel="lieutenant-colonel", major="major",
           captain="captain", lt1="1st-lieutenant", lt2="2nd-lieutenant", sergeant="sergeant", private="private",
           spy="spy", flag="flag")
for branch in ("army", "navy", "marines", "airforce"):
    os.makedirs(f"{sys.argv[2]}/{branch}", exist_ok=True)
    for rank, art in ART.items():
        cut = Image.open(f"{sys.argv[1]}/{branch}-{rank}/icon.png").convert("RGBA")
        cut = cut.crop(cut.getchannel("A").getbbox())
        k = min(W / cut.width, H / cut.height)
        cut = cut.resize((round(cut.width * k), round(cut.height * k)), Image.LANCZOS)
        out = Image.new("RGBA", (W, H))
        out.paste(cut, ((W - cut.width) // 2, H - cut.height))
        out.save(f"{sys.argv[2]}/{branch}/{art}.webp", quality=84, method=6)
