"""🩺 Le docteur du PC : pourquoi ton PC plante (surtout en jeu), en images claires.

  - en direct : jauges processeur, mémoire, carte graphique, température, et la courbe des 2 dernières minutes ;
  - ce qui consomme : les programmes les plus gourmands (on peut en fermer un) ;
  - ce que j'ai trouvé : les erreurs des derniers jours (journal du système / observateur d'événements Windows),
    traduites en mots simples, chacune avec sa réparation quand il y en a une (terminal visible, après ton clic) ;
  - la boîte noire : pendant un jeu, elle note toutes les 5 s l'état du PC ; après un plantage, elle montre
    ce qui s'est passé juste avant (surchauffe ? mémoire pleine ?).
Tout reste sur ton PC."""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal, QObject
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QScrollArea, QVBoxLayout,
                             QWidget)

try:
    from i18n import tr
except Exception:                                   # pragma: no cover
    def tr(t):
        return t

IS_WIN = sys.platform.startswith("win")
_NOWIN = 0x08000000 if IS_WIN else 0
BOITE = None                                        # fixé par compagnon.py : …/boite_noire.jsonl

try:
    import gestionpc
except Exception:                                   # pragma: no cover
    gestionpc = None
try:
    import windows_outils as W
except Exception:
    W = None


def _run(cmd, timeout=15):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=_NOWIN)
        return (r.stdout or "") + (r.stderr or "")
    except Exception:
        return ""


# ================================================================== les mesures
def mesure():
    """Un instant : cpu, ram, swap, gpu, vram, tcpu, tgpu (en %, °C)."""
    d = {"t": time.time()}
    try:
        if IS_WIN and W:
            d["cpu"] = W.cpu_pourcent(0.3)
            m = W.memoire()
        else:
            d["cpu"] = gestionpc.cpu_percent(0.3)[0]
            m = gestionpc.mem()
        d["ram"] = m["pct"]
        d["swap"] = round(100 * m["swap"] / m["swap_total"], 1) if m.get("swap_total") else None
        d["swap_total"] = m.get("swap_total", 0)
        d["ram_total"] = m.get("total", 0)
    except Exception:
        pass
    try:
        g = gestionpc.gpu() if gestionpc else None
        if g:
            d["gpu"] = g.get("pct")
            if g.get("vram_total"):
                d["vram"] = round(100 * g["vram"] / g["vram_total"], 1)
            if g.get("temp") is not None:
                d["tgpu"] = g["temp"]
    except Exception:
        pass
    try:
        if not IS_WIN and gestionpc:
            t = gestionpc.temps()
            d["tcpu"] = t.get("cpu")
            d["tgpu"] = t.get("gpu", d.get("tgpu"))
    except Exception:
        pass
    return d


def consommateurs(n=6):
    """[{nom, cpu (% du PC), ram (octets), pids, a_moi}] les plus gourmands."""
    try:
        if IS_WIN and W:
            groupes = {}
            ncpu = os.cpu_count() or 1
            for nom, pid, cpu, ram in W.processus(0.8):
                g = groupes.setdefault(nom, {"nom": nom, "cpu": 0.0, "ram": 0, "pids": [], "a_moi": True})
                g["cpu"] += cpu / ncpu
                g["ram"] += ram
                g["pids"].append(pid)
            lst = list(groupes.values())
        else:
            a, b = gestionpc.top_processes(0.8, 40)
            lst = {g["nom"]: g for g in a + b}.values()
        lst = [g for g in lst if g["nom"] not in ("Idle", "System Idle Process")]
        return sorted(lst, key=lambda g: -(g["cpu"] * 3 + g["ram"] / 2 ** 28))[:n]
    except Exception:
        return []


