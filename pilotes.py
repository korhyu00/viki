"""🧩 Gestionnaire de pilotes : Viki regarde ton matériel (carte graphique, wifi, processeur…), montre pour chaque
appareil les pilotes libres et non libres possibles, conseille le meilleur, et prépare les commandes.
Rien n'est installé ici : les commandes passent par un terminal visible, après un clic."""
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
                             QApplication)

try:
    from i18n import tr
except Exception:
    def tr(t, *a):
        return t
try:
    import paquets
except Exception:
    paquets = None

IS_WIN = sys.platform.startswith("win")


def _t(modele, *a):
    """Traduit une phrase à trous (la traduction retrouve le modèle et traduit aussi les morceaux)."""
    return tr(modele.format(*a))
FOURNISSEURS = {"10de": "NVIDIA", "1002": "AMD", "8086": "Intel", "14e4": "Broadcom", "10ec": "Realtek",
                "168c": "Qualcomm Atheros", "17cb": "Qualcomm", "14c3": "MediaTek", "1969": "Qualcomm Atheros"}


# =========================================================== le système
def _run(cmd, timeout=8):
    try:
        cmd = paquets.hote(cmd) if paquets else cmd
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout
    except Exception:
        return -1, ""


def gestionnaire():
    return paquets.gestionnaire() if paquets else ""


def distro_id():
    if not paquets:
        return ""
    o = paquets._os_release()
    return (o.get("ID", "") + " " + o.get("ID_LIKE", "")).lower()


def multilib():
    """Arch : le dépôt 32 bits (jeux Steam / Wine) est-il activé ?"""
    try:
        return bool(re.search(r"^\s*\[multilib\]", Path("/etc/pacman.conf").read_text(errors="ignore"), re.M))
    except Exception:
        return False


def installe(nom):
    pm = gestionnaire()
    cmd = {"pacman": ["pacman", "-Q", nom], "apt": ["dpkg", "-s", nom], "dnf": ["rpm", "-q", nom],
           "zypper": ["rpm", "-q", nom], "rpm-ostree": ["rpm", "-q", nom], "transactional": ["rpm", "-q", nom],
           "xbps": ["xbps-query", nom], "eopkg": ["eopkg", "info", "-i", nom]}.get(pm)
    if not cmd:
        return None
    code, out = _run(cmd, 5)
    if pm == "apt":
        return code == 0 and "install ok installed" in out
    return code == 0


def noyau_arch():
    """Arch : le paquet du noyau utilisé (linux, linux-zen, linux-lts, linux-cachyos…)."""
    rel = os.uname().release
    code, out = _run(["pacman", "-Qqo", f"/usr/lib/modules/{rel}/vmlinuz"], 5)
    return out.strip() if code == 0 and out.strip() else "linux"


# =========================================================== le matériel
_NOMS_PCI = {}


def _pci_ids():
    if _NOMS_PCI:
        return _NOMS_PCI
    for f in ("/usr/share/hwdata/pci.ids", "/usr/share/misc/pci.ids", "/usr/share/pci.ids"):
        try:
            v = None
            for l in open(f, errors="ignore"):
                if not l.strip() or l.startswith("#"):
                    continue
                if not l.startswith("\t"):
                    v = l[:4].lower()
                    _NOMS_PCI[v] = l[6:].strip()
                elif not l.startswith("\t\t") and v:
                    _NOMS_PCI[v + ":" + l[1:5].lower()] = l[7:].strip()
            break
        except Exception:
            continue
    return _NOMS_PCI


def _lspci():
    if "lspci" in _NOMS_PCI:
        return _NOMS_PCI["lspci"]
    res = {}
    code, out = _run(["lspci", "-mmn"], 6) if shutil.which("lspci") else (1, "")
    code2, out2 = _run(["lspci", "-mm"], 6) if code == 0 else (1, "")
    if code == 0 and code2 == 0:
        for a, b in zip(out.splitlines(), out2.splitlines()):
            fa, fb = re.findall(r'"([^"]*)"', a), re.findall(r'"([^"]*)"', b)
            if len(fa) >= 3 and len(fb) >= 3:
                res[f"{fa[1].lower()}:{fa[2].lower()}"] = fb[2]
    _NOMS_PCI["lspci"] = res
    return res


def _nom(v, d):
    ids = _pci_ids()
    if f"{v}:{d}" not in ids and _lspci().get(f"{v}:{d}"):
        ids = dict(ids, **{f"{v}:{d}": _lspci()[f"{v}:{d}"]})
    n = ids.get(f"{v}:{d}")
    m = re.search(r"\[([^\]]+)\]", n or "")              # « GA104 [GeForce RTX 3070] » -> « GeForce RTX 3070 »
    return (FOURNISSEURS.get(v) or ids.get(v, "")) + " " + (m.group(1) if m else (n or f"({v}:{d})"))


