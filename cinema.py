"""🎬 La fenêtre Cinéma (dans le Salon) : les affiches et un programme rangé par date.
- À l'affiche : les affiches des films en salle (la page « au cinéma » d'AlloCiné) ;
- Bientôt     : les prochaines sorties, rangées mercredi par mercredi, avec leurs affiches ;
- Actu        : les nouvelles du cinéma, avec leur image (la même source que l'actu de Viki) ;
- Séances     : les cinémas près de chez toi (OpenStreetMap), avec un lien vers leurs séances.
Rien ne part sur internet tant que tu n'ouvres pas la fenêtre ; les images sont gardées en cache."""
import datetime
import hashlib
import html
import os
import re
import threading
import urllib.parse
from pathlib import Path

from PyQt6.QtCore import QObject, QSize, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QPainter, QPixmap
from PyQt6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout,
                             QWidget)

try:
    from i18n import tr
except Exception:                                    # pragma: no cover
    def tr(t):
        return t

ALLO = "https://www.allocine.fr"
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "viki" / "cine"
MOIS_FR = {"janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
           "août": 8, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12}
TEINTES = ["#3a2a5e", "#5e2a2a", "#1f4a5e", "#4a5e1f", "#5e4a1f", "#2a5e4a", "#5e2a4f", "#2a3a5e"]


# ------------------------------------------------------------------ lecture des pages
def _page(url):
    import sorties
    return sorties._page(url)


def _propre(t):
    return html.unescape(re.sub(r"<[^>]+>", " ", t or "")).replace("\xa0", " ").strip()


def date_fr(txt):
    """« 10 décembre 2026 » -> date (ou None)."""
    m = re.search(r"(\d{1,2})(?:er)?\s+([a-zéû]+)\s+(\d{4})", (txt or "").lower())
    if m and m.group(2) in MOIS_FR:
        try:
            return datetime.date(int(m.group(3)), MOIS_FR[m.group(2)], int(m.group(1)))
        except ValueError:
            return None
    return None


def parse_films(page, base=ALLO):
    """Les fiches de films d'une page de liste (AlloCiné) -> [{"titre", "lien", "image", "date", "genre"}].
    Lecture souple : les cartes « entity-card », sinon tous les liens vers une fiche de film."""
    out, vus = [], set()
    blocs = re.split(r'<(?:li|div)[^>]+class="[^"]*\b(?:card entity-card|entity-card-list)\b', page)[1:]
    for b in blocs:
        a = re.search(r'<a[^>]+class="[^"]*meta-title-link[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', b, re.S) or \
            re.search(r'<a[^>]+href="([^"]+)"[^>]+class="[^"]*meta-title-link[^"]*"[^>]*>(.*?)</a>', b, re.S)
        if not a:
            continue
        titre = _propre(a.group(2))
        if not titre or titre in vus:
            continue
        vus.add(titre)
        img = ""
        for m in re.finditer(r"<img\b[^>]*>", b, re.S):
            tag = m.group(0)
            s = re.search(r'data-src="([^"]+)"', tag) or re.search(r'\bsrc="(https?://[^"]+)"', tag)
            if s and not s.group(1).startswith("data:"):
                img = html.unescape(s.group(1))
                break
        d = re.search(r'class="date"[^>]*>(.*?)</', b, re.S)
        info = re.search(r'class="[^"]*meta-body-info[^"]*"[^>]*>(.*?)</div>', b, re.S)
        genre = ""
        if info:
            parts = [p.strip() for p in _propre(info.group(1)).split("|") if p.strip()]
            genre = next((p for p in reversed(parts) if not re.search(r"\d", p)), "")
        out.append({"titre": titre, "lien": urllib.parse.urljoin(base, html.unescape(a.group(1))), "image": img,
                    "date": date_fr(_propre(d.group(1))) if d else None, "genre": re.sub(r"\s+,", ",", re.sub(r"\s+", " ", genre))[:40]})
    if not out:                                       # lecture de secours : les liens vers les fiches de film
        for m in re.finditer(r'<a[^>]+href="([^"]*fichefilm[^"]*)"[^>]*>(.*?)</a>', page, re.S):
            titre = _propre(m.group(2))
            if len(titre) < 2 or titre in vus or len(titre) > 80:
                continue
            vus.add(titre)
            out.append({"titre": titre, "lien": urllib.parse.urljoin(base, html.unescape(m.group(1))), "image": "",
                        "date": None, "genre": ""})
    return out


