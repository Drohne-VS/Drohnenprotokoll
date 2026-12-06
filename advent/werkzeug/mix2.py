"""Kapitel-Mix: Klavier + Flächen (eigene Komposition), natürliche Geräusche, Hall.
Aufruf: python3 mix2.py stimme.m4a cues.json ausgabe.mp3
cues.json: {"bells":[[start,ende],...],"wind":[[start,ende]],"thud":[t,...],"thump":[t,...],"whoosh":[t,...]}  (Zeiten relativ zur Stimme)
"""
import numpy as np, subprocess, sys, json
from scipy.signal import butter, sosfilt, fftconvolve

SR = 44100
rng = np.random.default_rng(11)

def load(p):
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', p, '-af', 'loudnorm=I=-18:TP=-2:LRA=9',
                          '-f', 's16le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768

def mtof(m): return 440 * 2 ** ((m - 69) / 12)
def bp(x, lo, hi, order=2): return sosfilt(butter(order, [lo, hi], btype='band', fs=SR, output='sos'), x)
def lp(x, f, order=2): return sosfilt(butter(order, f, btype='low', fs=SR, output='sos'), x)
def hp(x, f, order=2): return sosfilt(butter(order, f, btype='high', fs=SR, output='sos'), x)

class Track:
    def __init__(s, dur): s.b = np.zeros((2, int(SR * dur)))
    def add(s, sig, t, pan=0.0, gain=1.0):
        i = max(0, int(t * SR))
        if i >= s.b.shape[1]: return
        sig = sig[:s.b.shape[1] - i]
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        if sig.ndim == 1: s.b[0, i:i + len(sig)] += sig * l * gain * 1.41; s.b[1, i:i + len(sig)] += sig * r * gain * 1.41
        else: s.b[:, i:i + sig.shape[1]] += sig * gain

def reverb(st, seconds=2.4, wet=.3, tone=5000):
    n = int(SR * seconds); t = np.arange(n) / SR
    out = np.zeros_like(st)
    for ch in range(2):
        ir = rng.standard_normal(n) * np.exp(-t * 6.9 / seconds)
        ir = lp(ir, tone); ir[:int(SR * .012)] = 0
        for d, a in [(.013, .5), (.021, .35), (.034, .28), (.047, .2)]:
            ir[int(d * SR * (1 + .07 * ch))] += a
        ir /= np.sqrt((ir ** 2).sum())
        out[ch] = fftconvolve(st[ch], ir)[:st.shape[1]]
    return st * (1 - wet) + out * wet * 1.6

# ---------- Instrumente ----------
def piano(m, dur=4.0, vel=.6):
    n = int(SR * dur); t = np.arange(n) / SR; f0 = mtof(m); B = 0.00035; s = np.zeros(n)
    for k in range(1, 13):
        fk = k * f0 * np.sqrt(1 + B * k * k)
        if fk > 14000: break
        a = (1 / k ** 1.25) * (0.6 + 0.4 * vel)
        dec = 0.7 + 0.55 * k + f0 / 900
        for det in (-.0006, .0006):
            s += a * np.sin(2 * np.pi * fk * (1 + det) * t + rng.uniform(0, 6)) * np.exp(-t * dec)
    s += 0.15 * lp(rng.standard_normal(n), 2500 + 3000 * vel) * np.exp(-t * 90)  # Hammer
    s *= np.minimum(1, t / .003) * vel
    s *= np.minimum(1, (dur - t) / .4)
    return lp(s, 3500 + 5000 * vel) * .22

def pad(notes, dur, att=1.6, rel=2.0):
    n = int(SR * dur); t = np.arange(n) / SR; s = np.zeros(n)
    for m in notes:
        f0 = mtof(m)
        for det in (-.004, 0, .0035):
            for k in range(1, 9):
                s += (1 / k) * np.sin(2 * np.pi * f0 * k * (1 + det) * t + rng.uniform(0, 6))
    s = lp(s, 1400); env = np.minimum(1, t / att) * np.minimum(1, np.maximum(0, (dur - t)) / rel)
    return s * env * .02

def sleigh_shake(intensity=1.0):
    """Eine Schüttelbewegung: viele kleine, ungleich gestimmte Schellen + Kontaktgeräusch."""
    n = int(SR * .6); out = np.zeros(n); t = np.arange(n) / SR
    for _ in range(int(9 + 8 * intensity)):
        f0 = rng.uniform(2300, 4800); o = int(rng.uniform(0, .045) * SR)
        tt = t[:n - o]; dec = rng.uniform(18, 45); s = np.zeros_like(tt)
        for ratio, a in [(1, 1), (1.47, .6), (2.09, .45), (2.56, .3), (3.3, .2)]:
            s += a * np.sin(2 * np.pi * f0 * ratio * rng.uniform(.995, 1.005) * tt + rng.uniform(0, 6)) * np.exp(-tt * dec * (1 + .3 * ratio))
        click = hp(rng.standard_normal(len(tt)), 5000) * np.exp(-tt * 600) * .8
        out[o:] += (s + click) * rng.uniform(.3, 1)
    return hp(out, 1800) * .03 * intensity

