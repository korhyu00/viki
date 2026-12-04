"""🤪 Les personnages déjantés (dessinés en code, comme Vesper et Ash), chacun avec son arme rigolote :
  • Rivet      — mécano punk, clé à molette géante à dents
  • Sucre      — accro au sucre, marteau-sucette géant
  • Kaz        — samouraï déglingué, parapluie-katana
  • Gribouille — savant fou, pistolet-théière à rayons
"""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainterPath

from pd_base import (NOIR, C, Dessin, ang_pt, capsule, coutures, etoile, forme, lisse, ombre, poly, pt,
                             rayures, stylo)


class Dejante(Dessin):
    """Base des déjantés : l'arme est dessinée entre le corps et le bras qui la tient ; accessoires de saison."""
    arme_integree = True

    def dessin_complet(self, p, A, v, T, e, now):
        import pd_armes
        self.derriere(p, A, T, e, now)
        for c in ("g", "d"):
            self.jambe_tenue(p, A, c, T)
            self.pied(p, A, c, T)
        self.torse(p, A, T)
        self.saison_corps(p, A, e)
        double = self.arme_id in pd_armes.DOUBLES
        if double:
            self.dessiner_arme(p, A, e, now, "g")
        self.bras(p, A, "g", T["manche"], poignet=T.get("poignet"), longue=T.get("longue", True), main=T.get("gant"))
        tx = self.tete_debut(p, A)
        self.oreilles(p)
        forme(p, self.visage_forme(), self.peau)
        ombre(p, lisse([pt(-130, 60), pt(130, 60), pt(130, 200), pt(-130, 200)]), self.visage_forme(),
              QColor(self.peau_ombre.red(), self.peau_ombre.green(), self.peau_ombre.blue(), 120))
        self.visage(p, v, tx, e)
        self.details_visage(p, v, tx, e)
        self.cheveux(p, tx, now, T)
        self.saison_tete(p, e, now)
        p.restore()
        if self.arme_id:
            self.dessiner_arme(p, A, e, now, "d")
        self.bras(p, A, "d", T["manche"], poignet=T.get("poignet"), longue=T.get("longue", True), main=T.get("gant"))
        self.devant(p, A, T, e, now)

    # ---- les tenues de saison : des accessoires par-dessus sa tenue habituelle
    def saison_corps(self, p, A, e):
        if e.tenue in ("hiver", "noel"):
            cou = A["cou"]
            cols = (C("#c2304a"), C("#f2eee4")) if e.tenue == "noel" else (C("#2bb3a7"), C("#1d1b22"))
            tour = QPainterPath()
            tour.addRoundedRect(QRectF(cou.x() - 88, cou.y() - 12, 176, 54), 26, 26)
            forme(p, tour, cols[0])
            rayures(p, tour, QPointF(cou.x() - 88, cou.y()), QPointF(cou.x() + 88, cou.y()), cols[0], cols[1], 26)
            stylo(p)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(tour)
            pan = capsule(QPointF(cou.x() + 44, cou.y() + 30), QPointF(cou.x() + 64, cou.y() + 220), 50, 44)
            forme(p, pan, cols[0])
            rayures(p, pan, QPointF(cou.x() + 44, cou.y() + 30), QPointF(cou.x() + 64, cou.y() + 220), cols[0],
                    cols[1], 26)
            stylo(p)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(pan)

    def saison_tete(self, p, e, now):
        t = e.tenue
        if t == "noel":
            b = lisse([pt(-136, -150), pt(-60, -260), pt(60, -320), pt(176, -320), pt(120, -270), pt(136, -150)],
                      True, 0.1)
            forme(p, b, C("#b3203b"))
            bord = QPainterPath()
            bord.addRoundedRect(QRectF(-156, -176, 312, 46), 20, 20)
            forme(p, bord, C("#f8f5ee"))
            pompon = QPainterPath()
            pompon.addEllipse(pt(176, -320), 28, 28)
            forme(p, pompon, C("#f8f5ee"))
        elif t == "hiver":
            for s in (-1, 1):                               # cache-oreilles en fourrure
                o = QPainterPath()
                o.addEllipse(pt(s * 128, 0), 34, 40)
                forme(p, o, C("#f2eee4"))
            stylo(p, 12, C("#2bb3a7"))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(-128, -190, 256, 380), 0, 180 * 16)
        elif t == "pyjama":
            b = lisse([pt(-134, -150), pt(-40, -280), pt(90, -260), pt(210, -150), pt(180, -90), pt(134, -150)],
                      True, 0.15)
            forme(p, b, C("#9fb8e8"))
            etoile(p, pt(-20, -210), 18, C("#f5e08a"))
            pompon = QPainterPath()
            pompon.addEllipse(pt(188, -86), 22, 22)
            forme(p, pompon, C("#f5e08a"))
        elif t == "ete":
            for s in (-1, 1):
                q = QPainterPath()
                q.addRoundedRect(QRectF(s * 54 - 40, -24, 80, 52), 16, 16)
                forme(p, q, C("#1d2a33"), 6)
                stylo(p, 4, QColor(255, 255, 255, 160))
                p.drawLine(pt(s * 54 - 24, -10), pt(s * 54 - 8, -18))
            stylo(p, 7)
            p.drawLine(pt(-14, 0), pt(14, 0))
        elif t == "halloween":
            bord = QPainterPath()
            bord.addEllipse(pt(0, -170), 230, 40)
            forme(p, bord, C("#2a1d36"))
            pointe = lisse([pt(-110, -176), pt(-70, -300), pt(-20, -390), pt(60, -450), pt(30, -360), pt(110, -176)],
                           True, 0.12)
            forme(p, pointe, C("#2a1d36"))
            band = poly([pt(-104, -186), pt(106, -186), pt(98, -220), pt(-94, -220)])
            forme(p, band, C("#e0763a"), 5)

    # à remplir
    def derriere(self, p, A, T, e, now):
        pass

    def devant(self, p, A, T, e, now):
        pass

    def details_visage(self, p, v, tx, e):
        pass

    def jambe_tenue(self, p, A, c, T):
        self.jambe(p, A, c, T.get("jambe", self.peau), T.get("rayure"))

    def pied(self, p, A, c, T):
        self.botte(p, A, c, T.get("botte", NOIR), T.get("botte_h", 120), T.get("boucle"))


