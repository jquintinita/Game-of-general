"""Battle music: an original tribal drum groove, synthesised from scratch (no samples).

Deep war drums, hand toms, frame-drum slaps, bamboo sticks, shakers and Philippine agung
gongs over a low drone, 110 BPM, 32 bars, rendered as a seamless loop.

    python assets/audio/gen_music.py client/public/audio/music.mp3
"""
import subprocess
import sys
import tempfile
import wave

import numpy as np

SR = 44100
BPM = 110
BEAT = 60 / BPM
STEP = BEAT / 4  # sixteenth note
BARS = 32
LEN = int(round(BARS * 16 * STEP * SR))
rng = np.random.default_rng(7)

L = np.zeros(LEN + SR * 6)
R = np.zeros_like(L)


def add(sig, t, gain=1.0, pan=0.0):
    i = int(round(t * SR))
    n = len(sig)
    lg, rg = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    L[i:i + n] += sig * gain * lg * 1.41
    R[i:i + n] += sig * gain * rg * 1.41


def env(n, decay):
    t = np.arange(n) / SR
    a = np.minimum(1, t / 0.002)
    return a * np.exp(-t / decay)


def noise(n):
    return rng.standard_normal(n)


def onepole_lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def bandpass(x, fc, q):
    # biquad band-pass
    w = 2 * np.pi * fc / SR
    alpha = np.sin(w) / (2 * q)
    b0, b2 = alpha, -alpha
    a0, a1, a2 = 1 + alpha, -2 * np.cos(w), 1 - alpha
    y = np.zeros_like(x)
    x1 = x2 = y1 = y2 = 0.0
    for i, v in enumerate(x):
        o = (b0 * v + b2 * x2 - a1 * y1 - a2 * y2) / a0
        x2, x1, y2, y1 = x1, v, y1, o
        y[i] = o
    return y


def drum(f0, f1, decay, dur, click=0.3, body_noise=0.1):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.045)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) + 0.4 * np.sin(2 * ph + 0.3) + 0.12 * np.sin(3 * ph)
    s *= env(n, decay)
    s += click * noise(n) * env(n, 0.006)
    s += body_noise * onepole_lp(noise(n), 900) * env(n, decay * 0.4)
    return s


# A few takes of each so repeats differ a little.
WAR = [drum(95 + 6 * k, 44 + 2 * k, 0.55, 1.6, 0.25, 0.25) for k in range(3)]
TOM_LO = [drum(175 + 5 * k, 112, 0.28, 0.8, 0.3, 0.15) for k in range(3)]
TOM_HI = [drum(240 + 6 * k, 165, 0.22, 0.6, 0.35, 0.12) for k in range(3)]


def slap():
    n = int(0.25 * SR)
    return bandpass(noise(n), 1100, 1.2) * env(n, 0.05) * 1.6 + drum(330, 260, 0.06, 0.25, 0.0, 0.0) * 0.5


SLAPS = [slap() for _ in range(4)]


def stick():
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 1850 * t) + 0.6 * np.sin(2 * np.pi * 2730 * t)) * env(n, 0.018) + 0.3 * noise(n) * env(n, 0.004)


STICKS = [stick() for _ in range(3)]


def shaker(len_s=0.09):
    n = int(len_s * SR)
    t = np.arange(n) / SR
    e = np.minimum(1, t / 0.015) * np.exp(-t / 0.03)
    hp = noise(n) - onepole_lp(noise(n), 3000)
    return bandpass(noise(n), 6500, 0.8) * e * 1.4 + 0.2 * hp * e


SHAKERS = [shaker() for _ in range(4)]


def gong(f, dur=4.0):
    # Agung: a deep bossed gong, slightly beating inharmonic partials and a soft mallet attack.
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for ratio, amp, dec in ((1.0, 1.0, 2.4), (1.003, 0.6, 2.2), (2.02, 0.35, 1.2), (2.98, 0.18, 0.8), (4.1, 0.08, 0.5)):
        s += amp * np.sin(2 * np.pi * f * ratio * t + rng.uniform(0, 6)) * np.exp(-t / dec)
    s *= np.minimum(1, t / 0.012)
    s += 0.15 * onepole_lp(noise(n), 400) * env(n, 0.05)
    return s


GONG_LO, GONG_HI = gong(73.4), gong(110.0, 3.0)

# ------------------------------------------------------------------ arrangement
# Sections over 32 bars: intro (1-4), groove A (5-12), groove B with gongs (13-20),
# break (21-24), full (25-31), turnaround fill (32).
def section(bar):
    if bar < 4:
        return "intro"
    if bar < 12:
        return "a"
    if bar < 20:
        return "b"
    if bar < 24:
        return "break"
    if bar < 31:
        return "full"
    return "fill"


