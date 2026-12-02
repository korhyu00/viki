"""🌐 La connexion internet : Viki repère quand elle coupe, trouve où ça bloque, et propose de réparer.

Étapes du diagnostic (du plus proche au plus loin) :
  1. une carte réseau branchée / un Wi-Fi connecté ? (lu sur le PC, rien n'est envoyé)
  2. une route vers ta box ?                         (lu sur le PC)
  3. la box répond ?                                  (sur ton réseau local seulement)
  4. internet répond ?                                (une connexion TCP minuscule vers 1.1.1.1 / 9.9.9.9, sans données)
  5. les noms de sites marchent (DNS) ?
  6. un portail de connexion (Wi-Fi d'hôtel, de gare…) ?  (seulement pendant un diagnostic)
Les réparations s'ouvrent dans un terminal visible, après ton « oui » : rien ne change sans toi.
"""
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

IS_WIN = sys.platform.startswith("win")
CIBLES = (("1.1.1.1", 443), ("9.9.9.9", 443), ("8.8.8.8", 443))
NOM_TEST = "www.wikipedia.org"
_NOWIN = 0x08000000 if IS_WIN else 0


def _run(cmd, timeout=6):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=_NOWIN)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return -1, str(e)


def _which(n):
    try:
        import paquets
        return paquets.which(n)
    except Exception:
        return shutil.which(n)


def _hote(cmd):
    """nmcli & co. depuis un Flatpak : sur le vrai système."""
    try:
        import paquets
        if paquets.dans_flatpak():
            return ["flatpak-spawn", "--host"] + cmd
    except Exception:
        pass
    return cmd


# ------------------------------------------------------------------ les mesures
def passerelle():
    """Adresse de la box (passerelle par défaut), ou ""."""
    if IS_WIN:
        code, out = _run(["route", "print", "-4", "0.0.0.0"])
        m = re.search(r"^\s*0\.0\.0\.0\s+0\.0\.0\.0\s+(\d+\.\d+\.\d+\.\d+)", out, re.M)
        return m.group(1) if m else ""
    try:
        for ligne in Path("/proc/net/route").read_text().splitlines()[1:]:
            f = ligne.split()
            if len(f) > 3 and f[1] == "00000000" and int(f[3], 16) & 2:
                g = int(f[2], 16)
                return ".".join(str((g >> (8 * i)) & 255) for i in range(4))
    except Exception:
        pass
    code, out = _run(["ip", "route", "show", "default"])
    m = re.search(r"default via (\S+)", out)
    return m.group(1) if m else ""


def interfaces():
    """[(nom, branchée ?)] des cartes réseau (hors « lo » et cartes virtuelles)."""
    out = []
    if IS_WIN:
        code, txt = _run(["netsh", "interface", "show", "interface"])
        for l in txt.splitlines():
            m = re.match(r"\s*(\S+)\s+(\S+)\s+\S+\s+(.+?)\s*$", l)
            if m and m.group(1).lower() in ("enabled", "activé", "activo", "aktiviert", "включен"):
                out.append((m.group(3), m.group(2).lower() in ("connected", "connecté", "conectado", "verbunden",
                                                               "подключен")))
        return out
    base = Path("/sys/class/net")
    try:
        for d in sorted(base.iterdir()):
            n = d.name
            if n == "lo" or re.match(r"(docker|veth|br-|virbr|vmnet|vboxnet|tun|tap|wg|tailscale|zt|ifb|dummy|sit|ip6tnl)", n):
                continue
            try:
                st = (d / "operstate").read_text().strip()
            except Exception:
                st = "unknown"
            try:
                carrier = (d / "carrier").read_text().strip() == "1"
            except Exception:
                carrier = False
            out.append((n, st == "up" or (st == "unknown" and carrier)))
    except Exception:
        pass
    return out


def wifi_coupe():
    """True si le Wi-Fi est éteint (mode avion…), None si on ne sait pas."""
    if IS_WIN or not _which("nmcli"):
        return None
    code, out = _run(_hote(["nmcli", "radio", "wifi"]))
    if code == 0:
        return out.strip().lower().startswith(("disabled", "désactivé"))
    return None


def joignable(hote, port, delai=2.5, refus_ok=True):
    """(répond ?, millisecondes). Pour la box, « connexion refusée » compte : elle a répondu."""
    t0 = time.monotonic()
    try:
        with socket.create_connection((hote, port), timeout=delai):
            pass
        return True, int((time.monotonic() - t0) * 1000)
    except ConnectionRefusedError:
        return refus_ok, int((time.monotonic() - t0) * 1000)
    except OSError:
        return False, 0


def internet():
    """(internet répond ?, ms)."""
    for h, p in CIBLES:
        ok, ms = joignable(h, p, 3, refus_ok=False)
        if ok:
            return True, ms
    return False, 0


def dns_ok(delai=5):
    res = {}

    def go():
        try:
            socket.getaddrinfo(NOM_TEST, 443)
            res["ok"] = True
        except Exception:
            res["ok"] = False
    th = threading.Thread(target=go, daemon=True)
    th.start()
    th.join(delai)
    return res.get("ok", False)


def portail():
    """True si un portail de connexion (Wi-Fi public) intercepte les pages."""
    try:
        with urllib.request.urlopen("http://connectivitycheck.gstatic.com/generate_204", timeout=5) as r:
            return r.status != 204
    except Exception:
        return False


def dns_viki():
    """True si c'est Viki qui a réglé un DNS chiffré (il peut être en cause)."""
    try:
        import vieprivee
        if IS_WIN:
            return "Viki" in (vieprivee.dns_status()[0] or "")
        return Path(vieprivee.DNS_FILE).exists()
    except Exception:
        return False


