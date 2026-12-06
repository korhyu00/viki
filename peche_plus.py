"""🎣 Ce qui rend la pêche plus vivante : des poissons dessinés (plus seulement des émojis), quatre coins de pêche
(le lac, la mer, le lac gelé, la rivière de nuit) avec leurs poissons et leurs bruits, le poids des prises et
l'aquarium où nagent tes poissons. Tout est dessiné et fabriqué ici, rien n'est téléchargé."""
import math
import os
import random
import struct
import subprocess
import sys
import wave

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget

try:
    from i18n import tr
except Exception:
    def tr(t):
        return t

IS_WIN = sys.platform.startswith("win")
NOIR = "#1a1424"

# ------------------------------------------------------------------ les nouveaux poissons (même forme que POISSONS)
NOUVEAUX = [
    ("maquereau", "Maquereau", "🐟", 1, "tout", (20, 40)), ("bar", "Bar", "🐟", 2, "jour", (30, 70)),
    ("coregone", "Corégone", "🐟", 1, "tout", (25, 45)), ("omble", "Omble chevalier", "🐟", 2, "tout", (25, 60)),
    ("lotte", "Lotte de rivière", "🐟", 2, "tout", (30, 70)), ("anguille", "Anguille", "🐍", 2, "nuit", (40, 100)),
    ("silure", "Silure géant", "🐟", 3, "nuit", (80, 200)), ("lanterne", "Poisson-lanterne", "🐟", 3, "nuit", (8, 15)),
]

# ------------------------------------------------------------------ les coins de pêche
# clé : (nom, description, poissons, moment forcé ou None)
COINS = {
    "lac": ("Le lac", "nénuphars, perches et carpes koï", ["gardon", "perche", "carpe", "truite", "brochet", "saumon",
                                                         "tortue", "koi", "botte", "bouteille"], None),
    "mer": ("La mer", "sardines, maquereaux… et un requin ?", ["sardine", "maquereau", "crevette", "crabe", "bar",
                                                              "clown", "calmar", "lune", "pieuvre", "requin", "dauphin",
                                                              "bouteille"], None),
    "glace": ("Le lac gelé", "on pêche dans un trou de la glace", ["perche", "truite", "coregone", "omble", "brochet",
                                                                 "lotte", "botte"], None),
    "nuit": ("La rivière de nuit", "lucioles, lanternes, poissons rares", ["gardon", "carpe", "anguille", "lune",
                                                                          "silure", "lanterne", "koi", "bouteille"],
             "nuit"),
    "feu": ("Le feu de camp", "on se pose au coin du feu, tranquille", ["gardon", "perche", "carpe", "truite", "tortue",
                                                                       "koi", "botte"], "nuit"),
}
ORDRE_COINS = ["lac", "mer", "glace", "nuit", "feu"]


def coin_du_poisson(cle):
    return [k for k in ORDRE_COINS if cle in COINS[k][2]]


# ------------------------------------------------------------------ l'allure de chaque poisson
# clé : (dos, ventre, nageoires, rayures ou None, taches ou None, forme)  forme : normal, long, haut, requin, rond
ESPECES = {
    "gardon": ("#9fb0c4", "#f2f4f6", "#e05a3a", None, None, "normal"),
    "perche": ("#7fa046", "#f2e7a0", "#e66a3a", "#2e3d1a", None, "haut"),
    "carpe": ("#b08a3a", "#f3e2b0", "#a0703a", None, None, "haut"),
    "truite": ("#7d8fa3", "#f4e6d8", "#9a8fa8", None, "#3a2a2a", "normal"),
    "brochet": ("#6f8f3a", "#e7e2b8", "#8a9f4a", None, "#d8e09a", "long"),
    "saumon": ("#9fb0c4", "#ffd9c7", "#8a9ab0", None, "#3a3a4a", "normal"),
    "koi": ("#ff7a1a", "#fff3e6", "#ffb066", None, "#ffffff", "normal"),
    "sardine": ("#5d86b0", "#eef3f7", "#7fa0c0", None, None, "long"),
    "maquereau": ("#2f7a7a", "#eef3f2", "#6a9a9a", "#173a40", None, "long"),
    "bar": ("#8a97a6", "#eef1f4", "#9aa6b4", None, None, "normal"),
    "clown": ("#ff8a1a", "#ffb366", "#ff8a1a", "#ffffff", None, "rond"),
    "lune": ("#9aa6b8", "#e6ecf2", "#b8c2d0", None, None, "rond"),
    "requin": ("#7a8a9a", "#eef1f4", "#6a7a8a", None, None, "requin"),
    "dauphin": ("#7fa8c8", "#e8f2f8", "#6a96b8", None, None, "requin"),
    "coregone": ("#a9b8c6", "#f4f6f8", "#b8c4d0", None, None, "normal"),
    "omble": ("#4f6a5a", "#ff9a6a", "#e8603a", None, "#f4e0a0", "normal"),
    "lotte": ("#6a5a3a", "#d8ccb0", "#5a4a30", None, "#3a2e1a", "long"),
    "anguille": ("#4a5a3a", "#c8c8a0", "#4a5a3a", None, None, "anguille"),
    "silure": ("#3a3a40", "#b8b0a8", "#2e2e34", None, "#24242a", "long"),
    "lanterne": ("#2a3a6a", "#6a8ad8", "#3a5ab0", None, "#9ff0ff", "rond"),
}
POIDS_K = {"long": 0.55, "haut": 1.35, "rond": 1.9, "requin": 0.9, "anguille": 0.18, "normal": 1.0}


