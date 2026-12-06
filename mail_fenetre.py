"""📧 La boîte mail de Viki, en plus joli — trois styles au choix :
« cartes » (une carte par mail), « messagerie » (liste à gauche, mail à droite), « courrier » (des enveloppes).
Le mail choisi s'ouvre toujours à droite, avec un petit mot de Viki et les boutons Lire / Lu / Résumer / Webmail."""
import hashlib
import html
import re

from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                             QSizePolicy, QTextBrowser, QVBoxLayout, QWidget)

try:
    from i18n import tr
except Exception:                                    # pragma: no cover
    def tr(t):
        return t
import mails

STYLES = (("cartes", "🃏 Cartes"), ("messagerie", "📨 Messagerie"), ("courrier", "💌 Courrier de Viki"))
# (fond, texte) des pastilles, qui restent lisibles en clair comme en sombre
TEINTES = [("#FBEAF0", "#72243E"), ("#FAEEDA", "#633806"), ("#E1F5EE", "#085041"), ("#EEEDFE", "#3C3489"),
           ("#E6F1FB", "#0C447C"), ("#FAECE7", "#712B13"), ("#EAF3DE", "#27500A")]
ETIQUETTES = (
    ("achat", "🛍️", "#FAEEDA", "#633806", r"commande|colis|livraison|factur|paiement|achat|re[çc]u|order|panier|exp[ée]di"),
    ("travail", "💼", "#E1F5EE", "#085041", r"r[ée]union|planning|projet|rapport|contrat|devis|candidature|entretien|"
                                             r"meeting|cv\b|client|dossier"),
    ("sécurité", "🔐", "#FCEBEB", "#791F1F", r"mot de passe|connexion|s[ée]curit|code de v[ée]rif|verification code|"
                                             r"password|alerte"),
    ("pub", "📣", "#F1EFE8", "#444441", r"promo|soldes|offres?\b|newsletter|-\d+ ?%|\d+ ?% de r|d[ée]sabonn|unsubscribe|"
                                         r"r[ée]duction|black friday|cyber monday|dernier appel|bons? plans?|"
                                         r"code promo|vente flash|ne manquez pas|@(crm|news|newsletter|marketing|info|"
                                         r"promo|offres?)[.@]|^(info|news|newsletter|marketing|promo)@"),
)
def _L(*a):
    """Un QLabel que le thème de l'appli laisse tranquille (cette fenêtre a ses couleurs à elle)."""
    l = QLabel(*a)
    l.setProperty("sans_theme", True)
    return l


def _F():
    f = QFrame()
    f.setProperty("sans_theme", True)
    return f


CSS = """
QWidget#mailwin { background: #fff7fb; color: #3d2733; font-size: 13px; }
QLabel { color: #3d2733; background: transparent; }
QPushButton { background: #ffffff; color: #3d2733; border: 1px solid #ecd3df; border-radius: 9px; padding: 6px 12px; }
QPushButton:hover { background: #fde7ef; }
QPushButton#principal { background: #d6457f; color: white; border: none; font-weight: bold; }
QComboBox { background: #ffffff; color: #3d2733; border: 1px solid #ecd3df; border-radius: 9px; padding: 4px 10px; }
QComboBox QAbstractItemView { background: #ffffff; color: #3d2733; selection-background-color: #fde7ef; }
QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QTextBrowser { background: #ffffff; color: #3d2733; border: none; font-size: 14px; }
QFrame#panneau { background: #ffffff; border: 1px solid #f1dfe8; border-radius: 14px; }
QFrame#viki { background: #EEEDFE; border-radius: 10px; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #ecd3df; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
"""

# 🎨 les thèmes : chaque couleur du thème rose (l'original) est remplacée par celle du thème choisi
THEMES_MAIL = (("nuit", "🌙 Nuit étoilée"), ("rose", "🌸 Rose Viki"), ("papier", "📜 Papier à lettres"),
               ("menthe", "🌿 Menthe zen"))
_NUIT = {"#fff7fb": "#151a2e", "#3d2733": "#e6e9f5", "#ffffff": "#1e2440", "#ecd3df": "#3a4268",
         "#fde7ef": "#2e2a5c", "#d6457f": "#7F77DD", "#f1dfe8": "#2a3150", "#eeedfe": "#2e2a5c",
         "#3c3489": "#CECBF6", "#8d7482": "#aab0cc",
         "#fbeaf0": "#4B1528", "#72243e": "#F4C0D1", "#faeeda": "#412402", "#633806": "#FAC775",
         "#e1f5ee": "#04342C", "#085041": "#9FE1CB", "#fcebeb": "#501313", "#791f1f": "#F7C1C1",
         "#f1efe8": "#2C2C2A", "#444441": "#D3D1C7", "#e6f1fb": "#042C53", "#0c447c": "#B5D4F4",
         "#faece7": "#4A1B0C", "#712b13": "#F5C4B3", "#eaf3de": "#173404", "#27500a": "#C0DD97"}
_PAPIER = {"#fff7fb": "#f4ead7", "#3d2733": "#3a2a1a", "#ffffff": "#fffaf0", "#ecd3df": "#dcc8a4",
           "#fde7ef": "#f3e2c4", "#d6457f": "#A32D2D", "#f1dfe8": "#dcc8a4", "#eeedfe": "#FAEEDA",
           "#3c3489": "#633806", "#8d7482": "#7a5a35"}
_MENTHE = {"#fff7fb": "#f1faf6", "#3d2733": "#173b30", "#ecd3df": "#cfe9dd", "#fde7ef": "#e3f4ec",
           "#d6457f": "#1D9E75", "#f1dfe8": "#cfe9dd", "#eeedfe": "#E1F5EE", "#3c3489": "#085041",
           "#8d7482": "#5f7a70"}
