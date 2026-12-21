"""Seamless battle-camp ambience loop, synthesized from scratch (made by us, CC0).

Plays on top of each landmark map's own background audio while the army camp is on the board:
a low wind, canvas tents and the camp flag flapping, a generator humming in the camp, distant
artillery booms that roll across the hills, far-off machine-gun bursts and single rifle shots,
and now and then a crate being dropped or a shovel digging. Every sound wraps round the loop
length, so the file loops without a seam.

Usage:  python gen_battle.py out.wav     (needs numpy)  then encode, e.g.
        ffmpeg -i out.wav -c:a libmp3lame -q:a 5 client/public/audio/battle.mp3
"""
import sys
import wave

import numpy as np

SR = 44100
SECONDS = 48
N = SR * SECONDS
rng = np.random.default_rng(11)
t = np.arange(N) / SR
L = np.zeros(N)
R = np.zeros(N)


def band(sig, lo, hi):
    """Band-limit a signal with an FFT mask (circular, so loop-safe on full-length signals)."""
    n = len(sig)
    spec = np.fft.rfft(sig)
    f = np.fft.rfftfreq(n, 1 / SR)
    m = np.clip((f - lo) / (lo * 0.5 + 1), 0, 1) * np.clip((hi - f) / (hi * 0.3 + 1), 0, 1)
    return np.fft.irfft(spec * m, n)


def norm(x):
    return x / (np.abs(x).max() + 1e-9)


def slow(period_s, phase=0.0):
    """Smooth 0..1 swell whose period divides the loop."""
    k = max(1, round(SECONDS / period_s))
    return 0.5 + 0.5 * np.sin(2 * np.pi * k * t / SECONDS + phase)


def add(sig, start, pan=0.0, gain=1.0):
    """Add a short sound at sample `start`, wrapping round the loop; pan -1..1."""
    idx = (int(start) + np.arange(len(sig))) % N
    gl, gr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    np.add.at(L, idx, sig * gain * gl)
    np.add.at(R, idx, sig * gain * gr)


def env(n, attack, decay):
    """Exponential-decay envelope with a short linear attack (seconds)."""
    k = np.arange(n) / SR
    return np.minimum(k / max(attack, 1e-4), 1) * np.exp(-k / decay)


# ---- wind: low, gusty rumble in stereo
gust = 0.4 + 0.6 * slow(16) * (0.6 + 0.4 * slow(6, 1.3))
L += norm(band(rng.standard_normal(N), 40, 500)) * gust * 0.09
R += norm(band(rng.standard_normal(N), 40, 500)) * gust * 0.09

