"""📶 Le débit de ta connexion : un test par jour (si tu le veux), l'historique, et quand c'est bridé, la cause
probable (Wi-Fi faible, bande 2,4 GHz, câble limité à 100 Mb/s, box / fournisseur) avec une réparation à essayer.
Le test télécharge environ 25 Mo et en envoie 5 (serveurs de test de Cloudflare). Tout l'historique reste sur ton PC."""
import datetime
import json
import os
import re
import socket
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

IS_WIN = sys.platform.startswith("win")
_NOWIN = 0x08000000 if IS_WIN else 0
FICHIER = None                      # fixé par compagnon.py : …/debit.json
UA = {"User-Agent": "viki-bureau"}
DOWN_URLS = ("https://speed.cloudflare.com/__down?bytes=25000000", "https://proof.ovh.net/files/10Mb.dat")
UP_URL = "https://speed.cloudflare.com/__up"


def _run(cmd, timeout=6):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=_NOWIN)
        return (r.stdout or "") + (r.stderr or "")
    except Exception:
        return ""


# ------------------------------------------------------------------ la mesure
def ping_ms():
    best = None
    for _ in range(3):
        t0 = time.monotonic()
        try:
            with socket.create_connection(("speed.cloudflare.com", 443), timeout=3):
                pass
            d = (time.monotonic() - t0) * 1000
            best = d if best is None else min(best, d)
        except OSError:
            pass
    return round(best) if best is not None else None


def descendant(duree_max=10.0):
    """Mb/s en téléchargement (on coupe au bout de duree_max secondes)."""
    for url in DOWN_URLS:
        try:
            req = urllib.request.Request(url, headers=UA)
            t0 = time.monotonic()
            n = 0
            with urllib.request.urlopen(req, timeout=10) as r:
                debut = None
                while True:
                    bloc = r.read(65536)
                    if not bloc:
                        break
                    if debut is None:                      # on ne compte pas l'établissement de la connexion
                        debut = time.monotonic()
                        n = 0
                    n += len(bloc)
                    if time.monotonic() - t0 > duree_max:
                        break
            d = time.monotonic() - (debut or t0)
            if n > 500_000 and d > 0:
                return round(n * 8 / d / 1e6, 1)
        except Exception:
            continue
    return None


def montant(taille=5_000_000):
    try:
        data = os.urandom(taille)
        req = urllib.request.Request(UP_URL, data=data, method="POST",
                                     headers={**UA, "Content-Type": "application/octet-stream"})
        t0 = time.monotonic()
        with urllib.request.urlopen(req, timeout=30) as r:
            r.read()
        d = time.monotonic() - t0
        return round(taille * 8 / d / 1e6, 1) if d > 0 else None
    except Exception:
        return None


def _iface_defaut():
    if IS_WIN:
        return ""
    try:
        for l in Path("/proc/net/route").read_text().splitlines()[1:]:
            f = l.split()
            if len(f) > 3 and f[1] == "00000000":
                return f[0]
    except Exception:
        pass
    return ""


