"""Banaue Rice Terraces ambience: a seamless loop made from scratch (no samples, no third-party audio).

Usage:  python gen_banaue.py <out.wav>
        ffmpeg -i out.wav -c:a libmp3lame -b:a 96k banaue.mp3

Layers (all built to wrap round the loop point, so the track loops without a seam):
  - the waterfall and the stream over stones: shaped noise made in the frequency domain over the
    whole loop, so it is periodic by construction, with slow gurgles;
  - mountain wind in slow swells;
  - crickets and cicadas in the terraces;
  - birdsong: short whistles and trills, now near, now far;
  - a few frogs in the flooded paddies;
  - far off, an Ifugao gangsa (flat bronze gong) ensemble playing a soft interlocking phrase now and then.
"""
import sys, wave
import numpy as np

SR = 44100
SECONDS = 64
N = SR * SECONDS
rng = np.random.default_rng(7)
t = np.arange(N) / SR

def shaped_noise(lo, hi, tilt=0.0, seed=0):
    """Periodic band-limited noise: random phases on an FFT grid of the full loop length."""
    r = np.random.default_rng(seed)
    f = np.fft.rfftfreq(N, 1 / SR)
    mag = np.zeros_like(f)
    band = (f > lo) & (f < hi)
    mag[band] = (f[band] / lo) ** (-tilt)
    # soft band edges
    mag *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4) * 1 / (1 + (f / hi) ** 4)
    spec = mag * np.exp(1j * r.uniform(0, 2 * np.pi, len(f)))
    x = np.fft.irfft(spec, N)
    return x / (np.abs(x).max() + 1e-9)

def periodic_lfo(cycles, phase=0.0):
    """Slow modulation with a whole number of cycles per loop, so it lines up at the seam."""
    return np.sin(2 * np.pi * cycles * t / SECONDS + phase)

def add_event(buf, start, sig):
    """Add a short sound at a sample offset, wrapping past the loop end to the start."""
    idx = (start + np.arange(len(sig))) % N
    np.add.at(buf, idx, sig)

def env(n, attack, release):
    e = np.ones(n)
    a = max(1, int(attack * SR)); r = max(1, int(release * SR))
    e[:a] = np.linspace(0, 1, a)
    e[-r:] *= np.linspace(1, 0, r)
    return e

L = np.zeros(N); R = np.zeros(N)

# waterfall and stream
fall = shaped_noise(120, 9000, tilt=0.5, seed=1)
fall2 = shaped_noise(120, 9000, tilt=0.5, seed=2)
rumble = shaped_noise(30, 260, tilt=0.8, seed=3)
gurgle = 0.75 + 0.15 * periodic_lfo(23) + 0.1 * periodic_lfo(37, 1.0)
L += 0.11 * fall * gurgle + 0.09 * rumble
R += 0.13 * fall2 * gurgle + 0.09 * rumble
for k in range(140):  # little splashes on the stones
    n = int(SR * rng.uniform(0.03, 0.09))
    f0 = rng.uniform(600, 1800)
    tt = np.arange(n) / SR
    s = np.sin(2 * np.pi * (f0 + 900 * tt / tt[-1]) * tt) * np.exp(-tt * 45) * 0.05
    pan = rng.uniform(0.3, 1.0)
    st = rng.integers(0, N)
    add_event(L, st, s * (1 - pan) * 0.8); add_event(R, st, s * pan)

