"""Renforts de Viki : mots de passe (sans jamais les garder), santé du PC, surveillance des nouveautés,
routines, prix et veille. Tout reste sur le PC ; internet seulement quand on le demande."""
import hashlib
import html
import json
import math
import os
import re
import secrets
import shutil
import string
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

IS_WIN = sys.platform.startswith("win")
HOME = Path.home()

# ------------------------------------------------------------------ 🔑 mots de passe
MOTS = """abeille acier aigle algue amande ananas ancre anneau arbre argent astre atlas avion azur balcon
bambou banane barque bateau baume bison blason bleuet bocal bois bonbon boussole branche brise brume bulle
cactus cadre caillou calme canard canoe cape carafe carte castor cerise chalet chameau champ chat chene
cheval citron clairon cobalt colline comete corail cosmos coton crabe crayon cristal cygne dauphin delta
diamant dune eclair ecorce epice erable etoile falaise faucon fenetre figue flamme flocon foret fougere
fusee galet gazelle geyser girafe glacier gland gomme granit grelot griffon guitare hamac harpe herisson
hibou horizon igloo indigo iris jade jardin jasmin jungle kiwi koala lagune lampe lanterne lavande lemur
licorne lilas lion loutre lune lynx magnolia mangue marbre marmotte melodie menthe meteore miel mimosa
miroir mouette muguet nacre narval navire neige nuage oasis ocean olive ombre onyx opale orage orange
orchidee ours paille palmier panda papillon parasol pastel pavot perle phare piano pigeon pinceau pirate
plume poivre pollen pomme poney prairie prisme pruneau puma quartz radeau raisin renard rivage riviere
roseau rubis sable safran saphir saule sentier sequoia silex sirop soleil source sphinx tambour tigre
tilleul tonnerre topaze tortue toucan tulipe tunnel vague vallee velours verger violon volcan zebre zephyr""".split()

COMMUNS = set("""123456 1234567 12345678 123456789 1234567890 password password1 motdepasse azerty azertyuiop
qwerty qwertyuiop 000000 111111 123123 abc123 iloveyou jetaime soleil doudou loulou chouchou marseille
football admin welcome bonjour coucou princesse dragon monkey letmein sunshine master shadow""".split())

CLAVIER = ("azertyuiop", "qsdfghjklm", "wxcvbn", "qwertyuiop", "asdfghjkl", "zxcvbnm", "0123456789",
           "abcdefghijklmnopqrstuvwxyz")


def generer(n=20, symboles=True):
    """Mot de passe aléatoire (module secrets) avec au moins une minuscule, une majuscule, un chiffre
    (et un symbole). Sans les caractères qu'on confond (l, I, O, 0)."""
    n = max(8, min(int(n), 128))
    minus = "abcdefghijkmnopqrstuvwxyz"
    majus = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    chif = "23456789"
    sym = "!#$%&*+-=?@_~"
    groupes = [minus, majus, chif] + ([sym] if symboles else [])
    tout = "".join(groupes)
    while True:
        pw = "".join(secrets.choice(tout) for _ in range(n))
        if all(any(c in g for c in pw) for g in groupes):
            return pw


def phrase_de_passe(n=5):
    """Des mots au hasard (facile à retenir, difficile à deviner), plus un chiffre."""
    mots = [secrets.choice(MOTS) for _ in range(max(4, min(int(n), 10)))]
    k = secrets.randbelow(len(mots))
    mots[k] = mots[k].capitalize()
    return "-".join(mots) + "-" + str(secrets.randbelow(90) + 10)


