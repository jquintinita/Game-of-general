"""Seamless background loop for the Chocolate Hills (Bohol) board, synthesized from scratch (CC0).

Morning in the Bohol countryside: warm breeze over the hills, rustling leaves, cicadas swelling
and fading, tropical birdsong near and far, a distant coucal, and a soft bamboo-marimba and
plucked-string tune in a relaxed folk progression. Every layer wraps around the loop length,
so the file loops without a seam.

Usage:  python gen_bohol.py out.wav     (needs numpy)  then encode, e.g.
        ffmpeg -i out.wav -c:a libvorbis -q:a 3 chocolate_hills.ogg
"""
import sys
import numpy as np

SR = 44100
BPM = 75
BAR = 4 * 60 / BPM                 # 3.2 s
BARS = 16
N = int(round(BAR * BARS * SR))    # 51.2 s
rng = np.random.default_rng(7)
t = np.arange(N) / SR
L = np.zeros(N)
R = np.zeros(N)


def shaped_noise(lo, hi, tilt=0.0):
    """Circular (loop-safe) noise band-limited to [lo, hi] Hz with a spectral tilt."""
    spec = np.fft.rfft(rng.standard_normal(N))
    f = np.fft.rfftfreq(N, 1 / SR)
    m = np.clip((f - lo) / (lo * 0.5 + 1), 0, 1) * np.clip((hi - f) / (hi * 0.3 + 1), 0, 1)
    m *= (np.maximum(f, 20) / 1000.0) ** tilt
    out = np.fft.irfft(spec * m, N)
    return out / (np.abs(out).max() + 1e-9)


def slow(period_s, phase=0.0):
    """Smooth 0..1 swell whose period divides the loop."""
    k = max(1, round(N / SR / period_s))
    return 0.5 + 0.5 * np.sin(2 * np.pi * k * t / (N / SR) + phase)


def add(sig, start, pan=0.0, gain=1.0):
    """Add a short sound at sample `start`, wrapping round the loop; pan -1..1."""
    idx = (start + np.arange(len(sig))) % N
    gl, gr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    np.add.at(L, idx, sig * gain * gl)
    np.add.at(R, idx, sig * gain * gr)