# mountain wind
wind = shaped_noise(80, 1400, tilt=1.0, seed=4)
swell = np.clip(0.55 + 0.45 * periodic_lfo(3, 0.4) * periodic_lfo(5, 2.0), 0, 1)
L += 0.10 * wind * swell
R += 0.10 * np.roll(wind, SR // 3) * swell

# crickets and cicadas
for k in range(3):
    f0 = [4300, 5100, 3700][k]
    rate = [28, 34, 22][k]
    gate = (np.sin(2 * np.pi * rate * t) > 0.2).astype(float)
    chirp_env = np.clip(periodic_lfo(16 + 4 * k, k) * 0.8 + 0.4, 0, 1) * (0.5 + 0.5 * periodic_lfo(2 + k, 2 * k))
    sig = np.sin(2 * np.pi * f0 * t) * gate * np.clip(chirp_env, 0, 1)
    g = [0.018, 0.012, 0.014][k]
    L += sig * g * (0.4 + 0.3 * k); R += sig * g * (1.0 - 0.3 * k)
cic = shaped_noise(5200, 7400, seed=5) * np.clip(0.3 + 0.7 * periodic_lfo(1, 1.3), 0, 1) ** 2
L += 0.025 * cic; R += 0.02 * cic

# birdsong
def bird(kind):
    if kind == 0:  # two-note whistle
        out = []
        for f in (rng.uniform(2200, 2800), rng.uniform(1700, 2100)):
            n = int(SR * 0.16); tt = np.arange(n) / SR
            ph = 2 * np.pi * np.cumsum(f + 120 * np.sin(2 * np.pi * 9 * tt)) / SR
            out.append(np.sin(ph) * env(n, 0.02, 0.08)); out.append(np.zeros(int(SR * 0.06)))
        return np.concatenate(out)
    if kind == 1:  # fast trill
        n = int(SR * rng.uniform(0.6, 1.1)); tt = np.arange(n) / SR
        f = rng.uniform(3200, 4200) + 600 * np.sign(np.sin(2 * np.pi * rng.uniform(14, 20) * tt))
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.05, 0.2) * (0.6 + 0.4 * np.sin(2 * np.pi * 18 * tt))
    n = int(SR * 0.35); tt = np.arange(n) / SR  # rising call
    f = np.linspace(rng.uniform(1500, 1900), rng.uniform(3000, 3600), n)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.03, 0.12)
for k in range(34):
    s = bird(int(rng.integers(0, 3)))
    gain = rng.uniform(0.02, 0.07)
    pan = rng.uniform(0, 1)
    st = int(rng.integers(0, N))
    for rep in range(int(rng.integers(1, 3))):
        add_event(L, st, s * gain * (1 - pan)); add_event(R, st, s * gain * pan)
        st += len(s) + int(SR * rng.uniform(0.2, 0.6))

# frogs
for k in range(40):
    n = int(SR * 0.12); tt = np.arange(n) / SR
    f0 = rng.uniform(260, 420)
    s = np.sign(np.sin(2 * np.pi * f0 * tt)) * np.sin(2 * np.pi * 30 * tt).clip(0) * env(n, 0.005, 0.05) * 0.012
    pan = rng.uniform(0, 1); st = int(rng.integers(0, N))
    add_event(L, st, s * (1 - pan)); add_event(R, st, s * pan)

# distant gangsa ensemble: flat gongs with inharmonic partials, a soft interlocking phrase
def gong(f0, dur=2.2):
    n = int(SR * dur); tt = np.arange(n) / SR
    s = np.zeros(n)
    for ratio, amp, decay in ((1.0, 1.0, 2.2), (2.03, 0.5, 3.5), (2.76, 0.35, 4.5), (4.1, 0.18, 6.0), (5.43, 0.1, 8.0)):
        s += amp * np.sin(2 * np.pi * f0 * ratio * tt) * np.exp(-tt * decay)
    s *= 1 - np.exp(-tt * 400)
    return s
pitches = [392.0, 440.0, 523.3, 587.3, 659.3, 784.0]
beat = 0.26
for phrase_start in (6.0, 26.0, 46.0):
    pattern = [0, 3, 1, 4, 2, 5, 1, 4, 0, 3, 2, 5, 3, 1, 4, 0]
    for rep in range(2):
        for i, p in enumerate(pattern):
            s = gong(pitches[p] / 2) * (0.03 if i % 2 == 0 else 0.022)
            st = int(SR * (phrase_start + (rep * len(pattern) + i) * beat))
            add_event(L, st, s * (0.7 if i % 2 else 0.45)); add_event(R, st, s * (0.45 if i % 2 else 0.7))
        st = int(SR * (phrase_start + rep * len(pattern) * beat))
        add_event(L, st, gong(98.0, 3.5) * 0.05); add_event(R, st, gong(98.0, 3.5) * 0.05)

# far-away echo of everything above 1 kHz is skipped; a short circular "valley" reverb on the gongs and birds
def circ_reverb(x, delays=(0.071, 0.113, 0.157, 0.211), g=0.32):
    y = x.copy()
    for d in delays:
        y += g * np.roll(x, int(SR * d))
        g *= 0.7
    return y
L = circ_reverb(L); R = circ_reverb(R, delays=(0.083, 0.127, 0.171, 0.233))

mix = np.stack([L, R], axis=1)
mix *= 0.7 / np.abs(mix).max()
out = sys.argv[1] if len(sys.argv) > 1 else "banaue.wav"
with wave.open(out, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print("wrote", out, SECONDS, "s")
