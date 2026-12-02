"""🧹 Le bureau et les jeux du PC :
- ranger le Bureau : elle propose un classement (Images, Documents, Vidéos…), tu coches et tu valides ;
  rien ne bouge sans toi, et « Annuler le rangement » remet tout en place ;
- le mode jeu : un jeu Steam se lance, elle se fait discrète ; à la fin, elle te demande si tu as gagné."""
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget)

try:
    from i18n import tr
except Exception:
    def tr(t):
        return t

SORTES = [("🖼️", "Images", {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".heic", ".tif", ".tiff"}),
          ("📄", "Documents", {".pdf", ".doc", ".docx", ".odt", ".txt", ".rtf", ".md", ".xls", ".xlsx", ".ods", ".csv",
                              ".ppt", ".pptx", ".odp", ".epub"}),
          ("🎬", "Vidéos", {".mp4", ".mkv", ".avi", ".mov", ".webm", ".m4v"}),
          ("🎵", "Musique", {".mp3", ".flac", ".ogg", ".wav", ".m4a", ".opus"}),
          ("📦", "Archives", {".zip", ".rar", ".7z", ".tar", ".gz", ".xz", ".zst"}),
          ("⚙️", "Programmes", {".appimage", ".exe", ".msi", ".deb", ".rpm", ".flatpakref", ".sh", ".run"}),
          ("💻", "Code", {".py", ".js", ".ts", ".html", ".css", ".json", ".c", ".cpp", ".rs", ".java", ".lua"})]
NE_PAS_TOUCHER = {".desktop", ".lnk", ".url"}            # les raccourcis restent sur le bureau


def dossier_bureau():
    """Le vrai dossier du Bureau (xdg-user-dirs sous Linux, « Desktop » sinon)."""
    home = Path.home()
    if sys.platform.startswith("linux"):
        try:
            for l in (home / ".config" / "user-dirs.dirs").read_text(encoding="utf-8").splitlines():
                m = re.match(r'XDG_DESKTOP_DIR="(.+)"', l.strip())
                if m:
                    p = Path(m.group(1).replace("$HOME", str(home)))
                    if p.is_dir():
                        return p
        except Exception:
            pass
    for nom in ("Bureau", "Desktop", "Escritorio", "Рабочий стол"):
        if (home / nom).is_dir():
            return home / nom
    return home / "Desktop"


def proposer(bureau=None):
    """[(fichier, sorte, émoji)] : ce qu'on pourrait ranger (les dossiers et raccourcis restent)."""
    b = bureau or dossier_bureau()
    out = []
    try:
        for f in sorted(b.iterdir(), key=lambda x: x.name.lower()):
            if f.name.startswith(".") or not f.is_file() or f.suffix.lower() in NE_PAS_TOUCHER:
                continue
            ext = f.suffix.lower()
            emo, sorte = next(((e, n) for e, n, exts in SORTES if ext in exts), ("🗂️", "Divers"))
            out.append((f, sorte, emo))
    except Exception:
        pass
    return out


def ranger(choix, bureau=None):
    """Déplace les fichiers cochés dans « Bureau/Rangé/<Sorte> ». Renvoie le journal (pour annuler)."""
    b = bureau or dossier_bureau()
    racine = b / tr("Rangé")
    journal = []
    for f, sorte, _e in choix:
        dest_dir = racine / tr(sorte)
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f.name
        k = 2
        while dest.exists():                                  # jamais d'écrasement
            dest = dest_dir / f"{f.stem} ({k}){f.suffix}"
            k += 1
        try:
            shutil.move(str(f), str(dest))
            journal.append((str(f), str(dest)))
        except Exception:
            pass
    return journal


def annuler(journal):
    n = 0
    for avant, apres in reversed(journal):
        try:
            if Path(apres).exists() and not Path(avant).exists():
                shutil.move(apres, avant)
                n += 1
        except Exception:
            pass
    return n


