"""Version 2 track and sound mix, 120 BPM, cut to the film. uv run --with numpy score2.py [track.wav]"""
import numpy as np, wave, subprocess, re, sys
SR, D = 48000, 57.5; N = int(SR*D); P = SR*6; rng = np.random.default_rng(11); B = .5
bus = {k: np.zeros((2, N+P)) for k in ("drum", "bass", "mel", "pad", "fx")}; send = np.zeros((2, N+P))
t_ = lambda d: np.arange(int(SR*d))/SR
hz = lambda m: 440*2**((m-69)/12)
def put(b, x, at, g=1., pan=0., wet=.1):
    i = int(round(at*SR)); 
    if i < 0 or i >= N+P: return
    x = x[:N+P-i]; st = np.stack([x*np.cos((pan+1)*np.pi/4), x*np.sin((pan+1)*np.pi/4)])*g; bus[b][:, i:i+len(x)] += st; send[:, i:i+len(x)] += st*wet
def band(x, lo, hi, o=4):
    X = np.fft.rfft(x); q = np.fft.rfftfreq(len(x), 1/SR); return np.fft.irfft(X/(1+(lo/np.maximum(q, 1))**o)/(1+(q/hi)**o), len(x))
noise = lambda d: rng.normal(size=int(SR*d))
# ---- sounds
t = t_(.42); KICK = np.tanh(2.2*np.sin(2*np.pi*np.cumsum(46+150*np.exp(-t*38))/SR)*np.exp(-t*8.5))*.9; KICK[:90] += noise(.1)[:90]*.25*np.linspace(1, 0, 90)
t = t_(.28); CLAP = band(noise(.28), 900, 6500)*sum(np.where(t >= d, np.exp(-(t-d)*(75 if d < .02 else 22)), 0) for d in (0, .010, .021)); CLAP /= np.abs(CLAP).max()
t = t_(.06); SH = band(noise(.06), 6000, 15000)*np.exp(-t*75); SH /= np.abs(SH).max()
def na(g=1, f=392):
    t = t_(.5); x = np.sin(2*np.pi*f*t)*np.exp(-t*11)+.55*np.sin(2*np.pi*f*2.0*t)*np.exp(-t*15)+.35*np.sin(2*np.pi*f*3.01*t)*np.exp(-t*22); return g*(x+band(noise(.5), 1500, 7000)*np.exp(-t*170)*1.5)*.6
def ge(g=1, b=1):
    t = t_(.6); f = 78+b*42*np.minimum(1, t/.16)**.7; return g*np.tanh(1.8*np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*6.5)+.3*band(noise(.6), 150, 900)*np.exp(-t*70))
def te(g=1): t = t_(.09); return g*band(noise(.09), 700, 3200)*np.exp(-t*65)*1.3
def santoor(m, at, g=.2, pan=0., wet=.45):
    t = t_(1.7); f = hz(m); x = sum(a*np.sin(2*np.pi*f*h*(1+.0007*h*h)*t+rng.uniform(0, 6))*np.exp(-t*(2.6+1.5*h)) for h, a in ((1, 1), (2, .62), (3, .45), (4, .22), (5, .2), (7, .1)))
    x += np.sin(2*np.pi*f*1.004*t)*np.exp(-t*3.2)*.6; x += band(noise(1.7), 2500, 9000)*np.exp(-t*240)*.8; put("mel", x*np.minimum(1, t/.0012), at, g*.42, pan, wet)
def bass(m, at, d, g=.5):
    t = t_(d); f = hz(m); x = np.sin(2*np.pi*f*t)+.5*np.sin(4*np.pi*f*t)+.28*np.sin(6*np.pi*f*t); put("bass", np.tanh(1.5*x)*np.minimum(1, t/.004)*np.minimum(1, (d-t)/.03)*np.exp(-t*1.4), at, g, 0, 0)
def saw(f, t, n=14): return sum(np.sin(2*np.pi*f*h*t+h)/h**1.15 for h in range(1, n))
def stab(ch, at, g=.2, d=.34):
    t = t_(d); 
    for i, m in enumerate(ch):
        for dt, p in ((-.07, -.6), (.07, .6)): put("pad", band(saw(hz(m+dt), t), 120, 3600)*np.minimum(1, t/.006)*np.exp(-t*7), at, g/len(ch), p, .3)
