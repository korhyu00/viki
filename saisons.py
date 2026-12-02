"""🎄 Les petits évènements de l'année :
- le calendrier de l'Avent (1er → 24 décembre) : une case par jour, une surprise derrière ;
- la guirlande lumineuse en haut de l'écran (décembre → Épiphanie) ;
- la chasse aux œufs à Pâques : des œufs cachés sur ton écran ;
- la citrouille d'Halloween : « bonbon ou un sort ? ».
Tout est local, rien ne bloque : la souris traverse la guirlande."""
import datetime
import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QLinearGradient, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget

try:
    from i18n import tr
except Exception:
    def tr(t):
        return t


# ------------------------------------------------------------------ dates
def paques(annee):
    """Dimanche de Pâques (calcul de Meeus)."""
    a, b, c = annee % 19, annee // 100, annee % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mois = (h + l_ - 7 * m + 114) // 31
    jour = (h + l_ - 7 * m + 114) % 31 + 1
    return datetime.date(annee, mois, jour)


def periode(jour=None):
    """« avent », « noel » (25 déc → 6 janv), « paques » (vendredi → lundi), « halloween », ou ""."""
    j = jour or datetime.date.today()
    if j.month == 12 and j.day <= 24:
        return "avent"
    if (j.month == 12 and j.day >= 25) or (j.month == 1 and j.day <= 6):
        return "noel"
    p = paques(j.year)
    if p - datetime.timedelta(days=2) <= j <= p + datetime.timedelta(days=1):
        return "paques"
    if (j.month == 10 and j.day >= 24) or (j.month == 11 and j.day == 1):
        return "halloween"
    return ""


# ------------------------------------------------------------------ 🎄 calendrier de l'Avent
BLAGUES = ["Que dit un sapin quand il est content ? « J'ai les boules ! »",
           "Pourquoi le Père Noël passe-t-il par la cheminée ? Parce que ça l'amuse de faire du ramonage !",
           "Comment appelle-t-on un chat tombé dans un pot de peinture le jour de Noël ? Un chat-peint de Noël !",
           "Quel est le comble pour un bonhomme de neige ? Avoir les boules… de neige !",
           "Que fait un renne quand il a froid ? Il se met en rennes-plie !",
           "Pourquoi les lutins sont-ils toujours de bonne humeur ? Parce qu'ils sont bien emballés !"]
FAITS = ["Le premier sapin de Noël décoré viendrait d'Alsace, au XVIe siècle.",
         "Les rennes sont les seuls cervidés dont les femelles ont aussi des bois.",
         "Chaque flocon de neige a six branches, mais il n'y en a jamais deux pareils.",
         "La bûche de Noël rappelle la grosse bûche qu'on faisait brûler toute la nuit, autrefois.",
         "Au Japon, beaucoup de familles mangent… du poulet frit à Noël !",
         "Le chocolat chaud était déjà bu par les Aztèques, mais sans sucre et parfois pimenté."]
DOUCEURS = ["Défi douceur : prends un chocolat chaud (ou une tisane) et fais une vraie pause de cinq minutes.",
            "Défi douceur : envoie un petit message gentil à quelqu'un que tu n'as pas vu depuis longtemps.",
            "Défi douceur : mets ta chanson de Noël préférée, et chante (même faux) !",
            "Défi douceur : écris trois choses qui t'ont fait plaisir cette année.",
            "Défi douceur : range une seule chose qui traîne depuis longtemps. Juste une !",
            "Défi douceur : regarde par la fenêtre une minute, sans rien faire."]