# =========================================================== RIVET : mécano punk
class Rivet(Dejante):
    nom = "Rivet"
    arme_defaut = "cle"
    peau, peau_ombre = C("#f3c9a8"), C("#d99c78")
    iris = (C("#3fbf5f"), C("#3fbf5f"))
    tenues = {"": {"manche": C("#f3c9a8"), "longue": False, "jambe": C("#2a2a33"), "rayure": None,
                   "botte": C("#3b2a22"), "boucle": C("#c0c0c8"), "combi": C("#e07b2a"), "haut": C("#1d1b22")}}

    def torse(self, p, A, T):
        cou, b = A["cou"], A["bassin"]
        eg, ed = A["ep_g"], A["ep_d"]
        forme(p, capsule(QPointF(cou.x(), cou.y() - 40), QPointF(cou.x(), cou.y() + 20), 50, 54), self.peau)
        top = lisse([QPointF(eg.x() + 16, eg.y() - 4), QPointF(ed.x() - 16, ed.y() - 4), QPointF(ed.x() - 30, ed.y() + 150),
                     QPointF(eg.x() + 30, eg.y() + 150)], True, 0.15)
        forme(p, top, T["haut"])
        ventre = capsule(QPointF(b.x(), b.y() - 190), QPointF(b.x(), b.y() - 110), 140, 150)
        forme(p, ventre, self.peau)
        # la salopette, une bretelle tombée
        sal = lisse([QPointF(b.x() - 100, b.y() - 120), QPointF(b.x() + 100, b.y() - 120), QPointF(b.x() + 118, b.y() + 90),
                     QPointF(b.x() + 10, b.y() + 96), QPointF(b.x(), b.y() + 40), QPointF(b.x() - 10, b.y() + 96),
                     QPointF(b.x() - 118, b.y() + 90)], True, 0.1)
        forme(p, sal, T["combi"])
        bav = poly([QPointF(b.x() - 70, b.y() - 120), QPointF(b.x() + 70, b.y() - 120), QPointF(b.x() + 64, b.y() - 230),
                    QPointF(b.x() - 64, b.y() - 230)])
        forme(p, bav, T["combi"])
        stylo(p, 14, T["combi"].darker(115))
        p.drawLine(QPointF(b.x() + 56, b.y() - 228), QPointF(ed.x() - 30, ed.y() + 6))
        stylo(p, 4)
        p.drawLine(QPointF(b.x() + 50, b.y() - 228), QPointF(ed.x() - 36, ed.y() + 2))
        p.drawLine(QPointF(b.x() + 64, b.y() - 228), QPointF(ed.x() - 22, ed.y() + 10))
        stylo(p, 10, T["combi"].darker(115))                       # la bretelle tombée
        p.drawLine(QPointF(b.x() - 56, b.y() - 228), QPointF(b.x() - 120, b.y() - 120))
        poche = QPainterPath()
        poche.addRoundedRect(QRectF(b.x() - 40, b.y() - 210, 80, 60), 8, 8)
        forme(p, poche, T["combi"].lighter(110), 5)
        coutures(p, QPointF(b.x() - 36, b.y() - 160), QPointF(b.x() + 36, b.y() - 160), 5, 10, 3)
        # la ceinture à outils
        ce = QPainterPath()
        ce.addRoundedRect(QRectF(b.x() - 124, b.y() - 130, 248, 30), 8, 8)
        forme(p, ce, C("#5a3a2a"), 5)
        for dx in (-90, 70):
            o = capsule(QPointF(b.x() + dx, b.y() - 120), QPointF(b.x() + dx + 8, b.y() - 60), 16, 14)
            forme(p, o, C("#c0c0c8"), 4)
        for (dx, dy, c) in ((60, 20, C("#3fbf5f")), (-80, 50, C("#e2475f"))):    # écussons
            q = QPainterPath()
            q.addRect(QRectF(b.x() + dx - 18, b.y() + dy - 14, 36, 28))
            forme(p, q, c, 4)

    def cheveux(self, p, tx, now, T):
        sw = 5 * math.sin(now * 2)
        cote = lisse([pt(-130, -60), pt(-120, -130), pt(-60, -170), pt(60, -170), pt(120, -130), pt(130, -60),
                      pt(118, -40), pt(-118, -40)], True, 0.2)
        forme(p, cote, C("#3a2a3a"))
        stylo(p, 3, C("#1d1b22"))
        for i in range(-6, 7):
            p.drawLine(pt(i * 18, -150), pt(i * 18 + 6, -60))
        crete = poly([pt(-40, -150), pt(-70 + sw, -240), pt(-30, -210), pt(-30 + sw, -300), pt(0, -230),
                      pt(20 + sw, -320), pt(30, -228), pt(70 + sw, -290), pt(50, -200), pt(90 + sw, -230), pt(50, -150)])
        forme(p, crete, C("#ff4fa3"))
        pointes = poly([pt(-30 + sw, -300), pt(-14, -262), pt(-40, -250)])
        forme(p, pointes, C("#3fdf7f"), 4)
        pointes2 = poly([pt(20 + sw, -320), pt(30, -280), pt(8, -272)])
        forme(p, pointes2, C("#3fdf7f"), 4)

    def details_visage(self, p, v, tx, e):
        # la grosse lunette de soudeur sur l'œil gauche
        stylo(p, 9, C("#5a3a2a"))
        p.drawLine(pt(-130, -10), pt(-90, -6))
        p.drawLine(pt(-20, -2), pt(128, -18))
        g = QPainterPath()
        g.addEllipse(pt(-54 + tx, 6), 46, 46)
        forme(p, g, C("#7a7a86"), 7)
        l = QPainterPath()
        l.addEllipse(pt(-54 + tx, 6), 32, 32)
        forme(p, l, QColor(255, 150, 40, 170), 5)
        stylo(p, 5, QColor(255, 255, 255, 200))
        p.drawArc(QRectF(-78 + tx, -18, 30, 30), 90 * 16, 70 * 16)
        # pansement en croix sur la joue
        for a in (35, -35):
            p.save()
            p.translate(78 + tx, 70)
            p.rotate(a)
            b = QPainterPath()
            b.addRoundedRect(QRectF(-22, -7, 44, 14), 4, 4)
            forme(p, b, C("#f2d6b0"), 3)
            p.restore()

