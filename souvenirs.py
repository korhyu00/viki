"""💗 Ce qu'elle garde de vous deux :
- « Ce que je sais de toi » : ses souvenirs rangés par thèmes, qu'on corrige ou efface d'un clic ;
- les choses à suivre : tu lui parles d'un entretien jeudi, elle te demande vendredi comment ça s'est passé ;
- l'album de vos moments : une victoire aux dames, une belle prise à la pêche, une première récolte…
Tout reste sur le PC."""
import datetime
import json
import re
import time
import unicodedata
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea,
                             QVBoxLayout, QWidget)

try:
    from i18n import tr
except Exception:
    def tr(t):
        return t

CSS = """
QWidget#souv { background: #fbf6fa; color: #2e1624; }
QWidget#souv QLabel { color: #2e1624; }
QLabel#theme { font-size: 15px; font-weight: 700; padding-top: 8px; }
QFrame#fait, QWidget#fait { background: white; border: 1px solid #f0dbe6; border-radius: 10px; }
QPushButton { background: white; border: 1px solid #ecd3df; border-radius: 9px; padding: 6px 10px; color: #2e1624; }
QPushButton:hover { background: #fdf0f5; }
QLineEdit { background: white; border: 1px solid #ecd3df; border-radius: 8px; padding: 6px; color: #2e1624; }
"""


def _sa(t):
    t = (t or "").lower().replace("œ", "oe").replace("æ", "ae")
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


# ------------------------------------------------------------------ 🧠 ce que je sais de toi
THEMES = [
    ("❤️", "Goûts", r"aime|adore|prefere|deteste|n'aime|fan|passion|joue|ecoute|regarde|lit |mange|boit|couleur|"
                    r"musique|film|serie|jeu|manga|anime|sport"),
    ("🎂", "Dates importantes", r"anniversaire|ne le|nee le|ne en|nee en|\b\d{1,2}/\d{1,2}\b|janvier|fevrier|mars|avril|"
                                r"mai|juin|juillet|aout|septembre|octobre|novembre|decembre"),
    ("👨‍👩‍👧", "Proches et animaux", r"mere|pere|maman|papa|soeur|frere|fils|fille|enfant|femme|mari|copine|copain|"
                                    r"ami|amie|famille|grand-|cousin|chat|chien|lapin|hamster|oiseau|poisson rouge|"
                                    r"animal|bebe|neveu|niece|oncle|tante|collegue|voisin"),
    ("💼", "Travail et études", r"travaille|metier|boulot|job|bureau|entreprise|patron|etudi|ecole|lycee|college|fac|"
                               r"universit|cours|examen|diplome|stage|formation|developpeur|code|programm"),
    ("🎯", "Projets et envies", r"projet|veut|voudrait|aimerait|reve|compte|prevoit|va bientot|objectif|apprendre|"
                               r"envie|souhaite|prepare"),
    ("🩺", "Santé et bien-être", r"allerg|malade|sante|medic|dort|sommeil|fatigu|regime|vegetar|vegan|diabet|asthme|"
                                r"lunettes|sport"),
    ("🏠", "Vie et lieux", r"habite|vit a|vit en|ville|maison|appartement|demenag|pays|region|quartier|voiture"),
]


def theme_de(fait):
    f = _sa(fait)
    for emo, nom, rx in THEMES:
        if re.search(rx, f):
            return emo, nom
    return "✨", "Autres"