def liaison():
    """Comment le PC est relié à la box : {type: wifi/cable, debit_lien (Mb/s), signal (%), ghz, nom}."""
    d = {"type": "", "debit_lien": None, "signal": None, "ghz": None, "nom": ""}
    if IS_WIN:
        out = _run(["netsh", "wlan", "show", "interfaces"])
        if re.search(r"(State|État|Estado)\s*:\s*(connected|connecté|conectado)", out, re.I):
            d["type"] = "wifi"
            m = re.search(r"(Signal|Señal)\s*:\s*(\d+)\s*%", out)
            d["signal"] = int(m.group(2)) if m else None
            m = re.search(r"(Receive rate|Réception|Velocidad de recepción)[^:]*:\s*([\d.,]+)", out, re.I)
            d["debit_lien"] = float(m.group(2).replace(",", ".")) if m else None
            m = re.search(r"(Channel|Canal)\s*:\s*(\d+)", out)
            if m:
                d["ghz"] = 2.4 if int(m.group(2)) <= 14 else 5
            m = re.search(r"^\s*SSID\s*:\s*(.+)$", out, re.M)
            d["nom"] = m.group(1).strip() if m else ""
            return d
        out = _run(["powershell", "-NoProfile", "-Command",
                    "Get-NetAdapter -Physical | Where-Object Status -eq 'Up' | Select-Object -First 1 -ExpandProperty LinkSpeed"])
        m = re.search(r"([\d.,]+)\s*(G|M)bps", out)
        if m:
            v = float(m.group(1).replace(",", "."))
            d.update(type="cable", debit_lien=v * 1000 if m.group(2) == "G" else v)
        return d
    i = _iface_defaut()
    if not i:
        return d
    d["nom"] = i
    if Path(f"/sys/class/net/{i}/wireless").exists() or i.startswith(("wl", "wlan")):
        d["type"] = "wifi"
        out = _run(["iw", "dev", i, "link"])
        m = re.search(r"tx bitrate:\s*([\d.]+)", out)
        d["debit_lien"] = float(m.group(1)) if m else None
        m = re.search(r"signal:\s*(-?\d+)", out)
        if m:
            dbm = int(m.group(1))
            d["signal"] = max(0, min(100, 2 * (dbm + 100)))
        m = re.search(r"freq:\s*([\d.]+)", out)
        if m:
            f = float(m.group(1))
            d["ghz"] = 2.4 if f < 3000 else (6 if f > 5900 else 5)
        if d["signal"] is None:
            out = _run(["nmcli", "-t", "-f", "IN-USE,SIGNAL,RATE,FREQ,SSID", "dev", "wifi"])
            for l in out.splitlines():
                if l.startswith("*"):
                    p = l.split(":")
                    try:
                        d["signal"] = int(p[1])
                        d["debit_lien"] = d["debit_lien"] or float(re.sub(r"[^\d.]", "", p[2]) or 0) or None
                        d["ghz"] = d["ghz"] or (2.4 if p[3].startswith("2") else 5)
                        d["nom"] = p[4] if len(p) > 4 else i
                    except Exception:
                        pass
    else:
        d["type"] = "cable"
        try:
            v = int(Path(f"/sys/class/net/{i}/speed").read_text().strip())
            d["debit_lien"] = v if v > 0 else None
        except Exception:
            pass
    return d


def mesurer():
    """Le test complet (≈ 15 s). -> dict avec date, down, up, ping, liaison."""
    l = liaison()
    p = ping_ms()
    down = descendant() if p is not None else None
    up = montant() if down else None
    return {"date": datetime.datetime.now().isoformat(timespec="minutes"), "down": down, "up": up, "ping": p,
            "lien": l.get("type", ""), "lien_mbps": l.get("debit_lien"), "signal": l.get("signal"), "ghz": l.get("ghz")}


# ------------------------------------------------------------------ l'historique
def historique():
    try:
        return json.loads(Path(FICHIER).read_text(encoding="utf-8")) if FICHIER else []
    except Exception:
        return []