WAR_A = [0, 6, 8]            # sixteenth steps in a bar
WAR_FULL = [0, 3, 6, 8, 11]
TOM_PAT = {4: "lo", 7: "hi", 10: "lo", 12: "hi", 14: "hi"}
SLAP_PAT = [4, 12]

for bar in range(BARS):
    sec = section(bar)
    t0 = bar * 16 * STEP
    sw = lambda s: t0 + s * STEP + (0.012 if s % 2 else 0) + rng.normal(0, 0.003)

    # shakers: sixteenths with accents on the off-beats
    if sec != "intro" or bar >= 2:
        for s in range(16):
            acc = 1.0 if s % 4 == 2 else 0.55 if s % 2 else 0.35
            add(SHAKERS[rng.integers(4)], sw(s), 0.09 * acc, 0.35)
    # war drum
    if sec == "intro":
        for s in (0, 8):
            add(WAR[rng.integers(3)], sw(s), 0.55, -0.05)
    elif sec in ("a", "b"):
        for s in WAR_A:
            add(WAR[rng.integers(3)], sw(s), 0.6 if s == 0 else 0.45, -0.05)
    elif sec == "break":
        if bar % 2 == 0:
            add(WAR[0], sw(0), 0.7, 0)
    else:
        for s in WAR_FULL:
            add(WAR[rng.integers(3)], sw(s), 0.62 if s in (0, 8) else 0.42, -0.05)
    # hand toms and slaps
    if sec in ("a", "b", "full"):
        for s, which in TOM_PAT.items():
            if sec == "a" and s == 14:
                continue
            bank = TOM_LO if which == "lo" else TOM_HI
            add(bank[rng.integers(3)], sw(s), 0.45, -0.4 if which == "lo" else 0.4)
        for s in SLAP_PAT:
            add(SLAPS[rng.integers(4)], sw(s), 0.3, 0.15)
    # bamboo sticks: a clave-like 3-2 figure
    if sec in ("b", "full", "break"):
        for s in (0, 3, 6, 10, 12):
            add(STICKS[rng.integers(3)], sw(s), 0.12, -0.55)
    # agung gongs on the downbeats
    if sec in ("b", "full") and bar % 2 == 0:
        add(GONG_LO, sw(0), 0.32, 0.0)
    if sec in ("b", "full") and bar % 2 == 1:
        add(GONG_HI, sw(8), 0.18, 0.2)
    if sec == "break":
        add(GONG_LO if bar % 2 == 0 else GONG_HI, sw(0), 0.3, 0.0)
        for s in (8, 11, 14):
            add(TOM_LO[rng.integers(3)], sw(s), 0.24 + 0.04 * (bar - 20), -0.3)
    # fills: rolling toms into the loop point
    if sec == "fill":
        for s in range(16):
            bank = TOM_HI if s % 2 else TOM_LO
            add(bank[rng.integers(3)], sw(s), 0.18 + 0.02 * s, -0.4 if s % 2 == 0 else 0.4)
        add(WAR[2], sw(0), 0.6, 0)
        add(WAR[1], sw(8), 0.55, 0)

# drone: a low D with its fifth, slowly breathing, under everything
n = LEN
t = np.arange(n) / SR
lfo = 0.6 + 0.4 * np.sin(2 * np.pi * t / (BARS * 16 * STEP) * 4)
drone = (np.sin(2 * np.pi * 73.4 * t) + 0.5 * np.sin(2 * np.pi * 110.0 * t) + 0.25 * np.sin(2 * np.pi * 146.8 * t))
drone = onepole_lp(drone, 300) * lfo * 0.05
L[:n] += drone
R[:n] += drone

# wrap the tails past the loop end back to the start so it loops seamlessly
L[:len(L) - LEN] += L[LEN:]
R[:len(R) - LEN] += R[LEN:]
L, R = L[:LEN], R[:LEN]

mix = np.stack([L, R], 1)
mix = np.tanh(mix * 1.1)  # gentle glue
mix /= np.max(np.abs(mix)) / 0.89
pcm = (mix * 32767).astype(np.int16)

out = sys.argv[1] if len(sys.argv) > 1 else "music.mp3"
with tempfile.NamedTemporaryFile(suffix=".wav") as f:
    with wave.open(f.name, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f.name, "-b:a", "112k", out], check=True)
print("wrote", out, f"{LEN / SR:.1f}s")