# ================================================================== les erreurs
# (motif, id) -> fiche
FICHES = {
    "brutal": ("💥", "Ton PC s'est éteint d'un coup",
               "La dernière fois, il ne s'est pas arrêté normalement : plantage complet, écran figé, ou coupure de "
               "courant. Si ça arrive en jeu, c'est le plus souvent la carte graphique (pilote ou surchauffe) ou "
               "l'alimentation."),
    "gpu": ("🎮", "La carte graphique a planté",
            "Son pilote a dû redémarrer (ou n'a pas pu). C'est la cause la plus fréquente des plantages en jeu : "
            "pilote pas à jour, réglages graphiques trop lourds, surchauffe ou overclocking."),
    "ram": ("🧠", "La mémoire était pleine",
            "Le PC a manqué de mémoire vive et a dû fermer un programme de force (ou s'est figé). Un jeu comme WoW "
            "plus un navigateur ouvert peuvent suffire. Une « mémoire de secours » (zram) règle souvent ça."),
    "chaud": ("🔥", "Ça a trop chauffé",
              "Le processeur ou la carte graphique ont atteint une température critique et ont ralenti (ou coupé) pour "
              "se protéger. Poussière dans les ventilateurs, PC mal aéré, ou pâte thermique sèche."),
    "materiel": ("⚠️", "Erreur matérielle signalée",
                 "Le processeur ou la mémoire ont signalé une erreur. Ça peut venir d'un overclocking, d'un profil "
                 "mémoire (XMP/EXPO) trop poussé, ou d'une barrette défectueuse."),
    "noyau": ("🐧", "Le cœur du système a eu un bug",
              "Le noyau (le cœur de Linux) a rencontré une erreur grave. Une mise à jour, ou essayer le noyau "
              "« LTS » (plus stable), règle souvent ça."),
    "disque": ("💽", "Le disque a eu des erreurs",
               "Des lectures ou écritures sur le disque ont échoué. À surveiller : sauvegarde tes fichiers importants."),
    "ecranbleu": ("🟦", "Écran bleu (Windows)",
                  "Windows s'est arrêté sur une erreur grave. Souvent un pilote (carte graphique) ou la mémoire."),
    "appli": ("🧩", "Des programmes ont planté",
              "Ces programmes se sont fermés tout seuls ces derniers jours."),
}
MOTIFS_LINUX = [
    ("gpu", r"amdgpu.*(ring .* timeout|GPU reset|gpu reset|page fault|GPU fault|failed to|hang)|NVRM: Xid|"
            r"nouveau .*(fault|timeout)|i915.*(GPU HANG|hang)|\bxe\b.*(reset|hang)|drm.*(timed out|GPU hang)"),
    ("ram", r"Out of memory: Kill|oom-kill|invoked oom-killer|earlyoom|systemd-oomd.*[Kk]illed"),
    ("chaud", r"temperature above threshold|clock throttled|critical temperature|thermal.*(shutdown|critical)|"
              r"Package temperature"),
    ("materiel", r"Machine check|mce: \[Hardware Error\]|\bEDAC\b.*error|Hardware Error"),
    ("noyau", r"\bBUG:|\bOops\b|general protection fault|Kernel panic|kernel BUG|watchdog: BUG: soft lockup|"
              r"rcu_sched self-detected stall|hung_task"),
    ("disque", r"I/O error|EXT4-fs error|BTRFS (error|critical)|XFS .*error|nvme.*(timeout|reset)|ata\d.*(failed|error)"),
]
WINDOWS_IDS = [
    ("brutal", r"Kernel-Power\|41\b|EventLog\|6008\b"),
    ("ecranbleu", r"BugCheck\|1001\b|WER-SystemErrorReporting\|1001\b"),
    ("gpu", r"Display\|4101\b|nvlddmkm|amdkmdag|amdwddmg|igfx"),
    ("materiel", r"WHEA-Logger"),
    ("ram", r"Resource-Exhaustion-Detector\|2004\b"),
    ("disque", r"\|(disk|Ntfs|stornvme|storahci)\|(7|11|51|55|153|129)\b"),
]


def _journal(args, timeout=20):
    if not shutil.which("journalctl"):
        return ""
    return _run(["journalctl", "--no-pager", "-q", "-o", "short-iso"] + args, timeout)


def demarrages_brutaux(n=6):
    """Les démarrages précédents qui ne se sont pas bien terminés -> [date de fin]."""
    out = _journal(["--list-boots"])
    ids = [l.split()[0] for l in out.splitlines() if re.match(r"\s*-\d+\s", l)]
    res = []
    for b in ids[-n:]:
        fin = _journal(["-b", b, "-n", "40"])
        if not fin.strip():
            continue
        if not re.search(r"systemd-shutdown|Reached target (System Power Off|System Reboot|Shutdown|Power-Off)|"
                         r"Shutting down|reboot: (Restarting|Power down)|systemd-logind.*(Power key|power-off|reboot)|"
                         r"Stopped target|Unmounted|Journal stopped", fin):
            m = re.findall(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d)", fin, re.M)
            res.append(m[-1] if m else "?")
    return res


