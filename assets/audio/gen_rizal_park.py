"""Procedural, seamlessly looping ambience for the Rizal Park map.

Usage: python gen_rizal_park.py <out.wav>   (then encode, e.g. ffmpeg -i out.wav -af "volume=7dB,alimiter=limit=0.89" -c:a libmp3lame -b:a 96k rizal_park.mp3
  (the gain brings it to about -13 LUFS, level with the other maps))

Everything is synthesised here with numpy (no samples), so the track is our own work, free to use
(CC0). Layers: the fountain (splashing filtered noise with droplets), a warm breeze through the
acacias, Manila's distant traffic hum with an occasional far-off jeepney horn, a murmur of people
strolling, and maya sparrows and a few other birds chirping. The loop is made seamless by
crossfading its tail into its head.
"""
import sys, wave
import numpy as np

SR = 44100
LEN = 64.0  # seconds in the loop
XF = 4.0  # crossfade seconds
N = int((LEN + XF) * SR)
rng = np.random.default_rng(1898)
t = np.arange(N) / SR


def fft_filter(x, lo, hi, tilt=0.0):
    """Band-pass by FFT with soft edges; tilt in dB/octave above lo."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(f)
    g *= 1 / (1 + (lo / np.maximum(f, 1e-3)) ** 4)
    g *= 1 / (1 + (f / hi) ** 4)
    if tilt:
        g *= (np.maximum(f, lo) / lo) ** (tilt / 6.02)
    return np.fft.irfft(X * g, len(x))


def norm(x, peak=1.0):
    return x / (np.max(np.abs(x)) + 1e-9) * peak


def slow_wobble(n, rate, depth, seed):
    r = np.random.default_rng(seed)
    k = max(4, int(n / SR * rate) + 4)
    pts = r.uniform(1 - depth, 1 + depth, k)
    return np.interp(np.linspace(0, k - 1, n), np.arange(k), pts)


# fountain: broadband splash, brighter crest, and droplet ticks
white = rng.standard_normal(N)
fountain = fft_filter(white, 180, 6000, tilt=-2.0) * slow_wobble(N, 3, 0.18, 2)
crest = fft_filter(rng.standard_normal(N), 2500, 11000) * slow_wobble(N, 5, 0.35, 3) * 0.35
drops = np.zeros(N)
for _ in range(int((LEN + XF) * 22)):
    i = rng.integers(0, N - 2000)
    f = rng.uniform(900, 2600)
    n = rng.integers(300, 900)
    tt = np.arange(n) / SR
    drops[i:i + n] += np.sin(2 * np.pi * f * tt * (1 + 2.5 * tt)) * np.exp(-tt * rng.uniform(40, 90)) * rng.uniform(0.2, 1)
fountain = norm(fountain + crest, 0.5) + norm(drops, 0.12)

# breeze in the trees: slow swells of soft high noise
breeze = fft_filter(rng.standard_normal(N), 400, 3500, tilt=-3) * slow_wobble(N, 0.25, 0.8, 4) ** 2
breeze = norm(breeze, 0.25)

# distant city: low rumble with a gentle swell, plus rare far-off jeepney horns
city = fft_filter(rng.standard_normal(N), 30, 260, tilt=-4) * slow_wobble(N, 0.15, 0.3, 5)
city = norm(city, 0.35)
horns = np.zeros(N)
for start in (9.5, 31.0, 47.5):
    i = int(start * SR)
    n = int(rng.uniform(0.35, 0.6) * SR)
    tt = np.arange(n) / SR
    env = np.minimum(1, tt / 0.03) * np.minimum(1, (tt[-1] - tt) / 0.08)
    f0 = rng.uniform(380, 440)
    tone = sum(np.sin(2 * np.pi * f0 * h * tt) / h for h in (1, 2, 3, 4))
    horns[i:i + n] += tone * env
horns = fft_filter(horns, 200, 1800) * 0.05  # far away: soft and muffled

# murmur of strollers: formant-ish band noise with syllable-rate modulation
syll = np.clip(fft_filter(rng.standard_normal(N), 2, 7), 0, None)
murmur = fft_filter(rng.standard_normal(N), 250, 1400) * (0.3 + syll / (np.max(syll) + 1e-9))
murmur = norm(murmur, 0.12)

# birds: maya sparrow chirps in bursts, a bulbul's warble, and a dove now and then
birds = np.zeros(N)
def chirp(i, f0, f1, dur, amp):
    n = int(dur * SR)
    if i + n >= N:
        return
    tt = np.arange(n) / SR
    f = f0 + (f1 - f0) * (tt / dur)
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = np.sin(np.pi * tt / dur) ** 2
    birds[i:i + n] += np.sin(ph) * env * amp
for _ in range(70):  # sparrow bursts
    s = rng.uniform(0, LEN + XF - 2)
    amp = rng.uniform(0.15, 0.5)
    pan_far = rng.uniform(0.4, 1.0)
    for k in range(rng.integers(2, 6)):
        f0 = rng.uniform(3800, 5200)
        chirp(int((s + k * rng.uniform(0.09, 0.16)) * SR), f0, f0 * rng.uniform(0.75, 0.9), rng.uniform(0.04, 0.08), amp * pan_far)
for _ in range(10):  # bulbul phrases
    s = rng.uniform(0, LEN + XF - 3)
    notes = rng.uniform(1700, 3000, rng.integers(3, 6))
    for k, f in enumerate(notes):
        chirp(int((s + k * 0.17) * SR), f, f * rng.uniform(0.9, 1.15), 0.15, 0.3)
for s in (14.0, 40.0, 58.0):  # zebra dove coos
    for k in range(4):
        i = int((s + k * 0.45) * SR)
        n = int(0.32 * SR)
        tt = np.arange(n) / SR
        f = 560 * (1 - 0.15 * tt / 0.32)
        birds[i:i + n] += np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / 0.32) ** 1.5 * 0.12
birds = fft_filter(birds, 400, 9000)

L = 0.6 * fountain + 0.6 * breeze + 0.8 * city + horns + 0.8 * murmur + 1.3 * birds
# make a decorrelated right channel: shift the noise-like layers, mirror the birds
R = 0.5 * np.roll(fountain, 1931) + 0.6 * np.roll(breeze, 7919) + 0.8 * np.roll(city, 523) + horns * 0.8 \
    + 0.8 * np.roll(murmur, 3011) + 0.9 * np.roll(birds, 661) * 1.1 + 0.35 * birds
# seamless loop: crossfade the tail into the head
nx = int(XF * SR)
nl = int(LEN * SR)
fade = np.sin(np.linspace(0, np.pi / 2, nx)) ** 2
out = []
for ch in (L, R):
    head = ch[:nl].copy()
    head[:nx] = head[:nx] * fade + ch[nl:nl + nx] * (1 - fade)
    out.append(head)
st = np.stack(out, 1)
st = st / (np.max(np.abs(st)) + 1e-9) * 0.6
pcm = (st * 32767).astype(np.int16)
with wave.open(sys.argv[1] if len(sys.argv) > 1 else "rizal_park.wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote", pcm.shape[0] / SR, "s")
