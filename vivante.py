"""🌱 Ce qui rend Viki plus vivante :
💭 ses pensées muettes · 📝 ses post-it sur le bureau · 🎵 le vrai tempo de ta musique · 📓 son carnet (ce que
tu aimes, pour en reparler). Tout reste sur le PC : rien n'est envoyé, le son n'est jamais enregistré."""
import datetime
import math
import random
import re
import shutil
import subprocess
import threading
import time

from PyQt6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QApplication, QWidget

try:
    from i18n import tr
except Exception:
    def tr(t):
        return t


# =========================================================== 💭 ses pensées
PENSEES = {
    "toujours": ["…je me demande à quoi tu penses.", "…c'est calme, j'aime bien.", "…tiens, une poussière sur l'écran.",
                 "…si j'avais un chat, je l'appellerais Pixel.", "…j'ai oublié ce que je voulais dire.",
                 "…est-ce que les écrans rêvent ?", "…je compte les pixels. 1, 2, 3…",
                 "…je devrais ranger mon coin du bureau.", "…une petite chanson dans la tête.",
                 "…je suis bien, là, avec toi."],
    "matin": ["…le café sent bon, d'ici.", "…une nouvelle journée commence.", "…encore un peu endormie, moi."],
    "midi": ["…ça sent le déjeuner, non ?", "…j'ai un petit creux."],
    "aprem": ["…l'après-midi passe vite.", "…un petit goûter bientôt ?"],
    "soir": ["…la journée a été longue.", "…j'aime bien le soir, c'est doux.", "…qu'est-ce qu'on mange ce soir ?"],
    "nuit": ["…il est tard, quand même.", "…les étoiles doivent être belles ce soir.", "…chut, tout le monde dort."],
    "hiver": ["…brrr, il fait froid.", "…un chocolat chaud, ce serait parfait.", "…j'espère qu'il va neiger."],
    "ete": ["…il fait chaud aujourd'hui.", "…une glace, ce serait bien."],
    "travail": ["…tu travailles bien, je suis fière de toi.", "…je ne fais pas de bruit, promis."],
    "jeu": ["…allez, tu vas y arriver !", "…j'aimerais bien jouer aussi."],
    "video": ["…c'est bien, ce que tu regardes.", "…il me faudrait du pop-corn."],
    "musique": ["…j'adore cette chanson.", "…ça donne envie de danser."],
    "web": ["…tu trouves ce que tu cherches ?", "…internet, c'est grand quand même."],
}


def pensee(heure, mois, cat="", musique=False):
    pool = list(PENSEES["toujours"])
    moment = ("nuit" if heure < 6 or heure >= 23 else "matin" if heure < 11 else "midi" if heure < 14
              else "aprem" if heure < 18 else "soir")
    pool += PENSEES[moment] * 2
    if mois in (12, 1, 2):
        pool += PENSEES["hiver"]
    elif mois in (6, 7, 8):
        pool += PENSEES["ete"]
    if musique:
        pool += PENSEES["musique"] * 2
    if cat in PENSEES:
        pool += PENSEES[cat] * 2
    return random.choice(pool)


# =========================================================== 📝 les post-it
MOTS_POSTIT = [
    ("💧", "N'oublie pas de boire un verre d'eau !"),
    ("🌸", "Tu fais du bon travail aujourd'hui."),
    ("☀️", "Pense à regarder un peu par la fenêtre."),
    ("💪", "Une petite pause pour t'étirer ?"),
    ("🍎", "Un fruit, ce serait une bonne idée."),
    ("✨", "Je suis contente d'être avec toi."),
    ("🎵", "Mets une chanson que tu aimes !"),
    ("😊", "Souris, ça te va bien."),
    ("🌙", "Ce soir, couche-toi un peu plus tôt."),
]
COULEURS_POSTIT = ["#fff59d", "#ffd1dc", "#c8f7c5", "#cde7ff", "#ffe0b2"]


