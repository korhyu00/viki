"""🧠 Les barrettes de RAM : lesquelles sont dans le PC, lesquelles signalent des erreurs, et comment trouver la
mauvaise (memtest86+ au redémarrage, test sans redémarrer, une barrette à la fois).
Rien ne se lance tout seul : les tests et les installations passent par un terminal visible après un clic."""
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

try:
    from i18n import tr
except Exception:
    def tr(t):
        return t
try:
    import paquets
except Exception:
    paquets = None

IS_WIN = sys.platform.startswith("win")


def _t(modele, *a):
    return tr(modele.format(*a))


def _run(cmd, timeout=20):
    try:
        cmd = paquets.hote(cmd) if paquets else cmd
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout
    except Exception:
        return -1, ""


# =========================================================== les barrettes
def barrettes():
    """[{emplacement, banque, taille (Go), marque, reference, vitesse, serie}] sans être administrateur."""
    out = []
    if IS_WIN:
        try:
            import windows_outils as W
            for b in W.ps_json("Get-CimInstance Win32_PhysicalMemory | Select-Object DeviceLocator,BankLabel,"
                               "Capacity,Manufacturer,PartNumber,ConfiguredClockSpeed,Speed,SerialNumber") or []:
                out.append({"emplacement": (b.get("DeviceLocator") or "").strip(), "banque": (b.get("BankLabel") or "").strip(),
                            "taille": round(int(b.get("Capacity") or 0) / 2 ** 30, 1),
                            "marque": (b.get("Manufacturer") or "").strip(), "reference": (b.get("PartNumber") or "").strip(),
                            "vitesse": b.get("ConfiguredClockSpeed") or b.get("Speed") or "",
                            "serie": (b.get("SerialNumber") or "").strip()})
        except Exception:
            pass
        return out
    # systemd lit la table DMI pour nous (MEMORY_DEVICE_n_…), lisible sans être root
    code, txt = _run(["udevadm", "info", "-q", "property", "-p", "/sys/devices/virtual/dmi/id"], 8)
    props = dict(l.split("=", 1) for l in txt.splitlines() if "=" in l) if code == 0 else {}
    for i in range(128):
        k = f"MEMORY_DEVICE_{i}_"
        if k + "LOCATOR" not in props:
            continue
        if props.get(k + "PRESENT", "1") == "0" or not int(props.get(k + "SIZE", "0") or 0):
            continue                                            # emplacement vide
        out.append({"emplacement": props.get(k + "LOCATOR", ""), "banque": props.get(k + "BANK_LOCATOR", ""),
                    "taille": round(int(props.get(k + "SIZE", "0") or 0) / 2 ** 30, 1),
                    "marque": props.get(k + "MANUFACTURER", ""), "reference": props.get(k + "PART_NUMBER", "").strip(),
                    "vitesse": props.get(k + "CONFIGURED_SPEED_MTS") or props.get(k + "SPEED_MTS", ""),
                    "serie": props.get(k + "SERIAL_NUMBER", "")})
    return out


def emplacements_vides():
    code, txt = _run(["udevadm", "info", "-q", "property", "-p", "/sys/devices/virtual/dmi/id"], 8)
    props = dict(l.split("=", 1) for l in txt.splitlines() if "=" in l) if code == 0 else {}
    return sum(1 for k, v in props.items() if re.match(r"MEMORY_DEVICE_\d+_PRESENT$", k) and v == "0")


# =========================================================== les erreurs
def edac():
    """La RAM ECC dit elle-même quelle barrette fait des erreurs. -> (gérée ?, [{nom, corrigees, graves}])"""
    base = Path("/sys/devices/system/edac/mc")
    if not base.exists():
        return False, []
    out = []
    for mc in sorted(base.glob("mc*")):
        dimms = sorted(list(mc.glob("dimm*")) + list(mc.glob("rank*")))
        for d in dimms:
            def lire(n, defaut="0"):
                try:
                    return (d / n).read_text().strip()
                except Exception:
                    return defaut
            if lire("size", "0") in ("0", ""):
                continue
            nom = lire("dimm_label", "") or lire("dimm_location", "") or d.name
            out.append({"nom": nom, "corrigees": int(lire("dimm_ce_count") or 0),
                        "graves": int(lire("dimm_ue_count") or 0)})
    return bool(list(base.glob("mc*"))), out


