"""🦇⚡🧵 D'autres déjantés :
  • Moka  — vampire barista (cuillère-massue)
  • Volt  — rockeur électrique (guitare-hache)
  • Pépin — poupée de chiffon recousue (ciseaux géants)
"""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainterPath

from pd_base import NOIR, C, capsule, coutures, etoile, forme, lisse, ombre, poly, pt, rayures, stylo
from pd_dejantes import Dejante


# =========================================================== MOKA : vampire barista
class Moka(Dejante):
    nom = "Moka"
    arme_defaut = "cuillere"
    peau, peau_ombre = C("#eef0f6"), C("#c9cce0")
    iris = (C("#d8203b"), C("#d8203b"))
    tenues = {"": {"manche": C("#f4efe6"), "poignet": C("#1d1b22"), "jambe": C("#1d1b22"),
                   "rayure": (C("#1d1b22"), C("#8a2a4a")), "botte": C("#1d1b22"), "botte_h": 140, "boucle": C("#c9a24a")}}

    def derriere(self, p, A, T, e, now):
        cou, b = A["cou"], A["bassin"]
        sw = 12 * math.sin(now * 1.3)
        cape = lisse([QPointF(cou.x() - 120, cou.y() + 10), QPointF(cou.x() + 120, cou.y() + 10),
                      QPointF(b.x() + 220 + sw, b.y() + 300), QPointF(b.x() + 140, b.y() + 250),
                      QPointF(b.x() + 70, b.y() + 320), QPointF(b.x(), b.y() + 260), QPointF(b.x() - 70, b.y() + 320),
                      QPointF(b.x() - 140, b.y() + 250), QPointF(b.x() - 220 + sw, b.y() + 300)], True, 0.1)
        forme(p, cape, C("#1d1b22"))
        dedans = lisse([QPointF(cou.x() - 90, cou.y() + 30), QPointF(cou.x() + 90, cou.y() + 30),
                        QPointF(b.x() + 150, b.y() + 230), QPointF(b.x() - 150, b.y() + 230)], True, 0.1)
        forme(p, dedans, C("#8a2a4a"), 0)
        # col dressé en pointes
        for s in (-1, 1):
            c = poly([QPointF(cou.x() + s * 60, cou.y() + 10), QPointF(cou.x() + s * 150, cou.y() - 120),
                      QPointF(cou.x() + s * 120, cou.y() - 20), QPointF(cou.x() + s * 90, cou.y() + 30)])
            forme(p, c, C("#8a2a4a"))
        # les cheveux longs derrière
        P = self.pose
        p.save()
        p.translate(A["tete"])
        p.rotate(-(P["corps"] + P["tete"]))
        dos = lisse([pt(-140, -80), pt(0, -210), pt(140, -80), pt(150, 200), pt(90, 280), pt(0, 220), pt(-90, 280),
                     pt(-150, 200)], True, 0.15)
        forme(p, dos, C("#2a1d36"))
        p.restore()

    def torse(self, p, A, T):
        cou, b = A["cou"], A["bassin"]
        eg, ed = A["ep_g"], A["ep_d"]
        forme(p, capsule(QPointF(cou.x(), cou.y() - 40), QPointF(cou.x(), cou.y() + 20), 46, 50), self.peau)
        chemise = lisse([QPointF(eg.x() + 10, eg.y() - 10), QPointF(ed.x() - 10, ed.y() - 10),
                         QPointF(ed.x() - 26, ed.y() + 200), QPointF(eg.x() + 26, eg.y() + 200)], True, 0.15)
        forme(p, chemise, C("#f4efe6"))
        gilet = lisse([QPointF(eg.x() + 24, eg.y() + 30), QPointF(ed.x() - 24, ed.y() + 30),
                       QPointF(ed.x() - 30, ed.y() + 210), QPointF(b.x(), b.y() - 40), QPointF(eg.x() + 30, eg.y() + 210)],
                      True, 0.12)
        forme(p, gilet, C("#8a2a4a"))
        # tablier de barista
        tab = lisse([QPointF(b.x() - 110, b.y() - 120), QPointF(b.x() + 110, b.y() - 120), QPointF(b.x() + 130, b.y() + 180),
                     QPointF(b.x() - 130, b.y() + 180)], True, 0.08)
        forme(p, tab, C("#3a2a22"))
        poche = QPainterPath()
        poche.addRoundedRect(QRectF(b.x() - 60, b.y() - 30, 120, 70), 10, 10)
        forme(p, poche, C("#4a3a2e"), 5)
        tasse = QPainterPath()                               # une tasse brodée
        tasse.addRoundedRect(QRectF(b.x() - 22, b.y() - 20, 36, 30), 6, 6)
        forme(p, tasse, C("#f4efe6"), 4)
        stylo(p, 4)
        p.drawArc(QRectF(b.x() + 8, b.y() - 14, 18, 18), -90 * 16, 180 * 16)
        coutures(p, QPointF(b.x() - 110, b.y() + 160), QPointF(b.x() + 110, b.y() + 160), 6, 12, 3)
        # nœud lavallière
        for s in (-1, 1):
            n = poly([QPointF(cou.x(), cou.y() + 30), QPointF(cou.x() + s * 40, cou.y() + 12), QPointF(cou.x() + s * 40,
                                                                                                    cou.y() + 52)])
            forme(p, n, C("#d8203b"), 5)

    def cheveux(self, p, tx, now, T):
        frange = lisse([pt(-130, -90), pt(-70, -196), pt(70, -196), pt(130, -90), pt(126, 10), pt(96, -60), pt(60, -100),
                        pt(10, -60), pt(-6, -110), pt(-50, -64), pt(-90, -104), pt(-124, 10)], True, 0.14)
        forme(p, frange, C("#2a1d36"))
        stylo(p, 6, QColor(255, 255, 255, 150))
        p.drawArc(QRectF(-70, -186, 120, 60), 30 * 16, 70 * 16)
        # petites ailes de chauve-souris dans les cheveux
        for s in (-1, 1):
            w = poly([pt(s * 80, -170), pt(s * 150, -230), pt(s * 140, -190), pt(s * 170, -200), pt(s * 150, -160),
                      pt(s * 120, -150)])
            forme(p, w, C("#1d1b22"), 5)

    def details_visage(self, p, v, tx, e):
        if v["bouche"] in ("sourire", "grand", "parle", "chante", "malice"):
            for s in (-1, 1):                                 # deux petits crocs
                c = poly([pt(tx * 1.2 + s * 12 - 5, 98), pt(tx * 1.2 + s * 12 + 5, 98), pt(tx * 1.2 + s * 12, 114)])
                forme(p, c, QColor("white"), 3)
        stylo(p, 4, C("#b9bcd8"))
        for s in (-1, 1):
            p.drawArc(QRectF(s * 54 + tx - 30, 34, 60, 22), 200 * 16, 140 * 16)