def erreurs(jours=4):
    """-> (liste de problèmes, note) ; problème = {id, emoji, titre, texte, nb, derniere, lignes}."""
    trouves = {}
    note = ""

    def ajoute(pid, date, ligne):
        f = trouves.setdefault(pid, {"id": pid, "nb": 0, "derniere": "", "lignes": []})
        f["nb"] += 1
        if date and date > f["derniere"]:
            f["derniere"] = date
        if len(f["lignes"]) < 12:
            f["lignes"].append(ligne[:300])

    if IS_WIN and W:
        v = W.ps_json(f"Get-WinEvent -FilterHashtable @{{LogName='System'; Level=1,2,3; "
                      f"StartTime=(Get-Date).AddDays(-{jours})}} -ErrorAction SilentlyContinue | "
                      "Select-Object -First 400 ProviderName,Id,TimeCreated,@{n='m';e={($_.Message -split \"`n\")[0]}}",
                      60) or []
        for e in v if isinstance(v, list) else [v]:
            cle = f"{e.get('ProviderName', '')}|{e.get('Id', '')}"
            date = str(e.get("TimeCreated") or "")[:16]
            for pid, rx in WINDOWS_IDS:
                if re.search(rx, cle + "|" + (e.get("m") or ""), re.I):
                    ajoute(pid, date, f"{date}  {cle}  {e.get('m') or ''}")
                    break
        apps = W.ps_json(f"Get-WinEvent -FilterHashtable @{{LogName='Application'; Id=1000; "
                         f"StartTime=(Get-Date).AddDays(-{jours})}} -ErrorAction SilentlyContinue | "
                         "Select-Object -First 50 TimeCreated,@{n='m';e={$_.Properties[0].Value}}", 40) or []
        for e in apps if isinstance(apps, list) else [apps]:
            if e.get("m"):
                ajoute("appli", str(e.get("TimeCreated") or "")[:16], str(e["m"]))
    else:
        txt = _journal(["-p", "3", "--since", f"-{jours}d"], 30) + "\n" + _journal(["-k", "-p", "4", "--since",
                                                                                     f"-{jours}d"], 30)
        if not txt.strip() or "insufficient permissions" in txt or "No journal files" in txt:
            note = ("Je n'ai pas accès au journal du système : ajoute-toi au groupe « systemd-journal » "
                    "(sudo usermod -aG systemd-journal $USER), puis redémarre ta session.")
        vus = set()
        for l in txt.splitlines():
            if l in vus:
                continue
            vus.add(l)
            m = re.match(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d)", l)
            for pid, rx in MOTIFS_LINUX:
                if re.search(rx, l):
                    ajoute(pid, m.group(1) if m else "", l)
                    break
        for d in demarrages_brutaux():
            ajoute("brutal", d, f"{d}  arrêt anormal (pas de séquence d'extinction dans le journal)")
        if shutil.which("coredumpctl"):
            cd = _run(["coredumpctl", "list", "--no-pager", "--no-legend", "--since", f"-{jours}d"], 15)
            for l in cd.splitlines():
                p = l.split()
                if len(p) >= 10:
                    ajoute("appli", f"{p[1]}T{p[2][:5]}", f"{p[1]} {p[2][:5]}  {p[-1]}")
    res = []
    ordre = ["brutal", "ecranbleu", "gpu", "ram", "chaud", "materiel", "noyau", "disque", "appli"]
    for pid in ordre:
        if pid in trouves:
            f = trouves[pid]
            em, titre, texte = FICHES[pid]
            if pid == "appli":
                noms = sorted({re.split(r"\s{2,}", x)[-1].split("/")[-1][:40] for x in f["lignes"]})
                texte += " " + ", ".join(noms[:8])
            f.update(emoji=em, titre=titre, texte=texte)
            res.append(f)
    return res, note


# ================================================================== les réparations
def reparations(pid, m=None):
    """-> [(libellé, commandes, admin)] pour ce problème (lancées dans un terminal visible)."""
    m = m or {}
    d = gestionpc.distro() if gestionpc and not IS_WIN else ""
    maj = None
    if gestionpc and not IS_WIN:
        try:
            import paquets
            maj = paquets.cmd_mise_a_jour()
        except Exception:
            maj = {"arch": "sudo pacman -Syu", "debian": "sudo apt update && sudo apt upgrade",
                   "fedora": "sudo dnf upgrade --refresh"}.get(d)
    out = []
    if IS_WIN:
        if pid in ("gpu", "brutal", "ecranbleu"):
            out.append(("Mettre à jour Windows et les pilotes",
                        ["Start-Process ms-settings:windowsupdate", "Write-Host 'Installe aussi les mises à jour facultatives (pilotes).'"],
                        False))
        if pid == "ram":
            out.append(("Laisser Windows gérer la mémoire virtuelle",
                        ["Get-CimInstance Win32_ComputerSystem | Set-CimInstance -Property @{AutomaticManagedPagefile=$true}",
                         "Write-Host 'Redémarre le PC pour appliquer.'"], True))
        if pid in ("disque",):
            out.append(("Vérifier le disque C:", ["chkdsk C: /scan"], True))
        if pid in ("materiel", "brutal", "ecranbleu"):
            out.append(("Tester la mémoire (au prochain démarrage)", ["mdsched.exe"], True))
        return out
    if pid in ("gpu", "noyau", "brutal") and maj:
        out.append(("Mettre à jour le système et les pilotes", [maj], False))
    if pid in ("ram", "brutal") and not (m.get("swap_total") or 0):
        inst = {"arch": "sudo pacman -S --needed zram-generator", "debian": "sudo apt install -y systemd-zram-generator",
                "fedora": "true"}.get(d)
        if inst:
            out.append(("Ajouter une mémoire de secours (zram)",
                        [inst, "printf '[zram0]\\nzram-size = ram / 2\\ncompression-algorithm = zstd\\n' | "
                               "sudo tee /etc/systemd/zram-generator.conf",
                         "sudo systemctl daemon-reload", "sudo systemctl start systemd-zram-setup@zram0.service",
                         "swapon --show"], False))
    if pid == "chaud":
        out.append(("Profil d'énergie équilibré (moins de chaleur)",
                    ["powerprofilesctl set balanced 2>/dev/null || echo 'powerprofilesctl absent'",
                     "powerprofilesctl get 2>/dev/null"], False))
    if pid in ("materiel", "brutal"):
        try:
            import memoire_ram
            cm, _ = memoire_ram.cmds_memtest()
            if cm:
                out.append(("Tester la mémoire (memtest86+ au redémarrage)", cm, False))
        except Exception:
            pass
    if pid == "noyau" and d == "arch":
        out.append(("Installer le noyau LTS (plus stable)", ["sudo pacman -S --needed linux-lts linux-lts-headers",
                                                             "echo 'Choisis « linux-lts » au prochain démarrage.'"], False))
    return out