def poids_kg(cle, taille):
    """Le poids estimé (kg) d'après la longueur (cm), comme les pêcheurs : poids ≈ K × L³ / 100 grammes."""
    if cle not in ESPECES:
        return None
    k = POIDS_K.get(ESPECES[cle][5], 1.0)
    return round(k * taille ** 3 / 100 / 1000, 2)


def texte_poids(kg):
    if kg is None:
        return ""
    if kg < 1:
        return f"{int(round(kg * 1000))} g"
    return f"{kg:.1f} kg".replace(".", ",")


def dessinable(cle):
    return cle in ESPECES


def _c(h, a=255):
    c = QColor(h)
    c.setAlpha(a)
    return c


def dessiner_poisson(p, cle, x, y, L, angle=0.0, queue=0.0, sens=1, lueur=0.0):
    """Un poisson dessiné, centré en (x, y), de longueur L pixels, qui regarde à droite (sens=1) ou à gauche."""
    dos, ventre, nag, rayures, taches, forme = ESPECES.get(cle, ESPECES["gardon"])
    p.save()
    p.translate(x, y)
    p.rotate(angle)
    if sens < 0:
        p.scale(-1, 1)
    h = L * {"normal": 0.36, "long": 0.24, "haut": 0.46, "rond": 0.62, "requin": 0.3, "anguille": 0.12}[forme]
    q = math.sin(queue) * L * 0.05
    ep = max(1.2, L * 0.014)
    p.setPen(QPen(_c(NOIR), ep))
    if lueur > 0:                                        # le poisson-lanterne brille
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c("#9ff0ff", int(70 * lueur)))
        p.drawEllipse(QPointF(0, 0), L * 0.7, L * 0.55)
        p.setPen(QPen(_c(NOIR), ep))
    if forme == "anguille":                              # un long corps qui ondule
        path = QPainterPath(QPointF(L * 0.5, 0))
        n = 14
        for i in range(n + 1):
            u = i / n
            path.lineTo(QPointF(L * (0.5 - u), math.sin(u * 6 + queue) * L * 0.05 * u - h / 2 * (1 - u * 0.6)))
        for i in range(n, -1, -1):
            u = i / n
            path.lineTo(QPointF(L * (0.5 - u), math.sin(u * 6 + queue) * L * 0.05 * u + h / 2 * (1 - u * 0.6)))
        path.closeSubpath()
        p.setBrush(_c(dos))
        p.drawPath(path)
    else:
        qp = QPainterPath()                                # la queue
        qx = -L * (0.42 if forme != "rond" else 0.3)
        if forme == "requin":
            qp.moveTo(qx, 0)
            qp.lineTo(qx - L * 0.22, -h * 0.9 + q)
            qp.lineTo(qx - L * 0.1, q)
            qp.lineTo(qx - L * 0.18, h * 0.6 + q)
        else:
            qp.moveTo(qx, 0)
            qp.lineTo(qx - L * 0.2, -h * 0.55 + q)
            qp.quadTo(qx - L * 0.13, q, qx - L * 0.2, h * 0.55 + q)
        qp.closeSubpath()
        p.setBrush(_c(nag))
        p.drawPath(qp)
        nd = QPainterPath()                                # nageoire du dos
        if forme == "requin":
            nd.moveTo(-L * 0.08, -h * 0.42)
            nd.lineTo(-L * 0.02, -h * 1.25)
            nd.lineTo(L * 0.12, -h * 0.4)
        else:
            nd.moveTo(-L * 0.15, -h * 0.45)
            nd.quadTo(L * 0.02, -h * 0.95, L * 0.15, -h * 0.42)
        nd.closeSubpath()
        p.drawPath(nd)
        nv = QPainterPath()
        nv.moveTo(-L * 0.12, h * 0.42)
        nv.quadTo(-L * 0.02, h * 0.8, L * 0.08, h * 0.4)
        nv.closeSubpath()
        p.drawPath(nv)
        cp = QPainterPath()                                # le corps
        if forme == "requin":
            cp.moveTo(L * 0.5, h * 0.05)
            cp.quadTo(L * 0.3, -h * 0.62, -L * 0.42, -h * 0.12)
            cp.lineTo(-L * 0.42, h * 0.12)
            cp.quadTo(L * 0.2, h * 0.62, L * 0.5, h * 0.05)
        else:
            lg = L * (0.9 if forme != "rond" else 0.7)
            cp.addEllipse(QRectF(-lg / 2, -h / 2, lg, h))
        g = QLinearGradient(0, -h / 2, 0, h / 2)
        g.setColorAt(0, _c(dos))
        g.setColorAt(0.55, _c(dos))
        g.setColorAt(1, _c(ventre))
        p.setBrush(QBrush(g))
        p.drawPath(cp)
        p.save()
        p.setClipPath(cp)
        if rayures:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(rayures, 170 if cle != "clown" else 255))
            nb, pas = (3, 0.2) if cle == "clown" else (4, 0.14)
            for i in range(nb):
                p.drawRoundedRect(QRectF(-L * 0.25 + i * L * pas, -h / 2, L * 0.05, h), 6, 6)
        if taches:
            rnd = random.Random(sum(map(ord, cle)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(taches, 210))
            for _ in range(14):
                p.drawEllipse(QPointF(rnd.uniform(-L * 0.35, L * 0.3), rnd.uniform(-h * 0.35, h * 0.2)), L * 0.025, L * 0.025)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c("#ffffff", 70))
        p.drawEllipse(QRectF(-L * 0.25, -h * 0.4, L * 0.5, h * 0.25))
        p.restore()
        if forme != "requin":                              # l'ouïe
            p.setPen(QPen(_c(NOIR, 150), ep * 0.8))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(L * 0.12, -h * 0.32, L * 0.16, h * 0.64), 100 * 16, 160 * 16)
        if cle in ("silure", "lotte"):                     # les barbillons
            p.setPen(QPen(_c(NOIR), ep))
            p.drawLine(QPointF(L * 0.4, h * 0.1), QPointF(L * 0.62, h * 0.35))
            p.drawLine(QPointF(L * 0.4, h * 0.1), QPointF(L * 0.58, h * 0.45))
        if cle == "lanterne":                              # la petite lampe sur le front
            p.setPen(QPen(_c(NOIR), ep))
            p.drawLine(QPointF(L * 0.15, -h * 0.45), QPointF(L * 0.4, -h * 0.85))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c("#fff6a0", 230))
            p.drawEllipse(QPointF(L * 0.42, -h * 0.88), L * 0.07, L * 0.07)
    ox = L * (0.3 if forme not in ("rond", "requin", "anguille") else 0.22 if forme == "rond" else 0.33 if forme == "requin" else 0.4)
    oy = -h * (0.08 if forme != "anguille" else 0.1)
    r = max(1.6, L * (0.05 if forme != "anguille" else 0.03))
    p.setPen(QPen(_c(NOIR), max(1.0, ep * 0.8)))
    p.setBrush(_c("#ffffff"))
    p.drawEllipse(QPointF(ox, oy), r, r)
    p.setBrush(_c(NOIR))
    p.drawEllipse(QPointF(ox + r * 0.2, oy), r * 0.56, r * 0.56)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#ffffff"))
    p.drawEllipse(QPointF(ox + r * 0.4, oy - r * 0.3), r * 0.2, r * 0.2)
    p.restore()