def sleigh(dur, approach=True):
    """Schlitten mit Glöckchen im Trab-Rhythmus, nähert sich an."""
    tr = Track(dur + 1); t = 0.0; beat = .3
    while t < dur:
        prog = t / dur
        env = (prog ** 1.4 if approach else min(1, (t + .1) / 3)) * min(1, (dur - t) / (2.5 if approach else 5))
        for off, acc in [(0, 1), (beat * .5, .55)]:
            if t + off < dur: tr.add(sleigh_shake(.5 + .5 * acc), t + off + rng.uniform(-.012, .012),
                                     pan=-.5 + .9 * prog, gain=env * acc)
        t += beat
    return tr.b

def wind(dur):
    n = int(SR * dur); t = np.arange(n) / SR; out = np.zeros((2, n))
    for ch in range(2):
        g = np.interp(t, np.linspace(0, dur, int(dur * 1.3) + 2), rng.uniform(.25, 1, int(dur * 1.3) + 2))
        g = lp(g, 1.0, 1)
        low = bp(rng.standard_normal(n), 180, 900) * g
        high = bp(rng.standard_normal(n), 900, 2800) * (g ** 2) * .35
        out[ch] = low + high
    fade = np.minimum(1, np.minimum(t / 4, (dur - t) / 3))
    return out / np.abs(out).max() * fade * .1

def thud(size=1.0):
    n = int(SR * 1.4); t = np.arange(n) / SR
    s = lp(rng.standard_normal(n), 260) * np.exp(-t * 7) * 3 + np.sin(2 * np.pi * 52 * t) * np.exp(-t * 6) * .8
    s += bp(rng.standard_normal(n), 400, 1600) * np.exp(-t * 18) * .25   # Stoff / Watte
    s *= np.minimum(1, t / .006)
    return s / np.abs(s).max() * .35 * size

def knock():
    n = int(SR * .5); t = np.arange(n) / SR; out = np.zeros(n)
    for o in (0, .17):
        i = int(o * SR); tt = t[:n - i]
        s = np.sin(2 * np.pi * 380 * tt) * np.exp(-tt * 35) + .6 * np.sin(2 * np.pi * 910 * tt) * np.exp(-tt * 60)
        s += bp(rng.standard_normal(len(tt)), 1500, 5000) * np.exp(-tt * 300) * .5
        out[i:] += s
    return out / np.abs(out).max() * .25

def crackle(dur, dens=6):
    n = int(SR * dur); out = np.zeros(n); tt = np.arange(int(SR * .03)) / SR
    for _ in range(int(dur * dens)):
        i = rng.integers(0, max(1, n - len(tt)))
        s = bp(rng.standard_normal(len(tt)), rng.uniform(1500, 3500), 9000) * np.exp(-tt * rng.uniform(150, 400)) * rng.uniform(.2, 1)
        out[i:i + len(tt)] += s
    rumble = lp(rng.standard_normal(n), 180) * .15
    t2 = np.arange(n) / SR; fade = np.minimum(1, np.minimum(t2 / 3, (dur - t2) / 3))
    return (out + rumble) * fade * .12

def drops(dur, count=5):
    n = int(SR * dur); out = np.zeros(n); tt = np.arange(int(SR * .08)) / SR
    for k in range(count):
        i = int((k + rng.uniform(0, .6)) / count * (n - len(tt)))
        f = rng.uniform(700, 1100) * np.exp(tt * 9)
        s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 55)
        out[i:i + len(tt)] += s * rng.uniform(.5, 1)
    return out * .12

def sewing(dur, amp=.1):
    n = int(SR * dur); t = np.arange(n) / SR; out = np.zeros(n)
    tt = np.arange(int(SR * .025)) / SR
    tick = bp(rng.standard_normal(len(tt)), 1200, 6000) * np.exp(-tt * 250)
    run = 0.0
    while run < dur - .1:  # Nähmaschinen laufen in Schüben
        burst = rng.uniform(1.2, 3.5); rate = rng.uniform(11, 15)
        k = 0
        while k / rate < burst and run + k / rate < dur - .05:
            i = int((run + k / rate) * SR); out[i:i + len(tt)] += tick * rng.uniform(.6, 1); k += 1
        run += burst + rng.uniform(.3, 1.2)
    motor = bp(rng.standard_normal(n), 90, 300) * .25 * (np.abs(out) > 0).astype(float).cumsum().clip(0, 1)
    fade = np.minimum(1, np.minimum(t / 2, (dur - t) / 2.5))
    return (out + lp(motor, 400)) * fade * amp