CONSEILS_GENERAUX = [
    "Fais les mises à jour du système et des pilotes : beaucoup de plantages sont déjà corrigés.",
    "Vérifie que le PC respire : ventilateurs dépoussiérés, rien qui bouche les grilles.",
    "Garde une mémoire de secours (swap ou zram) : sans elle, une mémoire pleine fige tout.",
    "Si ça plante au hasard, même au bureau : teste la mémoire (memtest) et vérifie l'alimentation.",
    "Note quand ça arrive (quel programme, quelle heure) : la boîte noire le fait pour toi.",
]
CONSEILS_JEU = [
    "Dans WoW : Options → Système → Avancé → « API graphique » : essaie DirectX 11 au lieu de DirectX 12.",
    "Limite les images par seconde (par exemple 60) : la carte graphique chauffe beaucoup moins.",
    "Baisse « Ombres » et « Ombres en lancer de rayons », et règle l'échelle de rendu à 100 %.",
    "Sous Linux (Lutris / Steam) : garde DXVK et le pilote graphique à jour ; essaie une autre version de Proton/Wine.",
    "Ferme le navigateur pendant le jeu si la mémoire est presque pleine.",
    "Pas d'overclocking ni de profil mémoire XMP/EXPO trop poussé pendant les tests.",
]