def appareils():
    """[{type: gpu/wifi/ethernet/audio, vendeur, device, nom, pilote}] lus dans /sys (sans outil en plus)."""
    out = []
    base = Path("/sys/bus/pci/devices")
    if not base.exists():
        return out
    for d in sorted(base.iterdir()):
        try:
            cl = (d / "class").read_text().strip()[2:6]
            v = (d / "vendor").read_text().strip()[2:].lower()
            dev = (d / "device").read_text().strip()[2:].lower()
        except Exception:
            continue
        typ = {"0300": "gpu", "0302": "gpu", "0380": "gpu", "0280": "wifi", "0200": "ethernet",
               "0403": "audio", "0401": "audio"}.get(cl)
        if not typ:
            continue
        pil = os.path.basename(os.readlink(d / "driver")) if (d / "driver").exists() else ""
        if typ == "audio" and v != "8086":           # les autres cartes son marchent toutes seules
            continue
        out.append({"type": typ, "vendeur": v, "device": dev, "nom": _nom(v, dev), "pilote": pil, "slot": d.name})
    # wifi en USB (clés wifi)
    try:
        for n in Path("/sys/class/net").iterdir():
            if (n / "wireless").exists() and "usb" in os.path.realpath(n / "device"):
                pil = os.path.basename(os.readlink(n / "device" / "driver")) if (n / "device" / "driver").exists() else ""
                prod = ""
                for up in (n / "device" / ".." / "product", n / "device" / "product"):
                    try:
                        prod = up.read_text().strip()
                        break
                    except Exception:
                        continue
                out.append({"type": "wifi", "vendeur": "usb", "device": "", "nom": prod or f"Wifi USB ({n.name})",
                            "pilote": pil, "slot": n.name})
    except Exception:
        pass
    return out


def hybride(liste=None):
    """PC portable avec deux cartes graphiques (Intel/AMD + NVIDIA)."""
    g = [a["vendeur"] for a in (liste or appareils()) if a["type"] == "gpu"]
    return "10de" in g and ("8086" in g or "1002" in g)


def processeur():
    try:
        txt = open("/proc/cpuinfo").read()
    except Exception:
        return "", ""
    v = re.search(r"vendor_id\s*:\s*(\S+)", txt)
    n = re.search(r"model name\s*:\s*(.+)", txt)
    return (v.group(1) if v else ""), (n.group(1).strip() if n else "")


# =========================================================== les choix possibles
def _opt(nom, libre, pkgs=None, cmds=None, note="", reco=False, auto=False, verifier=None, module="", nix=""):
    """Un pilote possible. pkgs : {gestionnaire: [paquets]} ; cmds : {gestionnaire: [commandes]} (prioritaires) ;
    module : le pilote du noyau qui montre qu'il est en service."""
    return {"nom": nom, "libre": libre, "pkgs": pkgs or {}, "cmds": cmds or {}, "note": note, "reco": reco,
            "auto": auto, "verifier": verifier, "module": module, "nix": nix}


RPMFUSION = ("sudo dnf install -y https://mirrors.rpmfusion.org/free/fedora/rpmfusion-free-release-$(rpm -E %fedora).noarch.rpm "
             "https://mirrors.rpmfusion.org/nonfree/fedora/rpmfusion-nonfree-release-$(rpm -E %fedora).noarch.rpm")


def _nvidia_generation(dev):
    try:
        i = int(dev, 16)
    except Exception:
        return "?"
    if i >= 0x1e00:
        return "turing+"          # RTX 20xx, GTX 16xx et plus récentes
    if i >= 0x1300:
        return "pascal"           # GTX 9xx / 10xx (Maxwell, Pascal)
    return "ancienne"             # Kepler et avant