def surprise(jour, annee):
    """La surprise de la case : (émoji, texte, cadeau) ; cadeau = ("coquillages", n) / ("graine", clé) / None."""
    if jour == 24:
        return "🎁", "Joyeux réveillon ! Merci d'avoir ouvert toutes les cases avec moi. Je t'offre 30 coquillages 🐚 !", \
            ("coquillages", 30)
    rnd = random.Random(f"avent{annee}-{jour}")
    sorte = ["blague", "fait", "douceur", "coquillages", "graine", "blague", "fait", "douceur"][jour % 8]
    if sorte == "blague":
        return "😄", rnd.choice(BLAGUES), None
    if sorte == "fait":
        return "💡", rnd.choice(FAITS), None
    if sorte == "douceur":
        return "☕", rnd.choice(DOUCEURS), None
    if sorte == "coquillages":
        n = rnd.choice((5, 8, 10))
        return "🐚", f"{n} coquillages pour ton coin détente !", ("coquillages", n)
    g = rnd.choice(("fraise", "tomate", "tournesol", "citrouille"))
    return "🌱", f"Une graine de {g} pour ton jardin !", ("graine", g)


class AventFenetre(QWidget):
    """24 cases dans un joli désordre ; on ouvre celle du jour (et celles qu'on a oubliées)."""

    def __init__(self, comp):
        super().__init__(None, Qt.WindowType.Window)
        self.comp = comp
        self.setWindowTitle(tr("🎄 Calendrier de l'Avent") + " — " + comp.char.get("name", "Viki"))
        self.resize(620, 560)
        self.setMouseTracking(True)
        self.annee = datetime.date.today().year
        self.ordre = list(range(1, 25))
        random.Random(f"ordre{self.annee}").shuffle(self.ordre)
        self.survol = -1
        self.anim = {}                       # case -> moment où elle s'est ouverte
        self.horloge = QTimer(self, interval=33, timeout=self.update)
        self.horloge.start()

    def _ouvertes(self):
        return self.comp.cfg.setdefault("avent", {}).setdefault(str(self.annee), [])

    def _possible(self, n):
        j = datetime.date.today()
        return (j.month == 12 and j.day >= n) or (j.month == 1 and j.year == self.annee + 1)

    def _rects(self):
        w, h = self.width(), self.height()
        haut = 70
        cw, ch = (w - 40) / 6, (h - haut - 30) / 4
        return [QRectF(20 + (k % 6) * cw + 5, haut + (k // 6) * ch + 5, cw - 10, ch - 10) for k in range(24)]

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        t = time.monotonic()
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor("#163a2c"))
        g.setColorAt(1, QColor("#0d241b"))
        p.fillRect(QRectF(0, 0, w, h), g)
        rnd = random.Random(2)
        p.setPen(Qt.PenStyle.NoPen)
        for _ in range(50):                                    # la neige qui tombe doucement
            x = (rnd.random() * w + math.sin(t * 0.6 + rnd.random() * 6) * 10) % w
            y = (rnd.random() * h + t * (8 + rnd.random() * 12)) % h
            p.setBrush(QColor(255, 255, 255, 160))
            p.drawEllipse(QPointF(x, y), 1.6, 1.6)
        f = QFont()
        f.setPixelSize(24)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#ffd166"))
        p.drawText(QRectF(0, 14, w, 40), Qt.AlignmentFlag.AlignCenter, "🎄 " + tr("Calendrier de l'Avent") + " 🎄")
        ouvertes = self._ouvertes()
        couleurs = ["#c0392b", "#1e8449", "#a93226", "#196f3d", "#b03a2e", "#7d3c98"]
        for k, r in enumerate(self._rects()):
            n = self.ordre[k]
            ouverte = n in ouvertes
            dispo = self._possible(n)
            if ouverte:
                u = min(1.0, (t - self.anim.get(n, t - 1)) / 0.5)
                p.setBrush(QColor("#fff8e7"))
                p.setPen(QPen(QColor("#d4a017"), 2))
                p.drawRoundedRect(r, 10, 10)
                emo = surprise(n, self.annee)[0]
                f.setPixelSize(int(r.height() * 0.42 * (0.4 + 0.6 * u)))
                p.setFont(f)
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, emo)
                f.setPixelSize(12)
                p.setFont(f)
                p.setPen(QColor("#8a6d1f"))
                p.drawText(r.adjusted(6, 4, -6, -4), Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, str(n))
                continue
            c = QColor(couleurs[n % len(couleurs)])
            if not dispo:
                c = c.darker(160)
            gg = QLinearGradient(r.topLeft(), r.bottomRight())
            gg.setColorAt(0, c.lighter(120))
            gg.setColorAt(1, c)
            p.setBrush(gg)
            p.setPen(QPen(QColor("#ffd166") if k == self.survol and dispo else QColor(255, 255, 255, 60),
                          3 if k == self.survol and dispo else 1.5))
            p.drawRoundedRect(r, 10, 10)
            p.setPen(QPen(QColor(255, 215, 120, 150), 2))             # le ruban
            p.drawLine(QPointF(r.center().x(), r.top()), QPointF(r.center().x(), r.bottom()))
            p.drawLine(QPointF(r.left(), r.center().y()), QPointF(r.right(), r.center().y()))
            f.setPixelSize(int(r.height() * 0.36))
            p.setFont(f)
            p.setPen(QColor("#ffffff") if dispo else QColor(255, 255, 255, 110))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, str(n))
            if dispo and datetime.date.today().day == n:             # celle du jour brille
                a = int(120 + 100 * math.sin(t * 4))
                p.setPen(QPen(QColor(255, 236, 140, a), 3))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(r.adjusted(-3, -3, 3, 3), 12, 12)

    def _ici(self, pos):
        for k, r in enumerate(self._rects()):
            if r.contains(pos):
                return k
        return -1

    def mouseMoveEvent(self, e):
        self.survol = self._ici(e.position())
        n = self.ordre[self.survol] if self.survol >= 0 else 0
        self.setCursor(Qt.CursorShape.PointingHandCursor if n and self._possible(n) and n not in self._ouvertes()
                       else Qt.CursorShape.ArrowCursor)

    def mousePressEvent(self, e):
        k = self._ici(e.position())
        if k < 0:
            return
        n = self.ordre[k]
        if n in self._ouvertes():
            return self.comp.say(surprise(n, self.annee)[1])
        if not self._possible(n):
            return self.comp.say(f"Patience ! La case {n} s'ouvrira le {n} décembre. 😉")
        self.ouvrir(n)

    def ouvrir(self, n):
        self._ouvertes().append(n)
        self.anim[n] = time.monotonic()
        emo, txt, cadeau = surprise(n, self.annee)
        c = self.comp
        try:
            c.son("bon", 0.5)
        except Exception:
            pass
        if cadeau:
            d = c.cfg.setdefault("detente", {})
            if cadeau[0] == "coquillages":
                d["coquillages"] = int(d.get("coquillages", 10)) + cadeau[1]
            else:
                g = d.setdefault("graines", {})
                g[cadeau[1]] = int(g.get(cadeau[1], 0)) + 1
        try:
            c.sauver_cfg()
        except Exception:
            pass
        c.say(f"{emo} Case {n} : {txt}")
        if n == 24 and hasattr(c, "confetti"):
            c.confetti(6)
        try:
            import souvenirs
            souvenirs.ajouter(c, f"Case {n} du calendrier de l'Avent", self, "🎄")
        except Exception:
            pass


