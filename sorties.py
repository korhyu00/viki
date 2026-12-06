"""🎫 « Ça se passe près de chez toi » : concerts, spectacles, expos, marchés, idées pour le week-end.
Viki cherche sur le web (DuckDuckGo, sans compte) SEULEMENT quand tu le demandes, avec le nom de ta ville,
puis te montre les résultats rangés par catégorie. Un clic ouvre la page dans ton navigateur."""
import datetime
import html
import re
import sys
import threading
from urllib.parse import urlparse

from PyQt6.QtCore import QObject, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout,
                             QWidget)

try:
    from i18n import tr
except Exception:                                    # pragma: no cover
    def tr(t):
        return t

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]
MOIS_RE = r"(janv(?:ier)?|f[ée]v(?:rier)?|mars|avr(?:il)?|mai|juin|juil(?:let)?|ao[uû]t|sept(?:embre)?|oct(?:obre)?|" \
          r"nov(?:embre)?|d[ée]c(?:embre)?)\.?"
# des sites qui ne parlent pas de sorties (on les écarte)
EXCLUS = ("wikipedia.org", "youtube.com", "facebook.com/login", "pinterest.", "amazon.", "linkedin.com")


def categories(ville, jour=None):
    """(clé, icône + titre, requête) — selon la ville et la saison."""
    jour = jour or datetime.date.today()
    mois = f"{MOIS[jour.month - 1]} {jour.year}"
    cats = [("concerts", "🎵 " + tr("Concerts"), f"concerts {ville} {mois} agenda"),
            ("weekend", "🎉 " + tr("Ce week-end"), f"que faire ce week-end à {ville} sorties"),
            ("spectacles", "🎭 " + tr("Spectacles"), f"spectacles théâtre humour {ville} {mois}"),
            ("expos", "🖼️ " + tr("Expos"), f"expositions en ce moment {ville} {mois}")]
    if jour.month == 12:
        cats.append(("fetes", "🎄 " + tr("Noël"), f"marché de Noël {ville} {jour.year} dates horaires"))
    elif jour.month in (6, 7, 8):
        cats.append(("fetes", "☀️ " + tr("Festivals"), f"festivals été {ville} {jour.year}"))
    else:
        cats.append(("fetes", "🛍️ " + tr("Marchés"), f"marchés brocantes vide-greniers {ville} {mois}"))
    cats.append(("famille", "🧸 " + tr("Activités"), f"activités sorties loisirs {ville} {mois}"))
    return cats


def date_trouvee(texte):
    """Une date lisible dans l'extrait (« 13 décembre », « 13/12 », « samedi 14 »…), ou ""."""
    t = texte or ""
    m = re.search(r"\b(\d{1,2})(?:er)?\s+" + MOIS_RE + r"(?:\s+(20\d\d))?", t, re.I)
    if m:
        return m.group(0)
    m = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(20)?\d\d)?\b", t)
    if m and 1 <= int(m.group(2)) <= 12:
        return m.group(0)
    m = re.search(r"\b(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\s+\d{1,2}\b", t, re.I)
    return m.group(0) if m else ""


def chercher(ville, recherche):
    """-> {clé: [(titre, url, extrait, date)]} (fait dans un fil, quelques secondes)."""
    out = {}
    lock = threading.Lock()

    def une(cle, q):
        try:
            res = recherche(q, 8)
        except Exception:
            res = []
        propres = []
        for titre, url, ext in res:
            if any(x in url for x in EXCLUS):
                continue
            propres.append((titre, url, ext, date_trouvee(f"{titre} {ext}")))
        with lock:
            out[cle] = propres[:7]
    fils = [threading.Thread(target=une, args=(k, q), daemon=True) for k, _t, q in categories(ville)]
    for f in fils:
        f.start()
    for f in fils:
        f.join(30)
    return out


class _Sig(QObject):
    fini = pyqtSignal(object)


