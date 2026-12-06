"""Mod Viki : Personnages déjantés.

Neuf personnages dessinés en code, au style gothique-rigolo (gros traits noirs, coutures, formes pointues),
avec des expressions, des gestes, des yeux qui suivent la souris, des tenues de saison… et des armes au choix.
  Vesper · Ash · Rivet · Sucre · Kaz · Gribouille · Moka · Volt · Pépin

Choisis-les dans la galerie des personnages. Puis :
  • 🗡 « change d'arme », « prends le katana », « range ton arme », « reprends ton arme »
  • 👗 clic droit → Mon apparence : ses tenues (hiver, Noël, pyjama, été, Halloween)
"""
import importlib.util
import json
import sys
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QDialog, QGridLayout, QLabel, QPushButton, QVBoxLayout

ICI = Path(__file__).resolve().parent
MODULES = ("pd_base", "pd_armes", "pd_dejantes", "pd_nouveaux")


def _charger():
    """Charge nos fichiers (ils s'importent entre eux par leur nom)."""
    for nom in MODULES:
        if nom in sys.modules and getattr(sys.modules[nom], "__file__", "").startswith(str(ICI)):
            continue
        spec = importlib.util.spec_from_file_location(nom, str(ICI / f"{nom}.py"))
        m = importlib.util.module_from_spec(spec)
        sys.modules[nom] = m
        spec.loader.exec_module(m)
    B = sys.modules["pd_base"]
    tous = dict(B.DESSINS)
    tous.update(sys.modules["pd_dejantes"].DEJANTES)
    tous.update(sys.modules["pd_nouveaux"].NOUVEAUX)
    return B, sys.modules["pd_armes"], tous


TENUES = [("hiver", "Tenue d'hiver", "hiver"), ("noel", "Tenue de Noël", "noel"), ("pyjama", "Pyjama", "nuit"),
          ("ete", "Tenue d'été", "ete"), ("halloween", "Costume d'Halloween", "halloween")]


def _sauver(img, chemin):
    """Le masque d'abord, l'image ensuite, chacun écrit à côté puis renommé : Viki ne voit jamais un fichier à moitié écrit."""
    import os
    for f in ("hitmask.png", "character.png"):
        tmp = chemin / (f + ".tmp.png")
        img.save(str(tmp))
        os.replace(str(tmp), str(chemin / f))


def _images(B, tous, a_faire):
    """Dessine les images fixes qui manquent (une par une, sans bloquer Viki)."""
    if not a_faire:
        return
    nom, tenue, chemin = a_faire.pop(0)
    try:
        _sauver(B.image_fixe(nom, tenue, (600, 1500), classes=tous), chemin)
    except Exception:
        pass
    QTimer.singleShot(30, lambda: _images(B, tous, a_faire))


def _preparer(B, tous):
    a_faire = []
    for nom in tous:
        d = ICI / "personnages" / nom
        if not (d / "character.json").exists():
            continue
        if not (d / "character.png").exists():
            a_faire.append((nom, "", d))
        for slug, lib, quand in TENUES:
            td = d / "tenues" / slug
            if (td / "tenue.json").exists() and not (td / "character.png").exists():
                a_faire.append((nom, slug, td))
    # l'image de base d'abord (la galerie en a besoin), les tenues ensuite
    a_faire.sort(key=lambda x: x[1] != "")
    for nom, tenue, chemin in [x for x in a_faire if x[1] == ""]:
        _sauver(B.image_fixe(nom, "", (600, 1500), classes=tous), chemin)
    _images(B, tous, [x for x in a_faire if x[1] != ""])