def force(pw):
    """-> (niveau 0..4, mot, [conseils]). Calcul sur le PC, rien n'est gardé."""
    if not pw:
        return 0, "", []
    conseils = []
    low = pw.lower()
    taille = 0
    for g in (string.ascii_lowercase, string.ascii_uppercase, string.digits):
        if any(c in g for c in pw):
            taille += len(g)
    if any(not c.isalnum() for c in pw):
        taille += 33
    if any(ord(c) > 127 for c in pw):
        taille += 40
    bits = len(pw) * math.log2(max(taille, 2))
    if "-" in pw and all(w.isalpha() for w in pw.split("-")[:-1]) and len(pw.split("-")) >= 4:
        bits = max(bits, (len(pw.split("-")) - 1) * math.log2(len(MOTS)))      # phrase de passe : par mots
    if low in COMMUNS or re.sub(r"\d+$", "", low) in COMMUNS:
        return 0, "Très faible", ["C'est un des mots de passe les plus utilisés au monde : il est deviné en une seconde."]
    if len(set(pw)) <= 2:
        bits = min(bits, 10)
        conseils.append("Toujours le même caractère : très facile à deviner.")
    for suite in CLAVIER:
        for i in range(len(suite) - 3):
            if suite[i:i + 4] in low:
                bits -= 12
                conseils.append("Évite les suites du clavier ou de l'alphabet (azer, 1234…).")
                break
        else:
            continue
        break
    if re.search(r"(19|20)\d\d", pw):
        bits -= 8
        conseils.append("Une année (souvent une date de naissance) se devine facilement.")
    if len(pw) < 12:
        conseils.append("Vise au moins 12 caractères : la longueur compte plus que tout.")
    if not re.search(r"[^A-Za-z0-9]", pw) and len(pw) < 16:
        conseils.append("Ajoute un symbole, ou allonge-le.")
    niveau = 0 if bits < 28 else 1 if bits < 40 else 2 if bits < 60 else 3 if bits < 80 else 4
    if not conseils and niveau >= 3:
        conseils.append("Utilise-le pour un seul site, et range-le dans un gestionnaire de mots de passe.")
    return niveau, ("Très faible", "Faible", "Moyen", "Solide", "Très solide")[niveau], conseils


def fuites(pw, timeout=12):
    """Combien de fois ce mot de passe apparaît dans des fuites connues (Have I Been Pwned).
    Seuls les 5 premiers caractères de son empreinte SHA-1 partent sur internet : jamais le mot de passe."""
    h = hashlib.sha1(pw.encode("utf-8")).hexdigest().upper()
    req = urllib.request.Request("https://api.pwnedpasswords.com/range/" + h[:5],
                                 headers={"User-Agent": "Viki-compagnon", "Add-Padding": "true"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        for line in r.read().decode("utf-8", "replace").splitlines():
            suf, _, n = line.partition(":")
            if suf.strip() == h[5:]:
                return int(n.strip() or 0)
    return 0


def coffres():
    """Gestionnaires de mots de passe installés -> [(nom, commande)]."""
    out = []
    if IS_WIN:
        for nom, rel in (("KeePassXC", r"KeePassXC\KeePassXC.exe"), ("Bitwarden", r"Programs\Bitwarden\Bitwarden.exe"),
                         ("Bitwarden", r"Bitwarden\Bitwarden.exe")):
            for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("LOCALAPPDATA", "")):
                p = Path(base) / rel
                if base and p.exists() and nom not in [o[0] for o in out]:
                    out.append((nom, [str(p)]))
        return out
    for nom, exe, flat in (("KeePassXC", "keepassxc", "org.keepassxc.KeePassXC"),
                           ("Bitwarden", "bitwarden", "com.bitwarden.desktop")):
        if shutil.which(exe):
            out.append((nom, [exe]))
        elif shutil.which("flatpak") and _flatpak_a(flat):
            out.append((nom, ["flatpak", "run", flat]))
    return out


def _flatpak_a(app):
    for base in (HOME / ".local/share/flatpak/app", Path("/var/lib/flatpak/app")):
        if (base / app).exists():
            return True
    return False


DOUBLE_AUTH = [
    ("Ta boîte mail", "C'est elle qui permet de réinitialiser tous tes autres comptes : la plus importante."),
    ("Banque et paiements (PayPal…)", "Souvent déjà imposée, vérifie qu'elle est bien active."),
    ("Google / Microsoft / Apple", "Compte → Sécurité → Validation en deux étapes."),
    ("Réseaux sociaux et Discord", "Paramètres → Confidentialité et sécurité → Authentification à deux facteurs."),
    ("Steam, Epic, consoles", "Steam Guard dans l'appli mobile Steam."),
    ("GitHub / GitLab", "Settings → Password and authentication."),
]


# ------------------------------------------------------------------ 🛰️ ce qui démarre tout seul
def demarrage_auto():
    """Noms des programmes lancés à l'ouverture de la session (pour repérer les nouveaux)."""
    items = set()
    if IS_WIN:
        try:
            import winreg
            for racine in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    with winreg.OpenKey(racine, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
                        i = 0
                        while True:
                            try:
                                items.add(winreg.EnumValue(k, i)[0])
                            except OSError:
                                break
                            i += 1
                except OSError:
                    pass
        except Exception:
            pass
        dossier = Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs\Startup"
        if dossier.is_dir():
            items |= {f.stem for f in dossier.iterdir()}
        return sorted(items)
    a = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / "autostart"
    if a.is_dir():
        items |= {f.stem for f in a.glob("*.desktop")}
    try:
        r = subprocess.run(["systemctl", "--user", "list-unit-files", "--state=enabled", "--no-legend"],
                           capture_output=True, text=True, timeout=6)
        for l in r.stdout.splitlines():
            n = (l.split() or [""])[0]
            if n.endswith((".service", ".timer")):
                items.add(n)
    except Exception:
        pass
    return sorted(items)


def nouveautes(avant, maintenant):
    """Éléments apparus depuis la dernière fois (None la toute première fois : rien à signaler)."""
    if avant is None:
        return []
    return [x for x in maintenant if x not in set(avant)]


# ------------------------------------------------------------------ 💸 prix d'une page produit
_DEVISES = {"€": "EUR", "eur": "EUR", "$": "USD", "usd": "USD", "£": "GBP", "gbp": "GBP", "chf": "CHF"}


def _nombre(s):
    s = str(s).strip().replace("\u202f", "").replace("\xa0", "").replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d{1,2})?", s):
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d{1,2})?", s):
        s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
    try:
        v = float(s)
        return v if 0 < v < 10_000_000 else None
    except ValueError:
        return None


