"""🎵 La musique du jardin : un petit morceau lo-fi tout doux (76 BPM), fabriqué ici avec numpy.

Un piano électrique feutré (accords de 7e et 9e), une basse ronde, une batterie aux balais très légère,
quelques notes de clochette, le crépitement d'un vinyle et des oiseaux au loin. Environ 2 minutes, en stéréo,
qui bouclent sans clic. Rien n'est téléchargé."""
import os
import wave
from pathlib import Path

import numpy as np

SR = 32000
BPM = 76
B = 60.0 / BPM
MES = 4 * B
# Fmaj9 - Em7 - Dm9 - Cmaj7 (en boucle, deux fois plus douce la seconde)
ACCORDS = [(53, 57, 60, 64, 67), (52, 55, 59, 62), (50, 53, 57, 60, 64), (48, 52, 55, 59, 62)]
BASSES = [41, 40, 38, 36]
GAMME = [72, 74, 76, 79, 81, 84]          # pentatonique douce pour la clochette
MESURES = 36                              # ~1 min 54


def _f(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def _passe_bas(x, fc):
    X = np.fft.rfft(x)
    fr = np.fft.rfftfreq(x.size, 1 / SR)
    X *= 1 / (1 + (fr / fc) ** 4)
    return np.fft.irfft(X, x.size)


def _rhodes(m, dur, vel=0.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = _f(m)
    env = np.exp(-t * 1.6) * (1 - np.exp(-t * 60))
    s = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 4)
         + 0.12 * np.sin(2 * np.pi * 3.01 * f * t) * np.exp(-t * 7))
    trem = 1 + 0.12 * np.sin(2 * np.pi * 4.2 * t)
    return s * env * trem * vel


def _cloche(m, dur=2.2, vel=0.18):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = _f(m)
    return (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t * 3)) \
        * np.exp(-t * 2.2) * vel


def composer(graine=7):
    rng = np.random.default_rng(graine)
    total = int(MESURES * MES * SR) + SR * 3
    G = np.zeros(total)
    D = np.zeros(total)

    def poser(sig, t0, pan=0.0):
        i = int(t0 * SR)
        j = min(total, i + sig.size)
        if i >= total:
            return
        G[i:j] += sig[: j - i] * (1 - max(0, pan))
        D[i:j] += sig[: j - i] * (1 + min(0, pan))

    for mes in range(MESURES):
        t0 = mes * MES
        k = mes % 4
        doux = 0.8 if (mes // 16) % 2 else 1.0
        # 🎹 accords : un peu « traînés » (swing), deux fois par mesure
        for frappe, vel in ((0, 0.42), (2.5 * B, 0.28)):
            for j, note in enumerate(ACCORDS[k]):
                poser(_rhodes(note, 2.4 * B, vel * doux * (0.9 if j else 1.0)),
                      t0 + frappe + j * 0.012 + rng.uniform(0, 0.01), pan=(j - 2) * 0.12)
        # 🎸 basse ronde
        for frappe, d in ((0, 1.5), (2 * B, 1.0), (3.5 * B, 0.5)):
            n = int(d * B * SR)
            t = np.arange(n) / SR
            note = BASSES[k] + (7 if frappe == 3.5 * B else 0)
            sig = np.sin(2 * np.pi * _f(note) * t) * np.exp(-t * 2.5) * (1 - np.exp(-t * 80)) * 0.5
            poser(sig, t0 + frappe)
        # 🥁 batterie aux balais (pas d'intro de batterie sur les 4 premières mesures)
        if mes >= 4 and mes < MESURES - 2:
            for b in (0, 2.5):                                    # grosse caisse feutrée
                n = int(0.35 * SR)
                t = np.arange(n) / SR
                fr = 52 + 60 * np.exp(-t * 30)
                poser(np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * 9) * 0.55, t0 + b * B)
            for b in (1, 3):                                      # caisse claire aux balais
                n = int(0.3 * SR)
                t = np.arange(n) / SR
                br = _passe_bas(rng.normal(0, 1, n), 3500) * np.exp(-t * 14) * 0.16
                poser(br, t0 + b * B + 0.02, pan=0.1)
            for c in range(8):                                    # charleston très léger, swingué
                n = int(0.06 * SR)
                t = np.arange(n) / SR
                h = rng.normal(0, 1, n)
                h = h - _passe_bas(h, 6000)
                poser(h * np.exp(-t * 60) * (0.05 if c % 2 else 0.08), t0 + (c * 0.5 + (0.08 if c % 2 else 0)) * B,
                      pan=-0.25)
        # 🔔 quelques notes de clochette, de temps en temps
        if mes >= 8 and rng.random() < 0.7:
            for _ in range(rng.integers(1, 4)):
                poser(_cloche(int(rng.choice(GAMME))), t0 + rng.integers(0, 8) * 0.5 * B, pan=rng.uniform(-0.5, 0.5))
    # 💿 crépitement de vinyle et souffle doux
    craq = np.zeros(total)
    idx = rng.integers(0, total, int(total / SR * 9))
    craq[idx] = rng.uniform(-1, 1, idx.size) * 0.25
    craq = _passe_bas(craq, 5000) + _passe_bas(rng.normal(0, 0.012, total), 1200)
    G += craq
    D += np.roll(craq, 37)
    # 🐦 des petits oiseaux au loin
    for _ in range(10):
        t0 = rng.uniform(4, MESURES * MES - 4)
        n = int(0.5 * SR)
        t = np.arange(n) / SR
        f0 = rng.uniform(2600, 3600)
        cri = np.sin(2 * np.pi * np.cumsum(f0 + 700 * np.sin(2 * np.pi * 14 * t)) / SR)
        cri *= (np.sin(np.pi * t / t[-1]) ** 2) * (np.sin(2 * np.pi * 9 * t) > 0) * 0.035
        poser(cri, t0, pan=rng.uniform(-0.7, 0.7))
    fin = int(MESURES * MES * SR)
    # la queue des notes revient au début : la boucle ne coupe rien
    G[: total - fin] += G[fin:]
    D[: total - fin] += D[fin:]
    G, D = _passe_bas(G[:fin], 7000), _passe_bas(D[:fin], 7000)       # le grain « lo-fi », tout doux
    st = np.stack([G, D], 1)
    st = np.tanh(st / (np.percentile(np.abs(st), 99.9) + 1e-9) * 0.8)
    return st / (np.abs(st).max() + 1e-9) * 0.8


def duree():
    return MESURES * MES


def chemin():
    """Le fichier du morceau (fabriqué une seule fois, puis gardé en cache)."""
    d = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "viki"
    f = d / "musique-jardin1.wav"
    if not f.exists():
        d.mkdir(parents=True, exist_ok=True)
        st = composer()
        tmp = f.with_suffix(".tmp")
        with wave.open(str(tmp), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((st * 32767).astype("<i2").tobytes())
        os.replace(tmp, f)
    return str(f)