def dessiner_espece(p, cle, emoji, x, y, L, angle=0.0, queue=0.0, sens=1, t=0.0):
    """Un poisson dessiné si on sait le dessiner, sinon son émoji (crabe, pieuvre, botte…)."""
    if dessinable(cle):
        dessiner_poisson(p, cle, x, y, L, angle, queue, sens, lueur=(0.6 + 0.4 * math.sin(t * 3)) if cle == "lanterne" else 0)
        return
    f = QFont()
    f.setPixelSize(max(8, int(L * 0.8)))
    p.save()
    p.translate(x, y)
    p.rotate(angle)
    if sens < 0:
        p.scale(-1, 1)
    p.setFont(f)
    p.setPen(QColor("#ffffff"))
    p.drawText(QRectF(-L, -L, 2 * L, 2 * L), Qt.AlignmentFlag.AlignCenter, emoji)
    p.restore()


# ------------------------------------------------------------------ les bruits de chaque coin (fabriqués une fois)
SR = 22050


def _cache():
    if IS_WIN:
        base = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Viki", "cache")
    else:
        base = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "viki")
    d = os.path.join(base, "peche-v1")
    os.makedirs(d, exist_ok=True)
    return d


def _ambiance(coin, duree=24.0):
    import numpy as np
    n = int(SR * duree)
    t = np.arange(n) / SR
    rng = np.random.default_rng(7)
    bruit = rng.uniform(-1, 1, n)

    def passe_bas(x, fc):
        X = np.fft.rfft(x)
        fr = np.fft.rfftfreq(x.size, 1 / SR)
        return np.fft.irfft(X / np.sqrt(1 + (fr / fc) ** 4), x.size)

    out = np.zeros(n)
    boucle = np.sin(2 * np.pi * t / duree)                       # tout boucle proprement sur la durée
    if coin == "mer":                                            # les vagues qui montent et se retirent
        env = 0.35 + 0.65 * (0.5 + 0.5 * np.sin(2 * np.pi * t * 3 / duree)) ** 2
        out += passe_bas(bruit, 700) * env * 1.6 + passe_bas(bruit, 2500) * env ** 3 * 0.4
        for k in range(5):                                       # des mouettes au loin
            d = rng.uniform(1, duree - 2)
            i = int(d * SR)
            m = int(0.5 * SR)
            tt = np.arange(m) / SR
            f = 1500 + 700 * np.sin(tt * 8)
            out[i:i + m] += np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 5) * 0.05
    elif coin == "glace":                                        # le vent froid
        env = 0.5 + 0.5 * np.sin(2 * np.pi * t * 2 / duree + 1) * np.sin(2 * np.pi * t * 5 / duree)
        out += passe_bas(bruit, 500) * (0.6 + 0.4 * env) * 1.4
        out += passe_bas(bruit, 1800) * (0.5 + 0.5 * env) ** 4 * 0.25
    elif coin == "aquarium":                                     # 🐠 le filtre qui ronronne et les bulles
        out += passe_bas(bruit, 420) * 0.55                      # l'eau qui circule dans le filtre
        out += np.sin(2 * np.pi * 100 * t) * 0.012 * (1 + 0.3 * np.sin(2 * np.pi * 0.2 * t))   # le petit moteur
        for _ in range(int(duree * 7)):                          # les bulles qui montent et éclatent
            d = rng.uniform(0, duree - 0.2)
            m = int(rng.uniform(0.03, 0.09) * SR)
            tt = np.arange(m) / SR
            f0 = rng.uniform(500, 1300)
            bulle = np.sin(2 * np.pi * (f0 + f0 * 2.5 * tt / tt[-1]) * tt) * np.exp(-tt * 45) * rng.uniform(0.12, 0.35)
            i = int(d * SR)
            out[i:i + m] += bulle[: n - i]
        filet = passe_bas(bruit, 2600) - passe_bas(bruit, 900)  # un filet d'eau qui retombe
        out += filet * 0.25 * (0.7 + 0.3 * np.sin(2 * np.pi * 0.13 * t))
    elif coin == "feu":                                          # le feu qui crépite, doucement
        out += passe_bas(bruit, 260) * 0.9                       # le ronron des flammes
        nb = int(duree * 9)
        for _ in range(nb):                                      # les petits craquements
            i = int(rng.uniform(0, duree - 0.1) * SR)
            m = int(rng.uniform(0.004, 0.02) * SR)
            amp = rng.uniform(0.15, 0.9) * (1.0 if rng.random() < 0.85 else 2.2)
            out[i:i + m] += rng.uniform(-1, 1, m) * np.exp(-np.arange(m) / (m / 4)) * amp
        for k in range(2):                                       # quelques grillons au loin
            f0 = 4400 + 250 * k
            rythme = (np.sin(2 * np.pi * t * (1.7 + 0.5 * k) + k) > 0.7).astype(float)
            out += np.sin(2 * np.pi * f0 * t) * rythme * (0.5 + 0.5 * np.sin(2 * np.pi * 40 * t)) * 0.018
    elif coin == "nuit":                                         # grillons et rivière qui coule
        out += passe_bas(bruit, 1200) * 0.5
        for k in range(3):
            f0 = 4200 + 300 * k
            rythme = (np.sin(2 * np.pi * t * (2.2 + 0.4 * k) + k) > 0.55).astype(float)
            out += np.sin(2 * np.pi * f0 * t) * rythme * (0.5 + 0.5 * np.sin(2 * np.pi * 45 * t)) * 0.035
    else:                                                        # le lac : clapotis et oiseaux
        out += passe_bas(bruit, 600) * (0.6 + 0.2 * boucle) * 0.8
        for k in range(7):
            d = rng.uniform(0.5, duree - 1)
            i = int(d * SR)
            for j in range(3):
                m = int(0.12 * SR)
                tt = np.arange(m) / SR
                f = 2600 + 900 * tt / 0.12 + 300 * j
                deb = i + int(j * 0.16 * SR)
                if deb + m < n:
                    out[deb:deb + m] += np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / 0.12) * 0.05
    f = int(0.3 * SR)                                            # fondu pour boucler sans clic
    out[:f] *= np.linspace(0, 1, f)
    out[-f:] *= np.linspace(1, 0, f)
    out = out / (np.abs(out).max() + 1e-9) * 0.7
    return out


