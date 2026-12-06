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


UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def _page(url, data=None):
    import gzip
    import urllib.request
    rq = urllib.request.Request(url, data=data, headers={
        "User-Agent": UA, "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.5", "Accept-Encoding": "gzip",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Cookie": "SRCHHPGBY=FR; _EDGE_CD=m=fr-fr; SRCHLANG=fr"})
    with urllib.request.urlopen(rq, timeout=12) as r:
        b = r.read()
        if r.headers.get("Content-Encoding", "") == "gzip" or b[:2] == b"\x1f\x8b":
            b = gzip.decompress(b)
        return b.decode("utf-8", errors="ignore")


MOTEURS_DOMAINES = ("bing.com", "duckduckgo.com", "mojeek.com", "brave.com", "microsoft.com", "msn.com",
                    "google.", "qwant.com", "go.microsoft", "bingj.com")


def vrai_lien(href):
    """Les moteurs cachent l'adresse derrière un lien à eux : on retrouve la vraie page."""
    import base64
    from urllib.parse import parse_qs, unquote, urlparse
    h = html.unescape(href or "")
    if h.startswith("//"):
        h = "https:" + h
    try:
        q = parse_qs(urlparse(h).query)
        if "uddg" in q:                                      # DuckDuckGo
            return unquote(q["uddg"][0])
        if "bing.com/ck/" in h and "u" in q:                 # Bing : u=a1 + base64
            u = q["u"][0]
            if u.startswith("a1"):
                u = u[2:]
            return base64.urlsafe_b64decode(u + "=" * (-len(u) % 4)).decode("utf-8", errors="ignore")
        if "/url" in h and "q" in q:                         # Google et compagnie
            return q["q"][0]
    except Exception:
        pass
    return h


def liens_generiques(page, n=8):
    """Lecture de secours, pour n'importe quel moteur : les liens vers d'autres sites, avec leur titre
    et le texte qui suit (l'extrait)."""
    out, vus = [], set()
    for m in re.finditer(r'<a\b[^>]*\bhref=["\']([^"\']+)["\'][^>]*>(.*?)</a>', page, re.S | re.I):
        url = vrai_lien(m.group(1))
        titre = _propre(m.group(2))
        if not url.startswith("http") or len(titre) < 12 or any(d in url for d in MOTEURS_DOMAINES):
            continue
        cle = re.sub(r"[?#].*$", "", url)
        if cle in vus:
            continue
        vus.add(cle)
        suite = _propre(page[m.end():m.end() + 1200])
        out.append((titre[:140], url, re.sub(r"\s+", " ", suite)[:240]))
        if len(out) >= n:
            break
    return out


def _propre(t):
    return html.unescape(re.sub(r"<[^>]+>", "", t or "")).strip()


def parse_bing(page, n=8):
    out = []
    for b in re.split(r'<li class="b_algo"', page)[1:]:
        a = re.search(r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', b, re.S)
        if not a:
            continue
        url = vrai_lien(a.group(1))
        if not url.startswith("http") or any(d in url for d in MOTEURS_DOMAINES):
            continue
        sn = re.search(r'<p[^>]*>(.*?)</p>', b, re.S)
        out.append((_propre(a.group(2)), url, _propre(sn.group(1)) if sn else ""))
        if len(out) >= n:
            break
    return out


def parse_mojeek(page, n=8):
    out = []
    for b in re.split(r'<li class="r', page)[1:]:
        a = re.search(r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', b, re.S) or \
            re.search(r'<a[^>]+class="ob"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', b, re.S)
        if not a or not a.group(1).startswith("http"):
            continue
        sn = re.search(r'<p class="s"[^>]*>(.*?)</p>', b, re.S)
        out.append((_propre(a.group(2)), html.unescape(a.group(1)), _propre(sn.group(1)) if sn else ""))
        if len(out) >= n:
            break
    return out


def moteurs(recherche):
    """Les moteurs, dans l'ordre. Chacun a sa lecture à lui, puis une lecture de secours (tous les liens)."""
    from urllib.parse import quote, urlencode

    def bing(q, n):
        p = _page("https://www.bing.com/search?setlang=fr&cc=FR&mkt=fr-FR&q=" + quote(q))
        return parse_bing(p, n) or liens_generiques(p, n)

    def ddg_html(q, n):
        p = _page("https://html.duckduckgo.com/html/", urlencode({"q": q, "kl": "fr-fr"}).encode())
        return liens_generiques(p, n)

    def ddg_lite(q, n):
        return liens_generiques(_page("https://lite.duckduckgo.com/lite/?kl=fr-fr&q=" + quote(q)), n)

    def mojeek(q, n):
        p = _page("https://www.mojeek.com/search?lb=fr&q=" + quote(q))
        return parse_mojeek(p, n) or liens_generiques(p, n)

    def brave(q, n):
        return liens_generiques(_page("https://search.brave.com/search?source=web&q=" + quote(q)), n)
    out = [("Bing", bing)]
    if recherche is not None:
        out.append(("DuckDuckGo", lambda q, n: recherche(q, n)))
    return out + [("DuckDuckGo (html)", ddg_html), ("DuckDuckGo (lite)", ddg_lite), ("Mojeek", mojeek),
                  ("Brave", brave)]


def chercher(ville, recherche, pause=0.8):
    """-> {clé: [(titre, url, extrait, date)]}. Une recherche après l'autre (sinon les moteurs bloquent),
    et si un moteur ne répond pas ou renvoie une page vide, on passe au suivant."""
    import time
    out = {}
    eng = [m for m in moteurs(recherche) if m[1] is not None]
    k_eng = 0
    soucis = {}                                       # moteur -> ce qui n'a pas marché (pour t'expliquer)
    for cle, _t, q in categories(ville):
        res = []
        essais = 0
        while k_eng < len(eng) and not res and essais < len(eng):
            essais += 1
            try:
                res = eng[k_eng][1](q, 8) or []
                if not res:
                    soucis[eng[k_eng][0]] = "aucun résultat lisible"
            except Exception as e:
                res = []
                soucis[eng[k_eng][0]] = (f"erreur {e.code}" if hasattr(e, "code") else type(e).__name__)
            if not res:
                k_eng += 1                            # ce moteur ne répond pas : on essaie le suivant
        propres = []
        for titre, url, ext in res:
            if not titre or any(x in url for x in EXCLUS):
                continue
            propres.append((titre, url, ext, date_trouvee(f"{titre} {ext}")))
        out[cle] = propres[:7]
        time.sleep(pause)
    out["_moteur"] = eng[k_eng][0] if k_eng < len(eng) else ""
    out["_soucis"] = soucis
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
        self.setWindowTitle("🎫 " + tr("Activités autour de moi") + f" — {ville}")
        self.resize(860, 680)
        v = QVBoxLayout(self)
        haut = QHBoxLayout()
        self.titre = QLabel(f"<span style='font-size:17pt'><b>🎫 {tr('Activités autour de moi')}</b></span>"
                            f"  <span style='color:#a06a50'>📍 {html.escape(ville)}</span>")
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
        mod = sys.modules.get(type(self.comp).__module__) or sys.modules.get("__main__")
        recherche = getattr(mod, "web_search", None)          # (sinon : les moteurs intégrés ici suffisent)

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
        soucis = {}
        if not isinstance(r, Exception):
            self.moteur = r.pop("_moteur", "")
            soucis = r.pop("_soucis", {})
        if isinstance(r, Exception) or not any(r.values()):
            detail = " · ".join(f"{k} : {v}" for k, v in soucis.items()) if soucis else \
                (f"{type(r).__name__} : {r}"[:160] if isinstance(r, Exception) else "")
            self.info.setText(tr("Les moteurs de recherche ne m'ont rien renvoyé. Clique sur « Voir sur le web » "
                                 "pour ouvrir la recherche dans ton navigateur.") + (f"\n({detail})" if detail else ""))
            if hasattr(self.comp, "say"):
                self.comp.say("Les moteurs de recherche ne me répondent pas… Je t'ai mis un bouton pour ouvrir la "
                              "recherche dans ton navigateur !")
            self.res = {}
            self.choisir(self.cat)
            return
        self.res = r
        n = sum(len(x) for x in r.values())
        self.info.setText(f"✨ {n} " + tr("idées trouvées. Clique sur une idée pour ouvrir sa page.")
                          + (f"  ({tr('via')} {self.moteur})" if getattr(self, "moteur", "") else ""))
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
        q = dict((kk, qq) for kk, _ll, qq in categories(self.ville)).get(k, "")
        bweb = QPushButton("🌐 " + tr("Voir sur le web"))
        bweb.setToolTip(tr("Ouvre cette recherche dans ton navigateur"))
        from urllib.parse import quote
        bweb.clicked.connect(lambda _=False, qq=q: QDesktopServices.openUrl(
            QUrl("https://duckduckgo.com/?kl=fr-fr&q=" + quote(qq))))
        lay.addWidget(bweb, 0, Qt.AlignmentFlag.AlignLeft)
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