class MemoireFenetre(QWidget):
    """Ses souvenirs, rangés par thèmes : on corrige ou on efface d'un clic, et on en ajoute."""

    def __init__(self, comp):
        super().__init__(None, Qt.WindowType.Window)
        self.comp = comp
        self.setObjectName("souv")
        self.setStyleSheet(CSS)
        nom = comp.char.get("name", "Viki")
        self.setWindowTitle(tr("🧠 Ce que je sais de toi") + " — " + nom)
        self.resize(620, 640)
        v = QVBoxLayout(self)
        t = QLabel(tr("Tout ce que je retiens de nos discussions. Corrige ou efface ce qui n'est plus vrai : "
                      "rien ne sort de ton PC."))
        t.setWordWrap(True)
        v.addWidget(t)
        h = QHBoxLayout()
        self.nouveau = QLineEdit()
        self.nouveau.setPlaceholderText(tr("Ajoute un souvenir (ex : il adore les chats)"))
        self.nouveau.returnPressed.connect(self._ajouter)
        h.addWidget(self.nouveau, 1)
        b = QPushButton("➕ " + tr("Ajouter"))
        b.clicked.connect(self._ajouter)
        h.addWidget(b)
        v.addLayout(h)
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        v.addWidget(self.zone, 1)
        h2 = QHBoxLayout()
        b = QPushButton("🗑 " + tr("Tout oublier"))
        b.clicked.connect(self._tout_oublier)
        h2.addWidget(b)
        h2.addStretch(1)
        b = QPushButton(tr("Fermer"))
        b.clicked.connect(self.close)
        h2.addWidget(b)
        v.addLayout(h2)
        self.remplir()

    def _faits(self):
        return self.comp.memory.setdefault("faits", [])

    def remplir(self):
        box = QWidget()
        box.setObjectName("souv")
        lay = QVBoxLayout(box)
        groupes = {}
        for i, f in enumerate(self._faits()):
            groupes.setdefault(theme_de(f), []).append((i, f))
        ordre = [(e, n) for e, n, _ in THEMES] + [("✨", "Autres")]
        if not groupes:
            vide = QLabel(tr("Je ne sais encore presque rien de toi… Parle-moi de toi, je retiendrai l'essentiel !"))
            vide.setWordWrap(True)
            lay.addWidget(vide)
        for cle in ordre:
            if cle not in groupes:
                continue
            t = QLabel(f"{cle[0]}  {tr(cle[1])}  ({len(groupes[cle])})")
            t.setObjectName("theme")
            lay.addWidget(t)
            for i, f in groupes[cle]:
                lay.addWidget(self._ligne(i, f))
        suivis = [x for x in self.comp.memory.get("a_suivre", []) if not x.get("fait")]
        if suivis:
            t = QLabel("📌  " + tr("Ce que je dois te demander") + f"  ({len(suivis)})")
            t.setObjectName("theme")
            lay.addWidget(t)
            for x in suivis:
                w = QWidget()
                w.setObjectName("fait")
                h = QHBoxLayout(w)
                h.setContentsMargins(10, 4, 6, 4)
                h.addWidget(QLabel(f"{x.get('quoi', '')} — {x.get('date', '')}"), 1)
                b = QPushButton("✖")
                b.setFixedWidth(34)
                b.setToolTip(tr("Ne pas me le demander"))
                b.clicked.connect(lambda _=False, x=x: (x.__setitem__("fait", True), self._sauver(), self.remplir()))
                h.addWidget(b)
                lay.addWidget(w)
        lay.addStretch(1)
        self.zone.setWidget(box)

    def _ligne(self, i, f):
        w = QWidget()
        w.setObjectName("fait")
        h = QHBoxLayout(w)
        h.setContentsMargins(10, 4, 6, 4)
        ed = QLineEdit(f)
        ed.setFrame(False)
        ed.editingFinished.connect(lambda i=i, ed=ed: self._modifier(i, ed.text()))
        h.addWidget(ed, 1)
        b = QPushButton("🗑")
        b.setFixedWidth(36)
        b.setToolTip(tr("Oublier ce souvenir"))
        b.clicked.connect(lambda _=False, i=i: self._effacer(i))
        h.addWidget(b)
        return w

    def _sauver(self):
        try:
            self.comp._save_memory()
        except Exception:
            pass

    def _modifier(self, i, txt):
        faits = self._faits()
        if 0 <= i < len(faits) and txt.strip() and txt.strip() != faits[i]:
            faits[i] = txt.strip()
            self._sauver()

    def _effacer(self, i):
        faits = self._faits()
        if 0 <= i < len(faits):
            faits.pop(i)
            self._sauver()
            self.remplir()

    def _ajouter(self):
        t = self.nouveau.text().strip()
        if t:
            self._faits().append(t)
            self.nouveau.clear()
            self._sauver()
            self.remplir()

    def _tout_oublier(self):
        r = QMessageBox.question(self, tr("Tout oublier"), tr("J'oublie vraiment tout ce que je sais de toi ?"))
        if r == QMessageBox.StandardButton.Yes:
            self.comp.memory["faits"] = []
            self.comp.memory["historique"] = []
            self.comp.chat_history = []
            self._sauver()
            self.remplir()


# ------------------------------------------------------------------ 📌 les choses à suivre
EVENEMENTS = r"(entretien(?: d'embauche)?|examen|exam|partiel|bac|brevet|oral|controle|interro|permis|code de la route|" \
             r"rendez-vous|rdv|medecin|dentiste|docteur|kine|operation|prise de sang|vaccin|radio|resultats?|" \
             r"match|competition|tournoi|concert|spectacle|audition|reunion|presentation|soutenance|" \
             r"anniversaire|mariage|fete|soiree|voyage|depart|demenagement|premier jour|rentree|date|" \
             r"rencard|visite|demarche|banque|avocat)"
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre", "octobre", "novembre",
        "decembre"]