# =========================================================== VOLT : rockeur électrique
class Volt(Dejante):
    nom = "Volt"
    arme_defaut = "guitare"
    peau, peau_ombre = C("#e8bd98"), C("#c99472")
    iris = (C("#ffd34d"), C("#ffd34d"))
    cils = False
    tenues = {"": {"manche": C("#1d1b22"), "poignet": C("#c0c0c8"), "jambe": C("#2a3a5a"), "rayure": None,
                   "botte": C("#1d1b22"), "botte_h": 120, "boucle": C("#c0c0c8")}}

    def torse(self, p, A, T):
        cou, b = A["cou"], A["bassin"]
        eg, ed = A["ep_g"], A["ep_d"]
        forme(p, capsule(QPointF(cou.x(), cou.y() - 40), QPointF(cou.x(), cou.y() + 20), 56, 60), self.peau)
        tee = lisse([QPointF(eg.x() + 10, eg.y() - 8), QPointF(ed.x() - 10, ed.y() - 8), QPointF(ed.x() - 20, ed.y() + 230),
                     QPointF(eg.x() + 20, eg.y() + 230)], True, 0.15)
        forme(p, tee, C("#ffd34d"))
        eclair = poly([QPointF(cou.x() - 10, cou.y() + 70), QPointF(cou.x() + 40, cou.y() + 70),
                       QPointF(cou.x() + 10, cou.y() + 130), QPointF(cou.x() + 50, cou.y() + 130),
                       QPointF(cou.x() - 20, cou.y() + 230), QPointF(cou.x(), cou.y() + 160),
                       QPointF(cou.x() - 40, cou.y() + 160)])
        forme(p, eclair, C("#1d1b22"), 4)
        # la veste en cuir sans manches, cloutée
        for s in (-1, 1):
            pan = lisse([QPointF(cou.x() + s * 34, cou.y() + 10), QPointF(cou.x() + s * 110, cou.y() + 16),
                         QPointF(b.x() + s * 116, b.y() + 10), QPointF(b.x() + s * 56, b.y() + 20)], True, 0.1)
            forme(p, pan, C("#1d1b22"))
            for i in range(4):
                c = QPainterPath()
                c.addEllipse(QPointF(cou.x() + s * 86, cou.y() + 40 + i * 26), 6, 6)
                forme(p, c, C("#c0c0c8"), 2)
        jean = lisse([QPointF(b.x() - 104, b.y() - 30), QPointF(b.x() + 104, b.y() - 30), QPointF(b.x() + 110, b.y() + 60),
                      QPointF(b.x() - 110, b.y() + 60)], True, 0.1)
        forme(p, jean, C("#2a3a5a"))
        stylo(p, 8, C("#c0c0c8"))                            # la chaîne de portefeuille
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(b.x() + 20, b.y() - 20, 90, 80), 180 * 16, 160 * 16)

    def jambe_tenue(self, p, A, c, T):
        self.jambe(p, A, c, T["jambe"])
        g = A["genou_" + c]
        trou = QPainterPath()                                  # jean déchiré aux genoux
        trou.addEllipse(g, 20, 12)
        forme(p, trou, self.peau, 4)

    def cheveux(self, p, tx, now, T):
        sw = 10 * math.sin(now * 8) if True else 0
        pts = [pt(-130, -40), pt(-150, -120), pt(-120, -150), pt(-170, -230 + sw), pt(-90, -190), pt(-80, -290 - sw),
               pt(-20, -210), pt(10, -330 + sw), pt(40, -210), pt(110, -300 - sw), pt(90, -190), pt(180, -220 + sw),
               pt(130, -130), pt(150, -40), pt(110, -80), pt(70, -40), pt(40, -100), pt(-10, -50), pt(-40, -100),
               pt(-80, -50), pt(-100, -100)]
        pa = poly(pts)
        forme(p, pa, C("#3a6ad8"))
        ombre(p, poly([pt(-200, -400), pt(200, -400), pt(200, -250), pt(-200, -230)]), pa, C("#8af0ff"))
        stylo(p, 5, C("#ffd34d"))                              # des étincelles dans les cheveux
        for (x, y) in ((-170, -230), (10, -330), (180, -220)):
            if math.sin(now * 9 + x) > 0.2:
                p.drawLine(pt(x - 12, y - 12), pt(x + 12, y + 12))
                p.drawLine(pt(x + 12, y - 12), pt(x - 12, y + 12))

    def details_visage(self, p, v, tx, e):
        # éclair peint sous l'œil et un piercing
        e2 = poly([pt(70 + tx, 34), pt(90 + tx, 34), pt(80 + tx, 54), pt(96 + tx, 54), pt(70 + tx, 90), pt(78 + tx, 62),
                   pt(64 + tx, 62)])
        forme(p, e2, C("#ffd34d"), 3)
        stylo(p, 4, C("#c0c0c8"))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(pt(-130, 30), 8, 8)