def _nvidia_cmds(pm, ids, branche=""):
    """Les commandes « pilote NVIDIA » de chaque famille de distribution."""
    b = f"-{branche}xx" if branche else ""
    c = {"dnf": [RPMFUSION, f"sudo dnf install -y akmod-nvidia{b} xorg-x11-drv-nvidia{b}-cuda"],
         "rpm-ostree": [RPMFUSION.replace("dnf install -y", "rpm-ostree install --idempotent"),
                        f"sudo rpm-ostree install --idempotent akmod-nvidia{b} xorg-x11-drv-nvidia{b}"],
         "zypper": ["sudo zypper install -y openSUSE-repos-" + ("Leap" if "leap" in ids else "Tumbleweed") + "-NVIDIA",
                    "sudo zypper --gpg-auto-import-keys refresh", "sudo zypper install-new-recommends --repo repo-non-free"],
         "xbps": ["sudo xbps-install -Sy void-repo-nonfree", "sudo xbps-install -Sy " +
                  ("nvidia" if not branche else f"nvidia{branche}")],
         "eopkg": ["sudo eopkg install -y nvidia-glx-driver-current"]}
    if "pop" in ids:
        c["apt"] = ["sudo apt install -y system76-driver-nvidia"]
    elif re.search(r"ubuntu|linuxmint|zorin|elementary|neon|tuxedo", ids):
        c["apt"] = ["sudo ubuntu-drivers install"]
    else:
        c["apt"] = ["sudo apt install -y linux-headers-$(uname -r) nvidia-driver firmware-misc-nonfree"]
    return c


MESA = {"pacman": "mesa", "apt": "mesa-vulkan-drivers", "dnf": "mesa-dri-drivers", "rpm-ostree": "mesa-dri-drivers",
        "zypper": "Mesa-dri", "transactional": "Mesa-dri", "xbps": "mesa-dri", "apk": "mesa-dri-gallium",
        "eopkg": "mesalib"}
NOTE_DEBIAN = ("Sous Debian, active d'abord les dépôts « contrib non-free non-free-firmware » "
               "(dans /etc/apt/sources.list ou Logiciels et mises à jour), puis « sudo apt update ».")
NOTE_NIX = {"nvidia": "Sur NixOS, ajoute à ta configuration : services.xserver.videoDrivers = [ \"nvidia\" ]; "
                      "hardware.nvidia.open = true; hardware.graphics.enable = true; puis « sudo nixos-rebuild switch ».",
            "mesa": "Sur NixOS : hardware.graphics.enable = true; (et enable32Bit = true; pour les jeux), puis "
                    "« sudo nixos-rebuild switch ».",
            "ucode": "Sur NixOS : hardware.cpu.amd.updateMicrocode = true; (ou .intel.) et "
                     "hardware.enableRedistributableFirmware = true;"}