# =========================================================== SUCRE : accro au sucre
class Sucre(Dejante):
    nom = "Sucre"
    arme_defaut = "sucette"
    peau, peau_ombre = C("#ffe9e0"), C("#f4bcb0")
    iris = (C("#ff5fa8"), C("#4fd6c0"))
    tenues = {"": {"manche": C("#ffb3d1"), "poignet": C("#ffffff"), "jambe": C("#ffffff"),
                   "rayure": (C("#ffffff"), C("#ff5fa8")), "botte": C("#9b6bff"), "botte_h": 90, "boucle": C("#ffe36b"),
                   "robe": C("#ffb3d1"), "robe2": C("#9fe8da")}}

    def derriere(self, p, A, T, e, now):
        """Les deux couettes géantes et pas pareilles (une rose, une menthe), qui rebondissent."""
        P = self.pose
        p.save()
        p.translate(A["tete"])
        p.rotate(-(P["corps"] + P["tete"]))
        b = 10 * math.sin(now * 5)
        for s, c in ((-1, C("#ff6fb5")), (1, C("#6fe0c8"))):
            couette = lisse([pt(s * 110, -120), pt(s * 230, -180 - (30 if s > 0 else 0) + b), pt(s * 300, -40 + b),
                             pt(s * 260, 160 + b * s), pt(s * 190, 260 + b), pt(s * 210, 100), pt(s * 150, -10)],
                            True, 0.2)
            forme(p, couette, c)
            stylo(p, 5, c.darker(125))
            p.drawArc(QRectF(s * 180 - 60, -60, 120, 220), (60 if s < 0 else 200) * 16, 80 * 16)
            # l'élastique-bonbon
            ch = QPainterPath()
            ch.addEllipse(pt(s * 140, -110), 26, 20)
            forme(p, ch, C("#ffe36b"), 5)
            stylo(p, 4)
            p.drawLine(pt(s * 140 - 26, -110), pt(s * 140 - 44, -126))
            p.drawLine(pt(s * 140 + 26, -110), pt(s * 140 + 44, -126))
        fond = lisse([pt(-130, -40), pt(-110, -150), pt(0, -200), pt(110, -150), pt(130, -40), pt(110, 40), pt(-110, 40)],
                     True, 0.2)
        forme(p, fond, C("#ff8fc4"))
        p.restore()

    def torse(self, p, A, T):
        cou, b = A["cou"], A["bassin"]
        eg, ed = A["ep_g"], A["ep_d"]
        forme(p, capsule(QPointF(cou.x(), cou.y() - 40), QPointF(cou.x(), cou.y() + 20), 48, 52), self.peau)
        haut = lisse([QPointF(eg.x() + 14, eg.y() - 8), QPointF(ed.x() - 14, ed.y() - 8), QPointF(ed.x() - 30, ed.y() + 200),
                      QPointF(eg.x() + 30, eg.y() + 200)], True, 0.15)
        forme(p, haut, T["robe"])
        jupe = lisse([QPointF(b.x() - 80, b.y() - 150), QPointF(b.x() + 80, b.y() - 150), QPointF(b.x() + 190, b.y() + 110),
                      QPointF(b.x() + 120, b.y() + 130), QPointF(b.x() + 60, b.y() + 110), QPointF(b.x(), b.y() + 134),
                      QPointF(b.x() - 60, b.y() + 110), QPointF(b.x() - 120, b.y() + 130), QPointF(b.x() - 190, b.y() + 110)],
                     True, 0.12)
        forme(p, jupe, T["robe"])
        rayures(p, jupe, QPointF(b.x() - 200, b.y()), QPointF(b.x() + 200, b.y()), T["robe"], T["robe2"], 40)
        stylo(p)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(jupe)
        # gros nœud et bonbons cousus
        for s in (-1, 1):
            n = poly([QPointF(cou.x(), cou.y() + 40), QPointF(cou.x() + s * 60, cou.y() + 10), QPointF(cou.x() + s * 64,
                                                                                                    cou.y() + 74)])
            forme(p, n, C("#ff4f8a"), 5)
        c0 = QPainterPath()
        c0.addEllipse(QPointF(cou.x(), cou.y() + 42), 16, 16)
        forme(p, c0, C("#ffe36b"), 5)
        for (dx, dy) in ((-50, 140), (40, 200)):
            bb = QPainterPath()
            bb.addEllipse(QPointF(cou.x() + dx, cou.y() + dy), 14, 10)
            forme(p, bb, C("#9fe8da"), 4)

    def cheveux(self, p, tx, now, T):
        frange = lisse([pt(-126, -100), pt(-70, -184), pt(60, -190), pt(126, -110), pt(120, -40), pt(90, -70), pt(70, -30),
                        pt(40, -80), pt(10, -40), pt(-20, -86), pt(-50, -36), pt(-80, -84), pt(-120, -30)], True, 0.12)
        forme(p, frange, C("#ff8fc4"))
        stylo(p, 6, QColor(255, 255, 255, 190))
        p.drawArc(QRectF(-70, -176, 120, 60), 30 * 16, 70 * 16)
        etoile(p, pt(84, -140), 22, C("#ffe36b"))

    def details_visage(self, p, v, tx, e):
        # des étoiles dans les pupilles
        if v["yeux"] in ("normal", "surprise", "pense", "timide") and v.get("paupiere", 0) < 0.5:
            for s in (-1, 1):
                ic = QPointF(s * 54 + tx + self.reg[0] * 13, 10 + self.reg[1] * 9)
                etoile(p, ic, 13, QColor("white"))
        if v["bouche"] in ("sourire", "grand"):                     # la langue qui dépasse
            lg = capsule(pt(tx * 1.2 + 6, 104), pt(tx * 1.2 + 8, 120), 16, 16)
            forme(p, lg, C("#ff7f9a"), 4)