PALETTES = {"rose": {}, "nuit": _NUIT, "papier": _PAPIER, "menthe": _MENTHE}
_HEX = re.compile(r"#[0-9a-fA-F]{6}\b")


def peindre(texte, theme):
    pal = PALETTES.get(theme, {})
    if not pal or not texte:
        return texte
    return _HEX.sub(lambda mo: pal.get(mo.group(0).lower(), mo.group(0)), texte)


def teinte(cle):
    h = int(hashlib.md5((cle or "?").lower().encode("utf-8", "ignore")).hexdigest(), 16)
    return TEINTES[h % len(TEINTES)]


def initiales(nom):
    mots = [m for m in re.split(r"[\s._@-]+", nom or "") if m and m[0].isalnum()]
    if not mots:
        return "?"
    return (mots[0][0] + (mots[1][0] if len(mots) > 1 else (mots[0][1] if len(mots[0]) > 1 else ""))).upper()


URL_RE = re.compile(r"(https?://|www\.)\S+", re.I)


def nettoyer(texte):
    """Les longs liens de pub (pistage) deviennent « 🔗 lien (site) » : lisible, et plus rien ne déborde."""
    def court(mo):
        u = mo.group(0)
        site = re.sub(r"^(https?://)?(www\.)?", "", u, flags=re.I).split("/")[0].split("?")[0][:40]
        return f"🔗 {tr('lien')} ({site})"
    t = URL_RE.sub(court, texte or "")
    t = re.sub(r"\S{60,}", lambda mo: mo.group(0)[:40] + "…", t)          # les autres mots interminables
    t = re.sub(r"[ \t]+\n", "\n", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def etiquette(m):
    t = f"{m.get('adresse', '')} {m.get('sujet', '')} {(m.get('texte') or '')[:600]}".lower()
    for nom, ico, fond, enc, motif in ETIQUETTES:
        if re.search(motif, t):
            return nom, ico, fond, enc
    return "perso", "💗", "#FBEAF0", "#72243E"


def apercu(m, n=90):
    t = re.sub(r"\s+", " ", URL_RE.sub("", m.get("texte") or "")).strip()
    t = re.sub(r"\S{40,}", "", t).strip()
    return (t[:n] + "…") if len(t) > n else (t or tr("(pas de texte)"))


def petit_mot(m):
    """Une phrase de Viki sur le mail, faite sur place (sans IA, rien n'est envoyé)."""
    nom = (m.get("de") or "").split("<")[0].strip() or tr("Quelqu'un")
    et = etiquette(m)[0]
    propre = re.sub(r"\s+", " ", re.sub(r"\S{40,}", "", URL_RE.sub(" ", m.get("texte") or ""))).strip()
    phrases = [x for x in re.split(r"(?<=[.!?])\s", propre) if len(re.findall(r"[a-zA-ZÀ-ÿ]", x)) > 8]
    phrase = (phrases[0] if phrases else html.unescape(m.get("sujet") or ""))[:160]
    phrase = phrase[:1].upper() + phrase[1:]
    debut = {"achat": tr("Une histoire d'achat ou de colis."), "travail": tr("Ça parle de travail."),
             "sécurité": tr("Attention, c'est un mail de sécurité : vérifie bien l'expéditeur."),
             "pub": tr("Ça ressemble à de la pub.")}.get(et, "")
    return f"<b>{html.escape(nom)}</b> — {html.escape(debut)} {html.escape(phrase)}".strip()


def pastille(texte, fond, enc, taille=11):
    l = _L(texte)
    l.setProperty("sans_theme", True)
    l.setStyleSheet(f"background:{fond}; color:{enc}; border-radius:8px; padding:2px 8px; font-size:{taille}px;")
    l.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
    return l


def avatar(m, d=34):
    fond, enc = teinte(m.get("adresse") or m.get("de"))
    l = _L(initiales(m.get("de") or m.get("adresse")))
    l.setProperty("sans_theme", True)
    l.setFixedSize(d, d)
    l.setAlignment(Qt.AlignmentFlag.AlignCenter)
    l.setStyleSheet(f"background:{fond}; color:{enc}; border-radius:{d // 2}px; font-weight:bold; "
                    f"font-size:{max(10, d // 3)}px;")
    return l


class VueMail(QTextBrowser):
    """Le mail en HTML, avec ses images : celles qui sont DANS le mail s'affichent tout de suite ;
    celles d'internet seulement si tu cliques « Afficher les images » (sinon, rien n'est téléchargé)."""

    def __init__(self):
        super().__init__()
        self.cid = {}          # cid -> QImage
        self.web = {}          # url -> QImage (téléchargées à ta demande)
        self.html_mode = False

    def loadResource(self, typ, url):
        from PyQt6.QtGui import QImage, QTextDocument
        if typ == QTextDocument.ResourceType.ImageResource.value or typ == QTextDocument.ResourceType.ImageResource:
            u = url.toString()
            img = None
            if u.lower().startswith("cid:"):
                img = self.cid.get(u[4:].strip("<>"))
            elif u.lower().startswith(("http://", "https://", "//")):
                img = self.web.get(u if not u.startswith("//") else "https:" + u)
                if img is None:
                    return QImage()                    # pas téléchargée : rien (et pas de pistage)
            if img is not None:
                lim = max(200, self.viewport().width() - 40)
                if img.width() > lim:
                    img = img.scaledToWidth(lim, Qt.TransformationMode.SmoothTransformation)
                return img
            return QImage()
        return super().loadResource(typ, url)


IMG_WEB_RE = re.compile(r"""<img\b[^>]*?\bsrc\s*=\s*["']?((?:https?:)?//[^"'\s>]+)""", re.I)


_VIDES = {"img", "br", "hr", "meta", "link", "base", "input", "col", "area", "source", "wbr", "param", "track"}
_CACHE_RE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|mso-hide\s*:\s*all|max-height\s*:\s*0(px)?\s*(;|$)|"
                       r"opacity\s*:\s*0(\.0+)?\s*(;|$)|font-size\s*:\s*0(px)?\s*(;|$)", re.I)