def rapide():
    """Le petit contrôle régulier : True si tout va bien (box + internet)."""
    if not passerelle():
        return False
    return internet()[0]


def diagnostic(avec_portail=True):
    """-> dict : code (ok, wifi, cable, box, internet, dns, portail, lent), et les mesures."""
    d = {"passerelle": passerelle(), "interfaces": interfaces(), "wifi_coupe": wifi_coupe()}
    branchees = [n for n, up in d["interfaces"] if up]
    if not d["passerelle"]:
        d["code"] = "wifi" if d["wifi_coupe"] else "cable"
        d["branchees"] = branchees
        return d
    d["box"] = joignable(d["passerelle"], 80, 2)[0] or joignable(d["passerelle"], 53, 2)[0] \
        or joignable(d["passerelle"], 443, 2)[0]
    d["internet"], d["ms"] = internet()
    if not d["internet"]:
        d["code"] = "internet" if d["box"] else "box"
        return d
    if not dns_ok():
        d["code"] = "dns"
        d["dns_viki"] = dns_viki()
        return d
    if avec_portail and portail():
        d["code"] = "portail"
        return d
    d["code"] = "lent" if d["ms"] > 700 else "ok"
    return d


# ------------------------------------------------------------------ ce qu'elle dit et ce qu'elle répare
MSG = {
    "ok": "Ta connexion marche bien : ta box répond et internet aussi ({ms} ms).",
    "lent": "Internet marche, mais c'est lent ({ms} ms pour une petite réponse). Le Wi-Fi est peut-être loin de la box, "
            "ou quelqu'un télécharge beaucoup.",
    "wifi": "Ton Wi-Fi est éteint (mode avion ?). Je peux le rallumer.",
    "cable": "Ton PC n'est relié à aucun réseau : ni câble branché, ni Wi-Fi connecté.",
    "box": "Ton PC est connecté, mais ta box ne répond pas.",
    "internet": "Ta box répond, mais internet ne passe pas : le problème vient sans doute de la box ou de ton fournisseur.",
    "dns": "Internet passe, mais les noms de sites ne sont plus trouvés (le DNS).",
    "portail": "Tu es sur un Wi-Fi qui demande de se connecter sur une page (hôtel, gare, café…).",
}
CONSEIL = {
    "cable": "Vérifie le câble ou choisis ton Wi-Fi dans la barre des tâches.",
    "box": "Si ma réparation ne suffit pas : débranche la box 30 secondes, puis rebranche-la et attends 2 minutes.",
    "internet": "Redémarre la box (débranche-la 30 secondes). Si ça ne revient pas, regarde si ton fournisseur a une "
                "panne dans ta région, depuis ton téléphone.",
}


def reparation(code):
    """Les commandes à lancer (liste) pour ce problème, ou []. Windows : PowerShell ; Linux : bash."""
    if code == "portail":
        return []
    if IS_WIN:
        if code == "dns":
            if dns_viki():
                try:
                    import vieprivee
                    return list(vieprivee.dns_reset_cmds()) + ["Clear-DnsClientCache"]
                except Exception:
                    pass
            return ["Clear-DnsClientCache", "ipconfig /flushdns", "ipconfig /registerdns"]
        if code in ("cable", "wifi", "box", "internet"):
            return ["Get-NetAdapter -Physical | Where-Object Status -eq 'Disabled' | Enable-NetAdapter -Confirm:$false",
                    "ipconfig /release", "ipconfig /renew", "Clear-DnsClientCache",
                    "Get-NetAdapter -Physical | Format-Table Name, Status, LinkSpeed"]
        return []
    nm = bool(_which("nmcli"))
    if code == "wifi":
        return ["nmcli radio wifi on", "sleep 6", "nmcli device status"] if nm else \
            ["rfkill unblock wifi", "sleep 6", "ip -br addr"]
    if code == "dns":
        if dns_viki():
            try:
                import vieprivee
                return list(vieprivee.dns_reset_cmds())
            except Exception:
                pass
        return ["resolvectl flush-caches 2>/dev/null || true", "sudo systemctl restart systemd-resolved 2>/dev/null || true",
                "sudo systemctl restart NetworkManager 2>/dev/null || true", "sleep 5",
                "getent hosts " + NOM_TEST + " && echo 'DNS OK'"]
    if code in ("cable", "box", "internet"):
        if nm:
            return ["nmcli radio wifi on", "nmcli networking off", "sleep 3", "nmcli networking on", "sleep 10",
                    "nmcli device status"]
        return ["sudo systemctl restart NetworkManager 2>/dev/null || sudo systemctl restart systemd-networkd",
                "sleep 10", "ip -br addr"]
    return []


def lancer(cmds, titre="Réparer la connexion"):
    """Ouvre un terminal visible qui montre et lance les commandes. -> True si ouvert."""
    if not cmds:
        return False
    if IS_WIN:
        try:
            import windows_outils as W
            return W.terminal(cmds, titre, admin=True)
        except Exception:
            return False
    try:
        import gestionpc
        import shlex
        script = "\n".join(f"echo; echo {shlex.quote('> ' + c)}; {c}" for c in cmds)
        try:
            from i18n import tr as _tr
            fin = shlex.quote(_tr("Entrée pour fermer…"))
        except Exception:
            fin = shlex.quote("Entrée pour fermer…")
        return gestionpc.terminal(f"echo {shlex.quote('── ' + titre + ' ──')}\n{script}\necho; read -p {fin} _")
    except Exception:
        return False
