"""📅 Les sessions de Viki : chaque ouverture / fermeture et chaque plantage, pour qu'elle s'en souvienne
(« Re ! », « ton PC a planté vers 14 h 20 », « c'est la 3e fois aujourd'hui »).
Une session = {debut, vu (dernier signe de vie), fin (si fermée proprement), boot (démarrage du PC)}."""
import datetime
import time


def _boot():
    try:
        for l in open("/proc/stat"):
            if l.startswith("btime"):
                return int(l.split()[1])
    except Exception:
        pass
    return int(time.time() - time.monotonic())


def _h(ts):
    return datetime.datetime.fromtimestamp(ts).strftime("%H:%M")


def demarrer(cfg):
    """Nouvelle session. -> (session précédente ou None, comment elle s'est terminée : propre / pc / viki / None)."""
    lst = cfg.setdefault("sessions", [])
    avant = lst[-1] if lst else None
    fin = None
    if avant:
        if avant.get("fin"):
            fin = "propre"
        elif abs(int(avant.get("boot", 0)) - _boot()) > 120:
            fin = "pc"                     # le PC a redémarré sans qu'elle soit fermée : plantage ou coupure
        else:
            fin = "viki"                   # même démarrage du PC : c'est elle qui s'est arrêtée net
        avant["comment"] = fin
    maint = time.time()
    lst.append({"debut": maint, "vu": maint, "boot": _boot()})
    limite = maint - 14 * 86400
    cfg["sessions"] = [s for s in lst if s.get("debut", 0) > limite][-300:]
    return avant, fin


def signe_de_vie(cfg):
    lst = cfg.get("sessions") or []
    if lst:
        lst[-1]["vu"] = time.time()


def fermer(cfg):
    lst = cfg.get("sessions") or []
    if lst:
        lst[-1]["fin"] = time.time()
        lst[-1]["comment"] = "propre"


def du_jour(cfg, jour=None):
    jour = jour or datetime.date.today()
    return [s for s in cfg.get("sessions") or [] if datetime.date.fromtimestamp(s.get("debut", 0)) == jour]


def plantages(cfg, jours=1):
    lim = time.time() - jours * 86400
    return [s for s in cfg.get("sessions") or [] if s.get("comment") in ("pc", "viki") and s.get("vu", 0) > lim]


def accueil(cfg, avant, fin):
    """-> (clé : 'premier' / 're' / 'retour' / 'plantage_pc' / 'plantage_viki', infos)."""
    auj = du_jour(cfg)
    n = len(auj)                                    # cette session comprise
    info = {"n": n, "heure": _h(avant["vu"]) if avant else "", "plantages": len(plantages(cfg, 1))}
    if not avant or n <= 1:
        if fin == "pc" and avant and time.time() - avant.get("vu", 0) < 12 * 3600:
            return "plantage_pc", info
        return "premier", info
    if fin == "pc":
        return "plantage_pc", info
    if fin == "viki":
        return "plantage_viki", info
    ecart = time.time() - (avant.get("fin") or avant.get("vu") or 0)
    return ("re" if ecart < 15 * 60 else "retour"), info


def resume(cfg):
    """Le texte « aujourd'hui » : chaque ouverture, comment elle s'est finie, et les plantages de la semaine."""
    lignes = []
    for s in du_jour(cfg):
        fin = s.get("comment")
        f = {"propre": f"→ {_h(s['fin'])}" if s.get("fin") else "",
             "pc": f"→ {_h(s['vu'])} 💥 plantage du PC", "viki": f"→ {_h(s['vu'])} ⚠️ Viki s'est arrêtée net"}.get(
            fin, "→ (en cours)")
        lignes.append(f"• {_h(s['debut'])} {f}")
    sem = plantages(cfg, 7)
    pc = [s for s in sem if s.get("comment") == "pc"]
    tete = [f"Aujourd'hui, tu m'as ouverte {len(du_jour(cfg))} fois :"]
    pied = []
    if pc:
        pied.append(f"Plantages du PC cette semaine : {len(pc)} (" +
                    ", ".join(datetime.datetime.fromtimestamp(s['vu']).strftime('%d/%m %H:%M') for s in pc[-8:]) + ").")
    return "\n".join(tete + lignes + ([""] + pied if pied else []))
