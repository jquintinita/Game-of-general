"""Builds every Game of the Generals piece in the smooth chibi style.

Usage: python gog_smooth.py RANK BRANCH OUT_DIR [--look | --final | --icon]

RANK is a key of RANKS below, BRANCH is army, navy, marines or airforce. Each piece is the same man as in
general5_smooth.py (--base), wearing the uniform of his rank, with his own
hair colour. --look renders a quick preview; --final bakes the
textures, writes the 3D file and renders the pictures.
"""
import math
import os
import random
import sys

RANK, BRANCH, OUT_ARG = sys.argv[1:4]
MODE = sys.argv[4].lstrip("-") if len(sys.argv) > 4 else "look"
sys.argv = [sys.argv[0], OUT_ARG]

import bpy  # noqa: E402
import general5_smooth as G  # noqa: E402
from general5_smooth import (V, VC, GROUP, X, Y, Z, Matrix, Vector, across, axis_map, block, blocky,  # noqa: E402
                             cage, dome, ellipse, frame, hard, leaf, merge, mir, on, patch, pipe,
                             piping, plait, resample, rings_along, shade, soft, spline, star)

OFFICER = dict(tunic="4B4C36", lapel="51523B", olive="4A4B35", band="45462F", trouser="4A4836", shirt="A8946A",
               tie="24221C", boot="211F22", sole="121114", glove="2B2A2C")
BROWN = dict(boot="5A3420", sole="2C1B12", lace="38211A")
KHAKI = dict(tunic="6A6040", lapel="726846", olive="6A6040", band="6A6040", trouser="665C3D", webbing="6E6340")
GENERAL = dict(cap="peaked", trim="gold", strap="gold", leaves=1, collar="star", board="gold", cuffs=2, patch="stars",
               name=1, white=True)

RANKS = {
    "general5": dict(title="5-Star General", original=1, cap="peaked"),
    "general4": dict(GENERAL, title="4-Star General", crest="eagle", stars=4, rows=4, hang=3, wings=1, cuffs=2, chest=1,
                     mustache="walrus", hair="D3D0CB", colours=OFFICER),
    "general3": dict(GENERAL, title="3-Star General", crest="eagle", stars=3, rows=3, cuffs=1, patch="shield", chest=1,
                     mustache="handlebar", hair="D8D6D2", colours=OFFICER),
    "general2": dict(GENERAL, title="2-Star General", crest="stars", stars=2, rows=3, cuffs=1, belt="leather", holster=1,
                     mustache="chevron", hair="CBC8C4", colours=OFFICER),
    "general1": dict(GENERAL, title="1-Star General", crest="stars", stars=1, rows=2, cuffs=1, patch=None,
                     mustache="pencil", hair="D6D2CA", colours=OFFICER),
    "colonel": dict(title="Colonel", cap="peaked", strap="leather", leaves=1, crest="eagle", collar="eagle", board="eagle",
                    rows=2, belt="leather", cross=1, cuffs=0, patch="shield", mustache="handlebar", hair="5E2C18",
                    colours=dict(OFFICER, **BROWN)),
    "ltcolonel": dict(title="Lieutenant Colonel", cap="garrison", crest="oak-silver", collar="oak-silver",
                      board="oak-silver", rows=2, belt="cloth", hair="4A2F1E", colours=dict(OFFICER, **BROWN)),
    "major": dict(title="Major", cap="peaked", strap="leather", visor="leather", crest="oak-gold", collar="oak-gold",
                  board="oak-gold", rows=0, wings=1, belt="cloth", binoculars=1, patch="round", bloused=1, cargo=1,
                  hair="B08038", colours=dict(OFFICER, **BROWN)),
    "captain": dict(title="Captain", cap="peaked", strap="leather", visor="leather", crest="eagle", collar="bars2",
                    board="bars2", rows=1, belt="leather", holster=1, pouches=(44, 66), patch="round", bloused=1,
                    hair="9A4520", colours=dict(OFFICER, **BROWN)),
    "lt1": dict(title="1st Lieutenant", cap="garrison", crest="bar-silver", collar="bar-silver", board="bar-silver",
                belt="web", pouches=(-70, -42, 38, 62, 86), radio=1, bloused=1, cargo=1, hair="2B1C14",
                colours=dict(OFFICER, **BROWN, **KHAKI)),
    "lt2": dict(title="2nd Lieutenant", cap="garrison", crest="bar-gold", collar="bar-gold", board="bar-gold",
                belt="cloth", patch="round", bloused=1, cargo=1, hair="C79A4C", colours=dict(OFFICER, **BROWN, **KHAKI)),
    "sergeant": dict(title="Sergeant", cap="helmet", crest="chevrons", coat="shirt", belt="web",
                     pouches=(-70, -42, 42, 70), pack=1, rifle=1, patch="chevrons", bloused=1, cargo=1, hair="1C1817",
                     colours=dict(OFFICER, **BROWN, tunic="83724B", lapel="8A794F", trouser="4B4D31", shirt="4A5234",
                                  webbing="5F5738", helmet="4A5230")),
    "private": dict(title="Private", cap="helmet", chinstrap=1, coat="shirt", belt="web", pouches=(-70, -42, 42, 70),
                    pack=1, rifle=1, bloused=1, cargo=1, hair="80582F",
                    colours=dict(OFFICER, **BROWN, tunic="4F563A", lapel="565D40", trouser="4A5037", shirt="3E472B",
                                 webbing="5A5636", helmet="4C5437")),
    "spy": dict(title="Spy", cap="fedora", coat="trench", glasses=1, gloves=1, belt="trench", hair="17161B",
                colours=dict(OFFICER, tunic="23273A", lapel="292E43", olive="23273A", band="101118", trouser="1C1D26",
                             shirt="E2DEDA", tie="17171C", glove="1E1D21", leather="1A1D2B")),
    "flag": dict(title="The Flag", cap="peaked", strap="gold", crest="badge", coat="dress", trim="gold", gloves=1,
                 belt="white", cord=1, rows=2, patch="dress", flagpole=1, board="plain", cuffs=1, stripe="red",
                 hair="1B1614", colours=dict(OFFICER, tunic="22315E", lapel="273768", olive="22315E", band="1B274D",
                                             trouser="22315E", glove="E9E6E0", skin="B8764C", webbing="E6E3DC")),
}

# The commander in chief each player picks: one for each branch, richer than any rank.
WHITE_GLOVES = dict(glove="E9E6E0")
COMMANDER = dict(title="Commander", cap="peaked", trim="gold", strap="gold", leaves=1, garland=1, board="fringe", rows=3, hang=3,
                 stripe="gold")
COMMANDERS = {
    "army": dict(COMMANDER, crest="eagle", collar="star", cuffs=3, belt="leather", sash=1, gloves=1, patch="stars", stars=5,
                 mustache="handlebar", hair="5A3A24", mood="smile", right="baton", left="map",
                 colours=dict(OFFICER, **WHITE_GLOVES, tunic="51543A", lapel="595C41", olive="51543A", trouser="4C4E37", leather="6E4128")),
    "navy": dict(COMMANDER, crest="branch", coat="dress", double=1, cuffs=3, belt="white", patch="round", mustache="walrus", beard=1,
                 hair="6A4A32", mood="smile", name=1, right="spyglass", left="saber", boardmat="band",
                 colours=dict(OFFICER, tunic="E4E2DD", lapel="EFEDE8", olive="EAE8E3", band="161B30", trouser="1E2747", shirt="E9E6E0",
                              webbing="E6E3DC", boot="232225")),
    "marines": dict(COMMANDER, crest="branch", coat="dress", trim="red", stripe="stripe", cuffs=2, cuffmat="stripe", belt="leather", sash=1,
                    gloves=1, patch="shield", scar=1, hair="3A2A20", right="binoculars", left="tasselled",
                    colours=dict(OFFICER, **WHITE_GLOVES, tunic="22382A", lapel="294232", olive="22382A", band="8A1E26", trouser="1E3024",
                                 boot="232225", leather="6E4128")),
    "airforce": dict(COMMANDER, crest="branch", collar="star", cuffs=3, belt="cloth", aiguillette=1, wings=1, patch="round", glasses=1,
                     hair="5E4026", mood="grin", right="mapflag",
                     colours=dict(OFFICER, tunic="2B436F", lapel="314C7A", olive="2B436F", band="1B2A4C", trouser="263C64", shirt="B4C8E4",
                                  tie="1B2746", boot="232225")),
}
RANKS["commander"] = COMMANDERS[BRANCH]


# ------------------------------------------------------------------ branches
HAIR = ["1C1817", "80582F", "5E2C18", "B08F55", "2B1C14", "9A4520", "4A2F1E", "C79A4C", "17161B", "6A5946"]
JUNIOR = ("sergeant", "private")


def branch_uniform():
    """Turn the Army uniform in C into the one of this branch."""
    if BRANCH == "army" or RANK == "commander":
        return
    order = list(RANKS)
    if "hair" in C and not C.get("white") and RANK != "flag":
        C["hair"] = HAIR[(order.index(RANK) * 3 + {"navy": 1, "marines": 4, "airforce": 8}[BRANCH]) % len(HAIR)]
    col = C["colours"] = dict(C.get("colours", {}))
    black = dict(boot="232225", sole="121114", lace="2E2C30", leather="26252A", visor="181922")
    col.update(black)
    C.pop("visor", None)
    officer = RANK not in JUNIOR + ("spy", "flag", "lt1", "lt2")
    if RANK == "spy":
        tone = {"navy": "17191F", "marines": "27352A", "airforce": "3B4A66"}[BRANCH]
        light = {"navy": "1D2027", "marines": "2E3E31", "airforce": "435474"}[BRANCH]
        col.update(tunic=tone, lapel=light, olive=tone, leather=tone, glove="1E1D21")
        return
    if BRANCH == "navy":
        blue = dict(tunic="222D50", lapel="29355D", olive="222D50", trouser="1E2747", shirt="E9E6E0", tie="17181F",
                    webbing="4C5468", helmet="4C5A70", band="161B30")
        white = dict(blue, tunic="E4E2DD", lapel="EFEDE8", olive="EAE8E3")
        if RANK in JUNIOR:
            C.update(coat="jumper", cap="sailor", bloused=0, cargo=0, pack=0, chinstrap=0)
            col.update(blue, webbing="6D6A55")
            if RANK == "private":
                col.update(tunic="E4E2DD", trouser="E0DED9", lapel="222D50")
        elif RANK in ("lt1", "lt2"):
            C.update(bloused=0, cargo=0)
            col.update(blue)
        elif RANK == "flag":
            C.update(stripe="gold")
            col.update(white, webbing="E6E3DC")
        else:
            C.update(coat="dress", cuffs=0, bloused=0, cargo=0, boardmat="band")
            col.update(white, glove="E9E6E0", webbing="2A3557", pad="2A3557")
            if C["cap"] == "garrison":
                col.update(olive="222D50", lapel="EFEDE8")
    elif BRANCH == "marines":
        green = dict(tunic="22382A", lapel="294232", olive="22382A", band="8A1E26", trouser="1E3024", shirt="B5A178",
                     tie="1B2A20", webbing="4B4E3A", helmet="4A5637", pad="4B4E3A")
        col.update(green)
        if RANK in JUNIOR + ("lt1", "lt2"):
            C.update(coat="shirt", camo=1)
            col.update(tunic="6B6E48", lapel="70734C", olive="6B6E48", trouser="6B6E48", helmet="6B6E48", shirt="39422B")
        else:
            C.update(trim="red", stripe="stripe")
        if RANK == "flag":
            col.update(olive="E8E6E1", webbing="E6E3DC")
    elif BRANCH == "airforce":
        blue = dict(tunic="2B436F", lapel="314C7A", olive="2B436F", band="1B2A4C", trouser="263C64", shirt="B4C8E4",
                    tie="1B2746", webbing="46546E", helmet="4F6485", pad="46546E", gold="C9CDD6", golddk="8A8F9B")
        col.update(blue)
        if RANK in JUNIOR:
            C.update(cap="beret", chinstrap=0)
            col.update(tunic="5B7090", lapel="637A9B", trouser="4A5E7C", shirt="26344F", olive="233F7B", webbing="3B4559")
            if RANK == "sergeant":
                col.update(tunic="4A6288", lapel="526C94", trouser="3C5070")
        if RANK == "flag":
            C.update(stripe="white")
            col.update(webbing="E6E3DC")


C = RANKS[RANK]
branch_uniform()
get = C.get
G.NAME = f"{BRANCH}_{RANK}"

# extra surface kinds, then this rank's own colours
G.MATS.update({
    "leather": ("5B321E", 0.42, 0, 0.45, 0), "helmet": ("4C5531", 0.58, 0, 0.45, 0), "mustache": ("D3D0CB", 0.65, 0, 0, 0),
    "gun": ("2C2D30", 0.42, 0.35, 0.55, 0), "gunstock": ("232326", 0.60, 0, 0.45, 0), "lens": ("0B0D14", 0.10, 0, 0.1, 0),
    "stripe": ("A8232C", 0.75, 0, 0, 1), "flagblue": ("1F3F9A", 0.7, 0, 0, 1), "flagred": ("BE1E2D", 0.7, 0, 0, 1),
    "flagwhite": ("EFECE6", 0.7, 0, 0, 1), "flagsun": ("F0B92C", 0.6, 0, 0, 0),
    "sash": ("B3202B", 0.55, 0, 0, 1), "scar": ("B4584C", 0.7, 0, 0, 0), "wood": ("7A4526", 0.45, 0, 0.3, 0),
    "paper": ("FFFFFF", 0.8, 0, 0, 0),
})
G.MATS["rankgold"] = G.MATS["gold"]
for key, hexc in get("colours", {}).items():
    G.MATS[key] = (hexc,) + G.MATS[key][1:]
