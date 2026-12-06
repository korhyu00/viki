"""📅 Le journal de la semaine avec Viki : une jolie carte, le dimanche soir (ou quand tu la demandes),
qui résume ce que vous avez fait ensemble — sport, jeux (avec leurs vrais noms), récoltes, poissons, lecture —
et un petit mot gentil de Viki. Tout est calculé sur ton PC, à partir des compteurs de Viki."""
import datetime
import random

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

try:
    from i18n import tr
except Exception:                                    # pragma: no cover
    def tr(t):
        return t

# (compteur, icône, libellé au singulier, au pluriel)
CASES = [("sport", "💪", "séance de sport", "séances de sport"),
         ("recoltes", "🧺", "récolte au jardin", "récoltes au jardin"),
         ("poissons", "🐟", "poisson pêché", "poissons pêchés"),
         ("phrases_lues", "📖", "min de lecture", "min de lecture"),
         ("jeux", "🎲", "partie avec Viki", "parties avec Viki"),
         ("concentration_min", "🎯", "min de concentration", "min de concentration"),
         ("messages", "💬", "message échangé", "messages échangés"),
         ("histoires", "🌙", "histoire du soir", "histoires du soir")]
MOTS = {
    "sport": ["Tu t'es bougé cette semaine, je suis fière de toi ! 💪", "Ton corps te dit merci pour le sport !"],
    "jardin": ["Notre jardin a bien poussé grâce à toi. 🌱"],
    "peche": ["Quelle belle semaine de pêche ! 🎣"],
    "jeux": ["Tu as bien joué cette semaine, mais pense aussi à faire des pauses. 🎮"],
    "calme": ["On s'est peu vus cette semaine… J'espère que tu vas bien. Je suis là quand tu veux. 💜"],
    "general": ["Merci pour cette semaine passée ensemble. 💜", "Une nouvelle semaine commence : on va faire de belles "
                "choses !", "Prends soin de toi, tu le mérites. 🌸"],
}


def calculer(comp):
    """-> {"cases": [(icône, nombre, libellé)], "jeux": [(nom, secondes)], "mot": str, "semaine": str}"""
    st = comp.cfg.get("stats", {})
    old = (comp.cfg.get("stats_bilan") or {}).get("compteurs", {})
    d = {k: st.get(k, 0) - old.get(k, 0) for k in st if isinstance(st.get(k), (int, float))}
    cases = []
    for k, ico, un, plus in CASES:
        v = int(d.get(k, 0))
        if k == "phrases_lues":
            v = v * 6 // 60
        if v > 0:
            cases.append((ico, v, tr(un if v == 1 else plus)))
    jeux = []
    try:
        if getattr(comp, "games", None):
            import extras
            fus = {}
            for k, v in comp.games.week():
                nk = extras.joli_nom_jeu(k) if hasattr(extras, "joli_nom_jeu") else k
                fus[nk] = fus.get(nk, 0) + v
            jeux = sorted(fus.items(), key=lambda kv: -kv[1])[:4]
    except Exception:
        jeux = []
    r = random.Random(datetime.date.today().isoformat())
    mots = []
    if d.get("sport", 0) > 0:
        mots.append(r.choice(MOTS["sport"]))
    if d.get("recoltes", 0) >= 3:
        mots.append(r.choice(MOTS["jardin"]))
    if d.get("poissons", 0) >= 5:
        mots.append(r.choice(MOTS["peche"]))
    if sum(v for _k, v in jeux) > 15 * 3600:
        mots.append(r.choice(MOTS["jeux"]))
    if not cases and not jeux:
        mots.append(r.choice(MOTS["calme"]))
    mots.append(r.choice(MOTS["general"]))
    lundi = datetime.date.today() - datetime.timedelta(days=datetime.date.today().weekday())
    return {"cases": cases, "jeux": jeux, "mot": " ".join(tr(m) for m in mots[:2]),
            "semaine": tr("Semaine du") + f" {lundi.day}/{lundi.month:02d}"}


def _h(sec):
    sec = int(sec)
    h, m = sec // 3600, (sec % 3600) // 60
    return f"{h} h {m:02d}" if h else f"{m} min"


