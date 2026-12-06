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
    ("pub", "📣", "#F1EFE8", "#444441", r"promo|soldes|offre|newsletter|-\d+ ?%|d[ée]sabonn|unsubscribe|r[ée]duction"),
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
"""


def teinte(cle):
    h = int(hashlib.md5((cle or "?").lower().encode("utf-8", "ignore")).hexdigest(), 16)
    return TEINTES[h % len(TEINTES)]


def initiales(nom):
    mots = [m for m in re.split(r"[\s._@-]+", nom or "") if m and m[0].isalnum()]
    if not mots:
        return "?"
    return (mots[0][0] + (mots[1][0] if len(mots) > 1 else (mots[0][1] if len(mots[0]) > 1 else ""))).upper()


def etiquette(m):
    t = f"{m.get('sujet', '')} {m.get('adresse', '')} {(m.get('texte') or '')[:600]}".lower()
    for nom, ico, fond, enc, motif in ETIQUETTES:
        if re.search(motif, t):
            return nom, ico, fond, enc
    return "perso", "💗", "#FBEAF0", "#72243E"


def apercu(m, n=90):
    t = re.sub(r"\s+", " ", (m.get("texte") or "")).strip()
    return (t[:n] + "…") if len(t) > n else (t or tr("(pas de texte)"))


def petit_mot(m):
    """Une phrase de Viki sur le mail, faite sur place (sans IA, rien n'est envoyé)."""
    nom = (m.get("de") or "").split("<")[0].strip() or tr("Quelqu'un")
    et = etiquette(m)[0]
    phrase = re.split(r"(?<=[.!?])\s", re.sub(r"\s+", " ", (m.get("texte") or "")).strip())[0][:160]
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
        self.items = list(items)
        self.cur_i = -1
        self.cases = []
        self.setObjectName("mailwin")
        self.setProperty("sans_theme", True)
        self.setStyleSheet(CSS)
        self.setWindowTitle("📧 " + tr("Mes mails") + " — " + comp.char.get("name", "Viki"))
        self.resize(1040, 660)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 12, 14, 12)
        haut = QHBoxLayout()
        self.titre = _L()
        haut.addWidget(self.titre, 1)
        haut.addWidget(_L(tr("Style :")))
        self.style_box = QComboBox()
        for k, lab in STYLES:
            self.style_box.addItem(tr(lab), k)
        self.style_box.setCurrentIndex(max(0, self.style_box.findData(comp.cfg.get("mail_style", "cartes"))))
        self.style_box.currentIndexChanged.connect(self._style_change)
        haut.addWidget(self.style_box)
        b = QPushButton("🔄 " + tr("Actualiser"))
        b.clicked.connect(self.refresh)
        haut.addWidget(b)
        v.addLayout(haut)
        corps = QHBoxLayout()
        corps.setSpacing(12)
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        corps.addWidget(self.zone, 11)
        pan = _F()
        pan.setObjectName("panneau")
        pv = QVBoxLayout(pan)
        pv.setContentsMargins(14, 12, 14, 12)
        self.viki = _F()
        self.viki.setObjectName("viki")
        vh = QHBoxLayout(self.viki)
        vh.setContentsMargins(10, 6, 10, 6)
        self.viki_txt = _L()
        self.viki_txt.setWordWrap(True)
        self.viki_txt.setStyleSheet("color:#3C3489; font-size:12px;")
        vh.addWidget(_L("✨"))
        vh.addWidget(self.viki_txt, 1)
        pv.addWidget(self.viki)
        self.entete = _L()
        self.entete.setWordWrap(True)
        self.entete.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        pv.addWidget(self.entete)
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(False)
        self.view.setOpenLinks(False)
        pv.addWidget(self.view, 1)
        rang = QHBoxLayout()
        for lab, fn, nom in (("🔊 " + tr("Lire"), self.read, "principal"), ("✓ " + tr("Marquer comme lu"), self.mark, ""),
                             ("📝 " + tr("Résumer tout"), self.summary, ""), ("🌐 " + tr("Webmail"), self.webmail, "")):
            b = QPushButton(lab)
            if nom:
                b.setObjectName(nom)
            b.clicked.connect(fn)
            rang.addWidget(b)
        pv.addLayout(rang)
        corps.addWidget(pan, 13)
        v.addLayout(corps, 1)
        self.fill()

    def _marquer(self):
        """Le thème de l'appli ne repeint pas cette fenêtre : elle a ses propres couleurs douces."""
        for w in [self] + self.findChildren(QWidget):
            w.setProperty("sans_theme", True)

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
            f"<span style='background:{et[2]}; color:{et[3]}'>&nbsp;{et[1]} {html.escape(tr(et[0]))}&nbsp;</span>")
        txt = m.get("texte") or tr("(pas de texte)")
        self.view.setHtml("<div style='line-height:150%'>" + html.escape(txt).replace("\n", "<br>") + "</div>")

    def cur(self):
        return self.items[self.cur_i] if 0 <= self.cur_i < len(self.items) else None

    # ---------- actions (comme avant)
    def read(self):
        m = self.cur()
        if m:
            self.comp.mail_read(m)

    def summary(self):
        if self.items:
            self.comp.mail_summary(self.items)

    def mark(self):
        m = self.cur()
        if not m:
            return
        s = mails.load()
        i = self.cur_i

        def fin(r):
            if isinstance(r, Exception):
                return self.comp.say("Je n'ai pas pu le marquer comme lu : " + mails.explain(r))
            if 0 <= i < len(self.items):
                self.items.pop(i)
            self.cur_i = min(i, len(self.items) - 1)
            self.fill(garder=True)
        self.comp._bg(lambda: mails.mark_read(s, m["uid"]), fin)

    def webmail(self):
        s = mails.load()
        url = mails.FOURNISSEURS.get(s.get("fournisseur", ""), (None,) * 6)[5]
        if url:
            QDesktopServices.openUrl(QUrl(url))

    def refresh(self):
        s = mails.load()
        self.viki_txt.setText(tr("Je regarde…"))

        def done(r):
            if isinstance(r, Exception):
                return self.viki_txt.setText(tr("Erreur :") + " " + html.escape(mails.explain(r)))
            self.items = list(r)
            self.fill(garder=True)
        self.comp._bg(lambda: mails.unread(s, limit=25, body=True), done)


def demo(comp):
    """Pour les tests : quelques faux mails."""
    items = [
        {"de": "Léa Martin", "adresse": "lea@example.org", "sujet": "Ce soir, ciné ?", "date": "dim. 6 déc. 18:42",
         "texte": "Salut ! On va voir le film à 21 h, tu viens avec nous ? Dis-moi vite.", "uid": 1},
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
    w = MailWindow(comp, items)
    QTimer.singleShot(0, w.show)
    return w