def _quand(t, aujourd_hui):
    """La date dont parle la phrase (sans accents), sinon None."""
    if re.search(r"\b(ce soir|cet aprem|cet apres-midi|tout a l'heure|aujourd'hui|ce matin)\b", t):
        return aujourd_hui
    if re.search(r"\bapres-demain\b", t):
        return aujourd_hui + datetime.timedelta(days=2)
    if re.search(r"\bdemain\b", t):
        return aujourd_hui + datetime.timedelta(days=1)
    m = re.search(r"\b(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)( prochain)?\b", t)
    if m:
        d = (JOURS.index(m.group(1)) - aujourd_hui.weekday()) % 7 or 7
        return aujourd_hui + datetime.timedelta(days=d)
    m = re.search(r"\b(?:le )?(\d{1,2})(?:er)? (" + "|".join(MOIS) + r")\b", t)
    if m:
        try:
            d = datetime.date(aujourd_hui.year, MOIS.index(m.group(2)) + 1, int(m.group(1)))
            if d < aujourd_hui:
                d = d.replace(year=d.year + 1)
            return d
        except ValueError:
            return None
    m = re.search(r"\b(?:le )(\d{1,2})(?:er)?\b(?! ?(?:h|heures|ans|min|euros|%))", t)
    if m:
        try:
            j = int(m.group(1))
            d = aujourd_hui.replace(day=j)
            if d < aujourd_hui:
                mo = aujourd_hui.month % 12 + 1
                d = d.replace(month=mo, year=aujourd_hui.year + (mo == 1))
            return d
        except ValueError:
            return None
    if re.search(r"\bla semaine prochaine\b", t):
        return aujourd_hui + datetime.timedelta(days=7 - aujourd_hui.weekday() + 2)
    return None


def detecter(texte, aujourd_hui=None):
    """« J'ai un entretien jeudi » -> ("ton entretien", date) ; sinon None. Ce qui est dans le passé est ignoré."""
    aujourd_hui = aujourd_hui or datetime.date.today()
    t = _sa(texte)
    if re.search(r"\b(j'ai eu|c'etait|s'est passe|hier|la semaine derniere)\b", t):
        return None
    if not re.search(r"\b(j'ai|j'aurai|je passe|je vais|je pars|on a|on va|nous avons|y a|il y a|c'est|mon|ma|mes|"
                     r"je dois|je fais|j'ai rendez-vous)\b", t):
        return None
    m = re.search(r"\b(?:un|une|mon|ma|le|la|l'|mes|des|d')\s*(?:\w+\s)?" + EVENEMENTS + r"\b", t) or \
        re.search(r"\b" + EVENEMENTS + r"\b", t)
    if not m:
        return None
    quand = _quand(t, aujourd_hui)
    if not quand or (quand - aujourd_hui).days > 60:
        return None
    mot = m.group(m.lastindex)
    joli = {"rdv": "rendez-vous", "medecin": "rendez-vous chez le médecin", "exam": "examen", "controle": "contrôle",
            "operation": "opération", "resultat": "résultats", "resultats": "résultats", "fete": "fête",
            "soiree": "soirée", "depart": "départ", "demenagement": "déménagement", "rentree": "rentrée",
            "competition": "compétition", "reunion": "réunion", "presentation": "présentation",
            "demarche": "démarche", "kine": "séance de kiné", "interro": "interro", "dentiste": "rendez-vous chez le dentiste",
            "docteur": "rendez-vous chez le docteur", "date": "rendez-vous", "rencard": "rencard"}.get(mot, mot)
    fem = joli.split()[0] in ("operation", "opération", "prise", "radio", "fête", "soirée", "rentrée", "compétition",
                              "réunion", "présentation", "démarche", "séance", "visite", "banque", "interro", "audition")
    art = "ta " if fem and not re.match(r"[aeiouéèh]", joli) else "ton "
    return (art + joli if not joli.startswith(("résultats",)) else "tes " + joli), quand