# ---- breeze and leaves
wind_l, wind_r = shaped_noise(60, 900, -1.0), shaped_noise(60, 900, -1.0)
gust = 0.35 + 0.65 * slow(12.8) * (0.6 + 0.4 * slow(5.12, 1.0))
L += wind_l * gust * 0.10
R += wind_r * gust * 0.10
leaves = shaped_noise(2500, 9000, 0.0)
rustle = np.clip(slow(6.4, 2.0) * slow(3.2, 0.5) - 0.35, 0, 1) ** 2
L += leaves * rustle * 0.05
R += np.roll(leaves, SR // 7) * rustle * 0.05

# ---- cicadas: pulsing high buzz that swells and fades, two groups left and right
for pan, ph, f0 in ((-0.7, 0.0, 4700), (0.6, 2.4, 5600)):
    band = shaped_noise(f0 - 700, f0 + 700, 0.0)
    puls = 0.6 + 0.4 * np.sin(2 * np.pi * 58 * t) ** 2
    env = np.clip(slow(25.6, ph) * 1.4 - 0.45, 0, 1) ** 1.5
    add(band * puls * env, 0, pan, 0.035)


# ---- birds
def chirp(f_a, f_b, dur, harm=0.25):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    f = f_a + (f_b - f_a) * (tt / dur) ** 0.7
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = np.sin(np.pi * np.clip(tt / dur, 0, 1)) ** 1.5
    return (np.sin(ph) + harm * np.sin(2 * ph)) * env


def phrase(kind):
    if kind == "bulbul":      # bright bubbling phrase
        parts = []
        for _ in range(rng.integers(3, 6)):
            a = rng.uniform(1800, 2600)
            parts += [chirp(a, a * rng.uniform(1.2, 1.5), rng.uniform(0.05, 0.09)), np.zeros(int(SR * rng.uniform(0.02, 0.05)))]
        return np.concatenate(parts)
    if kind == "whistle":     # two-note whistle, like an oriole
        a = rng.uniform(1300, 1700)
        return np.concatenate([chirp(a, a * 1.05, 0.22, 0.1), np.zeros(int(SR * 0.06)), chirp(a * 1.25, a * 1.1, 0.3, 0.1)])
    if kind == "tweet":       # quick sparrow-like tweets
        parts = []
        for _ in range(rng.integers(4, 8)):
            a = rng.uniform(3500, 4800)
            parts += [chirp(a, a * 0.8, 0.035, 0.4), np.zeros(int(SR * 0.045))]
        return np.concatenate(parts)
    # coucal: low hollow "boop" series, far away
    parts = []
    for k in range(rng.integers(5, 8)):
        n = int(0.16 * SR)
        tt = np.arange(n) / SR
        f = 380 - 40 * k / 8
        parts += [np.sin(2 * np.pi * f * tt) * np.sin(np.pi * tt / tt[-1]) ** 2, np.zeros(int(SR * 0.18))]
    return np.concatenate(parts)


for kind, count, gain in (("bulbul", 11, 0.05), ("whistle", 8, 0.045), ("tweet", 9, 0.03), ("coucal", 3, 0.04)):
    for _ in range(count):
        s = phrase(kind)
        far = rng.uniform(0.4, 1.0)
        if kind == "coucal":
            far = 0.6
        add(s, int(rng.uniform(0, N)), rng.uniform(-0.9, 0.9), gain * far)

# ---- the tune: bamboo marimba arpeggios over soft plucked-string chords, C major pentatonic
NOTE = {n: i for i, n in enumerate("C C# D D# E F F# G G# A A# B".split())}


def hz(name, octave):
    return 440.0 * 2 ** ((NOTE[name] - 9) / 12 + (octave - 4))


def marimba(f, dur=1.2):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 4.5) + 0.35 * np.sin(2 * np.pi * f * 3.93 * tt) * np.exp(-tt * 14)
    s[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    return s


def pluck(f, dur=2.6):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    s = sum((1 / k) * np.sin(2 * np.pi * f * k * tt) * np.exp(-tt * (1.4 + 1.2 * k)) for k in range(1, 7))
    s[: int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR))
    return s


CHORDS = [("C", ["C", "E", "G"]), ("A", ["A", "C", "E"]), ("F", ["F", "A", "C"]), ("G", ["G", "B", "D"]),
          ("C", ["C", "E", "G"]), ("E", ["E", "G", "B"]), ("F", ["F", "A", "C"]), ("G", ["G", "B", "D"])]
PENTA = ["C", "D", "E", "G", "A"]
beat = BAR / 4
for bar in range(BARS):
    root, tones = CHORDS[(bar // 2) % len(CHORDS)]
    t0 = bar * BAR
    # soft strummed chord on beats 1 and 3
    for b in (0, 2):
        for i, nm in enumerate([root] + tones):
            octv = 2 if i == 0 else 3
            add(pluck(hz(nm, octv)), int((t0 + b * beat + i * 0.025) * SR), -0.25 + 0.15 * i, 0.05)
    # marimba: arpeggio up, with a pentatonic answer every other bar
    pattern = [tones[0], tones[1], tones[2], tones[1]] if bar % 2 == 0 else [PENTA[rng.integers(5)] for _ in range(3)] + [tones[0]]
    for k, nm in enumerate(pattern):
        when = t0 + k * beat + (beat / 2 if bar % 2 and k == 2 else 0)
        add(marimba(hz(nm, 5)), int(when * SR), 0.35, 0.06 if bar % 2 == 0 else 0.05)

# gentle fade-in of the tune is not needed: the loop is continuous. Normalize and soft-limit.
mix = np.stack([L, R], 1)
mix = np.tanh(mix / (np.abs(mix).max() + 1e-9) * 1.4) * 0.7
pcm = (mix * 32767).astype(np.int16)

import wave
with wave.open(sys.argv[1] if len(sys.argv) > 1 else "bohol.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("seconds", N / SR)