def prix_page(page):
    """-> (prix, devise, titre) depuis le HTML : données produit (JSON-LD, balises meta), sinon le premier prix
    affiché. (None, "", titre) si rien de sûr."""
    titre = ""
    m = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', page, re.I) or \
        re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
    if m:
        titre = html.unescape(re.sub(r"\s+", " ", m.group(1))).strip()[:120]
    for bloc in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page, re.I | re.S):
        try:
            data = json.loads(bloc.strip())
        except Exception:
            continue
        pile = [data]
        while pile:
            d = pile.pop()
            if isinstance(d, list):
                pile.extend(d)
            elif isinstance(d, dict):
                offres = d.get("offers")
                for o in (offres if isinstance(offres, list) else [offres] if offres else []):
                    if isinstance(o, dict):
                        v = _nombre(o.get("price") or o.get("lowPrice") or "")
                        if v:
                            return v, str(o.get("priceCurrency") or "EUR").upper(), titre or str(d.get("name", ""))[:120]
                pile.extend(v for v in d.values() if isinstance(v, (dict, list)))
    for attr in (r'property=["\'](?:product|og):price:amount["\']', r'itemprop=["\']price["\']'):
        m = re.search(r'<meta[^>]+' + attr + r'[^>]+content=["\']([\d.,\s]+)', page, re.I) or \
            re.search(r'<meta[^>]+content=["\']([\d.,\s]+)["\'][^>]+' + attr, page, re.I)
        if m and _nombre(m.group(1)):
            dv = re.search(r'<meta[^>]+(?:price:currency|itemprop=["\']priceCurrency)[^>]+content=["\']([A-Za-z]{3})', page, re.I)
            return _nombre(m.group(1)), (dv.group(1).upper() if dv else "EUR"), titre
    texte = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", page, flags=re.I | re.S))
    m = re.search(r"(\d[\d\s.,]{0,12}\d|\d)\s?(€|EUR)(?!\w)", texte) or re.search(r"(€|\$|£)\s?(\d[\d\s.,]{0,12}\d|\d)", texte)
    if m:
        a, b = m.groups()
        v, dv = (_nombre(a), b) if a[0].isdigit() else (_nombre(b), a)
        if v:
            return v, _DEVISES.get(dv.lower(), "EUR"), titre
    return None, "", titre


def montant(v, devise="EUR"):
    s = f"{v:,.2f}".replace(",", " ").replace(".", ",")
    return {"EUR": f"{s} €", "USD": f"{s} $", "GBP": f"{s} £"}.get(devise, f"{s} {devise}")