# =========================================================== KAZ : samouraï déglingué
class Kaz(Dejante):
    nom = "Kaz"
    arme_defaut = "katana"
    peau, peau_ombre = C("#f0caa6"), C("#d39e78")
    iris = (C("#e2384d"), C("#e2384d"))
    cils = False
    tenues = {"": {"manche": C("#5b3a8f"), "poignet": C("#3a2560"), "jambe": C("#2a2340"), "rayure": None,
                   "haori": C("#5b3a8f"), "hakama": C("#2a2340")}}


    def torse(self, p, A, T):
        cou, b = A["cou"], A["bassin"]
        eg, ed = A["ep_g"], A["ep_d"]
        forme(p, capsule(QPointF(cou.x(), cou.y() - 40), QPointF(cou.x(), cou.y() + 20), 56, 60), self.peau)
        hak = lisse([QPointF(b.x() - 110, b.y() - 60), QPointF(b.x() + 110, b.y() - 60), QPointF(b.x() + 180, b.y() + 470),
                     QPointF(b.x() + 20, b.y() + 480), QPointF(b.x(), b.y() + 140), QPointF(b.x() - 20, b.y() + 480),
                     QPointF(b.x() - 180, b.y() + 470)], True, 0.08)
        forme(p, hak, T["hakama"])
        stylo(p, 5)
        for dx in (-70, 70):
            p.drawLine(QPointF(b.x() + dx, b.y() - 40), QPointF(b.x() + dx * 1.7, b.y() + 450))
        corps = lisse([QPointF(eg.x() + 4, eg.y() - 14), QPointF(ed.x() - 4, ed.y() - 14), QPointF(ed.x() + 10, ed.y() + 260),
                       QPointF(b.x() + 116, b.y() + 30), QPointF(b.x() - 116, b.y() + 30), QPointF(eg.x() - 10, eg.y() + 260)],
                      True, 0.12)
        forme(p, corps, T["haori"])
        # éclairs brodés
        for (dx, dy) in ((-70, 160), (60, 240)):
            e2 = poly([QPointF(cou.x() + dx, cou.y() + dy), QPointF(cou.x() + dx + 26, cou.y() + dy + 30),
                       QPointF(cou.x() + dx + 10, cou.y() + dy + 32), QPointF(cou.x() + dx + 34, cou.y() + dy + 70),
                       QPointF(cou.x() + dx - 4, cou.y() + dy + 30), QPointF(cou.x() + dx + 12, cou.y() + dy + 28)])
            forme(p, e2, C("#ffd34d"), 4)
        # col croisé blanc
        col = poly([QPointF(cou.x() - 50, cou.y() + 14), QPointF(cou.x() + 50, cou.y() + 14),
                    QPointF(cou.x() + 6, cou.y() + 170), QPointF(cou.x() - 6, cou.y() + 170)])
        forme(p, col, C("#f2eee4"), 5)
        stylo(p, 5)
        p.drawLine(QPointF(cou.x() - 46, cou.y() + 16), QPointF(cou.x() + 10, cou.y() + 168))
        ceinture = QPainterPath()
        ceinture.addRoundedRect(QRectF(b.x() - 118, b.y() - 50, 236, 40), 10, 10)
        forme(p, ceinture, C("#e2384d"), 5)

    def jambe_tenue(self, p, A, c, T):
        pied = A["pied_" + c]
        forme(p, capsule(QPointF(pied.x(), pied.y() - 60), pied, 44, 40), self.peau)

    def pied(self, p, A, c, T):
        pied = A["pied_" + c]
        geta = QPainterPath()
        geta.addRoundedRect(QRectF(pied.x() - 50, pied.y() + 20, 100, 18), 4, 4)
        forme(p, geta, C("#8a5a3a"), 5)
        for dx in (-30, 22):
            d = QPainterPath()
            d.addRect(QRectF(pied.x() + dx, pied.y() + 38, 12, 22))
            forme(p, d, C("#8a5a3a"), 4)
        stylo(p, 7, C("#e2384d"))
        p.drawLine(QPointF(pied.x() - 30, pied.y() + 20), QPointF(pied.x(), pied.y() - 4))
        p.drawLine(QPointF(pied.x() + 30, pied.y() + 20), QPointF(pied.x(), pied.y() - 4))

    def cheveux(self, p, tx, now, T):
        sw = 6 * math.sin(now * 1.7)
        pics = [pt(-136, -10), pt(-180, -60), pt(-140, -96), pt(-196, -150), pt(-120, -160), pt(-140, -230),
                pt(-60, -196), pt(-40, -250), pt(10, -200), pt(70, -240), pt(70, -180), pt(150, -200), pt(124, -130),
                pt(176, -90), pt(130, -60), pt(140, -10), pt(110, -50), pt(90, -10), pt(70, -70), pt(36, -30), pt(24, -86),
                pt(-14, -30), pt(-34, -90), pt(-70, -40), pt(-90, -96), pt(-112, -20)]
        pa = poly(pics)
        forme(p, pa, C("#1d1b22"))
        ombre(p, poly([pt(-200, -260), pt(200, -260), pt(200, -170), pt(-200, -150)]), pa, C("#b2283b"))
        # chignon de travers
        ch = QPainterPath()
        ch.addEllipse(pt(40 + sw, -268), 44, 36)
        forme(p, ch, C("#1d1b22"))
        stylo(p, 9, C("#e2384d"))
        p.drawLine(pt(0 + sw, -240), pt(80 + sw, -240))

    def details_visage(self, p, v, tx, e):
        # cache-œil avec un smiley dessiné dessus
        stylo(p, 7)
        p.drawLine(pt(-130, -60), pt(130, 30))
        ce = lisse([pt(-92 + tx, -30), pt(-16 + tx, -26), pt(-20 + tx, 40), pt(-88 + tx, 44)], True, 0.3)
        forme(p, ce, NOIR)
        stylo(p, 4, QColor("white"))
        p.drawPoint(pt(-66 + tx, 0))
        p.drawPoint(pt(-42 + tx, 0))
        p.drawArc(QRectF(-70 + tx, 6, 32, 20), 200 * 16, 140 * 16)
        # cicatrice recousue
        coutures(p, pt(70 + tx, 50), pt(100 + tx, 90), 3, 12, 3)

