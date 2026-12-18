"""Procedural background loop for the Mayon board: a warm late afternoon in the Albay countryside.

Layers: a soft breeze, the burble of the streams, cicadas swelling and fading, tropical birdsong,
a distant carabao bell, and a slow plucked melody (pentatonic, guitar-like Karplus-Strong) with a
low drone. Everything is synthesised here from noise and simple oscillators, so the result is
original and free to use (CC0).

Usage: python make_mayon_ambience.py <out.wav>   (then encode, e.g. ffmpeg -i out.wav -b:a 96k mayon.mp3)
The loop is seamless: the tail is cross-faded into the head.
"""
import sys
import numpy as np

SR = 44100
LOOP = 64.0          # seconds in the loop
FADE = 4.0           # cross-fade length
N = int(SR * (LOOP + FADE))
rng = np.random.default_rng(7)
t = np.arange(N) / SR


def bandpass(x, lo, hi):
    """Brick-wall-ish FFT band-pass with soft edges."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    w = 1 / (1 + ((f / max(hi, 1)) ** 4)) * (1 - 1 / (1 + (f / max(lo, 1)) ** 4) if lo > 0 else 1)
    return np.fft.irfft(X * w, len(x))


def norm(x, peak=1.0):
    return x / (np.max(np.abs(x)) + 1e-9) * peak


def smooth_noise(rate, n=N):
    """Slow random curve between 0 and 1, `rate` control points per second."""
    k = int(LOOP * rate) + 4
    pts = rng.random(k)
    xs = np.linspace(0, n, k)
    return np.interp(np.arange(n), xs, pts)


def env(n, a, d):
    e = np.ones(n)
    na, nd = int(a * SR), int(d * SR)
    e[:na] = np.linspace(0, 1, na) if na else 1
    e[-nd:] *= np.exp(-np.linspace(0, 6, nd)) if nd else 1
    return e


L = np.zeros(N)
R = np.zeros(N)


def add(x, start, pan=0.0, gain=1.0):
    s = int(start * SR) % N
    n = min(len(x), N - s)
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    L[s:s + n] += x[:n] * gain * l
    R[s:s + n] += x[:n] * gain * r
    if n < len(x):  # wrap around so the loop stays full
        add(x[n:], 0, pan, gain)


# ---- breeze: pink-ish noise, slowly swelling
wind = bandpass(rng.standard_normal(N), 80, 900)
wind = norm(wind) * (0.35 + 0.65 * smooth_noise(0.15))
add(wind, 0, -0.2, 0.05)
add(norm(bandpass(rng.standard_normal(N), 120, 1400)) * (0.3 + 0.7 * smooth_noise(0.12)), 0, 0.3, 0.035)

# ---- stream: band-passed noise with fast random burbles
burble = bandpass(rng.standard_normal(N), 600, 4200)
mod = np.clip(bandpass(rng.standard_normal(N), 2, 18) * 8 + 0.6, 0.15, 1.5)
add(norm(burble * mod), 0, 0.55, 0.04)

# ---- cicadas: buzzing high band, swelling in long waves
buzz = bandpass(rng.standard_normal(N), 4200, 6800) * (0.5 + 0.5 * np.sin(2 * np.pi * 62 * t)) ** 3
swell = np.clip(np.sin(2 * np.pi * t / 21.0 + 1.0) * 1.3 - 0.2, 0, 1) ** 2
add(norm(buzz) * swell, 0, -0.5, 0.035)

# ---- birds: chirps (FM sweeps) in little phrases, a few species
def chirp(f0, f1, dur, vib=0.0):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    f = np.linspace(f0, f1, n) * (1 + vib * np.sin(2 * np.pi * 28 * tt))
    ph = 2 * np.pi * np.cumsum(f) / SR
    e = np.sin(np.pi * np.linspace(0, 1, n)) ** 1.5
    return np.sin(ph) * e

def bird_phrase(kind):
    parts = []
    if kind == 0:   # bright repeated "tsee-tsee-tsee"
        for _ in range(rng.integers(3, 6)):
            parts += [chirp(4200, 3100, 0.09), np.zeros(int(0.07 * SR))]
    elif kind == 1:  # rising whistle and drop (like a bulbul)
        parts += [chirp(1900, 2600, 0.18), np.zeros(int(0.04 * SR)), chirp(2700, 2100, 0.22, 0.02),
                  np.zeros(int(0.05 * SR)), chirp(2300, 1800, 0.16)]
    elif kind == 2:  # quick trill
        for _ in range(rng.integers(8, 14)):
            parts += [chirp(3300, 3600, 0.03), np.zeros(int(0.018 * SR))]
    else:            # soft dove-like coo, low
        for _ in range(2):
            parts += [chirp(520, 470, 0.35, 0.01) * 0.8, np.zeros(int(0.25 * SR))]
    return np.concatenate(parts)

tpos = 0.6
while tpos < LOOP:
    kind = int(rng.choice([0, 1, 1, 2, 3]))
    ph = bird_phrase(kind)
    gain = {0: 0.05, 1: 0.07, 2: 0.04, 3: 0.06}[kind] * rng.uniform(0.6, 1.0)
    add(ph, tpos, float(rng.uniform(-0.9, 0.9)), gain)
    tpos += rng.uniform(1.6, 4.5)

# ---- distant carabao bell (wooden-ish bell: inharmonic partials, fast decay)
def bell(f):
    n = int(1.6 * SR)
    tt = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f * m * tt) * np.exp(-tt * d) for m, a, d in ((1, 1, 3.5), (2.4, 0.5, 6), (3.9, 0.3, 9)))
    return x * env(n, 0.003, 0.3)

for s in (7.3, 7.9, 29.5, 30.2, 30.7, 51.0):
    add(bell(rng.uniform(640, 700)), s, 0.7, 0.03)

# ---- music: slow plucked melody over a soft drone (original, major pentatonic in D)
def pluck(freq, dur, bright=0.5):
    n = int(dur * SR)
    p = int(SR / freq)
    buf = rng.uniform(-1, 1, p)
    buf = bandpass(np.concatenate([buf] * 4), 0, 1500 + 4000 * bright)[:p]
    out = np.zeros(n)
    for i in range(n):  # Karplus-Strong
        out[i] = buf[i % p]
        buf[i % p] = 0.996 * 0.5 * (buf[i % p] + buf[(i + 1) % p])
    return norm(out) * env(n, 0.002, min(0.8, dur * 0.4))

def hz(semi):
    return 293.66 * 2 ** (semi / 12)  # D4 = 0

D_PENT = [0, 2, 4, 7, 9, 12, 14, 16]
melody = [  # (beat, scale step, beats)  - 60 bpm, 64 beats
    (0, 4, 2), (2, 3, 1), (3, 2, 1), (4, 1, 2), (6, 2, 2), (8, 0, 4),
    (12, 2, 1), (13, 3, 1), (14, 4, 2), (16, 5, 2), (18, 4, 1), (19, 3, 1), (20, 4, 4),
    (24, 5, 2), (26, 6, 1), (27, 5, 1), (28, 4, 2), (30, 3, 2), (32, 2, 4),
    (36, 1, 1), (37, 2, 1), (38, 3, 2), (40, 2, 2), (42, 1, 1), (43, 0, 1), (44, 1, 4),
    (48, 4, 2), (50, 3, 1), (51, 2, 1), (52, 3, 2), (54, 4, 2), (56, 2, 3), (59, 1, 1), (60, 0, 4),
]
for beat, step, beats in melody:
    note = pluck(hz(D_PENT[step]), beats + 1.5, 0.35)
    add(note, beat * 1.0 + 0.02, -0.1, 0.16)
    if beats >= 2:  # a soft lower third under long notes
        add(pluck(hz(D_PENT[max(0, step - 2)] - 12), beats + 1.0, 0.2), beat + 0.01, 0.15, 0.07)
for bar in range(16):  # bass on every bar, D / G / A / D
    root = [0, 5, 7, 0][bar % 4] - 24
    add(pluck(hz(root), 3.8, 0.15), bar * 4.0, 0.0, 0.1)
drone = (np.sin(2 * np.pi * hz(-24) * t) + 0.5 * np.sin(2 * np.pi * hz(-17) * t)) * (0.6 + 0.4 * smooth_noise(0.1))
add(drone, 0, 0, 0.012)

# ---- seamless loop: fold the tail into the head with an equal-power fade
nl, nf = int(LOOP * SR), int(FADE * SR)
fade = np.linspace(0, 1, nf)
out = []
for ch in (L, R):
    head = ch[:nl].copy()
    head[:nf] = head[:nf] * np.sin(fade * np.pi / 2) + ch[nl:nl + nf] * np.cos(fade * np.pi / 2)
    out.append(head)
st = np.stack(out, 1)
st = st / np.max(np.abs(st)) * 0.7
import wave
with wave.open(sys.argv[1] if len(sys.argv) > 1 else "mayon.wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st * 32767).astype(np.int16).tobytes())
print("wrote", LOOP, "s")
