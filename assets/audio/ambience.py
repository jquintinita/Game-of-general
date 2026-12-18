"""Background audio for each map, synthesised from scratch (no samples, so free to use).

    python3 assets/audio/ambience.py <map id> [more ids...]   # or: all
    -> client/public/audio/<map id>.mp3   (needs numpy and ffmpeg)

Every sound is built to loop without a seam: noise beds are shaped in the frequency domain
(an FFT is circular, so the end meets the start), slow swells use whole numbers of cycles over
the loop, and one-off events (a bird, a bell, a wave) wrap around the end of the buffer.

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


def adsr(n, attack, release_shape=6.0):
    x = np.linspace(0, 1, n)
    a = max(1, int(attack * n))
    env = np.exp(-release_shape * x)
    env[:a] *= np.linspace(0, 1, a)
    return env


def tone(freqs, dur, amps=None, decay=6.0, attack=0.01):
    """Sum of sines (fixed partials) with an exponential decay."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    amps = amps if amps is not None else [1.0] * len(freqs)
    s = sum(a * np.sin(2 * np.pi * f * t) for f, a in zip(freqs, amps))
    return s * adsr(n, attack / dur, decay)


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


def cricket(rng, dur, carrier=4300, rate=28):
    n = int(dur * SR)
    t = np.arange(n) / SR
    gate = (np.sin(2 * np.pi * rate * t) > 0.2).astype(float)
    pulse = (np.sin(2 * np.pi * 2.2 * t + rng.uniform(0, 6)) > -0.1).astype(float)
    s = np.sin(2 * np.pi * carrier * t) * gate * pulse
    fade = np.minimum(1, np.minimum(t, t[::-1]) * 8)
    return s * fade