def memoriser(memory, texte, aujourd_hui=None):
    """Retient l'évènement (s'il y en a un) ; renvoie la phrase de Viki pour montrer qu'elle a compris, ou ""."""
    r = detecter(texte, aujourd_hui)
    if not r:
        return ""
    quoi, quand = r
    lst = memory.setdefault("a_suivre", [])
    if any(x.get("quoi") == quoi and x.get("date") == quand.isoformat() for x in lst):
        return ""
    lst.append({"quoi": quoi, "date": quand.isoformat(), "fait": False, "texte": texte[:160]})
    del lst[:-30]
    return quoi


def _quand_dit(date, aujourd_hui):
    d = (aujourd_hui - date).days
    if d <= 0:
        return "d'aujourd'hui"
    if d == 1:
        return "d'hier"
    if d < 7:
        return "de " + JOURS[date.weekday()]
    return "de l'autre jour"


def a_demander(memory, maintenant=None):
    """La question à poser maintenant (un évènement passé, pas encore demandé), ou None."""
    maintenant = maintenant or datetime.datetime.now()
    auj = maintenant.date()
    for x in memory.get("a_suivre", []):
        if x.get("fait"):
            continue
        try:
            d = datetime.date.fromisoformat(x["date"])
        except Exception:
            x["fait"] = True
            continue
        if (auj - d).days > 10:
            x["fait"] = True                                    # trop vieux : on laisse tomber
            continue
        if d < auj or (d == auj and maintenant.hour >= 19):
            x["fait"] = True
            quoi = x["quoi"]
            q = _quand_dit(d, auj)
            return (f"Au fait… {quoi} {q}, ça s'est passé comment ?" if d < auj else
                    f"Alors, {quoi} d'aujourd'hui, ça s'est bien passé ?")
    return None


