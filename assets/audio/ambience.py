"""Background audio for each map, synthesised from scratch (no samples, so free to use).

    python3 assets/audio/ambience.py <map id> [more ids...]   # or: all
    -> client/public/audio/<map id>.mp3   (needs numpy and ffmpeg)

Every sound is built to loop without a seam: noise beds are shaped in the frequency domain
(an FFT is circular, so the end meets the start), slow swells use whole numbers of cycles over
the loop, and one-off events (a bird, a bell, a wave) wrap around the end of the buffer.

Joseph's rule (2026-12-24): map sounds are nature only: birds, waves, ambient wind and gusts of
wind. No music, instruments, bells, voices, insects or gunfire. The music is a separate track.

To make a new map's track, add a function to MAPS that mixes the building blocks below.
"""
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

SR = 44100
SECONDS = 48
N = SR * SECONDS
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "client", "public", "audio")


# ---------------------------------------------------------------- building blocks
class Mix:
    """Stereo loop buffer. Everything added wraps around the end, so the loop is seamless."""

    def __init__(self, seed):
        self.l = np.zeros(N)
        self.r = np.zeros(N)
        self.rng = np.random.default_rng(seed)

    def add(self, sig, at=0, gain=1.0, pan=0.0):
        """Add a mono signal at sample `at`, wrapping. pan -1 (left) .. 1 (right)."""
        sig = np.asarray(sig) * gain
        idx = (np.arange(len(sig)) + int(at)) % N
        gl, gr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        np.add.at(self.l, idx, sig * gl * 1.414)
        np.add.at(self.r, idx, sig * gr * 1.414)

    def bed(self, lo, hi, gain, tilt=-1.0, swell=None):
        """Stereo noise band [lo, hi] Hz (left and right independent). tilt: dB/octave.
        swell: (cycles over the loop, depth 0..1) for a slow rise and fall."""
        for ch in (self.l, self.r):
            s = band_noise(self.rng, lo, hi, tilt)
            if swell:
                s = s * envelope(self.rng, *swell)
            ch += s * gain

    def times(self, count, jitter=0.5):
        """`count` event times spread over the loop with some randomness."""
        base = np.arange(count) / count * N
        return (base + self.rng.uniform(-jitter, jitter, count) * N / count) % N


def band_noise(rng, lo, hi, tilt=-1.0, n=N):
    """Periodic noise between lo and hi Hz, normalised to RMS 1."""
    spec = rng.normal(size=n // 2 + 1) + 1j * rng.normal(size=n // 2 + 1)
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = 1
    shape = (f / 1000.0) ** (tilt / 6.02)
    soft = 0.15
    shape *= 1 / (1 + np.exp(-(np.log2(f / lo)) / soft)) * 1 / (1 + np.exp((np.log2(f / hi)) / soft))
    spec *= shape
    spec[0] = 0
    s = np.fft.irfft(spec, n)
    return s / (np.sqrt(np.mean(s ** 2)) + 1e-12)


def envelope(rng, cycles, depth):
    """Slow periodic swell: a few sines with whole cycles over the loop, in [1-depth, 1]."""
    t = np.arange(N) / N
    e = np.zeros(N)
    for k in range(3):
        c = max(1, int(cycles * (1 + k * 0.7)))
        e += np.sin(2 * np.pi * (c * t + rng.uniform())) / (k + 1)
    e = (e - e.min()) / (e.max() - e.min() + 1e-12)
    return 1 - depth + depth * e


def chirp(rng, f0, f1, dur, vib=0.0):
    """Bird note: a sine sweeping f0 -> f1 with a soft envelope."""
    n = int(dur * SR)
    x = np.linspace(0, 1, n)
    f = f0 + (f1 - f0) * x + vib * np.sin(2 * np.pi * rng.uniform(20, 40) * x * dur)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.sin(np.pi * x) ** 1.5


def bird_phrase(rng, base):
    parts = []
    for _ in range(rng.integers(2, 6)):
        f0 = base * rng.uniform(0.85, 1.3)
        parts.append(chirp(rng, f0, f0 * rng.uniform(0.7, 1.5), rng.uniform(0.05, 0.16), vib=rng.uniform(0, 300)))
        parts.append(np.zeros(int(rng.uniform(0.03, 0.12) * SR)))
    return np.concatenate(parts)


def gull(rng):
    """Seagull cry: a falling, slightly nasal call."""
    n = int(rng.uniform(0.35, 0.6) * SR)
    x = np.linspace(0, 1, n)
    f = 1500 * (1 - 0.45 * x) + 120 * np.sin(2 * np.pi * 9 * x)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)
    return s * np.sin(np.pi * x) ** 0.8


def wave_swell(rng, dur):
    """One wave washing in: rising noise, a soft crash, then a long hiss back out."""
    n = int(dur * SR)
    x = np.linspace(0, 1, n)
    env = np.where(x < 0.35, (x / 0.35) ** 2, np.exp(-(x - 0.35) * 4.5))
    noise = band_noise(rng, 180, 6000, -2.0, n)
    hiss = band_noise(rng, 2500, 12000, -1.0, n) * np.clip((x - 0.3) * 3, 0, 1) * np.exp(-(x - 0.3) * 3)
    tail = np.cos(np.pi / 2 * np.clip((x - 0.6) / 0.4, 0, 1)) ** 2      # die away fully, no cut at the end
    return (noise * env + 0.35 * hiss) * tail