def options(a):
    """Les pilotes possibles pour un appareil, le meilleur marqué reco=True."""
    v, typ, pm, lib32 = a["vendeur"], a["type"], gestionnaire(), multilib()
    l32 = (lambda *p: list(p)) if lib32 else (lambda *p: [])
    ids = distro_id()
    o = []
    if typ == "gpu" and v == "1002":                                   # AMD
        o.append(_opt("Mesa + RADV (amdgpu)", True, {
            "pacman": ["mesa", "vulkan-radeon"] + l32("lib32-mesa", "lib32-vulkan-radeon"),
            "apt": ["mesa-vulkan-drivers", "libgl1-mesa-dri", "mesa-va-drivers"],
            "dnf": ["mesa-dri-drivers", "mesa-vulkan-drivers", "mesa-va-drivers"],
            "zypper": ["Mesa-dri", "libvulkan_radeon"], "xbps": ["mesa-dri", "mesa-vulkan-radeon"],
            "apk": ["mesa-dri-gallium", "mesa-vulkan-ati"], "eopkg": ["mesalib", "vulkan"],
            "emerge": ["media-libs/mesa"]}, reco=True, verifier=MESA, nix="mesa",
            note="Le pilote libre d'AMD est le meilleur sous Linux, aussi pour les jeux (Vulkan, Proton)."
                 if a["pilote"] != "radeon" else
                 "Ta carte AMD est ancienne et utilise « radeon » : le libre reste le meilleur choix pour elle."))
        o.append(_opt("ROCm (calcul pour l'IA, Ollama)", True, {
            "pacman": ["rocm-hip-runtime"], "apt": [], "dnf": ["rocm-hip"]},
            note="Seulement utile pour faire tourner l'IA sur la carte graphique. Pas besoin pour jouer."))
        o.append(_opt("AMDGPU-PRO (propriétaire)", False,
                      note="AMD a arrêté son pilote propriétaire pour les jeux : garde le libre (RADV)."))
    elif typ == "gpu" and v == "8086":                                 # Intel
        o.append(_opt("Mesa + ANV (i915 / xe)", True, {
            "pacman": ["mesa", "vulkan-intel", "intel-media-driver"] + l32("lib32-mesa", "lib32-vulkan-intel"),
            "apt": ["mesa-vulkan-drivers", "intel-media-va-driver"],
            "dnf": ["mesa-dri-drivers", "mesa-vulkan-drivers", "libva-intel-media-driver"],
            "zypper": ["Mesa-dri", "libvulkan_intel", "intel-media-driver"],
            "xbps": ["mesa-dri", "mesa-vulkan-intel", "intel-media-driver"], "apk": ["mesa-dri-gallium",
            "mesa-vulkan-intel", "intel-media-driver"], "eopkg": ["mesalib", "intel-media-driver"],
            "emerge": ["media-libs/mesa"]}, reco=True, verifier=MESA, nix="mesa",
            note="Le pilote libre d'Intel : c'est celui à garder."))
        if pm == "apt":
            o.append(_opt("Décodage vidéo complet (non libre)", False, {"apt": ["intel-media-va-driver-non-free"]},
                          note="Ajoute des codecs vidéo matériels en plus (vidéos plus fluides, moins de chauffe)."))
        if pm == "dnf":
            o.append(_opt("Décodage vidéo complet (RPM Fusion)", False, {"dnf": ["intel-media-driver"]},
                          cmds={"dnf": [RPMFUSION, "sudo dnf swap -y libva-intel-media-driver intel-media-driver "
                                        "--allowerasing"]},
                          note="Le décodage vidéo matériel complet (H.264, H.265…)."))
    elif typ == "gpu" and v == "10de":                                 # NVIDIA
        gen = _nvidia_generation(a["device"])
        o.append(_opt("Nouveau + NVK (libre)", True, {
            "pacman": ["mesa", "vulkan-nouveau"] + l32("lib32-mesa", "lib32-vulkan-nouveau"),
            "apt": ["mesa-vulkan-drivers"], "dnf": ["mesa-vulkan-drivers"], "zypper": ["Mesa-dri"],
            "xbps": ["mesa-dri"], "apk": ["mesa-dri-gallium"],
            "eopkg": ["mesalib"], "emerge": ["media-libs/mesa"]},
            reco=(gen == "ancienne"), verifier=MESA, nix="mesa",
            note="Libre et intégré, mais bien moins rapide pour jouer"
                 + (" (sauf sur les cartes très anciennes, où c'est le seul encore suivi)." if gen == "ancienne" else ".")))
        if gen == "turing+":
            k = noyau_arch() if pm == "pacman" else ""
            pac = (["nvidia-open"] if k == "linux" else ["nvidia-open-dkms", f"{k}-headers"]) + \
                ["nvidia-utils"] + l32("lib32-nvidia-utils")
            o.append(_opt("NVIDIA (modules ouverts)", False, {"pacman": pac, "emerge": ["x11-drivers/nvidia-drivers"]},
                          cmds=_nvidia_cmds(pm, ids),
                reco=True, verifier="nvidia-utils" if pm == "pacman" else None, module="nvidia", nix="nvidia",
                note="Le meilleur pour jouer sur ta carte. Le module du noyau est ouvert, le reste est fermé. "
                     "Redémarre après l'installation."
                     + (" " + NOTE_DEBIAN if pm == "apt" and "debian" in ids and "ubuntu" not in ids else "")
                     + (" Sur un PC portable à deux cartes, lance tes jeux avec « prime-run » (ou le clic droit "
                        "« Utiliser la carte graphique dédiée ») pour utiliser la NVIDIA." if hybride() else "")))
        elif gen == "pascal":
            o.append(_opt("NVIDIA 580 (propriétaire, dernière branche pour ta carte)", False, {
                "pacman": ["nvidia-580xx-dkms", "nvidia-580xx-utils", f"{noyau_arch()}-headers"]},
                cmds=_nvidia_cmds(pm, ids, "580"), reco=True, module="nvidia", nix="nvidia", note="Ta carte (GTX 9xx / 10xx) n'est plus suivie par les nouveaux pilotes : il faut la "
                                "branche 580. Sous Arch, elle vient de l'AUR (paru ou yay). Redémarre après."))
        else:
            o.append(_opt("NVIDIA 470 (ancien, propriétaire)", False, note=
                          "Ta carte est très ancienne : l'ancien pilote NVIDIA ne marche plus avec les noyaux récents. "
                          "Garde le pilote libre."))
    elif typ == "wifi" and v == "14e4":                                # Broadcom
        o.append(_opt("brcmfmac / b43 (libre, dans le noyau)", True, {
            "pacman": ["linux-firmware", "b43-fwcutter"], "apt": ["firmware-b43-installer"],
            "dnf": ["b43-firmware"], "zypper": ["b43-fwcutter"], "xbps": ["linux-firmware-broadcom"]},
            reco=a["pilote"] in ("brcmfmac", "brcmsmac", "b43", "bcma"),
            note="Marche sur une partie des puces Broadcom."))
        o.append(_opt("Broadcom wl (propriétaire)", False, {
            "pacman": ["broadcom-wl-dkms", f"{noyau_arch()}-headers"] if pm == "pacman" else [],
            "apt": ["bcmwl-kernel-source"] if "ubuntu" in ids else ["broadcom-sta-dkms"]},
            cmds={"dnf": [RPMFUSION, "sudo dnf install -y akmod-wl"],
                  "xbps": ["sudo xbps-install -Sy void-repo-nonfree", "sudo xbps-install -Sy broadcom-wl-dkms"],
                  "zypper": ["sudo zypper install -y broadcom-wl"]},
            reco=a["pilote"] not in ("brcmfmac", "brcmsmac", "b43", "bcma"), module="wl",
            note="À prendre si le wifi ne marche pas ou coupe souvent avec le libre."))
    elif typ == "audio":                                                # Intel : portables récents (SOF)
        o.append(_opt("Son Intel (SOF) + micrologiciels", False, {
            "pacman": ["sof-firmware", "alsa-ucm-conf"], "apt": ["firmware-sof-signed", "alsa-ucm-conf"],
            "dnf": ["alsa-sof-firmware"], "zypper": ["sof-firmware"], "xbps": ["sof-firmware"],
            "apk": ["sof-firmware"], "emerge": ["sys-firmware/sof-firmware"]}, reco=a["pilote"] in ("sof-audio-pci-intel-tgl", "sof-audio-pci-intel-cnl",
                                                             "sof-audio-pci-intel-mtl", "sof-audio-pci-intel-lnl",
                                                             "sof-audio-pci-intel-apl", "sof-audio-pci-intel-icl")
            or a["pilote"].startswith("sof"), verifier={"pacman": "sof-firmware", "apt": "firmware-sof-signed",
                                                        "dnf": "alsa-sof-firmware"}.get(pm),
            note="Sur les PC portables récents, sans lui : pas de son ou pas de micro."))
    elif typ in ("wifi", "ethernet"):
        o.append(_opt(f"{a['pilote'] or 'pilote du noyau'} + micrologiciels", True, {
            "pacman": ["linux-firmware"], "apt": ["linux-firmware"] if "ubuntu" in ids else ["firmware-linux"],
            "dnf": ["linux-firmware"], "zypper": ["kernel-firmware"], "xbps": ["linux-firmware"],
            "apk": ["linux-firmware"], "eopkg": ["linux-firmware"], "emerge": ["sys-kernel/linux-firmware"]},
            reco=True, verifier="linux-firmware" if pm in ("pacman", "dnf", "xbps") else None,
            note="Le pilote est dans le noyau ; les micrologiciels (non libres) sont souvent nécessaires."
                 if a["pilote"] else "⚠️ Aucun pilote n'est chargé pour cet appareil : installe les micrologiciels "
                                     "et mets ton système à jour. Si ça ne suffit pas, cherche son nom avec « pilote linux »."))
    return o