MOTIFS = [
    ("materiel", r"EDAC.*(?:\bCE\b|\bUE\b|error)|mce: \[Hardware Error\]|Hardware Error.*(?:[Mm]emory|DRAM)|"
                 r"Memory failure|Machine check.*memory"),
    ("pages", r"BUG: Bad page|Bad page state|Bad page map|corrupted page"),
    ("plantages", r"general protection fault|segfault at|traps: .* general protection|invalid opcode"),
]
MOTIFS_WIN = [("materiel", r"WHEA-Logger"), ("diag", r"MemoryDiagnostics-Results")]


def journal(jours=7):
    """-> {materiel: n, pages: n, plantages: n, test: texte du dernier test Windows}"""
    res = {"materiel": 0, "pages": 0, "plantages": 0, "test": ""}
    if IS_WIN:
        try:
            import windows_outils as W
            evs = W.ps_json(f"Get-WinEvent -FilterHashtable @{{LogName='System'; StartTime=(Get-Date).AddDays(-{jours})}} "
                            "-ErrorAction SilentlyContinue | Where-Object { $_.ProviderName -match "
                            "'WHEA-Logger|MemoryDiagnostics-Results' } | Select-Object -First 60 ProviderName,Message", 60)
            for e in evs or []:
                if "WHEA" in (e.get("ProviderName") or ""):
                    res["materiel"] += 1
                elif not res["test"]:
                    res["test"] = (e.get("Message") or "")[:300]
        except Exception:
            pass
        return res
    code, txt = _run(["journalctl", "-k", "-q", "--no-pager", "-o", "cat", "--since", f"-{jours}d"], 40)
    if code != 0 or not txt:
        code, txt = _run(["dmesg"], 10)
    for l in (txt or "").splitlines():
        for cle, m in MOTIFS:
            if re.search(m, l):
                res[cle] += 1
                break
    return res


def analyse():
    b = barrettes()
    geree, dimms = (False, []) if IS_WIN else edac()
    j = journal()
    suspects = [d for d in dimms if d["corrigees"] or d["graves"]]
    if suspects:
        pire = max(suspects, key=lambda d: d["graves"] * 1000 + d["corrigees"])
        verdict = ("rouge", _t("🧠 La barrette « {} » signale des erreurs ({} corrigées, {} graves). C'est elle qu'il "
                               "faut tester ou changer.", pire["nom"], pire["corrigees"], pire["graves"]))
    elif j["materiel"] or j["pages"]:
        verdict = ("orange", _t("⚠️ Le système a noté {} erreur(s) matérielle(s) de mémoire cette semaine. Ta RAM n'est "
                                "pas « ECC » : elle ne dit pas quelle barrette. Il faut la tester (en bas).",
                                j["materiel"] + j["pages"]))
    elif j["plantages"] >= 10:
        verdict = ("orange", _t("🤔 {} programmes ont planté au hasard cette semaine : ça peut venir de la RAM. "
                                "Un test au redémarrage le dira.", j["plantages"]))
    else:
        verdict = ("vert", tr("✅ Aucune erreur de mémoire notée cette semaine. Si tu as des doutes, un test au "
                              "redémarrage reste le seul moyen d'en être sûr."))
    return {"barrettes": b, "ecc": geree and bool(dimms), "dimms": dimms, "journal": j, "verdict": verdict,
            "vides": 0 if IS_WIN else emplacements_vides()}


# =========================================================== les tests
def efi():
    return os.path.isdir("/sys/firmware/efi")