def case_du_jour_a_ouvrir(cfg, jour=None):
    j = jour or datetime.date.today()
    return j.month == 12 and j.day <= 24 and j.day not in (cfg.get("avent") or {}).get(str(j.year), [])


# ------------------------------------------------------------------ ✨ la guirlande en haut de l'écran
class Guirlande(QWidget):
    """Des ampoules qui clignotent le long du haut de l'écran. La souris passe au travers."""

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput |
                         Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        scr = QGuiApplication.primaryScreen().availableGeometry()
        self.setGeometry(scr.x(), scr.y(), scr.width(), 46)
        self.t0 = time.monotonic()
        self.horloge = QTimer(self, interval=120, timeout=self.update)
        self.horloge.start()
        self.fin = QTimer(self, singleShot=True, timeout=self.disparaitre)

    def montrer(self, minutes=5):
        """Elle s'allume quelques minutes, puis s'en va toute seule (pour ne pas gêner)."""
        self.setWindowOpacity(1.0)
        self.show()
        self.fin.start(int(minutes * 60 * 1000))

    def disparaitre(self):
        self.fin.stop()
        pas = [0.0]

        def fondu():
            pas[0] += 0.08
            if pas[0] >= 1:
                self.hide()
                self.setWindowOpacity(1.0)
                return
            self.setWindowOpacity(1 - pas[0])
            QTimer.singleShot(80, fondu)
        fondu()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        t = time.monotonic() - self.t0
        pas = 46
        n = int(w / pas) + 2
        fil = []
        for k in range(n + 1):
            x = k * pas
            fil.append(QPointF(x, 8 + 10 * abs(math.sin(k * math.pi / 3))))
        p.setPen(QPen(QColor(40, 70, 40, 220), 2.2))
        for a, b in zip(fil, fil[1:]):
            p.drawLine(a, b)
        couleurs = ["#ff4d4d", "#ffd84d", "#4dd2ff", "#7dff6b", "#ff7ae0"]
        for k, pt in enumerate(fil):
            c = QColor(couleurs[k % len(couleurs)])
            allume = (int(t * 2) + k) % 3 != 0
            if allume:
                halo = QRadialGradient(pt.x(), pt.y() + 12, 16)
                hc = QColor(c)
                hc.setAlpha(110)
                halo.setColorAt(0, hc)
                hc.setAlpha(0)
                halo.setColorAt(1, hc)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(halo)
                p.drawEllipse(QPointF(pt.x(), pt.y() + 12), 16, 16)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#3a5a3a"))
            p.drawRect(QRectF(pt.x() - 2.5, pt.y(), 5, 5))
            p.setBrush(c if allume else c.darker(220))
            p.drawEllipse(QRectF(pt.x() - 5, pt.y() + 4, 10, 15))


