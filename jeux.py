"""🎮 Petits jeux avec Viki : puissance 4, pendu et memory. Elle joue (et parfois perd exprès un peu)."""
import random

import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

try:
    from i18n import tr, lang
except Exception:
    def tr(t):
        return t

    def lang():
        return "fr"

def bille(p, rect, couleur, eclat=1.0):
    """Un pion / jeton en relief : ombre, dégradé, reflet."""
    c = QColor(couleur)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 55))
    p.drawEllipse(rect.translated(rect.width() * 0.04, rect.height() * 0.06))
    g = QRadialGradient(rect.left() + rect.width() * 0.35, rect.top() + rect.height() * 0.3, rect.width() * 0.75)
    g.setColorAt(0, c.lighter(int(100 + 45 * eclat)))
    g.setColorAt(0.55, c)
    g.setColorAt(1, c.darker(150))
    p.setBrush(g)
    p.drawEllipse(rect)
    p.setPen(QPen(c.darker(135), max(1.0, rect.width() * 0.035)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(rect.adjusted(rect.width() * 0.16, rect.height() * 0.16, -rect.width() * 0.16, -rect.height() * 0.16))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 110))
    p.drawEllipse(QRectF(rect.left() + rect.width() * 0.24, rect.top() + rect.height() * 0.14,
                         rect.width() * 0.3, rect.height() * 0.18))


def _lisse(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


class _Main:
    """✋ La main : on prend une pièce ou une carte, on la promène à son rythme, on la lâche où on veut.
    (Un simple clic marche toujours.) La main dessinée remplace le curseur, sauf si on l'a coupée."""
    SEUIL = 6                                   # pixels à parcourir avant que ce soit un vrai « glisser »

    def _main_init(self):
        self.setMouseTracking(True)
        self.m_pos = None                       # où est la main
        self.m_prise = None                     # ce qu'elle tient (dépend du jeu)
        self.m_depart = None                    # où on a pris
        self.m_off = QPointF(0, 0)              # (prise décalée : la carte ne saute pas sous le doigt)
        self.m_bouge = False
        self.m_retour = None                    # (dessin, depuis, vers, début, clé) : ce qu'on a lâché au mauvais endroit
        self._m_horloge = QTimer(self, interval=16, timeout=lambda: self.update() if self.m_retour else None)
        self._m_horloge.start()
        self._m_curseur()

    def _main_dessinee(self):
        try:
            return bool(self.jeu.comp.cfg.get("main_jeux", True))
        except Exception:
            return True

    def _m_curseur(self, survol=False):
        if self._main_dessinee():
            forme = Qt.CursorShape.BlankCursor
        elif self.m_prise is not None:
            forme = Qt.CursorShape.ClosedHandCursor
        else:
            forme = Qt.CursorShape.OpenHandCursor if survol else Qt.CursorShape.ArrowCursor
        if getattr(self, "_m_forme", None) != forme:          # (on ne change le curseur que s'il le faut)
            self._m_forme = forme
            self.setCursor(forme)

    def enterEvent(self, e):
        try:
            self.m_pos = QPointF(e.position())
        except Exception:
            pass
        QTimer.singleShot(0, self._m_curseur)                    # (pas pendant l'évènement lui-même)
        self.update()

    def leaveEvent(self, _e):
        self.m_pos = None
        self.update()

    # -- à appeler depuis les évènements souris du jeu
    def m_prendre(self, quoi, pos, coin=None):
        self.m_prise, self.m_depart, self.m_pos, self.m_bouge = quoi, QPointF(pos), QPointF(pos), False
        self.m_off = QPointF(pos) - coin if coin is not None else QPointF(0, 0)
        self._m_curseur()
        try:
            self.jeu._son("touche", 0.15)
        except Exception:
            pass
        self.update()

    def m_bouger(self, pos, survol=False):
        self.m_pos = QPointF(pos)
        if self.m_prise is not None and self.m_depart is not None:
            d = self.m_pos - self.m_depart
            if abs(d.x()) + abs(d.y()) > self.SEUIL:
                self.m_bouge = True
        self._m_curseur(survol)
        self.update()

    def m_lacher(self):
        quoi, bouge = self.m_prise, self.m_bouge
        self.m_prise, self.m_bouge = None, False
        self._m_curseur()
        self.update()
        return quoi, bouge

    def m_renvoyer(self, dessin, depuis, vers, cle=None):
        """La pièce repart toute seule à sa place (on l'a lâchée où ce n'était pas permis)."""
        self.m_retour = (dessin, QPointF(depuis), QPointF(vers), time.monotonic(), cle)
        try:
            self.jeu._son("faux", 0.25)
        except Exception:
            pass

    def m_cle_retour(self):
        return self.m_retour[4] if self.m_retour else None

    def dessiner_retour(self, p):
        if not self.m_retour:
            return
        dessin, a, b, d, _cle = self.m_retour
        u = (time.monotonic() - d) / 0.28
        if u >= 1:
            self.m_retour = None
            return
        u = _lisse(u)
        dessin(p, QPointF(a.x() + (b.x() - a.x()) * u, a.y() + (b.y() - a.y()) * u))

    def dessiner_main(self, p, pos=None, ferme=None, elle=False, taille=40):
        """La main du joueur (ou celle de Viki, plus rose, quand c'est elle qui bouge)."""
        if pos is None:
            self.dessiner_retour(p)              # (ce qu'on a lâché au mauvais endroit rentre chez soi)
            if not self._main_dessinee() or self.m_pos is None:
                return
            pos = self.m_pos
        ferme = (self.m_prise is not None) if ferme is None else ferme
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 45))
        p.drawEllipse(QRectF(pos.x() - taille * 0.36, pos.y() + taille * 0.22, taille * 0.72, taille * 0.22))
        if elle:
            p.setBrush(QColor(255, 150, 200, 90))
            p.drawEllipse(QRectF(pos.x() - taille * 0.55, pos.y() - taille * 0.62, taille * 1.1, taille * 1.1))
        f = QFont()
        f.setPixelSize(taille)
        p.setFont(f)
        p.setPen(QColor("#2e1624"))
        txt = "✊" if ferme else ("🤚" if elle else "✋")
        p.drawText(QRectF(pos.x() - taille, pos.y() - taille * 1.1, taille * 2, taille * 1.6),
                   Qt.AlignmentFlag.AlignCenter, txt)
        p.restore()


CSS = """
QWidget#jeu { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #fff6fa, stop:1 #f1ebff); color: #2e1624; }
QWidget#jeu QLabel { color: #2e1624; }
QPushButton { background: white; border: 1px solid #ecd3df; border-radius: 10px; padding: 7px 12px; color: #2e1624; }
QPushButton:hover { background: #fdf0f5; }
QPushButton:disabled { color: #c9b8c1; background: #f6eef2; }
"""