if get("hair"):
    G.MATS["hair"] = (C["hair"],) + G.MATS["hair"][1:]
    G.MATS["mustache"] = (C["hair"],) + G.MATS["mustache"][1:]
if get("white"):
    G.MATS["brow"] = ("A9A49E",) + G.MATS["brow"][1:]
elif get("hair"):
    r_, g_, b_ = (int(C["hair"][i:i + 2], 16) for i in (0, 2, 4))
    G.MATS["brow"] = ("%02X%02X%02X" % (int(r_ * .55), int(g_ * .5), int(b_ * .5)),) + G.MATS["brow"][1:]
if get("visor") == "leather":
    G.MATS["visor"] = ("55301D", 0.34, 0, 0.35, 0)
if BRANCH == "airforce" and RANK != "commander":
    G.CREASE[0] = (.05, .055, .07, 1)
if get("camo"):
    for k in ("tunic", "lapel", "olive", "trouser", "helmet"):
        G.CAMO[k] = [("3F5230", 7.0, .50), ("4A3524", 8.5, .56), ("1B1D17", 10.0, .60)]
for i, k in enumerate(G.MATS):
    G.MAT_ID[k] = i

TRIM = {"gold": "gold", "red": "stripe"}.get(get("trim"), "lapel")
COAT = get("coat", "jacket")
G.MOOD = get("mood", "stern")
HELD = {s: k for s, k in ((-1, get("right") or ("rifle" if get("rifle") else "flag" if get("flagpole") else None)), (1, get("left"))) if k}


# ------------------------------------------------------------------ insignia
def flat_map(p, n, up=Z):
    """Mapper for ornaments on a flat spot."""
    r, u = frame(n, up)
    return lambda a, b: (p + r * a + u * b, n)


def eagle(mp, x, y, k, mat):
    """Spread eagle: feathered wings, tail, breast and head."""
    for s in (-1, 1):
        for i in range(5):
            w = math.pi / 2 - s * (.42 + i * .30)
            ln = (.52, .56, .52, .44, .34)[i] * k
            bx, by = x + s * (.10 + .03 * i) * k, y + (.06 - .05 * i) * k
            leaf(mp, bx + math.cos(w) * ln * .5, by + math.sin(w) * ln * .5, w, ln, .15 * k, mat, False, .06 * k, .01, 7)
    for i in (-1, 0, 1):
        w = -math.pi / 2 + i * .38
        leaf(mp, x + math.cos(w) * .30 * k, y + math.sin(w) * .30 * k, w, .30 * k, .14 * k, mat, False, .06 * k, .01, 6)
    p, n = mp(x, y)
    dome(p, n, .15 * k, .13 * k, mat, False, 12, 1.35)
    p, n = mp(x, y + .24 * k)
    dome(p, n, .085 * k, .12 * k, mat, False, 10)
    leaf(mp, x - .10 * k, y + .24 * k, math.pi, .12 * k, .06 * k, mat, False, .08 * k, .03, 4)


def oak(mp, x, y, k, mat):
    """Oak leaf badge of a Major or Lieutenant Colonel."""
    piping(mp, [(x, y - .56 * k), (x, y - .30 * k)], .040 * k, mat, .04, .02)
    leaf(mp, x, y + .06 * k, math.pi / 2, .98 * k, .74 * k, mat, True, .14 * k, .012)


def anchor(mp, x, y, k, mat="gold", rot=0.0, lift=.02):
    c, s = math.cos(rot), math.sin(rot)
    q = lambda a, b: mp(x + (a * c - b * s) * k, y + (a * s + b * c) * k)
    r = .062 * k
    piping(q, [(0, .34), (0, -.48)], r, mat, .05 * k, lift)
    piping(q, [(-.24, .22), (.24, .22)], r * .9, mat, .05 * k, lift + .01)
    piping(q, [(.11 * math.cos(w), .45 + .11 * math.sin(w)) for w in (math.pi * i / 6 for i in range(12))], r * .7, mat, .05, lift, True)
    piping(q, [(.44 * math.sin(w), -.06 - .42 * math.cos(w)) for w in (math.radians(a) for a in range(-78, 79, 13))], r, mat, .05 * k, lift)
    for t in (-1, 1):
        leaf(q, t * .43, -.22, math.pi / 2 + t * .15, .30, .20, mat, False, .07 * k, lift, 5)


def winged_star(mp, x, y, k, mat="gold"):
    for s in (-1, 1):
        for i in range(4):
            ln, w = (.92 - .16 * i) * k, .30 - .13 * i
            leaf(mp, x + s * (.20 * k + ln / 2 * math.cos(w)), y + (.10 - .10 * i) * k + ln / 2 * math.sin(w),
                 (0 if s > 0 else math.pi) + s * w, ln, .13 * k, mat, False, .06 * k, .01, 8)
    p, n = mp(x, y)
    dome(p, n, .25 * k, .05 * k, mat, True, 20)
    star(p, n, .24 * k, mat, lift=.04 * k, h=.08 * k)


def globe(mp, x, y, k, mat="gold"):
    """Marines badge: an eagle over a globe, with an upright anchor behind."""
    anchor(mp, x, y - .10 * k, 1.05 * k, mat, 0, .015)
    p, n = mp(x, y - .10 * k)
    dome(p, n, .20 * k, .18 * k, mat, True, 22)
    for a in (-.10, 0, .10):
        piping(lambda u, v: (p + frame(n)[0] * u + frame(n)[1] * v + n * .19 * k * math.sqrt(max(0, 1 - (u * u + v * v) / (.21 * k) ** 2)), n),
               [(a * k * math.cos(t), .19 * k * math.sin(t)) for t in (math.radians(q) for q in range(-80, 81, 16))], .012 * k, "golddk", .03, .004)
    eagle(mp, x, y + .30 * k, .80 * k, mat)


EMBLEM = {"navy": anchor, "marines": globe, "airforce": winged_star}.get(BRANCH)


def bars(mp, x, y, k, mat, n, wide=False):
    for i in range(n):
        dx = (i - (n - 1) / 2) * .17 * k
        p, q = mp(x + dx, y)
        p2, _ = mp(x + dx, y + .01)
        u = (p2 - p).normalized()
        block(p + q * .02, u.cross(q), q, u, (.10 * k, .06, .36 * k), mat, .92, .015, 2)


def insignia(mp, kind, k, x=0.0, y=0.0, up=Z):
    if kind == "star":
        p, n = mp(x, y)
        star(p, n, .125 * k, lift=.012, up=up)
    elif kind == "eagle":
        eagle(mp, x, y, .38 * k, "silver")
    elif kind and kind.startswith("oak"):
        oak(mp, x, y, .42 * k, "silver" if "silver" in kind else "rankgold")
    elif kind and kind.startswith("bar"):
        bars(mp, x, y, .72 * k, "rankgold" if "gold" in kind else "silver", 2 if "2" in kind else 1)


def wreath(mp, r, k, mat="gold", n=8):
    """Two laurel branches, open at the top."""
    for s in (-1, 1):
        piping(mp, [(r * math.cos(w), r * math.sin(w)) for w in
                    (-math.pi / 2 + s * (.02 + i * .26) for i in range(11))], .020 * k, mat, .05, .012)
        for i in range(n):
            w = -math.pi / 2 + s * (.30 + i * 2.5 / n)
            for q in (-1, 1):
                rr = r + q * .052 * k
                leaf(mp, rr * math.cos(w), rr * math.sin(w), w + s * (math.pi / 2 - q * .5), .20 * k, .095 * k, mat, False,
                     .05 * k, st=7)


# ---------------------------------------------------------------------- face
def mustache(t, style):
    """Each half is a tapered lock on the lip; path points are (x, z, half thickness)."""
    P = {"walrus": [(.0, 6.70, .115), (.20, 6.70, .135), (.40, 6.60, .125), (.54, 6.44, .095), (.60, 6.28, .035)],
         "handlebar": [(.0, 6.70, .085), (.18, 6.69, .115), (.38, 6.62, .095), (.56, 6.60, .062), (.70, 6.68, .042), (.74, 6.80, .016)],
         "chevron": [(.0, 6.72, .105), (.18, 6.70, .115), (.34, 6.63, .105), (.47, 6.54, .070), (.52, 6.49, .025)],
         "pencil": [(.02, 6.69, .040), (.18, 6.70, .060), (.34, 6.67, .052), (.48, 6.61, .034), (.55, 6.57, .012)]}[style]
    for s in (-1, 1):
        ctr = spline([Vector((x, z, r)) for x, z, r in P], .045)
        rings, m, n = [], len(ctr), 12
        for i, q in enumerate(ctr):
            a, b = ctr[max(0, i - 1)], ctr[min(m - 1, i + 1)]
            tx, tz = b.x - a.x, b.y - a.y
            ln = math.hypot(tx, tz) or 1
            nx, nz = -tz / ln, tx / ln
            ring = []
            for j in range(n):
                w = 2 * math.pi * j / n
                groove = 1 + (.10 if j % 2 else -.06)
                u, h = math.cos(w) * q.z * groove, math.sin(w) * q.z * 1.15 * groove
                p, nn = t.front(s * (q.x + nx * u), q.y + nz * u)
                ring.append(p + nn * (h + .012))
            rings.append(ring)
        soft(*cage(rings), "mustache", 1, 1, lambda i: (lambda k: (k, k, k))(random.Random(i).uniform(.86, 1.14)))


def beard(t):
    """Full trimmed beard along the jaw, open around the mouth."""
    edge = [(0, 6.36), (12, 6.36), (20, 6.44), (27, 6.66), (38, 6.86), (52, 6.96), (66, 7.06), (76, 7.40), (84, 7.52)]
    cols = [(-a, z) for a, z in reversed(edge[1:])] + edge
    rnd, rings = random.Random(5), []
    for i, (a, z1) in enumerate(cols):
        d = Vector((math.sin(math.radians(a)), -math.cos(math.radians(a)), 0))
        chin = max(0, math.cos(math.radians(a * 1.35)))
        thin = min(1, (90 - abs(a)) / 34)
        z0 = 5.92 + .75 * max(0, (abs(a) - 45) / 39) ** 1.4
        at = lambda z, k: t.cyl(a, z)[0] + d * k
        k = (.12 + .13 * chin) * thin * (1.18 if i % 2 else .92)
        low = at(max(z0, 6.02), k * 1.25 + .02) + Vector((0, 0, -.20 * chin - .06 + rnd.uniform(-.03, .03)))
        rings.append([at(z1, -.05), at(z1 - .02, .05 * thin + .015), at(z1 - .10, k), at((z0 + z1) / 2, k * 1.15), low,
                      at(max(z0, 6.02), -.10) + Vector((0, 0, -.10 * chin))])
    soft(*cage(rings, tri=True), "mustache", 2, 1, lambda i: (lambda q: (q, q, q))(random.Random(i).uniform(.82, 1.20)), factor=.35)


def scar(t):
    piping(t.front, [(-.84, 8.12), (-.76, 7.92)], .030, "scar", .04, .006)
    piping(t.front, [(-.66, 7.66), (-.58, 7.30), (-.56, 6.96)], .030, "scar", .04, .006)
    for z in (7.20, 7.06):
        x = -.57
        piping(t.front, [(x - .10, z - .03), (x + .10, z + .03)], .018, "scar", .04, .008)


def sunglasses(t):
    for s in (-1, 1):
        p, _ = t.front(s * .50, 7.45)
        n = Vector((s * .16, -1, 0)).normalized()
        r, u = frame(n)
        block(p + n * .12, r, n, u, (.72, .10, .44), "gunstock", .96, .045, 3)
        block(p + n * .17, r, n, u, (.62, .05, .34), "lens", .94, .02, 2)
        path = [p + n * .12 + r * s * .33 + u * .12]
        for a in range(48, 82, 8):
            q, m = t.cyl(s * a, 7.56)
            path.append(q + m * .07)
        pipe(spline(path, .08), .045, "gunstock", 8)
    p, n = t.front(0, 7.56)
    block(p + n * .10, X, n, Z, (.34, .08, .10), "gunstock", .95, .03, 2)


# ------------------------------------------------------------------ headgear
def oval(z, rx, ry, n=32, lift=0.0, sag=0.0, cy=0.0):
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        s, c = math.sin(a), math.cos(a)
        out.append(Vector((rx * s, cy - ry * c, z + lift * c - sag * s * s)))
    return out


