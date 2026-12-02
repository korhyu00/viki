"""🔊 Les petits sons des jeux, fabriqués ici (aucun fichier à télécharger) et gardés dans le cache.

jouer(comp, "pose") : un son court, sans bloquer, au volume de Viki (coupé si elle est muette ou si
« Sons des jeux » est désactivé dans ses réglages).
"""
import math
import os
import random
import struct
import subprocess
import sys
import wave
from pathlib import Path

SR = 22050
VERSION = "v1"
IS_WIN = sys.platform.startswith("win")


def _dossier():
    base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Viki" / "cache" if IS_WIN else \
        Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "viki"
    d = base / f"sons-{VERSION}"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ------------------------------------------------------------------ petits outils de synthèse
def _vide(dur):
    return [0.0] * int(SR * dur)


def _ajouter(buf, son, debut=0.0, gain=1.0):
    i0 = int(SR * debut)
    if len(buf) < i0 + len(son):
        buf.extend([0.0] * (i0 + len(son) - len(buf)))
    for i, v in enumerate(son):
        buf[i0 + i] += v * gain
    return buf


def _ton(f, dur, attaque=0.004, amort=8.0, forme="sin", f2=None, harm=0.0):
    """Une note : f -> f2 (glissando), attaque courte, décroissance exponentielle."""
    n = int(SR * dur)
    out, ph = [], 0.0
    for i in range(n):
        t = i / SR
        fr = f if f2 is None else f + (f2 - f) * (i / n)
        ph += 2 * math.pi * fr / SR
        if forme == "tri":
            v = 2 / math.pi * math.asin(math.sin(ph))
        elif forme == "carre":
            v = 0.6 if math.sin(ph) >= 0 else -0.6
        else:
            v = math.sin(ph)
        if harm:
            v += harm * math.sin(2 * ph)
        env = min(1.0, t / attaque) * math.exp(-t * amort)
        out.append(v * env)
    return out


def _bruit(dur, amort=20.0, filtre=0.5, attaque=0.002, graine=None):
    """Un souffle (bruit filtré) : carte qui glisse, éclaboussure, eau…"""
    rnd = random.Random(graine)
    n = int(SR * dur)
    out, y = [], 0.0
    for i in range(n):
        t = i / SR
        y += filtre * (rnd.uniform(-1, 1) - y)
        env = min(1.0, t / attaque) * math.exp(-t * amort)
        out.append(y * env)
    return out


def _accord(notes, dur, ecart, amort=5.0, forme="tri"):
    buf = []
    for k, f in enumerate(notes):
        _ajouter(buf, _ton(f, dur, amort=amort, forme=forme, harm=0.15), k * ecart, 0.5)
    return buf