# ================================================================== la boîte noire
def boite_noter(m):
    if not BOITE:
        return
    try:
        with open(BOITE, "a", encoding="utf-8") as f:
            f.write(json.dumps({k: m.get(k) for k in ("t", "cpu", "ram", "swap", "gpu", "vram", "tcpu", "tgpu", "jeu",
                                                         "appli")},
                               ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
    except Exception:
        pass


def boite_fin():
    if BOITE:
        try:
            with open(BOITE, "a", encoding="utf-8") as f:
                f.write(json.dumps({"t": time.time(), "fin": True}) + "\n")
        except Exception:
            pass


def boite_lire():
    try:
        lignes = Path(BOITE).read_text(encoding="utf-8").splitlines()[-3000:]
        return [json.loads(l) for l in lignes if l.strip()]
    except Exception:
        return []


def boite_menage():
    """On garde les 24 dernières heures."""
    v = boite_lire()
    lim = time.time() - 86400
    try:
        Path(BOITE).write_text("".join(json.dumps(x) + "\n" for x in v if x.get("t", 0) > lim), encoding="utf-8")
    except Exception:
        pass


def demarrage_systeme():
    try:
        for l in open("/proc/stat"):
            if l.startswith("btime"):
                return float(l.split()[1])
    except Exception:
        pass
    return time.time() - time.monotonic()


def plantage_enregistre():
    """Si la boîte noire s'est arrêtée net avant ce démarrage : les mesures des 5 dernières minutes, sinon None."""
    v = boite_lire()
    if not v or v[-1].get("fin"):
        return None
    dernier = v[-1].get("t", 0)
    if dernier >= demarrage_systeme():
        return None
    return [x for x in v if x.get("t", 0) > dernier - 300 and not x.get("fin")]


def verdict_boite(v):
    if not v:
        return ""
    fin = v[-12:]
    mx = lambda k: max((x.get(k) or 0) for x in fin)
    raisons = []
    if mx("tgpu") >= 90:
        raisons.append(tr("la carte graphique était à {} °C (trop chaud)").format(f"{mx('tgpu'):.0f}"))
    if mx("tcpu") >= 92:
        raisons.append(tr("le processeur était à {} °C (trop chaud)").format(f"{mx('tcpu'):.0f}"))
    if mx("ram") >= 95:
        raisons.append(tr("la mémoire était pleine ({} %)").format(f"{mx('ram'):.0f}"))
    if mx("vram") >= 97:
        raisons.append(tr("la mémoire de la carte graphique était pleine"))
    jeu = next((x.get("jeu") or x.get("appli") for x in reversed(v) if x.get("jeu") or x.get("appli")), "")
    h = datetime.datetime.fromtimestamp(v[-1]["t"]).strftime("%H:%M")
    base = (tr("Le PC s'est arrêté net vers {}, pendant « {} ».").format(h, jeu) if jeu
            else tr("Le PC s'est arrêté net vers {}.").format(h)) + " "
    if raisons:
        return base + tr("Juste avant :") + " " + ", ".join(raisons) + "."
    return base + tr("Juste avant, rien n'était anormal (températures et mémoire correctes) : c'est plutôt le pilote "
                     "graphique ou l'alimentation.")


# ================================================================== la gestion automatique
# Elle agit toute seule, mais seulement avec ce qui est sans risque et réversible : jamais fermer un programme,
# jamais de mot de passe. Le reste, elle le propose.
PROTEGES = re.compile(r"(kwin|plasmashell|gnome-shell|xorg|xwayland|mutter|pipewire|wireplumber|pulseaudio|systemd|"
                      r"dbus|steam|wine|proton|wow|battle|lutris|heroic|gamescope|viki|compagnon|python|obs|discord)", re.I)


class Gestion:
    def __init__(self):
        self.journal = []                 # [(heure, texte)]
        self.profil_avant = None
        self.chaud = 0
        self.froid_depuis = None
        self.calmes = {}                  # nom -> nombre de mesures à 100 % d'un cœur
        self.renices = set()
        self.ram_t = -1e9

    def note(self, txt):
        self.journal.append((datetime.datetime.now().strftime("%H:%M"), txt))
        del self.journal[:-40]
        return txt

    def chaleur(self, m):
        """🔥 Trop chaud plusieurs fois de suite -> profil d'énergie équilibré ; rétabli quand ça refroidit."""
        t = max(m.get("tcpu") or 0, m.get("tgpu") or 0)
        if not t or not gestionpc or IS_WIN:
            return None
        if t >= 88:
            self.chaud += 1
            self.froid_depuis = None
        else:
            self.chaud = 0
        if self.chaud >= 3 and self.profil_avant is None:
            avant = gestionpc.power_profile()
            if avant and avant != "power-saver" and avant != "balanced":
                if gestionpc.power_profile("balanced") == "balanced":
                    self.profil_avant = avant
                    return self.note(tr("Ça chauffait ({} °C) : je suis passée en mode d'énergie équilibré.").format(
                        f"{t:.0f}"))
        if self.profil_avant and t < 75:
            self.froid_depuis = self.froid_depuis or time.monotonic()
            if time.monotonic() - self.froid_depuis > 300:
                gestionpc.power_profile(self.profil_avant)
                self.profil_avant, self.froid_depuis = None, None
                return self.note(tr("C'est redescendu : j'ai remis ton mode d'énergie d'avant."))
        return None

    def gourmands(self, procs, premier_plan=""):
        """🐢 Un programme bloqué à 100 % d'un cœur depuis un moment -> on baisse sa priorité (sans le fermer)."""
        if IS_WIN:
            return None
        vus = set()
        for g in procs or []:
            nom = g["nom"]
            if g.get("coeur", 0) >= 95 and g.get("a_moi") and not PROTEGES.search(nom) \
                    and nom.lower() not in premier_plan.lower():
                vus.add(nom)
                self.calmes[nom] = self.calmes.get(nom, 0) + 1
                if self.calmes[nom] >= 3 and nom not in self.renices:
                    ok = 0
                    for pid in g.get("pids", []):
                        try:
                            os.setpriority(os.PRIO_PROCESS, pid, 10)
                            ok += 1
                        except Exception:
                            pass
                    if ok:
                        self.renices.add(nom)
                        return self.note(tr("« {} » tournait à fond depuis plusieurs minutes : je lui ai donné moins de "
                                            "priorité (il marche toujours, mais laisse la place à tes jeux).").format(nom))
        for n in list(self.calmes):
            if n not in vus:
                self.calmes.pop(n, None)
        return None

    def memoire(self, m, liberer):
        """🧠 Mémoire presque pleine -> elle libère ce qui est à elle (modèles d'IA chargés…)."""
        if (m.get("ram") or 0) < 92 or time.monotonic() - self.ram_t < 300:
            return None
        self.ram_t = time.monotonic()
        gagne = liberer()
        if gagne:
            return self.note(tr("La mémoire était presque pleine ({} %) : j'ai libéré {}.").format(
                f"{m['ram']:.0f}", gagne))
        return None


# ================================================================== l'interface
VERT, ORANGE, ROUGE = QColor("#3ecf8e"), QColor("#ffb347"), QColor("#ff5c7a")


def couleur(v, seuils=(70, 90)):
    if v is None:
        return QColor("#8899aa")
    return VERT if v < seuils[0] else (ORANGE if v < seuils[1] else ROUGE)


class Jauge(QWidget):
    def __init__(self, titre, unite="%", seuils=(70, 90), maxi=100):
        super().__init__()
        self.titre, self.unite, self.seuils, self.maxi = titre, unite, seuils, maxi
        self.v = None
        self.setMinimumSize(150, 150)

    def valeur(self, v):
        self.v = v
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = min(self.width(), self.height() - 24)
        r = QRectF((self.width() - s) / 2 + 10, 10, s - 20, s - 20)
        p.setPen(QPen(QColor(128, 128, 140, 70), 12, cap=Qt.PenCapStyle.RoundCap))
        p.drawArc(r, 225 * 16, -270 * 16)
        if self.v is not None:
            k = max(0.0, min(1.0, self.v / self.maxi))
            p.setPen(QPen(couleur(self.v, self.seuils), 12, cap=Qt.PenCapStyle.RoundCap))
            p.drawArc(r, 225 * 16, int(-270 * 16 * k))
        f = QFont(self.font())
        f.setPointSizeF(f.pointSizeF() * 1.9)
        f.setBold(True)
        p.setFont(f)
        p.setPen(self.palette().windowText().color())
        txt = "—" if self.v is None else f"{self.v:.0f}{self.unite}"
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, txt)
        f.setPointSizeF(self.font().pointSizeF() * 1.05)
        f.setBold(False)
        p.setFont(f)
        p.drawText(QRectF(0, self.height() - 26, self.width(), 24), Qt.AlignmentFlag.AlignCenter, tr(self.titre))


class Courbe(QWidget):
    """Plusieurs courbes (0–100) sur les dernières mesures."""
    SERIES = (("cpu", "Processeur", "#6ea8ff"), ("ram", "Mémoire", "#c17bff"), ("gpu", "Carte graphique", "#3ecf8e"),
              ("temp", "Température °C", "#ff5c7a"))

    def __init__(self):
        super().__init__()
        self.pts = []
        self.setMinimumHeight(170)

    def donnees(self, pts):
        self.pts = pts
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(36, 8, self.width() - 46, self.height() - 40)
        txt = self.palette().windowText().color()
        grille = QColor(txt)
        grille.setAlpha(40)
        p.setPen(QPen(grille, 1))
        for v in (0, 50, 100):
            y = r.bottom() - r.height() * v / 100
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            p.drawText(QRectF(0, y - 8, 32, 16), Qt.AlignmentFlag.AlignRight, str(v))
        n = len(self.pts)
        x0 = r.left()
        for i, (cle, nom, coul) in enumerate(self.SERIES):
            path = QPainterPath()
            debut = True
            for j, m in enumerate(self.pts):
                if cle == "temp":
                    v = max(m.get("tcpu") or 0, m.get("tgpu") or 0) or None
                else:
                    v = m.get(cle)
                if v is None:
                    debut = True
                    continue
                x = x0 + r.width() * (j / max(1, n - 1))
                y = r.bottom() - r.height() * min(100, v) / 100
                if debut:
                    path.moveTo(x, y)
                    debut = False
                else:
                    path.lineTo(x, y)
            p.setPen(QPen(QColor(coul), 2.2))
            p.drawPath(path)
            lx = r.left() + i * (r.width() / 4)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(coul))
            p.drawEllipse(QPointF(lx + 6, self.height() - 14), 5, 5)
            p.setPen(txt)
            p.drawText(QRectF(lx + 14, self.height() - 24, r.width() / 4 - 14, 20), Qt.AlignmentFlag.AlignVCenter,
                       tr(nom))