def chargeur():
    if shutil.which("bootctl") and (Path("/boot/loader/entries").exists() or Path("/efi/loader/entries").exists()):
        return "systemd-boot"
    if Path("/boot/grub/grub.cfg").exists() or Path("/boot/grub2/grub.cfg").exists():
        return "grub"
    if Path("/boot/limine.conf").exists() or Path("/boot/limine/limine.conf").exists():
        return "limine"
    return ""


def cmds_memtest():
    """Installer memtest86+ pour le choisir au prochain démarrage. -> (commandes, note)"""
    if IS_WIN:
        return ["mdsched.exe"], tr("Windows propose de redémarrer pour tester la mémoire (le résultat s'affiche "
                                   "au retour, et je le retrouve dans le journal).")
    pm = paquets.gestionnaire() if paquets else ""
    boot = chargeur()
    paquet = "memtest86+-efi" if (pm == "pacman" and efi()) else "memtest86+"
    if pm in ("", "nix", "rpm-ostree", "transactional", "emerge"):
        return [], tr("Sur ton système, ajoute memtest86+ à ton menu de démarrage (ou démarre une clé USB memtest86+).")
    cmds = [paquets.cmd_installer([paquet], pm)]
    if boot == "grub" and pm == "pacman" and efi():         # Arch : GRUB ne voit pas memtest.efi tout seul
        cmds.append("ls /etc/grub.d | grep -qi memtest || { printf '%s\\n' '#!/bin/sh' 'exec tail -n +3 $0' "
                    "'menuentry \"Memtest86+\" {' "
                    "'  if search --set=root --file /memtest86+/memtest.efi; then chainloader /memtest86+/memtest.efi;' "
                    "'  else search --set=root --file /boot/memtest86+/memtest.efi; chainloader /boot/memtest86+/memtest.efi; fi' "
                    "'}' | sudo tee /etc/grub.d/39_memtest >/dev/null && sudo chmod +x /etc/grub.d/39_memtest; }")
    if boot == "grub":
        cmds.append("sudo grub-mkconfig -o /boot/grub/grub.cfg" if Path("/boot/grub/grub.cfg").exists()
                    else "sudo grub2-mkconfig -o /boot/grub2/grub.cfg")
    elif boot == "systemd-boot" and pm == "pacman":
        cmds.append("printf 'title   Memtest86+\\nefi     /memtest86+/memtest.efi\\n' | "
                    "sudo tee /boot/loader/entries/memtest86+.conf")
    elif boot == "limine":
        return cmds, tr("Avec Limine, ajoute toi-même une entrée memtest86+ dans limine.conf (ou utilise une clé USB).")
    return cmds, tr("Au prochain démarrage, choisis « Memtest86+ » dans le menu. Laisse-le faire au moins un passage "
                    "complet (souvent 30 min à 2 h). Des lignes rouges = une barrette défectueuse.")


def cmds_memtester():
    """Tester sans redémarrer (moins complet : une partie de la RAM seulement)."""
    if IS_WIN or not paquets:
        return []
    try:
        dispo = int(re.search(r"MemAvailable:\s+(\d+)", open("/proc/meminfo").read()).group(1)) // 1024
    except Exception:
        dispo = 2048
    taille = max(256, int(dispo * 0.6))
    pm = paquets.gestionnaire()
    inst = paquets.cmd_installer(["memtester"], pm) if pm not in ("", "nix") else ""
    return ([inst] if inst else []) + [f"sudo memtester {taille}M 1"]


GUIDE = ("Pour trouver la mauvaise barrette :\n"
         "1. D'abord, dans le BIOS, coupe le profil XMP / EXPO (la RAM poussée trop vite) : c'est la cause la plus "
         "fréquente des erreurs, avant même une barrette abîmée. Teste comme ça quelques jours.\n"
         "2. Si les erreurs continuent : éteins le PC, débranche-le, et ne garde qu'UNE barrette (dans l'emplacement "
         "conseillé par la notice de ta carte mère, souvent A2).\n"
         "3. Lance memtest86+ au démarrage. Note le résultat.\n"
         "4. Recommence avec chaque barrette, une à la fois, dans le même emplacement.\n"
         "5. Celle qui donne des erreurs est la mauvaise. Si elles en donnent toutes dans un emplacement mais pas "
         "dans un autre, c'est l'emplacement (ou le réglage) le souci.\n"
         "Astuce : colle un petit papier numéroté sur chaque barrette avant de commencer.")