def bell(rng, f, dur=5.0):
    """Distant church bell: inharmonic partials, high ones die fast."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for r, a, d in [(0.5, 0.6, 0.6), (1, 1, 0.9), (1.19, 0.5, 1.3), (1.5, 0.35, 1.6), (2, 0.3, 2.2), (2.5, 0.12, 3.5), (3, 0.08, 4)]:
        s += a * np.sin(2 * np.pi * f * r * t) * np.exp(-d * t)
    s *= np.minimum(1, t * 200)
    return s


def wave_swell(rng, dur):
    """One wave washing in: rising noise, a soft crash, then a long hiss back out."""
    n = int(dur * SR)
    x = np.linspace(0, 1, n)
    env = np.where(x < 0.35, (x / 0.35) ** 2, np.exp(-(x - 0.35) * 4.5))
    noise = band_noise(rng, 180, 6000, -2.0, n)
    hiss = band_noise(rng, 2500, 12000, -1.0, n) * np.clip((x - 0.3) * 3, 0, 1) * np.exp(-(x - 0.3) * 3)
    return noise * env + 0.35 * hiss


def murmur(rng, voices=10):
    """Crowd at a distance: band noise with syllable-rate wobble per voice."""
    t = np.arange(N) / SR
    s = np.zeros(N)
    for _ in range(voices):
        v = band_noise(rng, rng.uniform(250, 400), rng.uniform(900, 1600), -3)
        rate = rng.uniform(3, 5.5)
        syl = np.clip(np.sin(2 * np.pi * (round(rate * SECONDS) / SECONDS) * t + rng.uniform(0, 6)), 0, 1)
        talk = envelope(rng, rng.integers(2, 6), 1.0) ** 2
        s += v * syl * talk
    return s / voices


def hoof(rng):
    """Kalesa clip-clop: two short hollow knocks."""
    def knock(f):
        n = int(0.07 * SR)
        t = np.arange(n) / SR
        return (np.sin(2 * np.pi * f * t) + 0.3 * band_noise(rng, 400, 2000, -3, n)) * np.exp(-t * 90)
    gap = np.zeros(int(0.13 * SR))
    return np.concatenate([knock(rng.uniform(600, 750)), gap, knock(rng.uniform(500, 650))])


def splash_drops(m, count, gain, lo=700, hi=2200, pan=(-0.3, 0.3)):
    """Bubbly fountain or stream: tiny rising blips."""
    for at in m.times(count, 1.0):
        f = m.rng.uniform(lo, hi)
        m.add(chirp(m.rng, f, f * 1.6, m.rng.uniform(0.01, 0.03)), at, gain * m.rng.uniform(0.4, 1), m.rng.uniform(*pan))


def birds(m, count, gain, base=(2500, 4800)):
    for at in m.times(count):
        m.add(bird_phrase(m.rng, m.rng.uniform(*base)), at, gain * m.rng.uniform(0.4, 1), m.rng.uniform(-0.9, 0.9))


def crickets(m, count, gain, carrier=(3800, 5200)):
    for at in m.times(count, 1.0):
        m.add(cricket(m.rng, m.rng.uniform(2, 6), m.rng.uniform(*carrier)), at, gain * m.rng.uniform(0.4, 1), m.rng.uniform(-1, 1))


def cicadas(m, gain):
    s = band_noise(m.rng, 4200, 7500, 0)
    t = np.arange(N) / SR
    s *= 0.6 + 0.4 * np.sin(2 * np.pi * (round(60 * SECONDS) / SECONDS) * t)
    s *= envelope(m.rng, 3, 0.9) ** 2
    m.add(s, 0, gain, m.rng.uniform(-0.6, 0.6))


# ---------------------------------------------------------------- maps
def intramuros(m):
    m.bed(120, 900, 0.05, tilt=-2, swell=(3, 0.6))            # warm evening breeze along the walls
    m.add(murmur(m.rng, 12), 0, 0.05, -0.2)                      # people on the promenade
    m.bed(40, 260, 0.035, tilt=-3, swell=(2, 0.4))              # far city hum
    for at in m.times(3):                                         # kalesa trotting past
        for k in range(m.rng.integers(6, 12)):
            m.add(hoof(m.rng), at + k * 0.42 * SR, 0.03, -0.6 + k * 0.12)
    for at in [N * 0.15, N * 0.62]:                              # cathedral bell, a few strikes
        for k in range(3):
            m.add(bell(m.rng, 196), at + k * 2.6 * SR, 0.12, 0.45)
    birds(m, 10, 0.035, base=(2800, 4200))                       # swallows
    crickets(m, 6, 0.012)                                         # first crickets of dusk
    splash_drops(m, 120, 0.012, lo=500, hi=1400, pan=(-0.2, 0.2))  # moat lapping


def boracay(m):
    m.bed(60, 500, 0.05, tilt=-3, swell=(2, 0.5))
    m.bed(200, 4000, 0.05, tilt=-2.5, swell=(5, 0.5))              # steady surf between waves
    for i, at in enumerate(m.times(6, 0.2)):
        m.add(wave_swell(m.rng, m.rng.uniform(6.5, 8.5)), at, 0.22, m.rng.uniform(-0.4, 0.4))
    for at in m.times(4):
        m.add(gull(m.rng), at, 0.05, m.rng.uniform(-0.8, 0.8))
    m.bed(400, 2000, 0.02, swell=(4, 0.8))                        # sea breeze
    m.add(murmur(m.rng, 6), 0, 0.025, 0.5)


def chocolate_hills(m):
    m.bed(150, 1200, 0.06, tilt=-1.5, swell=(3, 0.7))           # wind over the hills
    cicadas(m, 0.02)
    birds(m, 16, 0.04, base=(2200, 4500))
    crickets(m, 4, 0.01)


def banaue(m):
    m.bed(120, 1000, 0.05, tilt=-2, swell=(3, 0.6))             # mountain wind
    m.bed(900, 6000, 0.02, tilt=-1, swell=(5, 0.3))             # water running between paddies
    splash_drops(m, 220, 0.015)
    birds(m, 12, 0.035, base=(2000, 3800))
    crickets(m, 8, 0.012)


def mayon(m):
    m.bed(20, 90, 0.07, tilt=-4, swell=(2, 0.8))                 # deep volcano rumble
    m.bed(150, 1100, 0.04, tilt=-2, swell=(3, 0.6))
    cicadas(m, 0.015)
    birds(m, 12, 0.035, base=(2300, 4300))
    m.bed(1200, 5000, 0.012, swell=(4, 0.4))                      # stream by the ruins


def rizal_park(m):
    m.bed(900, 9000, 0.05, tilt=-1.2)                             # the fountain
    splash_drops(m, 260, 0.02, lo=600, hi=2400, pan=(0.3, 0.8))
    m.add(murmur(m.rng, 14), 0, 0.06, -0.1)                       # people in the park
    m.bed(40, 300, 0.04, tilt=-3, swell=(2, 0.5))                 # Manila traffic far away
    birds(m, 12, 0.03, base=(2600, 4600))
    m.bed(150, 800, 0.025, swell=(3, 0.6))                        # breeze


def classic(m):
    m.bed(100, 700, 0.05, tilt=-2.5, swell=(3, 0.7))             # wind on the command tent
    crickets(m, 14, 0.015)
    m.bed(30, 120, 0.03, tilt=-4, swell=(2, 0.6))                 # distant camp


MAPS = dict(intramuros=intramuros, boracay=boracay, chocolate_hills=chocolate_hills, banaue=banaue,
            mayon=mayon, rizal_park=rizal_park, classic=classic)


def render(name):
    m = Mix(seed=sum(map(ord, name)))
    MAPS[name](m)
    st = np.stack([m.l, m.r], 1)
    peak = np.abs(st).max()
    st *= 0.7 / max(peak, 1e-9)                                   # leave headroom; the game sets loudness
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
