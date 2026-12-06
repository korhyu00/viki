"""🌿 Le coin détente de Viki : un petit jeu tranquille, sans stress et sans échec.
🎣 la pêche (une collection à compléter, des bouteilles à la mer), 🌱 le jardin (il pousse en vrai, même quand
Viki est fermée), ✏️ le dessin du jour (un thème par jour, une galerie). On gagne des coquillages 🐚 pour
acheter des graines. Tout reste sur le PC."""
import datetime
import math
import random
import time
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                             QScrollArea, QTabWidget, QToolButton, QVBoxLayout, QWidget)

try:
    from i18n import tr
except Exception:
    def tr(t):
        return t

# ------------------------------------------------------------------ données
# (clé, nom, émoji, rareté 1-3, moment : "tout" / "jour" / "nuit", taille min-max en cm)
POISSONS = [
    ("gardon", "Gardon", "🐟", 1, "tout", (10, 25)), ("perche", "Perche", "🐟", 1, "jour", (15, 35)),
    ("carpe", "Carpe", "🐟", 1, "tout", (30, 70)), ("truite", "Truite", "🐟", 1, "jour", (20, 50)),
    ("sardine", "Sardine", "🐟", 1, "tout", (10, 20)), ("crevette", "Crevette", "🦐", 1, "tout", (3, 10)),
    ("crabe", "Crabe", "🦀", 1, "tout", (5, 20)), ("brochet", "Brochet", "🐟", 2, "jour", (40, 100)),
    ("saumon", "Saumon", "🐟", 2, "tout", (50, 90)), ("clown", "Poisson-clown", "🐠", 2, "jour", (6, 11)),
    ("lune", "Poisson-lune", "🐡", 2, "nuit", (20, 60)), ("calmar", "Calmar", "🦑", 2, "nuit", (20, 60)),
    ("tortue", "Tortue (relâchée !)", "🐢", 2, "tout", (20, 50)), ("pieuvre", "Pieuvre", "🐙", 3, "nuit", (30, 90)),
    ("koi", "Carpe koï dorée", "🎏", 3, "jour", (40, 80)), ("requin", "Petit requin", "🦈", 3, "nuit", (60, 150)),
    ("dauphin", "Dauphin (il dit bonjour !)", "🐬", 3, "jour", (150, 250)),
    ("botte", "Vieille botte", "👢", 1, "tout", (25, 30)), ("bouteille", "Bouteille à la mer", "🍾", 2, "tout", (25, 35)),
]
try:                                          # 🎣 les poissons des nouveaux coins (mer, lac gelé, rivière de nuit)
    import peche_plus as PP
    POISSONS += PP.NOUVEAUX
except Exception:
    PP = None
VALEUR = {1: 2, 2: 6, 3: 20}


# ------------------------------------------------------------------ le personnage sans arme, en pose (pêche, feu de camp)
class MusiqueJardin:
    """🎵 Les petites musiques de la détente (jardin_musique.py), en boucle, tout doucement :
    « jardin » (lo-fi), « feu » (piano au coin du feu), « nuit » (nappes rêveuses de la pêche de nuit)."""

    def __init__(self, comp, style="jardin"):
        self.comp = comp
        self.style = style
        self.proc = None
        self.tm = QTimer()
        self.tm.timeout.connect(self._rejouer)
        self._prete = False

    def actif(self):
        cfg = getattr(self.comp, "cfg", {}) or {}
        return (cfg.get("sons_jeux", True) and cfg.get("peche_son", True)
                and cfg.get("musique_detente", cfg.get("jardin_musique", True))
                and not (hasattr(self.comp, "is_muted") and self.comp.is_muted()))

    def jouer(self, style=None):
        if style and style != self.style:
            self.arreter()
            self.style, self._prete = style, False
        if self.proc is not None and self.proc.poll() is None:
            return
        import threading

        def fabriquer():                                  # la 1re fois, le morceau est composé (quelques secondes)
            try:
                import jardin_musique as JM
                JM.chemin(self.style)
                self._prete = True
            except Exception:
                pass
        if not self._prete:
            th = threading.Thread(target=fabriquer, daemon=True)
            th.start()
            QTimer.singleShot(500, self._attendre)
        else:
            self._rejouer()

    def _attendre(self):
        if self._prete:
            self._rejouer()
        elif not getattr(self, "_stop", False):
            QTimer.singleShot(500, self._attendre)

    def _rejouer(self):
        import subprocess
        try:
            if not self.actif() or not self._prete:
                return
            import jardin_musique as JM
            cmd = self.comp._play_cmd(JM.chemin(self.style)) if getattr(self.comp, "player_cmd", None) else None
            if not cmd:
                return
            v = max(0.03, min(1.0, float(self.comp.cfg.get("volume", 0.35)) * 0.45))
            if cmd[0] == "pw-play":
                cmd[2] = f"{v:.2f}"
            elif cmd[0] == "paplay":
                cmd[1] = f"--volume={int(v * 65536)}"
            self._tuer()
            self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.tm.start(int(JM.duree(self.style) * 1000))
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