class Fenetre(QWidget):
    CSS = """
    QWidget#sorties { background:#fff8f3; color:#3d2733; }
    QLabel { background:transparent; color:#3d2733; }
    QPushButton { background:#ffffff; color:#3d2733; border:1px solid #f0d6c8; border-radius:13px; padding:5px 12px; }
    QPushButton:hover { background:#ffeede; }
    QPushButton:checked { background:#e0663f; color:white; border:none; }
    QFrame#ev { background:#ffffff; border:1px solid #f3e0d6; border-radius:12px; }
    QFrame#ev:hover { border:1px solid #e0663f; }
    QScrollArea, QScrollArea > QWidget > QWidget { background:transparent; border:none; }
    """

    def __init__(self, comp, ville):
        super().__init__(None, Qt.WindowType.Window)
        self.comp, self.ville = comp, ville
        self.res = {}
        self.cat = "concerts"
        self.setObjectName("sorties")
        self.setStyleSheet(self.CSS)
        self.setWindowTitle("🎫 " + tr("Ça se passe près de toi") + f" — {ville}")
        self.resize(860, 680)
        v = QVBoxLayout(self)
        haut = QHBoxLayout()
        self.titre = QLabel(f"<span style='font-size:17pt'><b>🎫 {tr('Ça se passe à')} {ville}</b></span>")
        haut.addWidget(self.titre, 1)
        b = QPushButton("🔄 " + tr("Rechercher"))
        b.clicked.connect(self.lancer)
        haut.addWidget(b)
        v.addLayout(haut)
        self.info = QLabel(tr("Je cherche sur le web ce qui se passe près de toi (concerts, spectacles, expos…). "
                              "Clique sur une idée pour ouvrir sa page."))
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color:#8a6a5a;")
        v.addWidget(self.info)
        rang = QHBoxLayout()
        self.b_cats = {}
        for k, lab, _q in categories(ville):
            bt = QPushButton(lab)
            bt.setCheckable(True)
            bt.clicked.connect(lambda _=False, kk=k: self.choisir(kk))
            rang.addWidget(bt)
            self.b_cats[k] = bt
        rang.addStretch(1)
        v.addLayout(rang)
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        v.addWidget(self.zone, 1)
        bas = QLabel(tr("Résultats trouvés sur le web (DuckDuckGo) : vérifie les dates et les horaires sur la page "
                        "de l'évènement."))
        bas.setWordWrap(True)
        bas.setStyleSheet("color:#a08070; font-size:11px;")
        v.addWidget(bas)
        self.sig = _Sig()
        self.sig.fini.connect(self._fini)
        for w in [self] + self.findChildren(QWidget):
            w.setProperty("sans_theme", True)
        self.choisir("concerts")

    def lancer(self):
        self.info.setText("🔎 " + tr("Je cherche ce qui se passe à") + f" {self.ville}…")
        mod = sys.modules.get(type(self.comp).__module__)
        recherche = getattr(mod, "web_search", None)
        if recherche is None:
            self.info.setText(tr("La recherche web n'est pas disponible."))
            return

        def travail():
            try:
                r = chercher(self.ville, recherche)
            except Exception as e:
                r = e
            try:
                self.sig.fini.emit(r)
            except RuntimeError:
                pass
        threading.Thread(target=travail, daemon=True).start()

    def _fini(self, r):
        if isinstance(r, Exception) or not any(r.values()):
            self.info.setText(tr("Je n'ai rien trouvé, ou internet ne répond pas. Réessaie dans un moment ?"))
            if hasattr(self.comp, "say"):
                self.comp.say("Je n'arrive pas à chercher les sorties pour l'instant… Internet est bien branché ?")
            return
        self.res = r
        n = sum(len(x) for x in r.values())
        self.info.setText(f"✨ {n} " + tr("idées trouvées. Clique sur une idée pour ouvrir sa page."))
        if hasattr(self.comp, "say"):
            c0 = (r.get("concerts") or [None])[0]
            self.comp.say(f"J'ai trouvé {n} idées de sorties à {self.ville} !"
                          + (f" Par exemple : « {c0[0][:70]} »." if c0 else ""))
        for k, bt in self.b_cats.items():
            nb = len(r.get(k, []))
            lab = dict((kk, ll) for kk, ll, _q in categories(self.ville))[k]
            bt.setText(lab + (f" ({nb})" if nb else ""))
        self.choisir(self.cat)

    def choisir(self, k):
        self.cat = k
        for kk, bt in self.b_cats.items():
            bt.setChecked(kk == k)
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setSpacing(8)
        items = self.res.get(k, [])
        if not items:
            vide = QLabel(tr("Clique sur « Rechercher » pour voir ce qui se passe.") if not self.res else
                          tr("Rien trouvé dans cette catégorie pour l'instant."))
            vide.setAlignment(Qt.AlignmentFlag.AlignCenter)
            vide.setStyleSheet("color:#a08070; padding:40px; font-size:14px;")
            lay.addWidget(vide)
        for titre, url, ext, date in items:
            lay.addWidget(self._carte(titre, url, ext, date))
        lay.addStretch(1)
        for w in [box] + box.findChildren(QWidget):
            w.setProperty("sans_theme", True)
        self.zone.setWidget(box)

    def _carte(self, titre, url, ext, date):
        f = QFrame()
        f.setObjectName("ev")
        f.setCursor(Qt.CursorShape.PointingHandCursor)
        f.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        h = QHBoxLayout(f)
        h.setContentsMargins(12, 10, 12, 10)
        if date:
            d = QLabel(date)
            d.setAlignment(Qt.AlignmentFlag.AlignCenter)
            d.setFixedWidth(92)
            d.setWordWrap(True)
            d.setStyleSheet("background:#ffe3d3; color:#8a3a1a; border-radius:10px; padding:6px; font-weight:bold;")
            h.addWidget(d)
        v = QVBoxLayout()
        t = QLabel("<b>" + html.escape(titre) + "</b>")
        t.setTextFormat(Qt.TextFormat.RichText)
        t.setWordWrap(True)
        v.addWidget(t)
        if ext:
            e = QLabel(ext[:260])
            e.setTextFormat(Qt.TextFormat.PlainText)
            e.setWordWrap(True)
            e.setStyleSheet("color:#6a5048;")
            v.addWidget(e)
        s = QLabel("🔗 " + (urlparse(url).netloc.replace("www.", "") or url[:40]))
        s.setStyleSheet("color:#c0603a; font-size:11px;")
        v.addWidget(s)
        h.addLayout(v, 1)
        f.mousePressEvent = lambda _e, u=url: QDesktopServices.openUrl(QUrl(u))
        return f


def ouvrir(comp, ville):
    vieux = comp.__dict__.get("sorties_win")
    if vieux is not None and getattr(vieux, "ville", "") == ville:
        vieux.show()
        vieux.raise_()
        return vieux
    win = Fenetre(comp, ville)
    comp.sorties_win = win
    win.show()
    win.lancer()
    return win