def mercredis(n=5, jour=None):
    """Les prochains mercredis (jours de sortie des films en France)."""
    j = jour or datetime.date.today()
    m = j + datetime.timedelta(days=(2 - j.weekday()) % 7)
    if m <= j:
        m += datetime.timedelta(days=7)
    return [m + datetime.timedelta(days=7 * k) for k in range(n)]


def _depuis_actu(requete, n=15):
    """Secours : des articles (avec image) sur les sorties, présentés comme des affiches."""
    import suivi
    return [{"titre": x["titre"], "lien": x.get("lien", ""), "image": x.get("image", ""), "date": None,
             "genre": x.get("source", "")} for x in suivi.news_rich(requete, n)]


def a_l_affiche():
    try:
        films = parse_films(_page(ALLO + "/film/aucinema/"))
    except Exception:
        films = []
    return films[:24] or _depuis_actu("sorties cinéma de la semaine films en salle")


def bientot():
    """{mercredi: [films]} pour les prochaines semaines."""
    out = {}
    for d in mercredis(5):
        try:
            films = parse_films(_page(f"{ALLO}/film/agenda/sem-{d:%Y-%m-%d}/"))
        except Exception:
            films = []
        if films:
            out[d] = films[:12]
    if not out:                                       # secours : l'actu des prochaines sorties
        f = _depuis_actu("prochaines sorties cinéma films attendus")
        if f:
            out[None] = f
    return out


REQ_ACTU = {"fr": "cinéma film sortie box-office", "en": "movies film release box office",
            "es": "cine película estreno taquilla", "ru": "кино фильм премьера кассовые сборы",
            "zh": "电影 上映 票房", "ja": "映画 公開 興行収入", "hi": "फ़िल्म रिलीज़ बॉक्स ऑफ़िस"}


def actu(lang="fr"):
    """Les nouvelles du cinéma, dans la langue de Viki."""
    import suivi
    lang = (lang or "fr")[:2]
    return suivi.news_rich(REQ_ACTU.get(lang, REQ_ACTU["fr"]), 14, lang)


def octets_image(url, referer=""):
    """Les octets d'une image que Qt sait afficher (gardée en cache), ou None.
    (Appelé dans un fil : on n'y fabrique PAS de QPixmap, seulement des octets vérifiés avec QImage.)"""
    from PyQt6.QtGui import QImage
    if not url:
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / (hashlib.md5(url.encode()).hexdigest() + ".img")
    if f.exists():
        data = f.read_bytes()
        if not QImage.fromData(data).isNull():
            return data
    import suivi
    m = re.match(r"https?://i\d\.wp\.com/([^?]+)", url)
    essais = [url] + (["https://" + m.group(1)] if m else []) + ([url.split("?")[0]] if "?" in url and not m else [])
    for u in essais:
        for ref in ((referer or ALLO), ""):
            try:
                data = suivi.fetch_image(u, referer=ref)
            except Exception:
                continue
            if data and not QImage.fromData(data).isNull():
                f.write_bytes(data)
                return data
    return None


def image(url, referer=""):
    """(Fil principal seulement) L'image -> QPixmap ou None."""
    data = octets_image(url, referer)
    if not data:
        return None
    pm = QPixmap()
    pm.loadFromData(data)
    return pm if not pm.isNull() else None


def ouvrir_lien(url):
    """(Un clic personnalisé ne doit rien renvoyer : sinon PyQt affiche une erreur.)"""
    if url:
        QDesktopServices.openUrl(QUrl(url))


def image_ou_article(url, page=""):
    """Les octets de l'image donnée ; si elle manque ou ne s'affiche pas, ceux de l'image de l'article."""
    data = None
    try:
        data = octets_image(url, page) if url else None
    except Exception:
        data = None
    if data is None and page.startswith("http") and "news.google." not in page:
        try:
            import suivi
            og = suivi.og_image(page)
            if og and og != url:
                data = octets_image(og, page)
        except Exception:
            data = None
    return data


# ------------------------------------------------------------------ fenêtre
class _Sig(QObject):
    pret = pyqtSignal(str, object)
    img = pyqtSignal(object, object)