def _avatar_dessine(comp, pose, tenue=""):
    """Redessine le personnage dessiné (Viki manga, Brasier, ceux des extensions) SANS son arme, dans une pose :
    « peche » (il tient la canne à deux mains), « feu » (une guimauve sur un bâton), « boit » (une tasse), « dort ».
    Avec « _assis » au bout (« peche_assis »…), il est assis en tailleur, posé tranquille.
    Renvoie (QPixmap, {point: (fx, fy)}) — les points en fraction de l'image — ou None si ce n'est pas un dessin."""
    import sys as _sys
    from PyQt6.QtGui import QImage, QPixmap
    rd = (comp.__dict__.get("vanim") or {}).get("rendu")
    d0 = getattr(rd, "d", None)
    if d0 is None or not hasattr(d0, "articulations") or not hasattr(d0, "dessin_complet"):
        return None
    cls = type(d0)
    mod = _sys.modules.get(cls.__module__)
    L_, H_ = float(getattr(mod, "L", 600.0)), float(getattr(mod, "H", 1500.0))
    d = cls()
    d.arme_id = ""

    class _E:
        parle = joie = surprise = triste = colere = timide = vertige = musique = marche = inactif = False
        dort = False
        bouche, react, react_t, activite, regard = 0.0, "", 0.0, "", (0.0, 0.0)
    e = _E()
    e.tenue = tenue if tenue in getattr(d, "tenues", {}) else ""
    d.prochain_cligne = d.prochain_tic = 1e9
    for i in range(60):
        d.animer(e, 100 + i * 0.05)
    d.vu = 100.0
    assis = pose.endswith("_assis")
    pose = pose.replace("_assis", "")
    LW, LH = 1000, 1500                                   # plus large que le personnage : la canne dépasse
    img = QImage(LW, LH, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(600 / L_, 1500 / H_)
    p.translate(L_ / 2, H_)
    p.scale(0.9, 0.9)
    p.translate(-L_ / 2, -H_)
    if assis:
        p.translate(0, 330)                               # assis par terre : tout le corps descend
    T = p.transform()
    A = d.articulations()
    if assis:                                             # les jambes croisées en tailleur
        b = A["bassin"]
        for c, s_ in (("g", -1), ("d", 1)):
            h_ = A["hanche_" + c]
            g_ = QPointF(h_.x() + s_ * 205, h_.y() + 150)
            A["genou_" + c] = g_
            A["pied_" + c] = QPointF(b.x() - s_ * 45, g_.y() + 40)
    ep = A["ep_d"]
    pts = {}

    def bras(dx1, dy1, dx2, dy2):
        co = QPointF(ep.x() + dx1, ep.y() + dy1)
        m = QPointF(co.x() + dx2, co.y() + dy2)
        A["coude_d"], A["main_d"] = co, m
        A["ang_main_d"] = math.degrees(math.atan2(dx2, dy2))
        return m
    canne = None
    if pose == "peche":                                   # la canne tenue à deux mains, devant lui, vers le lac
        b = A["bassin"]
        u = QPointF(0.6, -0.8)
        mg = QPointF(b.x() + 10, b.y() - 70)              # la main du bas, sur la poignée
        md = QPointF(mg.x() + u.x() * 150, mg.y() + u.y() * 150)   # la main du haut
        eg, ed = A["ep_g"], A["ep_d"]
        cg = QPointF(eg.x() - 25, (eg.y() + mg.y()) / 2 + 40)
        cd = QPointF(ed.x() + 85, (ed.y() + md.y()) / 2 + 40)
        A["coude_g"], A["main_g"] = cg, mg
        A["coude_d"], A["main_d"] = cd, md
        A["ang_main_g"] = math.degrees(math.atan2(mg.x() - cg.x(), mg.y() - cg.y()))
        A["ang_main_d"] = math.degrees(math.atan2(md.x() - cd.x(), md.y() - cd.y()))
        bout = QPointF(mg.x() + u.x() * 640, mg.y() + u.y() * 640)
        canne = (QPointF(mg.x() - u.x() * 70, mg.y() - u.y() * 70), bout, u, mg, md)
        pts["bout"] = bout
        pts["main"] = md
    elif pose == "feu":                                   # une guimauve à griller, bâton vers le feu
        m = bras(50, 140, 100, 40)
        u = QPointF(0.84, 0.54)
        bout = QPointF(m.x() + u.x() * 300, m.y() + u.y() * 300)
        p.setPen(QPen(QColor("#6b4423"), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(m.x() - u.x() * 30, m.y() - u.y() * 30), bout)
        pts["bout"] = bout
        pts["main"] = m
    elif pose == "boit":                                  # la tasse près de la bouche
        m = bras(10, 150, -60, -120)
        pts["main"] = m
    elif pose == "arrose":                                # 🚿 l'arrosoir tendu devant elle
        m = bras(70, 130, 130, 10)
        pts["main"] = m
    elif pose == "panier":                                # 🧺 le panier au bout du bras
        m = bras(40, 160, 30, 150)
        pts["main"] = m
    elif pose == "jardine":                               # 🌱 la petite pelle, penchée vers la terre
        m = bras(60, 140, 110, 90)
        pts["main"] = m
    else:
        pts["main"] = A["main_d"]
    tn = d.tenues.get(e.tenue, d.tenues[""])
    yeux = "ferme" if pose == "dort" else "normal"
    p.save()
    try:
        d.dessin_complet(p, A, {"yeux": yeux, "bouche": "dodo" if pose == "dort" else "sourire", "sourcils": 0.0,
                                "paupiere": 1.0 if pose == "dort" else 0.0}, tn, e, 100.0)
    except Exception:
        p.end()
        return None
    p.restore()
    if canne is not None:                                 # la canne devant lui, les deux mains par-dessus
        a0, bout, u, mg, md = canne
        p.setPen(QPen(QColor("#111111"), 15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(a0, bout)
        p.setPen(QPen(QColor("#3b2418"), 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(a0, bout)
        p.setPen(QPen(QColor("#2a2a2a"), 18, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(a0, QPointF(mg.x() + u.x() * 40, mg.y() + u.y() * 40))      # la poignée en liège sombre
        p.setPen(QPen(QColor("#111111"), 4))
        p.setBrush(QColor("#c9c9d4"))
        p.drawEllipse(QPointF(mg.x() + u.x() * 75 + 16, mg.y() + u.y() * 75 + 10), 20, 20)   # le moulinet
        for c in ("g", "d"):
            try:
                d.main(p, A["main_" + c], A["ang_main_" + c], None)
            except Exception:
                pass
    if pose == "arrose":                                  # l'arrosoir vert, penché, avec son bec
        m = pts["main"]
        p.save()
        p.translate(m.x() + 40, m.y() + 30)
        p.rotate(18)
        p.setPen(QPen(QColor("#111111"), 6))
        p.setBrush(QColor("#3fa66a"))
        p.drawRoundedRect(QRectF(-70, -40, 140, 110), 18, 18)
        bec = QPainterPath(QPointF(60, -10))
        bec.lineTo(QPointF(190, -80))
        bec.lineTo(QPointF(200, -64))
        bec.lineTo(QPointF(64, 18))
        bec.closeSubpath()
        p.drawPath(bec)
        p.drawEllipse(QPointF(204, -74), 22, 14)          # la pomme d'arrosoir
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(-50, -100, 100, 100), 0, 180 * 16)   # l'anse
        p.restore()
        pts["bec"] = QPointF(m.x() + 40 + 230, m.y() + 30 + 0)
    elif pose == "panier":                                # le panier en osier, avec des légumes
        m = pts["main"]
        p.setPen(QPen(QColor("#111111"), 6))
        p.setBrush(QColor("#c98a4a"))
        pan = QPainterPath(QPointF(m.x() - 90, m.y() + 20))
        pan.lineTo(QPointF(m.x() + 90, m.y() + 20))
        pan.lineTo(QPointF(m.x() + 70, m.y() + 130))
        pan.lineTo(QPointF(m.x() - 70, m.y() + 130))
        pan.closeSubpath()
        for c, dx in (("#e8412f", -40), ("#ff9f1c", 10), ("#6ab04c", 50)):
            p.setBrush(QColor(c))
            p.drawEllipse(QPointF(m.x() + dx, m.y() + 12), 30, 26)
        p.setBrush(QColor("#c98a4a"))
        p.drawPath(pan)
        p.setPen(QPen(QColor("#8a5a2a"), 4))
        for k in range(1, 4):
            p.drawLine(QPointF(m.x() - 86 + k * 4, m.y() + 20 + k * 27), QPointF(m.x() + 86 - k * 4, m.y() + 20 + k * 27))
        p.setPen(QPen(QColor("#111111"), 7))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(m.x() - 80, m.y() - 60, 160, 150), 20 * 16, 140 * 16)   # l'anse
    elif pose == "jardine":                               # la petite pelle
        m = pts["main"]
        p.setPen(QPen(QColor("#111111"), 6))
        p.setBrush(QColor("#8a5a2a"))
        p.drawRoundedRect(QRectF(m.x() - 12, m.y() - 10, 24, 70), 10, 10)
        p.setBrush(QColor("#b8c4cc"))
        pel = QPainterPath(QPointF(m.x() - 26, m.y() + 56))
        pel.lineTo(QPointF(m.x() + 26, m.y() + 56))
        pel.quadTo(QPointF(m.x() + 24, m.y() + 130), QPointF(m.x(), m.y() + 150))
        pel.quadTo(QPointF(m.x() - 24, m.y() + 130), QPointF(m.x() - 26, m.y() + 56))
        p.drawPath(pel)
    if pose == "boit":                                    # la tasse fumante, devant la main
        m = pts["main"]
        p.setPen(QPen(QColor("#111111"), 5))
        p.setBrush(QColor("#d7263d"))
        p.drawRoundedRect(QRectF(m.x() - 44, m.y() - 78, 88, 98), 14, 14)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(m.x() + 52, m.y() - 30), 20, 26)
        p.setBrush(QColor("#5a3a22"))
        p.drawEllipse(QPointF(m.x(), m.y() - 76), 40, 10)
        pts["tasse"] = QPointF(m.x(), m.y() - 90)
    if hasattr(A.get("tete"), "x"):
        pts["tete"] = A["tete"]
    p.end()
    out = {}
    for k, v in pts.items():
        q = T.map(v)
        out[k] = (q.x() / LW, q.y() / LH)
    return QPixmap.fromImage(img), out
MESSAGES = ["Tu fais de ton mieux, et c'est déjà beaucoup.", "Aujourd'hui, prends le temps de respirer.",
            "Quelqu'un pense à toi en ce moment.", "Les petites victoires comptent aussi.",
            "Bois un verre d'eau, ton corps te dira merci.", "Il n'y a pas de bon rythme : il y a le tien.",
            "Une pause, ce n'est pas du temps perdu.", "Tu as le droit d'être fier de toi.",
            "Demain est une nouvelle page.", "Souris : même un petit sourire change la journée."]
# (clé, nom, émoji mûr, minutes pour pousser, prix de la graine, gain à la récolte)
GRAINES = [("salade", "Salade", "🥬", 60, 2, 6), ("carotte", "Carotte", "🥕", 120, 3, 9),
           ("fraise", "Fraise", "🍓", 180, 4, 13), ("tomate", "Tomate", "🍅", 240, 5, 17),
           ("tournesol", "Tournesol", "🌻", 360, 6, 24), ("citrouille", "Citrouille", "🎃", 720, 8, 40),
           ("muguet", "Muguet", "🌼", 200, 4, 15), ("pasteque", "Pastèque", "🍉", 600, 7, 34),
           ("sapin", "Petit sapin", "🎄", 480, 7, 32)]
# 🍂 les graines de saison : on ne les trouve qu'à leur saison (celles déjà achetées restent)
GRAINE_SAISON = {"muguet": "printemps", "pasteque": "ete", "citrouille": "automne", "sapin": "hiver"}


def saison(jour=None):
    m = (jour or datetime.date.today()).month
    return "hiver" if m in (12, 1, 2) else "printemps" if m in (3, 4, 5) else "ete" if m in (6, 7, 8) else "automne"
PARCELLES = 6
THEMES = ["un chat qui dort", "ta boisson préférée", "un monstre gentil", "la vue de ta fenêtre", "un robot amoureux",
          "ton plat préféré", "une maison dans un arbre", "un animal avec un chapeau", "la mer", "un dragon minuscule",
          "ton jeu vidéo préféré (à ta façon)", "une plante bizarre", "le ciel ce soir", "une créature des nuages",
          "un objet de ta chambre", "un fantôme timide", "ton humeur du jour", "une fusée", "un dessert géant",
          "un paysage d'hiver", "un poisson extraordinaire", "une ville du futur", "ton animal idéal",
          "un personnage inventé", "un pique-nique", "la pluie", "une étoile filante", "un champignon magique",
          "Viki en vacances", "quelque chose qui te rend heureux"]


def _aujourdhui():
    return datetime.date.today().isoformat()


def theme_du_jour():
    return random.Random("theme" + _aujourdhui()).choice(THEMES)


def est_nuit():
    h = datetime.datetime.now().hour
    return h < 7 or h >= 20


def tirer_poisson():
    """Un poisson au hasard, selon la rareté et le moment de la journée."""
    nuit = est_nuit()
    pool = [p for p in POISSONS if p[4] == "tout" or (p[4] == "nuit") == nuit]
    poids = [{1: 60, 2: 14, 3: 3}[p[3]] for p in pool]
    p = random.choices(pool, poids)[0]
    taille = round(random.uniform(*p[5]), 1)
    return p, taille


# ------------------------------------------------------------------ le ciel et l'eau, selon l'heure
PALETTES = {
    "jour": {"ciel": ("#79c2f2", "#ffe9f1"), "eau": ("#5ba6e8", "#1f538e"), "astre": "#ffd166",
             "mont": ("#a9c1e6", "#86a2d0"), "colline": "#71c08e", "arbres": "#3e8e5e", "berge": "#79bd66",
             "terre": "#8a6a45", "nuage": (255, 255, 255, 225)},
    "soir": {"ciel": ("#4b4aa0", "#ffb48a"), "eau": ("#6a5fae", "#25286b"), "astre": "#ff8a5c",
             "mont": ("#8f6eaa", "#6d5497"), "colline": "#5b8b6a", "arbres": "#2f5f4f", "berge": "#5f9a5a",
             "terre": "#6a4f35", "nuage": (255, 210, 200, 200)},
    "nuit": {"ciel": ("#0d1440", "#3a2f6e"), "eau": ("#1d396c", "#0a1534"), "astre": "#fff6c8",
             "mont": ("#2b3163", "#202653"), "colline": "#24443a", "arbres": "#15302a", "berge": "#2d5838",
             "terre": "#4a3a28", "nuage": (190, 190, 230, 60)},
}


def moment():
    h = datetime.datetime.now().hour
    return "nuit" if est_nuit() else "soir" if h >= 17 else "jour"


def dessiner_ciel(p, w, h, bas, t, pal, nuit):
    """Ciel, astre (et son halo), étoiles ou nuages, oiseaux : le fond commun à la pêche et au jardin."""
    g = QLinearGradient(0, 0, 0, bas)
    g.setColorAt(0, QColor(pal["ciel"][0]))
    g.setColorAt(1, QColor(pal["ciel"][1]))
    p.fillRect(QRectF(0, 0, w, bas + 1), g)
    p.setPen(Qt.PenStyle.NoPen)
    if nuit:
        rnd = random.Random(3)
        for _ in range(45):
            x, y, r = rnd.random() * w, rnd.random() * bas * 0.9, rnd.uniform(0.7, 1.8)
            a = int(120 + 120 * abs(math.sin(t * rnd.uniform(0.6, 2.0) + x)))
            p.setBrush(QColor(255, 255, 255, a))
            p.drawEllipse(QPointF(x, y), r, r)
    ax, ay = w * 0.8, bas * (0.32 if not nuit else 0.28)
    from PyQt6.QtGui import QRadialGradient
    halo = QRadialGradient(ax, ay, 70)
    c = QColor(pal["astre"])
    c.setAlpha(110)
    halo.setColorAt(0, c)
    c.setAlpha(0)
    halo.setColorAt(1, c)
    p.setBrush(halo)
    p.drawEllipse(QPointF(ax, ay), 70, 70)
    p.setBrush(QColor(pal["astre"]))
    p.drawEllipse(QPointF(ax, ay), 20, 20)
    if nuit:                                            # un croissant de lune
        p.setBrush(QColor(pal["ciel"][0]).lighter(115))
        p.drawEllipse(QPointF(ax + 8, ay - 5), 17, 17)
    p.setBrush(QColor(*pal["nuage"]))
    for k, (cx, cy, s) in enumerate(((0.15, 0.22, 1.0), (0.48, 0.12, 0.8), (0.7, 0.5, 0.6))):
        x = (cx * w + t * (5 + 3 * k)) % (w + 160) - 80
        y = cy * bas
        for dx, rr in ((0, 15), (17, 20), (37, 14), (-15, 11)):
            p.drawEllipse(QPointF(x + dx * s, y), rr * s, rr * 0.68 * s)
    if not nuit:                                        # deux oiseaux au loin
        p.setPen(QPen(QColor(60, 50, 80, 150), 1.6))
        for k in range(2):
            x = (t * 22 + k * 40) % (w + 100) - 50
            y = bas * 0.3 + k * 12 + math.sin(t * 2 + k) * 4
            aile = 4 + 2 * math.sin(t * 9 + k)
            p.drawLine(QPointF(x - 7, y - aile), QPointF(x, y))
            p.drawLine(QPointF(x, y), QPointF(x + 7, y - aile))
        p.setPen(Qt.PenStyle.NoPen)


def dessiner_lointain(p, w, bas, pal):
    """Montagnes et rangée d'arbres posées sur la ligne d'horizon."""
    for k, (hm, coul) in enumerate(((0.55, pal["mont"][0]), (0.38, pal["mont"][1]))):
        path = QPainterPath(QPointF(0, bas))
        rnd = random.Random(11 + k)
        x = 0.0
        while x < w:
            pas = rnd.uniform(60, 130)
            path.lineTo(QPointF(x + pas / 2, bas * (1 - hm * rnd.uniform(0.45, 1.0))))
            x += pas
            path.lineTo(QPointF(x, bas * (1 - hm * rnd.uniform(0.1, 0.3))))
        path.lineTo(QPointF(w, bas))
        path.closeSubpath()
        p.setBrush(QColor(coul))
        p.drawPath(path)
    p.setBrush(QColor(pal["arbres"]))
    rnd = random.Random(5)
    x = -10.0
    while x < w + 10:
        r = rnd.uniform(7, 14)
        p.drawEllipse(QPointF(x, bas - r * 0.5), r, r * 1.1)
        x += r * 1.3


def poissons_du_coin(coin="lac", nuit=None):
    """Les poissons qu'on peut attraper à ce coin de pêche, à ce moment de la journée."""
    cles = PP.COINS.get(coin, PP.COINS["lac"])[2] if PP else [p[0] for p in POISSONS]
    if nuit is None:
        nuit = est_nuit() or (PP is not None and PP.COINS.get(coin, ("", "", [], None))[3] == "nuit")
    pool = [p for p in POISSONS if p[0] in cles and (p[4] == "tout" or (p[4] == "nuit") == nuit)]
    return pool or [p for p in POISSONS if p[0] in cles]


def tirer_poisson_loin(loin=0.0, coin="lac"):
    """Comme tirer_poisson, mais plus on lance loin, plus les rares ont des chances de mordre."""
    pool = poissons_du_coin(coin)
    poids = [{1: 60, 2: 14 + 14 * loin, 3: 3 + 7 * loin}[p[3]] for p in pool]
    p = random.choices(pool, poids)[0]
    return p, round(random.uniform(*p[5]), 1)


# ------------------------------------------------------------------ la scène de pêche
class Lac(QWidget):
    """Le lac, dessiné et vivant : des ombres de poissons nagent, on vise où lancer (plus loin = plus rare), le
    bouchon plonge quand ça mord, puis on ramène le poisson en gardant le fil tendu sans le casser.
    Viki pêche sur la berge d'en face, avec sa propre ligne."""
    EAU = 0.44                                   # la ligne d'horizon (fraction de la hauteur)
    PONTON = QPointF(0.86, 0.86)                 # où arrive le poisson qu'on ramène

    def __init__(self, det=None, avatar=None):
        super().__init__()
        self.det = det
        self.setMinimumHeight(300)
        self.setMouseTracking(True)
        self.etat = "attente"            # attente, vol, lance, mord, combat, prise
        self.t0 = time.monotonic()
        self.t_dernier = time.monotonic()
        self.prise = ""
        self.avatar = avatar             # Viki, assise sur la berge avec sa canne
        self.poses = {}                  # pose -> (image sans arme, points) pour les personnages dessinés
        self.graine_pose = random.uniform(0, 200)
        self.v_etat, self.v_t0, self.v_prise = "attente", time.monotonic(), ""
        self.cible = QPointF(0.55, 0.66)
        self.bouchon = QPointF(self.cible)
        self.vise = None                 # où la souris vise (pour lancer)
        self.tire = False                # on maintient pour remonter
        self.tension, self.progres, self.casse_t, self.mou_t = 0.0, 0.0, 0.0, 0.0
        self.rafale, self.prochaine = 0.0, 0.0
        self.poisson, self.taille = None, 0.0
        self.approche = None             # l'ombre qui vient mordre
        self.mord_a = 0.0
        self.carte = None                # la belle carte de la prise
        self.saut = None                 # (émoji, depuis, début) : le poisson qui saute hors de l'eau
        rnd = random.Random()
        self.ombres = [{"x": rnd.uniform(0.3, 0.8), "y": rnd.uniform(0.52, 0.92), "v": rnd.choice((-1, 1)) *
                        rnd.uniform(0.012, 0.03), "l": rnd.uniform(16, 34), "ph": rnd.random() * 6} for _ in range(5)]
        self.ronds = []                  # (x, y, début, grand)
        self.gouttes = []                # (x, y, vx, vy, début)
        self.coin = (det.d.get("coin", "lac") if det is not None and hasattr(det, "d") else "lac")
        self.saut_c = None               # le poisson qui saute pendant le combat
        self.flocons = [(random.random(), random.random(), random.uniform(1, 2.6)) for _ in range(60)]
        self.horloge = QTimer(self, interval=30, timeout=self._tic)
        self.horloge.start()
        self.changer_coin(self.coin)

    # ---- le coin de pêche
    TROU = (0.56, 0.72, 0.16, 0.085)              # le trou dans la glace (centre, demi-largeur, demi-hauteur)

    def changer_coin(self, coin):
        self.coin = coin if (PP and coin in PP.COINS) else "lac"
        self.etat, self.approche, self.carte, self.saut_c = "attente", None, None, None
        rnd = random.Random()
        for o in self.ombres:
            if self.coin == "glace":
                cx, cy, rx, ry = self.TROU
                o["x"], o["y"] = cx + rnd.uniform(-0.7, 0.7) * rx, cy + rnd.uniform(-0.5, 0.5) * ry
                o["v"] = rnd.choice((-1, 1)) * rnd.uniform(0.006, 0.014)
            else:
                o["x"], o["y"] = rnd.uniform(0.3, 0.8), rnd.uniform(0.52, 0.92)
        self.update()

    ACTIVITES = (("feu", 14.0), ("boit", 10.0), ("dort", 16.0))     # elle grignote, elle boit, elle dort

    def _activite(self, now):
        cycle = sum(d for _a, d in self.ACTIVITES)
        t = now % cycle
        for a, d in self.ACTIVITES:
            if t < d:
                return a, t
            t -= d
        return "dort", 0.0

    def _coin_du_feu(self, p, w, h, now):
        """🔥 Le coin du feu : une tente, un feu qui crépite, et le personnage qui grignote, boit et dort tranquille."""
        from PyQt6.QtGui import QRadialGradient
        ph = h * 0.46
        x0, y0 = w * 0.0, h * 0.86 - ph
        act, ta = self._activite(now)
        # la tente, derrière
        p.setPen(QPen(QColor("#2a1a10"), 2))
        p.setBrush(QColor("#c0603a"))
        tente = QPainterPath(QPointF(w * 0.005, h * 0.6))
        tente.lineTo(QPointF(w * 0.07, h * 0.43))
        tente.lineTo(QPointF(w * 0.135, h * 0.6))
        tente.closeSubpath()
        p.drawPath(tente)
        p.setBrush(QColor("#3a1a10"))
        porte = QPainterPath(QPointF(w * 0.055, h * 0.6))
        porte.lineTo(QPointF(w * 0.07, h * 0.48))
        porte.lineTo(QPointF(w * 0.085, h * 0.6))
        porte.closeSubpath()
        p.drawPath(porte)
        # où est le feu (au bout du bâton de la pose « feu »)
        pf = self.poses.get("feu_assis") or self.poses.get("feu")
        if pf:
            pm_w = ph * pf[0].width() / max(1, pf[0].height())
            fx = x0 + pf[1].get("bout", (0.75, 0.6))[0] * pm_w
        else:
            fx = w * 0.17
        fy = h * 0.88
        # la lueur du feu sur la berge et l'eau
        fl = 0.85 + 0.15 * math.sin(now * 9) * math.sin(now * 5.3)
        halo = QRadialGradient(fx, fy - 10, w * 0.22)
        halo.setColorAt(0, QColor(255, 160, 60, int(120 * fl)))
        halo.setColorAt(0.6, QColor(255, 150, 60, int(40 * fl)))
        halo.setColorAt(1, QColor(255, 150, 60, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(fx, fy - 10), w * 0.22, h * 0.3)
        # le personnage
        pose = self.poses.get(act + "_assis") or self.poses.get(act) or pf
        if pose:
            pm = pose[0].scaledToHeight(int(ph), Qt.TransformationMode.SmoothTransformation)
            if act == "dort":                              # il respire doucement en dormant
                p.save()
                k = 1 + 0.012 * math.sin(now * 1.6)
                p.translate(x0 + pm.width() * 0.3, y0 + ph)
                p.scale(1.0, k)
                p.translate(-(x0 + pm.width() * 0.3), -(y0 + ph))
                p.drawPixmap(int(x0), int(y0), pm)
                p.restore()
            else:
                p.drawPixmap(int(x0), int(y0), pm)
            pts = pose[1]
        else:
            pm, pts = None, {}
            if self.avatar is not None and not self.avatar.isNull():
                pm = self.avatar.scaledToHeight(int(ph), Qt.TransformationMode.SmoothTransformation)
                p.drawPixmap(int(x0), int(y0), pm)
        pw = pm.width() if pm is not None else ph * 0.4

        def pt(nom, defaut):
            fx_, fy_ = pts.get(nom, defaut)
            return QPointF(x0 + fx_ * pw, y0 + fy_ * ph)
        # les bûches et les flammes
        p.setPen(QPen(QColor("#2a1a10"), 2))
        p.setBrush(QColor("#6b4423"))
        for a in (-18, 18):
            p.save()
            p.translate(fx, fy)
            p.rotate(a)
            p.drawRoundedRect(QRectF(-w * 0.035, -5, w * 0.07, 11), 5, 5)
            p.restore()
        for (col, k, ph_) in (("#ff5a1f", 1.0, 0.0), ("#ffa21f", 0.7, 1.3), ("#ffe066", 0.42, 2.1)):
            hh = h * 0.13 * k * (0.9 + 0.12 * math.sin(now * 11 + ph_))
            lg = w * 0.028 * k
            fl_ = QPainterPath(QPointF(fx - lg, fy))
            sway = math.sin(now * 6 + ph_) * lg * 0.4
            fl_.cubicTo(QPointF(fx - lg * 1.2, fy - hh * 0.5), QPointF(fx - lg * 0.2 + sway, fy - hh * 0.7),
                        QPointF(fx + sway, fy - hh))
            fl_.cubicTo(QPointF(fx + lg * 0.3 + sway, fy - hh * 0.6), QPointF(fx + lg * 1.2, fy - hh * 0.45), QPointF(fx + lg, fy))
            fl_.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(col))
            p.drawPath(fl_)
        for k in range(10):                               # des étincelles qui montent
            u = (now * 0.5 + k * 0.137) % 1.0
            sx = fx + math.sin(k * 7.1 + now * 2) * w * 0.02 * u
            sy = fy - h * 0.12 - u * h * 0.3
            p.setBrush(QColor(255, 200, 90, int(230 * (1 - u))))
            p.drawEllipse(QPointF(sx, sy), 1.8, 1.8)
        # ce qu'il fait
        f = QFont()
        f.setPixelSize(max(12, int(h * 0.04)))
        f.setBold(True)
        p.setFont(f)
        if act == "feu":                                  # la guimauve qui dore au bout du bâton
            b = pt("bout", (0.75, 0.6))
            dore = min(1.0, ta / 9.0)
            c = QColor(int(255 - 60 * dore), int(250 - 110 * dore), int(240 - 170 * dore))
            p.setPen(QPen(QColor("#2a1a10"), 1.5))
            p.setBrush(c)
            p.drawRoundedRect(QRectF(b.x() - 7, b.y() - 6, 14, 12), 4, 4)
            if ta > 10:
                t = pt("tete", (0.3, 0.2))
                p.setPen(QColor("#ffe9c0"))
                p.drawText(QRectF(t.x() + 10, t.y() - h * 0.12, 160, 40), Qt.AlignmentFlag.AlignLeft, tr("miam !") + " 😋")
        elif act == "boit":                               # la vapeur de la tasse
            c = pt("tasse", (0.3, 0.4))
            p.setPen(QPen(QColor(255, 255, 255, 120), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for k in range(3):
                u = (now * 0.6 + k / 3) % 1.0
                vp = QPainterPath(QPointF(c.x() - 6 + k * 6, c.y()))
                vp.cubicTo(QPointF(c.x() - 14 + k * 6, c.y() - 12 - 20 * u), QPointF(c.x() + 6 + k * 6, c.y() - 24 - 20 * u),
                           QPointF(c.x() - 2 + k * 6, c.y() - 36 - 24 * u))
                p.drawPath(vp)
        else:                                             # z z Z
            t = pt("tete", (0.3, 0.2))
            for k in range(3):
                u = (now * 0.35 + k / 3) % 1.0
                f.setPixelSize(int(h * (0.025 + 0.025 * u)))
                p.setFont(f)
                p.setPen(QColor(220, 230, 255, int(255 * (1 - u))))
                p.drawText(QPointF(t.x() + 20 + 30 * u, t.y() - 20 - h * 0.12 * u), "z" if k < 2 else "Z")

    def _fin(self):
        if self.coin == "glace":
            return QPointF(self.TROU[0] + self.TROU[2] * 0.5, self.TROU[1])
        return self.PONTON

    # ---- outils
    def _pt(self, f):
        return QPointF(f.x() * self.width(), f.y() * self.height())

    def _loin(self, f=None):
        if self.coin == "glace":
            return 0.5
        f = f or self.cible
        return max(0.0, min(1.0, (0.95 - f.y()) / (0.95 - (self.EAU + 0.06))))

    def _dans_eau(self, f):
        if self.coin == "glace":
            cx, cy, rx, ry = self.TROU
            return ((f.x() - cx) / rx) ** 2 + ((f.y() - cy) / ry) ** 2 <= 0.8
        return 0.27 <= f.x() <= 0.84 and self.EAU + 0.05 <= f.y() <= 0.95

    def _bout_canne(self):
        w, h = self.width(), self.height()
        plie = (self.tension if self.etat == "combat" else 0.0) * h * 0.06
        return QPointF(w * 0.8 + plie * 0.6, h * 0.3 + plie)

    def _eclabousser(self, f, n=10, grand=False):
        x, y = f.x(), f.y()
        now = time.monotonic()
        self.ronds.append((x, y, now, grand))
        for _ in range(n):
            a = random.uniform(math.pi * 1.1, math.pi * 1.9)
            v = random.uniform(0.05, 0.16)
            self.gouttes.append((x, y, math.cos(a) * v * 0.6, math.sin(a) * v, now))

    def _dire(self, quoi, *a):
        f = getattr(self.det, quoi, None) if self.det else None
        if f:
            f(*a)

    # ---- ce que fait le joueur
    def lancer(self, f=None):
        if self.etat not in ("attente", "prise"):
            return
        if f is None or not self._dans_eau(f):
            if self.coin == "glace":
                cx, cy, rx, ry = self.TROU
                f = QPointF(cx + random.uniform(-0.5, 0.5) * rx, cy + random.uniform(-0.4, 0.4) * ry)
            else:
                f = QPointF(random.uniform(0.38, 0.74), random.uniform(0.58, 0.88))
        self.cible = QPointF(f)
        self.bouchon = QPointF(f)
        self.carte = None
        self.etat, self.t0 = "vol", time.monotonic()
        self.approche = None
        self._dire("_son", "touche", 0.3)

    def appui(self, on):
        """Bouton / clic / Espace : lancer, ferrer, puis remonter tant qu'on maintient."""
        if on:
            if self.etat in ("attente", "prise"):
                return self.lancer(self.vise)
            if self.etat in ("vol", "lance"):
                return self._dire("_trop_tot")
            if self.etat == "mord":
                self._combat()
        self.tire = bool(on) and self.etat == "combat"

    def _combat(self):
        self.etat, self.t0 = "combat", time.monotonic()
        self.tension, self.progres, self.casse_t, self.mou_t = 0.35, 0.0, 0.0, 0.0
        self.prochaine = time.monotonic() + random.uniform(0.6, 1.4)
        self.tire = True
        self._eclabousser(self.bouchon, 12)
        self._dire("_ferre")

    def _mordre(self):
        self.poisson, self.taille = tirer_poisson_loin(self._loin(), self.coin)
        self.etat, self.t0 = "mord", time.monotonic()
        self._eclabousser(self.bouchon, 6)
        self._dire("_ca_mord")

    def _echappe(self, pourquoi):
        self.etat, self.t0, self.tire = "attente", time.monotonic(), False
        if self.approche is not None:
            self.approche["v"] = abs(self.approche["v"]) * random.choice((-1, 1)) * 2.5
            self.approche = None
        self._eclabousser(self.bouchon, 8)
        self._dire("_rate", pourquoi)

    def _attrape(self):
        self.saut_c = None
        self.etat, self.t0, self.tire = "prise", time.monotonic(), False
        if self.approche in self.ombres:
            self.ombres.remove(self.approche)
            if self.coin == "glace":
                cx, cy, rx, ry = self.TROU
                self.ombres.append({"x": cx - rx * 0.7, "y": cy + random.uniform(-0.4, 0.4) * ry,
                                    "v": random.uniform(0.006, 0.014), "l": random.uniform(16, 30), "ph": random.random() * 6})
            else:
                self.ombres.append({"x": random.choice((0.25, 0.85)), "y": random.uniform(0.55, 0.92),
                                    "v": random.choice((-1, 1)) * random.uniform(0.012, 0.03),
                                    "l": random.uniform(16, 34), "ph": random.random() * 6})
        self.approche = None
        self._eclabousser(self.bouchon, 18, True)
        self.saut = (self.poisson[2], QPointF(self.bouchon), time.monotonic())
        self._dire("_prise", self.poisson, self.taille)

    # ---- le temps qui passe
    def _tic(self):
        if not self.isVisible():
            return
        now = time.monotonic()
        dt = min(0.08, now - self.t_dernier)
        self.t_dernier = now
        for o in self.ombres:                            # les poissons nagent tranquillement
            if o is self.approche:
                continue
            o["x"] += o["v"] * dt
            o["y"] += math.sin(now * 0.7 + o["ph"]) * 0.004 * dt
            lo, hi = (0.24, 0.86) if self.coin != "glace" else (self.TROU[0] - self.TROU[2] * 0.75,
                                                                 self.TROU[0] + self.TROU[2] * 0.75)
            if not lo < o["x"] < hi:
                o["v"] = -o["v"]
                o["x"] = max(lo + 0.001, min(hi - 0.001, o["x"]))
        if self.etat == "vol" and now - self.t0 > 0.55:
            self.etat, self.t0 = "lance", now
            self.attente_mord = now + random.uniform(1.5, 4.5)
            self._eclabousser(self.cible, 10)
            self._dire("_son", "plouf", 0.5)
            self._dire("_jete", self._loin())
        elif self.etat == "lance":
            if self.approche is None and now > self.attente_mord:
                self.approche = min(self.ombres, key=lambda o: (o["x"] - self.bouchon.x()) ** 2
                                    + (o["y"] - self.bouchon.y()) ** 2)
            if self.approche is not None:
                o = self.approche
                dx, dy = self.bouchon.x() - o["x"], self.bouchon.y() - o["y"]
                d = math.hypot(dx, dy)
                if d < 0.012:
                    self._mordre()
                else:
                    pas = min(d, 0.07 * dt)
                    o["x"] += dx / d * pas
                    o["y"] += dy / d * pas
                    o["v"] = abs(o["v"]) * (1 if dx > 0 else -1)
        elif self.etat == "mord" and now - self.t0 > 2.8:
            self._echappe("tard")
        elif self.etat == "combat":
            force = {1: 0.3, 2: 0.5, 3: 0.78}[self.poisson[3]]
            if now > self.prochaine:                     # le poisson donne un coup de queue
                self.rafale = now + random.uniform(0.35, 0.8)
                self.prochaine = now + random.uniform(0.7, 1.8)
                self._eclabousser(self.bouchon, 4)
                if self.saut_c is None and random.random() < 0.55 and self.coin != "glace":   # il saute hors de l'eau !
                    self.saut_c = (now, QPointF(self.bouchon))
                    self._eclabousser(self.bouchon, 12, True)
            if self.saut_c and now - self.saut_c[0] > 0.75:
                self._eclabousser(self.bouchon, 8)
                self.saut_c = None
            tire_fort = now < self.rafale
            if self.tire:
                self.tension += 0.85 * dt
                if self.tension < 1.0:
                    self.progres += (0.26 - 0.08 * force) * dt
            else:
                self.tension -= 0.75 * dt
                self.progres -= 0.025 * dt
            if tire_fort:
                self.tension += force * 1.15 * dt
                self.progres -= 0.05 * force * dt
            self.tension = max(0.0, min(1.25, self.tension))
            self.progres = max(0.0, self.progres)
            self.casse_t = self.casse_t + dt if self.tension >= 1.0 else max(0.0, self.casse_t - dt)
            self.mou_t = self.mou_t + dt if self.tension < 0.06 else max(0.0, self.mou_t - dt * 2)
            fin = self._fin()
            u = _lisse_d(self.progres)
            zig = math.sin(now * (3 + 3 * tire_fort)) * 0.03 * (1 - self.progres)
            self.bouchon = QPointF(self.cible.x() + (fin.x() - self.cible.x()) * u + zig,
                                   self.cible.y() + (fin.y() - self.cible.y()) * u)
            if self.approche is not None:
                self.approche["x"], self.approche["y"] = self.bouchon.x(), self.bouchon.y() + 0.01
            if self.progres >= 1.0:
                self._attrape()
            elif self.casse_t > 0.7:
                self._echappe("casse")
            elif self.mou_t > 3.2:
                self._echappe("mou")
        self.ronds = [r for r in self.ronds if now - r[2] < 1.6]
        self.gouttes = [g for g in self.gouttes if now - g[4] < 0.7]
        self.update()

    # ---- la souris
    def mouseMoveEvent(self, e):
        f = QPointF(e.position().x() / max(1, self.width()), e.position().y() / max(1, self.height()))
        self.vise = f if self._dans_eau(f) else None
        self.setCursor(Qt.CursorShape.PointingHandCursor if self.vise and self.etat in ("attente", "prise")
                       else Qt.CursorShape.ArrowCursor)

    def leaveEvent(self, _e):
        self.vise = None

    def mousePressEvent(self, e):
        self.mouseMoveEvent(e)
        self.appui(True)

    def mouseReleaseEvent(self, _e):
        self.appui(False)

    # ---- le dessin
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        now = time.monotonic()
        t = now
        mo = moment()
        coin = self.coin
        if coin in ("nuit", "feu"):                       # la rivière de nuit et le feu de camp : à la nuit tombée
            mo = "nuit"
        pal = dict(PALETTES[mo])
        nuit = mo == "nuit"
        if coin == "glace":                               # tout est blanc et bleu pâle
            pal.update({"ciel": ("#b9d3ea", "#f2f6fb") if not nuit else pal["ciel"], "eau": ("#2c5f8a", "#0f2f52"),
                        "mont": ("#eef3f9", "#d6e2ef") if not nuit else ("#56628a", "#46507a"), "arbres": "#2f5a4a",
                        "berge": "#f4f8fc" if not nuit else "#c9d3e6", "terre": "#cfd8e4" if not nuit else "#8a94aa"})
        elif coin == "mer":
            pal.update({"eau": ("#3f8fd0", "#0f3f7a") if not nuit else ("#1d396c", "#081430"),
                        "berge": "#ecd59a" if not nuit else "#8a7a56", "terre": "#c9a66b" if not nuit else "#5a4a32"})
        eau_y = h * self.EAU
        dessiner_ciel(p, w, h, eau_y, t, pal, nuit)
        if coin == "mer":                                 # l'horizon de la mer, un voilier, des mouettes
            p.setPen(Qt.PenStyle.NoPen)
            bx = (w * 0.35 + t * 6) % (w * 0.9)
            p.setBrush(QColor("#f4f1ea" if not nuit else "#9aa0b8"))
            voile = QPainterPath(QPointF(bx, eau_y - 4))
            voile.lineTo(QPointF(bx, eau_y - 46))
            voile.lineTo(QPointF(bx + 22, eau_y - 6))
            voile.closeSubpath()
            p.drawPath(voile)
            p.setBrush(QColor("#8a5a32"))
            p.drawRoundedRect(QRectF(bx - 12, eau_y - 6, 40, 7), 3, 3)
        else:
            dessiner_lointain(p, w, eau_y, pal)
            if coin == "glace":                           # des sapins enneigés
                rnd = random.Random(4)
                for k in range(14):
                    x = rnd.uniform(0, w)
                    hh = rnd.uniform(18, 34)
                    sap = QPainterPath(QPointF(x, eau_y - hh))
                    sap.lineTo(QPointF(x + hh * 0.35, eau_y))
                    sap.lineTo(QPointF(x - hh * 0.35, eau_y))
                    sap.closeSubpath()
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor("#2f5a4a"))
                    p.drawPath(sap)
                    p.setBrush(QColor(255, 255, 255, 220))
                    p.drawEllipse(QPointF(x, eau_y - hh * 0.75), hh * 0.12, hh * 0.08)
        g2 = QLinearGradient(0, eau_y, 0, h)
        g2.setColorAt(0, QColor(pal["eau"][0]))
        g2.setColorAt(1, QColor(pal["eau"][1]))
        p.fillRect(QRectF(0, eau_y, w, h - eau_y), g2)
        astre = QColor(pal["astre"])                      # le reflet de l'astre qui scintille
        for i in range(12):
            y = eau_y + 6 + i * (h - eau_y) * 0.045
            lg = (26 - i * 1.4) * (0.7 + 0.3 * math.sin(t * 3 + i))
            astre.setAlpha(int(150 - i * 10))
            p.setPen(QPen(astre, 2))
            x = w * 0.8 + math.sin(t * 2 + i * 1.7) * 4
            p.drawLine(QPointF(x - lg, y), QPointF(x + lg, y))
        p.setPen(QPen(QColor(255, 255, 255, 55), 1.6))  # les vaguelettes
        for i in range(14):
            y = eau_y + 14 + i * (h - eau_y) / 14
            x = (t * (10 + i) + i * 97) % (w + 80) - 40
            ln = 14 + i * 2
            p.drawLine(QPointF(x, y), QPointF(x + ln, y))
        if coin == "mer":                                 # de vraies vagues avec de l'écume
            for i in range(9):
                y = eau_y + 20 + i * (h - eau_y) / 9
                vg = QPainterPath(QPointF(-20, y))
                for k in range(0, int(w) + 60, 30):
                    vg.quadTo(QPointF(k + 7, y - 5 - 2 * math.sin(t * 2 + i + k * 0.05)), QPointF(k + 15, y))
                p.setPen(QPen(QColor(255, 255, 255, 70 + 8 * i), 1.6))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.save()
                p.translate((t * (12 + i * 3)) % 30, 0)
                p.drawPath(vg)
                p.restore()
        if coin == "nuit":                                # le courant de la rivière
            p.setPen(QPen(QColor(180, 210, 255, 50), 1.4))
            for i in range(18):
                y = eau_y + 12 + i * (h - eau_y) / 18
                x = (t * (40 + i * 4) + i * 131) % (w + 120) - 60
                p.drawLine(QPointF(x, y), QPointF(x + 30 + i, y))
        for (fx, fy, r, fleur) in (((0.31, 0.6, 15, True), (0.7, 0.55, 11, False), (0.58, 0.9, 18, True),
                                    (0.45, 0.52, 9, False)) if coin == "lac" else ()):   # des nénuphars
            x, y = fx * w, fy * h + math.sin(t + fx * 9) * 1.2
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 35))
            p.drawEllipse(QPointF(x + 2, y + 2), r, r * 0.42)
            p.setBrush(QColor("#4f9a5a" if not nuit else "#2b5a3a"))
            path = QPainterPath(QPointF(x, y))
            path.arcTo(QRectF(x - r, y - r * 0.42, 2 * r, r * 0.84), 20, 320)
            path.closeSubpath()
            p.drawPath(path)
            if fleur:
                for k in range(5):
                    a = k * math.pi * 2 / 5 + 0.3
                    p.setBrush(QColor("#ffb3d1" if not nuit else "#c98aa8"))
                    p.drawEllipse(QPointF(x + math.cos(a) * 4, y - 3 + math.sin(a) * 2), 3.6, 2.4)
                p.setBrush(QColor("#ffd166"))
                p.drawEllipse(QPointF(x, y - 3), 2, 1.6)
        for o in self.ombres:                            # les ombres des poissons, sous l'eau
            x, y = o["x"] * w, o["y"] * h
            ln = o["l"] * (1.25 if o is self.approche and self.poisson and self.poisson[3] == 3 else 1)
            d = 1 if o["v"] > 0 else -1
            prof = 0.5 + 0.5 * (o["y"] - self.EAU) / (1 - self.EAU)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(10, 25, 50, int(55 + 45 * prof)))
            p.drawEllipse(QPointF(x, y), ln * 0.5, ln * 0.2)
            q = math.sin(t * 8 + o["ph"]) * ln * 0.08
            queue = QPainterPath(QPointF(x - d * ln * 0.42, y))
            queue.lineTo(QPointF(x - d * ln * 0.75, y - ln * 0.17 + q))
            queue.lineTo(QPointF(x - d * ln * 0.75, y + ln * 0.17 + q))
            queue.closeSubpath()
            p.drawPath(queue)
        for (x, y, d0, grand) in self.ronds:             # ronds dans l'eau
            u = (now - d0) / 1.6
            r = (8 + u * (60 if grand else 34))
            p.setPen(QPen(QColor(255, 255, 255, int(170 * (1 - u))), 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(x * w, y * h + 4), r, r * 0.32)
        p.setPen(Qt.PenStyle.NoPen)
        for (x, y, vx, vy, d0) in self.gouttes:          # éclaboussures
            u = now - d0
            gx, gy = (x + vx * u) * w, (y + vy * u + 0.45 * u * u) * h
            p.setBrush(QColor(220, 240, 255, int(220 * (1 - u / 0.7))))
            p.drawEllipse(QPointF(gx, gy), 2.2, 2.6)
        if coin == "glace":                               # la glace, avec un trou rond pour pêcher
            cx, cy, rx, ry = self.TROU
            glace = QPainterPath()
            glace.addRect(QRectF(0, eau_y, w, h - eau_y))
            trou = QPainterPath()
            trou.addEllipse(QPointF(cx * w, cy * h), rx * w, ry * h)
            trou.addEllipse(QPointF(w * 0.33, h * 0.76 + 8), 26, 9)          # le petit trou de Viki
            gg = QLinearGradient(0, eau_y, 0, h)
            gg.setColorAt(0, QColor("#e6f1fa" if not nuit else "#7d8db0"))
            gg.setColorAt(1, QColor("#c3d9ec" if not nuit else "#56658a"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(gg)
            p.drawPath(glace.subtracted(trou))
            p.setPen(QPen(QColor(255, 255, 255, 150), 1.2))
            rnd = random.Random(2)
            for _ in range(9):                            # des fissures
                x0, y0 = rnd.uniform(0.25, 0.95) * w, rnd.uniform(eau_y + 10, h - 10)
                pts = [QPointF(x0, y0)]
                for _k in range(3):
                    pts.append(QPointF(pts[-1].x() + rnd.uniform(-30, 30), pts[-1].y() + rnd.uniform(-8, 8)))
                for a_, b_ in zip(pts, pts[1:]):
                    p.drawLine(a_, b_)
            p.setPen(QPen(QColor("#ffffff"), 5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx * w, cy * h), rx * w, ry * h)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#b83a32"))                 # une petite cabane de pêcheur
            cab = QRectF(w * 0.3, h * 0.5, w * 0.08, h * 0.1)
            p.drawRect(cab)
            toit = QPainterPath(QPointF(cab.left() - 6, cab.top()))
            toit.lineTo(QPointF(cab.center().x(), cab.top() - h * 0.06))
            toit.lineTo(QPointF(cab.right() + 6, cab.top()))
            toit.closeSubpath()
            p.setBrush(QColor("#ffffff"))
            p.drawPath(toit)
            p.setBrush(QColor("#5a2a22"))
            p.drawRect(QRectF(cab.center().x() - 6, cab.bottom() - h * 0.06, 12, h * 0.06))
        # 🌿 la berge de gauche, avec Viki
        p.setBrush(QColor(pal["terre"]))
        berge = QPainterPath(QPointF(0, h * 0.5))
        berge.cubicTo(QPointF(w * 0.14, h * 0.5), QPointF(w * 0.23, h * 0.66), QPointF(w * 0.24, h))
        berge.lineTo(QPointF(0, h))
        p.drawPath(berge)
        p.setBrush(QColor(pal["berge"]))
        herbe = QPainterPath(QPointF(0, h * 0.49))
        herbe.cubicTo(QPointF(w * 0.13, h * 0.49), QPointF(w * 0.2, h * 0.62), QPointF(w * 0.215, h))
        herbe.lineTo(QPointF(0, h))
        p.drawPath(herbe)
        rnd = random.Random(8)
        for _ in range(9 if coin == "lac" else 0):        # des fleurs sur l'herbe
            fx, fy = rnd.uniform(0.01, 0.14), rnd.uniform(0.55, 0.97)
            p.setBrush(QColor(rnd.choice(("#ffffff", "#ffd166", "#ff9ec7", "#c9a7ff"))))
            p.drawEllipse(QPointF(fx * w, fy * h), 2.6, 2.6)
        vx, vy = w * 0.33, h * 0.76
        vt = now - self.v_t0
        if coin == "feu":
            self._coin_du_feu(p, w, h, now)
        else:
            main = QPointF(w * 0.13, h * 0.52)
            canne = None
            ph = h * 0.46
            # debout un moment, puis assis en tailleur longtemps, tranquille
            assis = (now + self.graine_pose) % 200.0 > 50.0
            pose = self.poses.get("peche_assis" if assis else "peche") or self.poses.get("peche")
            if pose:                                      # dessinée sans arme, la canne à la main
                pm = pose[0].scaledToHeight(int(ph), Qt.TransformationMode.SmoothTransformation)
                x0, y0 = w * 0.01, h * 0.84 - ph
                p.drawPixmap(int(x0), int(y0), pm)
                bx, by = pose[1].get("bout", (0.8, 0.1))
                canne = QPointF(x0 + bx * pm.width(), y0 + by * pm.height())
            elif self.avatar is not None and not self.avatar.isNull():
                pm = self.avatar.scaledToHeight(int(ph), Qt.TransformationMode.SmoothTransformation)
                p.drawPixmap(int(w * 0.01), int(h * 0.84 - ph), pm)
                main = QPointF(w * 0.01 + pm.width() * 0.78, h * 0.84 - ph * 0.55)
            if canne is None:
                canne = QPointF(main.x() + w * 0.1, main.y() - h * 0.16)
                p.setPen(QPen(QColor("#6b4423"), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(main, canne)
            vdy = math.sin(vt * 2.2) * 2.5
            if self.v_etat == "mord":
                vdy = 8 + math.sin(vt * 25) * 3
                p.setPen(QPen(QColor(255, 255, 255, 140), 1.4))
                p.setBrush(Qt.BrushStyle.NoBrush)
                r = 8 + (vt * 30) % 18
                p.drawEllipse(QPointF(vx, vy + 6), r * 1.5, r * 0.45)
            p.setPen(QPen(QColor(255, 255, 255, 150), 1))
            p.drawLine(canne, QPointF(vx, vy + vdy - 6))
            self._bouchon(p, QPointF(vx, vy + vdy), 5, "#d6457f")
            if self.v_etat == "prise" and self.v_prise:
                f = QFont()
                f.setPixelSize(38)
                p.setFont(f)
                p.setPen(QColor("#ffffff"))
                u = min(1.0, vt / 0.6)
                y = vy - 10 - math.sin(u * math.pi * 0.5) * 44
                p.drawText(QRectF(vx - 40, y - 30, 80, 60), Qt.AlignmentFlag.AlignCenter, self.v_prise)
        # 🪵 le ponton, à droite, d'où tu pêches
        p.setPen(Qt.PenStyle.NoPen)
        for px in (0.86, 0.95):                           # les pieux dans l'eau
            p.setBrush(QColor("#5a3a22"))
            p.drawRect(QRectF(px * w, h * 0.8, 8, h * 0.2))
        planches = QPainterPath(QPointF(w * 0.82, h))
        planches.lineTo(QPointF(w * 0.88, h * 0.78))
        planches.lineTo(QPointF(w, h * 0.78))
        planches.lineTo(QPointF(w, h))
        planches.closeSubpath()
        gp = QLinearGradient(0, h * 0.78, 0, h)
        gp.setColorAt(0, QColor("#b07a48" if not nuit else "#6a4a30"))
        gp.setColorAt(1, QColor("#8a5a32" if not nuit else "#4a3220"))
        p.setBrush(gp)
        p.drawPath(planches)
        p.setPen(QPen(QColor(0, 0, 0, 50), 1.2))
        for k in range(1, 6):
            y = h * 0.78 + k * h * 0.044
            x0 = w * 0.88 - (y - h * 0.78) / (h * 0.22) * w * 0.06
            p.drawLine(QPointF(x0, y), QPointF(w, y))
        # 🎣 ta canne, ta ligne, ton bouchon
        base = QPointF(w * 0.96, h * 0.97)
        bout = self._bout_canne()
        canne = QPainterPath(base)
        canne.quadTo(QPointF(base.x() - w * 0.06, base.y() - h * 0.45), bout)
        p.setPen(QPen(QColor("#3b2418"), 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(canne)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#c9c9d4"))
        p.drawEllipse(QPointF(base.x() - w * 0.012, base.y() - h * 0.12), 6, 6)   # le moulinet
        if self.etat == "vol":
            u = min(1.0, (now - self.t0) / 0.55)
            a, b = bout, self._pt(self.cible)
            pos = QPointF(a.x() + (b.x() - a.x()) * u, a.y() + (b.y() - a.y()) * u - math.sin(u * math.pi) * h * 0.18)
            p.setPen(QPen(QColor(255, 255, 255, 150), 1))
            p.drawLine(bout, pos)
            self._bouchon(p, pos, 7, "#e0483c")
        elif self.etat in ("lance", "mord", "combat"):
            bp = self._pt(self.bouchon)
            dy = math.sin(t * 2.5) * 2.5
            if self.etat == "mord":
                dy = 10 + math.sin(t * 26) * 5
            if self.etat == "combat":
                dy = 6 + math.sin(t * 18) * 3
            bpt = QPointF(bp.x(), bp.y() + dy)
            ten = self.tension if self.etat == "combat" else 0.25
            coul = QColor(255, 255, 255, 170) if ten < 0.8 else QColor(255, 170, 60, 230) if ten < 1 else QColor(
                255, 70, 60, 240)
            ligne = QPainterPath(bout)
            mil = QPointF((bout.x() + bpt.x()) / 2, (bout.y() + bpt.y()) / 2 + (1 - min(1, ten)) * h * 0.08)
            ligne.quadTo(mil, QPointF(bpt.x(), bpt.y() - 7))
            p.setPen(QPen(coul, 1.2 + ten))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(ligne)
            self._bouchon(p, bpt, 7, "#e0483c")
            if self.etat == "mord":
                p.fillRect(QRectF(0, 0, w, h), QColor(255, 209, 102, int(30 + 25 * math.sin(t * 12))))
                p.setPen(QPen(QColor(255, 255, 255, 170), 2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                r = 10 + (t * 40) % 30
                p.drawEllipse(QPointF(bpt.x(), bpt.y() + 6), r * 1.6, r * 0.5)
                self._bulle(p, QPointF(bpt.x(), bpt.y() - 46), "!", "#ff8a3c")
            if self.etat == "combat":
                self._jauges(p)
        if self.etat in ("attente", "prise") and self.vise is not None:     # où l'on va lancer
            vp = self._pt(self.vise)
            loin = self._loin(self.vise)
            p.setPen(QPen(QColor(255, 255, 255, 200), 2, Qt.PenStyle.DashLine))
            p.setBrush(QColor(255, 255, 255, 30))
            p.drawEllipse(vp, 16, 6)
            f = QFont()
            f.setPixelSize(12)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#ffd166"))
            p.drawText(QRectF(vp.x() - 40, vp.y() - 28, 80, 18), Qt.AlignmentFlag.AlignCenter,
                       "★" * (1 + int(loin * 2.2)))
        if coin == "nuit":                                # des lanternes sur la berge
            for k, (fx, fy) in enumerate(((0.05, 0.6), (0.17, 0.64))):
                x, y = fx * w, fy * h
                p.setPen(QPen(QColor("#2a1a10"), 3))
                p.drawLine(QPointF(x, y), QPointF(x, y + h * 0.16))
                from PyQt6.QtGui import QRadialGradient
                halo = QRadialGradient(x, y, 46)
                halo.setColorAt(0, QColor(255, 200, 110, int(150 + 30 * math.sin(t * 3 + k))))
                halo.setColorAt(1, QColor(255, 200, 110, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(halo)
                p.drawEllipse(QPointF(x, y), 46, 46)
                p.setBrush(QColor("#ffd27a"))
                p.drawRoundedRect(QRectF(x - 6, y - 9, 12, 16), 4, 4)
        if coin == "glace" and not self.carte:            # il neige doucement
            p.setPen(Qt.PenStyle.NoPen)
            for (fx, fy, r) in self.flocons:
                x = (fx * w + math.sin(t * 0.8 + fy * 9) * 14) % w
                y = ((fy + t * 0.03 * r) % 1.0) * h
                p.setBrush(QColor(255, 255, 255, 200))
                p.drawEllipse(QPointF(x, y), r, r)
        if nuit:                                          # des lucioles sur la berge
            for k in range(7):
                x = w * (0.03 + 0.2 * ((k * 0.37 + t * 0.02) % 1))
                y = h * (0.55 + 0.35 * ((k * 0.61) % 1)) + math.sin(t * 1.3 + k) * 10
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 240, 140, int(120 + 120 * math.sin(t * 3 + k * 2))))
                p.drawEllipse(QPointF(x, y), 2.2, 2.2)
        else:                                             # une libellule
            x = w * (0.45 + 0.25 * math.sin(t * 0.4))
            y = h * (0.5 + 0.04 * math.sin(t * 1.7))
            p.setPen(QPen(QColor("#2a6f97"), 2))
            p.drawLine(QPointF(x - 7, y), QPointF(x + 7, y))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(200, 235, 255, 150))
            a = 3 + 2 * abs(math.sin(t * 30))
            p.drawEllipse(QPointF(x + 1, y - a), 5, a)
            p.drawEllipse(QPointF(x + 1, y + a), 5, a)
        for k in range(6 if coin in ("lac", "nuit") else 0):   # roseaux au premier plan
            x = w * (0.2 + k * 0.012)
            bal = math.sin(t * 1.4 + k) * 4
            p.setPen(QPen(QColor("#3f7a3a" if not nuit else "#244a2a"), 2.2))
            p.drawLine(QPointF(x, h), QPointF(x + bal, h * (0.8 - 0.02 * (k % 3))))
            if k % 2 == 0:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#7a4a28"))
                p.drawRoundedRect(QRectF(x + bal - 2.5, h * (0.8 - 0.02 * (k % 3)) - 10, 5, 13), 2.5, 2.5)
        if self.saut:                                     # le poisson saute hors de l'eau
            emo, d0, t0 = self.saut
            u = (now - t0) / 0.9
            if u >= 1:
                self.saut = None
            else:
                a = self._pt(d0)
                b = QPointF(w * 0.5, h * 0.42)
                x = a.x() + (b.x() - a.x()) * u
                y = a.y() + (b.y() - a.y()) * u - math.sin(u * math.pi) * h * 0.25
                f = QFont()
                f.setPixelSize(int(40 + 30 * u))
                p.setFont(f)
                p.save()
                p.translate(x, y)
                p.rotate(-30 + 60 * u)
                p.drawText(QRectF(-60, -50, 120, 100), Qt.AlignmentFlag.AlignCenter, emo)
                p.restore()
        if self.saut_c and self.poisson and PP:          # pendant le combat, le poisson bondit hors de l'eau
            t0, d0 = self.saut_c
            u = min(1.0, (now - t0) / 0.75)
            a = self._pt(self.bouchon)
            L = max(34.0, min(h * 0.32, 26 + self.taille * 0.9))
            y = a.y() - math.sin(u * math.pi) * h * 0.2
            PP.dessiner_espece(p, self.poisson[0], self.poisson[2], a.x() - 20 * (u - 0.5), y, L, -40 + 80 * u,
                               now * 20, -1, now)
        if self.etat == "combat":                         # la consigne, en grand
            f = QFont()
            f.setPixelSize(max(16, int(h * 0.055)))
            f.setBold(True)
            f.setItalic(True)
            p.setFont(f)
            if self.tension >= 0.95 and self.tire:
                msg, coul = tr("RELÂCHE !"), "#ff5a4a"
            elif not self.tire:
                msg, coul = tr("MAINTIENS POUR MOULINER !"), "#ffd166"
            else:
                msg, coul = "", ""
            if msg and int(now * 3) % 3:
                zone = QRectF(0, h * 0.86, w * 0.8, h * 0.1)
                p.setPen(QColor(30, 10, 30, 200))
                p.drawText(zone.translated(2, 2), Qt.AlignmentFlag.AlignCenter, msg)
                p.setPen(QColor(coul))
                p.drawText(zone, Qt.AlignmentFlag.AlignCenter, msg)
        if self.carte and not self.saut:
            self._carte(p)

    def _bouchon(self, p, pt, r, coul):
        p.setPen(QPen(QColor("#2e1624"), 1.2))
        p.setBrush(QColor(coul))
        p.drawEllipse(QPointF(pt.x(), pt.y() - r * 0.55), r, r)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QPointF(pt.x(), pt.y() + r * 0.5), r, r * 0.7)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 160))
        p.drawEllipse(QPointF(pt.x() - r * 0.35, pt.y() - r * 0.9), r * 0.3, r * 0.22)

    def _bulle(self, p, pt, txt, coul):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(coul))
        p.drawEllipse(pt, 17, 17)
        f = QFont()
        f.setPixelSize(22)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(pt.x() - 17, pt.y() - 17, 34, 34), Qt.AlignmentFlag.AlignCenter, txt)

    def _jauges(self, p):
        """La tension du fil (à droite) et la distance du poisson (en haut)."""
        w, h = self.width(), self.height()
        jr = QRectF(w - 34, h * 0.12, 16, h * 0.56)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawRoundedRect(jr.adjusted(-5, -5, 5, 5), 12, 12)
        for (a, b, coul) in ((0, 0.1, "#7aa7d8"), (0.1, 0.8, "#55b061"), (0.8, 1.0, "#f0a33a"), (1.0, 1.25, "#e0483c")):
            p.setBrush(QColor(coul))
            p.drawRect(QRectF(jr.left(), jr.bottom() - jr.height() * b / 1.25, jr.width(),
                              jr.height() * (b - a) / 1.25))
        y = jr.bottom() - jr.height() * min(1.25, self.tension) / 1.25
        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(QColor("#2e1624"), 1.5))
        p.drawRoundedRect(QRectF(jr.left() - 6, y - 4, jr.width() + 12, 8), 4, 4)
        f = QFont()
        f.setPixelSize(16)
        p.setFont(f)
        p.drawText(QRectF(jr.left() - 12, jr.bottom() + 6, 40, 22), Qt.AlignmentFlag.AlignCenter, "🧵")
        br = QRectF(w * 0.25, 8, w * 0.5, 26)                 # le bandeau : qui on combat, et où il en est
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(20, 10, 30, 170))
        p.drawRoundedRect(br, 13, 13)
        p.setBrush(QColor("#ff8ac0"))
        p.drawRoundedRect(QRectF(br.left() + 3, br.top() + 3, (br.width() - 6) * min(1, self.progres), br.height() - 6), 10, 10)
        etat = (tr("il tire fort !") if self.progres < 0.35 else tr("il fatigue…") if self.progres < 0.75
                else tr("presque !"))
        nom = tr(self.poisson[1]) if self.poisson else "?"
        if self.poisson and self.poisson[3] == 3 and self.progres < 0.5:
            nom = tr("Quelque chose de gros")
        f.setPixelSize(13)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(br, Qt.AlignmentFlag.AlignCenter, f"{nom.upper()}  ·  {etat}")
        if self.tension >= 1.0 and int(time.monotonic() * 6) % 2:
            self._bulle(p, QPointF(jr.left() - 26, y), "!", "#e0483c")

    def _carte(self, p):
        """La carte de la prise : le poisson dessiné, son nom, sa rareté, sa taille et son poids, ce qu'il rapporte."""
        emo, nom, taille, rare, nouveau, record, t0, *reste = self.carte
        cle = reste[0] if reste else ""
        gain = reste[1] if len(reste) > 1 else VALEUR[rare]
        u = time.monotonic() - t0
        if u > 5.2:
            self.carte = None
            return
        a = min(1.0, u / 0.25) * (1.0 if u < 4.7 else max(0.0, (5.2 - u) / 0.5))
        w, h = self.width(), self.height()
        cw, ch = min(340, w * 0.62), min(250, h * 0.78)
        r = QRectF((w - cw) / 2, (h - ch) / 2 - 10 + (1 - min(1.0, u / 0.25)) * 20, cw, ch)
        p.setOpacity(a)
        if rare >= 2:                                      # des rayons derrière les belles prises
            p.save()
            p.translate(r.center())
            p.rotate(u * 20)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 220, 120, 50))
            for k in range(12):
                p.rotate(30)
                p.drawPolygon([QPointF(0, 0), QPointF(-18, -w), QPointF(18, -w)])
            p.restore()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawRoundedRect(r.translated(3, 6), 20, 20)
        bord = QColor({1: "#9cc3e6", 2: "#b79cf0", 3: "#e8b931"}[rare])
        p.setBrush(QColor("#fffaf2"))
        p.setPen(QPen(bord, 4))
        p.drawRoundedRect(r, 20, 20)
        bande = QRectF(r.left() + 2, r.top() + 2, r.width() - 4, 34)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bord.lighter(120))
        p.drawRoundedRect(bande, 18, 18)
        p.drawRect(QRectF(bande.left(), bande.top() + 16, bande.width(), 18))
        f = QFont()
        f.setPixelSize(17)
        f.setBold(True)
        f.setItalic(True)
        p.setFont(f)
        p.setPen(QColor("#2e1624"))
        p.drawText(bande, Qt.AlignmentFlag.AlignCenter, tr("NOUVELLE PRISE !") if nouveau else tr("BELLE PRISE !"))
        zone = QRectF(r.left() + 14, r.top() + 44, r.width() - 28, r.height() * 0.38)
        p.setBrush(QColor("#dff1ff"))
        p.drawRoundedRect(zone, 14, 14)
        if PP:
            PP.dessiner_espece(p, cle, emo, zone.center().x(), zone.center().y(), min(zone.width() * 0.62, zone.height() * 1.4),
                               math.sin(u * 2) * 4, u * 6, 1, u)
        else:
            f.setPixelSize(54)
            p.setFont(f)
            p.drawText(zone, Qt.AlignmentFlag.AlignCenter, emo)
        y = zone.bottom() + 8
        f.setPixelSize(20)
        f.setItalic(True)
        p.setFont(f)
        p.setPen(QColor("#2e1624"))
        p.drawText(QRectF(r.left() + 16, y, r.width() - 32, 28), Qt.AlignmentFlag.AlignLeft, tr(nom))
        y += 30
        f.setPixelSize(13)
        f.setItalic(False)
        p.setFont(f)
        p.setPen(QColor("#c08a10") if rare == 3 else QColor("#7a5ab8") if rare == 2 else QColor("#4a7aa8"))
        p.drawText(QRectF(r.left() + 16, y, r.width() / 2, 22), Qt.AlignmentFlag.AlignLeft,
                   "★" * rare + "  " + tr({1: "COMMUN", 2: "RARE", 3: "LÉGENDAIRE"}[rare]))
        kg = PP.poids_kg(cle, taille) if PP else None
        p.setPen(QColor("#2e1624"))
        p.drawText(QRectF(r.left() + r.width() / 2, y, r.width() / 2 - 16, 22), Qt.AlignmentFlag.AlignRight,
                   f"{str(taille).replace('.', ',')} cm" + (f"  ·  {PP.texte_poids(kg)}" if kg else ""))
        y += 28
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor("#5a4a6a"))
        p.drawText(QRectF(r.left() + 16, y, r.width() / 2, 24), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   f"+{gain} " + tr("coquillages"))
        badge = tr("RECORD BATTU !") if record else tr("NOUVEAU !") if nouveau else ""
        if badge:
            f.setBold(True)
            p.setFont(f)
            bw = QFontMetrics(f).horizontalAdvance(badge) + 22
            br = QRectF(r.right() - 16 - bw, y, bw, 24)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#ff5fa8"))
            p.drawRoundedRect(br, 12, 12)
            p.setPen(QColor("#ffffff"))
            p.drawText(br, Qt.AlignmentFlag.AlignCenter, badge)
        p.setOpacity(1.0)