def ajouter(m):
    h = historique() + [m]
    h = h[-120:]
    if FICHIER:
        try:
            Path(FICHIER).write_text(json.dumps(h, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception:
            pass
    return h


def reference(abonnement=0, h=None):
    """Le débit « normal » : ton abonnement si tu l'as donné, sinon les meilleurs jours de l'historique."""
    if abonnement:
        return float(abonnement)
    vals = sorted(x["down"] for x in (h if h is not None else historique()) if x.get("down"))
    if len(vals) < 5:
        return None
    haut = vals[len(vals) // 3:]                    # on écarte le tiers le plus lent
    return statistics.median(haut)


# ------------------------------------------------------------------ l'analyse
def analyse(m, abonnement=0):
    """-> (code, message, conseil). code : ok, bride, inconnu, panne."""
    if not m.get("down"):
        return "panne", "Je n'ai pas réussi à mesurer le débit (internet ne répond pas ?).", ""
    ref = reference(abonnement)
    down = m["down"]
    causes = []
    if m.get("lien") == "wifi":
        if m.get("signal") is not None and m["signal"] < 45:
            causes.append(("wifi_faible", f"Le signal Wi-Fi est faible ({m['signal']} %) : rapproche-toi de la box, "
                                          "ou évite les murs et les meubles entre vous."))
        if m.get("ghz") == 2.4:
            causes.append(("wifi_24", "Ton PC est sur le Wi-Fi 2,4 GHz, plus lent : si ta box propose un réseau "
                                      "5 GHz (souvent nommé « …-5G »), connecte-toi dessus."))
    if m.get("lien") == "cable" and m.get("lien_mbps") and m["lien_mbps"] <= 100 and (ref or 0) > 120:
        causes.append(("cable_100", "Ton câble réseau ne fonctionne qu'à 100 Mb/s : change de câble (catégorie 5e "
                                    "ou 6) ou essaie un autre port de la box."))
    if m.get("lien_mbps") and down > 0 and m["lien_mbps"] < down * 1.3 and not causes:
        causes.append(("lien", f"La liaison entre ton PC et la box plafonne ({m['lien_mbps']:.0f} Mb/s)."))
    if ref is None:
        txt = f"Débit : {down:.0f} Mb/s en réception, {m.get('up') or 0:.0f} Mb/s en envoi, ping {m.get('ping') or 0} ms."
        return ("inconnu", txt + " Je vais apprendre ton débit habituel sur quelques jours.",
                causes[0][1] if causes else "")
    if down < ref * 0.5:
        msg = (f"Ta connexion est bridée : {down:.0f} Mb/s au lieu d'environ {ref:.0f} Mb/s d'habitude.")
        conseil = " ".join(c[1] for c in causes[:2]) if causes else ("Ton PC est bien relié : le problème vient sans doute de la box ou de "
                                               "ton fournisseur. Redémarre la box ; si ça dure plusieurs jours, "
                                               "envoie l'historique de débit à ton fournisseur.")
        return "bride", msg, conseil
    return "ok", f"Débit normal : {down:.0f} Mb/s (habituel : environ {ref:.0f} Mb/s).", (causes[0][1] if causes else "")


def reparation(m):
    """Les commandes pour relancer la liaison (terminal visible, après ton oui)."""
    if IS_WIN:
        return ["Get-NetAdapter -Physical | Where-Object Status -eq 'Up' | Restart-NetAdapter -Confirm:$false",
                "Start-Sleep -Seconds 12", "ipconfig /renew", "Get-NetAdapter -Physical | Format-Table Name, Status, LinkSpeed"]
    i = _iface_defaut()
    if m.get("lien") == "cable" and i:
        return [f"sudo ethtool -r {i} 2>/dev/null || (nmcli device disconnect {i}; sleep 3; nmcli device connect {i})",
                "sleep 8", f"cat /sys/class/net/{i}/speed; echo ' Mb/s'"]
    if i:
        return [f"nmcli device disconnect {i}", "sleep 3", f"nmcli device connect {i}", "sleep 8", f"iw dev {i} link"]
    return ["nmcli networking off", "sleep 3", "nmcli networking on", "sleep 10", "nmcli device status"]


def rapport(abonnement=0):
    """Un texte à envoyer à ton fournisseur : les mesures des derniers jours."""
    h = historique()[-30:]
    ref = reference(abonnement, h)
    lignes = ["Mesures de débit (test Cloudflare, depuis mon PC) :", ""]
    for x in h:
        lignes.append(f"{x['date'].replace('T', ' ')}  ↓ {x.get('down') or 0:>6.1f} Mb/s   ↑ {x.get('up') or 0:>6.1f} Mb/s"
                      f"   ping {x.get('ping') or '-'} ms   ({x.get('lien') or '?'})")
    if ref:
        lignes += ["", f"Débit habituel : environ {ref:.0f} Mb/s." + (f" Abonnement : {abonnement} Mb/s." if abonnement else "")]
    return "\n".join(lignes)


def commande(t):
    """Texte sans accents -> 'test', 'historique', ou ''."""
    if re.search(r"(historique|rapport|courbe) (du |de mon |de )?debit|mes (tests|mesures) de debit", t):
        return "historique"
    if re.search(r"\b(teste|test|mesure|verifie|regarde) (de |du |mon |ma )?(debit|vitesse( de (ma )?connexion)?)|"
                 r"\bspeed ?test\b|\bmon debit\b|je suis bride|(ma )?(co|connexion) (est )?bridee?|"
                 r"internet (est )?(lent|bride)|debit (est )?(lent|bride|nul)|(ma |la )?(co|connexion) (rame|est lente)|"
                 r"internet rame", t):
        return "test"
    return ""
