"""Original score and sound, made from scratch, so nothing needs a licence. uv run --with numpy score.py"""
import numpy as np, wave
SR, D = 48000, 78.8
N = int(SR * D); L = np.zeros(N + SR * 8); R = L.copy(); wetL = L.copy(); wetR = L.copy()
rng = np.random.default_rng(4)
def put(x, at, g=1, pan=0., wet=.3):
    i = int(at * SR); x = x[:max(0, len(L) - i)]
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    L[i:i+len(x)] += x*g*l; R[i:i+len(x)] += x*g*r; wetL[i:i+len(x)] += x*g*l*wet; wetR[i:i+len(x)] += x*g*r*wet
t_ = lambda d: np.arange(int(SR * d)) / SR
def env(n, a, r): e = np.ones(n); a, r = int(a*SR), int(r*SR); e[:a] = np.sin(np.linspace(0, np.pi/2, a))**2; e[-r:] *= np.cos(np.linspace(0, np.pi/2, r))**2; return e
def band(x, lo, hi):
    X = np.fft.rfft(x); q = np.fft.rfftfreq(len(x), 1/SR); X *= 1/(1+(lo/np.maximum(q,1))**4) * 1/(1+(q/hi)**4); return np.fft.irfft(X, len(x))
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
def pad(ms, at, d, g):
    t = t_(d)
    for k, m in enumerate(ms):
        for det, pan in ((-.06, -.7), (.05, .7), (0, 0)):
            f = hz(m + det); x = sum(np.sin(2*np.pi*f*h*t + rng.uniform(0, 6)) / h**2.1 for h in range(1, 6))
            x *= 1 + .12*np.sin(2*np.pi*(.11+.03*k)*t + k); put(x*env(len(t), min(2, d*.4), min(2.4, d*.45)), at, g/len(ms)/3, pan, .7)
def key(m, at, g=.1, pan=0):  # soft felt piano
    t = t_(4.5); f = hz(m); x = sum(np.sin(2*np.pi*f*h*np.sqrt(1+.0004*h*h)*t) * np.exp(-t*(1.0+.75*h)) / h**1.5 for h in range(1, 9))
    x += band(rng.normal(size=len(t)), 300, 1600) * np.exp(-t*60) * .25; x *= np.minimum(1, t/.004); put(x, at, g, pan, .6)
def hit(at, g=.6):
    t = t_(3.5); ph = 2*np.pi*np.cumsum(36 + 52*np.exp(-t*9))/SR
    put(np.sin(ph)*np.exp(-t*1.5)*np.minimum(1, t/.003), at, g, 0, .25); put(band(rng.normal(size=len(t)), 60, 500)*np.exp(-t*6), at, g*.5, 0, .7)
def air(at, d, g=.06, pan=0):
    n = int(SR*d); x = rng.normal(size=n); w = np.sin(np.linspace(0, np.pi, n))**3; a, b = band(x, 250, 900), band(x, 900, 3200); u = np.sin(np.linspace(0, np.pi, n)); put((a*(1-u*.6)+b*u*.6)*w, at, g, pan, .5)
# ghee falling into steel: soft broadband plus small rising bubbles, cut dead at the freeze
t = t_(6.9); m = 1 + .25*band(rng.normal(size=len(t)), 1, 7)*12
x = band(rng.normal(size=len(t)), 350, 2100)*.10*m
for _ in range(260):
    i = rng.integers(0, len(t)-4000); q = np.arange(3600)/SR; f = rng.uniform(420, 1300)
    x[i:i+3600] += np.sin(2*np.pi*(f*q + f*3.2*q*q))*np.exp(-q*90)*rng.uniform(.02, .11)
x *= np.minimum(1, t/2.2); x[-240:] *= np.linspace(1, 0, 240); put(x, .1, .62, .05, .25)
room = band(rng.normal(size=int(SR*14)), 40, 220); put(room*env(len(room), 2, 2), 0, .05, 0, 0)
hit(7.0, .85)
pad([38, 45], 7.6, 7.2, .16)
# D major, 72 bpm, opens when the recipe starts
B = 60/72*4
CH = [[50,57,62,66,69],[47,54,62,66,71],[43,50,59,62,69],[45,52,61,64,69]]
at = 14.3; i = 0
while at < 68:
    c = CH[i % 4]; calm = 30.4 < at + .5 < 33
    pad(c, at - .5, B + 1.8, .30 if at < 53 else .25)
    if at > 15:
        for j, k in enumerate([1, 3, 2, 4, 3, 2, 4, 3]):
            if calm and j % 2: continue
            key(c[k] + 12, at + j*B/8 + rng.uniform(-.008, .008), (.058 if j % 4 == 0 else .036), np.sin(j*1.7)*.5)
        key(c[0], at, .085)
    at += B; i += 1
for c_, a_, d_ in (([43,50,59,62,69],68.6,4.4),([45,52,61,64,69],72.0,3.0),([38,50,57,62,66,69],73.7,5)): pad(c_, a_, d_, .30)
for k, a_ in ((62,73.7),(66,73.95),(69,74.2),(74,74.5),(50,73.7)): key(k, a_, .08)
for a_ in (14.2, 55.4, 60.0, 63.7): air(a_, 1.7, .05, -.2)
for k in (16.5, 19.4, 22.3, 25.2): air(k+.75, 1.1, .035, .3); key(86, k+2.0, .022, .4)
hit(30.85, .34); hit(73.7, .3)
key(81, 38.4, .03, .2); key(78, 47.0, .03, .3); key(83, 50.0, .035, 0)
# hall
n = int(SR*3.2); tt = np.arange(n)/SR
def rv(x):
    ir = band(rng.normal(size=n), 160, 4200)*np.exp(-tt*2.0)*np.minimum(1, tt/.02); ir /= np.sqrt((ir**2).sum()); m_ = len(x)+n
    return np.fft.irfft(np.fft.rfft(x, m_)*np.fft.rfft(ir, m_), m_)[:len(x)]
out = np.stack([L + rv(wetL)*.6, R + rv(wetR)*.6])[:, :N]
# make room for the voice
duck = np.ones(N)
import re, subprocess
for k, a_ in re.findall(r"\[(\d), ([\d.]+)\]", open("src/index.jsx").read().split("VO = ")[1].split(";")[0]):
    d_ = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",f"public/vo/{k}.mp3"]))
    a, b = int(float(a_)*SR), int((float(a_)+d_)*SR); duck[a:b] = .52
w = int(.35*SR); c = np.cumsum(np.r_[np.ones(w), duck, np.ones(w)]); duck = ((c[w:] - c[:-w])/w)[w//2:w//2+N]
out *= duck; out[:, -int(1.6*SR):] *= np.cos(np.linspace(0, np.pi/2, int(1.6*SR)))
out = np.tanh(out/np.abs(out).max()*1.15)*.62
f = wave.open("public/score.wav", "wb"); f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes((out.T*32767).astype("<i2").tobytes()); f.close()