CSS = """
QWidget#cine { background:#14121a; color:#ece9f2; }
QLabel { background:transparent; color:#ece9f2; }
QPushButton { background:#24212d; color:#ece9f2; border:1px solid #34303f; border-radius:13px; padding:6px 14px; }
QPushButton:hover { background:#2f2b3a; }
QPushButton:checked { background:#e5484d; border:none; color:white; font-weight:bold; }
QFrame#carte { background:#1d1a24; border:1px solid #2c2836; border-radius:12px; }
QFrame#carte:hover { border:1px solid #e5484d; }
QScrollArea, QScrollArea > QWidget > QWidget { background:transparent; border:none; }
"""
ONGLETS = [("affiche", "🎟️ À l'affiche"), ("bientot", "📅 Bientôt"), ("actu", "📰 Actu"), ("seances", "🍿 Séances")]
ALIAS = {"semaine": "affiche", "agenda": "bientot"}


def affiche_vide(titre, w, h, k=0):
    """Une affiche dessinée quand l'image n'est pas (encore) là."""
    pm = QPixmap(w, h)
    pm.fill(QColor(TEINTES[k % len(TEINTES)]))
    p = QPainter(pm)
    f = QFont()
    f.setBold(True)
    f.setPixelSize(max(11, w // 10))
    p.setFont(f)
    p.setPen(QColor("#ffffff"))
    p.drawText(pm.rect().adjusted(8, 8, -8, -8), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, "🎬\n" + titre)
    p.end()
    return pm


class CineWin(QWidget):
    def __init__(self, comp):
        super().__init__(None, Qt.WindowType.Window)
        self.comp = comp
        self.data = {}
        self.etat = {}
        self.onglet = "affiche"
        self.setObjectName("cine")
        self.setProperty("sans_theme", True)
        self.setStyleSheet(CSS)
        self.setWindowTitle("🎬 " + tr("Cinéma"))
        self.resize(940, 720)
        self.sig = _Sig()
        self.sig.pret.connect(self._pret)
        self.sig.img.connect(self._img_pret)
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 14, 18, 12)
        haut = QHBoxLayout()
        t = QLabel("<span style='font-size:20pt'><b>🎬 " + tr("Cinéma") + "</b></span>")
        haut.addWidget(t)
        haut.addSpacing(16)
        self.b_ong = {}
        for k, lab in ONGLETS:
            b = QPushButton(tr(lab))
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, kk=k: self.choisir(kk))
            haut.addWidget(b)
            self.b_ong[k] = b
        haut.addStretch(1)
        bmaj = QPushButton("🔄")
        bmaj.setToolTip(tr("Mettre à jour"))
        bmaj.clicked.connect(lambda: self.charger(self.onglet, force=True))
        haut.addWidget(bmaj)
        v.addLayout(haut)
        self.info = QLabel("")
        self.info.setStyleSheet("color:#a49fb4;")
        self.info.setWordWrap(True)
        v.addWidget(self.info)
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        v.addWidget(self.zone, 1)
        bas = QLabel(tr("Affiches et sorties : AlloCiné · Actu : moteurs d'actualité · Cinémas : OpenStreetMap. "
                        "Clique sur un film pour ouvrir sa fiche."))
        bas.setStyleSheet("color:#7a7588; font-size:11px;")
        v.addWidget(bas)
        self._attente = {}                            # url d'image -> [labels qui l'attendent]

    # ---------- données
    def choisir(self, k):
        k = ALIAS.get(k, k)
        self.onglet = k
        for kk, b in self.b_ong.items():
            b.setChecked(kk == k)
        self.charger(k)

    def charger(self, k, force=False):
        if k in self.data and not force:
            return self.afficher(k)
        if self.etat.get(k) == "en cours":
            return self.afficher(k)
        self.etat[k] = "en cours"
        self.afficher(k)

        def travail():
            try:
                if k == "affiche":
                    r = a_l_affiche()
                elif k == "bientot":
                    r = bientot()
                elif k == "actu":
                    r = actu(self.comp.cfg.get("langue", "fr"))
                else:
                    r = self._cinemas()
            except Exception as e:
                r = e
            try:
                self.sig.pret.emit(k, r)
            except RuntimeError:
                pass
        threading.Thread(target=travail, daemon=True).start()

    def _cinemas(self):
        import autour
        pos = self.comp.cfg.get("position") or {}
        if not pos.get("lat"):
            return "position"
        places, _rad = autour.search(pos["lat"], pos["lon"], "cinema", None, radius=6000, limit=20)
        return places

    def _pret(self, k, r):
        self.etat[k] = "fini"
        if isinstance(r, Exception):
            self.data[k] = r
        elif r == "position":
            self.data[k] = "position"
        else:
            self.data[k] = r
        if k == self.onglet:
            self.afficher(k)

    # ---------- affichage
    def afficher(self, k):
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setSpacing(12)
        d = self.data.get(k)
        if d is None:
            self.info.setText("⏳ " + tr("Je regarde ce qui passe au cinéma…"))
        elif isinstance(d, Exception) or (not d and d != "position"):
            self.info.setText(tr("Je n'arrive pas à charger cette partie pour l'instant.")
                              + (f" ({type(d).__name__})" if isinstance(d, Exception) else ""))
            b = QPushButton("🌐 " + tr("Voir sur le web"))
            url = {"affiche": ALLO + "/film/aucinema/", "bientot": ALLO + "/film/agenda/",
                   "actu": ALLO + "/news/", "seances": ALLO + "/salle/"}.get(k, ALLO)
            b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(url)))
            lay.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
        elif k == "affiche":
            self.info.setText(f"🎟️ {len(d)} " + tr("films en salle en ce moment."))
            lay.addLayout(self._grille(d, 150, 210))
        elif k == "bientot":
            self.info.setText("📅 " + tr("Les prochaines sorties, mercredi par mercredi."))
            import sorties
            for jour in sorted(d, key=lambda x: x or datetime.date.max):
                h = QLabel(f"<span style='font-size:13pt'><b>{sorties.joli_jour(jour) if jour else tr('À venir')}</b>"
                           "</span>  "
                           f"<span style='color:#a49fb4'>· {len(d[jour])} " + tr("film(s)") + "</span>")
                lay.addWidget(h)
                lay.addLayout(self._grille(d[jour], 112, 158, cols=7))
        elif k == "actu":
            self.info.setText("📰 " + tr("Les nouvelles du cinéma."))
            for it in d:
                lay.addWidget(self._ligne_actu(it))
        elif k == "seances":
            if d == "position":
                self.info.setText(tr("Dis-moi où tu es, et je te montre les cinémas autour de toi."))
                b = QPushButton("📌 " + tr("Ma position…"))
                b.clicked.connect(lambda: self.comp.ask_position(then=lambda: self.charger("seances", True)))
                lay.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
            else:
                self.info.setText(f"🍿 {len(d)} " + tr("cinémas près de chez toi. Clique sur « Séances » pour voir "
                                                       "les horaires."))
                for pl in d:
                    lay.addWidget(self._ligne_cinema(pl))
        lay.addStretch(1)
        for w in [box] + box.findChildren(QWidget):
            w.setProperty("sans_theme", True)
        self.zone.setWidget(box)

    def _grille(self, films, w, h, cols=5):
        g = QGridLayout()
        g.setSpacing(12)
        for i, f in enumerate(films):
            carte = QFrame()
            carte.setObjectName("carte")
            carte.setCursor(Qt.CursorShape.PointingHandCursor)
            vv = QVBoxLayout(carte)
            vv.setContentsMargins(6, 6, 6, 8)
            img = QLabel()
            img.setFixedSize(QSize(w, h))
            img.setPixmap(affiche_vide(f["titre"], w, h, i))
            vv.addWidget(img, 0, Qt.AlignmentFlag.AlignHCenter)
            self._demander_image(f.get("image"), img, w, h, f.get("lien", ""))
            t = QLabel(f"<b>{html.escape(f['titre'])}</b>")
            t.setWordWrap(True)
            t.setMaximumWidth(w)
            vv.addWidget(t)
            sous = " · ".join(x for x in (f.get("genre", ""), "") if x)
            if sous:
                s = QLabel(sous)
                s.setStyleSheet("color:#a49fb4; font-size:11px;")
                s.setMaximumWidth(w)
                s.setWordWrap(True)
                vv.addWidget(s)
            carte.mousePressEvent = lambda _e, u=f.get("lien", ""): ouvrir_lien(u)
            g.addWidget(carte, i // cols, i % cols, Qt.AlignmentFlag.AlignTop)
        for c in range(cols):
            g.setColumnStretch(c, 1)
        return g

    def _ligne_actu(self, it):
        f = QFrame()
        f.setObjectName("carte")
        f.setCursor(Qt.CursorShape.PointingHandCursor)
        h = QHBoxLayout(f)
        h.setContentsMargins(10, 8, 10, 8)
        img = QLabel()
        img.setFixedSize(QSize(128, 72))
        img.setPixmap(affiche_vide("", 128, 72, hash(it.get("titre", "")) % 8))
        h.addWidget(img)
        self._demander_image(it.get("image"), img, 128, 72, it.get("lien", ""), remplir=True)
        v = QVBoxLayout()
        t = QLabel(f"<b>{html.escape(it.get('titre', ''))}</b>")
        t.setWordWrap(True)
        v.addWidget(t)
        s = QLabel("📰 " + html.escape(it.get("source", "") or urllib.parse.urlparse(it.get("lien", "")).netloc))
        s.setStyleSheet("color:#a49fb4; font-size:11px;")
        v.addWidget(s)
        h.addLayout(v, 1)
        f.mousePressEvent = lambda _e, u=it.get("lien", ""): ouvrir_lien(u)
        return f

    def _ligne_cinema(self, pl):
        import autour
        f = QFrame()
        f.setObjectName("carte")
        h = QHBoxLayout(f)
        h.setContentsMargins(12, 10, 12, 10)
        ico = QLabel("🎬")
        ico.setStyleSheet("font-size:26px;")
        h.addWidget(ico)
        v = QVBoxLayout()
        v.addWidget(QLabel(f"<b>{html.escape(pl['nom'])}</b>"))
        s = QLabel(" · ".join(x for x in (autour.dist_txt(pl["dist"]), pl.get("adresse", ""), pl.get("ville", "")) if x))
        s.setStyleSheet("color:#a49fb4; font-size:11px;")
        v.addWidget(s)
        h.addLayout(v, 1)
        ville = (self.comp.cfg.get("meteo_ville") or pl.get("ville") or "")
        b = QPushButton("🎟️ " + tr("Séances"))
        url = pl.get("site") or ("https://duckduckgo.com/?kl=fr-fr&q=" +
                                 urllib.parse.quote(f"séances {pl['nom']} {ville}"))
        if url and not url.startswith("http"):
            url = "https://" + url
        b.clicked.connect(lambda _=False, u=url: QDesktopServices.openUrl(QUrl(u)))
        h.addWidget(b)
        me = (self.comp.cfg.get("position") or {})
        b2 = QPushButton("🚶 " + tr("Y aller"))
        b2.clicked.connect(lambda _=False, p=pl: QDesktopServices.openUrl(QUrl(
            "https://www.openstreetmap.org/directions?engine=fossgis_osrm_foot&route="
            f"{me.get('lat', 0):.6f}%2C{me.get('lon', 0):.6f}%3B{p['lat']:.6f}%2C{p['lon']:.6f}")))
        h.addWidget(b2)
        return f

    # ---------- images (en arrière-plan, gardées en cache)
    def _demander_image(self, url, label, w, h, referer="", remplir=False):
        cle = url or ("page:" + referer if referer else "")
        if not cle:
            return
        deja = cle in self._attente
        self._attente.setdefault(cle, []).append((label, w, h, remplir))
        if deja:
            return

        def charger():
            pm = image_ou_article(url, referer)       # 🖼️ sinon l'image de l'article lui-même
            try:
                self.sig.img.emit(cle, pm)
            except RuntimeError:
                pass
        threading.Thread(target=charger, daemon=True).start()

    def _img_pret(self, url, data):
        pm = None
        if data:                                      # 🖼️ la QPixmap se fabrique ici, dans le fil de la fenêtre
            pm = QPixmap()
            pm.loadFromData(data)
            if pm.isNull():
                pm = None
        for label, w, h, remplir in self._attente.pop(url, []):
            if pm is None:
                continue
            try:
                mode = Qt.AspectRatioMode.KeepAspectRatioByExpanding if remplir else Qt.AspectRatioMode.KeepAspectRatio
                sc = pm.scaled(w, h, mode, Qt.TransformationMode.SmoothTransformation)
                if remplir:
                    sc = sc.copy((sc.width() - w) // 2, (sc.height() - h) // 2, w, h)
                label.setPixmap(sc)
            except RuntimeError:
                pass


def ouvrir(comp, onglet="affiche"):
    w = comp.__dict__.get("cine_win2")
    if w is None:
        w = comp.cine_win2 = CineWin(comp)
    w.show()
    w.raise_()
    w.choisir(onglet or "affiche")
    return w