class Bandeau(QWidget):
    """Le bandeau de fin de partie, posé sur le jeu : gagné / perdu / égalité, et « Rejouer »."""

    def __init__(self, fen):
        super().__init__(fen)
        self.fen = fen
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("bandeau")
        self.setProperty("sans_theme", True)
        self.setStyleSheet("QWidget#bandeau { background: rgba(28, 22, 40, 225); border-radius: 22px; }"
                           "QLabel { color: white; background: transparent; }"
                           "QPushButton { background: white; color: #2e1624; border: none; border-radius: 12px; "
                           "padding: 9px 18px; font-weight: 700; } QPushButton:hover { background: #ffe4ef; }")
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 18, 24, 18)
        self.emo = QLabel()
        self.emo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f = QFont()
        f.setPixelSize(54)
        self.emo.setFont(f)
        v.addWidget(self.emo)
        self.titre = QLabel()
        self.titre.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f = QFont()
        f.setPixelSize(24)
        f.setBold(True)
        self.titre.setFont(f)
        v.addWidget(self.titre)
        self.sous = QLabel()
        self.sous.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sous.setWordWrap(True)
        v.addWidget(self.sous)
        h = QHBoxLayout()
        b = QPushButton("🔄 " + tr("Rejouer"))
        b.clicked.connect(fen._rejouer)
        h.addWidget(b)
        b2 = QPushButton(tr("Voir le jeu"))
        b2.clicked.connect(self.hide)
        h.addWidget(b2)
        v.addLayout(h)
        self.hide()

    def montrer(self, quoi):
        nom = self.fen.comp.char.get("name", "Viki")
        self.emo.setText({"toi": "🏆", "elle": "😺", "nul": "🤝"}[quoi])
        self.titre.setText(tr({"toi": "Tu as gagné !", "elle": "Elle a gagné !", "nul": "Égalité !"}[quoi]))
        t, e, n = self.fen.score
        self.sous.setText(tr("Toi") + f" {t}  ·  {nom} {e}" + (f"  ·  " + tr("Égalités") + f" {n}" if n else ""))
        self.placer()
        self.show()
        self.raise_()

    def montrer_texte(self, emo, titre, sous):
        self.emo.setText(emo)
        self.titre.setText(titre)
        self.sous.setText(sous)
        self.placer()
        self.show()
        self.raise_()

    def placer(self):
        w = min(360, self.fen.width() - 40)
        self.resize(w, 230)
        self.move((self.fen.width() - w) // 2, (self.fen.height() - 230) // 2)


NIVEAUX = ("Facile", "Normal", "Difficile")
RYTHMES = (("🐢", "Tranquille", 1.7), ("🙂", "Normal", 1.0), ("⚡", "Rapide", 0.55))
COULEURS_J = ["#f5c518", "#e0483c", "#3a6fd8", "#55b061"]          # toi, puis les autres
ORDIS = [("Lila", "🦊"), ("Max", "🐻"), ("Nino", "🐼"), ("Zoé", "🐰")]


class JoueursDialog(QWidget):
    """👥 Qui joue ? Toi, Viki, des amis sur ce PC (chacun son tour) ou des petits ordinateurs."""

    def __init__(self, fen):
        super().__init__(fen, Qt.WindowType.Dialog)
        self.fen = fen
        self.setWindowTitle(tr("Joueurs") + " — " + fen.titre_jeu)
        self.setObjectName("jeu")
        self.setStyleSheet(CSS + "QLineEdit, QComboBox { background: white; border: 1px solid #ecd3df; "
                                 "border-radius: 8px; padding: 6px; color: #2e1624; }")
        from PyQt6.QtWidgets import QComboBox, QLineEdit
        self.QComboBox, self.QLineEdit = QComboBox, QLineEdit
        v = QVBoxLayout(self)
        t = QLabel("<b>" + tr("Qui joue ?") + "</b>")
        v.addWidget(t)
        aide = QLabel(tr("Les amis jouent sur ce PC, chacun son tour. Les ordinateurs jouent tout seuls.")
                      + (" " + tr("Ce jeu se joue à deux : choisis ton adversaire.") if fen.MAX_JOUEURS == 2 else ""))
        aide.setWordWrap(True)
        v.addWidget(aide)
        self.lignes_box = QVBoxLayout()
        v.addLayout(self.lignes_box)
        self.lignes = []
        for j in fen.joueurs:
            self._ajouter(j)
        h = QHBoxLayout()
        self.b_plus = QPushButton("➕ " + tr("Ajouter un joueur"))
        self.b_plus.clicked.connect(lambda: self._ajouter(None))
        h.addWidget(self.b_plus)
        h.addStretch(1)
        ok = QPushButton("✅ " + tr("C'est parti !"))
        ok.clicked.connect(self._valider)
        h.addWidget(ok)
        v.addLayout(h)
        self._maj()
        self.resize(460, 120 + 50 * fen.MAX_JOUEURS)

    def _ajouter(self, j):
        n = len(self.lignes)
        if n >= self.fen.MAX_JOUEURS:
            return
        if j is None:
            pris = {l["nom"].text() for l in self.lignes}
            nom, emo = next(((a, b) for a, b in ORDIS if a not in pris), ORDIS[0])
            j = {"nom": nom, "type": "ordi"}
        h = QHBoxLayout()
        pastille = QLabel("●")
        pastille.setStyleSheet(f"color:{COULEURS_J[n % 4]}; font-size:20px;")
        h.addWidget(pastille)
        nom = self.QLineEdit(j.get("nom", ""))
        nom.setMaxLength(16)
        h.addWidget(nom, 1)
        typ = self.QComboBox()
        if n == 0:
            typ.addItem("🙂 " + tr("Toi"), "toi")
        else:
            nv = self.fen.comp.char.get("name", "Viki")
            for lab, val in (("😺 " + nv, "viki"), ("🧑 " + tr("Un ami sur ce PC"), "humain"),
                             ("🤖 " + tr("Ordinateur"), "ordi")):
                typ.addItem(lab, val)
            typ.setCurrentIndex(max(0, typ.findData(j.get("type", "ordi"))))
            typ.currentIndexChanged.connect(lambda _i, t=typ, e=nom: self._type_change(t, e))
        h.addWidget(typ)
        moins = QPushButton("✖")
        moins.setFixedWidth(34)
        moins.setEnabled(n > 0)
        h.addWidget(moins)
        ligne = {"box": h, "nom": nom, "type": typ, "moins": moins, "past": pastille}
        moins.clicked.connect(lambda: self._retirer(ligne))
        self.lignes_box.addLayout(h)
        self.lignes.append(ligne)
        self._maj()

    def _type_change(self, typ, nom):
        t = typ.currentData()
        if t == "viki":
            nom.setText(self.fen.comp.char.get("name", "Viki"))
        elif t == "humain" and nom.text() in [a for a, _ in ORDIS] + [self.fen.comp.char.get("name", "Viki")]:
            nom.setText(tr("Joueur") + f" {self.lignes.index(next(l for l in self.lignes if l['nom'] is nom)) + 1}")
        elif t == "ordi" and not nom.text():
            nom.setText(ORDIS[0][0])

    def _retirer(self, ligne):
        if len(self.lignes) <= max(1, self.fen.MIN_JOUEURS):
            return
        for k in ("nom", "type", "moins", "past"):
            ligne[k].hide()
            ligne[k].setParent(None)
        self.lignes.remove(ligne)
        for i, l in enumerate(self.lignes):
            l["past"].setStyleSheet(f"color:{COULEURS_J[i % 4]}; font-size:20px;")
        self._maj()

    def _maj(self):
        if hasattr(self, "b_plus"):
            self.b_plus.setVisible(len(self.lignes) < self.fen.MAX_JOUEURS)
        for l in self.lignes[1:]:
            l["moins"].setEnabled(len(self.lignes) > max(1, self.fen.MIN_JOUEURS))

    def _valider(self):
        out, viki_vu = [], False
        for i, l in enumerate(self.lignes):
            t = l["type"].currentData()
            if t == "viki":
                if viki_vu:
                    t = "ordi"
                viki_vu = True
            nom = l["nom"].text().strip() or (tr("Toi") if i == 0 else tr("Joueur") + f" {i + 1}")
            out.append({"nom": nom[:16], "type": t})
        self.fen.changer_joueurs(out)
        self.close()

# 🎨 les couleurs des plateaux (le choix est gardé pour chaque jeu)
THEMES_P4 = [
    {"nom": "Classique", "emo": "🔵", "haut": "#5b84ee", "bas": "#2f53b8", "bord": "#243f91", "toi": "#f5c518",
     "elle": "#e0483c", "pied": "#1f3577"},
    {"nom": "Bonbon", "emo": "🍬", "haut": "#ffa8cf", "bas": "#e56fa6", "bord": "#b84a7c", "toi": "#7ad3ff",
     "elle": "#8a5cf6", "pied": "#9c3d6a"},
    {"nom": "Bois", "emo": "🪵", "haut": "#c98f5b", "bas": "#8d5c34", "bord": "#6b4423", "toi": "#f4e4c4",
     "elle": "#3b2418", "pied": "#5a381c"},
    {"nom": "Néon", "emo": "🌌", "haut": "#2d3080", "bas": "#15173d", "bord": "#7c5cf0", "toi": "#3ef0c4",
     "elle": "#ff4fa3", "pied": "#0d0f2a"},
    {"nom": "Océan", "emo": "🌊", "haut": "#47c1d4", "bas": "#1b7488", "bord": "#145565", "toi": "#ffd166",
     "elle": "#ff7b54", "pied": "#0f4552"},
]
THEMES_DAMES = [
    {"nom": "Bois", "emo": "🪵", "clair": ("#f6e7cf", "#ecd8b8"), "fonce": ("#a8714a", "#94603b"), "cadre": "#6b4423",
     "lettres": "#f6e7cf", "toi": "#f7f1e6", "elle": "#d6457f", "veines": True},
    {"nom": "Marbre", "emo": "🏛️", "clair": ("#f7f7f9", "#e6e6ec"), "fonce": ("#8d93a6", "#6c7286"), "cadre": "#3c4050",
     "lettres": "#e6e6ec", "toi": "#ffffff", "elle": "#2b2d3a", "veines": True},
    {"nom": "Menthe", "emo": "🌿", "clair": ("#eef9f1", "#d9f0e0"), "fonce": ("#5fae80", "#3f8a5f"), "cadre": "#2f6a48",
     "lettres": "#eef9f1", "toi": "#fffdf5", "elle": "#e0483c", "veines": False},
    {"nom": "Nuit", "emo": "🌙", "clair": ("#454b80", "#3c4274"), "fonce": ("#1d2042", "#161936"), "cadre": "#0c0e20",
     "lettres": "#a9b0ff", "toi": "#ffe08a", "elle": "#ff5fa8", "veines": False},
    {"nom": "Rose", "emo": "🌸", "clair": ("#fff3f8", "#ffe4f0"), "fonce": ("#ec92bb", "#d6709f"), "cadre": "#a84a78",
     "lettres": "#fff3f8", "toi": "#ffffff", "elle": "#6a3df0", "veines": False},
]
# (les quatre coins : toi, elle, puis les deux autres pour le décor)
THEMES_CHEVAUX = [
    {"nom": "Pastel", "emo": "🍦", "fond": "#fffaf3", "case": "#ffffff", "trait": "#d8cbb8", "texte": "#2e1624",
     "coins": ("#f19a9a", "#f3a6c8", "#a8dcb5", "#f9dc8e"), "toi": "#e0483c", "elle": "#c2387a"},
    {"nom": "Vif", "emo": "🎨", "fond": "#ffffff", "case": "#ffffff", "trait": "#a9b2bd", "texte": "#1f2430",
     "coins": ("#e74c3c", "#3498db", "#2ecc71", "#f1c40f"), "toi": "#c0392b", "elle": "#2471a3"},
    {"nom": "Nuit", "emo": "🌙", "fond": "#1e2140", "case": "#2c3060", "trait": "#454b8a", "texte": "#f3f0ff",
     "coins": ("#ff5f7a", "#5fd0ff", "#7cf2a2", "#ffd166"), "toi": "#ff3d63", "elle": "#2fb5f0"},
    {"nom": "Bois", "emo": "🪵", "fond": "#ead3ae", "case": "#fbf1df", "trait": "#b89870", "texte": "#3b2418",
     "coins": ("#c0583c", "#5a7d9a", "#6e9a5a", "#d6a640"), "toi": "#a8432a", "elle": "#3f6280"},
]
THEMES_MORPION = [
    {"nom": "Pastel", "emo": "🍬", "fond": ("#ffffff", "#f6eefc"), "trait": "#e3d2ee", "x": "#3a6fd8", "o": "#d0457a"},
    {"nom": "Ardoise", "emo": "🖍️", "fond": ("#35594a", "#284638"), "trait": "#ffffff55", "x": "#ffffff", "o": "#ffd166"},
    {"nom": "Cahier", "emo": "📓", "fond": ("#fdf8e8", "#f6efd6"), "trait": "#9db8e8", "x": "#2b4fa8", "o": "#e0483c"},
    {"nom": "Néon", "emo": "🌌", "fond": ("#1c1d3d", "#121330"), "trait": "#3a3d7a", "x": "#3ef0c4", "o": "#ff4fa3"},
]


class _Fenetre(QWidget):
    CLE = ""                    # pour garder les scores et la difficulté de chaque jeu
    A_NIVEAUX = True
    MIN_JOUEURS, MAX_JOUEURS = 2, 2          # 👥 combien de joueurs ce jeu accepte
    A_RYTHME = False                         # 🐢 le rythme des autres joueurs (jeux de cartes)
    THEMES = None               # 🎨 les couleurs possibles du plateau (une liste de dictionnaires)

    @property
    def theme(self):
        k = int((self.comp.cfg.get("jeux_theme") or {}).get(self.cle, 0))
        return self.THEMES[k % len(self.THEMES)] if self.THEMES else {}

    def _changer_theme(self, k):
        self.comp.cfg.setdefault("jeux_theme", {})[self.cle] = int(k)
        self._sauver()
        self._son("carte", 0.3)
        for w in self.findChildren(QWidget):
            w.update()

    def __init__(self, comp, titre):
        super().__init__(None, Qt.WindowType.Window)
        self.comp = comp
        self.titre_jeu = tr(titre)
        self.setObjectName("jeu")
        self.setStyleSheet(CSS)
        self.setWindowTitle(tr(titre) + " — " + comp.char.get("name", "Viki"))
        cle = self.CLE or type(self).__name__.lower()
        self.cle = cle
        self.score = list((comp.cfg.get("jeux_scores") or {}).get(cle, [0, 0, 0]))
        self.force = int((comp.cfg.get("jeux_niveau") or {}).get(cle, 1))
        self.rythme = int((comp.cfg.get("jeux_rythme") or {}).get(cle, 0))
        self.joueurs = self._charger_joueurs()
        self.info = QLabel()
        self.info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.info.setWordWrap(True)
        self.bandeau = None

    # ---- 👥 les joueurs
    def _joueurs_defaut(self):
        moi = {"nom": self.comp.cfg.get("prenom") or tr("Toi"), "type": "toi"}
        return [moi] if self.MIN_JOUEURS == 1 and self.MAX_JOUEURS >= 1 and getattr(self, "SOLO", False) else \
            [moi, {"nom": self.comp.char.get("name", "Viki"), "type": "viki"}]

    def _charger_joueurs(self):
        js = (self.comp.cfg.get("jeux_joueurs") or {}).get(self.cle)
        if not isinstance(js, list) or not js or not (self.MIN_JOUEURS <= len(js) <= self.MAX_JOUEURS):
            return self._joueurs_defaut()
        js = [dict(j) for j in js if isinstance(j, dict)][:self.MAX_JOUEURS]
        js[0]["type"] = "toi"
        for j in js:
            if j.get("type") == "viki":
                j["nom"] = self.comp.char.get("name", "Viki")
        return js

    def changer_joueurs(self, js):
        self.joueurs = js
        self.comp.cfg.setdefault("jeux_joueurs", {})[self.cle] = js
        self._sauver()
        self._maj_bouton_joueurs()
        if self.bandeau is not None:
            self.bandeau.hide()
        self.nouvelle()

    def classique(self):
        """Toi contre Viki (ou toi tout seul) : la partie de toujours, avec ses scores à elle."""
        return [j["type"] for j in self.joueurs] in (["toi", "viki"], ["toi"])

    def nom_j(self, i):
        return self.joueurs[i]["nom"] if 0 <= i < len(self.joueurs) else "?"

    def humain(self, i):
        return 0 <= i < len(self.joueurs) and self.joueurs[i]["type"] in ("toi", "humain")

    def est_viki(self, i):
        return 0 <= i < len(self.joueurs) and self.joueurs[i]["type"] == "viki"

    def emo_j(self, i):
        t = self.joueurs[i]["type"]
        if t == "viki":
            return "😺"
        if t == "ordi":
            return dict(ORDIS).get(self.joueurs[i]["nom"], "🤖")
        return "🙂" if t == "toi" else "🧑"

    def delai(self, a, b):
        """Un délai (ms) pour les autres joueurs, selon le rythme choisi."""
        k = RYTHMES[self.rythme % 3][2] if self.A_RYTHME else 1.0
        return int(random.randint(a, b) * k)

    def _maj_bouton_joueurs(self):
        if hasattr(self, "b_joueurs"):
            self.b_joueurs.setText(f"👥 {len(self.joueurs)}")
            self.b_joueurs.setToolTip(tr("Joueurs") + " : " + ", ".join(self.nom_j(i) for i in range(len(self.joueurs))))

    def ouvrir_joueurs(self):
        self._dlg_joueurs = JoueursDialog(self)
        self._dlg_joueurs.show()

    def _changer_rythme(self, k):
        self.rythme = int(k)
        self.comp.cfg.setdefault("jeux_rythme", {})[self.cle] = self.rythme
        self._sauver()

    # ---- l'en-tête : titre, scores, difficulté, et la phrase du moment
    def _entete(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 4)
        v.setSpacing(4)
        h = QHBoxLayout()
        t = QLabel(self.titre_jeu)
        f = t.font()
        f.setPointSize(f.pointSize() + 5)
        f.setBold(True)
        t.setFont(f)
        h.addWidget(t)
        h.addStretch(1)
        self.l_scores = QLabel()
        self.l_scores.setProperty("sans_theme", True)
        self.l_scores.setStyleSheet("background:#2e1624; color:white; border-radius:12px; padding:4px 12px; "
                                    "font-weight:700;")
        h.addWidget(self.l_scores)
        if self.MAX_JOUEURS > 1:
            self.b_joueurs = QPushButton()
            self.b_joueurs.clicked.connect(self.ouvrir_joueurs)
            self._maj_bouton_joueurs()
            h.addWidget(self.b_joueurs)
        if self.A_RYTHME:
            from PyQt6.QtWidgets import QComboBox
            self.c_rythme = QComboBox()
            self.c_rythme.setToolTip(tr("Le rythme des autres joueurs : le temps de bien voir les cartes"))
            for emo, nom, _k in RYTHMES:
                self.c_rythme.addItem(emo + " " + tr(nom))
            self.c_rythme.setCurrentIndex(self.rythme % 3)
            self.c_rythme.currentIndexChanged.connect(self._changer_rythme)
            h.addWidget(self.c_rythme)
        if self.THEMES:
            from PyQt6.QtWidgets import QComboBox
            self.c_theme_pl = QComboBox()
            self.c_theme_pl.setToolTip(tr("Couleurs du plateau"))
            for th in self.THEMES:
                self.c_theme_pl.addItem(th["emo"] + " " + tr(th["nom"]))
            self.c_theme_pl.setCurrentIndex(int((self.comp.cfg.get("jeux_theme") or {}).get(self.cle, 0))
                                            % len(self.THEMES))
            self.c_theme_pl.currentIndexChanged.connect(self._changer_theme)
            self.c_theme_pl.setMinimumWidth(128)
            h.addWidget(self.c_theme_pl)
        if self.A_NIVEAUX:
            from PyQt6.QtWidgets import QComboBox
            self.c_niveau = QComboBox()
            for k, n in enumerate(NIVEAUX):
                self.c_niveau.addItem(("🌱 ", "⭐ ", "🔥 ")[k] + tr(n), k)
            self.c_niveau.setCurrentIndex(self.force)
            self.c_niveau.setMinimumWidth(130)
            self.c_niveau.currentIndexChanged.connect(self._changer_niveau)
            h.addWidget(self.c_niveau)
        v.addLayout(h)
        v.addWidget(self.info)
        self._maj_scores()
        return w

    def _maj_scores(self):
        if hasattr(self, "l_scores") and not self.classique():
            v = (self.comp.cfg.get("jeux_victoires") or {}).get(self.cle, {})
            court = len(self.joueurs) > 2
            self.l_scores.setText(("🏆 " if court else "") + " · ".join(
                f"{self.nom_j(i)[:7] if court else self.nom_j(i)} {v.get(self.nom_j(i), 0)}"
                for i in range(len(self.joueurs))))
            self.l_scores.setToolTip(tr("Victoires") + " : " + ", ".join(
                f"{self.nom_j(i)} {v.get(self.nom_j(i), 0)}" for i in range(len(self.joueurs))))
            return
        if hasattr(self, "l_scores"):
            t, e, n = self.score
            self.l_scores.setText(f"{tr('Toi')} {t} · {self.comp.char.get('name', 'Viki')} {e}"
                                  + (f" · = {n}" if n else ""))

    def _changer_niveau(self, k):
        self.force = int(k)
        self.comp.cfg.setdefault("jeux_niveau", {})[self.cle] = self.force
        self._sauver()
        self._niveau()
        self._live("niveau")

    def _niveau(self):
        """À redéfinir : la difficulté a changé (self.force : 0 facile, 1 normal, 2 difficile)."""

    def _sauver(self):
        f = getattr(self.comp, "sauver_cfg", None)
        if f:
            f()

    # ---- la barre du bas : indice, annuler, nouvelle partie (+ des boutons à soi)
    def _barre(self, lay, autres=()):
        h = QHBoxLayout()
        for b in autres:
            h.addWidget(b)
        if hasattr(self, "indice"):
            bi = QPushButton("💡 " + tr("Indice"))
            bi.setToolTip(tr("Je te montre un bon coup"))
            bi.clicked.connect(self.indice)
            h.addWidget(bi)
        if hasattr(self, "annuler"):
            ba = QPushButton("↶ " + tr("Annuler"))
            ba.setToolTip(tr("Annuler mon dernier coup"))
            ba.clicked.connect(self.annuler)
            h.addWidget(ba)
        h.addStretch(1)
        bn = QPushButton("🔄 " + tr("Nouvelle partie"))
        bn.clicked.connect(self._rejouer)
        h.addWidget(bn)
        lay.addLayout(h)
        return h

    def _rejouer(self):
        if self.bandeau is not None:
            self.bandeau.hide()
        self.nouvelle()

    def _info(self, extra=""):
        self.info.setText(tr(extra) if extra else "")
        self._maj_scores()

    def _live(self, evt):
        f = getattr(self.comp, "game_live", None)
        if f:
            try:
                f(evt, self)
            except Exception:
                pass

    def _son(self, nom, volume=0.7):
        f = getattr(self.comp, "son", None)
        if f:
            f(nom, volume)

    def showEvent(self, e):
        super().showEvent(e)
        self._live("ouvre")

    def closeEvent(self, e):
        self._live("ferme")
        super().closeEvent(e)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.bandeau is not None and self.bandeau.isVisible():
            self.bandeau.placer()

    def fin_joueurs(self, gagnants):
        """La fin, à plusieurs : gagnants = liste d'indices de joueurs ([] : personne / égalité)."""
        gagnants = sorted(set(gagnants))
        if self.classique():
            if len(self.joueurs) == 1:
                return self._fin("toi" if gagnants == [0] else "elle")
            return self._fin("nul" if len(gagnants) != 1 else "toi" if gagnants[0] == 0 else "elle")
        vic = self.comp.cfg.setdefault("jeux_victoires", {}).setdefault(self.cle, {})
        if len(gagnants) == 1:
            nom = self.nom_j(gagnants[0])
            vic[nom] = vic.get(nom, 0) + 1
        self._sauver()
        noms = " & ".join(self.nom_j(i) for i in gagnants)
        if not gagnants:
            titre, emo = tr("Égalité !"), "🤝"
        elif len(gagnants) > 1:
            titre, emo = tr("Égalité :") + f" {noms}", "🤝"
        elif gagnants[0] == 0:
            titre, emo = tr("Tu as gagné !"), "🏆"
        else:
            titre = tr(f"{noms} a gagné !")
            emo = self.emo_j(gagnants[0]) if not self.humain(gagnants[0]) else "🏆"
        viki = next((i for i in range(len(self.joueurs)) if self.est_viki(i)), None)
        if viki is not None:
            self.comp.game_event("gagne" if gagnants == [viki] else "perdu" if gagnants else "nul")
        self._info(titre)
        if self.bandeau is None:
            self.bandeau = Bandeau(self)
        sous = " · ".join(f"{self.nom_j(i)} {vic.get(self.nom_j(i), 0)}" for i in range(len(self.joueurs)))
        QTimer.singleShot(900, lambda: self.bandeau.montrer_texte(emo, titre, sous))
        if any(self.humain(i) for i in gagnants) and hasattr(self.comp, "confetti"):
            QTimer.singleShot(300, lambda: self.comp.confetti(4))
        if any(self.humain(i) for i in gagnants) and hasattr(self.comp, "stat"):
            self.comp.stat("victoires")
        if any(self.humain(i) for i in gagnants) and hasattr(self.comp, "souvenir"):   # 📸 pour l'album
            QTimer.singleShot(1400, lambda: self.comp.souvenir(f"{titre} — {self.titre_jeu}", self, "🏆"))

    def _fin(self, quoi):
        """quoi : « toi », « elle » ou « nul »."""
        k = {"toi": 0, "elle": 1, "nul": 2}[quoi]
        self.score[k] += 1
        self.comp.cfg.setdefault("jeux_scores", {})[self.cle] = self.score
        self._sauver()
        self.comp.game_event({"toi": "perdu", "elle": "gagne", "nul": "nul"}[quoi])
        self._info({"toi": "Tu as gagné !", "elle": "Elle a gagné !", "nul": "Égalité !"}[quoi])
        if self.bandeau is None:
            self.bandeau = Bandeau(self)
        QTimer.singleShot(900, lambda: self.bandeau.montrer(quoi))
        if quoi == "toi" and hasattr(self.comp, "confetti"):
            QTimer.singleShot(300, lambda: self.comp.confetti(4))
        if quoi == "toi" and hasattr(self.comp, "stat"):
            self.comp.stat("victoires")
        if quoi == "toi" and hasattr(self.comp, "souvenir") and len(self.joueurs) > 1:   # 📸 pour l'album
            nom = self.comp.char.get("name", "Viki")
            QTimer.singleShot(1400, lambda: self.comp.souvenir(f"Victoire contre {nom} — {self.titre_jeu}", self, "🏆"))


# ------------------------------------------------------------------ puissance 4
class Plateau(_Main, QWidget):
    L, H = 7, 6
    COUL = {1: "#f5c518", 2: "#e0483c"}

    def __init__(self, jeu):
        super().__init__()
        self.jeu = jeu
        self.setMinimumSize(440, 400)
        self.survol = -1
        self.setMouseTracking(True)
        self.anim = None                     # (ligne, colonne, valeur, début) : le jeton qui tombe
        self.indice = None                   # (colonne, début) : la colonne conseillée
        self.t0 = time.monotonic()
        self.horloge = QTimer(self, interval=16, timeout=self._tick)
        self.horloge.start()
        self.lacher_y = None                 # (lâché à la main : le jeton tombe d'où on l'a lâché)
        self._main_init()

    def tomber(self, lig, col, v):
        c, _x0, y0 = self._geo()
        y_dep = y0 - c
        if self.lacher_y is not None:
            y_dep = min(self.lacher_y - c / 2, y0 + lig * c)
        self.lacher_y = None
        self.anim = (lig, col, v, time.monotonic(), y_dep)
        self.jeu._son("chute", 0.6)

    def _tick(self):
        if self.isVisible() and (self.anim or self.jeu.ligne or self.indice):
            self.update()

    def _geo(self):
        c = min((self.width() - 16) / self.L, self.height() / (self.H + 1.05))
        x0 = (self.width() - c * self.L) / 2
        return c, x0, c * 0.7

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c, x0, y0 = self._geo()
        t = time.monotonic() - self.t0
        if self.indice and time.monotonic() - self.indice[1] < 3:
            a = int(60 + 50 * math.sin(t * 8))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 214, 102, a))
            p.drawRoundedRect(QRectF(x0 + self.indice[0] * c + 4, 0, c - 8, y0 + c * self.H), 14, 14)
        tient = self.m_prise is not None and self.m_bouge
        mien = self.jeu.theme["elle" if self.jeu.son_tour else "toi"]
        if self.survol >= 0 and self.jeu.peut_jouer():
            if tient:                        # la colonne visée s'éclaire
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 40))
                p.drawRoundedRect(QRectF(x0 + self.survol * c + 4, 0, c - 8, y0 + c * self.H), 14, 14)
            else:
                bille(p, QRectF(x0 + self.survol * c + c * 0.14, c * 0.04, c * 0.72, c * 0.6), mien, 0.6)
        en_chute = None
        if self.anim:
            lig, col, v, d, y_dep = self.anim
            k = (time.monotonic() - d) / (0.16 + 0.06 * lig)
            if k >= 1:
                self.anim = None
            else:
                en_chute = (lig, col, v, k * k, y_dep, k)
        # les jetons (derrière le plateau, vus à travers les trous)
        for col in range(self.L):
            for lig in range(self.H):
                v = self.jeu.grille[lig][col]
                if not v or (en_chute and (lig, col) == en_chute[:2]):
                    continue
                r = QRectF(x0 + col * c + c * 0.1, y0 + lig * c + c * 0.1, c * 0.8, c * 0.8)
                bille(p, r, self.jeu.theme["toi" if v == 1 else "elle"])
                if (lig, col) in self.jeu.ligne:
                    a = int(140 + 110 * math.sin(t * 6))
                    p.setPen(QPen(QColor(255, 255, 255, a), 4))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(r.adjusted(-3, -3, 3, 3))
        if en_chute:
            lig, col, v, k, y_dep, k_lin = en_chute
            y = y_dep + (y0 + lig * c - y_dep) * k
            bille(p, QRectF(x0 + col * c + c * 0.1, y + c * 0.1, c * 0.8, c * 0.8), self.jeu.theme["toi" if v == 1 else "elle"])
        # le plateau, percé de trous, sur ses deux pieds
        from PyQt6.QtGui import QPainterPath
        th = self.jeu.theme
        bas = y0 + c * self.H
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawEllipse(QRectF(x0 - c * 0.3, bas + c * 0.18, c * (self.L + 0.6), c * 0.22))   # (l'ombre sur la table)
        for px in (x0 - c * 0.12, x0 + c * self.L - c * 0.38):
            pied = QPainterPath(QPointF(px, bas - c * 0.4))
            pied.lineTo(QPointF(px + c * 0.5, bas - c * 0.4))
            pied.lineTo(QPointF(px + c * 0.62, bas + c * 0.3))
            pied.lineTo(QPointF(px - c * 0.12, bas + c * 0.3))
            pied.closeSubpath()
            p.setBrush(QColor(th["pied"]))
            p.drawPath(pied)
        plateau = QPainterPath()
        plateau.addRoundedRect(QRectF(x0, y0, c * self.L, c * self.H), 18, 18)
        for col in range(self.L):
            for lig in range(self.H):
                plateau.addEllipse(QRectF(x0 + col * c + c * 0.1, y0 + lig * c + c * 0.1, c * 0.8, c * 0.8))
        g = QLinearGradient(0, y0, 0, bas)
        g.setColorAt(0, QColor(th["haut"]))
        g.setColorAt(1, QColor(th["bas"]))
        p.setPen(QPen(QColor(th["bord"]), 2.5))
        p.setBrush(g)
        p.drawPath(plateau)
        reflet = QLinearGradient(0, y0, 0, y0 + c * 1.2)                 # un reflet sur le haut
        reflet.setColorAt(0, QColor(255, 255, 255, 70))
        reflet.setColorAt(1, QColor(255, 255, 255, 0))
        p.save()
        p.setClipPath(plateau)
        p.fillRect(QRectF(x0, y0, c * self.L, c * 1.2), reflet)
        p.restore()
        for col in range(self.L):                                         # le creux de chaque trou
            for lig in range(self.H):
                r = QRectF(x0 + col * c + c * 0.1, y0 + lig * c + c * 0.1, c * 0.8, c * 0.8)
                p.setPen(QPen(QColor(0, 0, 0, 70), c * 0.05))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawArc(r.adjusted(1, 1, -1, -1), 30 * 16, 120 * 16)
                p.setPen(QPen(QColor(255, 255, 255, 60), c * 0.035))
                p.drawArc(r.adjusted(1, 1, -1, -1), 210 * 16, 120 * 16)
        if en_chute and en_chute[2] == 2 and en_chute[5] < 0.6 and not self.jeu.humain(1):   # la main de Viki
            p.setOpacity(1 - en_chute[5] / 0.6)
            self.dessiner_main(p, QPointF(x0 + en_chute[1] * c + c / 2, en_chute[4] + c * 0.3), ferme=False,
                               elle=True, taille=int(c * 0.6))
            p.setOpacity(1)
        if tient and self.m_pos is not None:                       # le jeton qu'on promène
            bille(p, QRectF(self.m_pos.x() - c * 0.4, self.m_pos.y() - c * 0.4, c * 0.8, c * 0.8), mien)
        self.dessiner_main(p)

    def _col(self, x):
        c, x0, _y = self._geo()
        k = int((x - x0) // c)
        return k if 0 <= k < self.L else -1

    def mouseMoveEvent(self, e):
        self.survol = self._col(e.position().x())
        self.m_bouger(e.position(), survol=self.survol >= 0)

    def mousePressEvent(self, e):
        if not self.jeu.peut_jouer() or self.anim:
            return
        self.m_prendre("jeton", e.position())

    def mouseReleaseEvent(self, e):
        quoi, bouge = self.m_lacher()
        if quoi is None:
            return
        k = self._col(e.position().x())
        if k >= 0:
            if bouge:
                self.lacher_y = e.position().y()
            self.jeu.jouer(k)
            self.lacher_y = None
        elif bouge:
            c, x0, _y0 = self._geo()
            col = max(0, min(self.L - 1, self.survol if self.survol >= 0 else 3))
            coul = self.jeu.theme["elle" if self.jeu.son_tour else "toi"]
            self.m_renvoyer(lambda p, q: bille(p, QRectF(q.x() - c * 0.4, q.y() - c * 0.4, c * 0.8, c * 0.8), coul),
                            e.position(), QPointF(x0 + col * c + c / 2, c * 0.34))


class Puissance4(_Fenetre):
    """Toi en jaune, elle en rouge. Elle réfléchit quelques coups à l'avance (et se trompe parfois)."""
    THEMES = THEMES_P4

    def __init__(self, comp):
        super().__init__(comp, "Puissance 4")
        self.resize(520, 560)
        lay = QVBoxLayout(self)
        lay.addWidget(self._entete())
        self.plateau = Plateau(self)
        lay.addWidget(self.plateau, 1)
        self.niveau = 0.7
        self._barre(lay)
        self.toi_commence = True
        self._niveau()
        self.nouvelle()

    def _niveau(self):
        self.niveau, self.prof = ((0.35, 2), (0.75, 4), (0.97, 5))[self.force]

    def indice(self):
        if self.fini or self.son_tour:
            return
        _s, col = self._minimax([r[:] for r in self.grille], 4, -10 ** 9, 10 ** 9, False)
        if col is None:
            return
        self.plateau.indice = (col, time.monotonic())
        self._info("💡 " + tr("Essaie cette colonne !"))
        self._son("bon", 0.3)

    def annuler(self):
        if self.son_tour or not self.historique:
            return
        self.grille = self.historique.pop()
        self.fini, self.ligne = False, []
        if self.bandeau is not None:
            self.bandeau.hide()
        self._info("Coup annulé. À toi !")
        self._son("carte", 0.4)
        self.plateau.update()

    def nouvelle(self):
        self.grille = [[0] * 7 for _ in range(6)]
        self.fini = False
        self.historique = []
        self.ligne = []
        self.son_tour = not self.toi_commence
        self.toi_commence = not self.toi_commence
        if self.son_tour and self.humain(1):
            self._info(tr(f"{self.nom_j(1)} commence !"))
        else:
            self._info("✋ Prends ton jeton et lâche-le au-dessus d'une colonne (ou clique dessus)." if not self.son_tour
                       else "Elle commence !")
        self.plateau.update()
        if self.son_tour and not self.humain(1):
            QTimer.singleShot(500, self._elle)

    @staticmethod
    def _poser(g, col, v):
        for lig in range(5, -1, -1):
            if g[lig][col] == 0:
                g[lig][col] = v
                return lig
        return -1

    @staticmethod
    def _gagnant(g):
        for lig in range(6):
            for col in range(7):
                v = g[lig][col]
                if not v:
                    continue
                for dl, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
                    cases = [(lig + i * dl, col + i * dc) for i in range(4)]
                    if all(0 <= a < 6 and 0 <= b < 7 and g[a][b] == v for a, b in cases):
                        return v, cases
        if all(g[0][c] for c in range(7)):
            return 3, []
        return 0, []

    def _menace(self, v):
        """Le joueur v gagnerait-il au prochain coup ?"""
        for c in range(7):
            if self.grille[0][c] == 0:
                g = [r[:] for r in self.grille]
                self._poser(g, c, v)
                if self._gagnant(g)[0] == v:
                    return True
        return False

    def peut_jouer(self):
        """C'est à un humain de jouer (toi, ou l'ami assis à côté de toi) ?"""
        return not self.fini and (not self.son_tour or self.humain(1))

    def jouer(self, col):
        if not self.peut_jouer() or self.grille[0][col]:
            return
        v = 2 if self.son_tour else 1
        self.historique.append([r[:] for r in self.grille])
        self.plateau.indice = None
        self.plateau.tomber(self._poser(self.grille, col, v), col, v)
        self.plateau.update()
        if self._verif():
            return
        if v == 2:                                     # l'ami a joué : à toi
            self.son_tour = False
            self._info(tr("À toi !") + f" ({self.nom_j(0)})")
            return
        self.son_tour = True
        if self.humain(1):
            self._info(tr(f"À {self.nom_j(1)} de jouer !"))
            return
        self._info("À elle de jouer…")
        self._live("menace_toi" if self._menace(1) else "reflechit")
        QTimer.singleShot(random.randint(900, 1500), self._elle)

    def _score(self, g):
        """Évaluation simple : alignements de 2 et 3 avec des cases libres."""
        s = 0
        for lig in range(6):
            for col in range(7):
                for dl, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
                    cases = [(lig + i * dl, col + i * dc) for i in range(4)]
                    if not all(0 <= a < 6 and 0 <= b < 7 for a, b in cases):
                        continue
                    vals = [g[a][b] for a, b in cases]
                    if 1 in vals and 2 in vals:
                        continue
                    n2, n1 = vals.count(2), vals.count(1)
                    s += {2: 2, 3: 10}.get(n2, 0) - {2: 2, 3: 12}.get(n1, 0)
        s += sum(3 for lig in range(6) if g[lig][3] == 2)
        return s

    def _minimax(self, g, prof, a, b, elle):
        v, _ = self._gagnant(g)
        if v == 2:
            return 10000 + prof, None
        if v == 1:
            return -10000 - prof, None
        if v == 3 or prof == 0:
            return self._score(g), None
        cols = [c for c in (3, 2, 4, 1, 5, 0, 6) if g[0][c] == 0]
        meilleur = None
        if elle:
            best = -10 ** 9
            for c in cols:
                h = [r[:] for r in g]
                self._poser(h, c, 2)
                s, _ = self._minimax(h, prof - 1, a, b, False)
                if s > best:
                    best, meilleur = s, c
                a = max(a, s)
                if a >= b:
                    break
        else:
            best = 10 ** 9
            for c in cols:
                h = [r[:] for r in g]
                self._poser(h, c, 1)
                s, _ = self._minimax(h, prof - 1, a, b, True)
                if s < best:
                    best, meilleur = s, c
                b = min(b, s)
                if a >= b:
                    break
        return best, meilleur

    def _elle(self):
        if self.fini:
            return
        libres = [c for c in range(7) if self.grille[0][c] == 0]
        if random.random() < self.niveau:
            _s, col = self._minimax([r[:] for r in self.grille], self.prof, -10 ** 9, 10 ** 9, True)
        else:
            col = random.choice(libres)
        if col is None:
            col = random.choice(libres)
        self.plateau.tomber(self._poser(self.grille, col, 2), col, 2)
        self.son_tour = False
        self.plateau.update()
        if not self._verif():
            self._info("Clique sur une colonne pour jouer.")
            self._live("menace_elle" if self._menace(2) else "joue_elle")

    def _verif(self):
        v, cases = self._gagnant(self.grille)
        if not v:
            return False
        self.fini = True
        self.ligne = cases
        self.fin_joueurs([0] if v == 1 else [1] if v == 2 else [])
        self.plateau.update()
        return True


# ------------------------------------------------------------------ pendu
MOTS = {
    "fr": ["chocolat", "papillon", "montagne", "bibliotheque", "ordinateur", "girafe", "fromage", "voyage", "musique",
           "jardin", "dragon", "etoile", "nuage", "pirate", "cerise", "vacances", "tortue", "chateau", "fusee",
           "crayon", "licorne", "pingouin", "boulangerie", "arcenciel", "telephone", "piscine", "citrouille", "cactus",
           "aventure", "lumiere"],
    "en": ["chocolate", "butterfly", "mountain", "library", "computer", "giraffe", "cheese", "journey", "music",
           "garden", "dragon", "star", "cloud", "pirate", "cherry", "holiday", "turtle", "castle", "rocket", "pencil",
           "unicorn", "penguin", "bakery", "rainbow", "telephone", "pumpkin", "cactus", "adventure", "light",
           "window"],
    "es": ["chocolate", "mariposa", "montana", "biblioteca", "ordenador", "jirafa", "queso", "viaje", "musica",
           "jardin", "dragon", "estrella", "nube", "pirata", "cereza", "vacaciones", "tortuga", "castillo", "cohete",
           "lapiz", "unicornio", "pinguino", "panaderia", "arcoiris", "telefono", "calabaza", "aventura", "ventana"],
    "ru": ["шоколад", "бабочка", "гора", "библиотека", "компьютер", "жираф", "сыр", "путешествие", "музыка", "сад",
           "дракон", "звезда", "облако", "пират", "вишня", "каникулы", "черепаха", "замок", "ракета", "карандаш",
           "единорог", "пингвин", "радуга", "телефон", "тыква", "кактус", "приключение", "окно"],
}
THEMES = {
    "fr": {"Animaux": ["elephant", "girafe", "kangourou", "dauphin", "crocodile", "papillon", "hibou", "tortue", "pingouin",
                       "renard", "ecureuil", "hippopotame", "chameau", "panthere", "koala"],
           "Nourriture": ["chocolat", "fromage", "spaghetti", "croissant", "pasteque", "tartine", "omelette", "framboise",
                          "baguette", "pizza", "crepe", "brioche", "ananas", "carotte", "confiture"],
           "Maison": ["fenetre", "escalier", "canape", "frigo", "oreiller", "baignoire", "lampe", "tiroir", "placard",
                      "couverture", "rideau", "cuisine", "garage", "balcon", "etagere"],
           "Nature": ["montagne", "cascade", "foret", "volcan", "riviere", "nuage", "tonnerre", "arcenciel", "desert",
                      "glacier", "prairie", "falaise", "ocean", "tournesol", "champignon"],
           "Jeux vidéo": ["manette", "console", "niveau", "boss", "pixel", "joystick", "sauvegarde", "aventure",
                          "plateforme", "multijoueur", "quete", "inventaire", "combo", "personnage", "partie"]},
    "en": {"Animals": ["elephant", "giraffe", "kangaroo", "dolphin", "crocodile", "butterfly", "owl", "turtle", "penguin",
                       "fox", "squirrel", "hippo", "camel", "panther", "koala"],
           "Food": ["chocolate", "cheese", "spaghetti", "croissant", "watermelon", "pancake", "omelette", "raspberry",
                    "sandwich", "pizza", "cookie", "muffin", "pineapple", "carrot", "honey"],
           "Home": ["window", "staircase", "sofa", "fridge", "pillow", "bathtub", "lamp", "drawer", "cupboard",
                    "blanket", "curtain", "kitchen", "garage", "balcony", "shelf"],
           "Nature": ["mountain", "waterfall", "forest", "volcano", "river", "cloud", "thunder", "rainbow", "desert",
                      "glacier", "meadow", "cliff", "ocean", "sunflower", "mushroom"],
           "Video games": ["controller", "console", "level", "boss", "pixel", "joystick", "savegame", "adventure",
                           "platformer", "multiplayer", "quest", "inventory", "combo", "character", "arcade"]},
}
ALPHA = {"fr": "abcdefghijklmnopqrstuvwxyz", "en": "abcdefghijklmnopqrstuvwxyz", "es": "abcdefghijklmnopqrstuvwxyz",
         "ru": "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"}


FREQ_LETTRES = {"fr": "esaitnrulodcpmvqfbghjxyzwk", "en": "etaoinshrdlcumwfgypbvkjxqz",
                "es": "eaosrnidltcmupbgvyqhfzjxkw", "ru": "оеаинтсрвлкмдпуяыьгзбчйхжшюцщэфъё"}


class Pendu(_Fenetre):
    ESSAIS = 7
    SOLO = True
    MIN_JOUEURS, MAX_JOUEURS = 1, 4

    def __init__(self, comp):
        super().__init__(comp, "Pendu")
        self.resize(560, 520)
        lay = QVBoxLayout(self)
        lay.addWidget(self._entete())
        self.dessin = QLabel()
        self.dessin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.dessin.setMinimumHeight(196)
        lay.addWidget(self.dessin)
        self.mot_l = QLabel()
        f = QFont()
        f.setPointSize(26)
        f.setBold(True)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 6)
        self.mot_l.setFont(f)
        self.mot_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.mot_l)
        self.g = QGridLayout()
        lay.addLayout(self.g)
        self.langue = lang() if lang() in MOTS else "en"
        from PyQt6.QtWidgets import QComboBox
        self.c_theme = QComboBox()
        self.c_theme.addItem("🎲 " + tr("Mélange"), "")
        for t in THEMES.get(self.langue, {}):
            self.c_theme.addItem(tr(t), t)
        self.c_theme.currentIndexChanged.connect(lambda _i: self._rejouer())
        self._barre(lay, [self.c_theme])
        self.vus = []
        self.boutons = {}
        for i, ch in enumerate(ALPHA[self.langue]):
            bt = QPushButton(ch.upper())
            bt.setFixedSize(38, 34)
            bt.clicked.connect(lambda _=False, c=ch: self.lettre(c))
            self.g.addWidget(bt, i // 11, i % 11)
            self.boutons[ch] = bt
        self.nouvelle()

    def keyPressEvent(self, e):
        t = e.text().lower()
        if t in self.boutons:
            self.lettre(t)

    def _multi(self):
        return len(self.joueurs) > 1

    def _qui(self):
        """Le tableau des points et à qui c'est (à plusieurs)."""
        if not self._multi():
            return
        sc = "  ·  ".join(f"{self.emo_j(i)} {self.nom_j(i)} {self.points[i]}" for i in range(len(self.joueurs)))
        qui = tr("À toi : choisis une lettre !") if self.tour == 0 else tr(f"À {self.nom_j(self.tour)} de jouer !")
        self.info.setText(sc + "\n" + qui)

    def _robot(self):
        """Un ordinateur (ou Viki) choisit sa lettre : les plus fréquentes d'abord, plus ou moins bien."""
        if self.fini or self.humain(self.tour):
            return
        libres = [c for c in ALPHA[self.langue] if c in self.boutons and self.boutons[c].isEnabled()]
        if not libres:
            return
        ordre = [c for c in FREQ_LETTRES.get(self.langue, ALPHA[self.langue]) if c in libres] + \
            [c for c in libres if c not in FREQ_LETTRES.get(self.langue, "")]
        c = ordre[0] if random.random() < (0.45, 0.7, 0.9)[self.force] else random.choice(libres)
        self.lettre(c, robot=True)

    def _niveau(self):
        self.ESSAIS = (9, 7, 5)[self.force]
        self.nouvelle()

    def indice(self):
        """Une lettre offerte… contre une vie."""
        if self.fini or (self._multi() and not self.humain(self.tour)):
            return
        manque = [c for c in ALPHA[self.langue] if c in self.boutons and self.boutons[c].isEnabled()
                  and any(ch == c for ch in self.mot)]
        if not manque:
            return
        if self.erreurs >= self.ESSAIS - 1:
            return self._info("Plus assez de vies pour un indice !")
        self.erreurs += 1
        self._info("💡 " + tr("Je t'offre une lettre… contre une vie !"))
        self.lettre(random.choice(manque))

    def nouvelle(self):
        self.ESSAIS = (9, 7, 5)[self.force]
        theme = self.c_theme.currentData() if hasattr(self, "c_theme") else ""
        mots = THEMES.get(self.langue, {}).get(theme) or MOTS[self.langue]
        reste = [m for m in mots if m not in self.vus] or mots
        self.mot = random.choice(reste)
        self.vus.append(self.mot)
        self.trouvees, self.erreurs, self.fini = set(), 0, False
        self.tour, self.points = 0, [0] * len(self.joueurs)
        if self._multi():
            self.ESSAIS += 2 * (len(self.joueurs) - 1)           # (à plusieurs : un peu plus de vies)
        for b in self.boutons.values():
            b.setEnabled(True)
            b.setStyleSheet("QPushButton { border-radius: 8px; font-weight: 700; }")
        self._maj()
        self.info.setText((tr("Thème :") + " " + tr(theme) + " · ") * bool(theme) + tr("Devine le mot, lettre par lettre !")
                          + " " + tr(f"({len(self.mot)} lettres)"))
        self._maj_scores()
        self._qui()

    def _maj(self):
        self.mot_l.setText(" ".join(c.upper() if c in self.trouvees or self.fini else "_" for c in self.mot))
        self.dessin.setPixmap(self._potence())

    def _potence(self):
        from PyQt6.QtGui import QPixmap
        pm = QPixmap(260, 190)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QLinearGradient(0, 0, 0, 190)
        g.setColorAt(0, QColor("#bfe6ff"))
        g.setColorAt(1, QColor("#fff3e0"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(0, 0, 260, 190), 18, 18)
        p.setBrush(QColor("#8fd18f"))
        p.drawRoundedRect(QRectF(0, 160, 260, 30), 0, 0)
        p.setBrush(QColor("#ffd166"))
        p.drawEllipse(QPointF(222, 34), 16, 16)
        p.setPen(QPen(QColor("#8a5a3c"), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(40, 166, 140, 166)
        p.drawLine(70, 166, 70, 20)
        p.drawLine(70, 20, 160, 20)
        p.drawLine(70, 50, 100, 20)
        p.setPen(QPen(QColor("#b08968"), 2))
        p.drawLine(160, 20, 160, 42)
        p.setPen(QPen(QColor("#2e1624"), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        e = math.ceil(self.erreurs * 7 / self.ESSAIS) if self.erreurs else 0
        if e > 0:
            p.setBrush(QColor("#ffe0c7"))
            p.drawEllipse(146, 42, 28, 28)
            p.setBrush(Qt.BrushStyle.NoBrush)
        if e > 1:
            p.drawLine(160, 70, 160, 118)
        if e > 2:
            p.drawLine(160, 82, 140, 102)
        if e > 3:
            p.drawLine(160, 82, 180, 102)
        if e > 4:
            p.drawLine(160, 118, 142, 148)
        if e > 5:
            p.drawLine(160, 118, 178, 148)
        if e > 6:
            p.setPen(QPen(QColor("#2e1624"), 2.5))
            for x in (153, 164):
                p.drawLine(x, 52, x + 4, 56)
                p.drawLine(x + 4, 52, x, 56)
        p.setPen(QColor("#7a5a68"))
        f = QFont()
        f.setPixelSize(13)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(8, 166, 160, 22), Qt.AlignmentFlag.AlignVCenter, "♥ " * max(0, self.ESSAIS - self.erreurs))
        p.end()
        return pm

    def lettre(self, c, robot=False):
        if self.fini or not self.boutons[c].isEnabled():
            return
        if self._multi() and not robot and not self.humain(self.tour):
            return
        self.boutons[c].setEnabled(False)
        variantes = {"e": "eéèêë", "a": "aàâ", "i": "iîï", "o": "oôö", "u": "uùûü", "c": "cç", "n": "nñ",
                     "е": "её"}.get(c, c)
        bon = any(ch in variantes for ch in self.mot)
        self._son("bon" if bon else "faux", 0.5)
        self.boutons[c].setStyleSheet("QPushButton:disabled { background: %s; color: white; border: none; "
                                      "border-radius: 8px; }" % ("#55b061" if bon else "#e0675c"))
        if bon:
            nouv = set(ch for ch in self.mot if ch in variantes)
            self.points[self.tour] += sum(1 for ch in self.mot if ch in variantes)
            self.trouvees |= nouv
        else:
            self.erreurs += 1
        if self._multi():                                  # à plusieurs : des points, chacun son tour
            self._maj()
            if all(ch in self.trouvees for ch in self.mot):
                self.fini = True
                self.points[self.tour] += 2                    # (bonus : c'est lui qui a fini le mot)
                m = max(self.points)
                return self.fin_joueurs([i for i, p in enumerate(self.points) if p == m])
            if self.erreurs >= self.ESSAIS:
                self.fini = True
                m = max(self.points)
                return self.fin_joueurs([i for i, p in enumerate(self.points) if p == m] if m else [])
            if not bon:
                self.tour = (self.tour + 1) % len(self.joueurs)
            self._qui()
            if not self.humain(self.tour):
                QTimer.singleShot(self.delai(1000, 1600), self._robot)
            return
        if all(ch in self.trouvees for ch in self.mot):
            self.fini = True
            self._fin("toi")
        elif self.erreurs >= self.ESSAIS:
            self.fini = True
            self._fin("elle")
        else:
            manque = len({ch for ch in self.mot if ch not in self.trouvees})
            self._live("presque" if bon and manque <= 2 else "lettre_ok" if bon else "lettre_ko")
        self._maj()


# ------------------------------------------------------------------ memory
DOS = ("QPushButton { border: none; border-radius: 16px; color: rgba(255,255,255,170); font-size: 26pt; "
       "background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #b07cf7, stop:1 #f07ab1); }"
       "QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #c193ff, stop:1 #ff8fc0); }")
FACE = "QPushButton { border: 2px solid #ecd3df; border-radius: 16px; background: #ffffff; }"
TROUVEE_TOI = "QPushButton { border: 3px solid #f5c518; border-radius: 16px; background: #fff7d1; }"
TROUVEE_ELLE = "QPushButton { border: 3px solid #e889b0; border-radius: 16px; background: #ffe4ef; }"
SYMBOLES = ["🐱", "🐶", "🦊", "🐼", "🐸", "🦄", "🐙", "🦋", "🌸", "🍓", "🍩", "🎈", "⭐", "🌙", "🍀", "🎵"]


class Memory(_Fenetre):
    """Retrouve les paires. Elle joue à son tour, avec une mémoire pas parfaite."""
    MAX_JOUEURS = 4
    A_RYTHME = True

    def __init__(self, comp):
        super().__init__(comp, "Memory")
        self.resize(520, 600)
        lay = QVBoxLayout(self)
        lay.addWidget(self._entete())
        self.g = QGridLayout()
        self.g.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addLayout(self.g, 1)
        self._barre(lay)
        self.cartes = []
        self.nouvelle()

    def _niveau(self):
        self.nouvelle()

    def _grille(self):
        """La grille selon la difficulté : 12, 16 ou 24 cartes."""
        n, cols, taille = ((12, 4, 100), (16, 4, 96), (24, 6, 82))[self.force]
        self.n, self.taille = n, taille
        for b in self.cartes:
            self.g.removeWidget(b)
            b.hide()
            b.setParent(None)
            b.deleteLater()
        self.cartes = []
        for i in range(n):
            bt = QPushButton("")
            bt.setFixedSize(taille, taille)
            bt.setCursor(Qt.CursorShape.PointingHandCursor)
            bt.setProperty("sans_theme", True)               # les vraies couleurs des cartes
            f = bt.font()
            f.setPointSize(30 if taille > 90 else 25)
            bt.setFont(f)
            bt.clicked.connect(lambda _=False, k=i: self.retourner(k))
            self.g.addWidget(bt, i // cols, i % cols)
            self.cartes.append(bt)
        lignes = (n + cols - 1) // cols
        larg, haut = cols * (taille + 14) + 48, lignes * (taille + 14) + 190
        self.setMinimumSize(larg, haut)
        self.resize(max(self.width(), larg), max(self.height(), haut))

    def nouvelle(self):
        self._grille()
        sym = random.sample(SYMBOLES, self.n // 2) * 2
        random.shuffle(sym)
        self.sym = sym
        self.visibles = set()
        self.trouvees = {}
        self.choix = []
        self.tour = 0
        self.son_tour = False
        self.memoires = {i: {} for i in range(len(self.joueurs))}
        self.memoire = self.memoires.get(1, {})
        self.points = [0] * len(self.joueurs)
        for b in self.cartes:
            b.setText("")
            b.setStyleSheet(DOS)
        self._tour()

    def _tour(self):
        if self.classique():
            self.info.setText(tr("Toi") + f" {self.points[0]}  ·  {self.comp.char.get('name', 'Viki')} {self.points[1]}"
                              + "\n" + (tr("À elle de jouer…") if self.son_tour else tr("À toi : retourne deux cartes.")))
            return
        sc = "  ·  ".join(f"{self.emo_j(i)} {self.nom_j(i)} {self.points[i]}" for i in range(len(self.joueurs)))
        qui = tr("À toi : retourne deux cartes.") if self.tour == 0 else tr(f"À {self.nom_j(self.tour)} de jouer !")
        self.info.setText(sc + "\n" + qui)

    def _retourner_anim(self, k, texte, style):
        """La carte se retourne : elle s'affine, change de face, puis s'élargit."""
        b = self.cartes[k]
        t = self.taille
        etapes = [t, int(t * 0.72), int(t * 0.42), 12, int(t * 0.42), int(t * 0.72), t]
        for n, larg in enumerate(etapes):
            def pas(l=larg, milieu=(n == 3)):
                b.setFixedWidth(l)
                if milieu:
                    b.setText(texte)
                    b.setStyleSheet(style)
            QTimer.singleShot(n * 28, pas)

    def _montrer(self, k):
        self._son("retourne", 0.5)
        self._retourner_anim(k, self.sym[k], FACE)
        for i, mem in self.memoires.items():              # chaque ordinateur s'en souvient… plus ou moins
            if not self.humain(i) and random.random() < (0.5, 0.75, 0.93)[self.force]:
                mem[k] = self.sym[k]

    def retourner(self, k, elle=False):
        if (self.son_tour and not elle) or k in self.trouvees or k in self.choix or len(self.choix) >= 2:
            return
        self.choix.append(k)
        self._montrer(k)
        if len(self.choix) == 2:
            QTimer.singleShot(self.delai(1100, 1100) if self.son_tour else self.delai(1300, 1300), self._comparer)

    @staticmethod
    def _style_trouvee(i):
        c = QColor(COULEURS_J[i % 4])
        return ("QPushButton { border: 3px solid %s; border-radius: 16px; background: %s; }"
                % (c.name(), c.lighter(185).name()))

    def _comparer(self):
        a, b = self.choix
        self.choix = []
        qui = self.tour
        if self.sym[a] == self.sym[b]:
            self.trouvees[a] = self.trouvees[b] = qui
            self.points[qui] += 1
            self._son("paire", 0.6)
            if len(self.trouvees) < self.n and (self.est_viki(qui) or qui == 0):
                self._live("paire_elle" if qui else "paire_toi")
            for k in (a, b):
                self.cartes[k].setStyleSheet(TROUVEE_TOI if qui == 0 else TROUVEE_ELLE if self.classique()
                                             else self._style_trouvee(qui))
                for mem in self.memoires.values():
                    mem.pop(k, None)
            if len(self.trouvees) == self.n:
                meilleur = max(self.points)
                return self.fin_joueurs([i for i, p in enumerate(self.points) if p == meilleur])
        else:
            for k in (a, b):
                self._retourner_anim(k, "", DOS)
            if self.est_viki(qui) or qui == 0:
                self._live("rate_elle" if qui else "rate_toi")
            self._son("carte", 0.4)
            self.tour = (self.tour + 1) % len(self.joueurs)
        self.son_tour = not self.humain(self.tour)
        self._tour()
        if self.son_tour:
            QTimer.singleShot(self.delai(900, 1400), self._elle)

    def _elle(self):
        libres = [k for k in range(self.n) if k not in self.trouvees]
        if not libres:
            return
        memoire = self.memoires.setdefault(self.tour, {})
        connues = {}
        for k, s_ in memoire.items():
            if k in libres:
                connues.setdefault(s_, []).append(k)
        paire = next((v for v in connues.values() if len(v) >= 2), None)
        if paire:
            a = paire[0]
        else:
            inconnues = [k for k in libres if k not in memoire] or libres
            a = random.choice(inconnues)
        self.retourner(a, True)

        def deuxieme():
            s_ = self.sym[a]
            autre = [k for k, v in memoire.items() if v == s_ and k != a and k in libres]
            reste = [k for k in libres if k != a]
            b = autre[0] if autre else random.choice([k for k in reste if k not in memoire] or reste)
            self.retourner(b, True)
        QTimer.singleShot(self.delai(700, 900), deuxieme)


# ------------------------------------------------------------------ dames (10 × 10, règles françaises)
# 1 / 2 : tes pions / tes dames (en bas) ; -1 / -2 : les siens (en haut)
DIRS = ((-1, -1), (-1, 1), (1, -1), (1, 1))


def _dans(r, c):
    return 0 <= r < 10 and 0 <= c < 10


def dames_depart():
    g = [[0] * 10 for _ in range(10)]
    for r in range(10):
        for c in range(10):
            if (r + c) % 2 == 1:
                g[r][c] = -1 if r < 4 else 1 if r > 5 else 0
    return g


def _prises(g, r, c, s, pris, chemin, out):
    """Toutes les rafles depuis (r, c) : la pièce a déjà pris « pris » en suivant « chemin »."""
    v = g[chemin[0][0]][chemin[0][1]]
    dame = abs(v) == 2
    trouve = False
    for dr, dc in DIRS:
        if dame:
            rr, cc = r + dr, c + dc
            while _dans(rr, cc) and (g[rr][cc] == 0 or (rr, cc) == chemin[0]):
                rr, cc = rr + dr, cc + dc
            if not _dans(rr, cc) or g[rr][cc] * s >= 0 or (rr, cc) in pris:
                continue
            lr, lc = rr + dr, cc + dc
            while _dans(lr, lc) and (g[lr][lc] == 0 or (lr, lc) == chemin[0]):
                trouve = True
                _prises(g, lr, lc, s, pris + [(rr, cc)], chemin + [(lr, lc)], out)
                lr, lc = lr + dr, lc + dc
        else:
            mr, mc, lr, lc = r + dr, c + dc, r + 2 * dr, c + 2 * dc
            if (_dans(lr, lc) and g[mr][mc] * s < 0 and (mr, mc) not in pris
                    and (g[lr][lc] == 0 or (lr, lc) == chemin[0])):
                trouve = True
                _prises(g, lr, lc, s, pris + [(mr, mc)], chemin + [(lr, lc)], out)
    if not trouve and pris:
        out.append((chemin, pris))


def dames_coups(g, s):
    """Coups permis pour le camp s (+1 toi, -1 elle) : [(chemin, pris)]. La prise est obligatoire, et il faut
    prendre le plus de pièces possible (règle de la prise majoritaire)."""
    prises, simples = [], []
    for r in range(10):
        for c in range(10):
            if g[r][c] * s <= 0:
                continue
            _prises(g, r, c, s, [], [(r, c)], prises)
            if abs(g[r][c]) == 2:
                for dr, dc in DIRS:
                    rr, cc = r + dr, c + dc
                    while _dans(rr, cc) and g[rr][cc] == 0:
                        simples.append(([(r, c), (rr, cc)], []))
                        rr, cc = rr + dr, cc + dc
            else:
                for dc in (-1, 1):
                    rr, cc = r - s, c + dc
                    if _dans(rr, cc) and g[rr][cc] == 0:
                        simples.append(([(r, c), (rr, cc)], []))
    if prises:
        m = max(len(p) for _, p in prises)
        return [x for x in prises if len(x[1]) == m]
    return simples


def dames_jouer(g, coup):
    """-> nouvelle grille (et si une dame vient d'être faite)."""
    g = [row[:] for row in g]
    chemin, pris = coup
    (r0, c0), (r1, c1) = chemin[0], chemin[-1]
    v = g[r0][c0]
    g[r0][c0] = 0
    for r, c in pris:
        g[r][c] = 0
    dame = abs(v) == 1 and ((v > 0 and r1 == 0) or (v < 0 and r1 == 9))
    g[r1][c1] = v * 2 if dame else v
    return g, dame


def _eval(g):
    t = 0.0
    for r in range(10):
        for c in range(10):
            v = g[r][c]
            if v:
                t += (3.2 if abs(v) == 2 else 1.0) * (1 if v < 0 else -1)
                if abs(v) == 1:
                    t += 0.02 * (r if v < 0 else -(9 - r))
    return t


def _minimax_dames(g, prof, a, b, elle):
    coups = dames_coups(g, -1 if elle else 1)
    if not coups:
        return (-100 if elle else 100), None
    if prof == 0:
        return _eval(g), None
    meilleur = None
    if elle:
        v = -10 ** 9
        for cp in coups:
            s, _ = _minimax_dames(dames_jouer(g, cp)[0], prof - 1, a, b, False)
            if s > v:
                v, meilleur = s, cp
            a = max(a, v)
            if a >= b:
                break
    else:
        v = 10 ** 9
        for cp in coups:
            s, _ = _minimax_dames(dames_jouer(g, cp)[0], prof - 1, a, b, True)
            if s < v:
                v, meilleur = s, cp
            b = min(b, v)
            if a >= b:
                break
    return v, meilleur


def _pion(p, rect, v, th=None):
    th = th or THEMES_DAMES[0]
    coul = QColor(th["toi"] if v > 0 else th["elle"])
    bille(p, rect, coul.name())
    if abs(v) == 2:
        f = QFont()
        f.setPixelSize(int(rect.width() * 0.52))
        p.setFont(f)
        clair = coul.lightness() > 150
        p.setPen(QColor("#d99a00" if clair else "#ffe27a"))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "♛")


class DamierVue(_Main, QWidget):
    def __init__(self, jeu):
        super().__init__()
        self.jeu = jeu
        self.setMinimumSize(460, 460)
        self.indice = None
        self.horloge = QTimer(self, interval=16, timeout=lambda: self.update()
                              if self.jeu.anim or self.indice else None)
        self.horloge.start()
        self._main_init()

    def _case_sous(self, pos):
        k, o = self._case(), self._orig()
        r, c = int((pos.y() - o.y()) // k), int((pos.x() - o.x()) // k)
        return (r, c) if _dans(r, c) else None

    def _case(self):
        return min(self.width(), self.height()) / 10.9           # (la place pour le cadre et les lettres)

    def _orig(self):
        k = self._case()
        return QPointF((self.width() - 10 * k) / 2, (self.height() - 10 * k) / 2)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        k = self._case()
        j = self.jeu
        cibles = {cp[0][-1] for cp in j.coups if cp[0][0] == j.choisi} if j.choisi else set()
        jouables = {cp[0][0] for cp in j.coups} if j.peut_jouer() else set()
        glisse = None
        if j.anim:
            chemin, v, d = j.anim
            u = (time.monotonic() - d) / (0.22 * (len(chemin) - 1))
            if u >= 1:
                j.anim = None
            else:
                seg = u * (len(chemin) - 1)
                i = int(seg)
                f = _lisse(seg - i)
                (r0, c0), (r1, c1) = chemin[i], chemin[i + 1]
                glisse = (chemin[-1], v, r0 + (r1 - r0) * f, c0 + (c1 - c0) * f)
        th = j.theme
        o = self._orig()
        p.translate(o)
        m = k * 0.45                                            # le cadre, avec les lettres et les chiffres
        cadre = QRectF(-m, -m, 10 * k + 2 * m, 10 * k + 2 * m)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 50))
        p.drawRoundedRect(cadre.translated(3, 6), 12, 12)
        gc = QLinearGradient(cadre.topLeft(), cadre.bottomRight())
        gc.setColorAt(0, QColor(th["cadre"]).lighter(125))
        gc.setColorAt(1, QColor(th["cadre"]).darker(115))
        p.setBrush(gc)
        p.drawRoundedRect(cadre, 12, 12)
        fl = QFont()
        fl.setPixelSize(max(8, int(m * 0.62)))
        fl.setBold(True)
        p.setFont(fl)
        p.setPen(QColor(th["lettres"]))
        for i in range(10):
            p.drawText(QRectF(i * k, 10 * k, k, m), Qt.AlignmentFlag.AlignCenter, "abcdefghij"[i])
            p.drawText(QRectF(-m, i * k, m, k), Qt.AlignmentFlag.AlignCenter, str(10 - i))
        veines = random.Random(7)
        for r in range(10):
            for c in range(10):
                fonce = (r + c) % 2 == 1
                cc0, cc1 = th["fonce"] if fonce else th["clair"]
                gb = QLinearGradient(c * k, r * k, c * k + k, r * k + k)
                gb.setColorAt(0, QColor(cc0))
                gb.setColorAt(1, QColor(cc1))
                p.fillRect(QRectF(c * k, r * k, k, k), gb)
                if th.get("veines"):                            # le grain du bois / les veines du marbre
                    p.setPen(QPen(QColor(255, 255, 255, 28 if fonce else 0) if fonce else QColor(0, 0, 0, 14), 1))
                    for _n in range(2):
                        y = r * k + veines.uniform(0.15, 0.85) * k
                        p.drawLine(QPointF(c * k + 2, y), QPointF(c * k + k - 2, y + veines.uniform(-0.12, 0.12) * k))
                if (r, c) in j.dernier:
                    p.fillRect(QRectF(c * k, r * k, k, k), QColor(255, 214, 102, 90))
                ind = self.indice
                if ind and time.monotonic() - ind[2] < 3 and (r, c) in (ind[0], ind[1]):
                    p.fillRect(QRectF(c * k, r * k, k, k), QColor(255, 214, 102,
                                                                  int(110 + 80 * math.sin(time.monotonic() * 8))))
                if (r, c) in cibles:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(106, 168, 122, 200))
                    p.drawEllipse(QRectF(c * k + k * 0.36, r * k + k * 0.36, k * 0.28, k * 0.28))
                if self.m_prise is not None and self.m_bouge and (r, c) in cibles and self.m_pos is not None \
                        and self._case_sous(self.m_pos) == (r, c):               # la case visée s'allume
                    p.fillRect(QRectF(c * k, r * k, k, k), QColor(106, 168, 122, 110))
                v = j.g[r][c]
                if not v or (glisse and (r, c) == glisse[0]):
                    continue
                if (self.m_bouge and self.m_prise == (r, c)) or self.m_cle_retour() == (r, c):
                    p.setPen(QPen(QColor(0, 0, 0, 60), 2, Qt.PenStyle.DashLine))    # sa place, vide pendant qu'on la tient
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(QRectF(c * k + k * 0.12, r * k + k * 0.12, k * 0.76, k * 0.76))
                    continue
                rect = QRectF(c * k + k * 0.1, r * k + k * 0.1, k * 0.8, k * 0.8)
                _pion(p, rect, v, th)
                if (r, c) == j.choisi:
                    p.setPen(QPen(QColor("#0a84ff"), 3))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(rect.adjusted(-2, -2, 2, 2))
                elif (r, c) in jouables:
                    p.setPen(QPen(QColor(106, 168, 122), 2.4))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(rect.adjusted(-2, -2, 2, 2))

        if glisse:
            _case, v, rr, cc = glisse
            rect = QRectF(cc * k + k * 0.06, rr * k + k * 0.06, k * 0.88, k * 0.88)
            _pion(p, rect, v, th)
            if v < 0 and not j.humain(1):               # la main de Viki porte son pion
                self.dessiner_main(p, rect.center(), ferme=True, elle=True, taille=int(k * 0.7))
        if self.m_prise is not None and self.m_bouge and self.m_pos is not None:
            r0, c0 = self.m_prise
            v = j.g[r0][c0]
            if v:
                q = self.m_pos - o
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(0, 0, 0, 40))
                p.drawEllipse(QRectF(q.x() - k * 0.4 + 6, q.y() - k * 0.4 + 10, k * 0.8, k * 0.8))
                _pion(p, QRectF(q.x() - k * 0.46, q.y() - k * 0.5, k * 0.92, k * 0.92), v, th)   # (un peu soulevé)
        p.resetTransform()
        self.dessiner_main(p, taille=int(max(30, k * 0.7)))

    def _jouables(self):
        j = self.jeu
        return {cp[0][0] for cp in j.coups} if j.peut_jouer() else set()

    def mouseMoveEvent(self, e):
        self.m_bouger(e.position(), survol=self._case_sous(e.position()) in self._jouables())

    def mousePressEvent(self, e):
        rc = self._case_sous(e.position())
        if rc is None:
            return
        if rc in self._jouables() and not self.jeu.anim:
            self.jeu.choisi = rc                         # on attrape le pion
            return self.m_prendre(rc, e.position())
        self.jeu.clic(*rc)                               # (ou : clic sur la case d'arrivée)

    def mouseReleaseEvent(self, e):
        quoi, bouge = self.m_lacher()
        if quoi is None or not bouge:
            return                                       # simple clic : le pion reste choisi
        j = self.jeu
        rc = self._case_sous(e.position())
        if rc and any(cp[0][0] == quoi and cp[0][-1] == rc for cp in j.coups):
            j.clic(*rc)
            if j.anim and j.anim[0][-1] == rc:
                j.anim = None                            # posé à la main : pas besoin de le refaire glisser
            return
        k = self._case()
        v = j.g[quoi[0]][quoi[1]]
        if any(cp[1] for cp in j.coups) and rc not in (None, quoi):
            j._info("Il faut prendre : c'est obligatoire (et le plus de pions possible).")
        o = self._orig()
        self.m_renvoyer(lambda p, q: _pion(p, QRectF(q.x() - k * 0.4, q.y() - k * 0.4, k * 0.8, k * 0.8), v, j.theme),
                        e.position(), QPointF(o.x() + quoi[1] * k + k / 2, o.y() + quoi[0] * k + k / 2), cle=quoi)


class Dames(_Fenetre):
    """Le jeu de dames : 10 × 10, prise obligatoire (et majoritaire), dames volantes."""
    THEMES = THEMES_DAMES

    def __init__(self, comp):
        super().__init__(comp, "Jeu de dames")
        self.resize(560, 660)
        lay = QVBoxLayout(self)
        lay.addWidget(self._entete())
        self.vue = DamierVue(self)
        lay.addWidget(self.vue, 1)
        self.niveau = 0.7
        self._barre(lay)
        self._niveau()
        self.nouvelle()

    def _niveau(self):
        self.niveau, self.prof = ((0.4, 1), (0.75, 3), (0.97, 4))[self.force]

    def indice(self):
        if self.fini or self.son_tour:
            return
        _s, cp = _minimax_dames(self.g, 2, -10 ** 9, 10 ** 9, False)
        cp = cp or (self.coups[0] if self.coups else None)
        if cp:
            self.choisi = cp[0][0]
            self.vue.indice = (cp[0][0], cp[0][-1], time.monotonic())
            self._info("💡 " + tr("Ce pion, sur la case qui brille !"))
            self._son("bon", 0.3)
            self.vue.update()

    def annuler(self):
        if self.son_tour or not self.historique:
            return
        self.g = self.historique.pop()
        self.fini, self.choisi, self.dernier, self.anim = False, None, set(), None
        self.coups = dames_coups(self.g, 1)
        if self.bandeau is not None:
            self.bandeau.hide()
        self._info("Coup annulé. À toi !")
        self._son("carte", 0.4)
        self.vue.update()

    def nouvelle(self):
        self.g = dames_depart()
        self.fini, self.son_tour, self.choisi, self.dernier = False, False, None, set()
        self.anim = None
        self.historique = []
        self.coups = dames_coups(self.g, 1)
        self._info("Tu as les blancs : ✋ prends un pion et pose-le sur sa case (ou clique-le, puis la case). "
                   "Prendre est obligatoire !")
        self.vue.update()

    def peut_jouer(self):
        return not self.fini and (not self.son_tour or self.humain(1))

    def clic(self, r, c):
        if not self.peut_jouer():
            return
        if any(cp[0][0] == (r, c) for cp in self.coups):
            self.choisi = (r, c)
        elif self.choisi:
            cp = next((cp for cp in self.coups if cp[0][0] == self.choisi and cp[0][-1] == (r, c)), None)
            if cp:
                self.historique.append([row[:] for row in self.g])
                self.vue.indice = None
                return self._jouer(cp, toi=not self.son_tour)
            if any(cp[1] for cp in self.coups):
                self._info("Il faut prendre : c'est obligatoire (et le plus de pions possible).")
        self.vue.update()

    def _jouer(self, cp, toi):
        v = self.g[cp[0][0][0]][cp[0][0][1]]
        self.g, dame = dames_jouer(self.g, cp)
        self.anim = (cp[0], self.g[cp[0][-1][0]][cp[0][-1][1]], time.monotonic())
        self._son("dame" if dame else "prise" if cp[1] else "pion", 0.7)
        self.choisi = None
        self.dernier = set(cp[0]) | set(cp[1])
        if cp[1]:
            self._live(("prise_toi" if toi else "prise_elle"))
        if dame:
            self._live("dame_toi" if toi else "dame_elle")
        self.coups = dames_coups(self.g, -1 if toi else 1)
        self.vue.update()
        if not self.coups:
            self.fini = True
            return self.fin_joueurs([0] if toi else [1])
        if toi:
            self.son_tour = True
            if self.humain(1):
                return self._info(tr(f"À {self.nom_j(1)} de jouer !") + " (" + tr("les pions roses") + ")")
            self._info("À elle de jouer…")
            if not cp[1]:
                self._live("reflechit")
            QTimer.singleShot(random.randint(900, 1500), self._elle)
        else:
            self.son_tour = False
            self._info("À toi !" if self.classique() else tr("À toi !") + f" ({self.nom_j(0)})")

    def _elle(self):
        if self.fini:
            return
        if random.random() < self.niveau:
            _s, cp = _minimax_dames(self.g, self.prof, -10 ** 9, 10 ** 9, True)
        else:
            cp = None
        self._jouer(cp or random.choice(self.coups), toi=False)


# ------------------------------------------------------------------ petits chevaux
# le parcours (52 cases, dans le sens des aiguilles d'une montre) sur une grille 15 × 15 : (ligne, colonne)
PARCOURS = ([(6, c) for c in range(1, 6)] + [(r, 6) for r in range(5, -1, -1)] + [(0, 7)]
            + [(r, 8) for r in range(0, 6)] + [(6, c) for c in range(9, 15)] + [(7, 14)]
            + [(8, c) for c in range(14, 8, -1)] + [(r, 8) for r in range(9, 15)] + [(14, 7)]
            + [(r, 6) for r in range(14, 8, -1)] + [(8, c) for c in range(5, -1, -1)] + [(7, 0), (6, 0)])
# les quatre places autour du plateau (0 : en haut à gauche, puis dans le sens des aiguilles d'une montre)
DEPART = {0: 0, 1: 13, 2: 26, 3: 39}
COULOIR = {0: [(7, c) for c in range(1, 7)], 1: [(r, 7) for r in range(1, 7)], 2: [(7, c) for c in range(13, 7, -1)],
           3: [(r, 7) for r in range(13, 7, -1)]}
ECURIE = {0: [(2, 2), (2, 4), (4, 2), (4, 4)], 1: [(2, 11), (2, 13), (4, 11), (4, 13)],
          2: [(11, 11), (11, 13), (13, 11), (13, 13)], 3: [(11, 2), (11, 4), (13, 2), (13, 4)]}
SIEGES_CH = {1: [0], 2: [0, 2], 3: [0, 1, 2], 4: [0, 1, 2, 3]}     # où s'assoit chacun, selon le nombre de joueurs
SURES = {0, 13, 26, 39}
FIN = 56                                       # 0-50 : le parcours ; 51-55 : le couloir ; 56 : arrivé


def ch_case(camp, p):
    """Position p (-1 : à l'écurie) -> case de la grille."""
    if p < 0:
        return None
    if p <= 50:
        return PARCOURS[(DEPART[camp] + p) % 52]
    return COULOIR[camp][p - 51]


def _centre_ch(camp, i, p):
    """Centre (ligne, colonne) d'un cheval à la position p."""
    if p < 0:
        return ECURIE[camp][i]
    if p >= FIN:
        return 7.5, 7.5
    r, c = ch_case(camp, p)
    return r + 0.5, c + 0.5


def _cheval(p, rect, coul):
    bille(p, rect, coul)
    f = QFont()
    f.setPixelSize(int(rect.width() * 0.52))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("#ffffff"))
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "♞")


class PlateauChevaux(_Main, QWidget):
    PAS = 0.11                                   # secondes par case quand un cheval avance

    def __init__(self, jeu):
        super().__init__()
        self.jeu = jeu
        self.setMinimumSize(480, 480)
        self.horloge = QTimer(self, interval=16, timeout=self._tic)
        self.horloge.start()
        self._main_init()

    def _tic(self):
        j = self.jeu
        if (j.roule_jusqua and time.monotonic() < j.roule_jusqua + 0.1) or getattr(j, "anim_ch", None) \
                or (self.m_prise == "de" and self.m_bouge):
            self.update()

    def _k(self):
        return min(self.width(), self.height()) / 15.0

    def _anim(self, camp, i):
        """(y, x, fini?) du cheval en train d'avancer case par case, sinon None."""
        a = getattr(self.jeu, "anim_ch", None)
        if not a or a[0] != camp or a[1] != i:
            return None
        _camp, _i, p0, p1, d = a
        etapes = [p0, 0] if p0 < 0 else list(range(p0, p1 + 1))
        u = (time.monotonic() - d) / (self.PAS * max(1, len(etapes) - 1))
        if u >= 1:
            self.jeu.anim_ch = None
            return None
        seg = u * (len(etapes) - 1)
        n = int(seg)
        f = _lisse(seg - n)
        sg = self.jeu.siege(camp)
        y0, x0 = _centre_ch(sg, i, etapes[n])
        y1, x1 = _centre_ch(sg, i, etapes[n + 1])
        saut = math.sin(f * math.pi) * 0.25          # (il sautille de case en case)
        return y0 + (y1 - y0) * f - saut, x0 + (x1 - x0) * f

    def _ou(self, camp, i):
        an = self._anim(camp, i)
        if an:
            return an
        return _centre_ch(self.jeu.siege(camp), i, self.jeu.pos[camp][i])

    def _arrivee(self, i):
        j = self.jeu
        p = j.pos[j.tour][i]
        return _centre_ch(j.siege(j.tour), i, 0 if p < 0 else p + j.de)

    def _peut_lancer(self):
        j = self.jeu
        return not (j.fini or j.son_tour or j.jouables or (j.roule_jusqua and time.monotonic() < j.roule_jusqua))

    def _de_rect(self, joueur=None):
        """Le dé : dans un coin libre ; à quatre, au milieu de l'écurie de celui qui joue."""
        k = self._k()
        j = self.jeu
        joueur = j.tour if joueur is None else joueur
        n = len(j.joueurs)
        if n == 2:
            zone = QRectF(9.2 * k, 0.4 * k, 5.4 * k, 5 * k) if joueur == 0 else QRectF(0.6 * k, 9.6 * k, 4.8 * k, 4.8 * k)
            cote = k * 2.6
        elif n == 3:
            zone, cote = QRectF(0.6 * k, 9.6 * k, 4.8 * k, 4.8 * k), k * 2.6
        else:
            r0, c0 = {0: (0, 0), 1: (0, 9), 2: (9, 9), 3: (9, 0)}[j.siege(joueur)]
            zone, cote = QRectF((c0 + 2.4) * k, (r0 + 2.4) * k, 1.2 * k, 1.2 * k), k * 1.25
        return QRectF(zone.center().x() - cote / 2, zone.center().y() - cote / 2, cote, cote)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        k = self._k()
        j = self.jeu
        th = j.theme
        from PyQt6.QtGui import QPainterPath
        coins = th["coins"]                      # toi (haut-gauche), elle (bas-droite), puis haut-droite, bas-gauche
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 45))
        p.drawRoundedRect(QRectF(4, 7, 15 * k, 15 * k), k * 0.5, k * 0.5)
        p.setBrush(QColor(th["fond"]))
        p.drawRoundedRect(QRectF(0, 0, 15 * k, 15 * k), k * 0.5, k * 0.5)
        for (r0, c0), coul in (((0, 0), coins[0]), ((9, 9), coins[1]), ((0, 9), coins[2]), ((9, 0), coins[3])):
            zone = QRectF(c0 * k + 2, r0 * k + 2, 6 * k - 4, 6 * k - 4)
            g = QLinearGradient(zone.topLeft(), zone.bottomRight())
            g.setColorAt(0, QColor(coul).lighter(112))
            g.setColorAt(1, QColor(coul).darker(108))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawRoundedRect(zone, k * 0.5, k * 0.5)
            p.setBrush(QColor(th["case"]))                # l'écurie : quatre places creusées
            p.drawRoundedRect(QRectF((c0 + 0.8) * k, (r0 + 0.8) * k, 4.4 * k, 4.4 * k), k * 0.7, k * 0.7)
            for dy, dx in ((2, 2), (2, 4), (4, 2), (4, 4)):
                cr = QRectF((c0 + dx - 0.55) * k, (r0 + dy - 0.55) * k, 1.1 * k, 1.1 * k)
                p.setBrush(QColor(coul).lighter(135))
                p.setPen(QPen(QColor(coul).darker(115), max(1.0, k * 0.06)))
                p.drawEllipse(cr)
        trait = QPen(QColor(th["trait"]), 1)
        fe = QFont()
        fe.setPixelSize(int(k * 0.6))
        fe.setBold(True)
        couloirs = ((COULOIR[0], coins[0]), (COULOIR[2], coins[1]), (COULOIR[1], coins[2]), (COULOIR[3], coins[3]))
        departs = {0: (coins[0], "➜"), 26: (coins[1], "⬅"), 13: (coins[2], "⬇"), 39: (coins[3], "⬆")}
        for i, (r, c) in enumerate(PARCOURS):
            rc = QRectF(c * k, r * k, k, k)
            p.setPen(trait)
            if i in departs:
                p.setBrush(QColor(departs[i][0]))
                p.drawRect(rc)
                p.setFont(fe)
                p.setPen(QColor(255, 255, 255, 230))
                p.drawText(rc, Qt.AlignmentFlag.AlignCenter, departs[i][1])
                continue
            p.setBrush(QColor(th["case"]))
            p.drawRect(rc)
            if i in SURES:
                p.setFont(fe)
                p.setPen(QColor("#d4a017"))
                p.drawText(rc, Qt.AlignmentFlag.AlignCenter, "★")
        for cases, coul in couloirs:                      # les couloirs jusqu'à l'arrivée
            for n, (r, c) in enumerate(cases[:-1] if len(cases) == 6 else cases):
                p.setPen(trait)
                cc = QColor(coul)
                cc.setAlpha(140 + n * 20)
                p.setBrush(cc)
                p.drawRect(QRectF(c * k, r * k, k, k))
        ctr = QPointF(7.5 * k, 7.5 * k)                  # l'arrivée : quatre triangles, comme le vrai plateau
        for (ax, ay, bx, by), coul in (((6, 6, 6, 9), coins[0]), ((9, 6, 9, 9), coins[1]),
                                       ((6, 6, 9, 6), coins[2]), ((6, 9, 9, 9), coins[3])):
            tri = QPainterPath(QPointF(ax * k, ay * k))
            tri.lineTo(QPointF(bx * k, by * k))
            tri.lineTo(ctr)
            tri.closeSubpath()
            p.setPen(QPen(QColor(th["trait"]), 1))
            p.setBrush(QColor(coul))
            p.drawPath(tri)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 120))
        p.drawEllipse(ctr, k * 0.55, k * 0.55)
        jouables = set(j.jouables) if not j.son_tour else set()
        n_j = len(j.joueurs)
        tenu = self.m_prise[1] if isinstance(self.m_prise, tuple) and self.m_bouge else None
        if tenu is not None:                            # la case d'arrivée du cheval qu'on tient
            ya, xa = self._arrivee(tenu)
            a = int(120 + 80 * math.sin(time.monotonic() * 8))
            p.setPen(QPen(QColor(10, 132, 255, a), 3))
            p.setBrush(QColor(10, 132, 255, 50))
            p.drawRoundedRect(QRectF((xa - 0.5) * k, (ya - 0.5) * k, k, k), 6, 6)
        elle_bouge = None
        for camp in range(n_j):
            coul = j.couleur_ch(camp)
            for i in range(4):
                anime = self._anim(camp, i)
                if j.pos[camp][i] >= FIN and not anime:
                    continue
                if camp == j.tour and (i == tenu or (self.m_cle_retour() == i)):
                    y, x = _centre_ch(j.siege(camp), i, j.pos[camp][i])
                    p.setPen(QPen(QColor(0, 0, 0, 60), 2, Qt.PenStyle.DashLine))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(QRectF((x - 0.38) * k, (y - 0.38) * k, 0.76 * k, 0.76 * k))
                    continue
                y, x = self._ou(camp, i)
                rect = QRectF((x - 0.4) * k, (y - 0.4) * k, 0.8 * k, 0.8 * k)
                _cheval(p, rect, coul)
                if anime and not j.humain(camp):
                    elle_bouge = rect.center()
                if camp == j.tour and i in jouables:
                    p.setPen(QPen(QColor("#0a84ff"), 3))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(rect.adjusted(-3, -3, 3, 3))
        arrives = [sum(1 for x in j.pos[camp] if x >= FIN) for camp in range(n_j)]
        f = QFont()
        f.setPixelSize(int(k * 0.5))
        f.setBold(True)
        p.setFont(f)
        pill = QRectF(6.2 * k, 7.1 * k, 2.6 * k, 0.8 * k)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 225))
        p.drawRoundedRect(pill, k * 0.4, k * 0.4)
        p.setPen(QColor("#2e1624"))
        p.drawText(pill, Qt.AlignmentFlag.AlignCenter, "🏁 " + " · ".join(str(a) for a in arrives))
        roule = j.roule_jusqua and time.monotonic() < j.roule_jusqua
        secoue = self.m_prise == "de" and self.m_bouge and self.m_pos is not None
        face = random.randint(1, 6) if roule or secoue else (j.de or (6 if self._peut_lancer() else 0))
        if face:
            rect = self._de_rect(j.roule_camp if roule else j.tour)
            cote = rect.width()
            if secoue:                                  # le dé dans la main, qu'on secoue
                rect = QRectF(self.m_pos.x() - cote * 0.4, self.m_pos.y() - cote * 0.4, cote * 0.8, cote * 0.8)
                cote = rect.width()
            elif self._peut_lancer() and not j.de:
                p.setOpacity(0.75 + 0.25 * math.sin(time.monotonic() * 4))
            p.save()
            p.translate(rect.center())
            p.rotate(random.uniform(-25, 25) if roule or secoue else 0)
            r2 = QRectF(-cote / 2, -cote / 2, cote, cote)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 50))
            p.drawRoundedRect(r2.translated(4, 5), cote * 0.18, cote * 0.18)
            gd = QLinearGradient(r2.topLeft(), r2.bottomRight())
            gd.setColorAt(0, QColor("#ffffff"))
            gd.setColorAt(1, QColor("#e9e2f5"))
            p.setBrush(gd)
            p.setPen(QPen(QColor("#c9bde0"), 2))
            p.drawRoundedRect(r2, cote * 0.18, cote * 0.18)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#2e1624") if face != 6 else QColor("#e0483c"))
            pts = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)],
                   4: [(-1, -1), (1, -1), (-1, 1), (1, 1)], 5: [(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)],
                   6: [(-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1)]}[face]
            for dx, dy in pts:
                p.drawEllipse(QPointF(dx * cote * 0.26, dy * cote * 0.26), cote * 0.09, cote * 0.09)
            p.restore()
            p.setOpacity(1)
        if tenu is not None and self.m_pos is not None:   # le cheval qu'on tient, un peu soulevé
            q = self.m_pos
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 45))
            p.drawEllipse(QRectF(q.x() - k * 0.35 + 5, q.y() - k * 0.3 + 9, k * 0.7, k * 0.7))
            _cheval(p, QRectF(q.x() - k * 0.45, q.y() - k * 0.5, k * 0.9, k * 0.9), j.couleur_ch(j.tour))
        if elle_bouge is not None:
            self.dessiner_main(p, elle_bouge, ferme=True, elle=True, taille=int(k * 0.8))
        self.dessiner_main(p, taille=int(max(30, k * 0.85)))

    def _cheval_sous(self, pos):
        k = self._k()
        y, x = pos.y() / k, pos.x() / k
        for i in self.jeu.jouables if not self.jeu.son_tour else []:
            yy, xx = self._ou(self.jeu.tour, i)
            if (yy - y) ** 2 + (xx - x) ** 2 < 0.5:
                return i
        return None

    def mouseMoveEvent(self, e):
        q = e.position()
        survol = self._cheval_sous(q) is not None or (self._peut_lancer() and self._de_rect().contains(q))
        self.m_bouger(q, survol=survol)

    def mousePressEvent(self, e):
        q = e.position()
        if self._peut_lancer() and self._de_rect().adjusted(-8, -8, 8, 8).contains(q):
            return self.m_prendre("de", q)              # on attrape le dé
        i = self._cheval_sous(q)
        if i is not None and not getattr(self.jeu, "anim_ch", None):
            self.m_prendre(("ch", i), q)

    def mouseReleaseEvent(self, e):
        quoi, bouge = self.m_lacher()
        j = self.jeu
        if quoi == "de":
            return j.lancer()                           # (lâché ou cliqué : le dé roule)
        if not isinstance(quoi, tuple):
            return
        i = quoi[1]
        if not bouge:
            return j.avancer(j.tour, i)
        k = self._k()
        ya, xa = self._arrivee(i)
        y, x = e.position().y() / k, e.position().x() / k
        if (ya - y) ** 2 + (xa - x) ** 2 < 0.8:
            j.sans_anim = True                          # posé à la main, pile sur sa case
            j.avancer(j.tour, i)
            j.sans_anim = False
            return
        y0, x0 = _centre_ch(j.siege(j.tour), i, j.pos[j.tour][i])
        coul = j.couleur_ch(j.tour)
        self.m_renvoyer(lambda p, q: _cheval(p, QRectF(q.x() - k * 0.4, q.y() - k * 0.4, k * 0.8, k * 0.8), coul),
                        e.position(), QPointF(x0 * k, y0 * k), cle=i)
        j._info("💡 " + tr("Pose-le sur la case qui brille !"))