def processeur_options():
    v, _ = processeur()
    if v == "GenuineIntel":
        p = {"pacman": ["intel-ucode"], "apt": ["intel-microcode"], "dnf": ["microcode_ctl"], "zypper": ["ucode-intel"],
             "xbps": ["intel-ucode"], "apk": ["intel-ucode"], "eopkg": ["intel-microcode"],
             "emerge": ["sys-firmware/intel-microcode"]}
    elif v == "AuthenticAMD":
        p = {"pacman": ["amd-ucode"], "apt": ["amd64-microcode"], "dnf": ["linux-firmware"], "zypper": ["ucode-amd"],
             "xbps": ["linux-firmware-amd"], "apk": ["amd-ucode"], "eopkg": ["linux-firmware"],
             "emerge": ["sys-kernel/linux-firmware"]}
    else:
        return []
    pm = gestionnaire()
    if pm == "xbps" and v == "GenuineIntel":
        return [_opt("Microcode du processeur", False, cmds={"xbps": ["sudo xbps-install -Sy void-repo-nonfree",
                                                                       "sudo xbps-install -Sy intel-ucode"]},
                     reco=True, verifier="intel-ucode", nix="ucode",
                     note="Corrige des bugs du processeur (dont des plantages). Non libre, mais conseillé partout. "
                          "Redémarre après.")]
    return [_opt("Microcode du processeur", False, p, reco=True, verifier=(p.get(pm) or [None])[0], nix="ucode",
                 note="Corrige des bugs du processeur (dont des plantages). Non libre, mais conseillé partout. "
                      "Redémarre après.")]


