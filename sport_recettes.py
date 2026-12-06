"""🥗 Les recettes du sport : des idées simples, faites maison, pour avant et après la séance.

Pas de calories ni de régime : des repères tirés de la British Nutrition Foundation et de la British Heart Foundation
(une alimentation variée, des glucides pour l'énergie, 15 à 25 g de protéines suffisent pour récupérer)."""
import random

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout,
                             QWidget)

try:
    from i18n import tr
except Exception:
    def tr(t):
        return t

OR, BORD, TEXTE, GRIS = "#ffc21a", "#4a4a50", "#f6f3ea", "#a8a49a"

POURQUOI = {
    "avant": "Des glucides qui libèrent leur énergie lentement : à manger 1 à 3 h avant la séance.",
    "collation": "Petite et facile à digérer : idéale moins d'une heure avant, ou entre deux repas.",
    "apres": "Des glucides pour refaire le plein d'énergie et des protéines pour aider les muscles à récupérer.",
}
QUAND = {"avant": "AVANT", "apres": "APRÈS", "collation": "COLLATION"}

# clé : (nom, quand, minutes, végé, sans cuisson, protéines « ≈ x g » ou 0, dessin, ingrédients, étapes)
RECETTES = {
    "porridge": ("Porridge banane et cannelle", "avant", 8, True, False, 0, "porridge",
                 ["40 g de flocons d'avoine", "200 ml de lait (ou boisson végétale)", "1 banane", "1 pincée de cannelle"],
                 ["Chauffe l'avoine et le lait 4 à 5 min en remuant.", "Coupe la banane en rondelles par-dessus.",
                  "Saupoudre de cannelle."]),
    "yaourt_muesli": ("Yaourt, muesli et pomme", "avant", 3, True, True, 0, "yaourt",
                      ["1 yaourt nature", "3 c. à soupe de muesli", "1 pomme"],
                      ["Verse le yaourt dans un bol.", "Ajoute le muesli et la pomme coupée en dés."]),
    "tartine": ("Tartine beurre de cacahuète et banane", "collation", 3, True, True, 0, "tartine",
                ["1 tranche de pain complet", "1 c. à soupe de beurre de cacahuète", "½ banane"],
                ["Tartine le pain de beurre de cacahuète.", "Ajoute la banane en rondelles."]),
    "banane_amandes": ("Banane et poignée d'amandes", "collation", 1, True, True, 0, "banane",
                       ["1 banane", "1 petite poignée d'amandes (environ 15)"],
                       ["Épluche la banane.", "Accompagne-la des amandes."]),
    "houmous": ("Houmous, carottes et pita", "collation", 5, True, True, 0, "houmous",
                ["3 c. à soupe d'houmous", "2 carottes", "½ pain pita"],
                ["Coupe les carottes en bâtonnets.", "Trempe-les dans l'houmous avec la pita."]),
    "bol": ("Bol riz, poulet et légumes", "apres", 20, False, False, 30, "bol",
            ["75 g de riz (cru)", "1 filet de poulet (ou 120 g de tofu)", "1 poignée de brocoli", "½ poivron, 1 carotte",
             "1 c. à soupe de sauce soja, 1 c. à café d'huile"],
            ["Cuis le riz 12 min dans l'eau salée.", "Coupe le poulet et les légumes en morceaux.",
             "Fais revenir le poulet 6 min, puis les légumes 4 min.", "Ajoute la sauce soja, sers sur le riz."]),
    "omelette": ("Omelette aux épinards et pain complet", "apres", 10, True, False, 15, "omelette",
                 ["2 œufs", "1 poignée d'épinards", "1 tranche de pain complet", "1 c. à café d'huile"],
                 ["Bats les œufs avec une pincée de sel.", "Fais fondre les épinards 1 min dans l'huile.",
                  "Verse les œufs, cuis 3 min, sers avec le pain."]),
    "smoothie": ("Smoothie banane, avoine et lait", "apres", 3, True, True, 10, "smoothie",
                 ["1 banane", "250 ml de lait", "2 c. à soupe de flocons d'avoine", "1 c. à café de miel"],
                 ["Mets tout dans le blender.", "Mixe 30 secondes, c'est prêt."]),
    "pates_thon": ("Pâtes à la tomate et au thon", "apres", 15, False, False, 25, "pates",
                   ["80 g de pâtes (crues)", "1 petite boîte de thon au naturel", "150 g de sauce tomate",
                    "1 pincée d'herbes de Provence"],
                   ["Cuis les pâtes selon le paquet.", "Chauffe la sauce tomate avec le thon émietté.",
                    "Mélange avec les pâtes, ajoute les herbes."]),
    "fromage_blanc": ("Fromage blanc, fruits rouges et noix", "apres", 3, True, True, 15, "fromage",
                      ["150 g de fromage blanc", "1 poignée de fruits rouges", "5 cerneaux de noix"],
                      ["Verse le fromage blanc dans un bol.", "Ajoute les fruits rouges et les noix concassées."]),
    "lentilles": ("Salade de lentilles, feta et tomate", "apres", 10, True, True, 20, "lentilles",
                  ["200 g de lentilles cuites", "50 g de feta", "1 tomate", "1 c. à soupe d'huile d'olive, un peu de vinaigre"],
                  ["Égoutte les lentilles.", "Coupe la tomate et la feta en dés.", "Mélange avec l'huile et le vinaigre."]),
    "wrap": ("Wrap au poulet et crudités", "apres", 10, False, True, 25, "wrap",
             ["1 galette de blé complet", "100 g de poulet cuit", "1 poignée de salade", "½ carotte râpée",
              "1 c. à soupe de fromage frais"],
             ["Étale le fromage frais sur la galette.", "Ajoute le poulet, la salade et la carotte.",
              "Roule bien serré et coupe en deux."]),
}
FILTRES = [("tout", "TOUT"), ("avant", "AVANT"), ("apres", "APRÈS"), ("collation", "COLLATION"), ("vege", "🌱 VÉGÉ"),
           ("rapide", "⏱ -10 MIN"), ("favoris", "♥ FAVORIS")]