class PetitsChevaux(_Fenetre):
    """Les petits chevaux : un 6 pour sortir, un 6 pour rejouer, on renvoie l'autre à l'écurie."""
    THEMES = THEMES_CHEVAUX

    def __init__(self, comp):
        super().__init__(comp, "Petits chevaux")
        self.resize(560, 680)
        lay = QVBoxLayout(self)
        lay.addWidget(self._entete())
        self.plateau = PlateauChevaux(self)
        lay.addWidget(self.plateau, 1)
        h = QHBoxLayout()
        self.b_de = QPushButton("🎲 " + tr("Lancer le dé"))
        self.b_de.setMinimumHeight(40)
        self.b_de.clicked.connect(self.lancer)
        h.addWidget(self.b_de, 1)
        b = QPushButton("🔄 " + tr("Nouvelle partie"))
        b.clicked.connect(self._rejouer)
        h.addWidget(b)
        lay.addLayout(h)
        self.nouvelle()

    MAX_JOUEURS = 4

    # ---- les joueurs autour du plateau
    def siege(self, i):
        return SIEGES_CH[len(self.joueurs)][i] if 0 <= i < len(self.joueurs) else 0

    def couleur_ch(self, i):
        th = self.theme
        sg = self.siege(i)
        if sg == 0:
            return th["toi"]
        if sg == 2:
            return th["elle"]
        return QColor(th["coins"][2 if sg == 1 else 3]).darker(125).name()

    def _dit_tour(self):
        t = self.tour
        if self.humain(t):
            self._info("À toi : lance le dé !" if t == 0 and self.classique() else
                       tr(f"À {self.nom_j(t)} : lance le dé !"))
        else:
            self._info("À elle de jouer…" if self.classique() else tr(f"À {self.nom_j(t)} de jouer !"))

    def nouvelle(self):
        self.gen = getattr(self, "gen", 0) + 1
        n = len(self.joueurs)
        self.pos = {i: [-1] * 4 for i in range(n)}
        self.tour, self.de, self.jouables, self.son_tour, self.fini = 0, 0, [], False, False
        self.roule_jusqua, self.roule_camp = 0.0, 0
        self.anim_ch, self.sans_anim = None, False
        self.b_de.setEnabled(True)
        self._info("Tu as les rouges. ✋ Attrape le dé, secoue-le et lâche-le (ou clique) : il faut un 6 pour sortir !")
        self.plateau.update()

    def _possibles(self, camp, de):
        out = []
        for i, p in enumerate(self.pos[camp]):
            if p >= FIN:
                continue
            if p < 0:
                if de == 6:
                    out.append(i)
            elif p + de <= FIN:
                out.append(i)
        return out

    def _rouler(self, camp):
        self.roule_jusqua, self.roule_camp = time.monotonic() + 0.6, camp
        self._son("de", 0.6)

    def lancer(self):
        if self.fini or self.son_tour or self.jouables or (self.roule_jusqua and time.monotonic() < self.roule_jusqua):
            return
        self._rouler(self.tour)
        self.b_de.setEnabled(False)
        gen = self.gen
        QTimer.singleShot(620, lambda: gen == self.gen and self._lancer_fin())

    def _lancer_fin(self):
        t = self.tour
        self.de = random.randint(1, 6)
        self.jouables = self._possibles(t, self.de)
        if self.de == 6:
            self._son("six", 0.5)
            if t == 0:
                self._live("six")
        qui = tr("Tu as fait") if t == 0 else f"{self.nom_j(t)} " + tr("a fait")
        if not self.jouables:
            self._info(f"{qui} {self.de}… " + tr("aucun cheval ne peut bouger."))
            self.plateau.update()
            if self.de == 6:
                self.b_de.setEnabled(True)
                return
            self.b_de.setEnabled(False)
            self.son_tour = True                        # (un double clic ne relance pas le dé)
            gen = self.gen
            return QTimer.singleShot(self.delai(1000, 1300), lambda: gen == self.gen and self._suivant())
        self._info(f"{qui} {self.de} ! " + tr("Clique sur le cheval à avancer."))
        self.b_de.setEnabled(False)
        self.plateau.update()

    def avancer(self, camp, i, de=None):
        de = de or self.de
        if camp != self.tour:
            return
        p = self.pos[camp][i]
        if p >= FIN or (p < 0 and de != 6) or (p >= 0 and p + de > FIN):
            return                                      # (coup devenu impossible)
        np_ = 0 if p < 0 else p + de
        self.anim_ch = None if getattr(self, "sans_anim", False) else (camp, i, p, np_, time.monotonic())
        self.pos[camp][i] = np_
        self._son("cheval", 0.6)
        self.jouables = []
        sg = self.siege(camp)
        if 0 <= np_ <= 50:                              # on renvoie les autres à l'écurie
            case = (DEPART[sg] + np_) % 52
            if case not in SURES:
                for autre in self.pos:
                    if autre == camp:
                        continue
                    for k, q in enumerate(self.pos[autre]):
                        if 0 <= q <= 50 and (DEPART[self.siege(autre)] + q) % 52 == case:
                            self.pos[autre][k] = -1
                            self._son("prise", 0.7)
                            if camp == 0 or self.est_viki(camp):
                                self._live("mange_toi" if camp == 0 else "mange_elle")
        if np_ >= FIN and (camp == 0 or self.est_viki(camp)):
            self._live("arrive_toi" if camp == 0 else "arrive_elle")
        self.plateau.update()
        if all(x >= FIN for x in self.pos[camp]):
            self.fini = True
            self.b_de.setEnabled(False)
            return self.fin_joueurs([camp])
        gen = self.gen
        if de == 6:                                     # un 6 : on rejoue
            if self.humain(camp):
                self._info("Un 6 : tu rejoues !" if camp == 0 else tr(f"Un 6 : {self.nom_j(camp)} rejoue !"))
                self.b_de.setEnabled(True)
            else:
                QTimer.singleShot(self.delai(900, 1300), lambda: gen == self.gen and self._robot())
            return
        QTimer.singleShot(500, lambda: gen == self.gen and self._suivant())

    def _suivant(self):
        if self.fini:
            return
        self.tour = (self.tour + 1) % len(self.joueurs)
        self.de, self.jouables = 0, []
        self.son_tour = not self.humain(self.tour)
        self._dit_tour()
        self.plateau.update()
        if self.son_tour:
            self.b_de.setEnabled(False)
            gen = self.gen
            QTimer.singleShot(self.delai(900, 1400), lambda: gen == self.gen and self._robot())
        else:
            self.b_de.setEnabled(True)

    def _a_elle(self):                                  # (ancien nom)
        self._suivant()

    def _robot(self):
        if self.fini:
            return
        self._rouler(self.tour)
        gen = self.gen
        QTimer.singleShot(620, lambda: gen == self.gen and self._robot_fin())

    def _elle(self):                                    # (ancien nom)
        self._robot()

    def _robot_fin(self):
        if self.fini:
            return
        t = self.tour
        self.de = random.randint(1, 6)
        poss = self._possibles(t, self.de)
        self.plateau.update()
        gen = self.gen
        if not poss:
            self._info(f"{self.nom_j(t)} " + tr("a fait") + f" {self.de}…")
            if self.de == 6:
                return QTimer.singleShot(self.delai(900, 1200), lambda: gen == self.gen and self._robot())
            return QTimer.singleShot(self.delai(900, 1200), lambda: gen == self.gen and self._suivant())
        sg = self.siege(t)

        def adversaires():
            for a in self.pos:
                if a != t:
                    for q in self.pos[a]:
                        if 0 <= q <= 50:
                            yield (DEPART[self.siege(a)] + q) % 52

        def danger(n):                                  # (difficile) un autre cheval peut-il me manger là ?
            if not 0 <= n <= 50 or (DEPART[sg] + n) % 52 in SURES:
                return False
            case = (DEPART[sg] + n) % 52
            return any(1 <= (case - c) % 52 <= 6 for c in adversaires())

        def note(i):                                    # on préfère : manger, arriver, sortir, avancer le plus loin
            p = self.pos[t][i]
            n = 0 if p < 0 else p + self.de
            s_ = 0.0
            if self.force == 0:
                return random.random()
            if self.force == 2 and danger(n):
                s_ -= 35
            if self.force == 2 and 0 <= p <= 50 and danger(p) and not danger(n):
                s_ += 25
            if 0 <= n <= 50:
                case = (DEPART[sg] + n) % 52
                if case not in SURES and case in set(adversaires()):
                    s_ += 100
            if n >= FIN:
                s_ += 60
            if p < 0:
                s_ += 40
            return s_ + n * 0.5 + random.random()
        i = max(poss, key=note)
        self._info(f"{self.nom_j(t)} " + tr("a fait") + f" {self.de}.")
        QTimer.singleShot(self.delai(600, 800), lambda de=self.de: gen == self.gen and self.avancer(t, i, de))