def _fabriquer(nom):
    if nom == "pose":                                    # un pion posé : petit « toc » de bois
        b = _ton(820, 0.09, amort=45, harm=0.3)
        return _ajouter(b, _bruit(0.03, 90, 0.6), 0, 0.5)
    if nom == "pion":
        b = _ton(620, 0.1, amort=40, harm=0.4)
        return _ajouter(b, _bruit(0.04, 80, 0.5), 0, 0.6)
    if nom == "chute":                                   # le jeton du puissance 4 qui tombe
        b = _ton(900, 0.18, amort=10, f2=380, forme="tri")
        return _ajouter(b, _ton(180, 0.12, amort=35, harm=0.4), 0.16, 0.9)
    if nom == "carte":                                   # une carte qui glisse
        return _bruit(0.12, 30, 0.35, attaque=0.01)
    if nom == "retourne":
        b = _bruit(0.07, 50, 0.45)
        return _ajouter(b, _ton(1500, 0.04, amort=80), 0.05, 0.25)
    if nom == "melange":                                 # on bat les cartes
        b = []
        for k in range(7):
            _ajouter(b, _bruit(0.06, 55, 0.4, graine=k), k * 0.045, 0.8)
        return b
    if nom == "de":                                      # le dé qui roule
        b = []
        rnd = random.Random(7)
        t = 0.0
        for k in range(9):
            _ajouter(b, _ton(rnd.uniform(700, 1400), 0.03, amort=120), t, 0.6)
            t += 0.04 + k * 0.008
        return b
    if nom == "cheval":                                  # clip-clop
        b = _ton(1100, 0.05, amort=90, harm=0.3)
        return _ajouter(b, _ton(900, 0.05, amort=90, harm=0.3), 0.11, 0.9)
    if nom == "prise":                                   # on prend une pièce : « pop » qui monte
        return _ton(500, 0.14, amort=18, f2=1300, forme="tri")
    if nom == "dame":
        return _accord([784, 1175], 0.35, 0.09)
    if nom == "six":
        return _accord([523, 659, 784], 0.25, 0.06, amort=9)
    if nom == "bon":                                     # bonne réponse
        return _accord([660, 990], 0.22, 0.07, amort=10)
    if nom == "faux":                                    # raté, doucement
        return _ton(220, 0.22, amort=12, f2=170, forme="tri")
    if nom == "paire":                                   # une paire : petite étincelle
        return _accord([1047, 1319, 1568], 0.25, 0.05, amort=12)
    if nom == "victoire":
        return _accord([523, 659, 784, 1047], 0.5, 0.11, amort=4)
    if nom == "defaite":
        return _accord([523, 466, 415, 349], 0.45, 0.14, amort=5)
    if nom == "nul":
        return _accord([523, 523], 0.3, 0.15, amort=8)
    if nom == "plouf":                                   # la ligne tombe à l'eau
        b = _bruit(0.35, 9, 0.25, attaque=0.005)
        return _ajouter(b, _ton(300, 0.12, amort=25, f2=140), 0, 0.5)
    if nom == "touche":                                  # ça mord : « bloup »
        return _ton(260, 0.18, amort=12, f2=700)
    if nom == "poisson":
        b = _bruit(0.2, 14, 0.3)
        return _ajouter(b, _accord([880, 1320], 0.25, 0.06, amort=10), 0.05, 0.8)
    if nom == "arrose":                                  # l'arrosoir
        b = []
        rnd = random.Random(3)
        for k in range(14):
            _ajouter(b, _ton(rnd.uniform(1800, 3000), 0.03, amort=110), k * 0.035, 0.3)
        return _ajouter(b, _bruit(0.5, 5, 0.6, attaque=0.05), 0, 0.25)
    if nom == "recolte":
        return _accord([392, 523], 0.2, 0.05, amort=14, forme="sin")
    if nom == "plante":
        return _ton(300, 0.08, amort=40, f2=200)
    if nom == "bataille":                                # égalité aux cartes : roulement
        b = []
        for k in range(6):
            _ajouter(b, _ton(150, 0.05, amort=60, harm=0.5), k * 0.05, 0.8)
        return _ajouter(b, _ton(392, 0.2, amort=10, forme="carre"), 0.3, 0.3)
    return _ton(800, 0.05, amort=60)


def chemin(nom):
    p = _dossier() / f"{nom}.wav"
    if p.exists():
        return p
    data = _fabriquer(nom)
    pic = max(0.001, max(abs(v) for v in data))
    gain = 0.55 / pic
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, v * gain)) * 32767)) for v in data))
    return p


NOMS = ("pose", "pion", "chute", "carte", "retourne", "melange", "de", "cheval", "prise", "dame", "six", "bon",
        "faux", "paire", "victoire", "defaite", "nul", "plouf", "touche", "poisson", "arrose", "recolte", "plante",
        "bataille")


def jouer(comp, nom, volume=0.7):
    """Joue un son de jeu sans bloquer. Ne fait rien si c'est coupé."""
    try:
        cfg = getattr(comp, "cfg", {}) or {}
        if not cfg.get("sons_jeux", True) or (hasattr(comp, "is_muted") and comp.is_muted()):
            return
        p = str(chemin(nom))
        if IS_WIN:
            import winsound
            winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            return
        cmd = comp._play_cmd(p) if getattr(comp, "player_cmd", None) else None
        if not cmd:
            return
        v = max(0.03, min(1.0, float(cfg.get("volume", 0.35)) * volume))
        if cmd[0] == "pw-play":
            cmd[2] = f"{v:.2f}"
        elif cmd[0] == "paplay":
            cmd[1] = f"--volume={int(v * 65536)}"
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass
