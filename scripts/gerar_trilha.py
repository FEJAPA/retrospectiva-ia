"""Gera a trilha da retrospectiva: trilha synth-pop original, 100% sintetizada por codigo.

76 s, 44,1 kHz, estereo, 16-bit, 120 BPM 4/4 (compasso = 2 s). Seed fixa.
Uso: python gerar_trilha.py <saida.wav>  (padrao: trilha.wav na pasta atual)

Estrutura (s):
  0-4   intro: pad + arpejo suave, sem bateria
  4-12  A1: kick, clap, hat em colcheias, baixo; filtro fechado
  12-20 A2: entra o lead
  20-28 B1: hat dobra (semicolcheias), filtro abre
  28-36 B2: filtro aberto, lead variado
  36-40 breakdown: pad + arpejo filtrado + subida de ruido, sem kick
  40-48 C1: volta cheia
  48-56 C2: lead variado
  56-64 C3: cheio, hat em semicolcheias
  64-76 outro: bateria simplifica, fade-out 73-76
"""
import os
import sys
import wave

import numpy as np

SR = 44100
DUR = 76.0
BPM = 120
BEAT = 60.0 / BPM          # 0,5 s
BAR = 4 * BEAT             # 2,0 s
N = int(SR * DUR)
rng = np.random.default_rng(20261208)

# Progressao I-V-vi-IV em Do maior (um acorde por compasso)
CHORDS = [
    ("C", 48, [60, 64, 67, 72]),
    ("G", 43, [59, 62, 67, 71]),
    ("Am", 45, [60, 64, 69, 72]),
    ("F", 41, [60, 65, 69, 72]),
]


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def section(t):
    """Retorna (nome, brilho 0..1) da secao no tempo t."""
    table = [
        (0, "intro", 0.25), (4, "A1", 0.35), (12, "A2", 0.45), (20, "B1", 0.65),
        (28, "B2", 0.85), (36, "break", 0.2), (40, "C1", 1.0), (48, "C2", 1.0),
        (56, "C3", 1.0), (64, "outro", 0.6),
    ]
    cur = table[0]
    for row in table:
        if t >= row[0]:
            cur = row
    return cur[1], cur[2]


L = np.zeros(N)
R = np.zeros(N)


def add(sig, start, pan=0.0, gain=1.0):
    """Soma sinal mono em start (s) com pan -1..1 (lei de potencia constante)."""
    i = int(round(start * SR))
    if i >= N:
        return
    sig = sig[: N - i] * gain
    a = (pan + 1) * np.pi / 4
    L[i:i + len(sig)] += sig * np.cos(a)
    R[i:i + len(sig)] += sig * np.sin(a)


def add_st(sl, sr_, start, gain=1.0):
    i = int(round(start * SR))
    if i >= N:
        return
    n = min(len(sl), N - i)
    L[i:i + n] += sl[:n] * gain
    R[i:i + n] += sr_[:n] * gain


def env_adsr(n, a, d, s, r):
    t = np.arange(n) / SR
    dur = n / SR
    e = np.where(t < a, t / max(a, 1e-6),
                 np.where(t < a + d, 1 - (1 - s) * (t - a) / max(d, 1e-6), s))
    rel = np.clip((dur - t) / max(r, 1e-6), 0, 1)
    return e * rel


def additive_saw(freq, n, bright, detune=0.0, phase=0.0):
    """Dente de serra aditivo com rolloff controlado por 'bright' (filtro sem IIR)."""
    t = np.arange(n) / SR
    f = freq * (1 + detune)
    cutoff = 300 + bright * 5000           # Hz aprox.
    out = np.zeros(n)
    k = 1
    while k * f < min(cutoff * 3, SR / 2 - 1000):
        amp = (1.0 / k) / (1 + (k * f / cutoff) ** 4)
        out += amp * np.sin(2 * np.pi * k * f * t + phase * k)
        k += 1
    return out


def fft_filter(x, lo=None, hi=None):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(f)
    if lo:
        g *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4)
    if hi:
        g *= 1 / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * g, len(x))