def growl(dur=1.6):
    n = int(SR * dur); t = np.arange(n) / SR
    f = 85 + 25 * np.sin(2 * np.pi * 1.3 * t) + 10 * np.sin(2 * np.pi * 4.7 * t)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * t))
    s += lp(rng.standard_normal(n), 250) * .8 * (0.5 + 0.5 * np.sin(2 * np.pi * 9 * t))
    env = np.sin(np.pi * t / dur) ** 1.2
    return s / np.abs(s).max() * env * .35

def hammer(count=3):
    out = np.zeros(int(SR * (count * .42 + .4)))
    for k in range(count):
        i = int(k * rng.uniform(.36, .46) * SR); tt = np.arange(int(SR * .25)) / SR
        s = np.sin(2 * np.pi * 620 * tt) * np.exp(-tt * 45) + .5 * np.sin(2 * np.pi * 1730 * tt) * np.exp(-tt * 70)
        s += bp(rng.standard_normal(len(tt)), 2000, 7000) * np.exp(-tt * 400) * .7
        out[i:i + len(tt)] += s
    return out / np.abs(out).max() * .25

def busy(n=3):
    out = np.zeros(int(SR * (n * .96)))
    for k in range(n):
        i = int(k * .96 * SR); tt = np.arange(int(SR * .48)) / SR
        out[i:i + len(tt)] += np.sin(2 * np.pi * 425 * tt) * np.minimum(1, np.minimum(tt / .01, (.48 - tt) / .01))
    return bp(out, 300, 3400) * .08

def handbell(n=5):
    out = np.zeros(int(SR * (n * .32 + 1.5)))
    for k in range(n):
        i = int(k * .32 * SR); tt = np.arange(int(SR * 1.4)) / SR; f = 1180 * rng.uniform(.995, 1.005)
        s = sum(a * np.sin(2 * np.pi * f * r * tt) * np.exp(-tt * d) for r, a, d in [(1, 1, 3), (2.0, .5, 5), (2.76, .35, 7), (5.4, .2, 12)])
        out[i:i + len(tt)] += s * (1 if k % 2 == 0 else .7)
    return out / np.abs(out).max() * .12

def whoosh(dur=2.8, f_start=2600, f_end=180):
    n = int(SR * dur); t = np.arange(n) / SR; x = rng.standard_normal(n); out = np.zeros(n)
    blk = 1024; zi = None
    for i in range(0, n, blk):
        fc = f_start * (f_end / f_start) ** (i / n)
        sos = butter(2, [fc * .6, min(fc * 1.6, 20000)], btype='band', fs=SR, output='sos')
        if zi is None: zi = np.zeros((sos.shape[0], 2))
        out[i:i + blk], zi = sosfilt(sos, x[i:i + blk], zi=zi)
    env = np.sin(np.pi * np.minimum(1, t / dur)) ** 1.5
    st = np.vstack([out * env * (1 - t / dur * .7), out * env * (.3 + t / dur * .7)])
    return st / np.abs(st).max() * .2

# ---------- Musik (eigene Komposition, D-Dur, I-vi-IV-V) ----------
BPM = 76; BEAT = 60 / BPM; BAR = 4 * BEAT
CHORDS = [[50, 62, 66, 69], [47, 59, 62, 66], [43, 59, 62, 67], [45, 57, 61, 64]]  # D, Hm, G, A
MELODY = [  # (Takt, Schlag, MIDI, Länge in Schlägen)
    (0, 0, 78, 1), (0, 1, 81, 1), (0, 2, 78, 1), (0, 3, 76, 1),
    (1, 0, 74, 1.5), (1, 1.5, 78, .5), (1, 2, 71, 2),
    (2, 0, 79, 1), (2, 1, 78, 1), (2, 2, 76, 1), (2, 3, 74, 1),
    (3, 0, 76, 2), (3, 2, 73, 2)]