# ------------------------------------------------------------------ 🃏 cartes
COULEURS = "♠♥♦♣"
ROUGES = "♥♦"


def nom_rang(r):
    fr = (lang() or "fr").startswith("fr")
    return {11: "V" if fr else "J", 12: "D" if fr else "Q", 13: "R" if fr else "K", 14: "A"}.get(r, str(r))


def paquet():
    p = [(r, c) for c in COULEURS for r in range(2, 15)]
    random.shuffle(p)
    return p


def dessiner_carte(p, rect, carte=None, survol=False, jouable=False, grise=False):
    """Une carte : face (rang + couleur) ou dos décoré si carte est None."""
    rr = rect.width() * 0.1
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 60))
    p.drawRoundedRect(rect.translated(2, 4), rr, rr)
    if carte is None:
        g = QLinearGradient(rect.topLeft(), rect.bottomRight())
        g.setColorAt(0, QColor("#7c5cf0"))
        g.setColorAt(1, QColor("#e86aa8"))
        p.setBrush(g)
        p.setPen(QPen(QColor("#ffffff"), 2))
        p.drawRoundedRect(rect, rr, rr)
        p.setPen(QPen(QColor(255, 255, 255, 70), 1.2))
        inner = rect.adjusted(rect.width() * 0.12, rect.height() * 0.09, -rect.width() * 0.12, -rect.height() * 0.09)
        p.drawRoundedRect(inner, rr * 0.6, rr * 0.6)
        pas = rect.width() * 0.16
        k = inner.left()
        p.save()
        p.setClipRect(inner)
        while k < inner.right() + inner.height():
            p.drawLine(QPointF(k, inner.top()), QPointF(k - inner.height(), inner.bottom()))
            p.drawLine(QPointF(k - inner.height(), inner.top()), QPointF(k, inner.bottom()))
            k += pas
        p.restore()
        return
    rang, coul = carte
    rouge = coul in ROUGES
    p.setBrush(QColor("#f1f1f1") if grise else QColor("#ffffff"))
    p.setPen(QPen(QColor("#0a84ff") if survol else QColor("#55b061") if jouable else QColor("#d9d0d6"),
                  3 if (survol or jouable) else 1.2))
    p.drawRoundedRect(rect, rr, rr)
    ink = QColor("#d12c3f" if rouge else "#1f1a24")
    if grise:
        ink.setAlpha(110)
    p.setPen(ink)
    f = QFont()
    f.setBold(True)
    f.setPixelSize(int(rect.height() * 0.17))
    p.setFont(f)
    coin = QRectF(rect.left() + rect.width() * 0.06, rect.top() + rect.height() * 0.03, rect.width() * 0.34,
                  rect.height() * 0.2)
    p.drawText(coin, Qt.AlignmentFlag.AlignCenter, nom_rang(rang))
    f.setPixelSize(int(rect.height() * 0.14))
    p.setFont(f)
    p.drawText(coin.translated(0, rect.height() * 0.16), Qt.AlignmentFlag.AlignCenter, coul)
    p.save()
    p.translate(rect.center())
    p.rotate(180)
    p.translate(-rect.center())
    f.setPixelSize(int(rect.height() * 0.17))
    p.setFont(f)
    p.drawText(coin, Qt.AlignmentFlag.AlignCenter, nom_rang(rang))
    f.setPixelSize(int(rect.height() * 0.14))
    p.setFont(f)
    p.drawText(coin.translated(0, rect.height() * 0.16), Qt.AlignmentFlag.AlignCenter, coul)
    p.restore()
    f.setPixelSize(int(rect.height() * (0.42 if rang <= 10 or rang == 14 else 0.34)))
    p.setFont(f)
    centre = coul if rang <= 10 or rang == 14 else {11: "♞", 12: "♛", 13: "♚"}[rang] + coul
    p.drawText(rect.adjusted(0, rect.height() * 0.08, 0, -rect.height() * 0.05), Qt.AlignmentFlag.AlignCenter, centre)