class Carte(QWidget):
    """La carte peinte : en-tête dégradé, cases colorées, jeux de la semaine, mot de Viki."""
    TEINTES = [("#FBEAF0", "#72243E"), ("#E1F5EE", "#085041"), ("#E6F1FB", "#0C447C"), ("#FAEEDA", "#633806"),
               ("#EEEDFE", "#3C3489"), ("#EAF3DE", "#27500A"), ("#FAECE7", "#712B13"), ("#F1EFE8", "#444441")]

    def __init__(self, data, nom="Viki"):
        super().__init__()
        self.data, self.nom = data, nom
        n = len(data["cases"])
        self.setMinimumSize(560, 180 + ((n + 3) // 4) * 96 + (40 + 26 * len(data["jeux"]) if data["jeux"] else 0) + 90)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        p.fillRect(self.rect(), QColor("#fff9fc"))
        g = QLinearGradient(0, 0, w, 0)
        g.setColorAt(0, QColor("#f7a8c8"))
        g.setColorAt(1, QColor("#b7a6f5"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(16, 16, w - 32, 96), 18, 18)
        f = QFont()
        f.setPixelSize(26)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(36, 26, w - 72, 40), Qt.AlignmentFlag.AlignLeft, "📅 " + tr("Ta semaine avec") + f" {self.nom}")
        f.setPixelSize(15)
        f.setBold(False)
        p.setFont(f)
        p.drawText(QRectF(38, 70, w - 72, 30), Qt.AlignmentFlag.AlignLeft, self.data["semaine"])
        y = 132
        cases = self.data["cases"]
        if not cases:
            f.setPixelSize(15)
            p.setFont(f)
            p.setPen(QColor("#7a5a6a"))
            p.drawText(QRectF(30, y, w - 60, 40), Qt.AlignmentFlag.AlignCenter,
                       tr("Pas encore de grands chiffres cette semaine… ce n'est pas grave !"))
            y += 50
        cw = (w - 32 - 3 * 12) / 4
        for i, (ico, v, lab) in enumerate(cases):
            fond, enc = self.TEINTES[i % len(self.TEINTES)]
            r = QRectF(16 + (i % 4) * (cw + 12), y + (i // 4) * 96, cw, 84)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(fond))
            p.drawRoundedRect(r, 14, 14)
            f.setPixelSize(22)
            p.setFont(f)
            p.setPen(QColor(enc))
            p.drawText(QRectF(r.left() + 12, r.top() + 8, 40, 30), Qt.AlignmentFlag.AlignLeft, ico)
            f.setPixelSize(26)
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(r.left() + 46, r.top() + 6, r.width() - 52, 34), Qt.AlignmentFlag.AlignLeft, str(v))
            f.setPixelSize(12)
            f.setBold(False)
            p.setFont(f)
            p.drawText(QRectF(r.left() + 12, r.top() + 44, r.width() - 20, 36),
                       Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap, lab)
        y += ((len(cases) + 3) // 4) * 96 + 6
        if self.data["jeux"]:
            f.setPixelSize(15)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#3d2733"))
            p.drawText(QRectF(20, y, w - 40, 26), Qt.AlignmentFlag.AlignLeft, "🎮 " + tr("Tes jeux de la semaine"))
            y += 32
            maxi = max(v for _k, v in self.data["jeux"]) or 1
            for nom, v in self.data["jeux"]:
                f.setPixelSize(13)
                f.setBold(False)
                p.setFont(f)
                p.setPen(QColor("#3d2733"))
                p.drawText(QRectF(24, y, 220, 22), Qt.AlignmentFlag.AlignVCenter, nom[:30])
                barre = QRectF(250, y + 5, (w - 340) * v / maxi, 12)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#b7a6f5"))
                p.drawRoundedRect(barre, 6, 6)
                p.setPen(QColor("#5a4a8a"))
                p.drawText(QRectF(barre.right() + 8, y, 90, 22), Qt.AlignmentFlag.AlignVCenter, _h(v))
                y += 26
            y += 8
        # 💜 le mot de Viki, dans une bulle
        bulle = QRectF(16, y + 4, w - 32, 64)
        p.setPen(QPen(QColor("#e8c6d8"), 1.5))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(bulle, 16, 16)
        f.setPixelSize(14)
        f.setItalic(True)
        p.setFont(f)
        p.setPen(QColor("#72243E"))
        p.drawText(bulle.adjusted(16, 6, -16, -6), Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap,
                   f"{self.nom} : « {self.data['mot']} »")
        p.end()


def ouvrir(comp):
    """Ouvre la carte de la semaine (une seule fenêtre à la fois)."""
    data = calculer(comp)
    vieux = comp.__dict__.get("journal_win")
    if vieux is not None:
        try:
            vieux.close()
        except Exception:
            pass
    win = QWidget(None, Qt.WindowType.Window)
    win.setProperty("sans_theme", True)
    win.setWindowTitle("📅 " + tr("Ta semaine avec") + " " + comp.char.get("name", "Viki"))
    win.setStyleSheet("QWidget { background:#fff9fc; color:#3d2733; } QPushButton { background:#ffffff; "
                      "border:1px solid #ecd3df; border-radius:9px; padding:6px 14px; } "
                      "QPushButton:hover { background:#fde7ef; }")
    v = QVBoxLayout(win)
    v.setContentsMargins(6, 6, 6, 10)
    carte = Carte(data, comp.char.get("name", "Viki"))
    v.addWidget(carte, 1)
    h = QHBoxLayout()
    h.addStretch(1)
    b = QPushButton("📸 " + tr("Garder dans l'album"))

    def garder():
        f = getattr(comp, "souvenir", None)
        if f:
            f(tr("Notre semaine") + " — " + data["semaine"], carte, "📅")
            b.setText("✅ " + tr("Dans l'album !"))
            b.setEnabled(False)
    b.clicked.connect(garder)
    h.addWidget(b)
    b2 = QPushButton(tr("Fermer"))
    b2.clicked.connect(win.close)
    h.addWidget(b2)
    v.addLayout(h)
    win.resize(640, carte.minimumHeight() + 70)
    for x in [win] + win.findChildren(QWidget):
        x.setProperty("sans_theme", True)
    comp.journal_win = win
    win.show()
    return win