def outil_auto():
    """L'outil de la distribution qui choisit tout seul : (nom, commandes) ou None."""
    ids = distro_id()
    if "cachyos" in ids and shutil.which("chwd"):
        return "chwd (CachyOS)", ["sudo chwd -a"]
    if "manjaro" in ids and shutil.which("mhwd"):
        return "mhwd (Manjaro)", ["sudo mhwd -a pci nonfree 0300"]
    if "linuxmint" in ids and shutil.which("driver-manager"):
        return "Gestionnaire de pilotes de Mint", ["pkexec driver-manager"]
    if "pop" in ids and shutil.which("system76-driver-cli"):
        return "System76", ["sudo system76-driver-cli"]
    if shutil.which("ubuntu-drivers"):
        return "ubuntu-drivers", ["sudo ubuntu-drivers install"]
    if "opensuse" in ids and shutil.which("zypper"):
        return "zypper", ["sudo zypper install-new-recommends"]
    return None


def commandes(opt):
    """-> (liste de commandes, note) pour installer ce choix sur ce système."""
    pm = gestionnaire()
    if pm == "nix":
        return [], tr(NOTE_NIX.get(opt.get("nix"), "Sur NixOS, les pilotes se règlent dans ta configuration."))
    if not pm and paquets and paquets.immuable():
        return [], tr("Ton système est en lecture seule (SteamOS, Bazzite…) : les pilotes viennent avec l'image "
                      "du système. Pour NVIDIA, prends la version « nvidia » de l'image.")
    if pm in opt["cmds"]:
        return list(opt["cmds"][pm]), ""
    noms = (opt["pkgs"].get(pm) if pm in opt["pkgs"] else
            opt["pkgs"].get({"rpm-ostree": "dnf", "transactional": "zypper"}.get(pm, "")))
    if not noms:
        return [], tr("Pas de commande toute prête pour ton système : regarde l'outil de pilotes de ta distribution.")
    if pm == "emerge":                                    # Gentoo : rien sans tes réglages USE / licences
        return [], (_t("Sous Gentoo, vérifie tes USE et licences, puis : {}", paquets.cmd_installer(noms, pm))
                    if paquets else "")
    if pm == "pacman" and any(n.startswith("nvidia-580xx") or n == "broadcom-wl-dkms" for n in noms):
        aide = shutil.which("paru") or shutil.which("yay")
        if any(n.startswith("nvidia-580xx") for n in noms):
            if not aide:
                return [], tr("Ce pilote vient de l'AUR : installe d'abord paru ou yay.")
            return [f"{os.path.basename(aide)} -S --needed " + " ".join(noms)], ""
    return [paquets.cmd_installer(noms, pm)] if paquets else [], ""


def etat(opt):
    """True installé / False non / None inconnu."""
    pm = gestionnaire()
    ver = opt.get("verifier")
    if isinstance(ver, dict):
        ver = ver.get(pm)
    if not ver and not opt["pkgs"].get(pm):
        return None
    noms = [ver] if ver else opt["pkgs"].get(pm, [])
    res = [installe(n) for n in noms if n]
    if not res or None in res:
        return None
    return all(res)


def analyse():
    """Tout le matériel et ses choix : [(titre, appareil ou None, [options + état])]."""
    out = []
    for a in appareils():
        ops = options(a)
        if not ops:
            continue
        for op in ops:
            op["installe"] = etat(op)
            if op.get("module"):                     # le pilote en service dit la vérité
                if a["pilote"] == op["module"]:
                    op["installe"] = True
                elif op["installe"] is None:
                    op["installe"] = False
        ic = {"gpu": "🎮", "wifi": "📶", "ethernet": "🔌", "audio": "🔊"}.get(a["type"], "🧩")
        out.append((f"{ic} {a['nom']}", a, ops))
    ops = processeur_options()
    for op in ops:
        op["installe"] = etat(op)
    if ops:
        out.append(("🧠 " + (processeur()[1] or tr("Processeur")), None, ops))
    return out


def a_faire(res):
    """Les choix conseillés pas encore installés."""
    return [(t, op) for t, a, ops in res for op in ops if op["reco"] and op["installe"] is False and commandes(op)[0]]


def lancer(cmds, titre):
    try:
        import connexion
        return connexion.lancer(cmds, titre)
    except Exception:
        return False