_TAILLE_RE = re.compile(r"(?<![-\w])(min-|max-)?(width|height)\s*:[^;]*;?", re.I)


_BLOCS = {"table": "div", "tbody": "div", "thead": "div", "tfoot": "div", "tr": "div", "td": "div", "th": "div",
          "center": "div", "body": "div", "html": "div"}
_NOMMEES = {"white": (255, 255, 255), "black": (0, 0, 0), "#fff": (255, 255, 255), "#000": (0, 0, 0)}


def _lum(c):
    """Clarté (0..1) d'une couleur CSS simple, ou None."""
    c = (c or "").strip().lower().replace("!important", "").strip()
    rgb = _NOMMEES.get(c)
    m = re.fullmatch(r"#([0-9a-f]{3})", c)
    if m:
        rgb = tuple(int(x * 2, 16) for x in m.group(1))
    m = re.fullmatch(r"#([0-9a-f]{6})", c)
    if m:
        rgb = tuple(int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4))
    m = re.match(r"rgba?\(\s*(\d+)\D+(\d+)\D+(\d+)", c)
    if m:
        rgb = tuple(int(x) for x in m.groups())
    if not rgb:
        return None
    return (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255


def _couleurs_lisibles(style):
    """Mode lecture : pas de texte presque blanc, pas de fond sombre (sinon, ici, ça devient invisible)."""
    out = []
    for decl in style.split(";"):
        if ":" not in decl:
            continue
        k, v = decl.split(":", 1)
        k = k.strip().lower()
        if k == "color":
            l = _lum(v)
            if l is not None and l > 0.8:
                continue
        if k in ("background", "background-color"):
            l = _lum(v.split()[0] if v.split() else "")
            if l is None or l < 0.55:
                continue                                  # fond sombre ou image : on garde la feuille claire
        if k in ("background-image", "position", "float", "display", "line-height", "letter-spacing"):
            continue
        out.append(f"{k}:{v.strip()}")
    return ";".join(out)


def _texte_de(h):
    return re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", h or "")).strip()


def html_propre(h, cacher=True):
    """Prépare un mail HTML pour l'afficheur de Qt, qui ne comprend pas tout :
    - enlève ce qui est caché (version téléphone, texte d'aperçu…) : sinon il s'affiche quand même ;
    - enlève les largeurs fixes des tableaux et des cases : sinon une colonne s'écrase et le texte
      s'écrit lettre par lettre, à la verticale ;
    - enlève scripts, formulaires, styles globaux et commentaires Outlook."""
    from html.parser import HTMLParser
    h = re.sub(r"(?is)<!--\[if.*?<!\[endif\]-->", "", h)
    h = re.sub(r"(?is)<!--.*?-->", "", h)
    h = re.sub(r"(?is)<(script|iframe|object|embed|form|style|title|head)\b.*?</\1\s*>", "", h)
    brut = h
    out = []
    saute = [None, 0]                                 # le bloc caché qu'on saute : (sa balise, profondeur)

    class P(HTMLParser):
        def handle_starttag(self, tag, attrs):
            vide = tag in _VIDES
            d = dict((k.lower(), v or "") for k, v in attrs)
            if saute[0]:                              # on ne compte que la même balise : un <p> mal fermé
                if tag == saute[0]:                   # dedans ne peut plus avaler tout le reste du mail
                    saute[1] += 1
                return
            if tag in ("meta", "link", "base", "input", "button", "select", "textarea"):
                return
            style = d.get("style", "")
            if tag == "img" and d.get("width") in ("1", "0") and d.get("height") in ("1", "0"):
                return                                # pixel espion
            if cacher and (_CACHE_RE.search(style) or "hidden" in d):
                if not vide and tag not in ("body", "html", "table", "tbody"):
                    saute[0], saute[1] = tag, 1
                return
            garde = []
            sortie = _BLOCS.get(tag, tag)                 # les tableaux de mise en page deviennent des blocs
            if sortie != tag and d.get("align") in ("center", "right"):
                garde.append(f'align="{d["align"]}"')
            for k, v in attrs:
                k = k.lower()
                if k.startswith("on") or k in ("class", "id"):
                    continue
                if sortie != tag and k in ("align", "valign", "cellpadding", "cellspacing", "border", "bgcolor",
                                           "background", "colspan", "rowspan", "role"):
                    continue
                if k == "bgcolor" or k == "background":
                    continue
                if k == "color":
                    l = _lum(v)
                    if l is not None and l > 0.8:
                        continue
                if k in ("width", "height") and tag != "img":
                    continue                              # pas de largeur fixe sur les tableaux et les cases
                if k == "style":
                    v = _couleurs_lisibles(_TAILLE_RE.sub("", v or "")) if tag != "img" else (v or "")
                    if not v.strip():
                        continue
                if k == "width" and tag == "img":
                    try:
                        if int(re.sub(r"\D", "", v or "0") or 0) > 900:
                            continue
                    except ValueError:
                        continue
                garde.append(f'{k}="{(v or "").replace(chr(34), "&quot;")}"' if v is not None else k)
            out.append(f"<{sortie}{(' ' + ' '.join(garde)) if garde else ''}>")

        def handle_startendtag(self, tag, attrs):
            self.handle_starttag(tag, attrs)

        def handle_endtag(self, tag):
            if saute[0]:
                if tag == saute[0]:
                    saute[1] -= 1
                    if saute[1] <= 0:
                        saute[0], saute[1] = None, 0
                return
            if tag not in _VIDES:
                out.append(f"</{_BLOCS.get(tag, tag)}>")

        def handle_data(self, data):
            if not saute[0]:
                out.append(data.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

        def handle_entityref(self, name):
            if not saute[0]:
                out.append(f"&{name};")

        def handle_charref(self, name):
            if not saute[0]:
                out.append(f"&#{name};")
    try:
        p = P(convert_charrefs=False)
        p.feed(h)
        p.close()
        res = "".join(out)
        for _ in range(6):                                # les blocs vides (cases d'espacement) disparaissent
            res2 = re.sub(r"(?is)<div[^>]*>(\s|&nbsp;|&#160;|<br>|&zwnj;|&#8204;|&#847;|\u200c|\u034f)*</div>", "", res)
            if res2 == res:
                break
            res = res2
        # filet de sécurité : si le nettoyage a fait disparaître presque tout le texte, on garde le caché
        avant, apres = len(_texte_de(brut)), len(_texte_de(res))
        if cacher and avant > 120 and apres < 0.35 * avant:
            return html_propre(brut, cacher=False)
        return res
    except Exception:
        return re.sub(r"(?is)<(meta|link|base)\b[^>]*>", "", h)


def telecharger_images(urls, maxi=40, octets=4_000_000):
    """Télécharge les images d'un mail (seulement quand tu le demandes) -> {url: octets}."""
    import urllib.request
    out = {}
    for u in list(dict.fromkeys(urls))[:maxi]:
        try:
            v = u if not u.startswith("//") else "https:" + u
            rq = urllib.request.Request(v, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Viki"})
            with urllib.request.urlopen(rq, timeout=12) as r:
                data = r.read(octets + 1)
            if len(data) <= octets:
                out[v] = data
        except Exception:
            pass
    return out


class Case(QFrame):
    """Un mail cliquable (carte, ligne ou enveloppe)."""

    def __init__(self, fen, i, style):
        super().__init__()
        self.setProperty("sans_theme", True)
        self.fen, self.i, self.style_ = fen, i, style
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        m = fen.items[i]
        et = etiquette(m)
        nom = html.escape((m.get("de") or "?").split("<")[0].strip()[:40])
        sujet = html.escape((m.get("sujet") or tr("(sans sujet)"))[:70])
        if style == "cartes":
            v = QVBoxLayout(self)
            v.setContentsMargins(12, 10, 12, 10)
            h = QHBoxLayout()
            h.addWidget(avatar(m))
            t = _L(f"<b>{nom}</b><br><span style='color:#8d7482; font-size:11px'>"
                       f"{html.escape(m.get('date', '')[:22])}</span>")
            h.addWidget(t, 1)
            v.addLayout(h)
            s = _L(f"<b>{sujet}</b>")
            s.setWordWrap(True)
            v.addWidget(s)
            a = _L(apercu(m))
            a.setTextFormat(Qt.TextFormat.PlainText)
            a.setWordWrap(True)
            a.setStyleSheet("color:#8d7482; font-size:12px;")
            v.addWidget(a)
            v.addWidget(pastille(f"{et[1]} {tr(et[0])}", et[2], et[3]))
            self.setMinimumHeight(150)
        elif style == "messagerie":
            h = QHBoxLayout(self)
            h.setContentsMargins(10, 7, 10, 7)
            h.addWidget(avatar(m, 30))
            t = _L(f"<b>{nom}</b> <span style='color:#8d7482; font-size:11px'>"
                       f"· {html.escape(m.get('date', '')[:22])}</span><br>{sujet}")
            t.setWordWrap(True)
            h.addWidget(t, 1)
            h.addWidget(_L(et[1]))
        else:                                        # courrier : une enveloppe
            v = QVBoxLayout(self)
            v.setContentsMargins(8, 10, 8, 10)
            ico = _L({"achat": "📦", "travail": "💼", "sécurité": "🔐", "pub": "📣"}.get(et[0], "💌"))
            ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ico.setStyleSheet("font-size:34px;")
            v.addWidget(ico)
            t = _L(f"<b>{nom[:18]}</b>")
            t.setAlignment(Qt.AlignmentFlag.AlignCenter)
            v.addWidget(t)
            s = _L(sujet[:34])
            s.setWordWrap(True)
            s.setAlignment(Qt.AlignmentFlag.AlignCenter)
            s.setStyleSheet("color:#8d7482; font-size:12px;")
            v.addWidget(s)
            self.setMinimumHeight(130)
        self.choisi(False)

    def choisi(self, oui):
        self._choisi(oui)
        if self.fen.__dict__.get("theme"):
            self.setProperty("orig_ss", self.styleSheet())
            n = peindre(self.styleSheet(), self.fen.theme)
            self.setProperty("th_ss", n)
            self.setStyleSheet(n)

    def _choisi(self, oui):
        if self.style_ == "messagerie":
            fond = "#fde7ef" if oui else "transparent"
            bord = "none"
        else:
            fond = "#ffffff"
            bord = "2px solid #d6457f" if oui else "1px solid #f1dfe8"
        self.setStyleSheet(f"Case {{ background:{fond}; border:{bord}; border-radius:12px; }}")

    def mousePressEvent(self, e):
        self.fen.choisir(self.i)


class MailWindow(QWidget):
    def __init__(self, comp, items):
        super().__init__(None, Qt.WindowType.Window)
        self.comp = comp
        self.tous = list(items)                      # les mails de toutes les adresses
        self.items = list(items)                     # ceux qu'on montre (selon l'adresse choisie)
        self.cur_i = -1
        self.cases = []
        self.setObjectName("mailwin")
        self.setProperty("sans_theme", True)
        self.theme = comp.cfg.get("mail_theme", "nuit")
        self._css()
        self.setWindowTitle("📧 " + tr("Mes mails") + " — " + comp.char.get("name", "Viki"))
        self.resize(1040, 660)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 12, 14, 12)
        haut = QHBoxLayout()
        self.titre = _L()
        haut.addWidget(self.titre, 1)
        haut.addWidget(_L(tr("Style :")))
        self.style_box = QComboBox()
        self.style_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        for k, lab in STYLES:
            self.style_box.addItem(tr(lab), k)
        self.style_box.setCurrentIndex(max(0, self.style_box.findData(comp.cfg.get("mail_style", "cartes"))))
        self.style_box.currentIndexChanged.connect(self._style_change)
        haut.addWidget(self.style_box)
        haut.addWidget(_L(tr("Thème :")))
        self.theme_box = QComboBox()
        self.theme_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        for k, lab in THEMES_MAIL:
            self.theme_box.addItem(tr(lab), k)
        self.theme_box.setCurrentIndex(max(0, self.theme_box.findData(comp.cfg.get("mail_theme", "nuit"))))
        self.theme_box.currentIndexChanged.connect(self._theme_change)
        haut.addWidget(self.theme_box)
        # 📬 plusieurs adresses : on choisit laquelle regarder (ou toutes)
        self.compte_box = QComboBox()
        self.compte_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.compte_box.setMinimumContentsLength(24)
        self.compte_box.currentIndexChanged.connect(self._filtrer)
        haut.addWidget(self.compte_box)
        self.b_pubs = QPushButton()
        self.b_pubs.setCheckable(True)
        self.b_pubs.setChecked(not comp.cfg.get("mail_masquer_pubs", True))
        self.b_pubs.setToolTip(tr("Afficher ou replier les mails de pub (promos, newsletters…)"))
        self.b_pubs.toggled.connect(self._basculer_pubs)
        haut.addWidget(self.b_pubs)
        b_adr = QPushButton("➕ " + tr("Adresse"))
        b_adr.setToolTip(tr("Ajouter ou retirer une adresse mail"))
        b_adr.clicked.connect(lambda: self._menu_comptes(b_adr))
        haut.addWidget(b_adr)
        b = QPushButton("🔄 " + tr("Actualiser"))
        b.clicked.connect(self.refresh)
        haut.addWidget(b)
        v.addLayout(haut)
        corps = QHBoxLayout()
        corps.setSpacing(12)
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.zone.setMinimumWidth(340)
        corps.addWidget(self.zone, 11)
        pan = _F()
        pan.setObjectName("panneau")
        pan.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)   # le contenu ne l'élargit pas
        pan.setMinimumWidth(360)
        pv = QVBoxLayout(pan)
        pv.setContentsMargins(14, 12, 14, 12)
        self.viki = _F()
        self.viki.setObjectName("viki")
        vh = QHBoxLayout(self.viki)
        vh.setContentsMargins(10, 6, 10, 6)
        self.viki_txt = _L()
        self.viki_txt.setWordWrap(True)
        self.viki_txt.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.viki_txt.setStyleSheet("color:#3C3489; font-size:12px;")
        vh.addWidget(_L("✨"))
        vh.addWidget(self.viki_txt, 1)
        pv.addWidget(self.viki)
        self.entete = _L()
        self.entete.setWordWrap(True)
        self.entete.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.entete.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        pv.addWidget(self.entete)
        self.complets = {}                           # uid -> mail entier (HTML, images)
        self.barre_img = QFrame()
        bi = QHBoxLayout(self.barre_img)
        bi.setContentsMargins(8, 4, 8, 4)
        self.img_txt = _L()
        self.img_txt.setStyleSheet("color:#8d7482; font-size:12px;")
        bi.addWidget(self.img_txt, 1)
        self.b_img = QPushButton("🖼️ " + tr("Afficher les images"))
        self.b_img.setToolTip(tr("Les images de ce mail sont sur internet : les afficher les télécharge "
                                 "(l'expéditeur peut alors savoir que tu l'as ouvert)."))
        self.b_img.clicked.connect(self._images_web)
        bi.addWidget(self.b_img)
        self.barre_img.hide()
        pv.addWidget(self.barre_img)
        self.view = VueMail()
        self.view.setOpenExternalLinks(False)
        self.view.setOpenLinks(False)
        self.view.anchorClicked.connect(self._lien)
        from PyQt6.QtGui import QTextOption
        self.view.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        pv.addWidget(self.view, 1)
        rang = QHBoxLayout()
        for lab, fn, nom in (("🔊 " + tr("Lire"), self.read, "principal"), ("✓ " + tr("Marquer comme lu"), self.mark, ""),
                             ("📝 " + tr("Résumer tout"), self.summary, ""), ("🌐 " + tr("Webmail"), self.webmail, "")):
            b = QPushButton(lab)
            if nom:
                b.setObjectName(nom)
            b.clicked.connect(fn)
            rang.addWidget(b)
        self.b_txt = QPushButton("📄 " + tr("Texte seul"))
        self.b_txt.setCheckable(True)
        self.b_txt.setChecked(bool(self.comp.cfg.get("mail_texte_seul")))
        self.b_txt.setToolTip(tr("Afficher le mail en texte simple, sans la mise en page (si un mail s'affiche mal)"))
        self.b_txt.toggled.connect(self._texte_seul)
        rang.addWidget(self.b_txt)
        pv.addLayout(rang)
        corps.addWidget(pan, 13)
        v.addLayout(corps, 1)
        self._remplir_comptes()
        self.fill()

    # ---------- 📬 les adresses
    def _comptes(self):
        try:
            return [c.get("adresse", "") for c in mails.comptes()]
        except Exception:
            return []

    def _remplir_comptes(self):
        adrs = self._comptes()
        for m in self.tous:                          # une adresse vue dans les mails (ex. la démo)
            if m.get("compte") and m["compte"] not in adrs:
                adrs.append(m["compte"])
        cur = self.compte_box.currentData() or self.comp.cfg.get("mail_compte_vu", "")
        self.compte_box.blockSignals(True)
        self.compte_box.clear()
        self.compte_box.addItem(f"📬 {tr('Toutes mes adresses')} ({len(self.tous)})", "")
        for a in adrs:
            n = sum(1 for m in self.tous if m.get("compte") == a)
            self.compte_box.addItem(f"✉️ {a} ({n})", a)
        i = self.compte_box.findData(cur)
        self.compte_box.setCurrentIndex(i if i >= 0 else 0)
        self.compte_box.blockSignals(False)
        self.compte_box.setVisible(len(adrs) > 1)
        self._appliquer_filtre()

    def _appliquer_filtre(self):
        a = self.compte_box.currentData() or ""
        self.items = [m for m in self.tous if not a or m.get("compte") == a]
        pubs = [m for m in self.items if etiquette(m)[0] == "pub"]
        if hasattr(self, "b_pubs"):                   # 📣 les pubs repliées dans leur coin
            self.b_pubs.setText(f"📣 {tr('Pubs')} ({len(pubs)})")
            self.b_pubs.setVisible(bool(pubs))
            if not self.b_pubs.isChecked():
                self.items = [m for m in self.items if etiquette(m)[0] != "pub"]

    def _filtrer(self):
        self.comp.cfg["mail_compte_vu"] = self.compte_box.currentData() or ""
        self._appliquer_filtre()
        self.cur_i = -1
        self.fill()

    def _basculer_pubs(self, on):
        self.comp.cfg["mail_masquer_pubs"] = not on
        try:
            self.comp.save_cfg()
        except Exception:
            pass
        self._appliquer_filtre()
        self.cur_i = -1
        self.fill()

    def _menu_comptes(self, bouton):
        from PyQt6.QtWidgets import QMenu
        m = QMenu(self)
        m.addAction("➕ " + tr("Ajouter une adresse mail…"), lambda: self.comp.connecter_mails(nouveau=True))
        adrs = self._comptes()
        if adrs:
            m.addSeparator()
            for a in adrs:
                m.addAction("🗑️ " + tr("Retirer") + f" {a}", lambda aa=a: self._retirer(aa))
        m.exec(bouton.mapToGlobal(bouton.rect().bottomLeft()))

    def _retirer(self, adresse):
        from PyQt6.QtWidgets import QMessageBox
        r = QMessageBox.question(self, tr("Retirer une adresse"),
                                 tr("Je ne relèverai plus les mails de cette adresse, et j'oublie son mot de passe :")
                                 + f"\n{adresse}")
        if r != QMessageBox.StandardButton.Yes:
            return
        mails.retirer_compte(adresse)
        self.tous = [m for m in self.tous if m.get("compte") != adresse]
        self._remplir_comptes()
        self.fill()

    def _marquer(self):
        """Le thème de l'appli ne repeint pas cette fenêtre : elle a ses propres couleurs (le thème des mails)."""
        for w in [self] + self.findChildren(QWidget):
            w.setProperty("sans_theme", True)
            if w is self or w is getattr(self, "view", None):   # le mail garde sa feuille à lui
                continue
            ss = w.styleSheet()
            if ss and ss != w.property("th_ss"):          # une feuille de style neuve : c'est l'originale (rose)
                w.setProperty("orig_ss", ss)
            o = w.property("orig_ss")
            if o:
                n = peindre(o, self.theme)
                w.setProperty("th_ss", n)
                if n != ss:
                    w.setStyleSheet(n)
            if isinstance(w, QLabel):
                t = w.text()
                if t != w.property("th_txt"):             # un texte neuf : c'est l'original
                    w.setProperty("orig_txt", t)
                o = w.property("orig_txt") or ""
                if "#" in o:
                    n = peindre(o, self.theme)
                    w.setProperty("th_txt", n)
                    if n != t:
                        w.setText(n)

    def _css(self):
        css = peindre(CSS, self.theme)
        if self.theme == "papier":
            css += "\nQWidget#mailwin, QLabel, QTextBrowser { font-family: serif; }"
        self.setStyleSheet(css)

    def _theme_change(self):
        self.theme = self.theme_box.currentData() or "nuit"
        self.comp.cfg["mail_theme"] = self.theme
        try:
            self.comp.save_cfg()
        except Exception:
            pass
        self._css()
        self._marquer()

    # ---------- remplissage
    def _style(self):
        return self.style_box.currentData() or "cartes"

    def _style_change(self):
        self.comp.cfg["mail_style"] = self._style()
        try:
            self.comp.save_cfg()
        except Exception:
            pass
        self.fill(garder=True)

    def fill(self, garder=False):
        n = len(self.items)
        st = self._style()
        if st == "courrier":
            imp = sum(1 for m in self.items if etiquette(m)[0] in ("perso", "travail", "sécurité"))
            self.titre.setText(f"<span style='font-size:16pt'><b>💌 {tr('Tu as')} {n} "
                               f"{tr('lettre') if n == 1 else tr('lettres')}</b></span>"
                               + (f"  <span style='background:#FBEAF0; color:#72243E; border-radius:8px'>"
                                  f"&nbsp;{imp} {tr('à regarder')}&nbsp;</span>" if imp else ""))
        else:
            self.titre.setText(f"<span style='font-size:16pt'><b>📧 {tr('Mails non lus')}</b></span>  "
                               f"<span style='color:#8d7482'>{n}</span>")
        w = QWidget()
        self.cases = []
        if st == "messagerie":
            lay = QVBoxLayout(w)
            lay.setSpacing(2)
        else:
            lay = QGridLayout(w)
            lay.setSpacing(10)
        lay.setContentsMargins(2, 2, 6, 2)
        cols = 2 if st == "cartes" else 3
        for i in range(n):
            c = Case(self, i, st)
            self.cases.append(c)
            if st == "messagerie":
                lay.addWidget(c)
            else:
                lay.addWidget(c, i // cols, i % cols)
        if not n:
            vide = _L("🎉 " + tr("Aucun mail non lu. Ta boîte est tranquille !"))
            vide.setAlignment(Qt.AlignmentFlag.AlignCenter)
            vide.setStyleSheet("color:#8d7482; font-size:14px; padding:40px;")
            lay.addWidget(vide) if st == "messagerie" else lay.addWidget(vide, 0, 0)
        if st == "messagerie":
            lay.addStretch(1)
        else:
            for c in range(cols):
                lay.setColumnStretch(c, 1)
            lay.setRowStretch(n // cols + 1, 1)
        old = self.zone.takeWidget()
        if old is not None:
            old.deleteLater()
        self.zone.setWidget(w)
        self._marquer()
        i = self.cur_i if garder and 0 <= self.cur_i < n else (0 if n else -1)
        self.cur_i = -1
        if i >= 0:
            self.choisir(i)
        else:
            self.viki_txt.setText(tr("Rien de neuf pour l'instant."))
            self.entete.setText("")
            self.view.setHtml("")

    def choisir(self, i):
        if not 0 <= i < len(self.items):
            return
        for k, c in enumerate(self.cases):
            c.choisi(k == i)
        self.cur_i = i
        m = self.items[i]
        self.viki_txt.setText(petit_mot(m))
        et = etiquette(m)
        self.entete.setText(
            f"<span style='font-size:14pt'><b>{html.escape(m.get('sujet') or tr('(sans sujet)'))}</b></span><br>"
            f"<span style='color:#8d7482'>{html.escape(m.get('de', ''))} &lt;{html.escape(m.get('adresse', ''))}&gt;"
            f" · {html.escape(m.get('date', ''))}</span>  "
            + (f"<br><span style='color:#8d7482; font-size:11px'>📬 {tr('reçu sur')} "
               f"{html.escape(m.get('compte', ''))}</span> "
               if m.get("compte") and len({x.get("compte") for x in self.tous}) > 1 else "") +
            f"<span style='background:{et[2]}; color:{et[3]}'>&nbsp;{et[1]} {html.escape(tr(et[0]))}&nbsp;</span>")
        txt = nettoyer(m.get("texte") or "") or tr("(pas de texte)")
        self._marquer()
        self._mode_texte()
        self.view.setHtml("<div style='line-height:150%'>" + html.escape(txt).replace("\n", "<br>") + "</div>")
        self.barre_img.hide()
        uid = m.get("uid")
        if uid in self.complets:
            return self._afficher_complet(uid)
        if not m.get("demo"):
            s_ = mails.compte(m.get("compte", ""))

            def fini(r, u=uid):
                if isinstance(r, Exception) or not r:
                    return
                self.complets[u] = r
                if self.cur() is not None and self.cur().get("uid") == u:
                    self._afficher_complet(u)
            self.comp._bg(lambda: mails.complet(s_, uid), fini)

    # ---------- 🖼️ le mail en vrai, avec ses images
    def _mode_texte(self):
        from PyQt6.QtGui import QTextOption
        self.view.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.view.html_mode = False
        self.view.setStyleSheet("")

    def _texte_seul(self, on):
        self.comp.cfg["mail_texte_seul"] = bool(on)
        try:
            self.comp.save_cfg()
        except Exception:
            pass
        if 0 <= self.cur_i < len(self.items):
            self.choisir(self.cur_i)

    def _afficher_complet(self, uid):
        from PyQt6.QtGui import QImage
        if self.b_txt.isChecked():                   # 📄 texte seul : on garde l'affichage simple
            return
        r = self.complets.get(uid) or {}
        h = r.get("html") or ""
        cid = {}
        for k, (data, _t) in (r.get("images") or {}).items():
            img = QImage.fromData(data)
            if not img.isNull():
                cid[k] = img
        self.view.cid = cid
        self.view.web = r.get("web_img") or {}
        pieces = [(n, d) for n, d, _t in (r.get("pieces") or [])]
        if not h and not pieces:
            return
        if not h:
            h = "<div>" + html.escape(nettoyer(r.get("texte") or "")).replace("\n", "<br>") + "</div>"
        # les images jointes (pas dans le texte) : en bas, comme des photos posées sur la lettre
        for k, (n, d) in enumerate(pieces[:12]):
            img = QImage.fromData(d)
            if not img.isNull():
                cle = f"piece{k}"
                self.view.cid[cle] = img
                h += f"<p style='margin-top:14px'><img src='cid:{cle}'><br><small>📎 {html.escape(n)}</small></p>"
        h = html_propre(h)                           # sans le caché ni les pixels espions
        if len(_texte_de(h)) < 15 and not cid and len((r.get("texte") or "").strip()) > 40:
            return                                    # rien de lisible en HTML : on garde la version texte
        web = IMG_WEB_RE.findall(h)
        manquent = [u for u in web if (u if not u.startswith("//") else "https:" + u) not in self.view.web]
        if manquent and not r.get("web_img"):
            self.img_txt.setText(f"🖼️ {len(set(manquent))} " + tr("image(s) sur internet, pas encore affichées."))
            self.barre_img.show()
        else:
            self.barre_img.hide()
        # sur une feuille claire : les mails HTML sont dessinés pour un fond blanc
        from PyQt6.QtGui import QTextOption
        self.view.setWordWrapMode(QTextOption.WrapMode.WordWrap)
        self.view.html_mode = True
        self.view.setStyleSheet("QTextBrowser { background:#fefefe; color:#202020; border-radius:10px; padding:6px; }")
        self.view.document().clear()
        self.view.setHtml(h)

    def _images_web(self):
        m = self.cur()
        if not m:
            return
        uid = m.get("uid")
        r = self.complets.get(uid) or {}
        urls = IMG_WEB_RE.findall(html_propre(r.get("html") or ""))
        if not urls:
            return
        self.b_img.setEnabled(False)
        self.img_txt.setText(tr("Je télécharge les images…"))

        def fini(res, u=uid):
            from PyQt6.QtGui import QImage
            self.b_img.setEnabled(True)
            if isinstance(res, Exception):
                return self.img_txt.setText(tr("Je n'ai pas pu télécharger les images."))
            web = {}
            for url, data in res.items():
                img = QImage.fromData(data)
                if not img.isNull():
                    web[url] = img
            self.complets.setdefault(u, {})["web_img"] = web
            if self.cur() is not None and self.cur().get("uid") == u:
                self._afficher_complet(u)
        self.comp._bg(lambda: telecharger_images(urls), fini)

    def _lien(self, url):
        u = url.toString()
        if u.lower().startswith(("http://", "https://", "mailto:")):
            QDesktopServices.openUrl(url)

    def cur(self):
        return self.items[self.cur_i] if 0 <= self.cur_i < len(self.items) else None

    # ---------- actions (comme avant)
    def read(self):
        m = self.cur()
        if m:                                        # sans les liens : Viki ne lit pas des adresses interminables
            t = re.sub(r"\S{40,}", "", URL_RE.sub("", m.get("texte") or ""))
            self.comp.mail_read(dict(m, texte=re.sub(r"[ \t]+", " ", t)))

    def summary(self):
        if self.items:
            self.comp.mail_summary(self.items)

    def mark(self):
        m = self.cur()
        if not m:
            return
        s = mails.compte(m.get("compte", ""))
        i = self.cur_i

        def fin(r):
            if isinstance(r, Exception):
                return self.comp.say("Je n'ai pas pu le marquer comme lu : " + mails.explain(r))
            if 0 <= i < len(self.items):
                parti = self.items.pop(i)
                self.tous = [x for x in self.tous if x is not parti]
                self._remplir_comptes()
            self.cur_i = min(i, len(self.items) - 1)
            self.fill(garder=True)
        self.comp._bg(lambda: mails.mark_read(s, m["uid"]), fin)

    def webmail(self):
        m = self.cur()
        s = mails.compte(m.get("compte", "")) if m else mails.load()
        url = mails.FOURNISSEURS.get(s.get("fournisseur", ""), (None,) * 6)[5]
        if url:
            QDesktopServices.openUrl(QUrl(url))

    def refresh(self):
        self.viki_txt.setText(tr("Je regarde…"))

        def done(r):
            if isinstance(r, Exception):
                return self.viki_txt.setText(tr("Erreur :") + " " + html.escape(mails.explain(r)))
            self.tous = list(r)
            self._remplir_comptes()
            self.fill(garder=True)
        self.comp._bg(lambda: mails.tout_non_lus(limit=25, body=True), done)


def demo(comp):
    """Pour les tests : quelques faux mails."""
    items = [
        {"de": "Léa Martin", "adresse": "lea@example.org", "sujet": "Ce soir, ciné ?", "date": "dim. 6 déc. 18:42",
         "texte": "Salut ! On va voir le film à 21 h, tu viens avec nous ? Dis-moi vite.", "uid": 1, "demo": True},
        {"de": "Colis express", "adresse": "suivi@colis.example", "sujet": "Ton colis arrive demain",
         "date": "dim. 6 déc. 17:10", "texte": "Ta commande est en route. Livraison entre 9 h et 13 h.", "uid": 2},
        {"de": "Julien B.", "adresse": "julien@boulot.example", "sujet": "Planning de la semaine",
         "date": "sam. 5 déc. 10:02", "texte": "Je t'envoie le planning pour la réunion de lundi.", "uid": 3},
        {"de": "Boutique", "adresse": "news@shop.example", "sujet": "Soldes -50 % ce week-end",
         "date": "sam. 5 déc. 08:00", "texte": "Offre spéciale. Se désabonner en bas de page.", "uid": 4},
        {"de": "Compte", "adresse": "no-reply@compte.example", "sujet": "Nouvelle connexion à ton compte",
         "date": "ven. 4 déc. 22:15", "texte": "Une connexion a eu lieu. Si ce n'est pas toi, change ton mot de passe.",
         "uid": 5},
    ]
    for k, it in enumerate(items):
        it["compte"] = "moi@gmail.com" if k % 2 == 0 else "pro@exemple.fr"
        it["demo"] = True
    w = MailWindow(comp, items)
    QTimer.singleShot(0, w.show)
    return w