class _Pont(QObject):
    mesure = pyqtSignal(dict)
    procs = pyqtSignal(list)
    erreurs = pyqtSignal(list, str)


def _carte(titre):
    f = QFrame()
    f.setObjectName("carte")
    f.setStyleSheet("QFrame#carte { border: 1px solid rgba(160,160,180,70); border-radius: 12px; }")
    l = QVBoxLayout(f)
    l.setContentsMargins(14, 10, 14, 12)
    t = QLabel(f"<b style='font-size:13pt'>{tr(titre)}</b>")
    l.addWidget(t)
    return f, l


def _barre(v, maxi=100, w=140):
    v = 0 if v is None else v
    c = couleur(v)
    pct = max(0, min(100, 100 * v / maxi))
    return (f"<table cellspacing=0 cellpadding=0><tr><td width={int(w * pct / 100) or 1} "
            f"style='background:{c.name()}'>&nbsp;</td><td width={w - int(w * pct / 100)} "
            f"style='background:rgba(128,128,140,0.25)'>&nbsp;</td></tr></table>")


class DocteurFenetre(QWidget):
    def __init__(self, comp, crash=None):
        super().__init__(None, Qt.WindowType.Window)
        self.comp = comp
        self.setWindowTitle(tr("🩺 Docteur du PC"))
        self.resize(860, 820)
        self.pont = _Pont()
        self.pont.mesure.connect(self._mesure)
        self.pont.procs.connect(self._procs)
        self.pont.erreurs.connect(self._erreurs)
        self.hist = []
        self.derniere = {}
        racine = QVBoxLayout(self)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        racine.addWidget(sc)
        page = QWidget()
        sc.setWidget(page)
        L = QVBoxLayout(page)
        L.setSpacing(12)
        # verdict
        self.verdict = QLabel(tr("🩺 J'examine ton PC…"))
        self.verdict.setWordWrap(True)
        self.verdict.setStyleSheet("font-size: 14pt; padding: 10px; border-radius: 12px; "
                                   "background: rgba(110,168,255,0.15);")
        L.addWidget(self.verdict)
        # boîte noire après un plantage
        self.crash = crash
        if crash:
            c, cl = _carte("💥 Juste avant le dernier plantage")
            lab = QLabel(verdict_boite(crash))
            lab.setWordWrap(True)
            cl.addWidget(lab)
            cb = Courbe()
            cb.donnees(crash)
            cl.addWidget(cb)
            L.addWidget(c)
        # les ouvertures et plantages du jour
        try:
            import sessions
            if sessions.du_jour(comp.cfg):
                c, cl = _carte("📅 Aujourd'hui")
                lab = QLabel("\n".join(tr(l) for l in sessions.resume(comp.cfg).splitlines()))
                lab.setWordWrap(True)
                cl.addWidget(lab)
                L.addWidget(c)
        except Exception:
            pass
        # en direct
        c, cl = _carte("📊 En direct")
        rang = QHBoxLayout()
        self.j_cpu, self.j_ram = Jauge("Processeur"), Jauge("Mémoire", seuils=(80, 93))
        self.j_gpu, self.j_temp = Jauge("Carte graphique"), Jauge("Température", "°", seuils=(75, 88))
        for j in (self.j_cpu, self.j_ram, self.j_gpu, self.j_temp):
            rang.addWidget(j)
        cl.addLayout(rang)
        self.courbe = Courbe()
        cl.addWidget(self.courbe)
        self.info_live = QLabel("")
        self.info_live.setWordWrap(True)
        cl.addWidget(self.info_live)
        L.addWidget(c)
        # ce qui consomme
        c, cl = _carte("🍽️ Ce qui consomme le plus")
        self.zone_procs = QVBoxLayout()
        cl.addLayout(self.zone_procs)
        L.addWidget(c)
        # erreurs
        c, cl = _carte("🔎 Ce que j'ai trouvé (4 derniers jours)")
        self.zone_err = QVBoxLayout()
        cl.addLayout(self.zone_err)
        self.zone_err.addWidget(QLabel(tr("Je lis le journal du système…")))
        L.addWidget(c)
        # ce qu'elle a fait toute seule
        c, cl = _carte("🤖 Ce que j'ai géré toute seule")
        self.zone_auto = QLabel("")
        self.zone_auto.setWordWrap(True)
        cl.addWidget(self.zone_auto)
        self._maj_auto()
        L.addWidget(c)
        # les outils
        c, cl = _carte("🧰 Entretien")
        h = QHBoxLayout()
        for lib, att in (("🧹 Faire le ménage", "smart_clean"), ("💾 Sauvegarder", "open_backup"),
                         ("⬆️ Mises à jour", "open_updates"), ("💽 Santé des disques", "disks_health"),
                         ("🧩 Pilotes", "open_pilotes"), ("🧠 Ma RAM", "open_ram")):
            fn = getattr(comp, att, None)
            if fn and not (IS_WIN and att == "open_updates"):
                b = QPushButton(tr(lib))
                b.clicked.connect(lambda _=False, f=fn: f())
                h.addWidget(b)
        h.addStretch(1)
        cl.addLayout(h)
        L.addWidget(c)
        # conseils jeu
        c, cl = _carte("💡 Pour éviter les plantages")
        lab = QLabel("<b>" + tr("Partout :") + "</b><ul>" + "".join(f"<li>{tr(x)}</li>" for x in CONSEILS_GENERAUX) +
                     "</ul><b>" + tr("En jeu (WoW et les autres) :") + "</b><ul>" +
                     "".join(f"<li>{tr(x)}</li>" for x in CONSEILS_JEU) + "</ul>")
        lab.setWordWrap(True)
        cl.addWidget(lab)
        lab2 = QLabel(tr("📼 Boîte noire : je note l'état du PC en continu (toutes les 5 secondes en jeu, 15 sinon) et le "
                         "programme ouvert. Si le PC plante, quoi que tu fasses, je te montre au redémarrage ce qui s'est "
                         "passé juste avant."))
        lab2.setWordWrap(True)
        cl.addWidget(lab2)
        L.addWidget(c)
        L.addStretch(1)
        self.timer = QTimer(self, interval=2000, timeout=self._tick)
        self._occupe = False
        self._tick()
        self.timer.start()
        threading.Thread(target=lambda: self.pont.procs.emit(consommateurs()), daemon=True).start()
        threading.Thread(target=lambda: self.pont.erreurs.emit(*erreurs()), daemon=True).start()
        self.t_procs = QTimer(self, interval=8000,
                              timeout=lambda: threading.Thread(target=lambda: self.pont.procs.emit(consommateurs()),
                                                               daemon=True).start())
        self.t_procs.start()

    def _maj_auto(self):
        g = getattr(self.comp, "gestion", None)
        if not getattr(self.comp, "cfg", {}).get("gestion_auto", True):
            self.zone_auto.setText(tr("La gestion automatique est coupée (Réglages → Personnage)."))
        elif g and g.journal:
            self.zone_auto.setText("<br>".join(f"<b>{h}</b> — {t}" for h, t in reversed(g.journal[-8:])))
        else:
            self.zone_auto.setText(tr("Rien à signaler. Je surveille : si ça chauffe, si la mémoire se remplit ou si un "
                                      "programme bloque le processeur, j'agis toute seule (sans rien fermer) et je "
                                      "te le note ici."))

    def closeEvent(self, e):
        self.timer.stop()
        self.t_procs.stop()
        super().closeEvent(e)

    def _tick(self):
        if self._occupe or not self.isVisible() and self.hist:
            return
        self._occupe = True

        def go():
            try:
                self.pont.mesure.emit(mesure())
            finally:
                self._occupe = False
        threading.Thread(target=go, daemon=True).start()

    def _mesure(self, m):
        self.derniere = m
        if len(self.hist) % 5 == 0:
            self._maj_auto()
        self.hist = (self.hist + [m])[-60:]
        self.j_cpu.valeur(m.get("cpu"))
        self.j_ram.valeur(m.get("ram"))
        self.j_gpu.valeur(m.get("gpu"))
        t = max(m.get("tcpu") or 0, m.get("tgpu") or 0) or None
        self.j_temp.valeur(t)
        self.courbe.donnees(self.hist)
        bits = []
        if m.get("tcpu"):
            bits.append(tr("processeur") + f" {m['tcpu']:.0f} °C")
        if m.get("tgpu"):
            bits.append(tr("carte graphique") + f" {m['tgpu']:.0f} °C")
        if m.get("vram") is not None:
            bits.append(tr("mémoire vidéo") + f" {m['vram']:.0f} %")
        if m.get("swap_total") == 0 and not IS_WIN:
            bits.append(tr("⚠️ pas de mémoire de secours (swap)"))
        self.info_live.setText("  ·  ".join(bits))

    def _procs(self, lst):
        while self.zone_procs.count():
            w = self.zone_procs.takeAt(0).widget()
            if w:
                w.deleteLater()
        if not lst:
            self.zone_procs.addWidget(QLabel(tr("Je n'arrive pas à lire les programmes en cours.")))
            return
        for g in lst:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            nom = QLabel(f"<b>{g['nom'][:30]}</b>")
            nom.setMinimumWidth(190)
            h.addWidget(nom)
            h.addWidget(QLabel(_barre(g["cpu"])))
            h.addWidget(QLabel(f"{g['cpu']:.0f} % " + tr("processeur")))
            go = g["ram"] / 2 ** 30
            h.addWidget(QLabel(f"{go:.1f} Go " + tr("mémoire") if go >= 0.1 else f"{g['ram'] / 2 ** 20:.0f} Mo"))
            h.addStretch(1)
            if g.get("a_moi") and gestionpc and not IS_WIN:
                b = QPushButton(tr("Fermer"))
                b.clicked.connect(lambda _=False, gg=g: self._fermer(gg))
                h.addWidget(b)
            self.zone_procs.addWidget(row)

    def _fermer(self, g):
        if QMessageBox.question(self, tr("Fermer"), tr("Fermer « {} » ? Ce qui n'est pas enregistré sera perdu.").format(
                g["nom"])) == QMessageBox.StandardButton.Yes:
            gestionpc.close_group(g)

    def _erreurs(self, lst, note):
        while self.zone_err.count():
            w = self.zone_err.takeAt(0).widget()
            if w:
                w.deleteLater()
        m = self.derniere or {}
        if note:
            lab = QLabel("ℹ️ " + tr(note))
            lab.setWordWrap(True)
            self.zone_err.addWidget(lab)
        if not lst:
            self.zone_err.addWidget(QLabel("✅ " + tr("Aucune erreur grave ces derniers jours.")))
        for f in lst:
            fr = QFrame()
            fr.setObjectName("err")
            fr.setStyleSheet("QFrame#err { border-radius: 10px; background: rgba(255,92,122,0.10); }")
            v = QVBoxLayout(fr)
            t = QLabel(f"<span style='font-size:20pt'>{f['emoji']}</span> <b style='font-size:12pt'>"
                       f"{tr(f['titre'])}</b> &nbsp; <span style='color:#999'>× {f['nb']} · "
                       f"{tr('dernière fois')} {f['derniere'].replace('T', ' ')}</span>")
            v.addWidget(t)
            ex = QLabel(tr(f["texte"]) if f["id"] != "appli" else f["texte"])
            ex.setWordWrap(True)
            v.addWidget(ex)
            h = QHBoxLayout()
            for lib, cmds, admin in reparations(f["id"], m):
                b = QPushButton("🛠️ " + tr(lib))
                b.clicked.connect(lambda _=False, c=cmds, a=admin, l=lib: self._reparer(c, a, l))
                h.addWidget(b)
            if f["id"] == "disque" and hasattr(self.comp, "disks_health"):
                b = QPushButton("💽 " + tr("Diagnostic des disques"))
                b.clicked.connect(self.comp.disks_health)
                h.addWidget(b)
            det = QPushButton(tr("Détails"))
            det.clicked.connect(lambda _=False, ff=f: self.comp._show_text(ff["titre"], "\n".join(ff["lignes"])))
            h.addWidget(det)
            h.addStretch(1)
            v.addLayout(h)
            self.zone_err.addWidget(fr)
        prio = ["gpu", "ram", "chaud", "materiel", "noyau", "disque", "ecranbleu", "brutal"]
        graves = sorted([f for f in lst if f["id"] != "appli"], key=lambda f: prio.index(f["id"]))
        if graves:
            self.verdict.setText("🩺 " + tr("J'ai trouvé la cause probable :") + " " + tr(graves[0]["titre"])
                                 + ". " + tr("Regarde les réparations proposées plus bas."))
            self.verdict.setStyleSheet(self.verdict.styleSheet().replace("110,168,255", "255,92,122"))
        elif lst:
            self.verdict.setText("🩺 " + tr("Pas d'erreur grave du système, mais des programmes ont planté (voir plus bas)."))
        else:
            self.verdict.setText("🩺 " + tr("Tout a l'air normal. Laisse cette fenêtre ouverte pendant que tu joues : "
                                            "si quelque chose monte dans le rouge, tu le verras."))

    def _reparer(self, cmds, admin, lib):
        ok = False
        if IS_WIN and W:
            ok = W.terminal(cmds, lib, admin=admin)
        elif gestionpc:
            import shlex
            script = "\n".join(f"echo; echo {shlex.quote('> ' + c)}; {c}" for c in cmds)
            ok = gestionpc.terminal(f"echo {shlex.quote('── ' + lib + ' ──')}\n{script}\necho; "
                                    f"read -p {shlex.quote(tr('Entrée pour fermer…'))} _")
        if ok:
            self.comp.say("J'ai ouvert une fenêtre qui montre chaque étape. Elle peut te demander ton mot de passe.")
        else:
            self.comp.say("Je n'ai pas pu ouvrir de terminal.")


def commande(t):
    """Texte sans accents -> True si on parle de plantages / diagnostic."""
    return bool(re.search(r"\b(mon |le )?pc (n'?arrete pas de |a )?plant|\bca plante\b|\b(ca|il|jeu|wow|pc) (a )?"
                          r"(plante|freeze|fige|crash)|ecran (noir|bleu|fige)|docteur du pc|diagnostic (du pc|complet)|"
                          r"pourquoi (mon pc|ca|le pc|wow|le jeu) plante|ce qui consomme|ca (rame|lag) en jeu|"
                          r"wow (plante|crash|freeze)|erreurs? du (pc|systeme)", t))