# ------------------------------------------------------------------ 📸 l'album de vos moments
def dossier_album(comp):
    d = Path(getattr(comp, "album_dir", "") or (Path.home() / ".config" / "viki" / "album"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def _index(d):
    try:
        return json.loads((d / "album.json").read_text(encoding="utf-8"))
    except Exception:
        return []


def ajouter(comp, titre, image=None, emo="📸"):
    """Un souvenir de plus : un titre, une image (QPixmap / QWidget à photographier) et la date."""
    if not comp.cfg.get("album_auto", True):
        return None
    d = dossier_album(comp)
    lst = _index(d)
    if lst and lst[-1].get("titre") == titre and time.time() - lst[-1].get("t", 0) < 120:
        return None                                            # (pas deux fois le même moment)
    nom = ""
    try:
        pm = image.grab() if isinstance(image, QWidget) else image
        if isinstance(pm, QPixmap) and not pm.isNull():
            if pm.width() > 720:
                pm = pm.scaledToWidth(720, Qt.TransformationMode.SmoothTransformation)
            nom = datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + ".jpg"
            pm.save(str(d / nom), "JPG", 88)
    except Exception:
        nom = ""
    lst.append({"titre": titre, "emo": emo, "image": nom, "date": datetime.date.today().isoformat(), "t": time.time()})
    if len(lst) > 400:                                         # on garde les 400 plus récents
        for x in lst[:-400]:
            try:
                (d / x.get("image", "")).unlink()
            except Exception:
                pass
        lst = lst[-400:]
    (d / "album.json").write_text(json.dumps(lst, ensure_ascii=False, indent=1), encoding="utf-8")
    return lst[-1]


# 📂 les catégories de l'album (devinées d'après l'icône du souvenir)
CATS = [("tout", "✨ Tout"), ("peche", "🎣 Pêche"), ("jardin", "🌱 Jardin"), ("dessin", "🎨 Dessins"),
        ("jeux", "🎮 Jeux"), ("semaine", "📅 Semaines"), ("autres", "💜 Autres")]
_POISSONS = set("🐟🐠🐡🦈🐙🦀🐢🐋🐬🦑🦐🥾💌🍾🐚🪼🐉")
_JARDIN = set("🥬🥕🍓🍅🌻🎃🌼🍉🎄🌱🧺")


def categorie(x):
    e = x.get("emo", "") or ""
    t = (x.get("titre", "") or "").lower()
    if e in _POISSONS or "pêche" in t:
        return "peche"
    if e in _JARDIN or "récolte" in t or "jardin" in t:
        return "jardin"
    if e == "🎨" or "dessin" in t:
        return "dessin"
    if e == "📅" or "semaine" in t:
        return "semaine"
    if e in ("🏆", "🎮", "🎲", "♟️") or "victoire" in t or "partie" in t or "gagné" in t:
        return "jeux"
    return "autres"


class AlbumFenetre(QWidget):
    def __init__(self, comp):
        super().__init__(None, Qt.WindowType.Window)
        self.comp = comp
        self.setObjectName("souv")
        self.setStyleSheet(CSS)
        self.setWindowTitle(tr("📸 Notre album") + " — " + comp.char.get("name", "Viki"))
        self.resize(760, 620)
        v = QVBoxLayout(self)
        self.titre = QLabel()
        v.addWidget(self.titre)
        self.cat = "tout"
        rang = QHBoxLayout()
        self.b_cats = {}
        for k, lab in CATS:
            b = QPushButton(tr(lab))
            b.setCheckable(True)
            b.setChecked(k == "tout")
            b.clicked.connect(lambda _=False, kk=k: self._choisir_cat(kk))
            rang.addWidget(b)
            self.b_cats[k] = b
        rang.addStretch(1)
        v.addLayout(rang)
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        v.addWidget(self.zone, 1)
        h = QHBoxLayout()
        b = QPushButton("📂 " + tr("Ouvrir le dossier"))
        b.clicked.connect(self._dossier)
        h.addWidget(b)
        h.addStretch(1)
        b = QPushButton(tr("Fermer"))
        b.clicked.connect(self.close)
        h.addWidget(b)
        v.addLayout(h)
        self.remplir()

    def _dossier(self):
        from PyQt6.QtCore import QUrl
        from PyQt6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(dossier_album(self.comp))))

    def _choisir_cat(self, k):
        self.cat = k
        for kk, b in self.b_cats.items():
            b.setChecked(kk == k)
        self.remplir()

    def remplir(self):
        d = dossier_album(self.comp)
        tout = list(reversed(_index(d)))
        for k, b in getattr(self, "b_cats", {}).items():      # combien dans chaque catégorie
            n = len(tout) if k == "tout" else sum(1 for x in tout if categorie(x) == k)
            b.setText(tr(dict(CATS)[k]) + (f" ({n})" if n else ""))
            b.setVisible(k == "tout" or n > 0)
        lst = tout if getattr(self, "cat", "tout") == "tout" else [x for x in tout if categorie(x) == self.cat]
        self.titre.setText("<b>" + tr("Nos moments") + f"</b> · {len(lst)}" if lst else
                           tr("L'album est encore vide : gagne une partie, pêche un beau poisson ou récolte ton jardin, "
                              "et je garde le souvenir !"))
        self.titre.setWordWrap(True)
        box = QWidget()
        box.setObjectName("souv")
        g = QGridLayout(box)
        g.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        for i, x in enumerate(lst):
            w = QWidget()
            w.setObjectName("fait")
            vv = QVBoxLayout(w)
            vv.setContentsMargins(8, 8, 8, 8)
            img = QLabel()
            img.setFixedSize(210, 140)
            img.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pm = QPixmap(str(d / x["image"])) if x.get("image") else QPixmap()
            if not pm.isNull():
                img.setPixmap(pm.scaled(210, 140, Qt.AspectRatioMode.KeepAspectRatio,
                                        Qt.TransformationMode.SmoothTransformation))
            else:
                img.setText(x.get("emo", "📸"))
                f = img.font()
                f.setPointSize(42)
                img.setFont(f)
            vv.addWidget(img)
            t = QLabel(f"{x.get('emo', '')} {x.get('titre', '')}")
            t.setWordWrap(True)
            t.setMaximumWidth(210)
            vv.addWidget(t)
            dt = QLabel(x.get("date", ""))
            dt.setStyleSheet("color:#8a7280; font-size:11px;")
            hh = QHBoxLayout()
            hh.addWidget(dt, 1)
            b = QPushButton("🗑")
            b.setFixedWidth(32)
            b.clicked.connect(lambda _=False, x=x: self._effacer(x))
            hh.addWidget(b)
            vv.addLayout(hh)
            g.addWidget(w, i // 3, i % 3)
        self.zone.setWidget(box)

    def _effacer(self, x):
        d = dossier_album(self.comp)
        lst = [y for y in _index(d) if not (y.get("t") == x.get("t") and y.get("titre") == x.get("titre"))]
        try:
            if x.get("image"):
                (d / x["image"]).unlink()
        except Exception:
            pass
        (d / "album.json").write_text(json.dumps(lst, ensure_ascii=False, indent=1), encoding="utf-8")
        self.remplir()


def album_de_la_semaine(comp, jours=7):
    """Les souvenirs des derniers jours (pour le bilan de la semaine)."""
    lim = (datetime.date.today() - datetime.timedelta(days=jours)).isoformat()
    return [x for x in _index(dossier_album(comp)) if x.get("date", "") >= lim]