def activer(viki):
    B, ARM, tous = _charger()
    R = viki.reglages
    _preparer(B, tous)

    def choix(nom):
        v = (R.get("armes") or {}).get(nom)
        return "" if v is None else v             # mains libres au démarrage, tant qu'on n'a rien choisi

    viki.ajouter_type_personnage("dessine", lambda dossier, fiche: B.Rendu(viki.compagnon, dossier, fiche,
                                                                            choix_arme=choix, classes=tous))

    def perso():
        c = viki.compagnon
        if c.char.get("type") != "dessine":
            return None, None
        cls = tous.get(str(c.char.get("dessin", "")).lower())
        return c.char.get("name", ""), cls

    def mettre(arme):
        nom, cls = perso()
        if not nom:
            viki.dire("Les armes, c'est pour les personnages déjantés : choisis-en un dans la galerie !")
            return
        R.setdefault("armes", {})
        if arme is None:                          # « son arme à lui / elle » : choisie exprès
            R["armes"][nom] = cls.arme_defaut
        else:
            R["armes"][nom] = arme
        viki.sauver()
        a = cls.arme_defaut if arme is None else arme
        if not a:
            viki.dire("Je range mon arme. Mains libres !")
        else:
            viki.dire(f"{ARM.ARMES[a][0]} en main !")
        c = viki.compagnon
        import time
        c.happy_until = time.monotonic() + 1.6

    def fenetre():
        nom, cls = perso()
        if not nom:
            return viki.dire("Choisis d'abord un personnage déjanté dans la galerie (Vesper, Kaz, Rivet…).")
        dlg = QDialog(None)
        dlg.setWindowTitle(f"🗡 L'arme de {nom}")
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel("Choisis l'arme qu'il ou elle tient :"))
        g = QGridLayout()
        lay.addLayout(g)
        actuelle = choix(nom)
        boutons = [(None, f"⭐ Son arme à lui / elle ({ARM.ARMES[cls.arme_defaut][0] if cls.arme_defaut else 'aucune'})"),
                   ("", "✋ Mains libres")] + [(k, v[0]) for k, v in ARM.ARMES.items()]
        for i, (k, lib) in enumerate(boutons):
            b = QPushButton(lib)
            b.setCheckable(True)
            b.setChecked(actuelle == k)
            b.setMinimumHeight(34)
            b.clicked.connect(lambda _=False, k2=k: (mettre(k2), dlg.accept()))
            g.addWidget(b, i // 2, i % 2)
        dlg.exec()

    noms = {k: v[0] for k, v in ARM.ARMES.items()}
    mots = {"katana": r"katana|sabre", "faux": r"\bfaux\b|scythe", "lance": r"lance", "marteau": r"\bmarteau\b(?!-sucette)",
            "pistolets": r"pistolets?|flingues?", "kusarigama": r"faucille|kusarigama|chaine", "shuriken": r"shuriken",
            "scie": r"scie|dents", "eventails": r"eventails?", "guitare": r"guitare", "ciseaux": r"ciseaux",
            "baguette": r"baguette", "fleau": r"fleau", "cle": r"cle|molette", "sucette": r"sucette",
            "parapluie": r"parapluie", "theiere": r"theiere", "cuillere": r"cuillere"}

    def commande(t):
        import re
        if re.search(r"range (ton|ta|tes) (arme|armes|katana|epee)|mains libres|pose (ton|ta) arme", t):
            return mettre("")
        if re.search(r"reprends? (ton|ta) arme|ton arme (a toi|habituelle)", t):
            return mettre(None)
        for k, m in mots.items():
            if re.search(m, t):
                return mettre(k)
        return fenetre()

    viki.ajouter_commande(r"\b(change[rz]? d'?arme|choisi[rs]? (ton|une|son) arme|quelle arme|tes armes|"
                          r"(prends?|sors?|degaine|mets?) (ton|ta|tes|le|la|les|un|une) (arme|armes|" +
                          "|".join(m for m in mots.values()) + r")|range (ton|ta|tes) (arme|armes|katana|epee)|"
                          r"mains libres|reprends? (ton|ta) arme)", commande)
    viki.ajouter_menu("🗡 Choisir son arme", fenetre)
    viki.ajouter_rond("armes", "🗡", "Son arme", fenetre, "Choisir l'arme du personnage déjanté")


def desactiver(viki=None):
    pass