# ---------- Bateria ----------
def kick():
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    f = 45 + 110 * np.exp(-t * 30)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t * 7)
    click = np.exp(-t * 400) * 0.4
    return np.tanh((body + click) * 1.5)


def clap():
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    noise = fft_filter(rng.standard_normal(n), lo=900, hi=5000)
    e = np.exp(-t * 18)
    for dt in (0.0, 0.011, 0.022):       # micro-repeticoes do clap
        e = e + (t >= dt) * np.exp(-np.maximum(t - dt, 0) * 120) * 0.8
    tone = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30) * 0.4
    s = noise / np.abs(noise).max() * e + tone
    return s / np.abs(s).max()


def hat(length=0.06):
    n = int(length * SR)
    t = np.arange(n) / SR
    noise = fft_filter(rng.standard_normal(n), lo=7000)
    s = noise * np.exp(-t * 70)
    return s / np.abs(s).max()


KICK, CLAP, HAT, OHAT = kick(), clap(), hat(0.05), hat(0.22)


def riser(start, end):
    n = int((end - start) * SR)
    t = np.linspace(0, 1, n)
    noise = rng.standard_normal(n)
    # varredura de filtro por blocos
    out = np.zeros(n)
    blk = 2048
    for b in range(0, n, blk):
        seg = noise[b:b + blk]
        out[b:b + blk] = fft_filter(seg, lo=300 + 6000 * t[b], hi=2000 + 10000 * t[b])
    return out * t ** 2 * 0.25


# ---------- Instrumentos tonais ----------
def bass_note(m, length, bright):
    n = int(length * SR)
    f = mtof(m)
    s = additive_saw(f, n, 0.1 + 0.25 * bright) + 0.6 * np.sin(2 * np.pi * f * np.arange(n) / SR)
    return np.tanh(1.4 * s) * env_adsr(n, 0.004, 0.12, 0.55, 0.03)


def pad_chord(notes, bright):
    n = int(BAR * SR)
    sl = np.zeros(n)
    sr_ = np.zeros(n)
    for j, m in enumerate(notes):
        f = mtof(m)
        sl += additive_saw(f, n, bright * 0.6, detune=-0.004, phase=j)
        sr_ += additive_saw(f, n, bright * 0.6, detune=+0.004, phase=j + 1.3)
    e = env_adsr(n, 0.25, 0.4, 0.8, 0.35)
    return sl * e, sr_ * e


def pluck(m, length, bright):
    n = int(length * SR)
    t = np.arange(n) / SR
    f = mtof(m)
    s = additive_saw(f, n, 0.3 + 0.6 * bright) * 0.6 + np.sin(2 * np.pi * 2 * f * t) * 0.3
    return s * np.exp(-t * 9) * env_adsr(n, 0.003, 0.0, 1.0, 0.02)


def lead_note(m, length):
    n = int(length * SR)
    t = np.arange(n) / SR
    f = mtof(m)
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.clip(t * 4, 0, 1)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    s = np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph) + 0.08 * np.sin(4 * ph)
    return s * env_adsr(n, 0.01, 0.15, 0.7, 0.08)


# Motivos do lead (graus em semitons sobre Do4=72), 8 colcheias por compasso; None = pausa
MOTIFS = {
    "a": [[76, None, 79, None, 76, 74, 72, None], [74, None, 79, None, 74, 71, 74, None],
          [76, None, 81, None, 79, 76, 72, None], [77, None, 76, None, 74, 72, 74, None]],
    "b": [[79, 79, 76, None, 79, 81, 79, None], [79, None, 74, 76, 74, None, 71, 74],
          [81, 79, 76, None, 76, 79, 81, 84], [81, None, 77, 76, 74, None, 72, None]],
    "c": [[84, None, 79, None, 76, None, 79, 84], [83, None, 79, None, 74, None, 79, 83],
          [84, None, 81, None, 76, None, 81, 84], [81, 79, 77, None, 76, 74, 72, None]],
}
LEAD_PLAN = {"A2": "a", "B1": "a", "B2": "b", "C1": "c", "C2": "b", "C3": "c", "outro": "a"}