# ---- canvas tents and the camp flag flapping in the gusts
flap_rate = 5.5 + 2.0 * slow(8, 0.7)
flap_phase = 2 * np.pi * np.cumsum(flap_rate) / SR
# make the phase wrap exactly at the loop end
flap_phase *= round(flap_phase[-1] / (2 * np.pi)) * 2 * np.pi / flap_phase[-1]
flap = np.clip(np.sin(flap_phase), 0, 1) ** 6 * np.clip(gust - 0.45, 0, 1) * 2
canvas = norm(band(rng.standard_normal(N), 300, 2500))
L += canvas * flap * 0.05
R += np.roll(canvas, SR // 5) * np.roll(flap, SR // 9) * 0.04

# ---- generator hum in the camp (left), 60 Hz with a slow wobble
hum_f = 60 * 2 * np.pi * t  # 60 Hz * 48 s is a whole number of cycles
hum = sum(np.sin(h * hum_f) / h for h in (1, 2, 3, 5))
hum += 0.4 * norm(band(rng.standard_normal(N), 90, 400))
hum *= 0.85 + 0.15 * slow(2)
add(hum * 0.012, 0, -0.6)


def boom(dist):
    """Distant artillery: a sub thump, a dull crack and a long rolling tail."""
    n = int(SR * 5.0)
    k = np.arange(n) / SR
    thump = np.sin(2 * np.pi * (38 + 30 * np.exp(-k * 9)) * k) * env(n, 0.004, 0.35)
    body = band(rng.standard_normal(n), 30, 900 - 500 * dist) * env(n, 0.006, 0.25)
    roll = band(rng.standard_normal(n), 25, 260) * env(n, 0.25, 1.5) * 0.6
    s = norm(thump * 0.9 + norm(body) * 0.7 + norm(roll) * 0.5)
    # a late echo off the hills
    d = int(SR * (0.6 + 0.5 * dist))
    s[d:] += s[: n - d] * 0.35
    return s * env(n, 0.002, 2.2) / env(n, 0.002, 2.2).max()


def shot(dist):
    """A single rifle shot heard from afar: a crack and a short slap-back."""
    n = int(SR * 1.2)
    crack = band(rng.standard_normal(n), 400, 4500 - 2500 * dist) * env(n, 0.0008, 0.018)
    tail = band(rng.standard_normal(n), 150, 1500) * env(n, 0.01, 0.22) * 0.5
    s = norm(crack) + norm(tail) * 0.5
    d = int(SR * 0.28)
    s[d:] += s[: n - d] * 0.3
    return norm(s)


def burst(count, rate, dist):
    """A machine-gun burst: `count` shots at `rate` per second."""
    one = shot(dist)
    n = int(SR * (count / rate)) + len(one)
    s = np.zeros(n)
    for i in range(count):
        j = int(SR * i / rate * (1 + rng.uniform(-0.04, 0.04)))
        s[j:j + len(one)] += one * rng.uniform(0.75, 1.0)
    return norm(s)


# ---- artillery: roughly every 7 s, far and near-ish, both sides
when = 1.5
while when < SECONDS - 0.5:
    dist = rng.uniform(0.3, 1.0)
    add(boom(dist), when * SR, rng.uniform(-0.8, 0.8), 0.55 * (1.15 - dist * 0.55))
    when += rng.uniform(5.0, 9.5)

# ---- machine-gun bursts far away
when = 4.0
while when < SECONDS - 1:
    dist = rng.uniform(0.6, 1.0)
    add(burst(int(rng.integers(5, 13)), rng.uniform(9, 12), dist), when * SR, rng.uniform(-0.9, 0.9), 0.12)
    when += rng.uniform(6.0, 12.0)

# ---- single rifle shots, scattered
when = 2.3
while when < SECONDS:
    add(shot(rng.uniform(0.5, 1.0)), when * SR, rng.uniform(-1, 1), rng.uniform(0.06, 0.13))
    when += rng.uniform(1.8, 5.5)


# ---- camp work: a crate set down, a shovel digging
def thud():
    n = int(SR * 0.5)
    k = np.arange(n) / SR
    s = np.sin(2 * np.pi * (95 + 40 * np.exp(-k * 30)) * k) * env(n, 0.002, 0.06)
    s += norm(band(rng.standard_normal(n), 200, 2000)) * env(n, 0.001, 0.03) * 0.5
    return norm(s)


def dig():
    n = int(SR * 0.45)
    s = band(rng.standard_normal(n), 900, 6000) * env(n, 0.02, 0.12)
    s += band(rng.standard_normal(n), 100, 600) * env(n, 0.05, 0.1) * 0.6
    return norm(s)


for start in (9.0, 31.0):
    for i in range(4):
        add(dig(), (start + i * 1.3 + rng.uniform(-0.1, 0.1)) * SR, -0.4, 0.07)
for start in (19.5, 40.5):
    add(thud(), start * SR, 0.45, 0.12)
    add(thud(), (start + 0.35) * SR, 0.45, 0.07)

mix = np.stack([L, R], 1)
mix = np.tanh(mix / (np.abs(mix).max() + 1e-9) * 3.0) * 0.8
pcm = (mix * 32767).astype(np.int16)
with wave.open(sys.argv[1] if len(sys.argv) > 1 else "battle.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("seconds", N / SR)