def recette_apres(graine=None):
    cles = [k for k, r in RECETTES.items() if r[1] == "apres"]
    return random.Random(graine).choice(cles)


def etiquette(cle):
    r = RECETTES[cle]
    morceaux = []
    if r[3]:
        morceaux.append("🌱")
    if r[5]:
        morceaux.append(tr("≈ {} g de protéines").format(r[5]))
    elif r[4]:
        morceaux.append(tr("sans cuisson"))
    return " · ".join(morceaux)


# ------------------------------------------------------------------ les plats dessinés
def _c(h, a=255):
    c = QColor(h)
    c.setAlpha(a)
    return c


def plat(p, r, style, halo=True):
    """Un petit plat dessiné, centré dans le rectangle r."""
    k = min(r.width() / 280, r.height() / 170) * 1.15
    cx, cy = r.center().x(), r.center().y() + 14 * k
    p.save()
    if halo:
        h = QRadialGradient(cx, cy, r.width() * 0.45)
        h.setColorAt(0, _c(OR, 40))
        h.setColorAt(1, _c(OR, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(h)
        p.drawEllipse(QPointF(cx, cy), r.width() * 0.45, r.height() * 0.48)
    p.translate(cx, cy)
    p.scale(k, k)
    p.setPen(QPen(_c("#111111"), 3))
    rnd = random.Random(style)
    if style == "smoothie":
        v = QPainterPath(QPointF(-34, -58))
        v.lineTo(QPointF(34, -58))
        v.lineTo(QPointF(26, 46))
        v.lineTo(QPointF(-26, 46))
        v.closeSubpath()
        p.setBrush(_c("#f3d27a"))
        p.drawPath(v)
        p.setBrush(_c("#fff7e0"))
        p.drawEllipse(QPointF(0, -58), 34, 8)
        p.setPen(QPen(_c("#d7263d"), 6))
        p.drawLine(QPointF(10, -58), QPointF(26, -92))
        p.setPen(QPen(_c("#111111"), 3))
        p.setBrush(_c("#ffe066"))
        p.drawEllipse(QPointF(-40, -56), 12, 8)
    elif style == "tartine":
        p.setBrush(_c("#d8a35a"))
        p.drawRoundedRect(QRectF(-60, -26, 120, 56), 18, 18)
        p.setBrush(_c("#a0602a"))
        p.drawRoundedRect(QRectF(-52, -20, 104, 40), 14, 14)
        for i in range(5):
            p.setBrush(_c("#fff3b0"))
            p.drawEllipse(QPointF(-40 + i * 20, -2), 10, 10)
    elif style == "banane":
        b = QPainterPath(QPointF(-62, -20))
        b.cubicTo(QPointF(-30, 30), QPointF(40, 30), QPointF(64, -24))
        b.cubicTo(QPointF(40, 8), QPointF(-30, 10), QPointF(-62, -20))
        p.setBrush(_c("#ffd84a"))
        p.drawPath(b)
        p.setBrush(_c("#6a4a2a"))
        p.drawEllipse(QPointF(64, -24), 4, 4)
        for i in range(6):
            p.setBrush(_c("#c88a4a"))
            p.drawEllipse(QPointF(-40 + i * 16, 34 + (i % 2) * 4), 9, 6)
    elif style == "wrap":
        p.setBrush(_c("#e8c890"))
        p.drawRoundedRect(QRectF(-66, -20, 132, 48), 24, 24)
        p.setBrush(_c("#ffffff"))
        p.drawEllipse(QPointF(66, 4), 16, 24)
        for i, col in enumerate(("#3fa34d", "#ff8a3a", "#f6f3ea")):
            p.setBrush(_c(col))
            p.drawEllipse(QPointF(64, -8 + i * 10), 9, 6)
    else:
        contenu = {"porridge": ["#efe3c8", "#ffe066", "#ffe066", "#8a5a32"],
                   "bol": ["#ffffff", "#f0c070", "#3fa34d", "#ff8a3a", "#d7263d"],
                   "omelette": ["#ffd84a", "#3fa34d", "#ffd84a"], "pates": ["#f3d27a", "#d7263d", "#f3d27a", "#8a9ab0"],
                   "yaourt": ["#ffffff", "#d8b070", "#7fbf4a", "#e8c890"], "fromage": ["#ffffff", "#d7263d", "#7a3ab0", "#b08a5a"],
                   "houmous": ["#e8c890", "#ff8a3a", "#ff8a3a", "#f3d27a"],
                   "lentilles": ["#7a5a3a", "#d7263d", "#ffffff", "#7a5a3a", "#3fa34d"]}.get(style, ["#cccccc"])
        for i in range(14):
            p.setBrush(_c(contenu[i % len(contenu)]))
            p.drawEllipse(QPointF(rnd.uniform(-46, 46), -22 + rnd.uniform(-10, 6)), rnd.uniform(9, 16), rnd.uniform(7, 12))
        bol = QPainterPath(QPointF(-66, -18))
        bol.cubicTo(QPointF(-60, 46), QPointF(60, 46), QPointF(66, -18))
        bol.closeSubpath()
        g = QLinearGradient(0, -18, 0, 40)
        g.setColorAt(0, _c("#f6f3ea"))
        g.setColorAt(1, _c("#c9c5ba"))
        p.setBrush(g)
        p.drawPath(bol)
        p.setPen(QPen(_c(OR), 4))
        p.drawLine(QPointF(-40, 8), QPointF(40, 8))
    p.restore()


def _fond(p, r):
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0, _c("#2a2b30"))
    g.setColorAt(1, _c("#16171a"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(r, 6, 6)


def _texte(p, txt, x, y, px, col=TEXTE, gras=True, align="g"):
    from sport import texte
    texte(p, txt, x, y, px, col=col, contour=None, gras=gras, align={"g": "l", "c": "c", "d": "r"}[align])


# ------------------------------------------------------------------ la page
class CarteRecette(QWidget):
    clic = pyqtSignal(str)
    coeur = pyqtSignal(str)

    def __init__(self, cle, page):
        super().__init__()
        self.cle, self.page = cle, page
        self.setFixedHeight(290)
        self.setMinimumWidth(240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, e):
        if e.position().x() > self.width() - 50 and e.position().y() > self.height() - 60:
            self.coeur.emit(self.cle)
        else:
            self.clic.emit(self.cle)

    def paintEvent(self, _e):
        from sport import biseau
        r = RECETTES[self.cle]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        sel = self.page.choisie == self.cle
        p.setPen(QPen(_c(OR if sel else BORD), 2 if sel else 1.5))
        p.setBrush(_c("#1d1e22"))
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 8, 8)
        vr = QRectF(10, 10, w - 20, 160)
        _fond(p, vr)
        plat(p, vr, r[6])
        biseau(p, QRectF(vr.left(), vr.top() + 10, 118, 28), OR, 10)
        _texte(p, tr(QUAND[r[1]]), vr.left() + 59, vr.top() + 30, 13, col="#111111", align="c")
        nom = tr(r[0]).upper()
        _texte(p, nom, 16, vr.bottom() + 34, 15 if len(nom) < 30 else 12)
        _texte(p, f"⏱ {r[2]} min", 16, vr.bottom() + 64, 15, col=OR)
        _texte(p, etiquette(self.cle), 100, vr.bottom() + 64, 13, col=GRIS, gras=False)
        fav = self.cle in self.page.favoris()
        _texte(p, "♥" if fav else "♡", w - 22, vr.bottom() + 66, 22, col=OR if fav else GRIS, align="d")
        p.end()


class Illustration(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setFixedHeight(200)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(0, 0, self.width(), self.height())
        _fond(p, r)
        p.setClipRect(r)
        if self.page.choisie:
            plat(p, r.adjusted(20, 10, -20, -10), RECETTES[self.page.choisie][6])
        p.end()


class PageRecettes(QWidget):
    def __init__(self, fen, choisie=None):
        super().__init__()
        self.fen = fen
        self.filtre = "tout"
        self.choisie = choisie if choisie in RECETTES else "bol"
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)
        g = QFrame()
        g.setObjectName("panneau")
        lay.addWidget(g, 1)
        gv = QVBoxLayout(g)
        gv.setContentsMargins(20, 16, 20, 16)
        t = QLabel(tr("Recettes pour le sport").upper())
        t.setObjectName("titre2")
        gv.addWidget(t)
        s = QLabel(tr("Simples, maison, de saison. Des idées, pas un régime."))
        s.setObjectName("desc")
        gv.addWidget(s)
        fl = QHBoxLayout()
        fl.setSpacing(6)
        self.b_filtres = {}
        for k, lab in FILTRES:
            b = QPushButton(tr(lab))
            b.setObjectName("choix")
            b.setCheckable(True)
            b.setMinimumHeight(b.fontMetrics().height() + 18)
            b.clicked.connect(lambda _c=False, k=k: self.filtrer(k))
            fl.addWidget(b)
            self.b_filtres[k] = b
        fl.addStretch()
        gv.addLayout(fl)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        pg = QWidget()
        pg.setObjectName("fond")
        self.grille = QGridLayout(pg)
        self.grille.setSpacing(14)
        self.grille.setContentsMargins(0, 4, 6, 0)
        sc.setWidget(pg)
        gv.addWidget(sc, 1)
        # la fiche
        d = QFrame()
        d.setObjectName("panneau")
        d.setFixedWidth(max(420, min(520, int(fen.width() * 0.28))))
        lay.addWidget(d)
        dv = QVBoxLayout(d)
        dv.setContentsMargins(16, 16, 16, 16)
        dv.setSpacing(8)
        self.illu = Illustration(self)
        dv.addWidget(self.illu)
        self.l_fiche = QLabel()
        self.l_fiche.setWordWrap(True)
        self.l_fiche.setTextFormat(Qt.TextFormat.RichText)
        self.l_fiche.setAlignment(Qt.AlignmentFlag.AlignTop)
        sf = QScrollArea()
        sf.setWidgetResizable(True)
        sf.setFrameShape(QFrame.Shape.NoFrame)
        sf.setWidget(self.l_fiche)
        dv.addWidget(sf, 1)
        self.l_pourquoi = QLabel()
        self.l_pourquoi.setObjectName("bande")
        self.l_pourquoi.setWordWrap(True)
        dv.addWidget(self.l_pourquoi)
        src = QLabel(tr("Repères : British Nutrition Foundation, British Heart Foundation. Bois de l'eau !"))
        src.setObjectName("petit")
        src.setWordWrap(True)
        dv.addWidget(src)
        self.filtrer("tout")
        self.montrer(self.choisie)

    def favoris(self):
        return set(self.fen.cfg.get("sport_favoris", []))

    def filtrer(self, k):
        self.filtre = k
        for k2, b in self.b_filtres.items():
            b.setChecked(k2 == k)
        while self.grille.count():
            it = self.grille.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        fav = self.favoris()
        cles = [c for c, r in RECETTES.items()
                if k == "tout" or r[1] == k or (k == "vege" and r[3]) or (k == "rapide" and r[2] < 10) or (k == "favoris" and c in fav)]
        ncol = 3 if self.fen.width() > 1500 else 2
        for i, c in enumerate(cles):
            w = CarteRecette(c, self)
            w.clic.connect(self.montrer)
            w.coeur.connect(self.basculer_favori)
            self.grille.addWidget(w, i // ncol, i % ncol)
        if not cles:
            vide = QLabel(tr("Aucune recette ici pour l'instant : clique sur ♡ pour garder tes préférées."))
            vide.setObjectName("desc")
            self.grille.addWidget(vide, 0, 0)
        self.grille.setRowStretch(len(cles) // ncol + 1, 1)
        try:
            self.fen._marquer()
        except Exception:
            pass

    def basculer_favori(self, cle):
        fav = self.favoris()
        fav ^= {cle}
        self.fen.cfg["sport_favoris"] = sorted(fav)
        self.fen._sauver()
        if self.filtre == "favoris":
            self.filtrer("favoris")
        else:
            for w in self.findChildren(CarteRecette):
                w.update()

    def montrer(self, cle):
        self.choisie = cle
        r = RECETTES[cle]
        ing = "".join(f"• {tr(x)}<br>" for x in r[7])
        et = "".join(f"{i + 1}. {tr(x)}<br>" for i, x in enumerate(r[8]))
        quand = {"avant": tr("avant la séance"), "apres": tr("après la séance"), "collation": tr("en collation")}[r[1]]
        self.l_fiche.setText(
            f"<div style='color:{TEXTE}; font-size:22px; font-weight:900'>{tr(r[0]).upper()}</div>"
            f"<div style='color:{OR}; font-size:14px; font-weight:700'>⏱ {r[2]} min · {tr('1 personne')} · {quand}"
            f"{' · 🌱 ' + tr('végé') if r[3] else ''}</div><br>"
            f"<div style='color:{OR}; font-size:15px; font-weight:800'>{tr('INGRÉDIENTS')}</div>"
            f"<div style='color:{TEXTE}; font-size:14px'>{ing}</div><br>"
            f"<div style='color:{OR}; font-size:15px; font-weight:800'>{tr('ÉTAPES')}</div>"
            f"<div style='color:{TEXTE}; font-size:14px'>{et}</div>")
        self.l_pourquoi.setText("💡 <b>" + (tr("Pourquoi avant le sport ?") if r[1] == "avant" else
                                            tr("Pourquoi en collation ?") if r[1] == "collation" else
                                            tr("Pourquoi après le sport ?")) + "</b><br>" + tr(POURQUOI[r[1]]))
        self.illu.update()
        for w in self.findChildren(CarteRecette):
            w.update()