def _lisse_d(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ 🌱 le jardin, dessiné : elle jardine, tu l'aides
def _duree(s):
    m = max(1, int(round(s / 60)))
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d}"


def dessiner_plante(p, cle, f, x, base, ech, t, k):
    """Une plante, selon son espèce et son âge (f : 0 → 1). ech : l'échelle (la hauteur de la parcelle)."""
    s = min(1.0, f)
    bal = math.sin(t * 1.6 + x * 0.05 + k) * 2 * s
    vert, vert2 = QColor("#4fa35b"), QColor("#3d8a4a")
    p.setPen(Qt.PenStyle.NoPen)
    if f < 0.12:                                          # la graine dans sa petite butte
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawEllipse(QPointF(x, base + 1), 7, 3)
        p.setBrush(QColor("#7a5232"))
        p.drawEllipse(QPointF(x, base - 1), 6, 3)
        if f > 0.05:
            p.setPen(QPen(vert, 2))
            p.drawLine(QPointF(x, base - 2), QPointF(x + 1, base - 7))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(vert)
            p.drawEllipse(QPointF(x - 3, base - 8), 3, 1.6)
            p.drawEllipse(QPointF(x + 4, base - 8), 3, 1.6)
        return

    def feuille(cx, cy, rx, ry, angle, coul=vert):
        p.save()
        p.translate(cx, cy)
        p.rotate(angle)
        p.setBrush(coul)
        p.drawEllipse(QPointF(0, 0), rx, ry)
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.drawLine(QPointF(-rx * 0.8, 0), QPointF(rx * 0.8, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.restore()

    if cle == "salade":                                    # une rosette de feuilles frisées
        r = ech * (0.08 + 0.14 * s)
        for n in range(7):
            a = n * 360 / 7 + 10
            feuille(x + math.cos(math.radians(a)) * r * 0.55, base - r * 0.5 + math.sin(math.radians(a)) * r * 0.25,
                    r * 0.7, r * 0.38, a, vert if n % 2 else QColor("#6cc070"))
        p.setBrush(QColor("#b9e48a"))
        p.drawEllipse(QPointF(x, base - r * 0.55), r * 0.4, r * 0.3)
    elif cle == "carotte":                                 # fanes plumeuses, et le haut orange qui dépasse
        hh = ech * (0.15 + 0.35 * s)
        for n in (-1, 0, 1):
            top = QPointF(x + n * hh * 0.25 + bal, base - hh * (1 - 0.15 * abs(n)))
            p.setPen(QPen(vert2, 1.6))
            p.drawLine(QPointF(x, base - 2), top)
            p.setPen(Qt.PenStyle.NoPen)
            for m in range(4):
                u = 0.35 + m * 0.18
                cx = x + (top.x() - x) * u
                cy = base + (top.y() - base) * u
                feuille(cx - 3, cy, 3.5, 1.6, -30, vert)
                feuille(cx + 3, cy, 3.5, 1.6, 30, vert)
        if f >= 0.6:
            orange = QPainterPath(QPointF(x - 6, base - 3))
            orange.lineTo(QPointF(x + 6, base - 3))
            orange.lineTo(QPointF(x, base + 8 * s))
            orange.closeSubpath()
            p.setBrush(QColor("#f08a24"))
            p.drawPath(orange)
    elif cle == "fraise":                                  # touffe basse, fleurs blanches puis fraises
        r = ech * (0.06 + 0.1 * s)
        for n in range(3):
            a = -150 + n * 60
            cx = x + math.cos(math.radians(a)) * r * 1.2 + bal
            cy = base - r * 0.9 + math.sin(math.radians(a)) * r * 0.6
            p.setPen(QPen(vert2, 1.4))
            p.drawLine(QPointF(x, base), QPointF(cx, cy))
            p.setPen(Qt.PenStyle.NoPen)
            for d in (-30, 0, 30):
                feuille(cx + math.sin(math.radians(d)) * r * 0.5, cy - math.cos(math.radians(d)) * r * 0.4,
                        r * 0.45, r * 0.3, d + 90, vert)
        if 0.55 <= f < 1:
            for dx in (-r, r * 0.8):
                p.setBrush(QColor("#ffffff"))
                for n in range(5):
                    a = n * math.pi * 2 / 5
                    p.drawEllipse(QPointF(x + dx + math.cos(a) * 2.6, base - 3 + math.sin(a) * 2.6), 2.2, 2.2)
                p.setBrush(QColor("#ffd166"))
                p.drawEllipse(QPointF(x + dx, base - 3), 1.6, 1.6)
        if f >= 1:
            for dx in (-r * 1.1, 0, r * 1.0):
                fr = QPainterPath(QPointF(x + dx - 5, base - 6))
                fr.quadTo(QPointF(x + dx, base - 9), QPointF(x + dx + 5, base - 6))
                fr.quadTo(QPointF(x + dx + 3, base + 4), QPointF(x + dx, base + 6))
                fr.quadTo(QPointF(x + dx - 3, base + 4), QPointF(x + dx - 5, base - 6))
                p.setBrush(QColor("#e0293c"))
                p.drawPath(fr)
                p.setBrush(QColor("#ffe08a"))
                for (ex, ey) in ((-2, -2), (2, -1), (0, 2)):
                    p.drawEllipse(QPointF(x + dx + ex, base + ey), 0.7, 0.7)
                p.setBrush(vert)
                p.drawEllipse(QPointF(x + dx, base - 7), 4, 1.6)
    elif cle == "tomate":                                  # un tuteur, la tige qui grimpe, fleurs puis tomates
        hh = ech * (0.2 + 0.5 * s)
        p.setPen(QPen(QColor("#a07a4a"), 2.4))
        p.drawLine(QPointF(x + 5, base + 2), QPointF(x + 5, base - ech * 0.72))
        tige = QPainterPath(QPointF(x, base))
        tige.cubicTo(QPointF(x - 6 + bal, base - hh * 0.3), QPointF(x + 8 + bal, base - hh * 0.6),
                     QPointF(x + 2 + bal, base - hh))
        p.setPen(QPen(vert2, 2.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(tige)
        p.setPen(Qt.PenStyle.NoPen)
        for m in range(1, 5):
            u = m / 5
            cy = base - hh * u
            feuille(x - 7 + bal * u, cy, 6 * s + 2, 3 * s + 1, -25, vert)
            feuille(x + 9 + bal * u, cy - 4, 6 * s + 2, 3 * s + 1, 25, vert)
        if 0.55 <= f < 1:
            p.setBrush(QColor("#ffd94a"))
            for m in (0.5, 0.8):
                p.drawEllipse(QPointF(x + 2 + bal, base - hh * m), 2.6, 2.6)
        if f >= 1:
            for (dx, m) in ((-6, 0.45), (8, 0.62), (-2, 0.8)):
                cx, cy = x + dx + bal, base - hh * m
                p.setBrush(QColor("#e8412f"))
                p.drawEllipse(QPointF(cx, cy), 6, 5.5)
                p.setBrush(QColor(255, 255, 255, 120))
                p.drawEllipse(QPointF(cx - 2, cy - 2), 1.8, 1.4)
                p.setBrush(vert2)
                p.drawEllipse(QPointF(cx, cy - 5), 3, 1.4)
    elif cle == "tournesol":                               # grande tige, puis la fleur qui suit le soleil
        hh = ech * (0.25 + 0.75 * s)
        top = QPointF(x + bal * 2, base - hh)
        p.setPen(QPen(vert2, 3))
        p.drawLine(QPointF(x, base), top)
        p.setPen(Qt.PenStyle.NoPen)
        feuille(x - 8, base - hh * 0.35, 9 * s + 3, 4 * s + 2, -20, vert)
        feuille(x + 8, base - hh * 0.55, 9 * s + 3, 4 * s + 2, 20, vert)
        if f >= 0.5:
            r = 4 + 9 * max(0.0, (f - 0.5) / 0.5)
            if f >= 0.85:
                p.setBrush(QColor("#ffc91f"))
                for n in range(12):
                    a = n * 30 + t * 4
                    p.save()
                    p.translate(top)
                    p.rotate(a)
                    p.drawEllipse(QPointF(r * 1.1, 0), r * 0.6, r * 0.25)
                    p.restore()
                p.setBrush(QColor("#6b3f1d"))
                p.drawEllipse(top, r * 0.7, r * 0.7)
            else:
                p.setBrush(QColor("#79b84a"))
                p.drawEllipse(top, r * 0.6, r * 0.6)
    elif cle == "citrouille":                              # une liane qui court, puis la citrouille
        ln = ech * (0.2 + 0.45 * s)
        liane = QPainterPath(QPointF(x - ln, base - 2))
        liane.cubicTo(QPointF(x - ln * 0.5, base - 10), QPointF(x + ln * 0.3, base + 4), QPointF(x + ln, base - 4))
        p.setPen(QPen(vert2, 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(liane)
        p.setPen(Qt.PenStyle.NoPen)
        for u in (0.15, 0.45, 0.8):
            feuille(x - ln + 2 * ln * u, base - 9, 7 * s + 3, 5 * s + 2, 0, vert if u != 0.45 else QColor("#5fb36a"))
        if f >= 0.45:
            g = max(0.3, min(1.0, (f - 0.45) / 0.55))
            rx, ry = 13 * g, 9 * g
            coul = QColor("#f28c28") if f >= 1 else QColor("#9ccc5a")
            p.setBrush(coul.darker(115))
            p.drawEllipse(QPointF(x, base - ry * 0.4), rx, ry)
            p.setBrush(coul)
            p.drawEllipse(QPointF(x, base - ry * 0.4), rx * 0.55, ry)
            p.setBrush(QColor("#6b4423"))
            p.drawRect(QRectF(x - 1.5, base - ry * 1.4 - 4, 3, 5))
    elif cle == "muguet":                                  # 🌼 deux grandes feuilles et des clochettes blanches
        hh = ech * (0.15 + 0.4 * s)
        feuille(x - 4, base - hh * 0.45, hh * 0.18, hh * 0.5, -12, vert)
        feuille(x + 5, base - hh * 0.4, hh * 0.16, hh * 0.45, 14, QColor("#5cb866"))
        p.setPen(QPen(vert2, 1.6))
        tige = QPainterPath(QPointF(x, base))
        tige.quadTo(QPointF(x + 2 + bal, base - hh * 0.8), QPointF(x + 10 + bal, base - hh * 0.95))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(tige)
        p.setPen(Qt.PenStyle.NoPen)
        if f >= 0.5:
            for n in range(int(2 + 4 * min(1, (f - 0.5) * 2))):
                u = 0.45 + n * 0.11
                cx, cy = x + 2 + bal + n * 1.8, base - hh * (0.5 + n * 0.08) + 3
                p.setBrush(QColor("#ffffff"))
                p.drawEllipse(QPointF(cx + 3, cy + 3), 2.6 + u, 2.8 + u)
    elif cle == "pasteque":                                # 🍉 des tiges rampantes, puis une grosse pastèque rayée
        r = ech * (0.06 + 0.12 * s)
        p.setPen(QPen(vert2, 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for d in (-1, 1):
            tg = QPainterPath(QPointF(x, base))
            tg.quadTo(QPointF(x + d * r, base - r * 0.8 + bal), QPointF(x + d * r * 2, base - 2))
            p.drawPath(tg)
        p.setPen(Qt.PenStyle.NoPen)
        for d in (-1.6, -0.7, 0.7, 1.6):
            feuille(x + d * r, base - r * 0.5, r * 0.4, r * 0.3, d * 20, vert)
        if f >= 0.45:
            g = max(0.3, min(1.0, (f - 0.45) / 0.55))
            rx, ry = 15 * g, 10 * g
            p.setBrush(QColor("#2f7a3a"))
            p.drawEllipse(QPointF(x, base - ry * 0.5), rx, ry)
            p.setPen(QPen(QColor("#9bd36a"), 1.6))
            for k2 in (-0.5, 0, 0.5):
                p.drawArc(QRectF(x - rx * (1 - abs(k2)), base - ry * 1.5, 2 * rx * (1 - abs(k2)), 2 * ry), 0, 180 * 16)
            p.setPen(Qt.PenStyle.NoPen)
    elif cle == "sapin":                                   # 🎄 un petit sapin, et ses boules quand il est prêt
        hh = ech * (0.18 + 0.5 * s)
        p.setBrush(QColor("#6b4423"))
        p.drawRect(QRectF(x - 2.5, base - 6, 5, 7))
        for n, (lg, y0) in enumerate(((0.5, 0.0), (0.4, 0.3), (0.28, 0.58))):
            tri = QPainterPath(QPointF(x - hh * lg + bal * n * 0.3, base - 4 - hh * y0))
            tri.lineTo(QPointF(x + hh * lg + bal * n * 0.3, base - 4 - hh * y0))
            tri.lineTo(QPointF(x + bal * (n + 1) * 0.3, base - 4 - hh * (y0 + 0.45)))
            tri.closeSubpath()
            p.setBrush(QColor("#2e7d4f") if n % 2 == 0 else QColor("#3d9a5f"))
            p.drawPath(tri)
        if f >= 1:
            for k2, (dx, dy, c) in enumerate(((-0.25, 0.15, "#e0293c"), (0.2, 0.25, "#ffd166"),
                                             (-0.1, 0.45, "#4aa3ff"), (0.15, 0.6, "#e0293c"))):
                p.setBrush(QColor(c))
                p.drawEllipse(QPointF(x + dx * hh, base - 4 - hh * dy), 2.6, 2.6)
            p.setBrush(QColor("#ffd166"))
            p.drawEllipse(QPointF(x + bal * 0.9, base - 4 - hh * 1.03), 3.5, 3.5)


class JardinScene(QWidget):
    """Six parcelles dans un vrai petit jardin. Viki va de l'une à l'autre : elle arrose ce qui a soif, récolte ce
    qui est mûr, enlève les mauvaises herbes et les escargots, et plante parfois une salade en cadeau.
    Clique sur une parcelle pour l'aider : la bulle te dit ce que tu vas faire."""

    def __init__(self, det, avatar=None):
        super().__init__()
        self.det = det
        self.avatar = avatar
        self.poses = {}                   # le personnage dessiné sans arme : debout, arrose, panier, jardine
        self.pluie = 0.0                  # 🌧️ fin de l'averse (monotonic)
        self.setMinimumHeight(360)
        self.setMouseTracking(True)
        self.survol = -1
        self.vx = 0.5                     # position de Viki (0..1 de la largeur)
        self.cible = None                 # (parcelle, tâche)
        self.outil, self.outil_t = "", 0.0
        self.t0 = time.monotonic()
        self.effets = []                  # ("eau" | "terre" | "panier" | "bravo", parcelle, début, texte)
        self.horloge = QTimer(self, interval=33, timeout=self._tick)
        self.horloge.start()
        self.cerveau = QTimer(self, singleShot=True, timeout=self._choisir)
        self.cerveau.start(2500)

    # ---- géométrie
    def _rects(self):
        w, h = self.width(), self.height()
        top = h * 0.4
        pw, ph = w * 0.25, (h * 0.84 - top) / 2 - 12
        out = []
        for i in range(PARCELLES):
            r, c = divmod(i, 3)
            x = w * 0.08 + c * (pw + w * 0.045)
            y = top + 10 + r * (ph + 22)
            out.append(QRectF(x, y, pw, ph))
        return out

    def _ici(self, pos):
        for i, r in enumerate(self._rects()):
            if r.contains(pos):
                return i
        return -1

    def _intrus(self, pl):
        return pl and (pl.get("herbe") or pl.get("escargot"))

    def _action(self, i):
        """Ce qu'un clic fera sur cette parcelle (pour la bulle)."""
        d = self.det.d["jardin"]
        pl = d[i] if i < len(d) else None
        if self._intrus(pl):
            return "🧤 " + tr("Enlever l'intrus") + " (+1 🐚)"
        if not pl:
            cle = self.det.graine_choisie
            if int(self.det.d["graines"].get(cle, 0)) <= 0:
                cle = next((k for k, n in self.det.d["graines"].items() if n > 0), None)
            if not cle:
                return "🛒 " + tr("Plus de graines : achète-en en bas !")
            g = next(x for x in GRAINES if x[0] == cle)
            return "🌱 " + tr("Planter :") + f" {g[2]} {tr(g[1])}"
        g = next((x for x in GRAINES if x[0] == pl["graine"]), GRAINES[0])
        if self.det._pousse(pl) >= 1:
            return "🧺 " + tr("Récolter") + f" (+{g[5]} 🐚)"
        if not (pl.get("arrose") and time.time() - pl["arrose"] < 4 * 3600):
            return "💧 " + tr("Arroser (ça pousse 2× plus vite)")
        return "🌿 " + tr("Ça pousse… déjà arrosé !")

    def effet(self, sorte, i, texte=""):
        self.effets.append((sorte, i, time.monotonic(), texte))

    # ---- Viki
    def _taches(self):
        d, now = self.det.d["jardin"], time.time()
        t = []
        for i, pl in enumerate(d[:PARCELLES]):
            if not pl:
                continue
            if self._intrus(pl):
                t.append((i, "intrus"))
                continue
            f = self.det._pousse(pl)
            if f >= 1:
                pl.setdefault("mur", now)
                if now - pl["mur"] > 120:
                    t.append((i, "recolte"))
            elif not (pl.get("arrose") and now - pl["arrose"] < 4 * 3600):
                t.append((i, "arrose"))
        vides = [i for i, pl in enumerate(d[:PARCELLES]) if not pl]
        if vides and random.random() < 0.25:
            t.append((random.choice(vides), "plante"))
        return t

    def _choisir(self):
        self.cerveau.start(random.randint(3500, 6500))
        if not self.isVisible():
            return
        d = self.det.d["jardin"]
        plantees = [i for i, pl in enumerate(d[:PARCELLES]) if pl and not self._intrus(pl)]
        if plantees and random.random() < 0.07:            # de temps en temps, un intrus arrive
            pl = d[random.choice(plantees)]
            pl["escargot" if random.random() < 0.35 else "herbe"] = True
            self.det._save()
        soif = [i for i, pl in enumerate(d[:PARCELLES]) if pl and not self._intrus(pl)
                and self.det._pousse(pl) < 1 and not (pl.get("arrose") and time.time() - pl["arrose"] < 4 * 3600)]
        if len(soif) >= 2 and moment() != "nuit" and time.monotonic() > self.pluie + 600 and random.random() < 0.06:
            self.averse()
        if self.cible:
            return
        t = self._taches()
        if t:
            self.cible = random.choice(t)
        elif random.random() < 0.5:
            self.cible = (random.randrange(PARCELLES), "flane")

    def _tick(self):
        if not self.isVisible():
            return
        if self.cible:
            r = self._rects()[self.cible[0]]
            but = (r.center().x() - r.width() * 0.62) / max(1, self.width())
            dx = but - self.vx
            if abs(dx) > 0.004:
                self.vx += max(-0.006, min(0.006, dx))
            elif not self.outil:
                self._agir()
        if self.outil and time.monotonic() - self.outil_t > 1.6:
            self.outil = ""
            self.cible = None
        now = time.monotonic()
        self.effets = [e for e in self.effets if now - e[2] < 1.4]
        self.update()

    def _agir(self):
        i, tache = self.cible
        d = self.det.d["jardin"]
        pl = d[i]
        self.outil_t = time.monotonic()
        if tache == "intrus" and self._intrus(pl):
            pl.pop("herbe", None)
            pl.pop("escargot", None)
            self.outil = "🧤"
            self.det._son("plante", 0.3)
            self.effet("terre", i)
        elif tache == "arrose" and pl and self.det._pousse(pl) < 1:
            pl["arrose"] = time.time()
            self.outil = "💧"
            self.det._son("arrose", 0.35)
            self.det._live("jardin_arrose")
            self.effet("eau", i)
        elif tache == "recolte" and pl and self.det._pousse(pl) >= 1:
            g = next((x for x in GRAINES if x[0] == pl["graine"]), GRAINES[0])
            self.outil = "🧺"
            self.det._son("recolte", 0.4)
            self.effet("panier", i, f"{g[2]} +{g[5]} 🐚")
            self.det._recolter(i, par_elle=True)
            self.det._live("jardin_recolte")
        elif tache == "plante" and not pl:
            d[i] = {"graine": "salade", "t": time.time(), "arrose": time.time()}
            self.outil = "🌱"
            self.det._son("plante", 0.4)
            self.det._live("jardin_plante")
            self.effet("terre", i)
        else:
            self.outil = "🎵" if tache == "flane" else ""
            if not self.outil:
                self.cible = None
                return
        self.det._save()
        self.det._maj_jardin()

    def averse(self):
        """🌧️ Une petite averse : tout le jardin est arrosé d'un coup."""
        self.pluie = time.monotonic() + 9
        for pl in self.det.d["jardin"][:PARCELLES]:
            if pl and not self._intrus(pl) and self.det._pousse(pl) < 1:
                pl["arrose"] = time.time()
        self.det._save()
        self.det._maj_jardin()
        self.det.dire(random.choice(["Oh, il pleut ! Tout le jardin est arrosé. 🌧️",
                                     "Une petite averse : les plantes sont contentes ! 🌱"]))

    def aide(self, i):
        """Tu as cliqué : si elle allait justement s'en occuper, elle te remercie."""
        if self.cible and self.cible[0] == i and self.cible[1] != "flane" and not self.outil:
            self.cible = None
            self.det._live("jardin_merci")

    # ---- dessin
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        mo = moment()
        pal = PALETTES[mo]
        nuit = mo == "nuit"
        t = time.monotonic() - self.t0
        horizon = h * 0.3
        dessiner_ciel(p, w, h, horizon, t, pal, nuit)
        dessiner_lointain(p, w, horizon, pal)
        g = QLinearGradient(0, horizon, 0, h)
        g.setColorAt(0, QColor(pal["colline"]).lighter(105))
        g.setColorAt(1, QColor(pal["berge"]).darker(110))
        p.setPen(Qt.PenStyle.NoPen)
        p.fillRect(QRectF(0, horizon, w, h - horizon), g)
        sa = saison()
        if sa == "hiver":                                 # ❄️ un voile de neige sur l'herbe
            p.fillRect(QRectF(0, horizon, w, h - horizon), QColor(255, 255, 255, 70 if not nuit else 40))
        elif sa == "automne":
            p.fillRect(QRectF(0, horizon, w, h - horizon), QColor(200, 120, 40, 28))
        # la cabane à outils, et un arbre
        cab = QRectF(w * 0.015, horizon - h * 0.02, w * 0.11, h * 0.13)
        p.setBrush(QColor("#c98a5a" if not nuit else "#6a4a32"))
        p.drawRect(cab)
        toit = QPainterPath(QPointF(cab.left() - 6, cab.top()))
        toit.lineTo(QPointF(cab.center().x(), cab.top() - h * 0.07))
        toit.lineTo(QPointF(cab.right() + 6, cab.top()))
        toit.closeSubpath()
        p.setBrush(QColor("#b5453a" if not nuit else "#5a2a28"))
        p.drawPath(toit)
        p.setBrush(QColor("#7a4a2a"))
        p.drawRect(QRectF(cab.center().x() - cab.width() * 0.15, cab.bottom() - cab.height() * 0.6,
                          cab.width() * 0.3, cab.height() * 0.6))
        p.setBrush(QColor("#ffe9a8" if nuit else "#bfe3ff"))
        p.drawRect(QRectF(cab.left() + cab.width() * 0.08, cab.top() + cab.height() * 0.2, cab.width() * 0.18,
                          cab.height() * 0.22))
        tx = w * 0.93
        p.setBrush(QColor("#7a4a2a"))
        p.drawRect(QRectF(tx - 6, horizon - h * 0.08, 12, h * 0.16))
        for (dx, dy, r) in ((0, -0.14, 0.075), (-0.035, -0.1, 0.06), (0.035, -0.1, 0.06)):
            p.setBrush(QColor(pal["arbres"]).lighter(125))
            p.drawEllipse(QPointF(tx + dx * w, horizon + dy * h), r * w, r * w * 0.85)
        if not nuit:
            p.setBrush(QColor("#e8412f"))
            for (dx, dy) in ((-0.03, -0.12), (0.02, -0.16), (0.04, -0.09)):
                p.drawEllipse(QPointF(tx + dx * w, horizon + dy * h), 3.5, 3.5)
        # la clôture, avec des fleurs à son pied
        p.setPen(QPen(QColor("#f1e4cc" if not nuit else "#7a6a58"), 5, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        for k in range(int(w * 0.14), int(w * 0.86), 24):
            p.drawLine(QPointF(k, horizon + h * 0.02), QPointF(k, horizon + h * 0.1))
        p.setPen(QPen(QColor("#e6d6b8" if not nuit else "#6a5a48"), 3))
        p.drawLine(QPointF(w * 0.13, horizon + h * 0.04), QPointF(w * 0.87, horizon + h * 0.04))
        p.drawLine(QPointF(w * 0.13, horizon + h * 0.08), QPointF(w * 0.87, horizon + h * 0.08))
        rnd = random.Random(4)
        p.setPen(Qt.PenStyle.NoPen)
        for _ in range(26):
            fx = rnd.uniform(0.14, 0.86) * w
            fy = horizon + h * rnd.uniform(0.095, 0.12)
            p.setBrush(QColor(rnd.choice(("#ff8fb8", "#ffd166", "#c9a7ff", "#ffffff", "#ff7b54"))))
            for n in range(5):
                a = n * math.pi * 2 / 5
                p.drawEllipse(QPointF(fx + math.cos(a) * 2.6, fy + math.sin(a) * 2.6), 2.2, 2.2)
        # l'allée où marche Viki
        allee = QRectF(0, h * 0.88, w, h * 0.12)
        p.setBrush(QColor("#e2cfa6" if not nuit else "#6a5a40"))
        p.drawRect(allee)
        for _ in range(30):
            p.setBrush(QColor(0, 0, 0, 22))
            p.drawEllipse(QPointF(rnd.uniform(0, w), rnd.uniform(allee.top() + 4, h - 3)), rnd.uniform(3, 7), 2.4)
        # 🪨 des pierres plates dans l'allée
        for k in range(9):
            sx = w * (0.06 + k * 0.11)
            p.setBrush(QColor("#c9b896" if not nuit else "#5a4e3a"))
            p.drawEllipse(QPointF(sx, allee.top() + allee.height() * 0.55), w * 0.03, allee.height() * 0.22)
        # 🐸 la petite mare, à droite, sous l'arbre
        mare = QRectF(w * 0.928, horizon + h * 0.14, w * 0.066, h * 0.08)
        p.setBrush(QColor("#8a8a7a"))
        p.drawEllipse(mare.adjusted(-5, -4, 5, 4))
        gm = QLinearGradient(mare.topLeft(), mare.bottomLeft())
        gm.setColorAt(0, QColor("#7fc4e8" if not nuit else "#2a4a6a"))
        gm.setColorAt(1, QColor("#3f86b8" if not nuit else "#1a2e48"))
        p.setBrush(gm)
        p.drawEllipse(mare)
        p.setBrush(QColor("#5aa04a"))
        p.drawEllipse(QPointF(mare.left() + mare.width() * 0.32, mare.center().y() + 2), 9, 5)
        p.setBrush(QColor("#ff9fc4"))
        p.drawEllipse(QPointF(mare.left() + mare.width() * 0.32, mare.center().y() - 1), 3, 3)
        p.setPen(QPen(QColor(255, 255, 255, 110), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        rr = (time.monotonic() * 8) % 18
        p.drawEllipse(QPointF(mare.left() + mare.width() * 0.68, mare.center().y()), rr, rr * 0.35)
        p.setPen(Qt.PenStyle.NoPen)
        now = time.time()
        d = self.det.d["jardin"]
        fp = QFont()
        for i, r in enumerate(self._rects()):
            pl = d[i] if i < len(d) else None
            mouille = pl and pl.get("arrose") and now - pl["arrose"] < 4 * 3600
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 45))
            p.drawRoundedRect(r.translated(2, 5), 10, 10)
            p.setBrush(QColor("#9a6a3c"))                         # le cadre en bois
            p.drawRoundedRect(r, 10, 10)
            p.setBrush(QColor("#7d5330"))
            p.drawRoundedRect(QRectF(r.left(), r.bottom() - 7, r.width(), 7), 4, 4)
            terre = r.adjusted(7, 7, -7, -10)
            gt = QLinearGradient(terre.topLeft(), terre.bottomLeft())
            gt.setColorAt(0, QColor("#5a3a22" if mouille else "#8a5e38"))
            gt.setColorAt(1, QColor("#4a2e1a" if mouille else "#74492a"))
            p.setBrush(gt)
            p.drawRoundedRect(terre, 6, 6)
            gr_rnd = random.Random(i * 31)
            p.setBrush(QColor(255, 255, 255, 25 if not mouille else 12))
            for _ in range(18):
                p.drawEllipse(QPointF(gr_rnd.uniform(terre.left() + 4, terre.right() - 4),
                                      gr_rnd.uniform(terre.top() + 4, terre.bottom() - 4)), 1.4, 1.0)
            p.setPen(QPen(QColor(0, 0, 0, 35), 1.4))
            for k in range(1, 3):
                y = terre.top() + terre.height() * k / 3
                p.drawLine(QPointF(terre.left() + 8, y), QPointF(terre.right() - 8, y))
            if mouille:                                       # des reflets d'eau
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(150, 200, 255, 60))
                p.drawEllipse(QPointF(terre.left() + terre.width() * 0.3, terre.center().y()), 9, 3)
                p.drawEllipse(QPointF(terre.left() + terre.width() * 0.72, terre.top() + terre.height() * 0.7), 7, 2.4)
            if i == self.survol:
                p.setPen(QPen(QColor("#ffffff"), 3))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(r.adjusted(-3, -3, 3, 3), 12, 12)
            if not pl:
                p.setPen(QColor(255, 255, 255, 140))
                fp.setPixelSize(int(r.height() * 0.3))
                p.setFont(fp)
                p.drawText(terre, Qt.AlignmentFlag.AlignCenter, "+")
                continue
            gr = next((x for x in GRAINES if x[0] == pl["graine"]), GRAINES[0])
            f = self.det._pousse(pl)
            base = terre.bottom() - terre.height() * 0.32
            offs = (-1, 1) if gr[0] == "citrouille" else (-1, 0, 1)
            for k in offs:
                x = terre.center().x() + k * terre.width() * (0.3 if gr[0] != "citrouille" else 0.24)
                dessiner_plante(p, gr[0], f, x, base, r.height(), t, k + i)
            if pl.get("herbe"):                                  # la mauvaise herbe
                hx = terre.left() + terre.width() * 0.15
                p.setPen(QPen(QColor("#6f8f2f"), 2))
                for a in (-30, -10, 10, 30):
                    p.drawLine(QPointF(hx, base + 4), QPointF(hx + math.sin(math.radians(a)) * 12,
                                                              base + 4 - math.cos(math.radians(a)) * 14))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#ffe14d"))
                p.drawEllipse(QPointF(hx + 3, base - 12), 3, 3)
            if pl.get("escargot"):                               # l'escargot qui grignote
                fp.setPixelSize(18)
                p.setFont(fp)
                ex = terre.left() + terre.width() * (0.6 + 0.2 * math.sin(t * 0.3 + i))
                p.drawText(QRectF(ex - 14, base - 4, 28, 24), Qt.AlignmentFlag.AlignCenter, "🐌")
            if f >= 1:                                           # ça brille : c'est mûr
                p.setPen(QPen(QColor(255, 236, 140, int(120 + 100 * math.sin(t * 4))), 2.5))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(r.adjusted(2, 2, -2, -2), 9, 9)
                for n in range(3):                               # et ça scintille
                    a = t * 1.5 + n * 2.1
                    sx = r.left() + r.width() * (0.5 + 0.42 * math.cos(a))
                    sy = r.top() + r.height() * (0.45 + 0.35 * math.sin(a * 1.3))
                    p.setPen(QPen(QColor(255, 250, 200, 200), 1.6))
                    p.drawLine(QPointF(sx - 4, sy), QPointF(sx + 4, sy))
                    p.drawLine(QPointF(sx, sy - 4), QPointF(sx, sy + 4))
            # la petite étiquette : nom, progression, temps restant
            pill = QRectF(r.left() + 8, r.bottom() - 26, r.width() - 16, 16)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(30, 20, 10, 150))
            p.drawRoundedRect(pill, 8, 8)
            barre = QRectF(pill.left() + 3, pill.bottom() - 5, (pill.width() - 6) * min(1.0, f), 3)
            p.setBrush(QColor("#ffd166" if f >= 1 else "#8fd18a"))
            p.drawRoundedRect(barre, 1.5, 1.5)
            fp.setPixelSize(10)
            fp.setBold(True)
            p.setFont(fp)
            p.setPen(QColor("#fffaf0"))
            if f >= 1:
                reste = tr("Prêt !")
            else:
                reste_s = (1 - f) * gr[3] * 60
                if mouille:
                    reste_s = max(reste_s / 2, reste_s - (pl["arrose"] + 4 * 3600 - now))
                reste = "~" + _duree(reste_s)
            p.drawText(pill.adjusted(6, -3, -6, -3), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                       f"{gr[2]} {tr(gr[1])}" + (" 💧" if mouille and f < 1 else ""))
            p.drawText(pill.adjusted(6, -3, -6, -3), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, reste)
            fp.setBold(False)
        # les petites bêtes : papillons et abeilles le jour, lucioles la nuit
        p.setPen(Qt.PenStyle.NoPen)
        if nuit:
            for k in range(10):
                x = w * ((k * 0.37 + t * 0.015) % 1)
                y = h * (0.42 + 0.4 * ((k * 0.61) % 1)) + math.sin(t * 1.3 + k) * 12
                p.setBrush(QColor(255, 240, 140, int(120 + 120 * math.sin(t * 3 + k * 2))))
                p.drawEllipse(QPointF(x, y), 2.4, 2.4)
        else:
            for k, coul in enumerate(("#ff8fb8", "#8fc8ff", "#ffd166")):
                x = w * (0.2 + 0.6 * (0.5 + 0.5 * math.sin(t * 0.23 + k * 2)))
                y = h * (0.45 + 0.25 * (0.5 + 0.5 * math.sin(t * 0.37 + k)))
                a = 4 + 3 * abs(math.sin(t * 12 + k))
                p.setBrush(QColor(coul))
                p.drawEllipse(QPointF(x - a * 0.6, y), a * 0.7, a)
                p.drawEllipse(QPointF(x + a * 0.6, y), a * 0.7, a)
                p.setBrush(QColor("#3b2418"))
                p.drawEllipse(QPointF(x, y), 1.2, 3)
            fp.setPixelSize(14)
            p.setFont(fp)
            bx = w * (0.5 + 0.35 * math.sin(t * 0.6))
            by = h * (0.5 + 0.08 * math.sin(t * 2.3))
            p.drawText(QRectF(bx - 12, by - 12, 24, 24), Qt.AlignmentFlag.AlignCenter, "🐝")
        # les effets : eau, terre, récolte qui s'envole
        rects = self._rects()
        maintenant = time.monotonic()
        for sorte, i, d0, texte in self.effets:
            u = (maintenant - d0) / 1.4
            r = rects[i]
            if sorte == "eau":
                p.setBrush(QColor(120, 190, 255, int(220 * (1 - u))))
                for n in range(14):
                    x = r.left() + r.width() * ((n * 0.37) % 1)
                    y = r.top() - 10 + ((u * 1.6 + n * 0.13) % 1) * r.height()
                    p.drawEllipse(QPointF(x, y), 2, 3.4)
            elif sorte == "terre":
                p.setBrush(QColor(110, 70, 40, int(230 * (1 - u))))
                for n in range(10):
                    a = n * math.pi * 2 / 10
                    p.drawEllipse(QPointF(r.center().x() + math.cos(a) * u * 40,
                                          r.center().y() + math.sin(a) * u * 18 - math.sin(u * math.pi) * 14), 2.6, 2.6)
            elif sorte == "panier":
                x = r.center().x() + (24 - r.center().x()) * _lisse_d(u)
                y = r.center().y() + (18 - r.center().y()) * _lisse_d(u) - math.sin(u * math.pi) * 40
                fp.setPixelSize(int(26 - 8 * u))
                fp.setBold(True)
                p.setFont(fp)
                p.setOpacity(max(0.0, 1 - u * 0.7))
                p.setPen(QColor("#ffffff"))
                p.drawText(QRectF(x - 60, y - 16, 120, 32), Qt.AlignmentFlag.AlignCenter, texte)
                p.setOpacity(1)
                p.setPen(Qt.PenStyle.NoPen)
                fp.setBold(False)
            elif sorte == "bravo":
                fp.setPixelSize(15)
                fp.setBold(True)
                p.setFont(fp)
                p.setPen(QColor(255, 255, 255, int(255 * (1 - u))))
                p.drawText(QRectF(r.left(), r.top() - 10 - u * 26, r.width(), 22), Qt.AlignmentFlag.AlignCenter, texte)
                p.setPen(Qt.PenStyle.NoPen)
                fp.setBold(False)
        # 🌧️ l'averse
        reste = self.pluie - time.monotonic()
        if reste > 0:
            al = min(1.0, reste / 2.0, (9 - reste) / 1.5)
            p.fillRect(QRectF(0, 0, w, h), QColor(60, 80, 110, int(60 * al)))
            p.setPen(QPen(QColor(190, 220, 255, int(170 * al)), 1.4))
            for k in range(140):
                x = (k * 97.3 + t * 40) % w
                y = (k * 53.1 + t * 520) % h
                p.drawLine(QPointF(x, y), QPointF(x - 3, y + 11))
            p.setPen(Qt.PenStyle.NoPen)
        # Viki
        vxp = self.vx * w
        sol = h * 0.99
        pose_k = {"💧": "arrose", "🧺": "panier", "🧤": "jardine", "🌱": "jardine"}.get(self.outil, "debout")
        pose = self.poses.get(pose_k) or self.poses.get("debout")
        if pose:                                          # dessinée sans arme, avec le bon outil
            ph = h * 0.42
            pm = pose[0].scaledToHeight(int(ph), Qt.TransformationMode.SmoothTransformation)
            marche = self.cible and not self.outil
            saut = abs(math.sin(t * 9)) * 3 if marche else 0
            gauche = False
            if marche and self.cible[0] is not None:
                but = (self._rects()[self.cible[0]].center().x() - self._rects()[self.cible[0]].width() * 0.62)
                gauche = but < vxp
            cx = 0.3                                      # le milieu du personnage dans son image
            if gauche:
                from PyQt6.QtGui import QTransform
                pm = pm.transformed(QTransform().scale(-1, 1))
                cx = 0.7
            p.setBrush(QColor(0, 0, 0, 45))
            p.drawEllipse(QPointF(vxp, sol - 3), ph * 0.12, 5)
            x0, y0 = vxp - pm.width() * cx, sol - ph - saut
            p.drawPixmap(int(x0), int(y0), pm)
            if pose_k == "arrose" and "bec" in pose[1]:   # l'eau qui coule du bec de l'arrosoir
                bx, by = pose[1]["bec"]
                ox, oy = x0 + bx * pm.width(), y0 + by * pm.height()
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(120, 190, 255, 210))
                for k in range(7):
                    dy = ((t * 140 + k * 13) % 60)
                    p.drawEllipse(QPointF(ox + k * 2 - 6, oy + dy), 2.2, 3.4)
            elif self.outil and pose_k == "debout":       # 🎵 quand elle flâne
                fp.setPixelSize(int(h * 0.06))
                p.setFont(fp)
                p.setPen(QColor("#000000"))
                p.drawText(QRectF(vxp + ph * 0.1, sol - ph * 1.05 + math.sin(t * 4) * 4, 50, 50),
                           Qt.AlignmentFlag.AlignCenter, self.outil)
        elif self.avatar is not None and not self.avatar.isNull():
            ph = h * 0.4
            pm = self.avatar.scaledToHeight(int(ph), Qt.TransformationMode.SmoothTransformation)
            marche = self.cible and not self.outil
            saut = abs(math.sin(t * 9)) * 3 if marche else 0
            if marche and self.cible[0] is not None:
                but = (self._rects()[self.cible[0]].center().x() - self._rects()[self.cible[0]].width() * 0.62)
                if but < vxp:
                    from PyQt6.QtGui import QTransform
                    pm = pm.transformed(QTransform().scale(-1, 1))
            p.setBrush(QColor(0, 0, 0, 45))
            p.drawEllipse(QPointF(vxp, sol - 3), pm.width() * 0.3, 5)
            p.drawPixmap(int(vxp - pm.width() / 2), int(sol - ph - saut), pm)
            if self.outil:
                fp.setPixelSize(int(h * 0.08))
                p.setFont(fp)
                p.setPen(QColor("#000000"))
                ox = vxp + pm.width() * 0.45
                oy = sol - ph * 0.62 + math.sin(t * 8) * 4
                p.drawText(QRectF(ox - 30, oy - 30, 60, 60), Qt.AlignmentFlag.AlignCenter, self.outil)
                if self.outil == "💧":
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(120, 190, 255, 200))
                    for k in range(5):
                        dy = ((t * 120 + k * 14) % 50)
                        p.drawEllipse(QPointF(ox + 20 + k * 3, oy + 10 + dy), 2.2, 3.2)
        # 🍂 la saison : neige, feuilles mortes, pétales… ou des lucioles les nuits d'été
        sa = saison()
        p.setPen(Qt.PenStyle.NoPen)
        for k in range(28 if sa != "ete" else (14 if nuit else 0)):
            u = (t * (0.05 + (k % 5) * 0.012) + k * 0.137) % 1.0
            x = (k * 83.7 + math.sin(t * 0.8 + k) * 30) % w
            y = u * h
            if sa == "hiver":
                p.setBrush(QColor(255, 255, 255, 220))
                p.drawEllipse(QPointF(x, y), 2.2 + (k % 3), 2.2 + (k % 3))
            elif sa == "automne":
                p.save()
                p.translate(x, y)
                p.rotate((t * 90 + k * 40) % 360)
                p.setBrush(QColor(("#e07a2a", "#c9412a", "#e8b23a")[k % 3]))
                p.drawEllipse(QPointF(0, 0), 5, 2.6)
                p.restore()
            elif sa == "printemps":
                p.setBrush(QColor(255, 190, 215, 200))
                p.drawEllipse(QPointF(x, y), 3.2, 2.0)
            else:                                         # lucioles
                a = int(140 + 110 * math.sin(t * 3 + k))
                p.setBrush(QColor(255, 240, 120, max(0, a)))
                p.drawEllipse(QPointF(x, horizon + (k * 37.1 % (h - horizon)) + math.sin(t + k) * 8), 2.4, 2.4)
        # la bulle : ce que fera ton clic
        if 0 <= self.survol < len(rects):
            txt = self._action(self.survol)
            r = rects[self.survol]
            fp.setPixelSize(12)
            fp.setBold(True)
            p.setFont(fp)
            lw = p.fontMetrics().horizontalAdvance(txt) + 22
            bulle = QRectF(min(max(4, r.center().x() - lw / 2), w - lw - 4), r.top() - 30, lw, 24)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 50))
            p.drawRoundedRect(bulle.translated(1, 3), 12, 12)
            p.setBrush(QColor("#fffaf2"))
            p.drawRoundedRect(bulle, 12, 12)
            pointe = QPainterPath(QPointF(r.center().x() - 6, bulle.bottom()))
            pointe.lineTo(QPointF(r.center().x() + 6, bulle.bottom()))
            pointe.lineTo(QPointF(r.center().x(), bulle.bottom() + 7))
            pointe.closeSubpath()
            p.drawPath(pointe)
            p.setPen(QColor("#3b2a22"))
            p.drawText(bulle, Qt.AlignmentFlag.AlignCenter, txt)

    def mouseMoveEvent(self, e):
        i = self._ici(e.position())
        if i != self.survol:
            self.survol = i
            self.setCursor(Qt.CursorShape.PointingHandCursor if i >= 0 else Qt.CursorShape.ArrowCursor)

    def leaveEvent(self, _e):
        self.survol = -1

    def mousePressEvent(self, e):
        i = self._ici(e.position())
        if i < 0:
            return
        d = self.det.d["jardin"]
        pl = d[i]
        if self._intrus(pl):                                  # on chasse l'intrus d'abord
            pl.pop("herbe", None)
            pl.pop("escargot", None)
            self.det._son("bon", 0.4)
            self.effet("terre", i)
            self.effet("bravo", i, "+1 🐚")
            if self.cible and self.cible[0] == i:
                self.cible = None
            self.det._gagner(1)
            self.det._save()
            return
        self.aide(i)
        if not pl:
            self.effet("terre", i)
        elif self.det._pousse(pl) >= 1:
            g = next((x for x in GRAINES if x[0] == pl["graine"]), GRAINES[0])
            self.effet("panier", i, f"{g[2]} +{g[5]} 🐚")
        elif not (pl.get("arrose") and time.time() - pl["arrose"] < 4 * 3600):
            self.effet("eau", i)
        self.det._parcelle(i)


CSS = """
QWidget#detente { background: #fbf7ef; color: #3b2a22; }
QWidget#detente QLabel { color: #3b2a22; }
QTabBar::tab { padding: 8px 16px; margin: 4px 2px; border-radius: 12px; background: #efe5d3; color: #5a4636;
               font-weight: 600; }
QTabBar::tab:selected { background: #6aa87a; color: white; }
QTabWidget::pane { border: none; }
QPushButton { background: white; border: 1px solid #e3d6bf; border-radius: 10px; padding: 8px 12px; color: #3b2a22; }
QPushButton:hover { background: #f4eddf; }
QPushButton#main { background: #6aa87a; color: white; border: none; font-weight: 700; }
QPushButton#main:hover { background: #5a9669; }
QPushButton:disabled { color: #b8aa96; }
QToolButton#parcelle { background: #c79a6b; border: 2px solid #a87e52; border-radius: 14px; color: #3b2a22; }
QToolButton#parcelle:hover { border-color: #6aa87a; }
QFrame#carte { background: white; border: 1px solid #ece2cf; border-radius: 14px; }
QListWidget { background: white; border: 1px solid #ece2cf; border-radius: 10px; }
"""


class Detente(QWidget):
    def __init__(self, comp, C):
        super().__init__(None, Qt.WindowType.Window)
        self.comp, self.C = comp, C
        self.setObjectName("detente")
        self.setStyleSheet(CSS)
        self.setWindowTitle(tr("🌿 Coin détente") + " — " + comp.char.get("name", "Viki"))
        self.resize(640, 640)
        self.d = comp.cfg.setdefault("detente", {})
        self.d.setdefault("coquillages", 10)
        self.d.setdefault("graines", {"salade": 2, "carotte": 1})
        self.d.setdefault("collection", {})
        self.d.setdefault("jardin", [None] * PARCELLES)
        self.d.setdefault("dessins", [])
        self._jour()
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        haut = QHBoxLayout()
        self.l_coq = QLabel()
        f = self.l_coq.font()
        f.setPointSize(f.pointSize() + 2)
        f.setBold(True)
        self.l_coq.setFont(f)
        haut.addWidget(self.l_coq)
        haut.addStretch(1)
        self.l_jour = QLabel()
        self.l_jour.setStyleSheet("color:#7a6a58;")
        haut.addWidget(self.l_jour)
        root.addLayout(haut)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)
        self.tabs.addTab(self._onglet_peche(), tr("🎣 À la pêche"))
        self.tabs.addTab(self._onglet_jardin(), tr("🌱 Jardin"))
        self.tabs.addTab(self._onglet_dessin(), tr("✏️ Dessin du jour"))
        if PP:                                             # 🐠 tes prises nagent ici (dernier onglet : les numéros restent)
            self.aquarium = PP.Aquarium(self, POISSONS)
            self.tabs.addTab(self.aquarium, tr("🐠 Aquarium"))
        self.tabs.currentChanged.connect(lambda _i: self._ambiance())
        if PP:
            self.choisir_coin(self.d.get("coin", "lac") if self.d.get("coin") in PP.COINS else "lac")
            self.l_peche.setText(tr("Clique sur l'eau pour lancer ta ligne : plus c'est loin, plus les poissons sont rares !"))
        self.minuteur = QTimer(self)
        self.minuteur.setInterval(30000)
        self.minuteur.timeout.connect(self._maj_jardin)
        self.minuteur.start()
        self._maj_haut()

    # ---------- commun
    def _save(self):
        try:
            self.C.save_config(self.comp.cfg)
        except Exception:
            pass

    def dire(self, t):
        """Elle parle… mais ne répète pas mot pour mot ce qu'elle a dit il y a moins de 10 minutes."""
        now = time.monotonic()
        dits = self.__dict__.setdefault("_dits", {})
        if now - dits.get(t, -1e9) < 600:
            return
        dits[t] = now
        try:
            self.comp.say(t)
        except Exception:
            pass

    def _jour(self):
        """Les petits objectifs du jour (sans obligation) et la série de jours."""
        j = self.d.get("jour") or {}
        if j.get("date") != _aujourdhui():
            hier = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
            serie = (j.get("serie", 0) + 1) if j.get("date") == hier else 1
            self.d["jour"] = {"date": _aujourdhui(), "poissons": 0, "recoltes": 0, "dessin": False, "bonus": False,
                              "serie": serie}

    def _maj_haut(self):
        self._jour()
        j = self.d["jour"]
        self.l_coq.setText(f"🐚 {self.d['coquillages']}")
        ok = lambda b: "✅" if b else "⬜"
        self.l_jour.setText(tr("Aujourd'hui :") + f"  {ok(j['poissons'] >= 3)} 🎣 {min(3, j['poissons'])}/3   "
                            f"{ok(j['recoltes'] >= 1)} 🌱   {ok(j['dessin'])} ✏️   ·   🔥 {j.get('serie', 1)} " +
                            tr("jour(s)"))
        if j["poissons"] >= 3 and j["recoltes"] >= 1 and j["dessin"] and not j["bonus"]:
            j["bonus"] = True
            self.d["coquillages"] += 15
            self.dire("Bravo, tout est fait pour aujourd'hui ! Voilà 15 coquillages en cadeau. 🐚")
            self.l_coq.setText(f"🐚 {self.d['coquillages']}")
        self._save()

    def _gagner(self, n):
        self.d["coquillages"] = int(self.d.get("coquillages", 0)) + int(n)
        self._maj_haut()

    # ---------- pêche
    def _onglet_peche(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 4, 4, 4)
        if PP:                                             # 🗺️ le choix du coin de pêche
            ligne = QHBoxLayout()
            ligne.setSpacing(6)
            self.b_coins = {}
            for k in PP.ORDRE_COINS:
                nom, desc, _p, _m = PP.COINS[k]
                b = QPushButton({"lac": "🏞️ ", "mer": "🌊 ", "glace": "❄️ ", "nuit": "🏮 ", "feu": "🔥 "}[k] + tr(nom))
                b.setToolTip(tr(desc))
                b.setCheckable(True)
                b.clicked.connect(lambda _c=False, k=k: self.choisir_coin(k))
                ligne.addWidget(b, 1)
                self.b_coins[k] = b
            self.b_amb = QPushButton()
            self.b_amb.setCheckable(True)
            self.b_amb.setChecked(self.comp.cfg.get("peche_son", True))
            self.b_amb.setToolTip(tr("Coupe ou remet tous les sons de la détente (bruits du coin, plouf, moulinet…)"))
            self._texte_son()
            self.b_amb.clicked.connect(self._basculer_ambiance)
            ligne.addWidget(self.b_amb)
            self.b_mus2 = QPushButton()                   # 🎵 musique au coin du feu et la nuit
            self.b_mus2.setCheckable(True)
            self.b_mus2.setChecked(bool(self.comp.cfg.get("musique_detente", self.comp.cfg.get("jardin_musique", True))))
            self.b_mus2.setToolTip(tr("Une musique douce au coin du feu et pour la pêche de nuit"))
            self.b_mus2.toggled.connect(self._basculer_musique)
            ligne.addWidget(self.b_mus2)
            v.addLayout(ligne)
            self.ambiance = PP.Ambiance(self.comp)
        self.musique_jardin = MusiqueJardin(self.comp)
        self.lac = Lac(self, self._image_viki())
        self._maj_poses()
        v.addWidget(self.lac, 1)
        self.l_peche = QLabel(tr("Clique sur l'eau pour lancer ta ligne : plus c'est loin, plus les poissons sont rares !"))
        self.l_peche.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.l_peche.setWordWrap(True)
        v.addWidget(self.l_peche)
        self.b_peche = QPushButton(tr("🎣 Lancer la ligne"))
        self.b_peche.setObjectName("main")
        self.b_peche.setMinimumHeight(44)
        self.b_peche.pressed.connect(lambda: self.lac.appui(True))
        self.b_peche.released.connect(lambda: self.lac.appui(False))
        v.addWidget(self.b_peche)
        h = QHBoxLayout()
        self.l_coll = QLabel()
        h.addWidget(self.l_coll, 1)
        b = QPushButton(tr("📖 Ma collection"))
        b.clicked.connect(self._collection)
        h.addWidget(b)
        v.addLayout(h)
        self._maj_coll()
        self.viki_peche = QTimer(self)                     # 🎣 elle pêche aussi, à côté de toi
        self.viki_peche.setSingleShot(True)
        self.viki_peche.timeout.connect(self._viki_mord)
        self.viki_peche.start(random.randint(5000, 9000))
        self.viki_n = 0
        return w

    def choisir_coin(self, k):
        self.d["coin"] = k
        self._save()
        self.lac.changer_coin(k)
        for k2, b in getattr(self, "b_coins", {}).items():
            b.setChecked(k2 == k)
        nom, desc, _p, _m = PP.COINS[k]
        self.l_peche.setText(f"<b>{tr(nom)}</b> — {tr(desc)}")
        self._bouton("🎣 Lancer la ligne")
        self._maj_coll()
        self._ambiance()

    def _ambiance(self):
        amb = getattr(self, "ambiance", None)
        if amb is None:
            return
        aqua = getattr(self, "aquarium", None)
        sur_aqua = aqua is not None and self.tabs.currentWidget() is aqua
        if self.isVisible() and self.tabs.currentIndex() == 0 and self.comp.cfg.get("peche_son", True):
            if amb.coin != self.lac.coin or amb.proc is None:
                amb.jouer(self.lac.coin)
        elif self.isVisible() and sur_aqua and self.comp.cfg.get("peche_son", True):   # 🐠 bulles et filtre
            if amb.coin != "aquarium" or amb.proc is None:
                amb.jouer("aquarium")
        else:
            amb.arreter()
            amb.coin = None
        self._musique()

    def _musique(self):
        """🎵 Au jardin : la petite musique chill (si le son et la musique sont allumés)."""
        mj = getattr(self, "musique_jardin", None)
        if mj is None:
            return
        coin = getattr(getattr(self, "lac", None), "coin", "")
        if self.isVisible() and mj.actif() and self.tabs.currentIndex() == 1:
            mj.jouer("jardin")
        elif self.isVisible() and mj.actif() and self.tabs.currentIndex() == 0 and coin in ("feu", "nuit"):
            mj.jouer(coin)                                # 🔥 piano au coin du feu, 🌙 nappes de nuit
        else:
            mj.arreter()

    def _texte_musique(self):
        for b in (getattr(self, "b_mus", None), getattr(self, "b_mus2", None)):
            if b is not None:
                b.setText("🎵 " + tr("Musique") if b.isChecked() else "🔇 " + tr("Sans musique"))

    def _basculer_musique(self, on):
        self.comp.cfg["musique_detente"] = bool(on)
        for b in (getattr(self, "b_mus", None), getattr(self, "b_mus2", None)):
            if b is not None and b.isChecked() != bool(on):
                b.blockSignals(True)
                b.setChecked(bool(on))
                b.blockSignals(False)
        self._texte_musique()
        self._save()
        self._musique()

    def _texte_son(self):
        self.b_amb.setText("🔊 " + tr("Son") if self.b_amb.isChecked() else "🔇 " + tr("Muet"))

    def _basculer_ambiance(self):
        self.comp.cfg["peche_son"] = self.b_amb.isChecked()
        self.comp.cfg["peche_ambiance"] = True
        self._texte_son()
        self._save()
        self._ambiance()

    def _maj_poses(self):
        """Le personnage sans arme : la canne à la main, ou au coin du feu (guimauve, tasse, dodo)."""
        poses = {}
        tenue = getattr(self.comp, "outfit", "") or ""
        for k in ("peche", "peche_assis", "feu_assis", "boit_assis", "dort_assis",
                  "debout", "arrose", "panier", "jardine"):
            try:
                r = _avatar_dessine(self.comp, k, tenue if isinstance(tenue, str) else "")
            except Exception:
                r = None
            if r:
                poses[k] = r
        self.lac.poses = poses
        if hasattr(self, "scene_jardin"):                 # 🌱 au jardin aussi : sans arme, avec ses outils
            self.scene_jardin.poses = poses
            self.scene_jardin.avatar = self._image_viki()
        self.lac.avatar = self._image_viki()

    def showEvent(self, e):
        super().showEvent(e)
        try:
            self._maj_poses()
        except Exception:
            pass
        QTimer.singleShot(300, self._ambiance)

    def hideEvent(self, e):
        if getattr(self, "musique_jardin", None):
            self.musique_jardin.arreter()
        if getattr(self, "ambiance", None):
            self.ambiance.arreter()
            self.ambiance.coin = None
        super().hideEvent(e)

    def closeEvent(self, e):
        if getattr(self, "musique_jardin", None):
            self.musique_jardin.arreter()
        if getattr(self, "ambiance", None):
            self.ambiance.arreter()
        super().closeEvent(e)

    def _image_viki(self):
        from PyQt6.QtGui import QPixmap
        try:
            from pathlib import Path
            pm = QPixmap(str(Path(self.comp.char_dir) / self.comp.char.get("image", "character.png")))
            return pm if not pm.isNull() else None
        except Exception:
            return None

    def _son(self, nom, volume=0.6):
        if not self.comp.cfg.get("peche_son", True):      # 🔇 la détente en silence
            return
        f = getattr(self.comp, "son", None)
        if f:
            f(nom, volume)

    def _live(self, evt):
        f = getattr(self.comp, "game_live", None)
        if f:
            try:
                f(evt, None)
            except Exception:
                pass

    def _viki_mord(self):
        if not self.isVisible() or self.tabs.currentIndex() != 0 or self.lac.coin == "feu":
            return self.viki_peche.start(4000)
        self.lac.v_etat, self.lac.v_t0 = "mord", time.monotonic()
        QTimer.singleShot(random.randint(700, 1300), self._viki_ferre)

    def _viki_ferre(self):
        if random.random() < 0.72:
            (cle, nom, emoji, rare, _m, _t), taille = tirer_poisson_loin(0.3, self.lac.coin)
            self.lac.v_etat, self.lac.v_prise, self.lac.v_t0 = "prise", emoji, time.monotonic()
            self.viki_n += 1
            self._son("poisson", 0.3)
            self._maj_coll()
            self._live("peche_elle_rare" if rare == 3 else "peche_elle")
        else:
            self.lac.v_etat = "attente"
            self._live("peche_ratee_elle")
        QTimer.singleShot(1800, lambda: setattr(self.lac, "v_etat", "attente") if self.lac.v_etat == "prise" else None)
        self.viki_peche.start(random.randint(7000, 15000))

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.tabs.currentIndex() == 0:
            if not e.isAutoRepeat():
                self.lac.appui(True)
            return
        super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.tabs.currentIndex() == 0:
            if not e.isAutoRepeat():
                self.lac.appui(False)
            return
        super().keyReleaseEvent(e)

    def _peche_clic(self):
        """(ancien nom) Un appui bref : lancer ou ferrer."""
        self.lac.appui(True)
        self.lac.appui(False) if self.lac.etat != "combat" else None

    def _bouton(self, texte, orange=False):
        self.b_peche.setText(tr(texte))
        self.b_peche.setStyleSheet("background:#e8833a; color:white; border:none; font-weight:800; font-size:13pt;"
                                   if orange else "")

    def _trop_tot(self):
        self.l_peche.setText(tr("Pas encore… attends que le bouchon plonge !"))

    def _jete(self, loin):
        etoiles = "★" * (1 + int(loin * 2.2))
        self.l_peche.setText(tr("Patience… Un poisson s'approche ? Ferre dès que le bouchon plonge !") + f"   {etoiles}")
        self._bouton("⚡ Ferrer !")

    def _ca_mord(self):
        self._son("touche", 0.8)
        self.l_peche.setText("<b style='font-size:15pt; color:#e8833a'>" + tr("Ça mord ! Vite !") + "</b>")
        self._bouton("⚡ FERRE MAINTENANT !", True)

    def _ferre(self):
        self._son("plouf", 0.4)
        self.l_peche.setText(tr("Il est ferré ! Maintiens le bouton (ou Espace) pour le ramener… "
                                "et relâche quand le fil devient rouge !"))
        self._bouton("🎣 Maintiens pour remonter", True)

    def _rate(self, pourquoi="tard"):
        self.l_peche.setText(tr({"tard": "Il s'est échappé… Pas grave, il y en a plein d'autres !",
                                 "casse": "Oups, le fil a cassé : il tirait trop fort ! Relâche un peu la prochaine fois.",
                                 "mou": "Le fil était trop mou, il s'est sauvé… Garde-le bien tendu !"}[pourquoi]))
        self._bouton("🎣 Lancer la ligne")
        self._son("faux", 0.3)

    def _prise(self, poisson=None, taille=None):
        self._bouton("🎣 Relancer")
        self._son("poisson", 0.7)
        if poisson is None:
            poisson, taille = tirer_poisson()
        (cle, nom, emoji, rare, _m, _t) = poisson
        col = self.d["collection"]
        e = col.setdefault(cle, {"n": 0, "max": 0})
        nouveau = e["n"] == 0
        if nouveau:
            e["premier"] = datetime.date.today().strftime("%d/%m/%Y")
        e["coin"] = self.lac.coin
        record = not nouveau and taille > e["max"]
        e["n"] += 1
        e["max"] = max(e["max"], taille)
        self.d["jour"]["poissons"] += 1
        if hasattr(self.comp, "stat"):
            self.comp.stat("poissons")
        self.lac.prise = emoji
        gain = VALEUR[rare] + (2 if record else 0)
        self.lac.carte = (emoji, nom, taille, rare, nouveau, record, time.monotonic() + 0.9, cle, gain)
        if getattr(self, "aquarium", None):
            self.aquarium.remplir()
        txt = f"{emoji} {tr(nom)} — {str(taille).replace('.', ',')} cm   ·   +{gain} 🐚"
        if cle == "bouteille":
            txt += "\n💌 « " + tr(random.choice(MESSAGES)) + " »"
        self.l_peche.setText(txt)
        self._gagner(gain)
        self._maj_coll()
        if (rare >= 2 and nouveau) or rare == 3 or record:        # 📸 une belle prise pour l'album
            f = getattr(self.comp, "souvenir", None)
            if f:
                QTimer.singleShot(1500, lambda: f(f"{tr(nom)} de {str(taille).replace('.', ',')} cm à la pêche"
                                                  + (" (record !)" if record else ""), self.lac, emoji))
        if rare == 3:
            self.dire("Waouh, une prise légendaire ! Je n'en reviens pas !")
        elif nouveau and random.random() < 0.5:
            self.dire("Oh, je n'avais jamais vu celui-là !")
        else:
            self._live("peche_toi")

    def _maj_coll(self):
        n = sum(1 for p in POISSONS if self.d["collection"].get(p[0], {}).get("n"))
        ici = ""
        if PP and hasattr(self, "lac"):
            cles = PP.COINS[self.lac.coin][2]
            ici = f"   ·   {tr('ici')} {sum(1 for c in cles if self.d['collection'].get(c, {}).get('n'))} / {len(cles)}"
        self.l_coll.setText(tr("Collection :") + f" {n} / {len(POISSONS)}" + ici
                            + (f"   ·   {self.comp.char.get('name', 'Viki')} : {getattr(self, 'viki_n', 0)} 🐟"
                               if getattr(self, "viki_n", 0) else ""))

    def _collection(self):
        w = QWidget(self, Qt.WindowType.Window)
        w.setObjectName("detente")
        w.setStyleSheet(CSS)
        w.setWindowTitle(tr("📖 Ma collection"))
        w.resize(420, 520)
        v = QVBoxLayout(w)
        lst = QListWidget()
        for cle, nom, emoji, rare, moment, _t in POISSONS:
            e = self.d["collection"].get(cle)
            etoiles = "★" * rare
            if e and e.get("n"):
                txt = f"{emoji}  {tr(nom)}  {etoiles}   ×{e['n']}   ·   " + tr("record") + \
                      f" {str(e['max']).replace('.', ',')} cm"
            else:
                txt = "❔  ???  " + etoiles + ("   🌙" if moment == "nuit" else "   ☀️" if moment == "jour" else "")
            if PP:
                txt += "   ·   " + ", ".join(tr(PP.COINS[c][0]) for c in PP.coin_du_poisson(cle))
            lst.addItem(QListWidgetItem(txt))
        v.addWidget(lst)
        astuce = QLabel(tr("☀️ = de jour, 🌙 = la nuit (après 20 h). Les ★★★ sont très rares !"))
        astuce.setWordWrap(True)
        v.addWidget(astuce)
        w.show()

    # ---------- jardin
    def _onglet_jardin(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 4, 4, 4)
        info = QLabel(tr("Elle jardine avec toi : clique sur une parcelle pour planter, arroser ou récolter. Ça pousse "
                         "en vrai, même quand je suis fermée ! Arrosé, ça pousse deux fois plus vite."))
        info.setWordWrap(True)
        info.setStyleSheet("color:#7a6a58;")
        v.addWidget(info)
        self.scene_jardin = JardinScene(self, self._image_viki())
        if hasattr(self, "lac"):
            self.scene_jardin.poses = dict(getattr(self.lac, "poses", {}))
        v.addWidget(self.scene_jardin, 1)
        rang = QHBoxLayout()
        b = QPushButton("💧 " + tr("Tout arroser"))
        b.setToolTip(tr("Arrose d'un coup toutes les plantes qui ont soif"))
        b.clicked.connect(self._tout_arroser)
        rang.addWidget(b)
        b = QPushButton("🧺 " + tr("Tout récolter"))
        b.setToolTip(tr("Récolte tout ce qui est mûr"))
        b.clicked.connect(self._tout_recolter)
        rang.addWidget(b)
        self.b_mus = QPushButton()
        self.b_mus.setCheckable(True)
        self.b_mus.setChecked(bool(self.comp.cfg.get("musique_detente", self.comp.cfg.get("jardin_musique", True))))
        self.b_mus.setToolTip(tr("Les petites musiques de la détente (jardin, feu de camp, pêche de nuit)"))
        self.b_mus.toggled.connect(self._basculer_musique)
        self._texte_musique()
        rang.addWidget(self.b_mus)
        self.l_recoltes = QLabel("")
        self.l_recoltes.setStyleSheet("color:#7a6a58;")
        rang.addWidget(self.l_recoltes, 1)
        v.addLayout(rang)
        self.parcelles = []
        v.addWidget(QLabel(tr("Mes graines (clique pour en acheter) :")))
        self.g_graines = QGridLayout()
        self.b_graines = {}
        sa = saison()
        dispo = [g for g in GRAINES if GRAINE_SAISON.get(g[0], sa) == sa or int(self.d["graines"].get(g[0], 0)) > 0]
        for i, (cle, nom, emoji, mins, prix, _gain) in enumerate(dispo):
            b = QPushButton()
            b.setToolTip(tr(nom) + f" · {mins // 60} h · " + tr("prix") + f" {prix} 🐚"
                         + (" · " + tr("graine de saison") if cle in GRAINE_SAISON else ""))
            b.clicked.connect(lambda _=False, k=cle: self._acheter(k))
            self.g_graines.addWidget(b, i // 3, i % 3)
            self.b_graines[cle] = b
        v.addLayout(self.g_graines)
        self.graine_choisie = "salade"
        self._maj_jardin()
        return w

    def _pousse(self, pl):
        """-> fraction 0..1 de la pousse d'une parcelle (arrosée : deux fois plus vite pendant 4 h)."""
        g = next((x for x in GRAINES if x[0] == pl["graine"]), GRAINES[0])
        now = time.time()
        ecoule = now - pl["t"]
        a = pl.get("arrose") or 0
        bonus = max(0.0, min(now, a + 4 * 3600) - max(pl["t"], a)) if a else 0.0
        return min(1.0, (ecoule + bonus) / (g[3] * 60.0))

    def _maj_jardin(self):
        if not hasattr(self, "parcelles"):
            return
        j = self.d["jardin"]
        while len(j) < PARCELLES:
            j.append(None)
        if hasattr(self, "scene_jardin"):
            self.scene_jardin.update()
        if hasattr(self, "l_recoltes"):                  # 🧺 tout ce que vous avez récolté ensemble
            rec = self.d.get("recoltes", {})
            tot = sum(rec.values())
            self.l_recoltes.setText((tr("Récoltes :") + f" {tot}  " + "  ".join(
                f"{g[2]}×{rec[g[0]]}" for g in GRAINES if rec.get(g[0]))) if tot else
                tr("Pas encore de récolte : plante une graine !"))
        for cle, nom, emoji, _m, prix, _g in GRAINES:
            n = int(self.d["graines"].get(cle, 0))
            b = self.b_graines.get(cle)
            if b is None:                                 # graine hors saison : pas dans la boutique
                continue
            b.setText(f"{emoji} {tr(nom)} ×{n}   (+1 : {prix} 🐚)")
            b.setStyleSheet("font-weight:700; border:2px solid #6aa87a;" if cle == self.graine_choisie else "")

    def _tout_arroser(self):
        n = 0
        for pl in self.d["jardin"][:PARCELLES]:
            if pl and self._pousse(pl) < 1 and not (pl.get("arrose") and time.time() - pl["arrose"] < 4 * 3600):
                pl["arrose"] = time.time()
                n += 1
        if not n:
            return self.dire("Tout est déjà arrosé ! 💧")
        for i, pl in enumerate(self.d["jardin"][:PARCELLES]):
            if pl and pl.get("arrose") and time.time() - pl["arrose"] < 2:
                self.scene_jardin.effet("eau", i)
        self._son("arrose", 0.5)
        self._save()
        self._maj_jardin()

    def _tout_recolter(self):
        mur = [i for i, pl in enumerate(self.d["jardin"][:PARCELLES]) if pl and self._pousse(pl) >= 1]
        if not mur:
            return self.dire("Rien n'est encore mûr : patience ! 🌱")
        for i in mur:
            g = next((x for x in GRAINES if x[0] == self.d["jardin"][i]["graine"]), GRAINES[0])
            self.scene_jardin.effet("panier", i, f"{g[2]} +{g[5]} 🐚")
            self._recolter(i)
        self._son("recolte")
        self._save()
        self._maj_jardin()
        self._maj_haut()

    def _acheter(self, cle):
        """Un clic sur une graine : je la choisis pour planter, et j'en achète une."""
        self.graine_choisie = cle
        g = next(x for x in GRAINES if x[0] == cle)
        if self.d["coquillages"] >= g[4]:
            self.d["coquillages"] -= g[4]
            self.d["graines"][cle] = int(self.d["graines"].get(cle, 0)) + 1
        else:
            self.dire("Il te manque des coquillages : va pêcher un peu ! 🎣")
        self._save()
        self._maj_haut()
        self._maj_jardin()

    def _parcelle(self, i):
        pl = self.d["jardin"][i]
        if not pl:
            cle = self.graine_choisie
            if int(self.d["graines"].get(cle, 0)) <= 0:
                cle = next((k for k, n in self.d["graines"].items() if n > 0), None)
            if not cle:
                return self.dire("Tu n'as plus de graines : achète-en avec tes coquillages !")
            self.d["graines"][cle] -= 1
            self.d["jardin"][i] = {"graine": cle, "t": time.time(), "arrose": 0}
            self._son("plante")
        elif self._pousse(pl) >= 1:
            self._son("recolte")
            self._recolter(i)
        elif not (pl.get("arrose") and time.time() - pl["arrose"] < 4 * 3600):
            pl["arrose"] = time.time()
            self._son("arrose", 0.5)
            if random.random() < 0.3:
                self.dire("Hop, un peu d'eau ! Ça va pousser plus vite. 💧")
        self._save()
        self._maj_jardin()
        self._maj_haut()

    def _recolter(self, i, par_elle=False):
        pl = self.d["jardin"][i]
        g = next((x for x in GRAINES if x[0] == pl["graine"]), GRAINES[0])
        self.d["jardin"][i] = None
        self.d["jour"]["recoltes"] += 1
        if hasattr(self.comp, "stat"):
            self.comp.stat("recoltes")
        self.d.setdefault("recoltes", {})[g[0]] = self.d.get("recoltes", {}).get(g[0], 0) + 1
        if self.d["recoltes"][g[0]] == 1 and not par_elle and hasattr(self, "scene_jardin"):   # 📸 la toute première
            f = getattr(self.comp, "souvenir", None)
            if f:
                QTimer.singleShot(700, lambda: f(f"Première récolte : {tr(g[1])} !", self.scene_jardin, g[2]))
        self._gagner(g[5])
        if not par_elle and random.random() < 0.4:
            self.dire("Miam, quelle belle récolte !")

    # ---------- dessin du jour
    def _onglet_dessin(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 4, 4, 4)
        carte = QFrame()
        carte.setObjectName("carte")
        cv = QVBoxLayout(carte)
        t = QLabel(tr("Le thème d'aujourd'hui :"))
        t.setStyleSheet("color:#7a6a58;")
        cv.addWidget(t)
        self.l_theme = QLabel("✏️ " + tr(theme_du_jour()))
        f = self.l_theme.font()
        f.setPointSize(f.pointSize() + 6)
        f.setBold(True)
        self.l_theme.setFont(f)
        self.l_theme.setWordWrap(True)
        cv.addWidget(self.l_theme)
        h = QHBoxLayout()
        b = QPushButton(tr("📒 Ouvrir le carnet de dessin"))
        b.clicked.connect(self._ouvrir_carnet)
        h.addWidget(b)
        b = QPushButton(tr("✅ J'ai fini, je le montre !"))
        b.setObjectName("main")
        b.clicked.connect(self._montrer_dessin)
        h.addWidget(b)
        cv.addLayout(h)
        v.addWidget(carte)
        v.addWidget(QLabel(tr("Ma galerie des dessins du jour :")))
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        box = QWidget()
        box.setObjectName("detente")
        self.galerie = QGridLayout(box)
        self.galerie.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        sc.setWidget(box)
        v.addWidget(sc, 1)
        self._maj_galerie()
        return w

    def _ouvrir_carnet(self):
        try:
            self.comp.open_dessin()
            self.dire("Le thème d'aujourd'hui : " + theme_du_jour() + ". Amuse-toi bien !")
        except Exception:
            pass

    def _montrer_dessin(self):
        carnet = getattr(self.comp, "dessin_win", None)
        if carnet is None:
            return self.dire("Ouvre d'abord le carnet de dessin et dessine le thème du jour !")
        fin = carnet.toile.image_finale()
        r = carnet._boite(fin)
        if r is None:
            return self.dire("Il n'y a rien de dessiné pour l'instant.")
        try:
            import dessin
            d = dessin.dossier_dessins() / "Dessins du jour"
        except Exception:
            d = Path.home() / "Images" / "Viki" / "Dessins du jour"
        d.mkdir(parents=True, exist_ok=True)
        chemin = d / f"{_aujourdhui()}.png"
        fin.copy(r.adjusted(-12, -12, 12, 12)).save(str(chemin))
        lst = self.d["dessins"]
        lst[:] = [x for x in lst if x.get("date") != _aujourdhui()]
        lst.append({"date": _aujourdhui(), "theme": theme_du_jour(), "chemin": str(chemin)})
        premiere = not self.d["jour"]["dessin"]
        self.d["jour"]["dessin"] = True
        if premiere:
            self._gagner(10)
            f = getattr(self.comp, "souvenir", None)          # 🎨 le dessin du jour va dans notre album
            if f:
                try:
                    f(tr("Dessin du jour") + f" : {tr(theme_du_jour())}", QPixmap(str(chemin)), "🎨")
                except Exception:
                    pass
        self._save()
        self._maj_galerie()
        self.dire(random.choice(["Oh, il est trop bien ! Je le range dans ta galerie. 💜",
                                 "J'adore ! Il a sa place dans la galerie.", "Bravo, ça me plaît beaucoup !"]))

    def _maj_galerie(self):
        while self.galerie.count():
            it = self.galerie.takeAt(0)
            if it.widget():
                it.widget().setParent(None)
        for i, x in enumerate(reversed(self.d.get("dessins", [])[-60:])):
            lab = QLabel()
            pm = QPixmap(x.get("chemin", ""))
            if pm.isNull():
                continue
            lab.setPixmap(pm.scaled(140, 140, Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation))
            lab.setToolTip(f"{x.get('date')} · {tr(x.get('theme', ''))}")
            lab.setFixedSize(150, 150)
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lab.setStyleSheet("background:white; border:1px solid #ece2cf; border-radius:10px;")
            self.galerie.addWidget(lab, i // 3, i % 3)

    def ouvrir(self, onglet=None):
        if isinstance(onglet, str):
            onglet = {"peche": 0, "jardin": 1, "dessin": 2, "aquarium": 3}.get(onglet)
        if onglet is not None:
            self.tabs.setCurrentIndex(onglet)
        self._maj_haut()
        self._maj_jardin()
        self.show()
        self.raise_()
        self.activateWindow()