class PostIt(QWidget):
    """Un petit mot collé sur le bureau. Glisse-le où tu veux ; ✕ pour le décoller."""

    def __init__(self, texte, icone="📝", couleur=None, pos=None, ferme=None):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.texte, self.icone = texte, icone
        self.couleur = QColor(couleur or random.choice(COULEURS_POSTIT))
        self.angle = random.uniform(-4, 4)
        self.ferme = ferme
        self._drag = None
        self.setFixedSize(190, 170)
        if pos:
            self.move(pos)
        self._fondu = None                    # il se décolle tout seul après 10 secondes (en fondu)
        QTimer.singleShot(10000, self._partir)

    def _partir(self):
        try:
            if self._drag is not None:            # on est en train de le déplacer : on attend un peu
                return QTimer.singleShot(3000, self._partir)
            self._fondu = QTimer(self)
            self._fondu.timeout.connect(self._fondre)
            self._fondu.start(40)
        except RuntimeError:
            pass

    def _fondre(self):
        o = self.windowOpacity() - 0.06
        if o <= 0.05:
            self._fondu.stop()
            self.decoller()
        else:
            self.setWindowOpacity(o)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2)
        p.rotate(self.angle)
        p.translate(-80, -72)
        r = QRectF(0, 0, 160, 144)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 45))
        p.drawRoundedRect(r.translated(3, 4), 4, 4)                    # ombre
        p.setBrush(self.couleur)
        p.drawRoundedRect(r, 4, 4)
        coin = QPainterPath()                                          # coin corné
        coin.moveTo(160, 124)
        coin.lineTo(140, 144)
        coin.lineTo(160, 144)
        coin.closeSubpath()
        p.setBrush(self.couleur.darker(115))
        p.drawPath(coin)
        p.setBrush(QColor(230, 80, 90, 210))                           # la punaise
        p.drawEllipse(QPointF(80, 8), 6, 6)
        f = QFont()
        f.setPointSizeF(10.5)
        p.setFont(f)
        p.setPen(QColor(60, 45, 40))
        p.drawText(QRectF(12, 20, 136, 104), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                   f"{self.icone}\n{tr(self.texte)}")
        f.setPointSizeF(8.5)
        f.setItalic(True)
        p.setFont(f)
        p.drawText(QRectF(12, 120, 120, 18), Qt.AlignmentFlag.AlignLeft, "— Viki ♡")
        p.setPen(QColor(90, 70, 60, 170))
        f.setItalic(False)
        f.setPointSizeF(10)
        p.setFont(f)
        p.drawText(QRectF(138, 2, 20, 20), Qt.AlignmentFlag.AlignCenter, "✕")

    def _sur_croix(self, pos):
        return pos.x() > self.width() - 40 and pos.y() < 34

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            if self._sur_croix(e.position().toPoint()):
                self.decoller()
                return
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None
        if self.ferme:
            self.ferme(self, False)

    def decoller(self):
        if self.ferme:
            self.ferme(self, True)
        self.close()


# =========================================================== 🎵 le tempo de la musique
class Tempo:
    """Écoute la SORTIE son du PC (pas le micro) quelques secondes pour trouver le tempo. Rien n'est enregistré :
    le son est analysé en mémoire puis oublié."""

    def __init__(self):
        self.bpm = 0.0
        self.phase0 = 0.0          # instant (monotonic) d'un temps fort
        self.vu = 0.0
        self._occupe = False

    @staticmethod
    def dispo():
        return bool(shutil.which("parec") or shutil.which("pw-record"))

    def mesurer(self, secondes=8):
        if self._occupe or not self.dispo():
            return
        self._occupe = True
        threading.Thread(target=self._mesurer, args=(secondes,), daemon=True).start()

    def _mesurer(self, secondes):
        try:
            import numpy as np
            taux = 8000
            if shutil.which("parec"):
                cmd = ["parec", "--device=@DEFAULT_MONITOR@", "--format=s16le", f"--rate={taux}", "--channels=1",
                       "--latency-msec=50"]
            else:
                cmd = ["pw-record", "-P", "{ stream.capture.sink=true }", "--rate", str(taux), "--channels", "1",
                       "--format", "s16", "-"]
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            debut = time.monotonic()
            donnees = p.stdout.read(taux * 2 * secondes)
            p.kill()
            x = np.frombuffer(donnees, dtype=np.int16).astype(np.float32)
            if len(x) < taux * 3 or np.abs(x).mean() < 30:
                return                                         # silence : rien à mesurer
            hop = taux // 100                                  # 10 ms
            n = len(x) // hop
            e = np.log1p(np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(axis=1)))
            o = np.maximum(0, np.diff(e))                      # les attaques (débuts de notes, batterie)
            o -= o.mean()
            ac = np.correlate(o, o, mode="full")[len(o) - 1:]
            lo, hi = int(100 * 60 / 180), int(100 * 60 / 70)   # entre 70 et 180 battements par minute
            if hi >= len(ac):
                return
            lag = lo + int(np.argmax(ac[lo:hi]))
            if ac[lag] <= 0:
                return
            bpm = 6000.0 / lag
            # la phase : où tombent les temps forts dans la dernière seconde
            per = lag
            score = [o[k::per].sum() for k in range(per)]
            k0 = int(np.argmax(score))
            self.phase0 = debut + k0 / 100.0
            self.bpm = round(bpm, 1)
            self.vu = time.monotonic()
        except Exception:
            pass
        finally:
            self._occupe = False

    def battement(self, now):
        """Position dans le temps (0..1) ou None si on ne connaît pas le tempo."""
        if not self.bpm or now - self.vu > 90:
            return None
        per = 60.0 / self.bpm
        return ((now - self.phase0) / per) % 1.0