n_bars = int(DUR / BAR)
for bar in range(n_bars):
    t0 = bar * BAR
    name, bright = section(t0)
    _, root, notes = CHORDS[bar % 4]

    # Pad (abertura estereo por detune L/R)
    pl, pr = pad_chord(notes, bright)
    add_st(pl, pr, t0, gain=0.07)

    # Arpejo em semicolcheias, ping-pong no estereo
    arp_notes = notes + [notes[2] + 12, notes[1] + 12, notes[3], notes[2]]
    arp_gain = 0.10 if name in ("intro", "break") else 0.075
    for k in range(16):
        if name == "intro" and k % 2:
            continue
        m = arp_notes[k % len(arp_notes)] + (12 if name in ("C1", "C2", "C3") and k % 4 == 3 else 0)
        add(pluck(m, BEAT / 2, bright), t0 + k * BEAT / 4, pan=0.45 if k % 2 else -0.45,
            gain=arp_gain)

    drums = name not in ("intro", "break")
    if drums:
        for b in range(4):
            tb = t0 + b * BEAT
            add(KICK, tb, gain=0.85)
            if b in (1, 3):
                add(CLAP, tb, gain=0.38)
        sixteenth = name in ("B1", "B2", "C1", "C2", "C3")
        steps = 16 if sixteenth else 8
        for k in range(steps):
            th = t0 + k * BAR / steps
            off = (k * 8 // steps) % 2 == 1
            if off and not sixteenth:
                add(OHAT, th, pan=0.2, gain=0.09)
            else:
                acc = 1.0 if (k % (steps // 8) == 0 and off) else 0.6
                add(HAT, th, pan=0.2, gain=0.11 * acc)
        if bar % 4 == 3 and name not in ("outro",):   # preenchimento de clap no fim da frase
            add(CLAP, t0 + 3.75 * BEAT, gain=0.22)

        # Baixo em colcheias, oitava acima no contratempo; "pump" leve com o kick
        for k in range(8):
            m = root + (12 if k % 2 else 0)
            add(bass_note(m, BEAT / 2 * 0.9, bright), t0 + k * BEAT / 2, gain=0.22 if k % 2 else 0.3)

    # Lead a partir de 12 s
    motif = LEAD_PLAN.get(name)
    if motif:
        seq = MOTIFS[motif][bar % 4]
        for k, m in enumerate(seq):
            if m is None:
                continue
            length = BEAT / 2
            if k + 1 < len(seq) and seq[k + 1] is None:
                length = BEAT
            add(lead_note(m, length * 0.95), t0 + k * BEAT / 2, pan=0.1, gain=0.09)

# Subida de ruido no breakdown (36-40 s) e kick de reentrada em 40 s ja vem da secao C1
add(riser(36.0, 40.0), 36.0, gain=1.0)

# Sidechain simples: ducking do pad/arpejo nao separado; aplica leve pump global nas secoes com bateria
t = np.arange(N) / SR
phase = (t % BEAT) / BEAT
pump = 1 - 0.18 * np.exp(-phase * 8)
mask = np.array([section(x)[0] not in ("intro", "break") for x in np.arange(0, DUR, BEAT)])
pump_on = mask[np.minimum((t / BEAT).astype(int), len(mask) - 1)]
g = np.where(pump_on, pump, 1.0)
L *= g
R *= g

# Fade-in curto e fade-out nos ultimos 3 s
fade_in = np.clip(t / 0.02, 0, 1)
fade_out = np.clip((DUR - t) / 3.0, 0, 1) ** 1.5
L *= fade_in * fade_out
R *= fade_in * fade_out

# Saturacao suave e normalizacao do pico a -1 dBFS
mix = np.stack([L, R], axis=1)
mix = np.tanh(mix * 1.2) / 1.2
mix -= mix.mean(axis=0)
peak = np.abs(mix).max()
mix *= (10 ** (-1 / 20)) / peak

pcm = np.round(mix * 32767).astype("<i2")
out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "trilha.wav")
os.makedirs(os.path.dirname(out), exist_ok=True)
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print(f"ok: {out} ({N / SR:.2f} s, pico normalizado -1 dBFS)")