def pad(ch, at, d, g=.14):
    t = t_(d); e = np.minimum(1, t/.25)*np.minimum(1, (d-t)/.3)
    for m in ch:
        for dt, p in ((-.08, -.8), (.07, .8)): put("pad", band(saw(hz(m+dt), t, 9), 150, 1700)*e, at, g/len(ch), p, .4)
def boom(at, g=.9): t = t_(3.2); put("fx", np.tanh(1.6*np.sin(2*np.pi*np.cumsum(33+60*np.exp(-t*8))/SR)*np.exp(-t*1.5)), at, g, 0, .25); put("fx", band(noise(3.2), 80, 2600)*np.exp(-t*7)*.5, at, g, 0, .8)
def crash(at, g=.12): t = t_(2.6); put("fx", band(noise(2.6), 3800, 15000)*np.exp(-t*2.1), at, g, 0, .5)
def riser(at, d, g=.12):
    n = int(SR*d); u = np.linspace(0, 1, n); x = rng.normal(size=n); put("fx", (band(x, 400, 1800)*(1-u)+band(x, 2500, 9000)*u)*u**2.2, at, g, 0, .3)
def whoosh(at, d=.7, g=.11):
    n = int(SR*d); u = np.linspace(0, 1, n); x = rng.normal(size=n); put("fx", band(x, 350, 4200)*np.sin(np.pi*u)**3, at-d*.5, g, -.2, .4)
CH = [(38, [62, 66, 69, 74]), (35, [62, 66, 71, 74]), (31, [62, 67, 71, 74]), (33, [61, 64, 69, 76])]
HOOK = [[(0, 86), (1.5, 81), (3, 78), (4, 81), (6, 83), (7, 81), (8, 78), (10, 76), (11, 78), (12, 74), (14, 76)],
        [(0, 78), (1.5, 81), (3, 83), (4, 86), (6, 83), (7, 81), (8, 83), (10, 78), (12, 81), (13, 78), (14, 76)],
        [(0, 79), (1.5, 83), (3, 86), (4, 88), (6, 86), (7, 83), (8, 86), (10, 83), (11, 81), (12, 79), (14, 78)],
        [(0, 81), (1.5, 85), (3, 88), (4, 90), (6, 88), (7, 85), (8, 88), (10, 85), (11, 88), (12, 90), (13, 88), (14, 85)]]
def tabla(at, lvl=1., busy=1):
    for s8, (b, n) in enumerate([(1, 1), (1, 0), (0, 1), (0, .5), (0, 1), (0, 0), (1, .7), (0, 1)]):
        x = at+s8*B/2
        if b: put("drum", ge(.55*lvl, 1 if s8 == 6 else .5), x, 1, -.15, .08)
        if n: put("drum", na(.34*lvl*n), x, 1, .22, .16)
    if busy:
        for k in (3, 5, 7, 11, 13, 14, 15): put("drum", te(.2*lvl*rng.uniform(.7, 1)), at+k*B/4, 1, rng.uniform(-.3, .4), .08)
def bar(i, at, kick=1, hook=1, st=1, top=1):
    r, c = CH[i % 4]
    for b in range(4):
        if kick: put("drum", KICK, at+b*B, .72, 0, 0)
        if top and b % 2: put("drum", CLAP, at+b*B, .34, 0, .22)
    if top:
        for k in range(16): put("drum", SH, at+k*B/4, (.13 if k % 4 == 2 else .06), .35 if k % 2 else -.35, .04)
    tabla(at, .95)
    for p in (0, .75, 1.5, 2.25, 2.5, 3.25): bass(r+(12 if p in (.75, 3.25) else 0), at+p*B*1.0, B*.62, .40)
    pad(c, at, 2.05, .10)
    if st:
        for p in (0, 1.5, 3): stab(c, at+p*B, .24)
    if hook:
        for p, m in HOOK[i % 4]:
            santoor(m, at+p*B/4, .26 if hook == 1 else .34, -.25 if int(p) % 2 else .2)
            if hook == 2: santoor(m-12, at+p*B/4, .15, .5)
def fill(at):
    for k in range(8): put("drum", na(.2+.04*k, 392 if k % 3 else 440), at+k*B/4, 1, .4-.1*k, .2)