def peaked_cap():
    N = 32

    def ring(z, r, front=None, lift=0.0, sag=0.0, ry=.97):
        out = []
        for i in range(N):
            a = 2 * math.pi * i / N
            s, c = math.sin(a), math.cos(a)
            q = r + ((front if front is not None else r) - r) * max(0, c) ** 1.5
            out.append(Vector((q * s, -q * c * ry, z + lift * c - sag * s * s)))
        return out

    band = hard(*cage([ring(7.95, 1.52), ring(8.0, 1.58), ring(8.5, 1.60), ring(9.02, 1.62)], False, False), "band")
    prof = [(8.98, 1.60, 1.60, .0), (9.04, 1.66, 1.65, .0), (9.20, 1.84, 1.74, .02), (9.42, 2.09, 1.84, .05),
            (9.58, 2.19, 1.90, .08), (9.68, 2.20, 1.90, .10), (9.80, 2.12, 1.84, .13), (9.98, 1.80, 1.65, .15),
            (10.14, 1.42, 1.32, .14), (10.24, .90, .85, .10), (10.28, .35, .33, .03)]
    crown = soft(*cage([ring(z, r, f, l, .16 * max(0, min(1, (z - 9.04) / .4))) for z, r, f, l in prof], False, True), "olive",
                 1, 1, lambda i: (lambda k: (k, k, k))(random.Random(i // 3 + len(RANK)).uniform(.88, 1.12)))
    piping(lambda a, z: crown.cyl(a, z), [(a, 9.63 + .09 * math.cos(math.radians(a)) - .16 * math.sin(math.radians(a)) ** 2)
                                          for a in range(0, 360, 6)], .022, "olive", 6, .0, True)
    pipe(ring(9.03, 1.655), .034, TRIM if TRIM == "gold" else "olive", 10, True)

    K, rows, lim = 25, [], math.cos(math.radians(74))
    for i in range(K):
        a = math.radians(-74 + 148 * i / (K - 1))
        s, c = math.sin(a), math.cos(a)
        e = max(0, (c - lim) / (1 - lim)) ** .62
        P = lambda k, dz: Vector(((1.56 + .16 * k * e) * s, -(1.52 + .70 * k * e) * c,
                                  8.32 - (.43 * max(0, k) ** 1.25) * (.35 + .65 * e) + dz))
        rows.append([P(-.15, .02), P(.2, 0), P(.45, 0), P(.7, 0), P(.92, .0), P(1.0, -.03), P(1.0, -.075), P(.9, -.10), P(0, -.11)])
    m = len(rows[0])
    vf = [(r * m + i, r * m + i + 1, (r + 1) * m + i + 1, (r + 1) * m + i) for r in range(K - 1) for i in range(m - 1)]
    vf += [tuple(range(m)), tuple(reversed(range((K - 1) * m, K * m)))]
    vis = hard([v for r in rows for v in r], vf, "visor")

    zc = lambda a: 8.42 + .045 * math.cos(math.radians(a))
    cyl = lambda a, z: band.cyl(a, z)
    arc = [(a, zc(a)) for a in range(-88, 89, 4)]
    gold = get("strap") == "gold"
    path, nor = on(cyl, arc, 4, .02)
    pipe(path, .10, "golddk" if gold else "leather", 8, False, nor, .35)
    if gold:
        for dz in (.066, -.066):
            path, nor = on(cyl, [(a, z + dz) for a, z in arc], 4, .045)
            pipe(path, .036, "gold", 8)
        path, nor = on(cyl, arc, 1.2, .05)
        plait(path, nor, .045, .02, .16, .016)
    for s in (-1, 1):
        p, q = band.cyl(s * 40, zc(40))
        r, u = frame(q)
        block(p + q * .05, r, q, u, (.13, .13, .27), "gold" if gold else "leather", .92, .025, 2)
        p, q = band.cyl(s * 86, zc(86))
        dome(p, q, .13, .14, "gold")

    def vm(a, b):
        w = a / 1.8
        rr = 1.52 + b * max(.2, (math.cos(w) - lim) / (1 - lim)) ** .62
        return vis.hit((rr * 1.02 * math.sin(w), -rr * math.cos(w), 12), (0, 0, -1))
    for s in (-1, 1) if get("leaves") else ():
        for i in range(4):
            a, sh = s * (.28 + i * .25), i / 3
            for k in (-1, 1):
                leaf(vm, a + s * .05, .29 - .06 * sh + k * .070 * (1 - .25 * sh), (0 if s > 0 else math.pi) + s * k * .55, .24, .12)
        leaf(vm, s * 1.32, .26, 0 if s > 0 else math.pi, .28, .15)
        piping(vm, [(s * .18, .29), (s * 1.25, .25)], .016, "gold", .06, .012)

    cm = lambda a, b: crown.front(a, 9.55 + b)
    kind, n = get("crest"), get("stars", 0)
    if get("garland"):       # commanders: laurels round the badge and along the band
        wreath(cm, .47, .80)
        for s in (-1, 1):
            for i in range(5):
                bm = lambda a, b: band.cyl(math.degrees(a / 1.6), b)
                for q in (-1, 1):
                    leaf(bm, s * (.12 + .27 * i), 8.80 + q * .055, (0 if s > 0 else math.pi) + s * q * .45, .30, .13)
        n = 0
        kind = "branch" if EMBLEM else kind
    if EMBLEM and kind != "badge":
        kind = "branch"
        EMBLEM(cm, 0, {"navy": .02, "marines": .03, "airforce": .02}[BRANCH], {"navy": .78, "marines": .82, "airforce": .66}[BRANCH])
        for i in range(n):
            p, q = band.front((i - (n - 1) / 2) * .30, 8.80)
            star(p, q, .125, lift=.012)
    if kind == "eagle":
        eagle(cm, 0, .12 if n else .02, .66 if get("garland") else .92, "gold")
        for i in range(n):
            p, q = band.front((i - (n - 1) / 2) * .30, 8.80)
            star(p, q, .125, lift=.012)
    elif kind == "stars":
        r = .36 if n == 1 else .25
        for i in range(n):
            p, q = cm((i - (n - 1) / 2) * .56, .02)
            star(p, q, r, lift=.02)
        for s in (-1, 1):   # small oak sprays keep the band from looking empty
            for i in range(2):
                bm = lambda a, b: band.cyl(math.degrees(a / 1.6), b)
                leaf(bm, s * (.30 + .28 * i), 8.78, (0 if s > 0 else math.pi), .30, .16)
    elif kind == "oak-gold":
        oak(cm, 0, .02, .85, "gold")
    elif kind == "badge":
        wreath(cm, .36, .85)
        p, q = cm(0, 0)
        dome(p, q, .20, .08, "gold", True, 20)
        star(p, q, .17, lift=.07, h=.05)


def garrison_cap():
    """Soft side cap with a turned-up curtain."""
    rows = [(7.98, 1.50, 1.58, .0), (8.35, 1.56, 1.64, .04), (8.75, 1.47, 1.62, .06), (9.08, 1.22, 1.54, .08),
            (9.30, .82, 1.44, .08), (9.40, .34, 1.32, .06)]
    top = soft(*cage([oval(z, rx, ry, 24, l) for z, rx, ry, l in rows], False, True), "olive", 2, 1, shade(61, .92, 1.08))
    # the crease along the top
    ridge = [top.hit((0, y, 14), (0, 0, -1))[0] for y in [-1.15 + 2.3 * i / 20 for i in range(21)]]
    pipe(ridge, .035, "lapel", 8)
    N = 48

    def edge(z0, rx, ry, rise):
        out = []
        for i in range(N):
            a = 2 * math.pi * i / N
            s, c = math.sin(a), math.cos(a)
            out.append(Vector((rx * s, -ry * c, z0 + rise * abs(s) ** .8 + .04 * c)))
        return out
    fl = [edge(7.95, 1.56, 1.63, 0), edge(7.93, 1.63, 1.70, 0), edge(8.10, 1.66, 1.73, .10), edge(8.42, 1.62, 1.72, .30),
          edge(8.45, 1.59, 1.69, .30), edge(8.40, 1.54, 1.66, .28)]
    flap = soft(*cage(fl, False, False), "olive", 1, 0, None)
    e = [p + Vector((0, 0, .0)) for p in edge(8.445, 1.61, 1.71, .30)]
    pipe(e, .026, "gold" if RANK == "ltcolonel" else "lapel", 8, True)
    p, q = flap.cyl(27, 8.36)
    insignia(flat_map(p, q), C["crest"], 1.45)
    return flap


def helmet():
    rows = [(7.92, 1.66, 1.74), (7.96, 1.88, 1.97), (8.04, 1.84, 1.93), (8.22, 1.76, 1.83), (8.60, 1.73, 1.79), (9.05, 1.60, 1.66),
            (9.42, 1.32, 1.37), (9.68, .92, .96), (9.80, .45, .47)]
    h = soft(*cage([oval(z, rx, ry, 32, -.10 if z < 8.3 else 0, .07 if z < 8.3 else 0) for z, rx, ry in rows], False, True), "helmet", 1, 1,
             lambda i: (lambda k: (k, k, k))(random.Random(i // 4).uniform(.90, 1.10)))
    pipe([v + Vector((0, 0, .01)) for v in oval(7.96, 1.88, 1.97, 48, -.10, .07)], .035, "helmet", 8, True)
    path, nor = on(lambda a, z: h.cyl(a, z), [(a, 8.46) for a in range(0, 360, 4)], 4, .03)
    pipe(path, .085, "webbing" if RANK == "private" else "leather", 8, True, nor, .28)
    if get("crest") == "chevrons":
        fm = lambda a, b: h.front(a, 9.02 + b)
        for i in range(3):
            z = .06 + i * .13
            piping(fm, [(-.26, z - .16), (0, z), (.26, z - .16)], .038, "gold", .04, .012)
        piping(fm, [(-.26, -.14), (-.18, -.27), (0, -.32), (.18, -.27), (.26, -.14)], .038, "gold", .04, .012)


def chin_strap():
    pts = [(1.44, 8.15), (1.43, 7.4), (1.38, 6.85), (1.24, 6.32), (1.02, 5.98), (.62, 5.80), (0, 5.72)]
    path = [Vector((-x, -.32, z)) for x, z in pts] + [Vector((x, -.32, z)) for x, z in reversed(pts[:-1])]
    path = spline(path, .10)
    c = Vector((0, -.2, 7.2))
    nor = [Vector((p.x, 0, p.z - c.z)).normalized() for p in path]
    pipe(path, .085, "leather", 8, False, nor, .32)
    for s in (-1, 1):
        block(Vector((s * 1.46, -.32, 7.0)), Y, X * s, Z, (.24, .08, .18), "gold", .9, .02, 2)


def fedora():
    br = [(1.50, 8.02), (1.70, 8.02), (2.05, 8.00), (2.35, 8.05), (2.42, 8.10), (2.40, 8.15), (2.30, 8.13), (2.02, 8.08), (1.66, 8.12)]
    ring = lambda r, z: [Vector((v.x, v.y, v.z + (.24 * (abs(v.x) / 2.4) ** 2 - .20 * max(0, -v.y / 2.4) ** 2) * (r - 1.5) / .9))
                         for v in oval(z, r * .94, r * 1.02, 40)]
    soft(*cage([ring(r, z) for r, z in br], False, False), "olive", 1, 1)
    rows = [(8.05, 1.56, 1.62), (8.45, 1.55, 1.60), (8.95, 1.46, 1.52), (9.38, 1.30, 1.40), (9.60, 1.12, 1.24), (9.62, .85, 1.0),
            (9.48, .50, .72), (9.40, .20, .40)]

    def crown(z, rx, ry):
        out = []
        for v in oval(z, rx, ry, 28):
            pinch = 1 - .20 * max(0, min(1, (z - 8.7) / .8)) * math.exp(-((v.y / ry + .72) / .22) ** 2)
            out.append(Vector((v.x * pinch, v.y, v.z + .10 * max(0, -v.y / ry) * (z > 9))))
        return out
    c = soft(*cage([crown(*r) for r in rows], False, True), "olive", 1, 2, shade(5, .92, 1.08))
    path, nor = on(lambda a, z: c.cyl(a, z), [(a, 8.38) for a in range(0, 360, 4)], 4, .03)
    pipe(path, .17, "band", 10, True, nor, .24)
    p, q = c.cyl(82, 8.36)
    r, u = frame(q)
    block(p + q * .04, r, q, u, (.16, .10, .36), "band", .9, .03, 2)


def sailor_hat():
    """White sailor hat with its brim turned up."""
    soft(*cage([oval(z, rx, ry, 28) for z, rx, ry in ((8.0, 1.50, 1.58), (8.5, 1.50, 1.58), (8.95, 1.38, 1.46), (9.18, 1.05, 1.12),
                                                      (9.27, .5, .54))], False, True), "white", 1, 1, shade(4, .94, 1.05))
    br = [oval(z, rx, rx + .07, 40, .05, -.02) for z, rx in ((7.97, 1.50), (7.95, 1.60), (8.20, 1.70), (8.72, 1.80), (8.77, 1.76), (8.70, 1.70), (8.2, 1.58))]
    w = soft(*cage(br, False, False), "white", 1, 1, shade(6, .95, 1.05))
    for z in (8.16, 8.30, 8.44, 8.58):
        pipe(on(lambda a, b: w.cyl(a, b), [(a, z) for a in range(0, 360, 3)], 3, .008)[0], .012, "white", 6, True)


def beret():
    """Air Force beret, pulled down on one side."""
    b = soft(*cage([oval(z, rx, ry, 28) for z, rx, ry in ((7.95, 1.54, 1.62), (7.98, 1.60, 1.68), (8.20, 1.61, 1.69), (8.24, 1.55, 1.63))],
                   False, False), "gunstock", 1, 0)
    rows = []
    for z, r, dx, tilt in ((8.20, 1.58, 0, 0), (8.36, 1.74, -.05, .05), (8.66, 1.92, -.16, .16), (8.92, 1.86, -.20, .24), (9.12, 1.52, -.16, .26),
                           (9.22, 1.0, -.10, .22), (9.26, .45, -.05, .12)):
        rows.append([Vector((v.x + dx, v.y, v.z + tilt * v.x / 1.6 - .22 * tilt * abs(v.y))) for v in oval(z, r, r * 1.03, 28)])
    t = soft(*cage(rows, False, True), "olive", 1, 1, lambda i: (lambda k: (k, k, k))(random.Random(i // 3).uniform(.88, 1.10)))
    p, q = t.cyl(24, 8.62)
    mp = flat_map(p, q)
    dome(p, q, .27, .05, "band", True, 24)
    p2 = flat_map(p + q * .05, q)
    winged_star(p2, 0, 0, .34, "gold")


def headset():
    """Radio operator's headphones, worn over the garrison cap."""
    zc = 7.46
    arc = [Vector((1.86 * math.cos(a), .12, zc + .30 + 2.42 * math.sin(a))) for a in (math.pi * i / 36 for i in range(37))]
    nor = [Vector((p.x / 1.86, 0, (p.z - zc) / 2.42)).normalized() for p in arc]
    pipe(arc, .12, "gun", 10, False, nor, .45)
    for s in (-1, 1):
        n = X * s
        c = Vector((s * 1.36, .10, zc))
        rg = lambda r, x: [c + n * x + Y * math.cos(a) * r + Z * math.sin(a) * r * 1.15 for a in (2 * math.pi * i / 24 for i in range(24))]
        soft(*cage([rg(.40, .0), rg(.54, .06), rg(.56, .24), rg(.50, .32)]), "gunstock", 1, 0)
        hard(*cage([rg(.44, .30), rg(.46, .46), rg(.40, .54), rg(.26, .54), rg(.22, .50)]), "gun")
        block(c + n * .44 + Z * .62, Y, n, Z, (.18, .12, .40), "gun", .95, .03, 2)
    cable = [Vector((1.78, .0, 6.95)), Vector((1.70, -.35, 6.3)), Vector((1.35, -.85, 5.7)), Vector((1.20, -1.15, 5.2))]
    pipe(spline(cable, .08), .032, "gunstock", 8)


# --------------------------------------------------------------------- torso
JACKET = list(G.TORSO)
if COAT == "trench":
    G.TORSO[:] = [(1.28, 1.80, 1.46, .0, .50), (1.75, 1.76, 1.40, .0, .52), (2.35, 1.66, 1.26, .0, .54), (2.85, 1.56, 1.14, .0, .56),
                  (3.36, 1.48, 1.06, .0, .56), (3.75, 1.52, 1.10, .0, .60)] + JACKET[4:]
LOW = G.TORSO[0][0]


def shirt_and_tie(t):
    fr = t.front
    soft(*cage([ellipse(0, -.05, 5.7, .80, .72, 14), ellipse(0, -.06, 5.98, .80, .74, 14),
                ellipse(0, -.06, 6.05, .72, .66, 14)], False, False), "shirt", 1, 1)
    patch(t, [(-.86, 5.98), (.86, 5.98), (.0, 4.60)], .015, "shirt")
    path = [Vector((0, fr(0, z)[0].y - lift, z)) for z, lift in ((5.66, .10), (5.5, .12), (5.2, .10), (4.9, .08), (4.62, .05))]
    tr = lambda w, p, dep: [p + Vector((-w, .03, 0)), p + Vector((-w * .9, -dep * .4, 0)), p + Vector((0, -dep, 0)),
                            p + Vector((w * .9, -dep * .4, 0)), p + Vector((w, .03, 0)), p + Vector((0, .06, 0))]
    soft(*cage([tr(w, p, .07) for w, p in zip((.10, .13, .19, .22, .20), path)]), "tie", 2, 2)
    kn = [Vector((0, fr(0, z)[0].y - .10, z)) for z in (5.86, 5.78, 5.60, 5.50)]
    soft(*cage([tr(w, p, d) for w, p, d in zip((.15, .19, .15, .10), kn, (.08, .15, .13, .08))]), "tie", 2, 2)
    for s in (-1, 1):
        patch(t, mir([(.08, 5.80), (.20, 5.98), (.84, 6.0), (.70, 5.62), (.40, 5.36)], s), .085, "shirt")


def lapels(t, big=0.0):
    for s in (-1, 1):
        lap = [(-.03, 4.36), (.90 + big, 5.16), (.62 + big * .5, 5.40), (.44, 5.42), (.0, 4.60)]
        col = [(.43, 5.41), (1.02 + big, 5.34), (1.20 + big * .5, 5.66), (.98, 5.95), (.80, 5.98)]
        a = patch(t, mir(lap, s), .115 if s < 0 else .125, "lapel")
        b = patch(t, mir(col, s), .135, "lapel")
        r = .024 if TRIM == "gold" else .020
        piping(a.front, mir([(-.01, 4.38), (.88 + big, 5.16), (.64 + big * .5, 5.38)], s), r, TRIM, lift=.002)
        piping(b.front, mir([(.62 + big * .5, 5.40), (1.0 + big, 5.355), (1.18 + big * .5, 5.66), (1.0, 5.90)], s), r, TRIM, lift=.002)
        if get("collar"):
            p, q = b.front(s * .84, 5.60)
            insignia(flat_map(p, q), C["collar"], 1.0)
        if COAT == "jacket":
            p, q = a.front(s * .57, 5.12)
            dome(p, q, .055, .04, "gold", True, 14)


def pocket(t, s, x0=.52, x1=1.22, z0=3.68, z1=4.36, button="gold", pleat=True):
    """Patch pocket with a pointed flap."""
    m, h = (x0 + x1) / 2, z1 - z0
    patch(t, mir([(x0, z1), (x1, z1), (x1, z0 + .06), (x1 - .08, z0), (x0 + .08, z0), (x0, z0 + .06)], s), .055, "tunic")
    if pleat:
        for dx in (-.07, .07):
            piping(t.front, mir([(m + dx, z0 + .03), (m + dx, z1 - .2)], s), .014, "tunic", .08, .052)
    fl = patch(t, mir([(x0 - .03, z1 + .08), (x1 + .03, z1 + .08), (x1 + .03, z1 - .14), (m, z1 - .28 * min(1, h / .5)),
                       (x0 - .03, z1 - .14)], s), .10, "lapel")
    p, q = fl.front(s * m, z1 - .11)
    dome(p, q, .062, .055, button, seg=12)


RIBBONS = [("red", "white", "red", "red"), ("green", "yellow", "green", "green"), ("blue", "white", "red", "blue"),
           ("orange", "white", "orange", "red"), ("blue", "blue", "yellow", "blue"), ("red", "yellow", "red", "red"),
           ("green", "white", "green", "green"), ("red", "white", "blue", "red"), ("green", "green", "white", "green"),
           ("red", "red", "white", "red"), ("blue", "yellow", "blue", "blue"), ("red", "green", "yellow", "red")]


def ribbons(t, rows, side=1, cols=4, z=4.53, seed=0):
    w, hh = .168, .118
    x0 = .60 if side > 0 else -.60 - cols * w
    patch(t, [(x0 - .02, z - .02), (x0 + cols * w + .02, z - .02), (x0 + cols * w + .02, z + rows * hh + .01),
              (x0 - .02, z + rows * hh + .01)], .045, "ink")
    order = RIBBONS[:]
    random.Random(seed + len(RANK) * 7).shuffle(order)
    order += order
    for j in range(rows):
        for i in range(cols):
            a0, z0, sw = x0 + i * w + .006, z + j * hh + .004, (w - .012) / 4
            for k, c in enumerate(order[j * cols + i]):
                patch(t, [(a0 + k * sw, z0), (a0 + (k + 1) * sw, z0), (a0 + (k + 1) * sw, z0 + hh - .014),
                          (a0 + k * sw, z0 + hh - .014)], .068, c, seat=.03)


def hanging_medals(t, n):
    for i in range(n):
        x = .68 + i * .235
        a, b = (("red", "white"), ("blue", "yellow"), ("green", "white"))[i]
        patch(t, [(x - .085, 4.52), (x + .085, 4.52), (x + .085, 4.24), (x, 4.16), (x - .085, 4.24)], .125, a)
        patch(t, [(x - .028, 4.52), (x + .028, 4.52), (x + .028, 4.20), (x - .028, 4.20)], .135, b, seat=.10)
        p, q = t.front(x, 4.06)
        p = p + Vector((0, -.12, 0))
        if i == 1:
            dome(p, q, .105, .05, "gold", True, 16)
        else:
            star(p, q, .125, h=.05)


def wings(t, x, z):
    mp = lambda a, b: t.front(x + a, z + b)
    p, q = mp(0, 0)
    dome(p, q, .075, .06, "silver", True, 14, 1.2)
    for s in (-1, 1):
        for i in range(3):
            leaf(mp, s * (.17 + .02 * i), .03 - i * .035, (0 if s > 0 else math.pi) + s * (.16 - .10 * i), .28 - .05 * i, .06,
                 "silver", False, .03, .012, 6)


def jacket_buttons(t):
    fr, belt_ = t.front, get("belt")
    zs = (4.18, 3.88) if belt_ else (4.18, 3.76, 3.34, 2.92)
    for z in zs:
        p, q = fr(.10, z)
        dome(p, q, .092, .085, "gold")


def hem(t, z, r=.030):
    pts = resample(G.torso_ring(z, .0), .12, True)
    pipe([t.hit(Vector((p.x * 4, p.y * 4, p.z)), Vector((-p.x, -p.y, 0)))[0] for p in pts], r, TRIM, 8, True)


def torso():
    cv, cf = cage([blocky(0, cy, z, rx, ry, fx) for z, rx, ry, cy, fx in G.TORSO], jitter=.034, seed=2, tri=True)
    waist = []
    for q in (-1, 1):      # soft pulls above the belt and under the arms
        for (x0, z0), (x1, z1), h in (((1.42, 3.98), (.62, 3.66), .045), ((1.46, 4.40), (.98, 3.80), .045), ((1.40, 5.30), (.98, 4.72), .045)):
            for y in (-1, 1):
                waist.append(([Vector((q * (x0 + (x1 - x0) * i / 5), y * (.55 + .50 * i / 5), z0 + (z1 - z0) * i / 5)) for i in range(6)], .10, h))
    t = soft(cv, cf, "tunic", 3, 2, shade(1), folds=waist)
    fr = t.front
    hem(t, LOW + .04)
    if COAT == "shirt":
        # field shirt: open camp collar over an undershirt
        soft(*cage([ellipse(0, -.05, 5.5, .76, .70, 14), ellipse(0, -.05, 6.3, .72, .66, 14)], False, False), "skin", 1, 1, None,
             lambda p: (.92, .80, .74))
        patch(t, [(-.62, 5.98), (.62, 5.98), (.0, 5.06)], .012, "shirt")
        path = [ellipse(0, -.03, 5.90, .80, .72, 30)]
        pipe(path[0], .06, "shirt", 8, True)
        for s in (-1, 1):
            c = patch(t, mir([(.02, 5.04), (.62, 5.12), (1.06, 5.50), (.94, 5.92), (.66, 6.0)], s), .10, "lapel")
            piping(c.front, mir([(.04, 5.05), (.61, 5.13), (1.04, 5.51), (.93, 5.88)], s), .018, "lapel", lift=.002)
            pocket(t, s, button="leather")
        piping(fr, [(-.10, 5.0), (-.10, LOW + .04)], .016, "lapel", lift=.004)
        piping(fr, [(.12, 5.0), (.12, LOW + .04)], .016, "lapel", lift=.004)
        for z in (4.78, 4.36, 3.94, 2.80):
            p, q = fr(.01, z)
            dome(p, q, .065, .05, "leather", True, 14)
    elif COAT == "dress":
        # dress tunic closed to a standing collar
        soft(*cage([ellipse(0, -.05, 5.55, .98, .84, 20), ellipse(0, -.07, 5.90, .90, .80, 20), ellipse(0, -.07, 6.14, .88, .78, 20),
                    ellipse(0, -.07, 6.14, .80, .70, 20)], False, False), "lapel", 1, 0)
        pipe(ellipse(0, -.07, 6.12, .885, .785, 40), .026, TRIM, 8, True)
        pipe(ellipse(0, -.06, 5.72, .965, .835, 40), .026, TRIM, 8, True)
        piping(fr, [(-.02, 5.55), (-.02, LOW + .04)], .025, TRIM, lift=.01)
        for z in (5.28, 4.88, 4.48, 4.08, 3.74, 2.86) if get("belt") else (5.28, 4.84, 4.40, 3.96, 3.52, 3.08):
            for x in (-.34, .34) if get("double") else (.12,):
                p, q = fr(x, z)
                dome(p, q, .085, .08, "gold")
        if not get("cord"):
            for s in (-1, 1):
                pocket(t, s)
                pocket(t, s, .60, 1.36, 2.56, 3.04 if get("belt") else 3.18, pleat=False)
    elif COAT == "jumper":
        jumper(t)
    elif COAT == "trench":
        shirt_and_tie(t)
        lapels(t, .16)
        piping(fr, [(.42, 4.60), (.44, LOW + .04)], .026, "lapel", lift=.01)
        for z in (4.16, 2.72, 2.16):
            for x in (-.34, .20):
                p, q = fr(x, z)
                dome(p, q, .085, .07, "gunstock", True, 16)
        for s in (-1, 1):    # slanted pockets
            patch(t, mir([(.86, 2.86), (1.04, 2.90), (1.22, 2.24), (1.04, 2.20)], s), .07, "lapel")
        upturned_collar()
    else:
        shirt_and_tie(t)
        lapels(t)
        zs = [(-.07, 4.40), (-.07, 2.84), (-.14, 2.42)]
        r = .025 if TRIM == "gold" else .018
        piping(fr, zs, r, TRIM, lift=.014)
        for s in (-1, 1):
            pocket(t, s)
            pocket(t, s, .60, 1.36, 2.56, 3.04 if get("belt") else 3.18, pleat=False)
        jacket_buttons(t)
    if get("rows"):
        ribbons(t, C["rows"], -1 if get("cord") else 1, 4 if C["rows"] > 1 else 3, 4.62 if get("cord") else 4.53)
    if get("hang"):
        hanging_medals(t, C["hang"])
    if get("wings"):
        wings(t, 1.02, 4.53 + .118 * get("rows", 0) + .13)
    if get("chest"):
        ribbons(t, 1, -1, 3, 4.70, 3)
    if get("name"):
        patch(t, [(-1.15, 4.64), (-.67, 4.64), (-.67, 4.52), (-1.15, 4.52)], .055, "ink")
        piping(fr, [(-1.15, 4.64), (-.67, 4.64), (-.67, 4.52), (-1.15, 4.52)], .014, step=.05, lift=.055, closed=True)
    return t


def jumper(t):
    """Sailor's jumper: V neck, square collar with white lines, black scarf."""
    line = "white" if G.MATS["lapel"][0] < "80" else "lapel"
    soft(*cage([ellipse(0, -.05, 5.5, .76, .70, 14), ellipse(0, -.05, 6.3, .72, .66, 14)], False, False), "skin", 1, 1, None,
         lambda p: (.92, .80, .74))
    patch(t, [(-.66, 5.98), (.66, 5.98), (.0, 4.84)], .012, "white")
    piping(t.front, [(-.60, 5.62), (0, 5.52), (.60, 5.62)], .03, "white", lift=.02)
    for s in (-1, 1):
        c = patch(t, mir([(.0, 4.72), (.16, 4.70), (1.10, 5.46), (1.16, 5.92), (.70, 6.0), (.0, 4.90)], s), .10, "lapel")
        for k in (.0, .09):
            piping(c.front, mir([(.20 - k * .3, 4.80 + k * .8), (1.03 - k, 5.48 + k * .5), (1.08 - k, 5.88)], s), .018, line, lift=.002)
    bk = patch(t, [(-1.12, 5.92), (1.12, 5.92), (1.12, 4.55), (-1.12, 4.55)], .08, "lapel", (0, 1, 0))
    mp = lambda x, z: bk.hit((x, 8, z), -Y)
    for k in (.08, .18):
        piping(mp, [(-1.12 + k, 5.85), (-1.12 + k, 4.55 + k), (1.12 - k, 4.55 + k), (1.12 - k, 5.85)], .018, line, lift=.002)
    y = lambda z, d: t.front(0, z)[0].y - d
    block(Vector((0, y(4.66, .13), 4.66)), X, -Y, Z, (.34, .24, .28), "tie", .9, .06, 3)
    for s in (-1, 1):
        pts = [Vector((s * a, y(z, d), z)) for a, z, d in ((.05, 4.62, .12), (.14, 4.38, .13), (.21, 4.10, .11), (.25, 3.86, .09))]
        rg = [[p + X * a * w + Y * b for a, b in ((-1, .04), (-1, -.03), (0, -.06), (1, -.03), (1, .04))] for p, w in zip(pts, (.07, .13, .17, .19))]
        soft(*cage(rg), "tie", 2, 2)


def upturned_collar():
    """Trench-coat collar standing up behind the jaw."""
    lo, hi = [], []
    for i in range(29):
        a = math.radians(52 + (360 - 104) * i / 28)
        s, c = math.sin(a), math.cos(a)
        f = max(0, c)
        lo.append((Vector((1.08 * s, .02 - .92 * c, 5.60)), Vector((s, -c, 0))))
        hi.append((Vector((1.66 * s, .06 - 1.50 * c, 6.72 - .34 * f - .10 * abs(s))), Vector((s, -c, .25)).normalized()))
    rows = []
    for (a, n), (b, m) in zip(lo, hi):
        mid = a.lerp(b, .5) - n * .02
        rows.append([a, mid, b, b + m * .05 + Z * .04, b + m * .10, mid + n * .10, a + n * .10])
    k = len(rows[0])
    vs = [v for r in rows for v in r]
    fs = [(r * k + i, r * k + (i + 1) % k, (r + 1) * k + (i + 1) % k, (r + 1) * k + i) for r in range(len(rows) - 1) for i in range(k)]
    fs += [tuple(range(k)), tuple(reversed(range((len(rows) - 1) * k, len(rows) * k)))]
    soft(vs, fs, "lapel", 1, 1, shade(8, .92, 1.08))
    pipe([r[3] for r in rows], .030, "lapel", 8)


# --------------------------------------------------------------- belt and gear
def belt(t):
    kind = get("belt")
    if not kind:
        return None
    mat = {"leather": "leather", "cloth": "lapel", "web": "webbing", "white": "webbing", "trench": "lapel"}[kind]
    z0, z1 = (3.18, 3.56) if kind in ("cloth", "trench") else (3.12, 3.62)
    rad = lambda a: Vector((math.sin(math.radians(a)), -math.cos(math.radians(a)), 0))
    loop = lambda z, k: [t.cyl(a, z)[0] + rad(a) * k for a in range(0, 360, 6)]
    tb = hard(*cage([loop(z0, .02), loop(z0, .075), loop(z0 + .04, .095), loop(z1 - .04, .095), loop(z1, .075), loop(z1, .02)],
                    False, False), mat)
    for z in (z0 + .05, z1 - .05):
        pipe(loop(z, .092), .014, mat, 6, True)
    zc = (z0 + z1) / 2
    p, q = tb.front(-.02, zc)
    r, u = frame(q)
    h = z1 - z0
    metal = "gunstock" if kind == "trench" else "gold"
    if kind == "white":
        block(p + q * .05, r, q, u, (.66, .16, h + .08), "gold", .93, .04, 3)
        c = p + q * .13
        dome(c, q, .19, .05, "gold", True, 20)
        star(c, q, .14, lift=.03, h=.04)
    else:
        w = .30 if kind != "web" else .24
        c = p + q * .06
        pipe(resample([c + r * x + u * y for x, y in ((-w, -h / 2 - .03), (w, -h / 2 - .03), (w, h / 2 + .03), (-w, h / 2 + .03))], .06, True),
             .045, metal, 8, True)
        block(p + q * .07 + r * .02, r, q, u, (w * 1.7, .05, .05), metal, .95, .015, 2)
        for x in (.62, .84, 1.02) if kind == "leather" else ():
            p2, q2 = tb.front(x, zc)
            dome(p2, q2, .030, .015, "ink", False, 8)
    for x in (-.66, .66):
        p, q = tb.front(x, zc)
        r, u = frame(q)
        block(p + q * .02, r, q, u, (.13, .10, h + .10), mat, .95, .03, 2)

    def at(deg):
        p, _ = tb.cyl(deg, 3.3)
        q = rad(deg)
        return (p, q) + frame(q)
    small = kind == "web"
    for deg in get("pouches", ()):
        p, q, r, u = at(deg)
        w = .50 if small else .42
        pm = "webbing" if small else "leather"
        block(p + q * .13 - u * .06, r, q, u, (w, .34, .74), pm, .92, .045, 3)
        c = p + q * .17 + u * .15
        block(c, r, q, u, (w + .05, .36, .40), pm, .95, .045, 3)
        dome(c + q * .175 - u * .07, q, .055, .045, "gold", seg=12)
    if get("holster"):
        p, q, r, u = at(-64)
        u2 = (u + r * .10).normalized()
        block(p + q * .20 - u * .30, r, q, u2, (.44, .28, 1.05), "leather", .86, .08, 3)
        block(p + q * .22 + u * .20, r, q, u2, (.48, .32, .42), "leather", .93, .05, 3)
        dome(p + q * .38 + u * .12, q, .05, .04, "gold", seg=10)
    return tb


def sash(t):
    """Broad red sash with gold edges, from the right shoulder to a bow on the left hip."""
    for back in (False, True):
        mp = (lambda x, z: t.hit((x, 8, z), -Y)) if back else t.front
        pts = [(-.92, 5.94), (-.62, 5.42), (-.16, 4.78), (.42, 4.10), (.96, 3.62), (1.30, 3.36)]
        path, nor = on(mp, pts, .10, .03 if back else .155)
        for i in range(3):          # even out the steps over lapels and pockets
            path = [path[0]] + [(a + b * 2 + c) / 4 for a, b, c in zip(path, path[1:], path[2:])] + [path[-1]]
            nor = [nor[0]] + [((a + b * 2 + c) / 4).normalized() for a, b, c in zip(nor, nor[1:], nor[2:])] + [nor[-1]]
        rows = []
        for i, (p, n) in enumerate(zip(path, nor)):
            tn = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            w = tn.cross(n).normalized()
            rows.append((p, n, w))
        hard(*cage([[p - w * .27 - n * .03, p - w * .27 + n * .02, p + n * .045, p + w * .27 + n * .02, p + w * .27 - n * .03] for p, n, w in rows]), "sash")
        for k in (-.235, .235):
            pipe([p + w * k + n * .035 for p, n, w in rows], .032, "gold", 6)
    p, _ = t.cyl(62, 3.34)
    q = Vector((math.sin(math.radians(62)), -math.cos(math.radians(62)), 0))
    r, u = frame(q)
    c = p + q * .16
    dome(c, q, .30, .12, "sash", True, 20)
    dome(c + q * .10, q, .15, .07, "gold", True, 16)
    for sx, ln in ((-.16, .82), (.17, .66)):
        end = c + r * sx * 1.5 - u * ln
        side_ = (end - c).normalized().cross(q).normalized()
        rows = [(c.lerp(end, i / 4) + q * (.02 + .05 * i / 4), .13 + .07 * i / 4) for i in range(5)]
        hard(*cage([[a - side_ * w - q * .03, a - side_ * w + q * .03, a + side_ * w + q * .03, a + side_ * w - q * .03] for a, w in rows]), "sash")
        a, w = rows[-1]
        block(a, side_, q, u, (w * 2.1, .11, .09), "gold", .96, .02, 2)
        for k in range(5):
            b = a + side_ * w * (k - 2) / 2.3
            pipe([b, b - u * .22], .038, "gold", 6)


def strap(t, pts, r, mat, lift, back=False):
    mp = (lambda x, z: t.hit((x, 8, z), -Y)) if back else t.front
    path, nor = on(mp, pts, .08, lift)
    return pipe(path, r, mat, 8, False, nor, .26)


def suspenders(t):
    for s in (-1, 1):
        strap(t, mir([(.78, 5.92), (.86, 5.2), (.92, 4.4), (.90, 3.6)], s), .115, "webbing", .15)
        strap(t, mir([(.78, 5.92), (.80, 5.2), (.70, 4.4), (.60, 3.6)], s), .115, "webbing", .03, True)
        p, q = t.front(s * .88, 4.86)
        r, u = frame(q)
        block(p + q * .19, r, q, u, (.28, .07, .16), "gun", .92, .02, 2)


def pack(t):
    c = Vector((0, 1.52, 4.50))
    block(c, X, Y, Z, (1.95, .85, 1.75), "webbing", .90, .13, 4)
    block(c + Vector((0, .10, .55)), X, Y, Z, (2.02, .86, .78), "webbing", .92, .11, 4)
    for s in (-1, 1):
        block(c + Vector((s * 1.05, .02, -.35)), Y, X * s, Z, (.62, .36, .85), "webbing", .9, .07, 3)
        for dz, h in ((.05, 1.5),):
            block(c + Vector((s * .48, .50, dz)), X, Y, Z, (.13, .06, h), "leather", .95, .02, 2)
        block(c + Vector((s * .48, .54, -.10)), X, Y, Z, (.20, .06, .15), "gold", .9, .02, 2)
    # bedroll across the top
    a = [Vector((x, 1.58, 5.62)) for x in (-1.32, -1.28, -.9, -.3, .3, .9, 1.28, 1.32)]
    pipe(a, lambda k: .24 if k in (0, 1) else .36, "trouser", 18)
    for s in (-1, 1):
        dome(Vector((s * 1.32, 1.58, 5.62)), X * s, .20, .02, "tunic", True, 16)
        rg = [Vector((s * .62, 1.58 + .375 * math.cos(w), 5.62 + .375 * math.sin(w))) for w in (2 * math.pi * i / 28 for i in range(28))]
        pipe(rg, .06, "leather", 8, True)


def radio():
    c = Vector((.10, 1.55, 4.45))
    block(c, X, Y, Z, (1.75, .85, 2.15), "helmet", .94, .08, 3)
    block(c + Vector((0, 0, 1.02)), X, Y, Z, (1.80, .90, .26), "helmet", .97, .05, 3)
    for z in (-.45, .25):
        block(c + Vector((0, .06, z)), X, Y, Z, (1.82, .86, .13), "leather", .97, .03, 2)
    for x in (-.45, -.10):
        dome(c + Vector((x, 0, 1.14)), Z, .12, .16, "gun", True, 14, up=Y)
    base = c + Vector((.62, 0, 1.14))
    pipe([base, base + Z * .30], .11, "gun", 12)
    pipe([base + Z * .28, base + Z * 1.2, base + Z * 5.1], lambda k: .055 - .025 * k, "gun", 10)
    dome(base + Z * 5.08, Z, .055, .10, "gun", False, 10, up=Y)
    for s in (-1, 1):
        block(c + Vector((s * .92, .05, -.30)), Y, X * s, Z, (.50, .22, .70), "webbing", .9, .05, 3)


def binoculars(t):
    y = t.front(0, 4.2)[0].y - .30
    for s in (-1, 1):
        c = Vector((s * .27, y, 0))
        prof = [(3.62, .20), (3.63, .27), (3.72, .285), (4.05, .25), (4.10, .215), (4.45, .20), (4.50, .165), (4.66, .165), (4.68, .185), (4.80, .185), (4.81, .12)]
        rg = [[c + Vector((r * math.cos(a), r * math.sin(a), z)) for a in (2 * math.pi * i / 24 for i in range(24))] for z, r in prof]
        hard(*cage(rg), "gunstock")
        pipe(rg[2], .022, "gun", 8, True)
        pipe(rg[8], .020, "gun", 8, True)
        p = [c + Vector((s * .16, .05, 4.52)), c + Vector((s * .30, .16, 4.9))]
        for x, z in ((.68, 5.25), (.78, 5.6), (.70, 5.95)):
            q, n = t.front(s * x, z)
            p.append(q + n * .19)
        pipe(spline(p, .08), .045, "leather", 8)
    for z in (4.0, 4.42):
        block(Vector((0, y, z)), X, -Y, Z, (.34, .16, .14), "gun", .95, .03, 2)
    pipe([Vector((0, y, 3.9)), Vector((0, y, 4.6))], .055, "gun", 12)


def rifle(c):
    """Rifle held upright; c is where the fist closes on the handguard."""
    x, y = c.x, c.y
    P = lambda dy, z: Vector((x, y + dy, z))
    F = -Y
    def bar(dy, z0, z1, w, dp, mat, taper=.96, bev=.03):
        block(P(dy, (z0 + z1) / 2), X, F, Z, (w, dp, z1 - z0), mat, taper, bev, 3)
    # stock, butt plate, receiver
    vs = [[P(a, .04) + X * sx for sx, a in ((-.11, .30), (.11, .30), (.11, -.34), (-.11, -.34))],
          [P(a, 1.30) + X * sx for sx, a in ((-.10, .20), (.10, .20), (.10, -.14), (-.10, -.14))],
          [P(a, 1.85) + X * sx for sx, a in ((-.10, .17), (.10, .17), (.10, -.13), (-.10, -.13))]]
    soft(*cage(vs), "gunstock", 2, 1)
    bar(-.02, .0, .07, .25, .68, "gun")
    bar(.0, 1.78, 3.18, .22, .40, "gun")
    bar(-.06, 2.05, 2.95, .25, .22, "gunstock")
    # pistol grip and magazine point forward, away from the body
    g = (F * .85 - Z * .45).normalized()
    block(P(-.36, 1.92), X, g.cross(X), g, (.18, .24, .56), "gunstock", .92, .05, 3)
    g = (F * .97 + Z * .12).normalized()
    block(P(-.52, 2.72), X, g.cross(X), g, (.17, .36, .85), "gun", .94, .03, 2)
    pipe(spline([P(-.18, 2.02), P(-.36, 2.10), P(-.36, 2.34), P(-.18, 2.42)], .05), .028, "gun", 8)
    # carry handle
    pipe(spline([P(.18, 2.15), P(.40, 2.32), P(.42, 2.75), P(.36, 3.06), P(.18, 3.12)], .06), .060, "gun", 8)
    # handguard with ribs, barrel, sight and muzzle
    rg = lambda r, z: [P(0, z) + X * r * math.cos(a) + F * r * math.sin(a) for a in (2 * math.pi * i / 16 for i in range(16))]
    prof = [(.17, 3.12), (.215, 3.16), (.215, 3.24)]
    for i in range(9):
        z = 3.32 + i * .20
        prof += [(.205, z), (.185, z + .04), (.185, z + .12), (.205, z + .16)]
    hard(*cage([rg(r, z) for r, z in prof + [(.20, 5.12), (.12, 5.18)]]), "gunstock")
    pipe([P(0, 5.1), P(0, 6.75)], .062, "gun", 12)
    pipe([P(0, 6.35), P(0, 6.72)], .095, "gun", 12)
    pipe(spline([P(0, 5.35), P(.22, 5.42), P(.30, 5.62)], .05), .040, "gun", 8)
    pipe([P(.30, 5.62), P(0, 5.90)], .034, "gun", 8)
    dome(P(0, 6.75), Z, .07, .01, "ink", False, 12, up=Y)


def flag(c):
    """Philippine flag on a brass pole."""
    base, top = Vector((c.x, c.y, .0)), Vector((c.x, c.y, 13.0))
    pipe([base.lerp(top, i / 12) for i in range(13)], .085, "gold", 14)
    dome(top, Z, .17, .08, "gold", True, 18, up=Y)
    b = [top + Vector((0, 0, .22)) + Vector((0, 0, .20 * math.cos(q))) for q in (0,)][0]
    rg = [[b + Vector((.20 * math.sin(p) * math.cos(a), .20 * math.sin(p) * math.sin(a), .20 * math.cos(p) - .16))
           for a in (2 * math.pi * i / 18 for i in range(18))] for p in (.25, .7, 1.15, 1.6, 2.05, 2.5, 2.9)]
    hard(*cage(rg), "gold")
    H, L = 2.9, 5.0
    z0 = 9.85

    def at(u, v, off=0.0):
        """u along the fly 0..1, v up the hoist 0..1; off lifts from the cloth."""
        def raw(u, v):
            amp = .30 * u ** .8
            w = math.sin(u * 7.2 + v * .9)
            return Vector((c.x + .08 + L * u * .93, c.y + .10 + 1.55 * u + amp * w, z0 + H * v + .16 * math.sin(u * 5.2 + .6) * u - .30 * u * u))
        p = raw(u, v)
        n = (raw(u + .01, v) - p).cross(raw(u, v + .01) - p).normalized()
        if n.y > 0:
            n = -n
        return p + n * off, n
    apex = H * .866 / L
    TH = .022

    def sheet(fn, nu, nv, mat, off=TH):
        for sgn in (1, -1):
            vs = [at(*fn(i / nu, j / nv), off * sgn)[0] for i in range(nu + 1) for j in range(nv + 1)]
            fs = [(i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1) for i in range(nu) for j in range(nv)]
            fs = [f for f in fs if len({tuple(round(q, 5) for q in vs[k]) for k in f}) == 4 or True]
            clean = []
            for f in fs:
                a, b_, c_ = (vs[k] for k in f[:3])
                nn = (b_ - a).cross(c_ - a)
                if nn.length < 1e-7:
                    a, b_, c_ = vs[f[0]], vs[f[2]], vs[f[3]]
                    nn = (b_ - a).cross(c_ - a)
                clean.append(f if (nn.y < 0) == (sgn > 0) else f[::-1])
            G.emit(vs, clean, mat)
    # each stripe starts on the slanted side of the white triangle
    left = lambda v: apex * (1 - abs(2 * v - 1))
    sheet(lambda a, b_: ((lambda v: (left(v) + (1 - left(v)) * a, v))(.5 + .5 * b_)), 60, 12, "flagblue")
    sheet(lambda a, b_: ((lambda v: (left(v) + (1 - left(v)) * a, v))(.5 * b_)), 60, 12, "flagred")
    sheet(lambda a, b_: (left(b_) * a, b_), 16, 32, "flagwhite")
    edge = [(0, 0), (.5, 0), (1, 0), (1, .5), (1, 1), (.5, 1), (0, 1)]
    path = [at(*e)[0] for e in [(i / 50, 0) for i in range(51)] + [(1, i / 16) for i in range(1, 17)] + [(1 - i / 50, 1) for i in range(1, 51)]]
    pipe(path, .030, "flagwhite", 6)
    # sun with eight rays, and three stars; on both faces
    for sgn in (1, -1):
        def mp(a, b_, u0=apex * .36, v0=.5):
            p, n = at(u0 + sgn * a / L, v0 + b_ / H, sgn * TH)
            return p, n * sgn
        p, n = mp(0, 0)
        dome(p, n, .24, .03, "flagsun", False, 24)
        for i in range(8):
            w = i * math.pi / 4
            for da, ln in ((-.17, .20), (0, .30), (.17, .20)):
                r = .30 + ln / 2
                leaf(mp, r * math.cos(w + da), r * math.sin(w + da), w + da * .5, ln, .075, "flagsun", False, .018, .004, 4)
        for u0, v0 in ((apex * .11, .87), (apex * .11, .13), (apex * .80, .5)):
            p, n = mp(0, 0, u0, v0)
            star(p, n, .15, "flagsun", .03)
    for v in (.06, .5, .94):
        p = at(0, v)[0]
        pipe([Vector((c.x + .11 * math.cos(a), c.y + .11 * math.sin(a), p.z)) for a in (2 * math.pi * i / 16 for i in range(16))], .025, "gold", 6, True)


# ---------------------------------------------------- what the commanders hold
def tube(c, prof, mat, n=20):
    """Turned shape about an upright line; prof is a list of (height, radius)."""
    hard(*cage([[c + Vector((r * math.cos(a), r * math.sin(a), z)) for a in (2 * math.pi * i / n for i in range(n))] for z, r in prof]), mat)


def map_colour(u, v):
    """Campaign map: sea, coast, hills, a dashed route and two marks. u and v run from 0 to 1."""
    coast = .46 + .09 * math.sin(v * 7.5) + .04 * math.sin(v * 19 + 1)
    isle = ((u - .80) / .11) ** 2 + ((v - .30) / .15) ** 2
    route = .28 + .46 * u + .12 * math.sin(u * 6.5)
    col = "8DB66A" if u < coast or isle < 1 else "7FB5DA"
    if u < coast and math.sin(u * 23 + 1) * math.sin(v * 17) > .45:
        col = "6E9A52"
    if min(abs(u - coast), abs(isle - 1) * .06) < .012:
        col = "E9DDB4"
    if abs(v - route) < .022 and .10 < u < .90 and int(u * 22) % 3:
        col = "C8322F"
    for a, k in ((.10, "1E1E22"), (.90, "C8322F")):
        if (u - a) ** 2 + ((v - (.28 + .46 * a + .12 * math.sin(a * 6.5))) * .75) ** 2 < .0016:
            col = k
    if min(u, 1 - u) < .030 or min(v, 1 - v) < .045:
        col = "EFE6C8"
    return tuple(((int(col[i:i + 2], 16) / 255) ** 2.2) for i in (0, 2, 4))


MAP_GRID = (72, 54)


def sheet(at):
    """Map paper over the surface at(u, v), printed on both sides."""
    nu, nv = MAP_GRID
    for sgn in (1, -1):
        vs, cols = [], []
        for i in range(nu + 1):
            for j in range(nv + 1):
                u, v = i / nu, j / nv
                p = at(u, v)
                n = (at(u + .01, v) - p).cross(at(u, v + .01) - p).normalized()
                vs.append(p + n * .012 * sgn)
                cols.append(map_colour(u, v))
        fs = [(i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1) for i in range(nu) for j in range(nv)]
        G.emit(vs, [f if sgn > 0 else f[::-1] for f in fs], "paper", cols)


def baton(c, s=-1, tassel=False):
    tube(c, [(-.78, .10), (-.76, .115), (1.42, .115), (1.44, .10)], "wood")
    for z0, z1 in ((-1.02, -.62), (1.24, 1.68)):
        tube(c, [(z0, .06), (z0 + .03, .15), (z0 + .10, .17), (z1 - .10, .17), (z1 - .04, .145), (z1, .10)], "gold")
        for z in (z0 + .06, z1 - .07):
            tube(c, [(z - .03, .16), (z - .02, .19), (z + .02, .19), (z + .03, .16)], "gold")
    if tassel:
        p = c + Z * -1.0
        path = spline([p, p + Vector((s * .10, -.05, -.16)), p + Vector((s * .13, -.06, -.40))], .05)
        pipe(path, .035, "gold", 6)
        tube(path[-1], [(-.02, .05), (-.05, .10), (-.12, .11)], "gold", 12)
        tube(path[-1], [(-.10, .09), (-.30, .14), (-.52, .17), (-.53, .05)], "sash", 12)


def spyglass(c, s=-1):
    """Telescope, eyepiece up."""
    tube(c, [(-1.25, .20), (-1.27, .29), (-1.18, .31), (-1.06, .31), (-1.02, .27)], "gold")
    tube(c, [(-1.262, .0), (-1.262, .23)][::-1] + [(-1.20, .23)], "lens")
    tube(c, [(-1.03, .255), (.42, .225)], "wood")
    tube(c, [(.40, .20), (.42, .255), (.54, .255), (.56, .20)], "gold")
    tube(c, [(.55, .175), (1.02, .165)], "gold")
    tube(c, [(1.00, .15), (1.02, .195), (1.10, .195), (1.12, .14), (1.42, .13), (1.44, .19), (1.54, .19), (1.55, .10)], "gold")


def glasses(c, s=-1):
    """Field glasses held by the outer barrel, eyepieces up."""
    for x in (0, -s * .56):
        b = c + X * x
        prof = [(3.62, .20), (3.63, .29), (3.74, .305), (4.05, .25), (4.10, .215), (4.45, .20), (4.50, .165), (4.66, .165), (4.68, .195), (4.82, .195), (4.83, .12)]
        tube(b, [((z - 4.25) * 1.25, r) for z, r in prof], "gunstock")
        for z, r in ((3.74, .30), (4.68, .19)):
            z = (z - 4.25) * 1.25
            tube(b, [(z - .035, r), (z - .02, r + .025), (z + .02, r + .025), (z + .035, r)], "gold")
        tube(b, [(-.795, .20), (-.795, .02), (-.78, .02)][::-1], "lens")
    for z in (-.28, .22):
        block(c + X * -s * .28 + Z * z, X, -Y, Z, (.36, .17, .15), "gun", .95, .03, 2)


def saber(c, s=1):
    """Sword in its scabbard, held by the hilt like a cane."""
    tube(c, [(-.42, .06), (-.40, .092), (.38, .105), (.42, .07)], "gunstock", 14)
    for i in range(5):
        z = -.28 + i * .14
        tube(c, [(z - .018, .09), (z, .112), (z + .018, .09)], "gold", 14)
    tube(c, [(.40, .07), (.43, .13), (.52, .15), (.62, .12), (.67, .04)], "gold", 14)
    block(c + Z * -.46, X, -Y, Z, (.22, .72, .10), "gold", .9, .03, 2)
    pipe(spline([c + Vector((0, -.32, -.46)), c + Vector((0, -.42, -.20)), c + Vector((0, -.40, .18)), c + Vector((0, -.12, .50))], .06), .045, "gold", 8)
    L = 3.35
    sec = lambda z, k: [c + Vector((x * k, y * k - .10 * ((-.5 - z) / L) ** 2, z)) for x, y in
                        ((.07, -.15), (.095, 0), (.07, .15), (-.07, .15), (-.095, 0), (-.07, -.15))]
    soft(*cage([sec(-.50 - L * i / 8, 1 - .30 * i / 8) for i in range(9)]), "gunstock", 1, 0)
    for z0, h in ((-.50, .20), (-1.35, .12), (-.50 - L + .02, .36)):
        k = 1.20 - .30 * (-.5 - z0) / L * (0 if h > .3 else 1) - (.26 if h > .3 else 0)
        hard(*cage([sec(z0, k * .92), sec(z0 - .02, k), sec(z0 - h if h < .3 else z0 + h, k), sec((z0 - h if h < .3 else z0 + h) - .02, k * .92)]), "gold")


def mapflag(c, s=-1):
    """A campaign map flown from a pole."""
    tube(c, [(-2.0, .05), (-1.98, .09), (4.72, .09), (4.74, .05)], "wood", 12)
    tube(c, [(-2.12, .04), (-2.08, .13), (-1.86, .13), (-1.84, .09)], "gold", 12)
    tube(c, [(4.66, .09), (4.68, .13), (4.74, .13), (4.78, .09), (4.84, .16), (4.96, .20), (5.08, .16), (5.16, .05)], "gold", 16)
    W, H = 2.30, 1.72

    def at(u, v):
        return c + Vector((s * (.10 + W * u), .10 * math.sin(u * 6.0) * u, 2.78 + H * v + .05 * math.sin(u * 5) * u))
    sheet((lambda u, v: at(1 - u, v)) if s < 0 else at)
    for v in (.06, .5, .94):
        p = at(0, v)
        tube(Vector((c.x, c.y, p.z)), [(-.04, .10), (-.03, .125), (.03, .125), (.04, .10)], "gold", 12)


def scroll(c, s=1):
    """Open map between two rollers."""
    W, H = 1.95, 1.50
    for x in (0, s * W):
        b = c + Vector((x, -.05 * abs(x), 0))
        tube(b, [(-.52, .04), (-.50, .085), (H + .30, .085), (H + .32, .04)], "wood", 12)
        for z in (-.56, H + .36):
            tube(b, [(z - .08, .03), (z - .05, .11), (z + .05, .11), (z + .08, .03)], "gold", 12)

    def at(u, v):
        return c + Vector((s * W * u, -.05 * W * u - .10 * math.sin(math.pi * u) - .085 * (1 - 2 * u) ** 6, -.30 + (H + .40) * v))
    sheet(at if s > 0 else lambda u, v: at(1 - u, v))


HOLD = {"baton": (baton, .115), "tasselled": (lambda c, s: baton(c, s, True), .115), "spyglass": (spyglass, .235), "binoculars": (glasses, .21),
        "saber": (saber, .10), "mapflag": (mapflag, .09), "map": (scroll, .085),
        "rifle": (lambda c, s: rifle(c), .21), "flag": (lambda c, s: flag(c), .09)}


def hold(kind, c, s):
    HOLD[kind][0](c, s)


# ---------------------------------------------------------------------- arms
def transported(path, radii, n):
    """Rings along a bent path, without twist."""
    t = (path[1] - path[0]).normalized()
    u = (Y - t * Y.dot(t)).normalized()
    out = []
    for k, p in enumerate(path):
        t2 = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
        u = (t.rotation_difference(t2) @ u)
        u = (u - t2 * u.dot(t2)).normalized()
        t = t2
        s = t.cross(u)
        out.append([p + s * math.cos(a) * radii[k] + u * math.sin(a) * radii[k] for a in (2 * math.pi * (i + .5) / n for i in range(n))])
    return out


def fist(s, wrist, d, c, r0, mat):
    """Hand closed round an upright bar of radius r0 at c."""
    f = Vector((d.x, d.y, 0)).normalized()
    o = Vector((s, 0, 0))
    o = (o - f * o.dot(f)).normalized()
    P = lambda a, r, z: c + f * math.cos(a) * r + o * math.sin(a) * r + Z * z
    tint = None if mat == "glove" else shade(9, .93, 1.05)
    # palm: from the wrist to the outer side of the bar
    q = lambda ctr, w, h: [ctr + o * x * w + Z * z * h for x, z in
                           ((-.6, -1), (.6, -1), (1, -.6), (1, .6), (.6, 1), (-.6, 1), (-1, .6), (-1, -.6))]
    pc = c + o * (r0 + .10)
    soft(*cage([q(wrist - d * .10, .37, .38), q(wrist + d * .14, .36, .40), q(pc - f * .22, .27, .52), q(pc + f * .10, .20, .52),
                q(pc + f * .24, .10, .44)]), mat, 2, 3, tint)
    if mat == "glove":
        pipe([wrist + d * .04 + o * math.cos(a) * .40 + Z * math.sin(a) * .42 for a in (2 * math.pi * i / 24 for i in range(24))], .035, mat, 8, True)
    R = r0 + .115
    for i in range(4):
        z = .39 - i * .255
        pts = [P(math.radians(a), R + (.05 if a > 60 else 0), z - .03 * k) for k, a in enumerate((85, 48, 10, -35, -80, -120))]
        soft(*cage(transported(pts, [.135, .148, .145, .138, .125, .080], 8)), mat, 2, 2, tint)
    pts = [P(math.radians(a), R + .04, z) for a, z in ((-175, .30), (-140, .44), (-95, .52), (-50, .56), (-20, .56))]
    soft(*cage(transported(pts, [.17, .165, .15, .135, .08], 8)), mat, 2, 2, tint)


def arm(s):
    V3 = lambda x, y, z: Vector((x * s, y, z))
    grip = s in HELD
    if grip:
        path = [V3(.86, .02, 5.34), V3(1.30, .02, 5.30), V3(1.64, .0, 4.96), V3(1.84, -.06, 4.56), V3(1.96, -.30, 4.24),
                V3(2.02, -.66, 4.10), V3(2.05, -1.04, 4.06)]
        rad = [.40, .57, .62, .60, .57, .55, .56]
        cv, cf = cage(transported(path, rad, 9), jitter=.045, seed=11 + s, tri=True)
    else:
        path = [V3(.86, .02, 5.34), V3(1.30, .02, 5.30), V3(1.62, .0, 4.98), V3(1.80, -.01, 4.62), V3(1.95, -.05, 4.24),
                V3(2.08, -.10, 3.84), V3(2.18, -.16, 3.42)]
        wrist = path[-1]
        if not get("gloves"):   # bare hands: the sleeve reaches down to the hand
            path[-1] = V3(2.235, -.195, 3.20)
        rad = [.40, .57, .62, .62, .60, .60, .64 if COAT != "shirt" else .58]
        cv, cf = cage(rings_along(path, rad, 9), jitter=.055, seed=11 + s, tri=True)
    sl = soft(cv, cf, "tunic", 3, 3, shade(3 + s, .93, 1.06), folds=G.wrap_folds(path, rad, G.SLEEVE, s))
    end, d = path[-1], (path[-1] - path[-2]).normalized()
    ref = X if grip else Y
    sv = d.cross(ref).normalized()
    uv = sv.cross(d)

    def m(a, k):
        r = sv * math.cos(a) + uv * math.sin(a)
        return sl.hit(end - d * k + r * 3, -r)
    full = [2 * math.pi * i / 40 for i in range(40)]
    hoop = lambda k, r, mat: pipe([m(a, k)[0] + m(a, k)[1] * .006 for a in full], r, mat, 8, True)
    hoop(.04, .024, "lapel")
    n = get("cuffs")
    if n:
        for k in (.44, .31, .57)[:n]:
            hoop(k, .038, get("cuffmat", "gold"))
    elif COAT == "jumper":
        for k in (.14, .26):
            hoop(k, .020, "white" if RANK == "sergeant" else "lapel")
    elif COAT == "trench":
        path_, nor = [m(a, .42)[0] for a in full], [m(a, .42)[1] for a in full]
        pipe(path_, .11, "lapel", 8, True, nor, .3)
        a0 = 0 if s < 0 else math.pi
        p, q = m(a0, .42)
        block(p + q * .05, d, q, d.cross(q), (.26, .08, .22), "gunstock", .9, .03, 2)
    else:
        hoop(.36, .018, "lapel")
    cuffr = [r * rad[-1] / .64 for r in (.56, .56, .53, .45)]
    ends = [end - d * .06, end + d * .07, end + d * .11, end + d * .10]
    cr = transported(ends, cuffr, 24) if grip else rings_along(ends, cuffr, 24)
    # field shirts end at the wrist; coats show a shirt cuff
    hard(*cage(cr, False, False), "tunic" if COAT in ("shirt", "jumper") else "shirt")

    badge(sl, s, path)
    if get("board"):
        shoulder_board(s)
    elif COAT == "trench":
        shoulder_board(s, "strap")
    mat = "glove" if get("gloves") else "skin"
    if grip:
        c = end + d * .74
        c.x = end.x + s * -.04
        fist(s, end + d * .06, d, c, HOLD[HELD[s]][1], mat)
        hold(HELD[s], c, s)
    else:
        d2 = (wrist - path[-2]).normalized()
        G.hand(s, wrist + d2 * .05, d2, mat)
    return sl


def badge(sl, s, path):
    kind = get("patch")
    if not kind:
        return
    side = Vector((s * .82, -.57, 0))
    cu = across(side)
    cy, cz = path[2].lerp(path[3], .3).dot(cu), 4.86
    sm = lambda a, b: sl.hit(cu * a + Z * b + side * 6, -side)
    if EMBLEM and kind in ("stars", "shield", "round"):
        kind = "shield" if BRANCH == "marines" else "round"
    if kind in ("stars", "shield"):
        sh = [(cy + a, cz + b) for a, b in ((0, -.36), (.15, -.28), (.25, -.12), (.26, .23), (0, .32), (-.26, .23), (-.25, -.12), (-.15, -.28))]
    else:
        sh = [(cy + .27 * math.cos(w), cz + .27 * math.sin(w)) for w in (2 * math.pi * (i + .5) / 12 for i in range(12))]
    if kind == "chevrons":
        for k in range(3):
            z = cz + .10 - .13 * k
            piping(sm, [(cy - .27, z - .20), (cy, z), (cy + .27, z - .20)], .042, "gold", .04, .008)
        piping(sm, [(cy - .27, cz - .44), (cy - .15, cz - .54), (cy, cz - .57), (cy + .15, cz - .54), (cy + .27, cz - .44)], .042, "gold", .04, .008)
        return
    if kind == "dress":
        for k in range(2):
            z = cz + .06 - .17 * k
            piping(sm, [(cy - .27, z - .20), (cy, z), (cy + .27, z - .20)], .070, "stripe", .04, .006)
            piping(sm, [(cy - .27, z - .20), (cy, z), (cy + .27, z - .20)], .032, "gold", .04, .055)
        return
    mat = {"stars": "band", "shield": "stripe", "round": "blue"}[kind]
    if EMBLEM:
        mat = "stripe" if BRANCH == "marines" else "band"
    pt = patch(sl, sh, .04, mat, side)
    pm = lambda a, b: pt.hit(cu * a + Z * b + side * 6, -side)
    piping(sm, sh, .026, "gold", step=.04, lift=.035, closed=True)
    if EMBLEM:
        em = lambda a, b: pm(cy + a, cz + b)
        globe(em, 0, -.02, .36) if BRANCH == "marines" else EMBLEM(em, 0, 0, .40 if BRANCH == "navy" else .27)
    elif kind == "stars":
        n = get("stars", 1)
        for i in range(n):
            a = math.pi / 2 + i * 2 * math.pi / n
            rr = 0 if n == 1 else .11
            p, q = pm(cy + rr * math.cos(a), cz + rr * math.sin(a))
            star(p, q, .15 if n == 1 else .085, lift=.006, h=.04)
    else:
        if kind == "shield":
            patch(sl, [(cy - .24, cz + .05), (cy + .24, cz + .05), (cy + .24, cz + .20), (cy, cz + .28), (cy - .24, cz + .20)], .052, "blue", side, seat=.02)
        p, q = pm(cy, cz - (.08 if kind == "shield" else 0))
        star(p, q, .14, "white" if kind == "round" else "gold", h=.05, lift=.006)


def fringed(s):
    """Dress epaulette: gold strap and pad with a heavy fringe."""
    a, b = Vector((s * .80, -.10, 6.02)), Vector((s * 1.72, -.12, 5.80))
    ax = (b - a).normalized()
    ay = Vector((0, math.cos(.20), math.sin(.20)))
    ay = (ay - ax * ay.dot(ax)).normalized()
    up = ax.cross(ay)
    up = up if up.z > 0 else -up
    c, ln = (a + b) / 2, (b - a).length
    out = [(-ln / 2 - .02, .0), (-ln / 2 + .05, -.18), (-ln / 2 + .2, -.27), (ln / 2, -.27), (ln / 2, .27), (-ln / 2 + .2, .27), (-ln / 2 + .05, .18)]
    ring = lambda k, z: [c + ax * x * k + ay * y * k + up * z for x, y in out]
    hard(*cage([ring(.97, -.08), ring(1, -.05), ring(1, .03), ring(.96, .07)]), get("boardmat") or "gold")
    pipe(resample(ring(.95, .07), .08, True), .032, "gold", 8, True)
    m = b + up * .03                       # oval pad over the end of the shoulder
    disc = lambda k, z, n=28: [m + ax * math.cos(w) * .50 * k + ay * math.sin(w) * .56 * k + up * z for w in (2 * math.pi * i / n for i in range(n))]
    hard(*cage([disc(.92, -.10), disc(1, -.05), disc(1, .06), disc(.92, .11), disc(.80, .12)]), "gold")
    pipe(disc(.86, .12), .050, "golddk", 8, True)
    pipe(disc(.70, .125), .030, "gold", 8, True)
    skirt, cords = [[], [], []], []
    N = 30
    for i in range(N + 1):
        w = -1.95 + 3.9 * i / N
        o = (ax * math.cos(w) * .50 + ay * math.sin(w) * .56)
        o2 = Vector((o.x, o.y, 0)).normalized()
        p0 = m + o * .97 - up * .04
        p1 = p0 + o2 * .13 - Z * .20
        p2 = p0 + o2 * .20 - Z * .50
        for q, p in zip(skirt, (p0, p1, p2)):
            q.append(p)
        cords.append((p0 + o2 * .03, p1 + o2 * .03, p2 + o2 * .03))
    inner = lambda p: p - Vector((p.x - m.x, p.y - m.y, 0)).normalized() * .30
    hard(*cage([[a_, b_, c_, inner(c_), inner(a_)] for a_, b_, c_ in zip(*skirt)]), "golddk")
    for q in cords:
        pipe(list(q), .044, "gold", 6)
    if EMBLEM:
        EMBLEM(flat_map(m + up * .12, up, ax), 0, 0, .30 if BRANCH == "airforce" else .40, "golddk")
    else:
        star(m, up, .26, lift=.13, h=.07, up=ax)
    dome(a + ax * .12 + up * .07, up, .080, .06, "gold", seg=12, up=ax)


def shoulder_board(s, kind=None):
    kind = kind or C["board"]
    if kind == "fringe":
        return fringed(s)
    a, b = Vector((s * .80, -.10, 6.02)), Vector((s * 1.90, -.12, 5.66))
    ax = (b - a).normalized()
    ay = Vector((0, math.cos(.42), math.sin(.42)))
    ay = (ay - ax * ay.dot(ax)).normalized()
    up = ax.cross(ay)
    up = up if up.z > 0 else -up
    c, ln = (a + b) / 2, (b - a).length
    w = 1.0 if kind == "gold" else .80
    out = [(-ln / 2 - .02, .0), (-ln / 2 + .03, -.14), (-ln / 2 + .18, -.30), (ln / 2 - .05, -.355), (ln / 2, -.31),
           (ln / 2, .31), (ln / 2 - .05, .355), (-ln / 2 + .18, .30), (-ln / 2 + .03, .14)]
    ring = lambda k, z: [c + ax * x * k + ay * y * k * w + up * z for x, y in out]
    hard(*cage([ring(.97, -.10), ring(1, -.07), ring(1, .0), ring(.97, .03)]), get("boardmat") or ("tunic" if kind == "gold" else "lapel"))
    gold = kind in ("gold", "plain")
    pipe(resample(ring(.965, .035), .08, True), .028 if gold else .018, "gold" if gold or get("boardmat") else TRIM, 8, True)
    mp = flat_map(c + up * .035, up, ax)
    if kind == "gold":
        n = C["stars"]
        xs = {1: [.08], 2: [-.08, .26], 3: [-.18, .08, .34], 4: [-.24, -.02, .20, .42]}[n]
        for x in xs:
            star(c + ax * x, up, {1: .20, 2: .165, 3: .145, 4: .118}[n], lift=.03, h=.05, up=ax)
    elif kind == "eagle":
        eagle(mp, 0, .10, .50, "silver")
    else:
        insignia(mp, kind, 1.25, 0, .16, up=ax)
    dome(c - ax * .43 + up * .03, up, .070, .06, "gunstock" if COAT == "trench" else "gold", seg=12, up=ax)


def dress_cord(sf):
    path = []
    for x, z, lift in [(1.34, 5.62, .10), (1.47, 5.15, .13), (1.40, 4.60, .14), (1.16, 4.12, .14), (.82, 4.02, .14), (.46, 4.32, .15), (.20, 4.86, .16)]:
        p, _ = sf.front(x, z)
        path.append(p + Vector((0, -lift, 0)))
    path = spline(path, .022)
    plait(path, [Vector((.25, -1, .15)).normalized()] * len(path), .105, .065, .27, .042)
    dome(path[-1] + Vector((0, -.02, 0)), -Y, .10, .10, "gold")


# ---------------------------------------------------------------------- legs
def leg(s):
    x = .78 * s
    E = lambda z, rx, ry, cx=0, cy=0, n=10: ellipse(x + cx * s, cy, z, rx, ry, n, 2.6)
    if get("bloused"):
        rows = [E(2.75, .74, .95, -.02), E(2.35, .75, .92, -.01), E(1.95, .73, .84, .0), E(1.60, .69, .77, .02, -.02),
                E(1.28, .72, .76, .04, .0), E(1.05, .73, .75, .05, .0), E(.88, .62, .64, .05, .02), E(.80, .50, .52, .05, .02)]
    else:
        rows = [E(2.75, .74, .95, -.02), E(2.25, .72, .88, -.01), E(1.70, .67, .78, .01), E(1.20, .64, .72, .03, -.02),
                E(.78, .63, .71, .05, -.03), E(.50, .64, .74, .05, -.06), E(.47, .60, .69, .05, -.06), E(.56, .48, .52, .05, -.02)]
    t = soft(*cage(rows, jitter=.045 if get("bloused") else .025, seed=31 + s, tri=True), "trouser", 3, 3, shade(7 + s, .92, 1.08),
             folds=G.leg_folds(x, s, G.BLOUSED if get("bloused") else G.STRAIGHT))
    side = lambda a, b: t.hit((s * 5, a, b), (-s, 0, 0))
    top = LOW - .05
    if get("stripe"):
        path, nor = on(side, [(-.05, top), (-.05, .52)], .07, .004)
        pipe(path, .085, "gold" if C["stripe"] == "gold" else "white" if C["stripe"] == "white" else "stripe", 8, False, nor, .22)
    else:
        piping(side, [(-.05, top), (-.05, 1.0 if get("bloused") else .52)], .014, "trouser", .07, .002)
    if not get("bloused"):   # pressed crease
        piping(lambda a, z: t.front(x + a, z), [(.02 * s, min(top, 2.2)), (.05 * s, .55)], .014, "trouser", .07, .002)
    if get("cargo"):
        p, _ = side(-.02, 1.72)
        n = X * s
        block(p + n * .02, Y, n, Z, (.72, .20, .78), "trouser", .94, .05, 3)
        block(p + n * .06 + Z * .30, Y, n, Z, (.78, .20, .26), "trouser", .95, .04, 3)
        dome(p + n * .16 + Z * .24, n, .045, .03, "leather", seg=10)
    G.boot(s, x)


# --------------------------------------------------------------------- build
def dress():
    if get("original"):
        return uniform_()
    GROUP[0] = "head"
    mark = len(V)
    {"peaked": peaked_cap, "garrison": garrison_cap, "helmet": helmet, "fedora": fedora,
     "sailor": sailor_hat, "beret": beret}[C["cap"]]()
    for v in V[mark:]:
        v.z = (v.z - 8.0) * 1.03 + 8.30
    if get("chinstrap"):
        chin_strap()
    if get("radio"):
        headset()
    GROUP[0] = "body"
    t = torso()
    belt(t)
    arms = [arm(s) for s in (-1, 1)]
    if get("cord"):
        dress_cord(merge(t, *arms))
    if get("aiguillette"):
        G.aiguillette(merge(t, *arms))
    if get("sash"):
        sash(t)
    if get("cross"):
        strap(t, [(-.98, 5.80), (-.50, 5.0), (.10, 4.35), (.85, 3.60)], .125, "leather", .17)
        strap(t, [(-.98, 5.80), (-.30, 4.8), (.45, 3.60)], .125, "leather", .03, True)
        p, q = t.front(-.12, 4.56)
        block(p + q * .22, (X * .62 - Z * .78).normalized(), q, (X * .78 + Z * .62).normalized(), (.24, .07, .32), "gold", .92, .02, 2)
    if get("pack") or get("radio"):
        suspenders(t)
        pack(t) if get("pack") else radio()
    if get("binoculars"):
        binoculars(t)
    for s in (-1, 1):
        leg(s)
    if COAT != "trench":
        soft(*cage([blocky(0, 0, 2.05, .85, .75), blocky(0, 0, 2.35, 1.25, .95), blocky(0, 0, 2.75, 1.45, 1.02)]), "trouser", 2, 3)


def head():
    t = head_()
    if get("beard"):
        beard(t)
    if get("scar"):
        scar(t)
    if get("mustache"):
        mustache(t, C["mustache"])
    if get("glasses"):
        sunglasses(t)


head_, uniform_, G.head, G.uniform = G.head, G.uniform, head, dress


def main():
    os.makedirs(G.OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if MODE == "final":
        G.BEVEL_SAMPLES, G.AO_SAMPLES, G.TEX = 4, 8, 2048
        G.BAKE_SAMPLES = dict(basecolor=3, orm=2, normal=3)
    ob = G.build()
    slots = G.materials(ob)
    if MODE == "final":
        G.bake(ob, slots)
    parts = G.split(ob)
    if MODE == "final":
        for o in parts:
            o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(G.OUT, G.NAME + ".glb"), use_selection=True, export_format="GLB",
                                  export_image_format="JPEG", export_image_quality=90)
        bpy.data.libraries.write(os.path.join(G.OUT, "piece.blend"), set(parts), compress=True)
        print("GLB", flush=True)
    cam = G.studio(parts)
    bpy.context.scene.cycles.adaptive_threshold = .05
    tall = get("flagpole") or get("radio")
    G.aim(cam, *((24, (.10, 0, 1.12), 3.25, 1.0, 43) if get("flagpole") else (24, (.02, 0, .94), 2.85, .95, 43)))
    if MODE in ("thumb", "icon"):
        for name in ("Backdrop", "Floor"):
            bpy.data.objects[name].hide_render = True
        bpy.context.scene.render.film_transparent = True
        if MODE == "icon":      # whole-figure cut-out for the How to play list, see icons.py
            G.shoot(parts, "icon.png", (336, 520), 24, 0, 13)
            return
        # cut-out for the commander picker, see thumbs.py
        G.aim(cam, 20, (.0, 0, 1.24), 3.1, 1.25, 62)
        G.shoot(parts, "thumb.png", (512, 544), 24, 0, 13)
        return
    if MODE == "look":
        G.shoot(parts, "look.png", (420, 650), 10, 0, 13)
        G.aim(cam, 0, (0, 0, .9), 4.6, 1.0, 74)
        G.shoot(parts, "look_back.png", (180, 280), 6, 180)
        return
    G.shoot(parts, "main.png", (800, 1238), 24, 0, 13)
    G.aim(cam, 0, (0, 0, 1.12 if tall else .92), 5.6 if tall else 4.6, 1.0, 74)
    G.shoot(parts, "back.png", (400, 576), 12, 180)


if __name__ == "__main__":
    main()