# ------------------------------------------------------------------ 🧰 routines « prépare mon PC pour… »
ROUTINES = {
    "coder": ("💻", "Coder", ["concentration", "editeur", "terminal", "lofi"]),
    "travailler": ("📚", "Travailler", ["concentration", "pomodoro", "aujourdhui"]),
    "jouer": ("🎮", "Jouer", ["performance", "steam", "discrete"]),
    "detendre": ("🛋️", "Me détendre", ["fin_concentration", "lofi", "economie"]),
}
ETAPES = {
    "concentration": "Mode concentration (1 h 30) : je me fais discrète",
    "editeur": "Ouvrir ton éditeur de code dans ton dernier projet",
    "terminal": "Ouvrir un terminal dans ton dernier projet",
    "lofi": "Mettre de la musique lofi",
    "pomodoro": "Lancer un pomodoro (25 min de travail, puis une pause)",
    "aujourdhui": "Te montrer ta journée (rappels, agenda, météo)",
    "performance": "Passer le PC en mode performance",
    "steam": "Ouvrir Steam",
    "discrete": "Je me tais pendant 2 heures",
    "fin_concentration": "Finir le mode concentration",
    "economie": "Passer le PC en mode économie d'énergie",
}
MOTS_ROUTINE = {
    "coder": r"cod(?:er|age)|programmer|dev|developper|code",
    "travailler": r"travailler|bosser|reviser|etudier|le travail|les devoirs|work|study",
    "jouer": r"jouer|jeux?|gaming|game|play",
    "detendre": r"(?:me |se )?detendre|chill|relax\w*|me reposer|repos",
}


def routine_de(ta):
    """« prépare mon PC pour coder » -> "coder" (ta : texte en minuscules sans accents)."""
    if not re.search(r"\b(prepare|preparer|prepares|mets|met|configure|get my pc ready|set up my pc|ready)\b", ta):
        return None
    if not re.search(r"\b(pc|ordi|ordinateur|bureau|computer|session)\b", ta):
        return None
    for k, motif in MOTS_ROUTINE.items():
        if re.search(r"\b(?:pour|to|for)\s+(?:" + motif + r")\b", ta):
            return k
    return None


def dernier_dossier():
    """Le dernier dossier où tu as travaillé dans le terminal (noté par le petit crochet du shell)."""
    for p in (HOME / ".local/share/viki/dossier",):
        try:
            d = Path(p.read_text(encoding="utf-8").strip())
            if d.is_dir():
                return d
        except Exception:
            pass
    proj = HOME / "Projets"
    return proj if proj.is_dir() else HOME


def editeur():
    for e in ("code", "codium", "zed", "kate", "gnome-text-editor", "gedit", "mousepad"):
        if shutil.which(e):
            return e
    if IS_WIN:
        p = Path(os.environ.get("LOCALAPPDATA", "")) / r"Programs\Microsoft VS Code\Code.exe"
        if p.exists():
            return str(p)
        return "notepad"
    return ""


# ------------------------------------------------------------------ fenêtres
def _tr(t):
    try:
        import i18n
        return i18n.tr(t)
    except Exception:
        return t