# =========================================================== Windows
def windows_cartes():
    """-> {cartes: [(nom, version)], soucis: [(nom, code)]} : les cartes graphiques et les appareils sans pilote."""
    res = {"cartes": [], "soucis": []}
    try:
        import windows_outils as W
        res["cartes"] = [(c.get("Name", ""), c.get("DriverVersion", "")) for c in
                         W.ps_json("Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion") or []]
        res["soucis"] = [(c.get("Name") or c.get("DeviceID", "?"), c.get("ConfigManagerErrorCode")) for c in
                         W.ps_json("Get-CimInstance Win32_PnPEntity | Where-Object { $_.ConfigManagerErrorCode -ne 0 } "
                                   "| Select-Object Name,DeviceID,ConfigManagerErrorCode", 40) or []]
    except Exception:
        pass
    return res


def windows_chercher():
    """Windows cherche et installe lui-même les pilotes manquants (fenêtre visible, Windows demande la permission)."""
    try:
        import windows_outils as W
        return W.terminal(["pnputil /scan-devices", "UsoClient StartInteractiveScan"],
                          tr("Chercher les pilotes manquants"), admin=True)
    except Exception:
        return False


LIENS_WIN = {"NVIDIA": "https://www.nvidia.com/fr-fr/software/nvidia-app/",
             "AMD": "https://www.amd.com/fr/support/download/drivers.html",
             "Intel": "https://www.intel.fr/content/www/fr/fr/support/detect.html"}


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