def run():
    for i in range(4): tabla(i*2.0 if i < 3 else 99, .62+.13*i, i > 0)
    for k in range(8, 24): put("drum", SH, k*B/2, .05+.004*k, .3 if k % 2 else -.3, .04)
    for at, m in ((2, 74), (2.75, 78), (3.5, 81), (4, 83), (4.75, 81), (5.5, 86)): santoor(m, at, .2, .2)
    for k in range(16): put("drum", na(.12+.02*k), 6+k*B/4, 1, (-1)**k*.3, .15)
    riser(5.6, 2.35, .16); boom(8.0, .95); santoor(62, 8.9, .3, 0, .9); santoor(69, 10.0, .22, .3, .9); riser(10.6, 1.38, .13)
    crash(12); boom(12, .4); k = 0
    for i in range(5): bar(i, 12+2*i, hook=1 if i else 2)
    fill(21); boom(22, .7); crash(22); stab(CH[0][1], 22, .5, .9); santoor(86, 22, .4, 0, .9); santoor(81, 22.5, .25, .3, .9); santoor(78, 23, .25, -.3, .9); tabla(22, .8, 0); fill(23.5)
    for i in range(4): bar(i, 24.5+2*i, hook=0 if i in (1, 2) else 1, st=1)      # app: hook makes room for the voice
    for i in range(4): bar(i, 32.5+2*i, hook=0, st=i == 3, top=i > 0)             # ask dadi: lighter
    santoor(86, 39.5, .34, 0, .9); santoor(90, 39.65, .3, .2, .9)
    for i in range(7): bar(i, 40.5+2*i, hook=1 if i in (2, 6) else 0)
    crash(40.5); fill(53.5); boom(54.8, .35)
    c = CH[2][1]; pad(c, 55, 2.1, .15); pad(CH[3][1], 57, 1.8, .15); tabla(55, .45, 0); tabla(57, .55, 0)   # she thinks about it
    for at, m in ((55.2, 79), (56.2, 83), (57.2, 81), (58.0, 85)): santoor(m, at, .22, .2, .9)
    riser(57.2, 1.4, .12); crash(58.6); fill(58.1)
    for i in range(3): bar(i, 58.6+2*i, hook=2)                                     # and she smiles
    boom(64.6, .9); crash(64.6, .16); stab(CH[0][1]+[86], 64.6, .55, 1.6); pad(CH[0][1], 64.6, 3.4, .16)
    for k, m in enumerate((74, 78, 81, 86, 90)): santoor(m, 64.6+k*.045, .32, -.4+.2*k, .95)
    for a in (12.1, 14.9, 16.9, 18.9, 24.7, 32.7, 42.9, 47.6, 51.3, 55.2, 61.5): whoosh(a+.1)
run()
env = np.ones(N+P)                                                                     # pads and bass breathe with the kick
for a0, n in ((12, 20), (24.5, 16), (32.5, 16), (40.5, 28), (58.6, 12)):
    for b in range(n): i = int((a0+b*B)*SR); m = max(0, min(int(.3*SR), N+P-i)); env[i:i+m] = np.minimum(env[i:i+m], .35+.65*np.linspace(0, 1, m)**.7)
for k in ("pad", "bass"): bus[k] *= env
n = int(SR*1.9); tt = np.arange(n)/SR
def rv(x, s): r = np.random.default_rng(s); ir = band(r.normal(size=n), 260, 7000)*np.exp(-tt*3.4); ir /= np.sqrt((ir**2).sum()); m = len(x)+n; return np.fft.irfft(np.fft.rfft(x, m)*np.fft.rfft(ir, m), m)[:len(x)]
mus = bus["drum"]*.95+bus["bass"]*.62+bus["mel"]*1.05+bus["pad"]*.8+bus["fx"]*.8+np.stack([rv(send[0], 1), rv(send[1], 2)])*.38; mus = mus[:, :N]
def load(p, ss=0, d=None): 
    r = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", str(ss)]+(["-t", str(d)] if d else [])+["-i", p, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"]); return np.frombuffer(r, "<f4").reshape(-1, 2).T.astype(float)