# =========================================================== GRIBOUILLE : savant fou
class Gribouille(Dejante):
    nom = "Gribouille"
    arme_defaut = "theiere"
    peau, peau_ombre = C("#f6d8c0"), C("#ddb091")
    iris = (C("#3aa0e8"), C("#3aa0e8"))
    cils = False
    tenues = {"": {"manche": C("#f4f4ef"), "poignet": C("#f4f4ef"), "gant": C("#8ad64a"), "jambe": C("#3b3f55"),
                   "botte": C("#2b2b33"), "botte_h": 140, "boucle": C("#c0c0c8"), "blouse": C("#f4f4ef")}}

    def angle_arme(self, e):
        if self.arme_id != "theiere":
            return Dejante.angle_arme(self, e)
        return 0.0                                    # le pistolet-théière, bec vers la gauche

    def pose_arme(self, c, e, t):
        if self.arme_id != "theiere":
            return Dejante.pose_arme(self, c, e, t)
        if e.dort or e.timide or e.react in ("timide", "joue", "caresse", "reflexion", "etirement", "salut"):
            return
        if e.joie or e.colere or e.surprise:
            c.update(bd=-75, cd=10)
        elif e.musique:
            c.update(bd=-70 + 20 * math.sin(t * 6.3), cd=10)
        else:
            c.update(bd=-40, cd=40)

    def torse(self, p, A, T):
        cou, b = A["cou"], A["bassin"]
        eg, ed = A["ep_g"], A["ep_d"]
        forme(p, capsule(QPointF(cou.x(), cou.y() - 40), QPointF(cou.x(), cou.y() + 20), 52, 56), self.peau)
        chemise = lisse([QPointF(eg.x() + 10, eg.y() - 10), QPointF(ed.x() - 10, ed.y() - 10), QPointF(ed.x() - 20, ed.y() + 230),
                         QPointF(eg.x() + 20, eg.y() + 230)], True, 0.15)
        forme(p, chemise, C("#c9d8e6"))
        # la blouse ouverte, longue, trouée et recousue
        for s in (-1, 1):
            pan = lisse([QPointF(cou.x() + s * 36, cou.y() + 10), QPointF(cou.x() + s * 120, cou.y() + 20),
                         QPointF(b.x() + s * 150, b.y() + 270), QPointF(b.x() + s * 40, b.y() + 290)], True, 0.1)
            forme(p, pan, T["blouse"])
        trou = QPainterPath()
        trou.addEllipse(QPointF(b.x() + 100, b.y() + 180), 22, 16)
        forme(p, trou, C("#3b3f55"), 4)
        stylo(p, 4, C("#7a6a5a"))
        for i in range(5):
            a = i * 1.3
            p.drawLine(QPointF(b.x() + 100 + math.cos(a) * 22, b.y() + 180 + math.sin(a) * 16),
                       QPointF(b.x() + 100 + math.cos(a) * 34, b.y() + 180 + math.sin(a) * 26))
        coutures(p, QPointF(b.x() - 130, b.y() + 60), QPointF(b.x() - 90, b.y() + 120), 4, 12, 3)
        # nœud papillon de travers
        p.save()
        p.translate(cou.x(), cou.y() + 34)
        p.rotate(-14)
        for s in (-1, 1):
            n = poly([pt(0, 0), pt(s * 40, -20), pt(s * 40, 20)])
            forme(p, n, C("#e2384d"), 5)
        p.restore()
        for i, c in enumerate((C("#ffd34d"), C("#8ad64a"), C("#3aa0e8"))):     # stylos dans la poche
            st = capsule(QPointF(cou.x() - 76 + i * 12, cou.y() + 120), QPointF(cou.x() - 76 + i * 12, cou.y() + 80), 10, 8)
            forme(p, st, c, 3)
        poche = QPainterPath()
        poche.addRect(QRectF(cou.x() - 96, cou.y() + 110, 56, 50))
        forme(p, poche, T["blouse"], 5)

    def jambe_tenue(self, p, A, c, T):
        self.jambe(p, A, c, T["jambe"])

    def cheveux(self, p, tx, now, T):
        sw = 8 * math.sin(now * 3)
        pts = []
        for i in range(19):                                  # une explosion de cheveux en étoile
            a = math.radians(-200 + i * 12.2)
            r = (220 if i % 2 else 150) + (sw if i % 3 == 0 else 0)
            pts.append(pt(math.cos(a) * r, -60 + math.sin(a) * r * 0.85))
        pts += [pt(120, -40), pt(-120, -40)]
        pa = poly(pts)
        forme(p, pa, C("#f2f2f2"))
        ombre(p, poly([pt(-260, -260), pt(-60, -300), pt(-120, -40), pt(-260, -40)]), pa, C("#7fc4ff"))
        stylo(p, 4, C("#c8c8d0"))
        for i in range(6):
            p.drawLine(pt(-80 + i * 32, -110), pt(-90 + i * 36, -190))
        # grosses lunettes sur le front
        for s in (-1, 1):
            g = QPainterPath()
            g.addEllipse(pt(s * 52, -132), 40, 34)
            forme(p, g, C("#8a6a3a"), 7)
            l = QPainterPath()
            l.addEllipse(pt(s * 52, -132), 28, 22)
            forme(p, l, QColor(140, 220, 255, 200), 4)
        stylo(p, 9, C("#5a3a2a"))
        p.drawLine(pt(-130, -130), pt(-92, -132))
        p.drawLine(pt(92, -132), pt(130, -130))

    def details_visage(self, p, v, tx, e):
        # cernes et moustache-éclair
        stylo(p, 4, C("#b98a9a"))
        for s in (-1, 1):
            p.drawArc(QRectF(s * 54 + tx - 30, 30, 60, 22), 200 * 16, 140 * 16)


DEJANTES = {"rivet": Rivet, "sucre": Sucre, "kaz": Kaz, "gribouille": Gribouille}
