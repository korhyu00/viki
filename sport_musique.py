"""🎵 La musique de fond du mode sport : un morceau électro-house motivant (124 BPM), fabriqué ici avec numpy.

Pas de son 8-bit : des accords « supersaw » filtrés qui respirent avec la grosse caisse (sidechain), une basse
ronde, des claps, des charlestons, un arpège en écho, une montée avant chaque refrain et une mélodie au 2e refrain.
Environ 2 minutes, en stéréo, qui bouclent proprement. Rien n'est téléchargé."""
import wave

import numpy as np

SR = 32000
BPM = 124
B = 60.0 / BPM                 # une noire
MES = 4 * B                    # une mesure

# la mineur, progression qui monte : Am - F - C - G (vi - IV - I - V)
ACCORDS = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]
BASSES = [45, 41, 48, 43]
# mélodie du 2e refrain : (temps dans la boucle de 4 mesures, durée en temps, note MIDI)
MELODIE = [(0, 1.5, 76), (1.5, 0.5, 74), (2, 1, 72), (3, 1, 74),
           (4, 1.5, 72), (5.5, 0.5, 71), (6, 2, 69),
           (8, 1.5, 67), (9.5, 0.5, 69), (10, 1, 72), (11, 1, 74),
           (12, 1.5, 76), (13.5, 0.5, 79), (14, 2, 74)]
# le plan du morceau, en mesures : (nom, longueur)
PLAN = [("intro", 8), ("montee", 8), ("refrain", 16), ("pause", 8), ("montee2", 4), ("refrain2", 16), ("fin", 4)]


def _f(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def _t(n):
    return np.arange(n) / SR


def _passe_bas(x, fc, q=0.0):
    """Filtre dans le domaine des fréquences (fc en Hz, ou tableau de 2 valeurs pour un balayage)."""
    if x.size < 16:
        return x
    X = np.fft.rfft(x)
    fr = np.fft.rfftfreq(x.size, 1 / SR)
    g = 1.0 / np.sqrt(1.0 + (fr / max(20.0, fc)) ** 4)
    if q:
        g = g * (1 + q * np.exp(-((fr - fc) / (fc * 0.25)) ** 2))
    return np.fft.irfft(X * g, x.size)


def _passe_haut(x, fc):
    X = np.fft.rfft(x)
    fr = np.fft.rfftfreq(x.size, 1 / SR)
    g = 1.0 / np.sqrt(1.0 + (fc / np.maximum(fr, 1.0)) ** 4)
    return np.fft.irfft(X * g, x.size)


def _scie(f, t, phase=0.0):
    return 2.0 * ((f * t + phase) % 1.0) - 1.0


# ------------------------------------------------------------------ les instruments
def kick():
    n = int(0.42 * SR)
    t = _t(n)
    f = 46 + 110 * np.exp(-t * 32)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t * 7.5)
    x += 0.35 * np.exp(-t * 400) * np.random.default_rng(1).uniform(-1, 1, n)       # le « clic »
    return np.tanh(x * 1.6) * 0.9


def clap():
    n = int(0.3 * SR)
    t = _t(n)
    rng = np.random.default_rng(2)
    bruit = rng.uniform(-1, 1, n)
    env = np.zeros(n)
    for d in (0.0, 0.011, 0.022):                         # trois mains presque ensemble
        i = int(d * SR)
        env[i:] += np.exp(-(t[: n - i]) * 70)
    env += 0.4 * np.exp(-t * 14)
    x = _passe_haut(_passe_bas(bruit, 2600), 900) * env
    return x * 0.8


def charley(ouvert=False):
    n = int((0.22 if ouvert else 0.05) * SR)
    t = _t(n)
    x = _passe_haut(np.random.default_rng(3 + ouvert).uniform(-1, 1, n), 7000)
    return x * np.exp(-t * (12 if ouvert else 75)) * (0.5 if ouvert else 0.4)


def supersaw(notes, dur, fc, voix=7, ecart=0.18):
    """Accord épais : chaque note jouée par plusieurs scies légèrement désaccordées, réparties gauche / droite."""
    n = int(dur * SR)
    t = _t(n)
    g, d = np.zeros(n), np.zeros(n)
    rng = np.random.default_rng(int(sum(notes)))
    for m in notes:
        for v in range(voix):
            det = (v - (voix - 1) / 2) / ((voix - 1) / 2) * ecart       # en demi-tons
            s = _scie(_f(m + det), t, rng.uniform())
            pan = 0.5 + 0.45 * (v - (voix - 1) / 2) / ((voix - 1) / 2)
            g += s * (1 - pan)
            d += s * pan
    k = 1.0 / (len(notes) * voix)
    att = np.minimum(1.0, t / 0.01) * np.minimum(1.0, (dur - t) / 0.03).clip(0, 1)
    return _passe_bas(g * k, fc, 0.6) * att, _passe_bas(d * k, fc, 0.6) * att