CFG = [float(v) for v in (sys.argv[3] if len(sys.argv) > 3 else "0.952381,16,20,64,70,111,117,158,165").split(",")]   # tempo change, then where to look for each drop and the last hit
if len(sys.argv) > 1:   # cut a finished track to the film instead: stretched to 120 BPM, joined on the beat
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", sys.argv[1], "-af", f"atempo={CFG[0]}", "-ar", str(SR), "out/t120.wav"]); x = load("out/t120.wav")
    m = x.mean(0); H = 480; lo = band(m, 30, 130); e = np.array([np.sqrt((lo[i:i+H]**2).mean()) for i in range(0, len(lo)-H, H)]); o = np.maximum(0, np.diff(e)); fr = SR/H
    ph = np.arange(0, .5, .005); P0 = ph[np.argmax([np.interp(np.arange(p_, 150, .5)*fr, np.arange(len(o)), o).sum() for p_ in ph])]
    g = np.arange(P0, len(m)/SR-3, .5); en = lambda a, b: np.sqrt((m[int(a*SR):int(b*SR)]**2).mean())
    def drop(a, b): c = [t for t in g if a < t < b]; return max(c, key=lambda t: en(t, t+1.5)-en(max(0, t-1), t))
    d1, d2, d3 = drop(*CFG[1:3]), drop(*CFG[3:5]), drop(*CFG[5:7]); c = [t for t in g if CFG[7] < t < CFG[8]]; last = max(c, key=lambda t: en(t, t+.12)/(en(t+.8, t+1.6)+.02)); print("beat", P0, "drops", d1, d2, d3, "last hit", last)
    mus = np.zeros((2, N))
    def seg(src, at, d, fi=.006, fo=.02, gain=1):
        i, j, n_ = int(round(src*SR)), int(round(at*SR)), int(d*SR); y = x[:, max(i, 0):i+n_].copy(); j += max(-i, 0); y = y[:, :N-j]; a_, b_ = int(fi*SR), int(fo*SR); y[:, :a_] *= np.linspace(0, 1, a_); y[:, -b_:] *= np.linspace(1, 0, b_); mus[:, j:j+y.shape[1]] += y*gain
    seg(d1-6, 0, 6, .05, .03, 1.15); seg(d1, 6, 25.5); seg(d2, 31.5, 14.5, .006, .3); seg(d3-3.5, 46, 3.5, .15, .02); seg(last-4, 49.5, 8)
    for k in bus: bus[k][:] = 0
    send[:] = 0; riser(4.6, 1.38, .12); boom(6, .4); boom(16, .5); crash(16, .1); boom(53.5, .15)
    for a_ in (2, 4, 6.1, 16.1, 18.6, 20.95, 23.1, 25.9, 31.9, 34.3, 39.2, 42.7, 46.5, 52.5): whoosh(a_+.1, .7, .11 if a_ in (6.1, 16.1, 25.9, 31.9) else .06)
    mus = mus/np.sqrt((mus[:, 6*SR:16*SR]**2).mean())*.2+(bus["fx"]+np.stack([rv(send[0], 1), rv(send[1], 2)])*.38)[:, :N]*.8
mus = mus/np.sqrt((mus[:, 12*SR:22*SR]**2).mean())*.115
for p, ss, d, at, g in (("public/dadi/pour.mp4", .5, 2, 0, .5), ("public/dadi/milk2.mp4", 3.3, 2, 20.95, .3), ("public/dadi/milk2.mp4", 3.3, 2, 2, .4)):
    x = load(p, ss, d); w = int(.12*SR); x[:, :w] *= np.linspace(0, 1, w); x[:, -w:] *= np.linspace(1, 0, w); x *= .05/(np.sqrt((x**2).mean())+1e-6); i = int(at*SR); mus[:, i:i+x.shape[1]] += np.clip(x, -.4, .4)*g
vo, duck = np.zeros((2, N)), np.ones(N)
src = open("src/index.jsx").read().split("VO = ")[1].split(";")[0]
for k, at in re.findall(r'\["(\w+)", ([\d.]+)\]', src):
    x = load(f"public/vo3/{k}.wav"); i = int(float(at)*SR); x = x[:, :N-i]; vo[:, i:i+x.shape[1]] += x*1.0; duck[i:i+x.shape[1]] = .32 if k == "n7" else .21
    print(k, at, round(float(at)+x.shape[1]/SR, 2))
w = int(.5*SR); c = np.cumsum(np.r_[np.full(w, 1), duck, np.full(w, 1)]); duck = ((c[w:]-c[:-w])/w)[w//2:w//2+N]
out = mus*duck+vo*.95; out[:, -int(1.2*SR):] *= np.linspace(1, 0, int(1.2*SR)); out = np.tanh(out*1.25)/1.1; out *= min(1, .93/np.abs(out).max())
f = wave.open(sys.argv[2] if len(sys.argv) > 2 else "out/mix2.wav", "wb"); f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes((np.clip(out, -1, 1).T*32767).astype("<i2").tobytes()); f.close()