def music_bar(tr, bar, t0, gain, arp=True, mel=False, bells=False):
    ch = CHORDS[bar % 4]
    tr.add(pad(ch[1:], BAR + 2.2), t0, pan=0, gain=gain)
    tr.add(piano(ch[0] - 12 if ch[0] > 45 else ch[0], 4.5, .45), t0, pan=-.2, gain=gain)
    if arp:
        seq = [ch[1], ch[2], ch[3], ch[2] + 12, ch[3], ch[2], ch[1] + 12, ch[3]]
        for i, m in enumerate(seq):
            tr.add(piano(m, 3.0, .32 + .06 * (i % 2 == 0)), t0 + i * BEAT / 2 + rng.uniform(0, .012), pan=(m - 66) / 20, gain=gain)
    else:
        for m in ch[1:]: tr.add(piano(m, 4.0, .3), t0 + rng.uniform(0, .02), pan=(m - 66) / 20, gain=gain)
    if mel:
        for b, beat, m, ln in MELODY:
            if b == bar % 4: tr.add(piano(m, ln * BEAT + 2, .62), t0 + beat * BEAT, pan=.15, gain=gain)
    if bells:
        for beat in (1, 3): tr.add(sleigh_shake(.45), t0 + beat * BEAT, pan=.35, gain=gain * .9)

# ---------- Mischung ----------
voice_path, cues_path, out_path = sys.argv[1:4]
cues = json.load(open(cues_path))
voice = load(voice_path); VD = len(voice) / SR
INTRO_BARS = 3; INTRO = INTRO_BARS * BAR
voice_bars = int(np.ceil((VD + .6) / BAR))
OUT_START = (INTRO_BARS + voice_bars) * BAR
TOTAL = OUT_START + 4 * BAR + 5
mus, sfx = Track(TOTAL), Track(TOTAL)

for b in range(INTRO_BARS):  # Intro
    music_bar(mus, b, b * BAR, 1.0, arp=True, mel=True, bells=b > 0)
for b in range(INTRO_BARS, INTRO_BARS + voice_bars):  # leiser Teppich unter der Stimme
    music_bar(mus, b, b * BAR, .2, arp=False)
for i in range(4):  # Outro
    b = INTRO_BARS + voice_bars + i
    music_bar(mus, i, b * BAR, 1.0 * min(1, (i + 1) / 2), arp=True, mel=True, bells=i in (1, 2))
mus.add(piano(62, 7, .5), OUT_START + 4 * BAR); mus.add(piano(74, 7, .4), OUT_START + 4 * BAR, pan=.2)
mus.add(pad([62, 66, 69], 6, 1, 3), OUT_START + 4 * BAR)

V = INTRO
for b in cues.get('bells', []): sfx.add(sleigh(b[1] - b[0], approach=len(b) < 3), V + b[0], gain=1.5 if len(b) < 3 else 1.1)
for a, e in cues.get('wind', []): sfx.add(wind(e - a), V + a, gain=2.6)
for t in cues.get('thud', []): sfx.add(thud(1.0), V + t, pan=-.1, gain=1.5)
for t in cues.get('thump', []): sfx.add(thud(.55), V + t, pan=.2, gain=1.5)
for a, e in cues.get('crackle', []): sfx.add(crackle(e - a), V + a, pan=-.3, gain=3.0)
for a, e in cues.get('drops', []): sfx.add(drops(e - a), V + a, pan=.2, gain=2.6)
for a, e, g in cues.get('sewing', []): sfx.add(sewing(e - a), V + a, pan=.25, gain=g)
for t in cues.get('doorbell', []):
    sfx.add(sleigh_shake(.6), V + t, pan=.3, gain=1.2); sfx.add(sleigh_shake(.4), V + t + .35, pan=.3, gain=.8)
for t in cues.get('growl', []): sfx.add(growl(), V + t, pan=0, gain=1.6)
for t in cues.get('hammer', []): sfx.add(hammer(), V + t, pan=-.3, gain=1.2)
for t in cues.get('busy', []): sfx.add(busy(), V + t, pan=.2, gain=1.0)
for t in cues.get('handbell', []): sfx.add(handbell(), V + t, pan=-.2, gain=1.0)
for t in cues.get('knock', []): sfx.add(knock(), V + t, pan=.1, gain=1.6)
for t in cues.get('whoosh', []): sfx.add(whoosh(), V + t, gain=2.5)

mix = reverb(mus.b, 2.6, .32) + reverb(sfx.b, 1.8, .25)
vt = Track(TOTAL); vt.add(voice, V, pan=0, gain=.72); mix += vt.b
mix /= max(1, np.abs(mix).max() / .95)
pcm = (np.clip(mix.T, -1, 1) * 32767).astype(np.int16)
subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 's16le', '-ar', str(SR), '-ac', '2', '-i', '-',
                '-af', 'loudnorm=I=-17:TP=-1.5:LRA=11', '-ar', '44100', '-c:a', 'libmp3lame', '-b:a', '160k', out_path],
               input=pcm.tobytes(), check=True)
print('fertig', round(TOTAL, 1), 's, Stimme ab', round(V, 1), 's')