# =========================================================== PÉPIN : poupée de chiffon recousue
class Pepin(Dejante):
    nom = "Pépin"
    arme_defaut = "ciseaux"
    peau, peau_ombre = C("#f1dcc4"), C("#d6b796")
    iris = (C("#3fbf5f"), C("#1d1b22"))
    cils = False
    tenues = {"": {"manche": C("#7a9a5a"), "poignet": C("#e0763a"), "jambe": C("#5a4a8a"),
                   "rayure": (C("#5a4a8a"), C("#e0763a")), "botte": C("#6b4a32"), "botte_h": 90, "boucle": C("#c9a24a")}}

    def oeil(self, p, o, s, v, iris, e):
        if s > 0 and v["yeux"] not in ("ferme", "joie", "spirale"):        # un œil-bouton cousu
            b = QPainterPath()
            b.addEllipse(o, 34, 34)
            forme(p, b, C("#1d1b22"))
            p.setBrush(C("#4a4a56"))
            p.setPen(Qt.PenStyle.NoPen)
            for (dx, dy) in ((-10, -10), (10, -10), (-10, 10), (10, 10)):
                p.drawEllipse(QPointF(o.x() + dx, o.y() + dy), 5, 5)
            stylo(p, 4, C("#e0763a"))
            p.drawLine(QPointF(o.x() - 10, o.y() - 10), QPointF(o.x() + 10, o.y() + 10))
            p.drawLine(QPointF(o.x() + 10, o.y() - 10), QPointF(o.x() - 10, o.y() + 10))
            return
        Dejante.oeil(self, p, o, s, v, iris, e)

    def torse(self, p, A, T):
        cou, b = A["cou"], A["bassin"]
        eg, ed = A["ep_g"], A["ep_d"]
        forme(p, capsule(QPointF(cou.x(), cou.y() - 40), QPointF(cou.x(), cou.y() + 20), 52, 56), self.peau)
        coutures(p, QPointF(cou.x() - 26, cou.y() - 10), QPointF(cou.x() + 26, cou.y() - 10), 4, 12, 3)
        # salopette en morceaux de tissus différents
        corps = lisse([QPointF(eg.x() + 10, eg.y() - 8), QPointF(ed.x() - 10, ed.y() - 8), QPointF(ed.x() - 10, ed.y() + 230),
                       QPointF(b.x() + 120, b.y() + 70), QPointF(b.x() - 120, b.y() + 70), QPointF(eg.x() + 10, eg.y() + 230)],
                      True, 0.12)
        forme(p, corps, C("#7a9a5a"))
        p.save()
        p.setClipPath(corps)
        for (x, y, w, h, c) in ((-120, 60, 120, 140, C("#e0763a")), (10, 140, 130, 120, C("#5a4a8a")),
                                (-90, 260, 150, 140, C("#c9a24a"))):
            r = QPainterPath()
            r.addRect(QRectF(cou.x() + x, cou.y() + y, w, h))
            forme(p, r, c, 4)
            coutures(p, QPointF(cou.x() + x, cou.y() + y + 6), QPointF(cou.x() + x + w, cou.y() + y + 6), 5, 10, 3)
        p.restore()
        stylo(p)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(corps)
        for s in (-1, 1):                                     # gros boutons
            bt = QPainterPath()
            bt.addEllipse(QPointF(cou.x() + s * 50, cou.y() + 40), 14, 14)
            forme(p, bt, C("#e2384d"), 4)

    def cheveux(self, p, tx, now, T):
        sw = 6 * math.sin(now * 2)
        # des cheveux en laine, en boucles
        for i in range(11):
            a = math.radians(-180 + i * 18)
            x, y = math.cos(a) * 130, -40 + math.sin(a) * 150
            b = QPainterPath()
            b.addEllipse(pt(x, y + (sw if i % 2 else 0)), 42, 42)
            forme(p, b, C("#e0763a"))
        for i in range(3):
            m = lisse([pt(-90 + i * 60, -120), pt(-60 + i * 60, -40), pt(-80 + i * 60, -60)], True, 0.3)
            forme(p, m, C("#e0763a"), 5)
        # le bouton-chapeau cousu
        ch = QPainterPath()
        ch.addEllipse(pt(60, -180), 30, 30)
        forme(p, ch, C("#5a4a8a"))

    def details_visage(self, p, v, tx, e):
        # bouche recousue qui dépasse sur la joue, et coutures sur le visage
        coutures(p, pt(30 + tx, 104), pt(96 + tx, 84), 4, 12, 3)
        coutures(p, pt(-100, -60), pt(-70, 40), 4, 12, 3)
        r = QPainterPath()                                     # joues en feutre
        for s in (-1, 1):
            r.addEllipse(pt(s * 80 + tx, 70), 20, 14)
        forme(p, r, C("#f39aa0"), 0)


NOUVEAUX = {"moka": Moka, "volt": Volt, "pepin": Pepin}