class PilotesFenetre(QWidget):
    def __init__(self, comp=None):
        super().__init__(None, Qt.WindowType.Window)
        self.comp = comp
        self.setWindowTitle(tr("🧩 Mes pilotes"))
        self.resize(760, 760)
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
        self.tete = QLabel(tr("🔎 Je regarde ton matériel…"))
        self.tete.setWordWrap(True)
        self.tete.setStyleSheet("font-size: 13pt; padding: 10px; border-radius: 12px; background: rgba(110,168,255,0.15);")
        self.L.addWidget(self.tete)
        self.corps = QVBoxLayout()
        self.L.addLayout(self.corps)
        self.L.addStretch(1)
        self.rafraichir()

    def rafraichir(self):
        self.tete.setText(tr("🔎 Je regarde ton matériel…"))
        threading.Thread(target=lambda: self.pont.fini.emit(windows_cartes() if IS_WIN else analyse()),
                         daemon=True).start()

    def _vider(self):
        while self.corps.count():
            it = self.corps.takeAt(0)
            if it.widget():
                it.widget().hide()
                it.widget().deleteLater()

    def _remplir(self, res):
        self._vider()
        if IS_WIN:
            return self._windows(res)
        self.res = res
        todo = a_faire(res)
        sysn = paquets.nom_systeme() if paquets else "Linux"
        if not res:
            self.tete.setText(tr("Je n'ai pas réussi à lire ton matériel."))
            return
        self.tete.setText(_t("✅ Tes pilotes conseillés sont déjà en place ({}).", sysn) if not todo else
                          _t("💡 {} pilote(s) conseillé(s) à installer ({}).", len(todo), sysn))
        # les boutons automatiques
        c, cl = _carte(tr("✨ Automatique"))
        rang = QHBoxLayout()
        b = QPushButton(tr("✨ Installer le meilleur pour tout"))
        b.setEnabled(bool(todo))
        b.clicked.connect(self.tout_installer)
        rang.addWidget(b)
        auto = outil_auto()
        if auto:
            b2 = QPushButton(_t("🛠 Laisser {} choisir", auto[0]))
            b2.clicked.connect(lambda _=0, a=auto: lancer(a[1], tr("Pilotes automatiques")))
            rang.addWidget(b2)
        b3 = QPushButton(tr("🔄 Revérifier"))
        b3.clicked.connect(self.rafraichir)
        rang.addWidget(b3)
        rang.addStretch(1)
        cl.addLayout(rang)
        lab = QLabel(tr("🟢 libre (code ouvert)  ·  🟠 non libre (fermé)  ·  ⭐ conseillé pour toi. "
                        "Les commandes s'ouvrent dans un terminal : tu vois tout et ton mot de passe reste à toi."))
        lab.setWordWrap(True)
        lab.setStyleSheet("color: palette(mid);")
        cl.addWidget(lab)
        self.corps.addWidget(c)
        for titre, a, ops in res:
            c, cl = _carte(titre)
            if a:
                cl.addWidget(QLabel(_t("Pilote utilisé maintenant : {}", a["pilote"] or tr("aucun ⚠️"))))
            for op in ops:
                f = QFrame()
                h = QHBoxLayout(f)
                h.setContentsMargins(0, 4, 0, 4)
                txt = ("⭐ " if op["reco"] else "") + ("🟢 " if op["libre"] else "🟠 ") + f"<b>{tr(op['nom'])}</b>"
                if op["installe"] is True:
                    txt += " — " + tr("✅ installé")
                if op["note"]:
                    txt += f"<br><span style='font-size:9pt'>{tr(op['note'])}</span>"
                lab = QLabel(txt)
                lab.setWordWrap(True)
                h.addWidget(lab, 1)
                cmds, note = commandes(op)
                if cmds and op["installe"] is not True:
                    bt = QPushButton(tr("Installer"))
                    bt.setToolTip("\n".join(cmds))
                    bt.clicked.connect(lambda _=0, c=cmds, n=op["nom"]: self._installer(c, n))
                    h.addWidget(bt)
                elif note and op["installe"] is not True and (op["pkgs"] or op["cmds"]):
                    lab.setText(lab.text() + f"<br><span style='font-size:9pt'>ℹ️ {note}</span>")
                cl.addWidget(f)
            self.corps.addWidget(c)

    def _installer(self, cmds, nom):
        if lancer(cmds, _t("Installer : {}", tr(nom))) and self.comp:
            self.comp.say("Je t'ouvre le terminal pour {}. Redémarre le PC à la fin si c'est un pilote graphique."
                          .format(nom))

    def tout_installer(self):
        todo = a_faire(getattr(self, "res", []))
        cmds = []
        for _, op in todo:
            for c in commandes(op)[0]:
                if c not in cmds:
                    cmds.append(c)
        if cmds and lancer(cmds, tr("Les meilleurs pilotes pour ton PC")) and self.comp:
            self.comp.say("C'est parti : j'installe {} pilote(s) conseillé(s). Redémarre le PC à la fin.".format(len(todo)))

    def _windows(self, info):
        cartes, soucis = info.get("cartes", []), info.get("soucis", [])
        self.tete.setText(tr("Sous Windows, les pilotes viennent de Windows Update ou du fabricant.") + "\n" +
                          (_t("⚠️ {} appareil(s) sans pilote ou en panne.", len(soucis)) if soucis else
                           tr("✅ Aucun appareil sans pilote.")))
        c, cl = _carte(tr("✨ Automatique"))
        h = QHBoxLayout()
        b = QPushButton(tr("🔎 Chercher les pilotes manquants"))
        b.clicked.connect(windows_chercher)
        h.addWidget(b)
        b = QPushButton(tr("📦 Pilotes dans les mises à jour facultatives"))
        b.clicked.connect(lambda: self._ouvrir("ms-settings:windowsupdate-optionalupdates"))
        h.addWidget(b)
        b = QPushButton(tr("🔄 Revérifier"))
        b.clicked.connect(self.rafraichir)
        h.addWidget(b)
        h.addStretch(1)
        cl.addLayout(h)
        lab = QLabel(tr("Sous Windows, presque tous les pilotes sont non libres (🟠) : le mieux est celui du fabricant "
                        "de ta carte graphique, et Windows Update pour le reste."))
        lab.setWordWrap(True)
        cl.addWidget(lab)
        self.corps.addWidget(c)
        if soucis:
            c, cl = _carte(tr("⚠️ Appareils sans pilote"))
            for nom, code in soucis[:15]:
                cl.addWidget(QLabel(f"• {nom} ({tr('code')} {code})"))
            self.corps.addWidget(c)
        c, cl = _carte(tr("🎮 Tes cartes graphiques"))
        for nom, ver in cartes:
            cl.addWidget(QLabel(f"• {nom} — {ver}"))
            for marque, url in LIENS_WIN.items():
                if marque.lower() in nom.lower():
                    b = QPushButton(_t("Ouvrir le site de {}", marque))
                    b.clicked.connect(lambda _=0, u=url: self._ouvrir(u))
                    cl.addWidget(b)
        b = QPushButton(tr("🔄 Ouvrir Windows Update"))
        b.clicked.connect(lambda: self._ouvrir("ms-settings:windowsupdate"))
        cl.addWidget(b)
        self.corps.addWidget(c)

    @staticmethod
    def _ouvrir(u):
        from PyQt6.QtCore import QUrl
        from PyQt6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl(u))


def commande(t):
    """t sans accents, en minuscules."""
    return bool(re.search(r"\b(mes |les |gestionnaire (de |des )?)pilotes?\b|\bdrivers?\b|"
                          r"(installe|mets?|verifie|change)[rsz]? (les |mes |le )?pilotes?|pilote (graphique|wifi|nvidia|amd)",
                          t))