def lancer(cmds, titre):
    if IS_WIN:
        try:
            import windows_outils as W
            return W.terminal(cmds, titre, admin=True)
        except Exception:
            return False
    try:
        import connexion
        return connexion.lancer(cmds, titre)
    except Exception:
        return False


# =========================================================== la fenêtre
class _Pont(QObject):
    fini = pyqtSignal(object)


def _carte(titre):
    f = QFrame()
    f.setObjectName("carte")
    f.setStyleSheet("QFrame#carte { border: 1px solid rgba(160,160,180,70); border-radius: 12px; }")
    l = QVBoxLayout(f)
    l.setContentsMargins(14, 10, 14, 12)
    t = QLabel(f"<b style='font-size:13pt'>{titre}</b>")
    t.setWordWrap(True)
    l.addWidget(t)
    return f, l


class RamFenetre(QWidget):
    def __init__(self, comp=None):
        super().__init__(None, Qt.WindowType.Window)
        self.comp = comp
        self.setWindowTitle(tr("🧠 Mes barrettes de RAM"))
        self.resize(720, 700)
        self.pont = _Pont()
        self.pont.fini.connect(self._remplir)
        racine = QVBoxLayout(self)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        racine.addWidget(sc)
        page = QWidget()
        sc.setWidget(page)
        self.L = QVBoxLayout(page)
        self.L.setSpacing(12)
        self.tete = QLabel(tr("🔎 Je regarde ta mémoire…"))
        self.tete.setWordWrap(True)
        self.tete.setStyleSheet("font-size: 13pt; padding: 10px; border-radius: 12px; background: rgba(110,168,255,0.15);")
        self.L.addWidget(self.tete)
        self.corps = QVBoxLayout()
        self.L.addLayout(self.corps)
        self.L.addStretch(1)
        self.rafraichir()

    def rafraichir(self):
        self.tete.setText(tr("🔎 Je regarde ta mémoire…"))
        threading.Thread(target=lambda: self.pont.fini.emit(analyse()), daemon=True).start()

    def _remplir(self, r):
        while self.corps.count():
            it = self.corps.takeAt(0)
            if it.widget():
                it.widget().hide()
                it.widget().deleteLater()
        self.r = r
        coul, txt = r["verdict"]
        fond = {"rouge": "rgba(255,90,90,0.18)", "orange": "rgba(255,170,60,0.18)"}.get(coul, "rgba(62,207,142,0.16)")
        self.tete.setText(txt)
        self.tete.setStyleSheet(f"font-size: 13pt; padding: 10px; border-radius: 12px; background: {fond};")
        # les barrettes
        c, cl = _carte(_t("🧩 Tes barrettes ({})", len(r["barrettes"])) if r["barrettes"] else tr("🧩 Tes barrettes"))
        if not r["barrettes"]:
            cl.addWidget(QLabel(tr("Je n'arrive pas à lire la liste des barrettes sur ce PC.")))
        par_nom = {d["nom"]: d for d in r["dimms"]}
        meme_nombre = len(r["dimms"]) == len(r["barrettes"])
        for i, b in enumerate(r["barrettes"]):
            d = r["dimms"][i] if meme_nombre else par_nom.get(b["emplacement"])
            err = ""
            if d and (d["corrigees"] or d["graves"]):
                err = " — <b style='color:#e5534b'>" + _t("⚠️ {} erreur(s)", d["corrigees"] + d["graves"]) + "</b>"
            elif d:
                err = " — ✅ " + tr("0 erreur")
            info = " · ".join(x for x in (f"{b['taille']:g} Go" if b["taille"] else "", b["marque"], b["reference"],
                                          f"{b['vitesse']} MT/s" if b["vitesse"] else "") if x)
            lab = QLabel(f"<b>{b['emplacement'] or '?'}</b>" + (f" ({b['banque']})" if b["banque"] else "") +
                         f" — {info}{err}")
            lab.setWordWrap(True)
            cl.addWidget(lab)
        if r["vides"]:
            cl.addWidget(QLabel(_t("Emplacements libres : {}", r["vides"])))
        note = QLabel(tr("Ta RAM est « ECC » : elle dit elle-même quelle barrette a des erreurs.") if r["ecc"] else
                      tr("Ta RAM n'est pas « ECC » (normal sur un PC de jeu) : elle ne peut pas dire elle-même quelle "
                         "barrette fait des erreurs. Le test au redémarrage, une barrette à la fois, le dira."))
        note.setWordWrap(True)
        note.setStyleSheet("font-size: 9pt;")
        cl.addWidget(note)
        self.corps.addWidget(c)
        # ce que dit le journal
        j = r["journal"]
        c, cl = _carte(tr("📋 Ce que le système a noté (7 jours)"))
        for cle, lib in (("materiel", "Erreurs matérielles de mémoire"), ("pages", "Pages de mémoire abîmées"),
                         ("plantages", "Programmes plantés au hasard")):
            cl.addWidget(QLabel(f"• {tr(lib)} : {j.get(cle, 0)}"))
        if j.get("test"):
            lab = QLabel(tr("Dernier test de mémoire Windows :") + " " + j["test"])
            lab.setWordWrap(True)
            cl.addWidget(lab)
        self.corps.addWidget(c)
        # les tests
        c, cl = _carte(tr("🧪 Tester ma RAM"))
        cmds, note = cmds_memtest()
        h = QHBoxLayout()
        b = QPushButton(tr("🔁 Test complet au redémarrage") if not IS_WIN else tr("🔁 Diagnostic mémoire Windows"))
        b.setEnabled(bool(cmds))
        b.setToolTip("\n".join(cmds))
        b.clicked.connect(lambda _=0, c=cmds: self._lancer(c, tr("Test de la mémoire"), note))
        h.addWidget(b)
        mt = cmds_memtester()
        if mt:
            b2 = QPushButton(tr("⚡ Test rapide sans redémarrer"))
            b2.setToolTip("\n".join(mt))
            b2.clicked.connect(lambda _=0, c=mt: self._lancer(c, tr("Test rapide de la mémoire"), tr(
                "Le test rapide vérifie une partie de la RAM pendant que le PC tourne. S'il trouve une erreur, la RAM a "
                "un souci ; s'il n'en trouve pas, fais quand même le test complet au redémarrage.")))
            h.addWidget(b2)
        b3 = QPushButton(tr("🔄 Revérifier"))
        b3.clicked.connect(self.rafraichir)
        h.addWidget(b3)
        h.addStretch(1)
        cl.addLayout(h)
        if note:
            lab = QLabel(note)
            lab.setWordWrap(True)
            lab.setStyleSheet("font-size: 9pt;")
            cl.addWidget(lab)
        self.corps.addWidget(c)
        # la méthode
        c, cl = _carte(tr("🔍 Trouver la mauvaise barrette"))
        lab = QLabel("\n".join(tr(l) for l in GUIDE.split("\n")))
        lab.setWordWrap(True)
        cl.addWidget(lab)
        self.corps.addWidget(c)

    def _lancer(self, cmds, titre, note):
        if lancer(cmds, titre) and self.comp:
            self.comp.say(note if note else "Je t'ouvre le terminal.")


def commande(t):
    """t sans accents, en minuscules."""
    return bool(re.search(r"barrettes?( de)? (de )?ram|\bram\b.*(erreur|defectueuse|abime|hs|morte|teste|test)|"
                          r"(teste|tester|verifie|verifier|check)r? (ma |la |mes )?(ram|memoire vive|barrettes?)|"
                          r"memtest|quelle barrette|erreurs? (de |dans la )?(ram|memoire)", t))