def basse(m, dur):
    n = int(dur * SR)
    t = _t(n)
    f = _f(m)
    x = np.sin(2 * np.pi * f * t) + 0.35 * _passe_bas(_scie(f, t), 400)
    env = np.minimum(1.0, t / 0.004) * np.exp(-t * 2.5) * np.minimum(1.0, (dur - t) / 0.02).clip(0, 1)
    return np.tanh(x * 1.4) * env * 0.75


def pluck(m, dur=0.22):
    n = int(dur * SR)
    t = _t(n)
    x = _scie(_f(m), t) + _scie(_f(m) * 1.004, t, 0.3)
    x = _passe_bas(x, 2400, 0.5) * np.exp(-t * 14)
    return x * 0.3


def lead(m, dur):
    n = int(dur * SR)
    t = _t(n)
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1.0, t / 0.25)
    ph = np.cumsum(_f(m) * vib) / SR
    x = (2 * (ph % 1.0) - 1) + 0.6 * (2 * ((ph * 1.006 + 0.4) % 1.0) - 1) + 0.4 * np.sign(np.sin(2 * np.pi * ph * 0.5))
    env = np.minimum(1.0, t / 0.015) * (0.75 + 0.25 * np.exp(-t * 6)) * np.minimum(1.0, (dur - t) / 0.05).clip(0, 1)
    return _passe_bas(x, 3200, 0.4) * env * 0.22


def montee(dur):
    """Le bruit qui monte avant le refrain (on sent que ça arrive)."""
    n = int(dur * SR)
    t = _t(n)
    x = np.random.default_rng(9).uniform(-1, 1, n)
    out = np.zeros(n)
    pas = int(0.05 * SR)
    for i in range(0, n, pas):                             # filtre qui s'ouvre petit à petit
        bloc = x[i:i + pas * 2]
        fc = 400 + 9000 * (i / n) ** 2
        out[i:i + pas] = _passe_haut(_passe_bas(bloc, fc + 2000), fc)[: min(pas, n - i)]
    ton = np.sin(2 * np.pi * np.cumsum(220 * 2 ** (2 * t / dur)) / SR) * 0.15
    return (out * 0.6 + ton) * (t / dur) ** 2