def chemin_ambiance(coin):
    p = os.path.join(_cache(), f"ambiance-{coin}.wav")
    if not os.path.exists(p):
        data = _ambiance(coin)
        tmp = p + ".part.wav"
        with wave.open(tmp, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(b"".join(struct.pack("<h", int(v * 32767)) for v in data))
        os.replace(tmp, p)
    return p


class Ambiance:
    """Les bruits du coin de pêche, en boucle et doucement (pas sous Windows : le son système n'en joue qu'un)."""

    def __init__(self, comp):
        self.comp = comp
        self.proc = None
        self.coin = None
        self.tm = QTimer()
        self.tm.timeout.connect(self._rejouer)

    def jouer(self, coin):
        self.arreter()
        self.coin = coin
        self._rejouer()
        self.tm.start(24000)

    def _rejouer(self):
        try:
            cfg = getattr(self.comp, "cfg", {}) or {}
            if IS_WIN or not cfg.get("sons_jeux", True) or (hasattr(self.comp, "is_muted") and self.comp.is_muted()):
                return
            if not cfg.get("peche_son", True) or not cfg.get("peche_ambiance", True):
                return
            p = chemin_ambiance(self.coin)
            cmd = self.comp._play_cmd(p) if getattr(self.comp, "player_cmd", None) else None
            if not cmd:
                return
            v = max(0.03, min(1.0, float(cfg.get("volume", 0.35)) * 0.35))
            if cmd[0] == "pw-play":
                cmd[2] = f"{v:.2f}"
            elif cmd[0] == "paplay":
                cmd[1] = f"--volume={int(v * 65536)}"
            self._tuer()
            self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def _tuer(self):
        try:
            if self.proc and self.proc.poll() is None:
                self.proc.terminate()
        except Exception:
            pass
        self.proc = None

    def arreter(self):
        self.tm.stop()
        self._tuer()


# ------------------------------------------------------------------ l'aquarium
class Aquarium(QWidget):
    """Tes prises nagent ici : une de chaque espèce attrapée. Clique sur un poisson pour voir sa fiche."""

    def __init__(self, det, poissons):
        super().__init__()
        self.det = det
        self.poissons = poissons               # la liste complète (POISSONS + NOUVEAUX)
        self.setMinimumHeight(320)
        self.setMouseTracking(True)
        self.nageurs = []
        self.fiche = None
        self.bulles = [(random.random(), random.random(), random.uniform(2, 5)) for _ in range(28)]
        self.tm = QTimer(self, interval=33, timeout=self._tic)
        self.t = 0.0
        self.remplir()

    def remplir(self):
        col = self.det.d.get("collection", {})
        anciens = {n["cle"]: n for n in self.nageurs}
        self.nageurs = []
        rnd = random.Random()
        for cle, nom, emoji, rare, _m, (tmin, tmax) in self.poissons:
            e = col.get(cle)
            if not e or not e.get("n") or cle in ("botte", "bouteille"):
                continue
            if cle in anciens:
                self.nageurs.append(anciens[cle])
                continue
            taille = e.get("max", tmin)
            L = 34 + 70 * math.log(1 + taille) / math.log(1 + 250)
            self.nageurs.append({"cle": cle, "nom": nom, "emoji": emoji, "rare": rare, "L": L,
                                 "x": rnd.uniform(0.12, 0.88), "y": rnd.uniform(0.22, 0.78),
                                 "v": rnd.choice((-1, 1)) * rnd.uniform(0.03, 0.08), "ph": rnd.random() * 6})
        self.update()

    def showEvent(self, e):
        self.remplir()
        self.tm.start()
        super().showEvent(e)

    def hideEvent(self, e):
        self.tm.stop()
        super().hideEvent(e)

    def _tic(self):
        dt = 0.033
        self.t += dt
        for n in self.nageurs:
            n["x"] += n["v"] * dt
            n["y"] += math.sin(self.t * 0.8 + n["ph"]) * 0.01 * dt
            if n["x"] < 0.08 or n["x"] > 0.92:
                n["v"] = -n["v"]
                n["x"] = max(0.081, min(0.919, n["x"]))
        self.update()

    def _rect_eau(self):
        return QRectF(8, 8, self.width() - 16, self.height() - 16)

    def mousePressEvent(self, e):
        r = self._rect_eau()
        pos = e.position()
        best, dmin = None, 1e9
        for n in self.nageurs:
            x, y = r.left() + n["x"] * r.width(), r.top() + n["y"] * r.height()
            d = math.hypot(pos.x() - x, pos.y() - y)
            if d < n["L"] * 0.6 and d < dmin:
                best, dmin = n, d
        self.fiche = best if best is not self.fiche else None
        self.update()

    def mouseMoveEvent(self, e):
        r = self._rect_eau()
        sur = any(math.hypot(e.position().x() - (r.left() + n["x"] * r.width()),
                             e.position().y() - (r.top() + n["y"] * r.height())) < n["L"] * 0.6 for n in self.nageurs)
        self.setCursor(Qt.CursorShape.PointingHandCursor if sur else Qt.CursorShape.ArrowCursor)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._rect_eau()
        t = self.t
        path = QPainterPath()
        path.addRoundedRect(r, 18, 18)
        p.setClipPath(path)
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        g.setColorAt(0, QColor("#6fd0ff"))
        g.setColorAt(1, QColor("#1f6fb8"))
        p.fillRect(r, g)
        p.setPen(Qt.PenStyle.NoPen)
        for k in range(5):                                       # des rayons de lumière
            x = r.left() + r.width() * (0.1 + 0.2 * k) + math.sin(t * 0.3 + k) * 20
            ray = QPainterPath(QPointF(x, r.top()))
            ray.lineTo(QPointF(x + 30, r.top()))
            ray.lineTo(QPointF(x + 90, r.bottom()))
            ray.lineTo(QPointF(x + 40, r.bottom()))
            ray.closeSubpath()
            p.setBrush(QColor(255, 255, 255, 18))
            p.drawPath(ray)
        sable = QPainterPath(QPointF(r.left(), r.bottom() - 30))
        sable.cubicTo(QPointF(r.left() + r.width() * 0.3, r.bottom() - 46), QPointF(r.left() + r.width() * 0.6, r.bottom() - 18),
                      QPointF(r.right(), r.bottom() - 34))
        sable.lineTo(r.bottomRight())
        sable.lineTo(r.bottomLeft())
        sable.closeSubpath()
        p.setBrush(QColor("#e8d29a"))
        p.drawPath(sable)
        p.setBrush(QColor("#8a7a6a"))
        p.drawEllipse(QPointF(r.left() + r.width() * 0.52, r.bottom() - 26), 46, 18)
        for k, fx in enumerate((0.07, 0.11, 0.86, 0.91, 0.33)):  # les algues
            x0 = r.left() + r.width() * fx
            pa = QPainterPath(QPointF(x0, r.bottom() - 20))
            hh = r.height() * (0.35 + 0.1 * (k % 3))
            for s in range(1, 7):
                pa.lineTo(QPointF(x0 + math.sin(t * 1.3 + s * 0.8 + k) * 8, r.bottom() - 20 - hh * s / 6))
            p.setPen(QPen(QColor("#2fa05a"), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(pa)
        p.setPen(QPen(QColor(255, 255, 255, 120), 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for (bx, by, br) in self.bulles:                         # des bulles qui montent
            y = r.bottom() - ((by + t * 0.06 * (br / 3)) % 1.0) * r.height()
            x = r.left() + bx * r.width() + math.sin(t * 2 + by * 9) * 4
            p.drawEllipse(QPointF(x, y), br, br)
        for n in sorted(self.nageurs, key=lambda n: n["L"]):
            x, y = r.left() + n["x"] * r.width(), r.top() + n["y"] * r.height()
            dessiner_espece(p, n["cle"], n["emoji"], x, y, n["L"], math.sin(t + n["ph"]) * 4, t * 8 + n["ph"],
                            1 if n["v"] > 0 else -1, t)
            if n is self.fiche:
                p.setPen(QPen(QColor("#ffd166"), 2.5, Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(x, y), n["L"] * 0.65, n["L"] * 0.45)
        f = QFont()
        f.setPixelSize(22)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(r.left() + 16, r.top() + 10, r.width(), 30), Qt.AlignmentFlag.AlignLeft, tr("Ton aquarium"))
        f.setPixelSize(13)
        f.setBold(False)
        p.setFont(f)
        total = len([x for x in self.poissons if x[0] not in ("botte", "bouteille")])
        p.drawText(QRectF(r.left() + 16, r.top() + 40, r.width(), 22), Qt.AlignmentFlag.AlignLeft,
                   tr("tes prises nagent ici") + f" · {len(self.nageurs)} / {total} " + tr("espèces"))
        if not self.nageurs:
            f.setPixelSize(16)
            p.setFont(f)
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, tr("Il est encore vide : va pêcher, tes prises viendront nager ici !"))
        if self.fiche:
            self._fiche(p, r, self.fiche)
        else:
            f.setPixelSize(12)
            p.setFont(f)
            p.setPen(QColor(255, 255, 255, 200))
            p.drawText(QRectF(r.left(), r.bottom() - 24, r.width() - 16, 20), Qt.AlignmentFlag.AlignRight,
                       tr("Clique sur un poisson pour voir sa fiche"))
        p.end()

    def _fiche(self, p, r, n):
        e = self.det.d.get("collection", {}).get(n["cle"], {})
        cw, ch = 250, 150
        fr = QRectF(r.right() - cw - 14, r.top() + 14, cw, ch)
        p.setPen(QPen(QColor({1: "#9cc3e6", 2: "#b79cf0", 3: "#e8b931"}[n["rare"]]), 3))
        p.setBrush(QColor(255, 250, 242, 240))
        p.drawRoundedRect(fr, 16, 16)
        f = QFont()
        f.setPixelSize(17)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#2e1624"))
        p.drawText(QRectF(fr.left() + 14, fr.top() + 10, cw - 20, 24), Qt.AlignmentFlag.AlignLeft, tr(n["nom"]))
        f.setPixelSize(13)
        f.setBold(False)
        p.setFont(f)
        rec = e.get("max", 0)
        kg = poids_kg(n["cle"], rec)
        lignes = ["★" * n["rare"] + "  " + tr({1: "Commun", 2: "Rare", 3: "Légendaire"}[n["rare"]]),
                  tr("Record :") + f" {str(rec).replace('.', ',')} cm" + (f" · {texte_poids(kg)}" if kg else ""),
                  tr("Pêché") + f" {e.get('n', 0)} " + tr("fois"),
                  tr("Où :") + " " + ", ".join(tr(COINS[c][0]) for c in coin_du_poisson(n["cle"]))]
        if e.get("premier"):
            lignes.append(tr("Première prise :") + " " + e["premier"])
        for i, l in enumerate(lignes):
            p.drawText(QRectF(fr.left() + 14, fr.top() + 40 + i * 21, cw - 20, 20), Qt.AlignmentFlag.AlignLeft, l)