def birds(m, count, gain, base=(2500, 4800)):
    for at in m.times(count):
        m.add(bird_phrase(m.rng, m.rng.uniform(*base)), at, gain * m.rng.uniform(0.4, 1), m.rng.uniform(-0.9, 0.9))


def gust(rng, dur, lo, hi):
    """One gust of wind: a dull rush that rises, brightens at its peak and dies away."""
    n = int(dur * SR)
    x = np.linspace(0, 1, n)
    peak = rng.uniform(0.35, 0.55)
    env = np.where(x < peak, np.sin(np.pi / 2 * x / peak) ** 2, np.cos(np.pi / 2 * (x - peak) / (1 - peak)) ** 2)
    flutter = 1 + 0.18 * np.interp(x, np.linspace(0, 1, int(dur * 5)), rng.uniform(-1, 1, int(dur * 5)))
    dull = band_noise(rng, lo, hi, -3.0, n)
    bright = band_noise(rng, hi * 0.6, hi * 3, -3.0, n)
    return (dull * env + 0.35 * bright * env ** 3) * flutter


def wind(m, lo, hi, ambient, gusts, strength):
    """Steady ambient wind, plus `gusts` separate gusts drifting from side to side."""
    m.bed(lo, hi, ambient, tilt=-3.0, swell=(3, 0.45))
    for at in m.times(gusts, 0.35):
        pan = m.rng.uniform(-0.6, 0.6)
        dur = m.rng.uniform(5, 9)
        level = strength * m.rng.uniform(0.6, 1)
        m.add(gust(m.rng, dur, lo, hi), at, level, pan)
        m.add(gust(m.rng, dur, lo, hi), at + 0.25 * SR, level * 0.6, -pan)


# ---------------------------------------------------------------- maps
def intramuros(m):
    wind(m, 110, 700, 0.045, 4, 0.06)                             # breeze along the walls
    birds(m, 13, 0.05, base=(2800, 4200))                         # swallows


def boracay(m):
    m.bed(60, 500, 0.035, tilt=-3, swell=(2, 0.5))               # the sea further out
    for at in m.times(7, 0.2):
        m.add(wave_swell(m.rng, m.rng.uniform(6.5, 8.5)), at, 0.16, m.rng.uniform(-0.4, 0.4))
    wind(m, 200, 900, 0.02, 3, 0.03)                              # sea breeze
    for at in m.times(5):
        m.add(gull(m.rng), at, 0.05, m.rng.uniform(-0.8, 0.8))


def el_nido(m):
    m.bed(60, 450, 0.025, tilt=-3, swell=(2, 0.5))               # open sea beyond the islands
    for at in m.times(6, 0.2):
        m.add(wave_swell(m.rng, m.rng.uniform(6.5, 9)), at, 0.11, m.rng.uniform(-0.4, 0.4))  # small waves in the cove
    wind(m, 130, 800, 0.03, 4, 0.05)                              # gusts between the cliffs
    birds(m, 10, 0.045, base=(2200, 4200))                        # jungle birds


def chocolate_hills(m):
    wind(m, 120, 800, 0.045, 5, 0.07)                             # open hilltop
    birds(m, 18, 0.05, base=(2200, 4500))


def banaue(m):
    wind(m, 90, 650, 0.055, 5, 0.09)                              # mountain wind
    birds(m, 12, 0.05, base=(2000, 3800))


def mayon(m):
    wind(m, 100, 700, 0.05, 4, 0.07)
    birds(m, 14, 0.05, base=(2300, 4300))


def rizal_park(m):
    wind(m, 140, 900, 0.04, 3, 0.05)                              # breeze through the acacias
    birds(m, 20, 0.05, base=(2600, 4600))                         # maya sparrows


def classic(m):
    wind(m, 90, 600, 0.055, 5, 0.09)                              # wind across the camp
    birds(m, 7, 0.04, base=(2400, 3800))


MAPS = dict(intramuros=intramuros, boracay=boracay, chocolate_hills=chocolate_hills, banaue=banaue,
            mayon=mayon, rizal_park=rizal_park, el_nido=el_nido, classic=classic)


def render(name):
    m = Mix(seed=sum(map(ord, name)))
    MAPS[name](m)
    st = np.stack([m.l, m.r], 1)
    st *= 0.09 / max(np.sqrt(np.mean(st ** 2)), 1e-9)             # every map equally loud; the game sets the volume
    st = np.tanh(st / 0.85) * 0.85                                # soft limit
    pcm = (st * 32767).astype("<i2")
    os.makedirs(OUT, exist_ok=True)
    dst = os.path.abspath(os.path.join(OUT, f"{name}.mp3"))
    with tempfile.TemporaryDirectory() as tmp:
        wav_path = os.path.join(tmp, "a.wav")
        with wave.open(wav_path, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav_path, "-codec:a", "libmp3lame", "-b:a", "96k", dst],
                       check=True)
    print(f"{name}: {os.path.getsize(dst) // 1024} KB -> {dst}")


if __name__ == "__main__":
    names = sys.argv[1:] or ["all"]
    for n in (MAPS if names == ["all"] else names):
        render(n)