# ------------------------------------------------------------------ le morceau
def composer():
    total = sum(l for _n, l in PLAN)
    N = int(total * MES * SR) + SR
    G, D = np.zeros(N), np.zeros(N)
    pompe = np.ones(N)                                     # « sidechain » : le reste baisse quand la grosse caisse frappe
    K, C, H, HO = kick(), clap(), charley(), charley(True)

    def pose(sig, debut, gain=1.0, pan=0.5):
        i = int(debut * SR)
        if i >= N:
            return
        s = sig[: N - i] * gain
        G[i:i + s.size] += s * (1 - pan) * 2 ** 0.5
        D[i:i + s.size] += s * pan * 2 ** 0.5

    def pose2(gd, debut, gain=1.0):
        i = int(debut * SR)
        g, d = gd
        g, d = g[: N - i] * gain, d[: N - i] * gain
        G[i:i + g.size] += g
        D[i:i + d.size] += d

    accords_l, accords_r, arp_l, arp_r = np.zeros(N), np.zeros(N), np.zeros(N), np.zeros(N)
    mesure = 0
    for nom, lg in PLAN:
        for m in range(lg):
            t0 = (mesure + m) * MES
            k = (mesure + m) % 4
            prog = m / max(1, lg - 1)
            plein = nom.startswith("refrain")
            # batterie
            if nom in ("montee", "montee2") or plein or nom == "fin":
                for b in range(4):
                    pose(K, t0 + b * B, 0.95)
                    i = int((t0 + b * B) * SR)
                    j = min(N, i + int(B * SR))
                    tt = _t(j - i)
                    pompe[i:j] = np.minimum(pompe[i:j], 1 - 0.72 * np.exp(-tt * 9) * (1 - np.minimum(1, tt / 0.012)) - 0.72 * (tt < 0.012))
            if plein or nom == "fin":
                for b in (1, 3):
                    pose(C, t0 + b * B, 0.55, 0.48)
            if nom == "montee" and m >= 4:                  # roulement de clap qui accélère
                pas = 0.5 if m < 6 else 0.25 if m < 7 else 0.125
                for b in np.arange(0, 4, pas):
                    pose(C, t0 + b * B, 0.18 + 0.3 * prog, 0.5)
            if nom != "pause":
                for b in range(4):
                    pose(H if not plein else HO, t0 + (b + 0.5) * B, 0.32 if plein else 0.22, 0.62)
                if plein:
                    for b in range(8):
                        pose(H, t0 + b * B / 2 + B / 4, 0.12, 0.35)
            # basse (sur les contretemps, comme en house)
            if plein or nom in ("montee2", "fin"):
                for b in range(4):
                    pose(basse(BASSES[k], B * 0.45), t0 + (b + 0.5) * B, 0.8)
            # accords
            notes = ACCORDS[k]
            if nom == "intro":
                fc = 500 + 1200 * prog
            elif nom.startswith("montee"):
                fc = 1200 + 3500 * prog
            elif nom == "pause":
                fc = 1400
            else:
                fc = 5200
            if plein:
                for b in range(8):                           # accords rythmés
                    if b in (1, 3, 4, 6):
                        g, d = supersaw(notes + (notes[0] + 12,), B * 0.42, fc)
                        i = int((t0 + b * B / 2) * SR)
                        accords_l[i:i + g.size] += g[: N - i] * 0.9
                        accords_r[i:i + d.size] += d[: N - i] * 0.9
            else:
                g, d = supersaw(notes, MES, fc)
                i = int(t0 * SR)
                accords_l[i:i + g.size] += g[: N - i]
                accords_r[i:i + d.size] += d[: N - i]
            # arpège en écho
            if nom in ("montee", "pause", "montee2") or plein:
                tons = [notes[0] + 12, notes[1] + 12, notes[2] + 12, notes[1] + 24]
                for s in range(16):
                    sig = pluck(tons[s % 4] + (12 if nom == "pause" and s % 8 == 7 else 0))
                    i = int((t0 + s * B / 4) * SR)
                    pan = 0.3 if s % 2 else 0.7
                    arp_l[i:i + sig.size] += sig[: N - i] * (1 - pan) * (0.6 if plein else 1.0)
                    arp_r[i:i + sig.size] += sig[: N - i] * pan * (0.6 if plein else 1.0)
            # mélodie au 2e refrain (et un rappel doux dans la pause)
            if nom == "refrain2" or (nom == "pause" and m >= 4):
                for tb, du, note in MELODIE:
                    if int(tb // 4) == k:
                        pose(lead(note, du * B * 0.95), t0 + (tb % 4) * B, 0.9 if nom == "refrain2" else 0.45, 0.5)
            if nom.startswith("montee") and m == lg - 1:
                pass
        if nom.startswith("montee"):
            pose(montee(lg * MES), mesure * MES, 0.5)
        mesure += lg
    # écho (1/8 pointée) sur l'arpège, réverb légère sur les accords
    ret = int(B * 0.75 * SR)
    for _ in range(3):
        arp_l[ret:] += arp_r[:-ret] * 0.35
        arp_r[ret:] += arp_l[:-ret] * 0.35
    for dl, gg in ((0.031, 0.25), (0.047, 0.2), (0.071, 0.15), (0.113, 0.1)):
        i = int(dl * SR)
        accords_l[i:] += accords_r[:-i] * gg
        accords_r[i:] += accords_l[:-i] * gg
    G += (accords_l * 0.55 + arp_l * 0.5) * pompe
    D += (accords_r * 0.55 + arp_r * 0.5) * pompe
    fin = int(total * MES * SR)
    G, D = G[:fin], D[:fin]
    # petit fondu au tout début et à la fin pour boucler sans clic
    f = int(0.01 * SR)
    for x in (G, D):
        x[:f] *= np.linspace(0, 1, f)
        x[-f:] *= np.linspace(1, 0, f)
    st = np.stack([G, D], 1)
    st = np.tanh(st / (np.percentile(np.abs(st), 99.9) + 1e-9) * 0.9)          # limiteur doux
    return st / (np.abs(st).max() + 1e-9) * 0.89


def duree():
    return sum(l for _n, l in PLAN) * MES


def ecrire(chemin):
    st = composer()
    data = (st * 32767).astype("<i2")
    with wave.open(chemin, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
    return chemin