class _Table(_Main, QWidget):
    """Un tapis vert, et des cartes qui volent d'un endroit à l'autre (celles de Viki, portées par sa main)."""

    def __init__(self, jeu):
        super().__init__()
        self.jeu = jeu
        self.vols = []                    # (carte, face, depuis, vers, début, durée, elle)
        self.setMouseTracking(True)
        self.horloge = QTimer(self, interval=16, timeout=self._tic)
        self.horloge.start()
        self._main_init()

    def voler(self, carte, depuis, vers, face=True, duree=0.28, retard=0.0, elle=False):
        if elle:
            duree += 0.14                 # (elle prend son temps, qu'on voie sa main)
        self.vols.append((carte, face, depuis, vers, time.monotonic() + retard, duree, elle))

    def carte_tenue(self, p, carte, face=True):
        """La carte qu'on promène, un peu soulevée et penchée."""
        if self.m_pos is None:
            return
        cw, ch = self.taille()
        r = QRectF(self.m_pos.x() - self.m_off.x(), self.m_pos.y() - self.m_off.y(), cw, ch)
        p.save()
        p.translate(r.center())
        p.rotate(max(-12, min(12, (self.m_pos.x() - self.m_depart.x()) * 0.04)) if self.m_depart else 0)
        p.scale(1.06, 1.06)
        p.translate(-r.center())
        dessiner_carte(p, r.translated(0, -6), carte if face else None)
        p.restore()

    def rect_tenu(self, pos):
        cw, ch = self.taille()
        return QRectF(pos.x() - self.m_off.x(), pos.y() - self.m_off.y(), cw, ch)

    def _tic(self):
        if self.vols:
            now = time.monotonic()
            self.vols = [v for v in self.vols if now < v[4] + v[5] + 0.05]
            self.update()
        elif getattr(self, "indice", None) and time.monotonic() - self.indice[1] < 3.2:
            self.update()

    def tapis(self, p):
        w, h = self.width(), self.height()
        g = QRadialGradient(w / 2, h / 2, max(w, h) * 0.7)
        g.setColorAt(0, QColor("#2f8f5b"))
        g.setColorAt(1, QColor("#1c5c3a"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(0, 0, w, h), 18, 18)

    def dessiner_vols(self, p):
        now = time.monotonic()
        for carte, face, a, b, d, du, elle in self.vols:
            u = _lisse((now - d) / du) if now >= d else 0.0
            if now < d:
                continue
            r = QRectF(a.x() + (b.x() - a.x()) * u, a.y() + (b.y() - a.y()) * u, a.width(), a.height())
            dessiner_carte(p, r, carte if face else None)
            if elle and u < 0.97:
                self.dessiner_main(p, QPointF(r.center().x(), r.top() + r.height() * 0.3), ferme=True, elle=True,
                                   taille=int(r.width() * 0.55))

    def en_vol(self):
        return any(time.monotonic() < v[4] + v[5] for v in self.vols)


# ------------------------------------------------------------------ bataille
SIEGES = [(0, 1), (0, -1), (-1, 0), (1, 0)]          # toi en bas, puis en haut, à gauche, à droite


class TableBataille(_Table):
    def taille(self):
        h = min(self.height() * 0.24, self.width() * 0.15)
        return h * 0.7, h

    def places(self):
        cw, ch = self.taille()
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        n = len(self.jeu.joueurs)
        piles, jeux = [], []
        for i in range(n):
            dx, dy = SIEGES[i]
            if dy:
                pile = QPointF(cx + (cw * 1.6 if n == 2 else 0) * dy, cy + dy * (h / 2 - ch / 2 - 30))
                jeu = QPointF(cx, cy + dy * ch * 0.58)
            else:
                pile = QPointF(cx + dx * (w / 2 - cw / 2 - 26), cy)
                jeu = QPointF(cx + dx * cw * 1.25, cy)
            piles.append(QRectF(pile.x() - cw / 2, pile.y() - ch / 2, cw, ch))
            jeux.append(QRectF(jeu.x() - cw / 2, jeu.y() - ch / 2, cw, ch))
        return {"pile": piles, "jeu": jeux, "pile_toi": piles[0]}

    def rect_jeu(self, i, k):
        """La k-ième carte posée devant le joueur i (en bataille, elles se décalent)."""
        r = self.places()["jeu"][i]
        dx, dy = SIEGES[i]
        dec = k * 16
        return r.translated(dec if dy else dx * dec, dy * dec * 0.4 if dy else dec * 0.25)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.tapis(p)
        j, pl = self.jeu, self.places()
        f = QFont()
        f.setBold(True)
        f.setPixelSize(14)
        p.setFont(f)
        for i, r in enumerate(pl["pile"]):
            n = len(j.mains[i])
            dispo = j.phase == "poser" and i in j.en_lice and i not in j.poses
            if dispo and j.humain(i):                      # c'est à lui : son paquet brille
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 214, 102, int(110 + 80 * math.sin(time.monotonic() * 6))))
                p.drawRoundedRect(r.adjusted(-8, -8, 8, 8), 12, 12)
            for k in range(min(4, max(0, (n + 9) // 10))):
                if i == 0 and self.m_prise == "pile" and self.m_bouge and k == min(4, (n + 9) // 10) - 1:
                    continue
                dessiner_carte(p, r.translated(-k * 2, -k * 2), None)
            if not n:
                p.setPen(QPen(QColor(255, 255, 255, 90), 2, Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(r, 8, 8)
            p.setPen(QColor("#ffffff") if n else QColor(255, 255, 255, 120))
            dx, dy = SIEGES[i]
            lab = QRectF(r.left() - 50, r.bottom() + 4 if dy >= 0 else r.top() - 22, r.width() + 100, 18)
            if not dy:
                lab = QRectF(r.left() - 30, r.bottom() + 4, r.width() + 60, 18)
            p.drawText(lab, Qt.AlignmentFlag.AlignCenter, f"{j.emo_j(i)} {j.nom_j(i)} · {n}"
                       + ("  ✓" if i in j.poses and j.phase == "poser" else ""))
        for i, cartes in j.visibles.items():
            for k, (carte, face, arrivee) in enumerate(cartes):
                if time.monotonic() < arrivee:
                    continue                                # (elle est encore en train de voler)
                r = self.rect_jeu(i, k)
                gagne = j.phase == "ramasser" and i == j.gagnant and k == len(cartes) - 1
                if gagne:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(255, 214, 102, 150))
                    p.drawRoundedRect(r.adjusted(-7, -7, 7, 7), 12, 12)
                dessiner_carte(p, r, carte if face else None)
        self.dessiner_vols(p)
        if self.m_prise == "pile" and self.m_bouge:
            self.carte_tenue(p, None, face=False)
        if j.message:
            f.setPixelSize(22)
            p.setFont(f)
            p.setPen(QColor("#ffd166"))
            y = self.height() * 0.5 - (self.taille()[1] * 1.25 if len(j.joueurs) > 2 else self.taille()[1] * 1.3)
            p.drawText(QRectF(0, max(4, y), self.width(), 34), Qt.AlignmentFlag.AlignCenter, j.message)
        if j.phase == "ramasser":
            f.setPixelSize(13)
            p.setFont(f)
            p.setPen(QColor(255, 255, 255, int(170 + 80 * math.sin(time.monotonic() * 4))))
            y = self.height() * 0.5 + self.taille()[1] * (1.25 if len(j.joueurs) > 2 else 1.3) - 30
            p.drawText(QRectF(0, y, self.width(), 22), Qt.AlignmentFlag.AlignCenter,
                       "🧺 " + tr("Clique sur les cartes pour les ramasser"))
        self.dessiner_main(p, taille=44)

    def _tic(self):
        super()._tic()
        if self.jeu.phase in ("ramasser", "poser"):
            self.update()

    def _pile_sous(self, pos):
        for i, r in enumerate(self.places()["pile"]):
            if r.adjusted(-10, -10, 10, 10).contains(pos):
                return i
        return -1

    def _centre(self):
        pl = self.places()
        r = QRectF(pl["jeu"][0])
        for x in pl["jeu"][1:]:
            r = r.united(x)
        return r.adjusted(-40, -30, 40, 30)

    def mouseMoveEvent(self, e):
        i = self._pile_sous(e.position())
        self.m_bouger(e.position(), survol=(i >= 0 and self.jeu.humain(i)) or
                      (self.jeu.phase == "ramasser" and self._centre().contains(e.position())))

    def mousePressEvent(self, e):
        j = self.jeu
        if j.phase == "ramasser" and self._centre().contains(e.position()):
            return j.ramasser()
        i = self._pile_sous(e.position())
        if i == 0 and j.peut_poser(0) and not self.en_vol():
            self.m_prendre("pile", e.position(), self.places()["pile"][0].topLeft())   # on prend sa carte
        elif i > 0 and j.humain(i):
            j.poser(i)                                      # un ami sur ce PC : un clic sur son paquet

    def mouseReleaseEvent(self, e):
        quoi, bouge = self.m_lacher()
        if quoi != "pile":
            return
        if bouge and self.places()["pile"][0].adjusted(-10, -10, 10, 10).contains(e.position()):
            return                                       # reposée sur le paquet : on ne joue pas
        self.jeu.poser(0, self.rect_tenu(e.position()) if bouge else None)


class Bataille(_Fenetre):
    """La bataille : chacun pose sa carte quand il veut, la plus forte remporte le pli… et c'est toi qui
    ramasses quand tu as bien vu. Égalité ? Bataille ! De 2 à 4 joueurs."""
    A_NIVEAUX = False                    # (c'est la chance qui décide)
    MAX_JOUEURS = 4
    A_RYTHME = True

    def __init__(self, comp):
        super().__init__(comp, "Bataille")
        self.resize(680, 640)
        lay = QVBoxLayout(self)
        lay.addWidget(self._entete())
        self.table = TableBataille(self)
        self.table.setMinimumSize(560, 470)
        lay.addWidget(self.table, 1)
        h = QHBoxLayout()
        self.b_ret = QPushButton()
        self.b_ret.setMinimumHeight(40)
        self.b_ret.clicked.connect(self._bouton)
        h.addWidget(self.b_ret, 1)
        self.b_auto = QPushButton("⏩ " + tr("Automatique"))
        self.b_auto.setCheckable(True)
        self.b_auto.toggled.connect(lambda on: self.auto.start(self.delai(1300, 1300)) if on else self.auto.stop())
        h.addWidget(self.b_auto)
        b = QPushButton("🔄 " + tr("Nouvelle partie"))
        b.clicked.connect(self._rejouer)
        h.addWidget(b)
        lay.addLayout(h)
        self.auto = QTimer(self, timeout=self._auto)
        self.phase = "fini"
        self.nouvelle()

    # ---- la partie
    def nouvelle(self):
        n = len(self.joueurs)
        d = paquet()
        while len(d) % n:
            d.pop()                                       # (à 3 : on retire une carte pour que ce soit juste)
        self.mains = {i: d[i::n] for i in range(n)}
        self.visibles = {i: [] for i in range(n)}
        self.pot, self.message, self.tours, self.fini = [], "", 0, False
        self.gagnant, self.gen = None, getattr(self, "gen", 0) + 1
        self._son("melange", 0.6)
        self._info("✋ Prends la carte de ton paquet et pose-la au milieu (ou clique) : la plus forte gagne. L'As est la plus forte !")
        self._manche()

    def _vivants(self):
        return [i for i in range(len(self.joueurs)) if self.mains[i]]

    def _manche(self, lice=None):
        self.en_lice = lice if lice is not None else self._vivants()
        self.poses, self.phase = set(), "poser"
        self._maj_bouton()
        gen = self.gen
        bots = [i for i in self.en_lice if not self.humain(i)]
        for k, i in enumerate(bots):                     # les autres posent chacun à leur tour, sans se presser
            QTimer.singleShot(self.delai(900, 1300) * (k + 1), lambda i=i: gen == self.gen and self.poser(i))
        self.table.update()

    def peut_poser(self, i):
        return self.phase == "poser" and i in self.en_lice and i not in self.poses and not self.fini

    def poser(self, i, depuis=None):
        if not self.peut_poser(i) or not self.mains[i]:
            return
        if isinstance(depuis, bool):
            depuis = None
        carte = self.mains[i].pop(0)
        k = len(self.visibles[i])
        self.visibles[i].append((carte, True, time.monotonic() + (0.42 if self.est_viki(i) else 0.28)))
        self.pot.append(carte)
        self.poses.add(i)
        pl = self.table.places()
        self.table.voler(carte, depuis if isinstance(depuis, QRectF) else pl["pile"][i], self.table.rect_jeu(i, k),
                         elle=self.est_viki(i))
        self._son("carte", 0.5)
        self._maj_bouton()
        if self.poses >= set(self.en_lice):
            gen = self.gen
            QTimer.singleShot(650, lambda: gen == self.gen and self._comparer())

    def _comparer(self):
        hautes = {i: self.visibles[i][-1][0] for i in self.en_lice}
        best = max(c[0] for c in hautes.values())
        tete = [i for i, c in hautes.items() if c[0] == best]
        self.tours += 1
        if len(tete) == 1:
            self.gagnant, self.phase = tete[0], "ramasser"
            self.message = (tr("Tu remportes le pli !") if tete[0] == 0
                            else tr(f"{self.nom_j(tete[0])} remporte le pli !"))
            self._son("bon" if self.humain(tete[0]) else "carte", 0.5)
            if len(self.pot) > 2 and (self.est_viki(tete[0]) or tete[0] == 0) and self.classique():
                self._live("bataille_toi" if tete[0] == 0 else "bataille_elle")
            self._maj_bouton()
            if self.b_auto.isChecked():
                QTimer.singleShot(self.delai(1200, 1200), self.ramasser)
            return self.table.update()
        # bataille ! chacun pose une carte cachée, puis on rejoue entre eux
        self.message = tr("Bataille !")
        self._son("bataille", 0.6)
        if any(self.est_viki(i) for i in tete):
            self._live("bataille")
        encore = [i for i in tete if len(self.mains[i]) >= 2]
        if len(encore) <= 1:                             # plus assez de cartes : celui qui peut encore gagne
            self.gagnant = encore[0] if encore else tete[0]
            self.phase = "ramasser"
            self.message = tr(f"{self.nom_j(self.gagnant)} remporte la bataille !")
            self._maj_bouton()
            return self.table.update()
        for k, i in enumerate(encore):
            def cachee(i=i):
                c = self.mains[i].pop(0)
                self.visibles[i].append((c, False, time.monotonic() + 0.28))
                self.pot.append(c)
                self.table.voler(None, self.table.places()["pile"][i], self.table.rect_jeu(i, len(self.visibles[i]) - 1),
                                 face=False)
                self._son("retourne", 0.4)
            QTimer.singleShot(500 + k * 250, cachee)
        gen = self.gen
        QTimer.singleShot(700 + len(encore) * 250, lambda: gen == self.gen and self._manche(encore))

    def ramasser(self):
        """C'est toi qui décides quand le pli part : on a le temps de bien voir les cartes."""
        if self.phase != "ramasser":
            return
        g = self.gagnant
        cible = self.table.places()["pile"][g]
        for i, cartes in self.visibles.items():
            for k, (c, _f, _a) in enumerate(cartes):
                self.table.voler(c, self.table.rect_jeu(i, k), cible, face=False, retard=k * 0.04)
        random.shuffle(self.pot)
        self.mains[g] += self.pot
        self.pot, self.visibles = [], {i: [] for i in range(len(self.joueurs))}
        self.message, self.phase = "", "attente"
        self._son("melange", 0.35)
        self._info("  ·  ".join(f"{self.nom_j(i)} {len(self.mains[i])}" for i in range(len(self.joueurs))))
        vivants = self._vivants()
        if len(vivants) <= 1 or self.tours >= 250:
            return QTimer.singleShot(500, self._terminer)
        gen = self.gen
        QTimer.singleShot(450, lambda: gen == self.gen and self._manche())

    def _terminer(self):
        if self.fini:
            return
        self.fini, self.phase = True, "fini"
        self.auto.stop()
        self.b_auto.setChecked(False)
        self._maj_bouton()
        m = max(len(v) for v in self.mains.values())
        self.fin_joueurs([i for i, v in self.mains.items() if len(v) == m])

    # ---- le bouton du bas, et le mode automatique
    def _maj_bouton(self):
        if self.phase == "ramasser":
            self.b_ret.setText("🧺 " + tr("Ramasser les cartes"))
            self.b_ret.setEnabled(True)
        else:
            self.b_ret.setText("🂠 " + tr("Poser ma carte"))
            self.b_ret.setEnabled(self.peut_poser(0) if hasattr(self, "en_lice") else False)

    def _bouton(self, *_a):
        if self.phase == "ramasser":
            return self.ramasser()
        self.poser(0)

    def retourner(self, *_a):                           # (ancien nom)
        self._bouton()

    def _auto(self):
        if self.phase == "ramasser":
            return self.ramasser()
        for i in self.en_lice if self.phase == "poser" else []:
            if self.humain(i) and self.peut_poser(i):
                return self.poser(i)


# ------------------------------------------------------------------ huit américain
NOMS_COUL = {"♠": "Pique", "♥": "Cœur", "♦": "Carreau", "♣": "Trèfle"}


class TableHuit(_Table):
    def taille(self):
        h = min(self.height() * 0.23, self.width() * 0.15)
        return h * 0.7, h

    def _main(self):
        """La main qu'on voit en bas : celle du joueur humain qui a l'écran."""
        j = self.jeu
        return j.mains.get(j.vue_j, []) if not j.rideau else []

    def _main_rects(self):
        cw, ch = self.taille()
        n = len(self._main())
        pas = min(cw * 1.05, (self.width() - 40 - cw) / max(1, n - 1)) if n > 1 else 0
        x0 = (self.width() - (pas * (n - 1) + cw)) / 2
        return [QRectF(x0 + k * pas, self.height() - ch - 14, cw, ch) for k in range(n)]

    def sieges(self):
        """Où sont assis les autres : {joueur: (côté, rect du paquet)}."""
        j = self.jeu
        n = len(j.joueurs)
        autres = [(j.vue_j + d) % n for d in range(1, n)]
        cotes = {1: ["haut"], 2: ["gauche", "droite"], 3: ["gauche", "haut", "droite"]}[len(autres)]
        cw, ch = self.taille()
        w, h = self.width(), self.height()
        out = {}
        for i, cote in zip(autres, cotes):
            if cote == "haut":
                r = QRectF(w / 2 - cw / 2, 12, cw, ch)
            elif cote == "gauche":
                r = QRectF(14, h / 2 - ch * 0.9, cw, ch)
            else:
                r = QRectF(w - cw - 14, h / 2 - ch * 0.9, cw, ch)
            out[i] = (cote, r)
        return out

    def places(self):
        cw, ch = self.taille()
        w, h = self.width(), self.height()
        d = {"pioche": QRectF(w / 2 - cw * 1.3, h / 2 - ch / 2, cw, ch),
             "defausse": QRectF(w / 2 + cw * 0.3, h / 2 - ch / 2, cw, ch)}
        for i, (_c, r) in self.sieges().items():
            d[i] = r
        d["elle"] = d.get(1, QRectF(w / 2 - cw / 2, 12, cw, ch))
        return d

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.tapis(p)
        j, pl = self.jeu, self.places()
        cw, ch = self.taille()
        now = time.monotonic()
        f = QFont()
        f.setBold(True)
        f.setPixelSize(13)
        for i, (cote, r) in self.sieges().items():               # les autres joueurs, cartes de dos
            n = len(j.mains[i])
            if j.tour == i and not j.fini:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 214, 102, int(70 + 50 * math.sin(now * 5))))
                zone = r.adjusted(-10, -10, 10, 10)
                if cote == "haut":
                    zone = QRectF(self.width() / 2 - min(self.width() * 0.36, cw * 0.45 * n / 2 + cw / 2) - 10,
                                  2, 2 * min(self.width() * 0.36, cw * 0.45 * n / 2 + cw / 2) + 20, ch + 20)
                p.drawRoundedRect(zone, 14, 14)
            if cote == "haut":
                pas = min(cw * 0.45, (self.width() * 0.6) / max(1, n))
                x0 = self.width() / 2 - (pas * (n - 1) + cw) / 2
                for k in range(n):
                    dessiner_carte(p, QRectF(x0 + k * pas, 12, cw, ch), None)
                lab = QRectF(0, ch + 14, self.width(), 18)
            else:
                pas = min(ch * 0.22, (self.height() * 0.5) / max(1, n))
                for k in range(n):
                    dessiner_carte(p, r.translated(0, k * pas), None)
                lab = QRectF(r.left() - 20, r.top() + (n - 1) * pas + ch + 4, r.width() + 40, 18)
            p.setFont(f)
            p.setPen(QColor("#ffffff"))
            p.drawText(lab, Qt.AlignmentFlag.AlignCenter, f"{j.emo_j(i)} {j.nom_j(i)} · {n}")
        for k in range(min(4, (len(j.pioche) + 9) // 10)):
            dessiner_carte(p, pl["pioche"].translated(-k * 2, -k * 2), None)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(pl["pioche"].adjusted(-20, pl["pioche"].height() + 2, 20, 24), Qt.AlignmentFlag.AlignHCenter,
                   tr("Pioche") + f" · {len(j.pioche)}")
        if j.defausse:
            for k, c in enumerate(j.defausse[-3:-1]):            # les cartes d'avant, un peu décalées
                dessiner_carte(p, pl["defausse"].translated(-10 + k * 5, -6 + k * 3), c)
            dessiner_carte(p, pl["defausse"], j.defausse[-1])
            if j.couleur:
                f.setPixelSize(26)
                p.setFont(f)
                p.setBrush(QColor("#ffffff"))
                p.setPen(Qt.PenStyle.NoPen)
                c = QPointF(pl["defausse"].right() + 26, pl["defausse"].center().y())
                p.drawEllipse(c, 20, 20)
                p.setPen(QColor("#d12c3f" if j.couleur in ROUGES else "#1f1a24"))
                p.drawText(QRectF(c.x() - 20, c.y() - 20, 40, 40), Qt.AlignmentFlag.AlignCenter, j.couleur)
        # le journal : qui a fait quoi (on a le temps de le lire)
        f.setPixelSize(12)
        f.setBold(False)
        p.setFont(f)
        y = self.height() * 0.5 + ch * 0.5 + 26
        for emo, nom, txt, t0 in j.journal[-3:]:
            a = max(0.35, 1 - (now - t0) / 12)
            p.setPen(QColor(255, 255, 255, int(255 * a)))
            p.drawText(QRectF(self.width() / 2 - 160, y, 320, 16), Qt.AlignmentFlag.AlignCenter, f"{emo} {nom} : {txt}")
            y += 16
        f.setBold(True)
        survol = getattr(self, "survol", -1)
        ind = getattr(self, "indice", None)
        if ind and now - ind[1] < 3 and ind[0] == "pioche":
            p.setPen(QPen(QColor(255, 214, 102, int(150 + 100 * math.sin(now * 8))), 4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(pl["pioche"].adjusted(-6, -6, 6, 6), 10, 10)
        main = self._main()
        a_moi = j.a_toi()
        tenue = self.m_prise if isinstance(self.m_prise, int) and self.m_bouge else None
        if tenue is not None and self.m_pos is not None and pl["defausse"].adjusted(-30, -30, 30, 30).contains(
                self.m_pos) and tenue < len(main):
            ok = j.jouable(main[tenue])
            p.setPen(QPen(QColor(85, 176, 97) if ok else QColor(224, 72, 60), 4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(pl["defausse"].adjusted(-6, -6, 6, 6), 10, 10)
        for k, r in enumerate(self._main_rects()):
            c = main[k]
            if k == tenue or self.m_cle_retour() == k:
                p.setPen(QPen(QColor(255, 255, 255, 90), 2, Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(r, 8, 8)
                continue
            if ind and now - ind[1] < 3 and ind[0] == c:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 214, 102, int(120 + 90 * math.sin(now * 8))))
                p.drawRoundedRect(r.adjusted(-6, -20, 6, 6), 12, 12)
            ok = a_moi and j.jouable(c)
            dessiner_carte(p, r.translated(0, -14 if k == survol and ok else 0), c, survol=(k == survol and ok),
                           jouable=ok, grise=not ok and a_moi)
        if j.rideau and not j.fini:                               # 🙈 on passe l'écran à l'ami suivant
            zone = QRectF(20, self.height() - ch - 30, self.width() - 40, ch + 20)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(20, 30, 25, 215))
            p.drawRoundedRect(zone, 16, 16)
            f.setPixelSize(17)
            p.setFont(f)
            p.setPen(QColor("#ffd166"))
            p.drawText(zone.adjusted(0, 8, 0, -zone.height() / 2), Qt.AlignmentFlag.AlignCenter,
                       "🙈 " + tr(f"Au tour de {j.nom_j(j.tour)} !"))
            f.setPixelSize(13)
            f.setBold(False)
            p.setFont(f)
            p.setPen(QColor("#ffffff"))
            p.drawText(zone.adjusted(0, zone.height() / 2, 0, -6), Qt.AlignmentFlag.AlignCenter,
                       tr("Les autres ne regardent pas ? Clique ici pour voir tes cartes."))
        self.dessiner_vols(p)
        if tenue is not None and tenue < len(main):
            self.carte_tenue(p, main[tenue])
        elif self.m_prise == "pioche" and self.m_bouge:
            self.carte_tenue(p, None, face=False)
        self.dessiner_main(p, taille=44)

    def _tic(self):
        super()._tic()
        if self.jeu.rideau or (self.jeu.journal and time.monotonic() - self.jeu.journal[-1][3] < 12) or \
                (not self.jeu.fini and not self.jeu.a_toi()):
            self.update()

    def _sous(self, pos):
        rects = self._main_rects()
        for k in range(len(rects) - 1, -1, -1):
            if rects[k].contains(pos):
                return k
        return -1

    def mouseMoveEvent(self, e):
        s = self._sous(e.position()) if self.m_prise is None else getattr(self, "survol", -1)
        if s != getattr(self, "survol", -1):
            self.survol = s
        self.m_bouger(e.position(), survol=s >= 0 or self.places()["pioche"].contains(e.position()))

    def mousePressEvent(self, e):
        j = self.jeu
        if j.rideau and not j.fini:
            return j.lever_rideau()
        if not j.a_toi() or self.en_vol():
            return
        k = self._sous(e.position())
        if k >= 0:
            return self.m_prendre(k, e.position(), self._main_rects()[k].topLeft())   # on prend la carte
        r = self.places()["pioche"]
        if r.adjusted(-8, -8, 8, 8).contains(e.position()):
            self.m_prendre("pioche", e.position(), r.topLeft())

    def mouseReleaseEvent(self, e):
        quoi, bouge = self.m_lacher()
        j = self.jeu
        q = e.position()
        main = self._main()
        if quoi == "pioche":
            cw, ch = self.taille()
            if not bouge or q.y() > self.height() - ch * 1.6:     # tirée jusqu'à ta main (ou cliquée)
                return j.piocher()
            r = self.places()["pioche"]
            return self.m_renvoyer(lambda p, c: dessiner_carte(p, QRectF(c.x() - cw / 2, c.y() - ch / 2, cw, ch)),
                                   q, r.center())
        if not isinstance(quoi, int) or quoi >= len(main):
            return
        if not bouge:
            return j.jouer(quoi)
        r = self.rect_tenu(q)
        cw, ch = self.taille()
        vise = self.places()["defausse"].adjusted(-cw * 0.6, -ch * 0.5, cw * 0.6, ch * 0.5)
        if vise.contains(q) and j.jouable(main[quoi]):
            return j.jouer(quoi, depuis=r)
        carte = main[quoi]
        if vise.contains(q):
            j._info("Elle ne va pas là : même couleur ou même valeur (ou un 8) !")
        dest = self._main_rects()[quoi]
        self.m_renvoyer(lambda p, c: dessiner_carte(p, QRectF(c.x() - cw / 2, c.y() - ch / 2, cw, ch), carte),
                        r.center(), dest.center(), cle=quoi)


class HuitAmericain(_Fenetre):
    """Le huit américain : même couleur ou même valeur que la carte du dessus. Le 8 change la couleur.
    Le premier qui n'a plus de cartes gagne. De 2 à 4 joueurs (des amis sur ce PC : chacun son tour, l'écran
    se cache entre deux)."""
    MAX_JOUEURS = 4
    A_RYTHME = True

    def __init__(self, comp):
        super().__init__(comp, "Huit américain")
        self.resize(720, 640)
        lay = QVBoxLayout(self)
        lay.addWidget(self._entete())
        self.table = TableHuit(self)
        self.table.setMinimumSize(620, 480)
        lay.addWidget(self.table, 1)
        self._barre(lay)
        self.nouvelle()

    # ---- qui joue
    def a_toi(self):
        """C'est à un humain de jouer, et c'est bien lui qui a l'écran ?"""
        return not self.fini and self.humain(self.tour) and self.tour == self.vue_j and not self.rideau

    @property
    def son_tour(self):
        return not self.a_toi()

    def lever_rideau(self):
        self.rideau = False
        self.vue_j = self.tour
        self._son("retourne", 0.4)
        self._info(tr(f"À toi, {self.nom_j(self.tour)} !") if self.tour else "À toi !")
        self.table.update()

    def _noter(self, i, txt):
        self.journal.append((self.emo_j(i), self.nom_j(i), txt, time.monotonic()))
        del self.journal[:-6]

    @staticmethod
    def _nom_carte(c):
        return nom_rang(c[0]) + c[1]

    def nouvelle(self):
        self.gen = getattr(self, "gen", 0) + 1
        n = len(self.joueurs)
        self.pioche = paquet()
        nb = 7 if n <= 2 else 6 if n == 3 else 5
        self.mains = {i: [self.pioche.pop() for _ in range(nb)] for i in range(n)}
        for i in range(n):
            self._trier(i)
        d = self.pioche.pop()
        while d[0] == 8:
            self.pioche.insert(0, d)
            d = self.pioche.pop()
        self.defausse, self.couleur, self.fini, self.a_pioche = [d], "", False, False
        self.tour, self.vue_j, self.rideau, self.attente_carte = 0, 0, False, None
        self.journal = []
        self.manque = {i: set() for i in range(n)}          # les couleurs qu'il n'avait pas (on s'en souvient)
        self.manque_toi = self.manque[0]
        self.table.indice = None
        self._son("melange", 0.6)
        self._info("✋ Pose sur la défausse une carte de la même couleur ou de la même valeur. Le 8 change la couleur ! "
                   "Rien à jouer ? Tire une carte de la pioche.")
        self.table.update()

    def _trier(self, i):
        self.mains[i].sort(key=lambda c: (COULEURS.index(c[1]), c[0]))

    def _dessus(self):
        return self.defausse[-1]

    def jouable(self, c):
        d = self._dessus()
        return c[0] == 8 or c[1] == (self.couleur or d[1]) or c[0] == d[0]

    def _remplir_pioche(self):
        if not self.pioche and len(self.defausse) > 1:
            self.pioche = self.defausse[:-1]
            random.shuffle(self.pioche)
            self.defausse = self.defausse[-1:]
            self._son("melange", 0.4)

    def _siege(self, i):
        pl = self.table.places()
        return pl.get(i, pl["elle"])

    # ---- toi (ou l'ami qui a l'écran)
    def indice(self):
        if not self.a_toi():
            return
        main = self.mains[self.tour]
        ok = [k for k, c in enumerate(main) if self.jouable(c)]
        if not ok:
            self._info("💡 " + tr("Rien à jouer : pioche !"))
            self.table.indice = ("pioche", time.monotonic())
        else:
            compte = {k: sum(1 for c in main if c[1] == k) for k in COULEURS}
            k = max(ok, key=lambda i: (main[i][0] != 8, compte[main[i][1]], main[i][0]))
            self.table.indice = (main[k], time.monotonic())
            self._info("💡 " + tr("Joue la carte qui brille (garde tes 8 pour la fin) !"))
        self._son("bon", 0.3)
        self.table.update()

    def jouer(self, k, depuis=None):
        if not self.a_toi() or self.table.en_vol():
            return
        self.table.indice = None
        i = self.tour
        c = self.mains[i][k]
        if not self.jouable(c):
            self._son("faux", 0.3)
            return
        r = depuis or self.table._main_rects()[k]
        self.mains[i].pop(k)
        self.table.voler(c, r, self.table.places()["defausse"])
        self._son("carte", 0.6)
        if c[0] == 8:
            from PyQt6.QtWidgets import QMenu
            m = QMenu(self)
            for coul in COULEURS:
                m.addAction(f"{coul}  " + tr(NOMS_COUL[coul]), lambda cc=coul: self._apres(c, cc, i))
            QTimer.singleShot(300, lambda: m.exec(self.cursor().pos()) or (not self.couleur and self._dessus() != c
                                                                          and self._apres(c, c[1], i)))
            return
        QTimer.singleShot(280, lambda: self._apres(c, "", i))

    def piocher(self):
        if not self.a_toi() or self.table.en_vol():
            return
        i = self.tour
        main = self.mains[i]
        if any(self.jouable(c) for c in main):
            self._info("Tu as une carte à jouer (en vert) !")
            return self._son("faux", 0.3)
        self.manque[i].add(self.couleur or self._dessus()[1])
        if self.a_pioche:                              # déjà pioché et toujours rien : on passe
            self.a_pioche = False
            self._noter(i, tr("passe son tour"))
            self._info("Tu passes. À elle…" if self.classique() else tr("Tu passes."))
            return self._suivant()
        self._remplir_pioche()
        if not self.pioche:
            self._noter(i, tr("passe son tour"))
            return self._suivant()
        c = self.pioche.pop()
        main.append(c)
        self._trier(i)
        self.table.voler(c, self.table.places()["pioche"], self.table._main_rects()[main.index(c)])
        self._son("retourne", 0.5)
        self.a_pioche = True
        self._noter(i, tr("pioche une carte"))
        if not any(self.jouable(x) for x in main):
            self._info("Toujours rien… clique encore sur la pioche pour passer ton tour.")
        else:
            self._info("Tu peux la jouer !")
        self.table.update()

    # ---- après chaque carte posée
    def _apres(self, c, couleur, i):
        if self.fini:
            return
        if self._dessus() != c:
            self.defausse.append(c)
        self.attente_carte = None
        self.couleur = couleur if c[0] == 8 else ""
        self.a_pioche = False
        self._noter(i, self._nom_carte(c) + (f" → {couleur}" if c[0] == 8 else ""))
        self.table.update()
        main = self.mains[i]
        if not main:
            self.fini = True
            return self.fin_joueurs([i])
        if len(main) == 1 and (i == 0 or self.est_viki(i)):
            self._live("derniere_toi" if i == 0 else "derniere_elle")
        self._suivant()

    def _suivant(self):
        self.tour = (self.tour + 1) % len(self.joueurs)
        self.a_pioche = False
        t = self.tour
        if self.humain(t):
            if t != self.vue_j:                       # un autre humain : on cache les cartes le temps de passer l'écran
                self.rideau = True
                self._info(tr(f"Au tour de {self.nom_j(t)} !"))
            else:
                self._info("À toi !" + (f"  (" + tr("couleur demandée :") + f" {self.couleur})" if self.couleur else ""))
            return self.table.update()
        self._info("À elle de jouer…" if self.est_viki(t) and self.classique() else tr(f"À {self.nom_j(t)} de jouer !"))
        gen = self.gen
        QTimer.singleShot(self.delai(1500, 2300), lambda: gen == self.gen and self._robot())
        self.table.update()

    # ---- les autres (Viki et les ordinateurs) : ils prennent leur temps
    def _robot(self):
        if self.fini:
            return
        i = self.tour
        main = self.mains[i]
        ok = [c for c in main if self.jouable(c) and c[0] != 8]
        huit = [c for c in main if c[0] == 8]
        place = self._siege(i)
        if not ok and not huit:
            self._remplir_pioche()
            if self.pioche and not self.a_pioche:
                c = self.pioche.pop()
                main.append(c)
                self.a_pioche = True
                self.table.voler(None, self.table.places()["pioche"], place, face=False, elle=self.est_viki(i))
                self._son("retourne", 0.4)
                self._noter(i, tr("pioche une carte"))
                if self.est_viki(i):
                    self._live("pioche_elle")
                self.table.update()
                gen = self.gen
                if self.jouable(c):
                    return QTimer.singleShot(self.delai(1200, 1700), lambda: gen == self.gen and self._robot())
            self._noter(i, tr("passe son tour"))
            return QTimer.singleShot(self.delai(700, 900), self._suivant)
        compte = {k: sum(1 for c in main if c[1] == k) for k in COULEURS}
        suivant = (i + 1) % len(self.joueurs)
        piege = self.manque.get(suivant, set()) if self.force == 2 else set()   # difficile : ce qui manque au suivant
        if ok and self.force == 0:
            c, couleur = random.choice(ok), ""
        elif ok:
            c = max(ok, key=lambda x: (x[1] in piege, compte[x[1]], x[0]))
            couleur = ""
        else:
            c = huit[0]
            reste = [x for x in main if x != c]
            couleur = max(COULEURS, key=lambda k: (k in piege, sum(1 for x in reste if x[1] == k))) if reste else c[1]
            if self.est_viki(i):
                self._live("huit_elle")
        main.remove(c)
        self.attente_carte = c
        self.table.voler(c, place, self.table.places()["defausse"], elle=self.est_viki(i))
        self._son("carte", 0.6)
        QTimer.singleShot(460, lambda: self._apres(c, couleur, i))

    def _elle(self):                                   # (ancien nom)
        self._robot()


# ------------------------------------------------------------------ morpion
class Morpion(_Fenetre):
    """Toi ✕, elle ○. En difficile, elle ne perd jamais (essaie quand même !)."""
    THEMES = THEMES_MORPION
    LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

    def __init__(self, comp):
        super().__init__(comp, "Morpion")
        self.resize(440, 560)
        from extras import MorpionVue
        lay = QVBoxLayout(self)
        lay.addWidget(self._entete())
        self.board, self.over, self.ligne_gagnante = [""] * 9, False, ()
        self.vue = MorpionVue(self)
        lay.addWidget(self.vue, 1)
        self._barre(lay)
        self.toi_commence = True
        self._niveau()
        self.nouvelle()

    def _niveau(self):
        self.level = (0.35, 0.8, 1.0)[self.force]

    def nouvelle(self):
        self.board, self.over, self.ligne_gagnante, self.historique = [""] * 9, False, (), []
        self.son_tour = not self.toi_commence
        self.toi_commence = not self.toi_commence
        self.vue.poses = {}
        self.vue.indice = None
        if self.humain(1):
            self._info(tr(f"{self.nom_j(0)} : ✕   ·   {self.nom_j(1)} : ○") + "   ·   "
                       + tr(f"À {self.nom_j(1 if self.son_tour else 0)} de jouer !"))
        else:
            self._info("Tu as les ✕. Aligne-en trois !" if not self.son_tour else "Elle commence !")
        self.vue.update()
        if self.son_tour and not self.humain(1):
            QTimer.singleShot(600, self._elle)

    def _gagnant(self, b):
        for a, c, d in self.LINES:
            if b[a] and b[a] == b[c] == b[d]:
                return b[a], (a, c, d)
        return ("nul", ()) if all(b) else (None, ())

    def _minimax(self, b, moi):
        w, _ = self._gagnant(b)
        if w == "○":
            return 1, None
        if w == "✕":
            return -1, None
        if w == "nul":
            return 0, None
        best = (-2, None) if moi else (2, None)
        for i in range(9):
            if not b[i]:
                b[i] = "○" if moi else "✕"
                sc, _ = self._minimax(b, not moi)
                b[i] = ""
                if (moi and sc > best[0]) or (not moi and sc < best[0]):
                    best = (sc, i)
        return best

    def _menace(self, v):
        for a, c, d in self.LINES:
            cases = [self.board[a], self.board[c], self.board[d]]
            if cases.count(v) == 2 and cases.count("") == 1:
                return True
        return False

    def play(self, i):
        if self.over or self.board[i] or (self.son_tour and not self.humain(1)):
            return
        self.historique.append(list(self.board))
        self.vue.indice = None
        self.board[i] = "○" if self.son_tour else "✕"
        self.vue.poses[i] = time.monotonic()
        self._son("pose", 0.6)
        if self.humain(1):                               # à deux sur ce PC : chacun son tour
            if not self._verif():
                self.son_tour = not self.son_tour
                self._info(tr(f"À {self.nom_j(1 if self.son_tour else 0)} de jouer !")
                           + ("  (○)" if self.son_tour else "  (✕)"))
            return
        if not self._verif():
            self.son_tour = True
            self._info("À elle de jouer…")
            self._live("menace_toi" if self._menace("✕") else "reflechit")
            QTimer.singleShot(random.randint(700, 1200), self._elle)

    def _elle(self):
        if self.over:
            return
        libres = [k for k in range(9) if not self.board[k]]
        if not libres:
            return
        i = self._minimax(list(self.board), True)[1] if random.random() < self.level else random.choice(libres)
        if i is None:
            i = random.choice(libres)
        self.board[i] = "○"
        self.vue.poses[i] = time.monotonic()
        self._son("pose", 0.6)
        self.son_tour = False
        if not self._verif():
            self._info("À toi !")
            self._live("menace_elle" if self._menace("○") else "joue_elle")

    def _verif(self):
        w, ligne = self._gagnant(self.board)
        if not w:
            return False
        self.over = True
        if ligne:
            self.ligne_gagnante, self.vue.gagne_t = ligne, time.monotonic()
        self.fin_joueurs([0] if w == "✕" else [1] if w == "○" else [])
        return True

    def indice(self):
        if self.over or self.son_tour:
            return
        i = self._minimax(list(self.board), False)[1]
        if i is not None:
            self.vue.indice = (i, time.monotonic())
            self._info("💡 " + tr("Essaie la case qui brille !"))
            self._son("bon", 0.3)

    def annuler(self):
        if self.son_tour or not self.historique:
            return
        self.board = self.historique.pop()
        self.over, self.ligne_gagnante = False, ()
        self.vue.poses = {k: 0 for k in range(9) if self.board[k]}
        if self.bandeau is not None:
            self.bandeau.hide()
        self._info("Coup annulé. À toi !")
        self._son("carte", 0.4)


# ------------------------------------------------------------------ pierre, feuille, ciseaux
PFC_EMO = {"pierre": "✊", "feuille": "✋", "ciseaux": "✌️"}
PFC_BAT = {"pierre": "ciseaux", "feuille": "pierre", "ciseaux": "feuille"}   # ce que chacun bat
PFC_CONTRE = {v: k for k, v in PFC_BAT.items()}                               # ce qui bat chacun


class ArenePFC(QWidget):
    def __init__(self, jeu):
        super().__init__()
        self.jeu = jeu
        self.setMinimumSize(460, 260)
        self.t0 = 0.0
        self.horloge = QTimer(self, interval=16, timeout=self.update)
        self.horloge.start()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        g = QLinearGradient(0, 0, w, h)
        g.setColorAt(0, QColor("#ffe7f0"))
        g.setColorAt(1, QColor("#e8e4ff"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(0, 0, w, h), 20, 20)
        j = self.jeu
        t = time.monotonic() - j.debut
        compte = j.etat == "compte"
        f = QFont()
        for cote, choix in ((0, j.choix_elle), (1, j.choix_toi)):
            cx = w * (0.27 if cote == 0 else 0.73)
            cy = h * 0.5
            if compte:
                cy += abs(math.sin(t * math.pi / 0.45)) * -28
                emo = "✊"
            else:
                emo = PFC_EMO.get(choix, "❔") if j.etat != "cache" else ("🤫" if choix else "❔")
            p.setBrush(QColor(255, 255, 255, 190))
            p.drawEllipse(QPointF(w * (0.27 if cote == 0 else 0.73), h * 0.5), h * 0.3, h * 0.3)
            f.setPixelSize(int(h * 0.34))
            p.setFont(f)
            p.setPen(QColor("#000000"))
            if cote == 1:
                p.save()
                p.translate(cx, cy)
                p.scale(-1, 1)
                p.drawText(QRectF(-h * 0.3, -h * 0.3, h * 0.6, h * 0.6), Qt.AlignmentFlag.AlignCenter, emo)
                p.restore()
            else:
                p.drawText(QRectF(cx - h * 0.3, cy - h * 0.3, h * 0.6, h * 0.6), Qt.AlignmentFlag.AlignCenter, emo)
            f.setPixelSize(14)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#4a2f3d"))
            p.drawText(QRectF(cx - 90, h * 0.84, 180, 24), Qt.AlignmentFlag.AlignCenter,
                       (j.comp.char.get("name", "Viki") if cote == 0 else tr("Toi")) if j.classique()
                       else j.nom_j(1 if cote == 0 else 0))
            f.setBold(False)
        f.setPixelSize(30)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#b0336a"))
        if compte:
            mot = (tr("Pierre…"), tr("Feuille…"), tr("Ciseaux !"))[min(2, int(t / 0.45))]
            p.drawText(QRectF(0, 8, w, 44), Qt.AlignmentFlag.AlignCenter, mot)
        elif j.resultat:
            p.drawText(QRectF(0, 8, w, 44), Qt.AlignmentFlag.AlignCenter, j.resultat)
        # les manches gagnées (premier à 3)
        for k in range(3):
            for cote, n, coul in ((0, j.manches[1], "#e0483c"), (1, j.manches[0], "#3a6fd8")):
                x = w * (0.27 if cote == 0 else 0.73) + (k - 1) * 22
                p.setPen(QPen(QColor(coul), 2))
                p.setBrush(QColor(coul) if k < n else Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(x, h * 0.13 + 30), 7, 7)


class PierreFeuilleCiseaux(_Fenetre):
    """Le premier à 3 manches. En difficile, elle repère tes habitudes !"""
    CLE = "pfc"

    def __init__(self, comp):
        super().__init__(comp, "Pierre, feuille, ciseaux")
        self.resize(560, 520)
        lay = QVBoxLayout(self)
        lay.addWidget(self._entete())
        self.arene = ArenePFC(self)
        lay.addWidget(self.arene, 1)
        h = QHBoxLayout()
        self.boutons = []
        for k, (cle, emo) in enumerate(PFC_EMO.items()):
            b = QPushButton(f"{emo}\n{tr(cle.capitalize())}")
            b.setMinimumHeight(78)
            f = b.font()
            f.setPointSize(f.pointSize() + 6)
            b.setFont(f)
            b.setToolTip(tr("Touche") + f" {k + 1}")
            b.clicked.connect(lambda _=False, c=cle: self.jouer(c))
            h.addWidget(b)
            self.boutons.append(b)
        lay.addLayout(h)
        self._barre(lay)
        self.historique = []
        self.nouvelle()

    def nouvelle(self):
        self.manches, self.etat, self.resultat = [0, 0], "attente", ""
        self.choix_toi = self.choix_elle = ""
        self.debut = time.monotonic()
        self.info.setText(tr("Choisis ton coup ! (touches 1, 2, 3)") + " · " + tr("Le premier à 3 manches gagne."))
        self._maj_scores()

    def keyPressEvent(self, e):
        k = {"1": "pierre", "2": "feuille", "3": "ciseaux", "7": "pierre", "8": "feuille", "9": "ciseaux"}.get(e.text())
        if k:
            self.jouer(k)

    def _choix_elle(self):
        h = self.historique
        if self.force == 0 or len(h) < 2:
            return random.choice(list(PFC_EMO))
        if self.force == 1:                             # elle contre parfois ton dernier coup
            return PFC_CONTRE[h[-1]] if random.random() < 0.4 else random.choice(list(PFC_EMO))
        suites = {}                                     # difficile : après tel coup, que joues-tu ensuite ?
        for a, b in zip(h, h[1:]):
            if a == h[-1]:
                suites[b] = suites.get(b, 0) + 1
        pari = max(suites, key=suites.get) if suites else max(set(h), key=h.count)
        return PFC_CONTRE[pari] if random.random() < 0.8 else random.choice(list(PFC_EMO))

    def jouer(self, c):
        if self.etat == "compte" or self.manches[0] >= 3 or self.manches[1] >= 3:
            return
        if self.humain(1):                               # à deux : chacun choisit en secret, l'un après l'autre
            if self.etat != "cache":
                self.choix_toi, self.choix_elle, self.etat, self.resultat = c, "", "cache", ""
                self._son("carte", 0.4)
                return self._info(tr(f"C'est noté, {self.nom_j(0)} ! {self.nom_j(1)}, à toi de choisir en secret.")
                                  + " " + tr("(touches 7, 8, 9)"))
            self.choix_elle = c
            self.etat, self.resultat, self.debut = "compte", "", time.monotonic()
            for k in range(3):
                QTimer.singleShot(k * 450, lambda: self._son("pose", 0.5))
            return QTimer.singleShot(1400, self._reveler)
        self.choix_toi, self.choix_elle = c, self._choix_elle()
        self.historique.append(c)
        self.etat, self.resultat, self.debut = "compte", "", time.monotonic()
        for k in range(3):
            QTimer.singleShot(k * 450, lambda: self._son("pose", 0.5))
        QTimer.singleShot(1400, self._reveler)

    def _reveler(self):
        self.etat = "vu"
        a, b = self.choix_toi, self.choix_elle
        if a == b:
            self.resultat = tr("Égalité !")
            self._son("nul", 0.5)
        elif PFC_BAT[a] == b:
            self.manches[0] += 1
            self.resultat = tr("Manche pour toi !") if self.classique() else tr(f"Manche pour {self.nom_j(0)} !")
            self._son("bon", 0.6)
            self._live("pfc_toi")
        else:
            self.manches[1] += 1
            self.resultat = tr("Manche pour elle !") if self.classique() else tr(f"Manche pour {self.nom_j(1)} !")
            self._son("faux", 0.5)
            self._live("pfc_elle")
        self._info(f"{PFC_EMO[b]} {tr(b.capitalize())}  ·  " + (tr("Toi") if self.classique() else self.nom_j(0))
                   + f" {self.manches[0]} – {self.manches[1]} {self.nom_j(1)}")
        if 3 in self.manches:
            self.fin_joueurs([0] if self.manches[0] == 3 else [1])


# ------------------------------------------------------------------ devine le nombre
class JaugeNombre(QWidget):
    def __init__(self, jeu):
        super().__init__()
        self.jeu = jeu
        self.setMinimumSize(460, 200)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        j = self.jeu
        p.setPen(Qt.PenStyle.NoPen)
        g = QLinearGradient(0, 0, w, 0)
        g.setColorAt(0, QColor("#dbeafe"))
        g.setColorAt(1, QColor("#ffe4e6"))
        p.setBrush(g)
        p.drawRoundedRect(QRectF(0, 0, w, h), 20, 20)
        x0, x1, y = 30.0, w - 30.0, h * 0.55
        pos = lambda v: x0 + (x1 - x0) * (v - j.mini) / max(1, j.maxi - j.mini)
        p.setBrush(QColor("#e9e2f5"))
        p.drawRoundedRect(QRectF(x0, y - 8, x1 - x0, 16), 8, 8)
        p.setBrush(QColor("#7c5cf0"))                    # la zone où il peut encore être
        p.drawRoundedRect(QRectF(pos(j.bas), y - 8, max(8, pos(j.haut) - pos(j.bas)), 16), 8, 8)
        f = QFont()
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(QColor("#6f5563"))
        p.drawText(QRectF(x0 - 20, y + 14, 40, 18), Qt.AlignmentFlag.AlignCenter, str(j.mini))
        p.drawText(QRectF(x1 - 20, y + 14, 40, 18), Qt.AlignmentFlag.AlignCenter, str(j.maxi))
        for k, (v, sens, *_q) in enumerate(j.essais):
            x = pos(v)
            coul = QColor("#3a6fd8" if sens < 0 else "#e0483c" if sens > 0 else "#1d9e75")
            p.setPen(QPen(coul, 3))
            p.drawLine(QPointF(x, y - 18), QPointF(x, y + 10))
            f.setPixelSize(12 if k < len(j.essais) - 1 else 15)
            f.setBold(k == len(j.essais) - 1)
            p.setFont(f)
            p.drawText(QRectF(x - 30, y - 40, 60, 20), Qt.AlignmentFlag.AlignCenter, str(v))
        f.setPixelSize(26)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#2e1624"))
        p.drawText(QRectF(0, 10, w, 40), Qt.AlignmentFlag.AlignCenter, j.chaleur)
        p.setPen(QColor("#b0336a"))
        f.setPixelSize(15)
        p.setFont(f)
        p.drawText(QRectF(0, h - 32, w, 24), Qt.AlignmentFlag.AlignCenter,
                   "♥ " * max(0, j.max_essais - len(j.essais)))


class DevineNombre(_Fenetre):
    """Elle pense à un nombre : à toi de le trouver, avec « plus haut / plus bas » et le chaud-froid."""
    CLE = "nombre"
    SOLO = True
    MIN_JOUEURS, MAX_JOUEURS = 1, 4

    def __init__(self, comp):
        super().__init__(comp, "Devine le nombre")
        self.resize(540, 460)
        lay = QVBoxLayout(self)
        lay.addWidget(self._entete())
        self.jauge = JaugeNombre(self)
        lay.addWidget(self.jauge, 1)
        from PyQt6.QtWidgets import QSpinBox
        h = QHBoxLayout()
        self.champ = QSpinBox()
        f = self.champ.font()
        f.setPointSize(f.pointSize() + 6)
        self.champ.setFont(f)
        self.champ.setMinimumHeight(44)
        h.addWidget(self.champ, 1)
        self.b_ok = QPushButton("🎯 " + tr("Proposer"))
        self.b_ok.setMinimumHeight(44)
        self.b_ok.clicked.connect(self.proposer)
        h.addWidget(self.b_ok)
        lay.addLayout(h)
        self._barre(lay)
        self.nouvelle()

    def _niveau(self):
        self.nouvelle()

    def nouvelle(self):
        self.mini, self.maxi, self.max_essais = ((1, 50, 8), (1, 100, 8), (1, 1000, 12))[self.force]
        self.secret = random.randint(self.mini, self.maxi)
        self.bas, self.haut, self.essais, self.fini, self.chaleur = self.mini, self.maxi, [], False, "🤔"
        self.tour = 0
        if len(self.joueurs) > 1:
            self.max_essais += 4 * (len(self.joueurs) - 1)
        self.champ.setRange(self.mini, self.maxi)
        self.champ.setValue((self.mini + self.maxi) // 2)
        self.champ.setFocus()
        self._info(f"J'ai choisi un nombre entre {self.mini} et {self.maxi}. Tu as {self.max_essais} essais !")
        if len(self.joueurs) > 1:
            self.info.setText(self.info.text() + "\n" + tr("Chacun son tour : le premier qui trouve gagne !"))
        self.jauge.update()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.proposer()

    def indice(self):
        if self.fini:
            return
        self._info("💡 " + ("Petit indice : il est pair." if self.secret % 2 == 0 else "Petit indice : il est impair."))
        self._son("bon", 0.3)

    def _robot(self):
        if self.fini or self.humain(self.tour):
            return
        ecart = (self.haut - self.bas) * (0.35, 0.18, 0.04)[self.force]
        v = int(round((self.bas + self.haut) / 2 + random.uniform(-ecart, ecart)))
        self.proposer(robot=True, v=max(self.bas, min(self.haut, v)))

    def proposer(self, robot=False, v=None):
        if self.fini:
            return
        multi = len(self.joueurs) > 1
        if multi and not robot and not self.humain(self.tour):
            return
        v = self.champ.value() if v is None else v
        sens = (v > self.secret) - (v < self.secret)
        self.essais.append((v, sens, self.tour))
        ecart = abs(v - self.secret) / max(1, self.maxi - self.mini)
        if sens == 0:
            self.chaleur = "🎉 " + tr("Trouvé !")
            self.fini = True
            self.jauge.update()
            self._son("paire", 0.6)
            return self.fin_joueurs([self.tour])
        if sens > 0:
            self.haut = min(self.haut, v - 1)
        else:
            self.bas = max(self.bas, v + 1)
        self.chaleur = ("🔥 " + tr("Brûlant !") if ecart < 0.03 else "♨️ " + tr("Chaud !") if ecart < 0.1 else
                        "🌤️ " + tr("Tiède…") if ecart < 0.25 else "❄️ " + tr("Froid !"))
        self._info(("⬆️ " + tr("Plus haut !")) if sens < 0 else ("⬇️ " + tr("Plus bas !")))
        if multi:
            self.info.setText(f"{self.emo_j(self.tour)} {self.nom_j(self.tour)} : {v} — " + self.info.text())
        self._son("pose", 0.5)
        if ecart < 0.03:
            self._live("brulant")
        self.champ.setValue((self.bas + self.haut) // 2)
        self.jauge.update()
        if len(self.essais) >= self.max_essais:
            self.fini = True
            self.chaleur = tr(f"C'était {self.secret} !")
            self.jauge.update()
            return self.fin_joueurs([])
        if multi:
            self.tour = (self.tour + 1) % len(self.joueurs)
            self.info.setText(self.info.text() + "\n" + (tr("À toi !") if self.tour == 0
                                                          else tr(f"À {self.nom_j(self.tour)} de jouer !")))
            if not self.humain(self.tour):
                QTimer.singleShot(self.delai(1100, 1700), self._robot)