# =========================================================== 📓 son carnet
def noter(cfg, genre, nom):
    """genre : film / video / jeu / musique / site. Compte combien de fois, et quand."""
    nom = re.sub(r"\s+", " ", (nom or "").strip())[:80]
    if not nom or len(nom) < 2:
        return
    c = cfg.setdefault("carnet", {}).setdefault(genre, {})
    e = c.get(nom) or {"n": 0, "premier": time.time()}
    if time.time() - e.get("dernier", 0) > 30 * 60:        # une fois par séance
        e["n"] = e.get("n", 0) + 1
    e["dernier"] = time.time()
    c[nom] = e
    if len(c) > 150:
        for k in sorted(c, key=lambda k: c[k].get("dernier", 0))[:30]:
            c.pop(k, None)


def oublier(cfg, texte):
    """Retire du carnet ce qui contient ce texte. -> nombre retiré."""
    n = 0
    t = texte.lower().strip()
    for genre, c in (cfg.get("carnet") or {}).items():
        for k in [k for k in c if t and t in k.lower()]:
            c.pop(k, None)
            n += 1
    return n


RAPPELS = {
    "film": ["Hier tu regardais « {} ». Tu l'as fini ? C'était bien ?", "Tu repenses encore à « {} » ?"],
    "video": ["L'autre jour tu regardais « {} ». Ça t'avait plu ?"],
    "jeu": ["Ça avance, « {} » ? Tu y rejoues bientôt ?", "Tu m'as manqué pendant que tu jouais à « {} » !"],
    "musique": ["Tu écoutes souvent « {} ». C'est ta chanson préférée ?", "J'ai « {} » dans la tête, grâce à toi !"],
}


def rappel(cfg):
    """Une phrase qui reparle de ce que tu as aimé ces derniers jours (pas aujourd'hui), ou None."""
    car = cfg.get("carnet") or {}
    maint = time.time()
    choix = []
    for genre, c in car.items():
        if genre not in RAPPELS:
            continue
        for nom, e in c.items():
            age = maint - e.get("dernier", 0)
            if 16 * 3600 < age < 6 * 86400 and nom not in cfg.get("carnet_dits", []):
                choix.append((e.get("n", 1) + (2 if genre == "film" else 0), genre, nom))
    if not choix:
        return None
    choix.sort(reverse=True)
    _, genre, nom = random.choice(choix[:5])
    dits = cfg.setdefault("carnet_dits", [])
    dits.append(nom)
    del dits[:-60]
    return tr(random.choice(RAPPELS[genre])).replace("{}", nom)


def resume(cfg):
    car = cfg.get("carnet") or {}
    noms = {"film": "🎬 Films", "video": "📺 Vidéos", "jeu": "🎮 Jeux", "musique": "🎵 Musique", "site": "🌐 Sites"}
    lignes = []
    for genre, lib in noms.items():
        c = car.get(genre) or {}
        if not c:
            continue
        top = sorted(c.items(), key=lambda kv: (-kv[1].get("n", 0), -kv[1].get("dernier", 0)))[:8]
        lignes.append(tr(lib) + " :")
        lignes += [f"  • {k} ({v.get('n', 1)}×)" for k, v in top]
        lignes.append("")
    if not lignes:
        return tr("Mon carnet est encore vide : je note ce que tu regardes, tes jeux et ta musique au fil des jours.")
    return "\n".join([tr("Ce que je sais de ce que tu aimes :"), ""] + lignes +
                     [tr("(Dis « oublie … » pour que je retire quelque chose, ou « vide ton carnet ».)")])