class RangementBureau(QWidget):
    def __init__(self, comp):
        super().__init__(None, Qt.WindowType.Window)
        self.comp = comp
        self.setWindowTitle(tr("🧹 Ranger le bureau") + " — " + comp.char.get("name", "Viki"))
        self.setStyleSheet("QWidget { background: #f7fbf8; color: #1f2a24; } QPushButton { background: white; border: "
                           "1px solid #cfe3d6; border-radius: 9px; padding: 7px 12px; } QPushButton:hover { background: "
                           "#eaf6ee; } QLabel#sorte { font-weight: 700; font-size: 14px; padding-top: 6px; }")
        self.resize(560, 600)
        self.bureau = dossier_bureau()
        v = QVBoxLayout(self)
        self.titre = QLabel()
        self.titre.setWordWrap(True)
        v.addWidget(self.titre)
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        v.addWidget(self.zone, 1)
        h = QHBoxLayout()
        b = QPushButton(tr("Tout cocher"))
        b.clicked.connect(lambda: [c.setChecked(True) for c in self.cases])
        h.addWidget(b)
        b = QPushButton(tr("Rien"))
        b.clicked.connect(lambda: [c.setChecked(False) for c in self.cases])
        h.addWidget(b)
        h.addStretch(1)
        self.b_annuler = QPushButton("↶ " + tr("Annuler le rangement"))
        self.b_annuler.clicked.connect(self._annuler)
        self.b_annuler.setVisible(bool(comp.cfg.get("rangement_journal")))
        h.addWidget(self.b_annuler)
        self.b_ok = QPushButton("✅ " + tr("Ranger ce qui est coché"))
        self.b_ok.clicked.connect(self._ranger)
        h.addWidget(self.b_ok)
        v.addLayout(h)
        self.remplir()

    def remplir(self):
        self.items = proposer(self.bureau)
        self.cases = []
        box = QWidget()
        lay = QVBoxLayout(box)
        if not self.items:
            lay.addWidget(QLabel(tr("Ton bureau est déjà bien rangé ! ✨")))
        groupes = {}
        for it in self.items:
            groupes.setdefault((it[2], it[1]), []).append(it)
        for (emo, sorte), lst in groupes.items():
            t = QLabel(f"{emo}  {tr(sorte)}  →  {tr('Rangé')}/{tr(sorte)}  ({len(lst)})")
            t.setObjectName("sorte")
            lay.addWidget(t)
            for it in lst:
                c = QCheckBox(it[0].name)
                c.setChecked(True)
                c.item = it
                lay.addWidget(c)
                self.cases.append(c)
        lay.addStretch(1)
        self.zone.setWidget(box)
        self.titre.setText(tr("Voici ce que je te propose de ranger dans le dossier « Rangé » de ton bureau. "
                              "Les dossiers et les raccourcis ne bougent pas. Décoche ce que tu veux garder là.")
                           + f"\n📁 {self.bureau}")
        self.b_ok.setEnabled(bool(self.items))

    def _ranger(self):
        choix = [c.item for c in self.cases if c.isChecked()]
        if not choix:
            return
        j = ranger(choix, self.bureau)
        self.comp.cfg["rangement_journal"] = j
        try:
            self.comp.sauver_cfg()
        except Exception:
            pass
        self.comp.say(f"C'est rangé : {len(j)} fichier{'s' if len(j) > 1 else ''} dans « Rangé ». "
                      "Tu peux tout remettre comme avant avec « Annuler le rangement ».")
        self.b_annuler.setVisible(True)
        self.remplir()

    def _annuler(self):
        n = annuler(self.comp.cfg.get("rangement_journal") or [])
        self.comp.cfg["rangement_journal"] = []
        try:
            self.comp.sauver_cfg()
        except Exception:
            pass
        self.comp.say(f"C'est remis comme avant ({n} fichier{'s' if n > 1 else ''}).")
        self.b_annuler.setVisible(False)
        self.remplir()


# ------------------------------------------------------------------ 🎮 le mode jeu (Steam)
def _nom_steam(appid):
    """Le nom du jeu, lu dans le manifeste de Steam (appmanifest_<id>.acf)."""
    home = Path.home()
    bibli = [home / ".steam" / "steam" / "steamapps", home / ".local" / "share" / "Steam" / "steamapps",
             home / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam" / "steamapps"]
    for b in list(bibli):
        try:
            txt = (b / "libraryfolders.vdf").read_text(encoding="utf-8", errors="replace")
            bibli += [Path(p) / "steamapps" for p in re.findall(r'"path"\s+"([^"]+)"', txt)]
        except Exception:
            pass
    for b in bibli:
        f = b / f"appmanifest_{appid}.acf"
        try:
            m = re.search(r'"name"\s+"([^"]+)"', f.read_text(encoding="utf-8", errors="replace"))
            if m:
                return m.group(1)
        except Exception:
            pass
    return ""


OUTILS_STEAM = {"228980", "1070560", "1391110", "1628350", "1493710", "2180100", "961940", "1887720", "2348590",
                "1826330", "1161040", "1054830", "1245040", "1420170", "1580130", "2805730"}   # (Proton, runtimes…)


def jeu_steam():
    """(appid, nom) du jeu Steam en cours, sinon None. Linux : on lit /proc (SteamLaunch AppId=…)."""
    if not sys.platform.startswith("linux"):
        return None
    try:
        for pid in os.listdir("/proc"):
            if not pid.isdigit():
                continue
            try:
                cmd = (Path("/proc") / pid / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="ignore")
            except Exception:
                continue
            m = re.search(r"SteamLaunch AppId=(\d+)", cmd) or re.search(r"\bAppId=(\d+)\b", cmd) \
                or re.search(r"steam_app_(\d+)", cmd)
            if m and "steamwebhelper" not in cmd and m.group(1) not in OUTILS_STEAM:
                return m.group(1), _nom_steam(m.group(1)) or tr("ton jeu")
    except Exception:
        pass
    return None