def make_password_window(comp):
    """🔑 Générer, tester, vérifier les fuites, ouvrir son coffre. Le mot de passe n'est jamais gardé ni écrit
    dans un journal : il vit seulement dans ce champ, et le presse-papiers est vidé après 30 s."""
    from PyQt6.QtCore import Qt, QTimer, pyqtSignal
    from PyQt6.QtGui import QFont
    from PyQt6.QtWidgets import (QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                                 QSlider, QVBoxLayout, QWidget)
    tr = _tr

    class Fen(QWidget):
        fuite_ok = pyqtSignal(object)

        def __init__(self):
            super().__init__(None, Qt.WindowType.Window)
            self.setWindowTitle("🔑 " + tr("Mots de passe") + " — " + comp.char.get("name", "Viki"))
            self.resize(560, 600)
            self.fuite_ok.connect(self._fuite_fin)
            lay = QVBoxLayout(self)
            lay.setSpacing(10)

            def titre(t):
                l = QLabel("<b>" + tr(t) + "</b>")
                l.setStyleSheet("font-size: 13pt;")
                lay.addWidget(l)

            def ligne():
                f = QFrame()
                f.setFrameShape(QFrame.Shape.HLine)
                f.setStyleSheet("color: rgba(127,127,127,.35);")
                lay.addWidget(f)

            titre("✨ Créer un mot de passe solide")
            self.gen = QLineEdit()
            self.gen.setReadOnly(True)
            f = QFont("monospace")
            f.setPointSize(13)
            self.gen.setFont(f)
            lay.addWidget(self.gen)
            r = QHBoxLayout()
            self.taille = QSlider(Qt.Orientation.Horizontal)
            self.taille.setRange(12, 40)
            self.taille.setValue(20)
            self.lab_taille = QLabel()
            self.phrase = QCheckBox(tr("Avec des mots (plus facile à retenir)"))
            r.addWidget(QLabel(tr("Longueur")))
            r.addWidget(self.taille, 1)
            r.addWidget(self.lab_taille)
            lay.addLayout(r)
            lay.addWidget(self.phrase)
            r = QHBoxLayout()
            b = QPushButton("🎲 " + tr("Un autre"))
            b.clicked.connect(self.nouveau)
            r.addWidget(b)
            b = QPushButton("📋 " + tr("Copier (effacé dans 30 s)"))
            b.setDefault(True)
            b.clicked.connect(self.copier)
            r.addWidget(b)
            lay.addLayout(r)
            self.taille.valueChanged.connect(self.nouveau)
            self.phrase.toggled.connect(self.nouveau)
            ligne()

            titre("🛡️ Tester un mot de passe")
            info = QLabel(tr("Il reste ici, dans cette fenêtre : je ne le garde pas et je ne l'écris nulle part."))
            info.setWordWrap(True)
            lay.addWidget(info)
            r = QHBoxLayout()
            self.test = QLineEdit()
            self.test.setEchoMode(QLineEdit.EchoMode.Password)
            self.test.setPlaceholderText(tr("Tape ou colle un mot de passe…"))
            self.test.textChanged.connect(self.evaluer)
            r.addWidget(self.test, 1)
            self.oeil = QPushButton("👁")
            self.oeil.setCheckable(True)
            self.oeil.setToolTip(tr("Afficher"))
            self.oeil.toggled.connect(lambda on: self.test.setEchoMode(
                QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password))
            r.addWidget(self.oeil)
            lay.addLayout(r)
            self.jauge = QLabel("")
            self.jauge.setWordWrap(True)
            lay.addWidget(self.jauge)
            self.btn_fuite = QPushButton("🌐 " + tr("A-t-il fuité ? (internet)"))
            self.btn_fuite.setToolTip(tr("Seul le début de son empreinte part sur internet, jamais le mot de passe."))
            self.btn_fuite.clicked.connect(self.fuite)
            lay.addWidget(self.btn_fuite)
            self.res_fuite = QLabel("")
            self.res_fuite.setWordWrap(True)
            lay.addWidget(self.res_fuite)
            ligne()

            titre("🔐 Ranger mes mots de passe")
            cf = coffres()
            r = QHBoxLayout()
            if cf:
                for nom, cmd in cf:
                    b = QPushButton("🔓 " + tr("Ouvrir") + " " + nom)
                    b.clicked.connect(lambda _=False, c=cmd: self._lancer(c))
                    r.addWidget(b)
            else:
                l = QLabel(tr("Aucun coffre installé. KeePassXC (sur ton PC) ou Bitwarden (synchronisé) gardent "
                              "tous tes mots de passe derrière un seul."))
                l.setWordWrap(True)
                lay.addWidget(l)
                b = QPushButton("📦 " + tr("Installer un coffre…"))
                b.clicked.connect(lambda: (comp.open_privacy() if hasattr(comp, "open_privacy") else None))
                r.addWidget(b)
            b = QPushButton("🔁 " + tr("Double authentification : où l'activer ?"))
            b.clicked.connect(self.double_auth)
            r.addWidget(b)
            lay.addLayout(r)
            lay.addStretch(1)
            self._clip = QTimer(self, singleShot=True, interval=30_000, timeout=self._vider)
            self.nouveau()

        def _lancer(self, cmd):
            try:
                kw = {"creationflags": 0x08000000} if IS_WIN else {"start_new_session": True}
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
            except Exception as e:
                comp.say(f"Je n'arrive pas à l'ouvrir : {str(e)[:80]}")

        def nouveau(self):
            n = self.taille.value()
            if self.phrase.isChecked():
                mots = max(4, min(10, round(n / 5)))
                self.lab_taille.setText(f"{mots} " + tr("mots"))
                self.gen.setText(phrase_de_passe(mots))
            else:
                self.lab_taille.setText(str(n))
                self.gen.setText(generer(n))

        def copier(self):
            QApplication.clipboard().setText(self.gen.text())
            self._copie = self.gen.text()
            self._clip.start()
            comp.say("Copié ! Je vide le presse-papiers dans 30 secondes.")

        def _vider(self):
            cb = QApplication.clipboard()
            if cb.text() == getattr(self, "_copie", None):
                cb.clear()
            self._copie = None

        def evaluer(self, pw):
            self.res_fuite.setText("")
            if not pw:
                return self.jauge.setText("")
            niv, mot, conseils = force(pw)
            coul = ("#e0475b", "#e8833a", "#d9b32c", "#5cb85c", "#2f9e6e")[niv]
            barres = "▰" * (niv + 1) + "▱" * (4 - niv)
            self.jauge.setText(f"<span style='color:{coul}; font-size:14pt'>{barres}</span> <b>{tr(mot)}</b>"
                               + "".join("<br>• " + tr(c) for c in conseils))

        def fuite(self):
            pw = self.test.text()
            if not pw:
                return self.res_fuite.setText(tr("Tape d'abord un mot de passe au-dessus."))
            if not comp.cfg.get("web", True):
                return self.res_fuite.setText(tr("Internet est coupé dans mes réglages (Vie privée)."))
            self.btn_fuite.setEnabled(False)
            self.res_fuite.setText(tr("Je vérifie…"))
            import threading

            def work():
                try:
                    self.fuite_ok.emit(fuites(pw))
                except Exception as e:
                    self.fuite_ok.emit(e)
            threading.Thread(target=work, daemon=True).start()

        def _fuite_fin(self, n):
            self.btn_fuite.setEnabled(True)
            if isinstance(n, Exception):
                return self.res_fuite.setText(tr("Je n'arrive pas à vérifier (internet ?)."))
            if n:
                self.res_fuite.setText("<span style='color:#e0475b'><b>⚠️ " +
                                       tr("Trouvé {} fois dans des fuites.").format(f"{n:,}".replace(",", " ")) +
                                       "</b></span> " + tr("Change-le partout où tu l'utilises."))
            else:
                self.res_fuite.setText("✅ " + tr("Trouvé dans aucune fuite connue."))

        def double_auth(self):
            comp._show_text("🔁 " + tr("Double authentification"),
                            "\n\n".join(f"• {tr(a)}\n   {tr(b)}" for a, b in DOUBLE_AUTH),
                            tr("Avec une appli comme Aegis (Android) ou Ente Auth (iPhone) : un code qui change toutes "
                               "les 30 s, en plus du mot de passe."))

        def closeEvent(self, e):
            self.test.clear()
            self._vider()
            super().closeEvent(e)

    return Fen()


def make_routine_dialog(comp, cle, lancer):
    """Le plan d'une routine, étape par étape, avec des cases : rien ne se fait avant « Vas-y »."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout
    tr = _tr
    ico, nom, etapes = ROUTINES[cle]
    d = QDialog(None)
    d.setWindowTitle(f"{ico} {tr(nom)}")
    lay = QVBoxLayout(d)
    t = QLabel("<b>" + tr("Voilà ce que je vais faire :") + "</b>")
    lay.addWidget(t)
    cases = []
    for e in etapes:
        c = QCheckBox(tr(ETAPES[e]))
        c.setChecked(True)
        lay.addWidget(c)
        cases.append((e, c))
    l = QLabel(tr("Décoche ce que tu ne veux pas."))
    l.setStyleSheet("opacity: .7;")
    lay.addWidget(l)
    r = QHBoxLayout()
    r.addStretch(1)
    b = QPushButton(tr("Annuler"))
    b.clicked.connect(d.reject)
    r.addWidget(b)
    b = QPushButton("▶ " + tr("Vas-y"))
    b.setDefault(True)
    b.clicked.connect(lambda: (d.accept(), lancer([e for e, c in cases if c.isChecked()])))
    r.addWidget(b)
    lay.addLayout(r)
    d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    return d
