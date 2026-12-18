"""Procedural sunset-beach ambience for the Boracay map (generated, no samples; CC0).

Layers: rolling surf (filtered noise with periodic swells, crash and wash), a soft sea breeze,
a few distant gulls, and a quiet plucked-guitar (Karplus-Strong) island strum. Everything is built
periodic over LOOP seconds (frequency-domain filtering of circular noise, wrapped note tails), so
the track loops with no seam.

Usage: python gen_boracay.py out.wav   then encode, e.g.
  ffmpeg -i out.wav -c:a libmp3lame -b:a 96k client/public/audio/boracay.mp3
"""
import sys, wave
import numpy as np

SR = 44100
LOOP = 64.0
N = int(SR * LOOP)
t = np.arange(N) / SR
rng = np.random.default_rng(7)

def band_noise(lo, hi, tilt=0.0, seed=None):
    """Circular noise shaped in the frequency domain: band-pass lo..hi Hz with a 1/f^tilt slope."""
    r = np.random.default_rng(seed)
    spec = np.fft.rfft(r.standard_normal(N))
    f = np.fft.rfftfreq(N, 1 / SR)
    g = np.zeros_like(f)
    m = (f > 1)
    g[m] = f[m] ** (-tilt / 2)
    g *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4)
    g *= 1 / (1 + (f / hi) ** 4)
    y = np.fft.irfft(spec * g, N)
    return y / np.max(np.abs(y))

def periodic(cycles, phase=0.0):
    return 2 * np.pi * cycles * t / LOOP + phase

# ---- surf: each wave builds, breaks (bright crash), then washes up the sand (hiss fading)
def surf(seed, cycles, phase):
    body = band_noise(80, 900, tilt=1.0, seed=seed)
    hiss = band_noise(1500, 9000, tilt=0.3, seed=seed + 1)
    ph = (cycles * t / LOOP + phase) % 1.0
    build = np.clip(ph / 0.55, 0, 1) ** 2.2
    crash = np.exp(-np.maximum(ph - 0.55, 0) / 0.08) * (ph >= 0.55)
    wash = np.exp(-np.maximum(ph - 0.6, 0) / 0.22) * (ph >= 0.6)
    env_b = 0.25 + 0.55 * build * (ph < 0.55) + 0.8 * crash + 0.35 * wash
    env_h = 0.08 + 0.6 * crash + 0.45 * wash
    return body * env_b * 0.55 + hiss * env_h * 0.22

L = surf(11, 7, 0.0) + 0.6 * surf(21, 5, 0.37)
R = surf(31, 7, 0.08) + 0.6 * surf(41, 5, 0.45)
# distant constant ocean rumble
L += 0.18 * band_noise(30, 250, 1.5, 51); R += 0.18 * band_noise(30, 250, 1.5, 52)
# breeze
breeze_env = 0.6 + 0.4 * np.sin(periodic(3, 0.4)) * np.sin(periodic(5, 1.1))
L += 0.05 * band_noise(300, 2500, 0.5, 61) * breeze_env
R += 0.05 * band_noise(300, 2500, 0.5, 62) * breeze_env

def add_wrapped(buf, x, start):
    idx = (np.arange(len(x)) + start) % N
    np.add.at(buf, idx, x)

# ---- gulls: a few distant two- or three-note cries, panned
for (when, pan, notes) in ((6.5, 0.3, 3), (21.0, 0.75, 2), (38.5, 0.2, 3), (52.0, 0.65, 2)):
    for k in range(notes):
        d = 0.32
        n = int(SR * d)
        tt = np.arange(n) / SR
        f0 = 1900 + rng.uniform(-150, 150)
        freq = f0 * (1.0 + 0.25 * np.sin(np.pi * tt / d)) - 500 * tt / d
        ph = 2 * np.pi * np.cumsum(freq) / SR
        sig = (np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)) * np.sin(np.pi * tt / d) ** 1.5
        sig *= 0.035
        start = int(SR * (when + k * 0.42))
        add_wrapped(L, sig * (1 - pan), start)
        add_wrapped(R, sig * pan, start)

# ---- island strum: Karplus-Strong plucks, C - Am - F - G, one bar each at 75 bpm
def pluck(freq, dur=3.5, bright=0.5, seed=0):
    r = np.random.default_rng(seed)
    n = int(SR * dur)
    p = int(SR / freq)
    buf = r.uniform(-1, 1, p)
    out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % p]
        buf[i % p] = 0.996 * (bright * buf[i % p] + (1 - bright) * 0.5 * (buf[i % p] + buf[(i + 1) % p]))
    return out * np.exp(-np.arange(n) / (SR * 1.6))

NOTE = lambda m: 440.0 * 2 ** ((m - 69) / 12)
chords = [[48, 55, 60, 64, 67], [45, 52, 57, 60, 64], [41, 48, 53, 57, 60], [43, 50, 55, 59, 62]]
beat = 60 / 75
bar = 4 * beat
cache = {}
gtr_L = np.zeros(N); gtr_R = np.zeros(N)
bars = int(LOOP / bar)  # 20 bars = 64 s
pattern = [(0, 0), (1, 2), (1.5, 3), (2, 4), (2.5, 3), (3, 1), (3.5, 2)]  # (beat, string index)
for b in range(bars):
    ch = chords[b % 4]
    for (bt, si) in pattern:
        m = ch[si]
        if m not in cache:
            cache[m] = pluck(NOTE(m), seed=m)
        s = cache[m] * (0.9 if si == 0 else 0.6) * (1 + 0.08 * rng.uniform(-1, 1))
        start = int(SR * (b * bar + bt * beat + rng.uniform(0, 0.012)))
        pan = 0.35 + 0.08 * si
        add_wrapped(gtr_L, s * (1 - pan), start)
        add_wrapped(gtr_R, s * pan, start)
g = 0.07 / max(np.max(np.abs(gtr_L)), np.max(np.abs(gtr_R)))
L += gtr_L * g * 1.0
R += gtr_R * g * 1.0

mx = max(np.max(np.abs(L)), np.max(np.abs(R)))
L, R = L / mx * 0.6, R / mx * 0.6
pcm = (np.stack([L, R], 1) * 32767).astype("<i2")
with wave.open(sys.argv[1] if len(sys.argv) > 1 else "boracay.wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote", LOOP, "s")