# ------------------------------------------------------------------ 🥚 la chasse aux œufs
class Oeuf(QWidget):
    def __init__(self, chasse, x, y, couleur):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.chasse, self.couleur = chasse, QColor(couleur)
        self.setFixedSize(40, 50)
        self.move(int(x), int(y))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("🥚")

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QLinearGradient(0, 0, 40, 50)
        g.setColorAt(0, self.couleur.lighter(140))
        g.setColorAt(1, self.couleur)
        p.setPen(QPen(self.couleur.darker(140), 1.5))
        p.setBrush(g)
        p.drawEllipse(QRectF(4, 3, 32, 44))
        p.setPen(QPen(QColor(255, 255, 255, 200), 2.5))
        p.drawLine(QPointF(8, 22), QPointF(32, 22))
        p.setPen(QPen(QColor(255, 255, 255, 160), 2))
        for x in (12, 20, 28):
            p.drawPoint(QPointF(x, 32))

    def mousePressEvent(self, _e):
        self.chasse.trouve(self)


class ChasseOeufs:
    """Des œufs cachés un peu partout sur l'écran : trouve-les tous !"""

    def __init__(self, comp, n=8):
        self.comp = comp
        scr = QGuiApplication.primaryScreen().availableGeometry()
        rnd = random.Random()
        couleurs = ["#ff8fb8", "#ffd166", "#8fd18a", "#8fc8ff", "#c9a7ff", "#ffa36b"]
        self.oeufs = []
        for k in range(n):
            x = rnd.randint(scr.x() + 20, scr.x() + scr.width() - 70)
            y = rnd.randint(scr.y() + 60, scr.y() + scr.height() - 80)
            o = Oeuf(self, x, y, couleurs[k % len(couleurs)])
            o.show()
            self.oeufs.append(o)
        self.trouves, self.total = 0, n
        comp.say(f"🥚 J'ai caché {n} œufs sur ton écran ! Trouve-les tous… Regarde bien dans les coins !")

    def trouve(self, o):
        if o not in self.oeufs:
            return
        self.oeufs.remove(o)
        o.hide()
        o.deleteLater()
        self.trouves += 1
        c = self.comp
        try:
            c.son("paire", 0.5)
        except Exception:
            pass
        d = c.cfg.setdefault("detente", {})
        d["coquillages"] = int(d.get("coquillages", 10)) + 2
        if not self.oeufs:
            c.say(f"Bravo, tu as trouvé les {self.total} œufs ! {self.total * 2} coquillages pour toi. 🐣")
            if hasattr(c, "confetti"):
                c.confetti(4)
            try:
                import souvenirs
                souvenirs.ajouter(c, f"Chasse aux œufs : les {self.total} œufs trouvés !", None, "🥚")
            except Exception:
                pass
        elif self.trouves in (1, self.total // 2):
            c.say(f"Et de {self.trouves} ! Encore {len(self.oeufs)}…")
        try:
            c.sauver_cfg()
        except Exception:
            pass

    def fin(self):
        for o in self.oeufs:
            o.hide()
            o.deleteLater()
        self.oeufs = []


# ------------------------------------------------------------------ 🎃 la citrouille d'Halloween
SORTS = ["Abracadabra… tu vas avoir une très bonne journée !", "Hou hou ! Un sort de chatouilles pour toi !",
         "Je te jette un sort… de bonne humeur jusqu'à ce soir !", "Brrr… un fantôme est passé ! Non, c'était moi. Hihi.",
         "Sort lancé : ton prochain café sera le meilleur de la semaine !"]


class Citrouille(QWidget):
    """Une citrouille posée en bas de l'écran : « bonbon ou un sort ? »"""

    def __init__(self, comp):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.comp = comp
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(84, 76)
        scr = QGuiApplication.primaryScreen().availableGeometry()
        self.move(scr.x() + 30, scr.y() + scr.height() - 96)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tr("Bonbon ou un sort ?"))
        self.t0 = time.monotonic()
        self.horloge = QTimer(self, interval=80, timeout=self.update)
        self.horloge.start()
        self.dernier = 0.0

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = time.monotonic() - self.t0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 50))
        p.drawEllipse(QRectF(10, 64, 64, 10))
        for dx, larg in ((-16, 34), (16, 34), (0, 40)):
            g = QRadialGradient(42 + dx, 34, 30)
            g.setColorAt(0, QColor("#ffad42"))
            g.setColorAt(1, QColor("#d9660b"))
            p.setBrush(g)
            p.drawEllipse(QRectF(42 + dx - larg / 2, 14, larg, 54))
        p.setBrush(QColor("#4f7a28"))
        p.drawRoundedRect(QRectF(38, 4, 8, 14), 3, 3)
        lueur = QColor(255, 230, 120, int(180 + 70 * math.sin(t * 5)))
        p.setBrush(lueur)
        from PyQt6.QtGui import QPolygonF
        p.drawPolygon(QPolygonF([QPointF(26, 32), QPointF(34, 24), QPointF(38, 34)]))
        p.drawPolygon(QPolygonF([QPointF(58, 32), QPointF(50, 24), QPointF(46, 34)]))
        p.drawPolygon(QPolygonF([QPointF(24, 46), QPointF(32, 52), QPointF(42, 47), QPointF(52, 52), QPointF(60, 46),
                                 QPointF(52, 58), QPointF(32, 58)]))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.RightButton:
            self.hide()
            return
        if time.monotonic() - self.dernier < 3:
            return
        self.dernier = time.monotonic()
        c = self.comp
        if random.random() < 0.6:
            d = c.cfg.setdefault("detente", {})
            d["coquillages"] = int(d.get("coquillages", 10)) + 1
            try:
                c.sauver_cfg()
                c.son("bon", 0.4)
            except Exception:
                pass
            c.say(random.choice(["🍬 Bonbon ! Tiens, un coquillage pour toi.", "🍭 Un bonbon (et un coquillage) !",
                                 "🍫 Du chocolat ! Enfin… un coquillage, c'est pareil, non ?"]))
        else:
            c.say("🪄 " + random.choice(SORTS))
