"""💪 Le mode sport : des séances à la maison ou à la salle, avec un coach qui fait les gestes devant toi.

Le coach (Viki manga ou Brasier) montre chaque exercice en entier, lentement et correctement, avec le matériel
(chaise, bouteilles d'eau, banc, haltères, kettlebell). Tu fais en même temps : il compte, t'encourage, rappelle
les consignes pour ne pas te faire mal, et un petit son marque chaque répétition. Échauffement au début,
retour au calme à la fin, repos entre les exercices. Tout est dessiné et fabriqué ici : rien à télécharger."""
import datetime
import math
import os
import random
import struct
import subprocess
import sys
import time
import wave

from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt6.QtGui import (QColor, QPainter, QPen, QFont, QCursor, QPainterPath, QLinearGradient, QBrush, QRadialGradient,
                         QFontMetricsF)
from PyQt6.QtWidgets import (QWidget, QLabel, QPushButton, QHBoxLayout, QVBoxLayout, QGridLayout, QSizePolicy, QScrollArea,
                             QFrame, QApplication)

from actu_fenetre import tr
from forme import _Fenetre, _vider

IS_WIN = sys.platform.startswith("win")
W0, H0 = 1280, 720                       # la scène est dessinée dans ce repère, puis mise à l'échelle

# ================================================================== les gestes
LONG_CUISSE, LONG_TIBIA = 272, 262
SOL = 1403


def _ang(vx, vy):
    return math.degrees(math.atan2(vx, vy))


def jambes_ik(c, ecart=0.0):
    """Pieds posés au sol (ils ne glissent pas), genoux dans l'axe des pieds."""
    bx, by = 300 + c.get("hanches", 0.0), 880 + c.get("saut", 0.0)
    for cote, dx2, sg in (("g", -50, -1), ("d", 50, 1)):
        hx, hy = bx + dx2, by - 10
        fx, fy = 300 + dx2 + sg * (14 + ecart), SOL
        dx, dy = fx - hx, fy - hy
        d = min(math.hypot(dx, dy), LONG_CUISSE + LONG_TIBIA - 0.5)
        a, b = LONG_CUISSE, LONG_TIBIA
        x = (a * a - b * b + d * d) / (2 * d)
        h = math.sqrt(max(0.0, a * a - x * x))
        ux, uy = dx / max(d, 1e-6), dy / max(d, 1e-6)
        k1 = (hx + ux * x - uy * h, hy + uy * x + ux * h)
        k2 = (hx + ux * x + uy * h, hy + uy * x - ux * h)
        kx, ky = k1 if (k1[0] - 300) * sg > (k2[0] - 300) * sg else k2
        t1, t2 = _ang(kx - hx, ky - hy), _ang(fx - kx, fy - ky)
        c["j" + cote] = -t1
        c["g" + cote] = -t2 + t1


def _tempo(t, montee, pause_h, descente, pause_b):
    per = montee + pause_h + descente + pause_b
    x = t % per
    lisse = lambda u: 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, u)))
    n = int(t // per)
    if x < montee:
        return lisse(x / montee), n
    x -= montee
    if x < pause_h:
        return 1.0, n
    x -= pause_h
    if x < descente:
        return 1 - lisse(x / descente), n
    return 0.0, n


POITRINE = {"bg": 16, "cg": -150, "bd": -16, "cd": 150}
REPOS_POSE = {"bg": 14, "cg": -8, "bd": -14, "cd": 8, "saut": 0, "ecart": 20}

# clé : nom, lieu, matériel, départ (a), effort (b), tempo (montée, pause, descente, pause), consignes
EXOS = {
    "jumping": dict(nom="Jumping jacks", materiel="", a=dict(bg=10, cg=-6, bd=-10, cd=6, saut=0, ecart=0),
                    b=dict(bg=165, cg=8, bd=-165, cd=-8, saut=-18, ecart=95), tempo=(0.35, 0.05, 0.35, 0.05), duree=True,
                    conseils=["Atterris en douceur, sur l'avant du pied.", "Genoux souples, jamais verrouillés.",
                              "Trop intense ? Fais-le sans sauter, un pied après l'autre."]),
    "squat_chaise": dict(nom="Squat sur chaise", materiel="chaise", a=dict(POITRINE, saut=0, ecart=40),
                         b=dict(POITRINE, saut=150, ecart=40), tempo=(2.2, 0.4, 1.4, 0.6),
                         conseils=["Assieds-toi doucement, sans te laisser tomber.", "Genoux dans l'axe des pointes de pieds.",
                                   "Dos droit, poids sur les talons, relève-toi en expirant."]),
    "press_bouteilles": dict(nom="Développé épaules (bouteilles d'eau)", materiel="bouteilles",
                             a=dict(bg=92, cg=86, bd=-92, cd=-86, saut=0, ecart=30), b=dict(bg=168, cg=8, bd=-168, cd=-8, saut=0, ecart=30),
                             tempo=(1.3, 0.3, 2.0, 0.4),
                             conseils=["Serre le ventre, ne cambre pas le dos.", "Expire en poussant vers le haut.",
                                       "Redescends lentement, jusqu'aux épaules."]),
    "lateral_bouteilles": dict(nom="Élévations latérales (bouteilles)", materiel="bouteilles",
                               a=dict(bg=10, cg=-8, bd=-10, cd=8, saut=0, ecart=30), b=dict(bg=84, cg=-12, bd=-84, cd=12, saut=0, ecart=30),
                               tempo=(1.3, 0.3, 2.0, 0.4),
                               conseils=["Bras légèrement fléchis.", "Monte jusqu'aux épaules, pas plus haut.",
                                         "Épaules basses, loin des oreilles."]),
    "fente_cote": dict(nom="Fentes latérales", materiel="", a=dict(POITRINE, saut=0, hanches=0, ecart=150),
                       b=dict(POITRINE, saut=70, hanches=-110, ecart=150), tempo=(1.6, 0.4, 1.4, 0.4), alterne=True,
                       conseils=["Le genou plié reste au-dessus du pied, les deux pieds pointent devant.", "L'autre jambe reste tendue, pied à plat.",
                                 "Pousse sur le talon pour revenir au centre."]),
    "etirement": dict(nom="Étirement des côtés", materiel="", a=dict(bg=165, cg=8, bd=-165, cd=-8, corps=0, ecart=40),
                      b=dict(bg=165, cg=8, bd=-165, cd=-8, corps=-12, ecart=40), tempo=(2.5, 1.5, 2.5, 0.5), alterne=True,
                      duree=True,
                      conseils=["Doucement, sans à-coups.", "Respire profondément.", "Tu dois sentir un étirement, jamais une douleur."]),
    "curl": dict(nom="Curl haltères", materiel="halteres", a=dict(bg=8, cg=-4, bd=-8, cd=4, saut=0, ecart=30),
                 b=dict(bg=8, cg=-165, bd=-8, cd=165, saut=0, ecart=30), tempo=(1.2, 0.3, 2.0, 0.4),
                 conseils=["Coudes collés au corps, ils ne bougent pas.", "On ne balance pas le dos pour monter.",
                           "Redescends lentement, bras presque tendus."]),
    "press_assis": dict(nom="Développé épaules assis (banc)", materiel="banc+halteres",
                        a=dict(bg=92, cg=86, bd=-92, cd=-86, saut=150, ecart=70), b=dict(bg=168, cg=8, bd=-168, cd=-8, saut=150, ecart=70),
                        tempo=(1.3, 0.3, 2.0, 0.4),
                        conseils=["Dos bien calé contre le banc.", "Pieds à plat au sol.", "Expire en poussant, sans verrouiller les coudes."]),
    "lateral": dict(nom="Élévations latérales", materiel="halteres", a=dict(bg=10, cg=-8, bd=-10, cd=8, saut=0, ecart=30),
                    b=dict(bg=84, cg=-12, bd=-84, cd=12, saut=0, ecart=30), tempo=(1.3, 0.3, 2.0, 0.4),
                    conseils=["Prends des haltères légers.", "Jusqu'aux épaules, pas plus haut.", "Pas d'élan : contrôle le mouvement."]),
    "goblet": dict(nom="Goblet squat (kettlebell)", materiel="kettlebell",
                   a=dict(bg=18, cg=-148, bd=-18, cd=148, saut=0, ecart=45), b=dict(bg=18, cg=-148, bd=-18, cd=148, saut=140, ecart=45),
                   tempo=(2.2, 0.4, 1.4, 0.5),
                   conseils=["La kettlebell contre la poitrine.", "Pieds largeur d'épaules, genoux dans l'axe des pieds.",
                             "Descends tant que ton dos reste droit."]),
}

EXOS["curl_bouteilles"] = dict(EXOS["curl"], nom="Curl (bouteilles d'eau)", materiel="bouteilles")
# exercices montrés de profil (sport_profil.py) : x va de 0 (départ) à 1 (effort)
_P = dict(vue="profil", materiel="", a={}, b={})
EXOS.update({
    "squat": dict(_P, nom="Squat", tempo=(2.0, 0.4, 2.0, 0.6),
                  conseils=["Hanches en arrière, comme pour t'asseoir.", "Genoux dans l'axe des pieds (ils ne rentrent pas), talons au sol.",
                            "Dos droit, descends seulement tant que c'est confortable."]),
    "fente": dict(_P, nom="Fente avant", tempo=(2.0, 0.4, 2.0, 0.6), cotes=True,
                  conseils=["On descend droit, le buste reste vertical.", "Le genou avant reste au-dessus du pied.",
                            "Le genou arrière descend vers le sol sans le toucher."]),
    "pont": dict(_P, nom="Pont fessier", tempo=(1.6, 1.0, 2.0, 0.6),
                 conseils=["Pieds à plat, écartés comme les hanches.", "Serre les fessiers en montant.",
                           "Monte jusqu'à la ligne épaules-genoux, pas plus : ne cambre pas."]),
    "rdl": dict(_P, nom="Soulevé de terre roumain", tempo=(2.0, 0.4, 2.0, 0.6),
                conseils=["Les hanches partent en arrière, genoux un peu fléchis, menton rentré.", "Dos plat : arrête-toi quand tu sens l'arrière des cuisses tirer.",
                          "Les poids glissent le long des jambes. Prends léger pour apprendre."]),
    "pompe_inclinee": dict(_P, nom="Pompes inclinées (chaise)", tempo=(2.0, 0.3, 1.6, 0.5),
                           conseils=["La chaise est calée contre un mur, elle ne doit pas bouger.",
                                     "Corps gainé en ligne droite, des épaules aux talons.", "Coudes à 45° du corps, pas écartés."]),
    "pompe_genoux": dict(_P, nom="Pompes sur les genoux", tempo=(2.0, 0.3, 1.6, 0.5),
                         conseils=["Mains un peu plus larges que les épaules.", "Ligne droite des épaules aux genoux.",
                                   "La poitrine descend entre les mains, expire en poussant."]),
    "pompe": dict(_P, nom="Pompes", tempo=(2.0, 0.3, 1.6, 0.5),
                  conseils=["Ventre et fessiers serrés : le corps ne s'affaisse pas.", "Coudes à 45° du corps.",
                            "Trop dur ? Passe sur les genoux, c'est très bien aussi."]),
    "couche": dict(_P, nom="Développé couché haltères", tempo=(2.0, 0.3, 1.6, 0.5),
                   conseils=["Pieds à plat au sol, dos bien posé sur le banc.", "Pousse vers le plafond sans verrouiller les coudes.",
                             "Redescends lentement, haltères au niveau de la poitrine."]),
    "rowing": dict(_P, nom="Rowing un bras (appui banc)", tempo=(1.6, 0.6, 2.0, 0.4), cotes=True,
                   conseils=["Un genou et une main sur le banc, dos plat.", "Le coude monte le long du corps, la main vers la hanche.",
                             "Ne tourne pas le buste pour tirer."]),
    "planche": dict(_P, nom="Gainage (planche)", tempo=(2.0, 0.0, 2.0, 0.0), duree=True,
                    conseils=["Ligne droite des épaules aux chevilles.", "Ne retiens pas ta respiration.",
                              "Les fesses ne montent pas, le ventre ne tombe pas."]),
    "genoux": dict(_P, nom="Montées de genoux", tempo=(0.4, 0.0, 0.4, 0.0), duree=True,
                   conseils=["Le genou monte à hauteur de hanche.", "Reste léger sur l'avant du pied.",
                             "Trop intense ? Marche sur place en montant les genoux."]),
})
EXOS.update({
    "crunch_inverse": dict(_P, nom="Crunch inversé", tempo=(1.6, 0.4, 2.0, 0.4),
                           conseils=["Seuls le bassin et le bas du dos décollent, le milieu du dos reste au sol.", "On décolle juste un peu le bassin, sans élan.",
                                     "Les pieds ne retouchent pas le sol entre deux répétitions."]),
    "crunch_croise": dict(_P, nom="Crunch croisé", tempo=(1.4, 0.4, 1.6, 0.4), cotes=True,
                          conseils=["Mains légères derrière les oreilles, coudes ouverts : on ne tire jamais sur la nuque.",
                                    "Le genou vient vers le coude opposé, la rotation vient du buste.",
                                    "Le bas du dos reste appuyé au sol, souffle en montant."]),
    "mountain": dict(_P, nom="Mountain climber", tempo=(0.45, 0.0, 0.45, 0.0), duree=True,
                     conseils=["Mains bien à plat, bras tendus sous les épaules.", "Les hanches restent basses, jamais plus hautes que les épaules.",
                               "Trop intense ? Ralentis, un genou après l'autre."]),
    "planche_cote": dict(_P, nom="Gainage latéral", tempo=(2.0, 0.0, 2.0, 0.0), duree=True, cotes=True,
                         conseils=["Le coude sous l'épaule, le corps bien aligné.", "Les hanches ne tombent pas.",
                                   "Trop dur ? Pose le genou du dessous au sol."]),
    "squat_bras": dict(_P, nom="Squat bras levés", tempo=(2.0, 0.4, 2.0, 0.6),
                       conseils=["Les bras restent dans le prolongement du buste.", "Le regard reste droit devant.",
                                 "Descends seulement tant que les talons restent au sol."]),
    "hip_thrust": dict(_P, nom="Hip thrust (dos sur le canapé)", tempo=(1.6, 1.0, 2.0, 0.6),
                       conseils=["Le bas des omoplates sur le bord d'un canapé ou d'un banc calé contre un mur.",
                                 "Côtes basses : monte jusqu'à l'horizontale, pas plus, sans cambrer.",
                                 "Pieds largeur de hanches, tibias verticaux en haut, menton rentré."]),
    "couche_sol": dict(_P, nom="Développé au sol (haltères)", tempo=(2.0, 0.3, 1.6, 0.6),
                       conseils=["Allongé, genoux pliés, coudes à 45° du corps.", "Les coudes touchent doucement le sol en bas.",
                                 "Pousse vers le plafond sans verrouiller les coudes."]),
    "fente_sautee": dict(_P, nom="Fentes sautées", tempo=(0.8, 0.0, 0.8, 0.0), duree=True,
                         conseils=["L'équilibre d'abord, la profondeur ensuite. Déconseillé si tu as mal aux genoux.", "Atterris en douceur, genoux souples.",
                                   "Trop intense ? Fais des fentes alternées sans sauter."]),
    "burpee": dict(_P, nom="Burpee", tempo=(1.5, 0.0, 1.5, 0.0), duree=True,
                   conseils=["Marque une petite pause en planche, le dos droit.", "Respire au rythme du mouvement.",
                             "Trop intense ? Recule les pieds un par un et ne saute pas."]),
})
EXOS["press_halteres"] = dict(EXOS["press_bouteilles"], nom="Développé épaules (haltères)", materiel="halteres")
EXOS["rowing"]["materiel_txt"] = EXOS["couche"]["materiel_txt"] = "banc+halteres"

# ce que chaque exercice fait travailler
MUSCLES = {
    "squat_chaise": "cuisses (quadriceps), fessiers, arrière des cuisses",
    "squat": "cuisses (quadriceps), fessiers, arrière des cuisses",
    "goblet": "cuisses (quadriceps), fessiers, gainage",
    "fente": "cuisses, fessiers, équilibre",
    "fente_cote": "intérieur et extérieur des cuisses, fessiers",
    "pont": "fessiers, arrière des cuisses, bas du dos",
    "rdl": "arrière des cuisses (ischio-jambiers), fessiers, bas du dos",
    "pompe_inclinee": "pectoraux, triceps, avant des épaules",
    "pompe_genoux": "pectoraux, triceps, avant des épaules",
    "pompe": "pectoraux, triceps, épaules, gainage",
    "couche": "pectoraux, triceps, avant des épaules",
    "rowing": "dos (grand dorsal), arrière des épaules, biceps",
    "press_bouteilles": "épaules (deltoïdes), triceps",
    "press_assis": "épaules (deltoïdes), triceps",
    "lateral_bouteilles": "côté des épaules",
    "lateral": "côté des épaules",
    "curl": "biceps, avant-bras",
    "curl_bouteilles": "biceps, avant-bras",
    "planche": "abdos profonds, bas du dos, épaules",
    "genoux": "cœur et souffle, cuisses, abdos",
    "jumping": "cœur et souffle, mollets, épaules",
    "etirement": "côtés du tronc, souplesse",
    "crunch_inverse": "bas des abdos",
    "crunch_croise": "abdos, obliques (les côtés)",
    "mountain": "cœur et souffle, abdos, épaules",
    "planche_cote": "obliques (les côtés), épaules, fessiers",
    "squat_bras": "cuisses, fessiers, épaules, haut du dos",
    "hip_thrust": "fessiers, arrière des cuisses",
    "couche_sol": "pectoraux, triceps, avant des épaules",
    "fente_sautee": "cœur et souffle, cuisses, fessiers",
    "burpee": "corps entier, cœur et souffle",
    "press_halteres": "épaules (deltoïdes), triceps",
}
# à quoi sert chaque zone dans la vie de tous les jours
ZONE_INFO = {
    "jambes": "Jambes : pour monter les escaliers, se relever et marcher longtemps sans fatigue.",
    "fessiers": "Fessiers : ils stabilisent le bassin et protègent le bas du dos et les genoux.",
    "pectoraux": "Pectoraux : pour pousser (une porte, un chariot) et se relever du sol.",
    "dos": "Dos : pour tirer, porter, et se tenir droit devant l'écran.",
    "epaules": "Épaules : pour lever les bras, ranger en hauteur et porter au-dessus de la tête.",
    "bras": "Bras : les biceps pour porter les courses, les triceps pour pousser.",
    "abdos": "Abdos et gainage : la ceinture du corps, qui soutient le dos dans tous les gestes.",
    "cardio": "Cardio doux : le cœur et le souffle, pour avoir plus d'énergie dans la journée.",
    "tout": "Corps entier : un peu de chaque grande zone. Idéal deux fois par semaine.",
}

# Les zones du corps, et pour chacune les exercices : (exo, lieux, niveau mini, niveau maxi). Les plus complets d'abord.
ZONES = {
    "jambes": "Jambes", "fessiers": "Fessiers", "pectoraux": "Pectoraux", "dos": "Dos", "epaules": "Épaules",
    "bras": "Bras", "abdos": "Abdos & gainage", "cardio": "Cardio doux", "tout": "Corps entier",
}
N_NIV = {"doux": 0, "normal": 1, "costaud": 2}
# lieux : « maison » (sans matériel ou presque), « maisonH » (à la maison avec des haltères), « salle »
CATALOGUE = {
    "jambes": [("squat_chaise", "maison maisonH", 0, 0), ("squat", "maison maisonH salle", 1, 2),
               ("squat_bras", "maison maisonH salle", 1, 2), ("goblet", "maisonH salle", 1, 2),
               ("fente", "maison maisonH salle", 1, 2), ("fente_cote", "maison maisonH salle", 0, 2),
               ("fente_sautee", "maison maisonH salle", 2, 2)],
    "fessiers": [("pont", "maison maisonH salle", 0, 2), ("hip_thrust", "maison maisonH salle", 1, 2),
                 ("rdl", "maisonH salle", 1, 2), ("fente_cote", "maison maisonH salle", 0, 2),
                 ("squat", "maison maisonH salle", 1, 2)],
    "pectoraux": [("couche", "salle", 0, 2), ("couche_sol", "maisonH", 0, 2), ("pompe_inclinee", "maison maisonH", 0, 1),
                  ("pompe_genoux", "maison maisonH salle", 0, 1), ("pompe", "maison maisonH salle", 2, 2)],
    "dos": [("rowing", "maison maisonH salle", 0, 2), ("rdl", "maisonH salle", 1, 2), ("squat_bras", "maison maisonH salle", 1, 2)],
    "epaules": [("press_bouteilles", "maison", 0, 2), ("press_halteres", "maisonH", 0, 2), ("press_assis", "salle", 0, 2),
                ("lateral_bouteilles", "maison", 0, 2), ("lateral", "maisonH salle", 0, 2), ("planche_cote", "maison maisonH salle", 1, 2)],
    "bras": [("curl_bouteilles", "maison", 0, 2), ("curl", "maisonH salle", 0, 2), ("pompe_genoux", "maison maisonH salle", 0, 1),
             ("couche_sol", "maisonH", 1, 2)],
    "abdos": [("planche", "maison maisonH salle", 0, 2), ("crunch_inverse", "maison maisonH salle", 0, 2),
              ("planche_cote", "maison maisonH salle", 1, 2), ("crunch_croise", "maison maisonH salle", 0, 2),
              ("mountain", "maison maisonH salle", 1, 2), ("pont", "maison maisonH salle", 0, 2)],
    "cardio": [("genoux", "maison maisonH salle", 0, 2), ("jumping", "maison maisonH salle", 0, 2),
               ("mountain", "maison maisonH salle", 0, 2), ("fente_sautee", "maison maisonH salle", 2, 2),
               ("burpee", "maison maisonH salle", 1, 2)],
}
ORDRE_TOUT = ["jambes", "pectoraux", "dos", "fessiers", "epaules", "abdos"]
# Ce que disent les guides (ACSM, NHS) : 8 à 12 répétitions lentes, 1 à 3 séries, 1 à 1 min 30 de repos.
DOSAGE = {"doux": dict(series=2, reps=8, repos=75, tenue=20, cardio=30),
          "normal": dict(series=3, reps=10, repos=60, tenue=30, cardio=40),
          "costaud": dict(series=3, reps=12, repos=60, tenue=40, cardio=45)}
ECHAUFFEMENT = [("etirement", 30), ("genoux", 40)]
RETOUR_CALME = [("etirement", 40)]


# le format « circuit » (comme entrainement-sportif.fr) : chaque exercice dure une minute, effort puis repos
# exercices qui aident une zone sans en être le cœur : proposés après les exercices principaux
SECONDAIRES = {("epaules", "planche_cote"), ("bras", "pompe_genoux"), ("bras", "couche_sol"), ("dos", "squat_bras"),
               ("fessiers", "squat"), ("fessiers", "fente_cote"), ("abdos", "pont")}
CIRCUIT = {"doux": (30, 30), "normal": (40, 20), "costaud": (50, 10)}
REPOS_TOUR = 120


def exos_zone(z, lieu, niveau, halteres=False):
    n = N_NIV.get(niveau, 1)
    cle = "maisonH" if lieu == "maison" and halteres else lieu
    return [e for e, lieux, mn, mx in CATALOGUE.get(z, []) if cle in lieux.split() and mn <= n <= mx]


def _bloc(exo, niveau):
    """Les séries d'un exercice : [(exo, reps ou secondes, repos après)]."""
    D = DOSAGE.get(niveau, DOSAGE["normal"])
    E = EXOS[exo]
    if E.get("duree"):
        n = D["cardio"] if exo in ("genoux", "jumping", "mountain", "fente_sautee", "burpee") else D["tenue"]
        if E.get("cotes"):
            n *= 2
    else:
        n = D["reps"] * (2 if E.get("cotes") or E.get("alterne") else 1)
    return [(exo, n, D["repos"])] * D["series"]


def duree_bloc(bloc):
    t = 0.0
    for exo, n, repos in bloc:
        t += (n if EXOS[exo].get("duree") else n * periode(exo)) + repos
    return t


def generer_seance(zones, lieu="maison", niveau="normal", minutes=20, halteres=False, graine=0, eviter=(), format="series"):
    """Choisit les exercices des zones demandées (un peu au hasard, pour varier) et les dose selon le niveau,
    pour tenir à peu près dans la durée. Renvoie (plan, liste des exercices choisis avec leur dosage)."""
    zones = [z for z in zones if z in ZONES] or ["tout"]
    if "tout" in zones:
        zones = ORDRE_TOUT
    rnd = random.Random(graine)
    eviter = set(eviter)
    files = {}
    for z in zones:
        f = exos_zone(z, lieu, niveau, halteres)
        rnd.shuffle(f)
        # les exercices principaux d'abord ; ce qu'on a fait la dernière fois passe après
        f.sort(key=lambda e, z=z: ((z, e) in SECONDAIRES, e in eviter))
        files[z] = f
    plan = [("echauffement", e, n) for e, n in ECHAUFFEMENT]
    resume = []
    if format == "circuit":
        effort, repos = CIRCUIT.get(niveau, CIRCUIT["normal"])
        choisis = []
        for tour in range(6):
            for z in zones:
                f = [e for e in files[z] if e not in choisis]
                if f and len(choisis) < 12:
                    choisis.append(f[0])
        if len(choisis) < 5:                              # un circuit se fait avec au moins 5 exercices
            for z in ORDRE_TOUT + ["cardio"]:
                for e in exos_zone(z, lieu, niveau, halteres):
                    if e not in choisis and len(choisis) < 5:
                        choisis.append(e)
        rnd.shuffle(choisis)
        dispo = minutes * 60 - 120
        tours = max(1, int((dispo + REPOS_TOUR) // (len(choisis) * 60 + REPOS_TOUR)))
        if tours == 1 and len(choisis) * 60 > dispo:
            choisis = choisis[:max(3, int(dispo // 60))]
        for t in range(tours):
            for i, e in enumerate(choisis):
                plan.append(("exo", e, effort))
                dernier = i == len(choisis) - 1
                if not (dernier and t == tours - 1):
                    plan.append(("repos", None, REPOS_TOUR if dernier else repos))
        resume = [(e, tours, effort, repos) for e in choisis]
        plan += [("calme", e, n) for e, n in RETOUR_CALME]
        return plan, resume
    budget = minutes * 60 - 120                  # échauffement + retour au calme
    choisis, total = [], 0.0
    tour = 0
    while True:
        ajout = False
        for z in zones:
            f = [e for e in files[z] if e not in choisis]
            if len(files[z]) <= tour or not f:
                continue
            e = f[0]
            d = duree_bloc(_bloc(e, niveau))
            if choisis and total + d > budget:
                continue
            choisis.append(e)
            total += d
            ajout = True
        tour += 1
        if not ajout or tour > 6:
            break
    if not choisis:                                  # rien pour ces zones à cet endroit : un exercice du corps entier
        choisis = exos_zone("jambes", lieu, niveau, halteres)[:1]
    for i, e in enumerate(choisis):
        bloc = _bloc(e, niveau)
        resume.append((e, len(bloc), bloc[0][1], bloc[0][2]))
        for j, (exo, n, repos) in enumerate(bloc):
            plan.append(("exo", exo, n))
            if not (i == len(choisis) - 1 and j == len(bloc) - 1):
                plan.append(("repos", None, repos if j < len(bloc) - 1 else max(30, repos - 15)))
    plan += [("calme", e, n) for e, n in RETOUR_CALME]
    return plan, resume


def zones_recentes(log, heures=48):
    """Les zones travaillées il y a moins de `heures` heures (pour laisser récupérer les muscles)."""
    out = {}
    maint = datetime.datetime.now()
    for s in log or []:
        try:
            quand = datetime.datetime.fromisoformat(s.get("quand") or s["date"] + "T12:00")
        except Exception:
            continue
        if (maint - quand).total_seconds() < heures * 3600:
            for z in s.get("zones", []):
                out[z] = quand
    return out


def periode(exo):
    return sum(EXOS[exo]["tempo"])


def pose(exo, t):
    """La pose visée (t = secondes depuis le début de l'exercice), l'avancée du geste (0..1) et le n° de répétition."""
    if exo is None:
        c = dict(REPOS_POSE)
        ecart = c.pop("ecart")
        jambes_ik(c, ecart)
        return c, 0.0, 0
    E = EXOS[exo]
    if E.get("vue") == "profil":
        c = dict(REPOS_POSE)
        jambes_ik(c, c.pop("ecart"))
        x, n = _tempo(t, *E["tempo"])
        return c, x, n
    x, n = _tempo(t, *E["tempo"])
    a, b = E["a"], E["b"]
    c = {k: a.get(k, 0.0) + (b.get(k, a.get(k, 0.0)) - a.get(k, 0.0)) * x for k in set(a) | set(b)}
    if E.get("alterne") and n % 2:
        for k in ("hanches", "corps"):
            if k in c:
                c[k] = -c[k]
    jambes_ik(c, c.pop("ecart", 0.0))
    return c, x, n


# ================================================================== les séances
# (nom, description, lieu, échauffement, [(exo, reps ou secondes)], tours, retour au calme)
PROGRAMMES = {
    "reveil": ("🌅 Réveil en douceur", "5 min · sans matériel", "maison",
               [("etirement", 30), ("jumping", 20)], [("squat_chaise", 8), ("lateral_bouteilles", 8)], 1, [("etirement", 30)]),
    "maison": ("🏠 Corps entier à la maison", "12 min · une chaise et deux bouteilles d'eau", "maison",
               [("etirement", 30), ("jumping", 30)],
               [("squat_chaise", 10), ("press_bouteilles", 10), ("fente_cote", 10), ("lateral_bouteilles", 10)], 2,
               [("etirement", 40)]),
    "haut": ("💪 Haut du corps à la salle", "12 min · haltères et banc", "salle",
             [("etirement", 30), ("jumping", 30)], [("curl", 10), ("press_assis", 10), ("lateral", 12)], 3, [("etirement", 40)]),
    "salle": ("🏋️ Corps entier à la salle", "15 min · kettlebell, haltères, banc", "salle",
              [("etirement", 30), ("jumping", 30)], [("goblet", 10), ("press_assis", 10), ("curl", 10), ("lateral", 10)], 2,
              [("etirement", 40)]),
}
NIVEAUX = {"doux": (0.7, -1, 45), "normal": (1.0, 0, 35), "costaud": (1.3, 1, 30)}     # reps ×, tours +, repos (s)
ENCOURAGE = ["Allez, tu gères !", "Super, continue comme ça !", "Je suis avec toi !", "Respire, tu es top !",
             "Tu fais ça trop bien !", "Encore un effort !", "Magnifique, garde ce rythme !"]
ENCOURAGE_BRASIER = ["Montre-moi ta flamme !", "Ton énergie monte, je la sens !", "Plus fort que hier !",
                     "Un vrai guerrier respire avant de frapper !", "Continue, ton aura grandit !"]


def plan_seance(prog, niveau="normal"):
    nom, _d, lieu, echauf, exos, tours, calme = PROGRAMMES[prog]
    mult, plus, repos = NIVEAUX.get(niveau, NIVEAUX["normal"])
    tours = max(1, tours + plus)
    out = [("echauffement", e, n) for e, n in echauf]
    for t in range(tours):
        for i, (e, n) in enumerate(exos):
            n2 = n if EXOS[e].get("duree") else max(4, int(round(n * mult)))
            if EXOS[e].get("alterne") and n2 % 2:
                n2 += 1
            out.append(("exo", e, n2))
            if not (t == tours - 1 and i == len(exos) - 1):
                out.append(("repos", None, repos))
    out += [("calme", e, n) for e, n in calme]
    return out


# ================================================================== les sons (fabriqués ici, gardés en cache)
SR = 22050


def _cache():
    base = Path_home_cache()
    d = os.path.join(base, "sport-v1")
    os.makedirs(d, exist_ok=True)
    return d


def Path_home_cache():
    if IS_WIN:
        return os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Viki", "cache")
    return os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "viki")


def _ecrire(path, data, gain=0.6):
    pic = max(0.001, max(abs(v) for v in data))
    g = gain / pic
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, v * g)) * 32767)) for v in data))


def _son(nom):
    """La liste d'échantillons d'un son."""
    def ton(f, dur, amort=8.0, carre=False, f2=None):
        n = int(SR * dur)
        out, ph = [], 0.0
        for i in range(n):
            t = i / SR
            ff = f if f2 is None else f + (f2 - f) * (i / n)
            ph += 2 * math.pi * ff / SR
            s = math.sin(ph)
            if carre:
                s = 1.0 if s > 0 else -1.0
            out.append(s * math.exp(-t * amort) * min(1.0, t / 0.004))
        return out

    def mix(*parts):
        n = max(len(p) + int(d * SR) for d, p, g in parts)
        out = [0.0] * n
        for d, p, g in parts:
            o = int(d * SR)
            for i, v in enumerate(p):
                out[o + i] += v * g
        return out
    if nom == "ding":
        return mix((0, ton(1318, 0.35, 9), 1.0), (0, ton(1975, 0.3, 11), 0.5))
    if nom == "bip":
        return ton(880, 0.16, 7)
    if nom == "go":
        return mix((0, ton(1320, 0.4, 5), 1.0), (0, ton(1760, 0.4, 5), 0.6))
    if nom == "sifflet":
        n = int(SR * 0.45)
        return [math.sin(2 * math.pi * (2900 + 120 * math.sin(2 * math.pi * 30 * i / SR)) * i / SR) *
                min(1.0, (n - i) / (SR * 0.05)) for i in range(n)]
    if nom == "fin":
        return mix((0, ton(784, 0.25, 6), 1), (0.12, ton(1046, 0.4, 5), 1))
    if nom == "bravo":
        return mix((0, ton(523, 0.3, 4, True), 0.35), (0.15, ton(659, 0.3, 4, True), 0.35), (0.3, ton(784, 0.3, 4, True), 0.35),
                   (0.45, ton(1046, 0.8, 2.5, True), 0.4), (0.45, ton(523, 0.8, 2.5), 0.6))
    if nom == "charge":
        n = int(SR * 1.6)
        rnd = random.Random(4)
        out, ph = [], 0.0
        for i in range(n):
            x = i / n
            ph += 2 * math.pi * (180 + 900 * x * x) / SR
            out.append((math.sin(ph) * 0.7 + rnd.uniform(-0.3, 0.3)) * x)
        return out
    if nom == "boum":
        n = int(SR * 1.0)
        rnd = random.Random(9)
        out, ph = [], 0.0
        for i in range(n):
            t = i / SR
            ph += 2 * math.pi * (40 + 200 * math.exp(-t * 12)) / SR
            out.append(math.sin(ph) * math.exp(-t * 3) + rnd.uniform(-0.25, 0.25) * math.exp(-t * 8))
        return out
    if nom == "musique":                                       # une boucle motivante, 128 BPM, 8 mesures
        b = 60 / 128
        n = int(SR * b * 32)
        out = [0.0] * n
        rnd = random.Random(1)
        basses = [55, 55, 65.41, 49]
        accords = [(220, 261.6, 329.6), (220, 261.6, 329.6), (261.6, 329.6, 392), (196, 246.9, 293.7)]
        for k in range(32):
            o = int(k * b * SR)
            for i in range(int(0.22 * SR)):                    # grosse caisse
                t = i / SR
                if o + i < n:
                    out[o + i] += math.sin(2 * math.pi * (50 * t + 120 * (1 - math.exp(-t * 30)) / 30)) * math.exp(-t * 10) * 0.9
            oh = int((k + 0.5) * b * SR)
            for i in range(int(0.04 * SR)):                    # charleston
                if oh + i < n:
                    out[oh + i] += rnd.uniform(-1, 1) * math.exp(-i / SR * 90) * 0.18
            f = basses[(k // 8) % 4]
            for i in range(int(b * 0.9 * SR)):                 # basse
                t = i / SR
                if o + i < n:
                    out[o + i] += (1 if math.sin(2 * math.pi * f * t) > 0 else -1) * math.exp(-t * 3) * 0.12
            if k % 2 == 1:                                     # petit accord sur les contretemps
                ac = accords[(k // 8) % 4]
                for i in range(int(b * 0.35 * SR)):
                    t = i / SR
                    if o + i < n:
                        out[o + i] += sum(math.sin(2 * math.pi * fq * 2 * t) for fq in ac) * math.exp(-t * 9) * 0.05
        return out
    return ton(800, 0.05, 40)


def chemin_son(nom):
    if nom == "musique":                                   # le morceau électro (sport_musique.py), fait une seule fois
        import sport_musique
        p = os.path.join(_cache(), "musique-house1.wav")
        if not os.path.exists(p):
            tmp = p + ".part.wav"
            sport_musique.ecrire(tmp)
            os.replace(tmp, p)
        return p
    p = os.path.join(_cache(), nom + ".wav")
    if not os.path.exists(p):
        _ecrire(p, _son(nom), 0.5 if nom == "musique" else 0.6)
    return p


def _essai(fn, *a):
    try:
        return fn(*a)
    except Exception:
        return None


def jouer(comp, nom, volume=0.7):
    """Joue un son sans bloquer (renvoie le processus, pour pouvoir l'arrêter). Rien si Viki est muette."""
    try:
        cfg = getattr(comp, "cfg", {}) or {}
        if not cfg.get("sons_jeux", True) or (hasattr(comp, "is_muted") and comp.is_muted()):
            return None
        p = chemin_son(nom)
        if IS_WIN:
            import winsound
            winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            return None
        cmd = comp._play_cmd(p) if getattr(comp, "player_cmd", None) else None
        if not cmd:
            return None
        v = max(0.03, min(1.0, float(cfg.get("volume", 0.35)) * volume))
        if cmd[0] == "pw-play":
            cmd[2] = f"{v:.2f}"
        elif cmd[0] == "paplay":
            cmd[1] = f"--volume={int(v * 65536)}"
        return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        return None


# ================================================================== le coach dessiné
class _FauxComp:
    """Ce que le dessin lit sur Viki (émotions, parole…) : ici, c'est la scène qui décide."""
    def __init__(self):
        self.cfg = {"mood": 70}
        self.sleeping = False
        self.happy_until = self.surprise_until = self.sad_until = self.angry_until = self.blush_until = self.dizzy_until = 0
        self.react, self.music_playing, self.walk, self.outfit = None, False, None, None
        self.last_interaction = 1e12
        self.parle_jusqua = 0

    def _talking(self, now):
        return now < self.parle_jusqua

    def _mouth_open(self, now):
        return 0.5 + 0.5 * math.sin(now * 19)

    def geometry(self):
        raise AttributeError


class Coach:
    def __init__(self, dessin):
        import perso_dessine as PD
        self.PD = PD
        self.c = _FauxComp()
        self.r = PD.Rendu(self.c, "", {"dessin": dessin, "name": dessin}, choix_arme=lambda _n: "")
        self.d = self.r.d
        self.exo, self.t_exo, self.x = None, 0.0, 0.0
        self.content = False
        self.dessin = dessin
        self.miroir = False
        self.halteres = False
        orig = self.d.ajuster_pose

        def aj(c, visage, e, t):
            orig(c, visage, e, t)
            p, self.x, _n = pose(self.exo, self.t_exo)
            c.update(p)
            if self.exo:
                visage.update(bouche="grand" if self.x > 0.7 else "sourire", sueur=self.x > 0.5)
            elif self.content:
                c.update({"bg": 150, "cg": 10, "bd": -150, "cd": -10})
                visage.update(yeux="joie", bouche="grand")
        self.d.ajuster_pose = aj

    def de_profil(self):
        return bool(self.exo) and EXOS[self.exo].get("vue") == "profil"

    def dessiner_profil(self, p, cx, bas, h, lieu):
        import sport_profil as SPR
        E = EXOS[self.exo]
        if self.exo in ("planche", "planche_cote"):
            x = 0.5 + 0.5 * math.sin(self.t_exo * 1.5)
        elif E.get("duree"):
            per = periode(self.exo)
            x = (self.t_exo % per) / per
        else:
            x, _n = _tempo(self.t_exo, *E["tempo"])
        self.x = x
        couche = self.exo in ("pont", "planche", "pompe", "pompe_genoux", "couche", "rowing", "pompe_inclinee", "crunch_inverse",
                              "crunch_croise", "mountain", "planche_cote", "hip_thrust", "couche_sol")
        k = h / (1250 if not couche else 1180)
        dx = 60 * k if self.exo in ("pompe", "pompe_genoux", "planche", "pompe_inclinee", "mountain", "planche_cote") else 0
        SPR.dessiner_exo(p, self.dessin, self.exo, x, cx + (-dx if self.miroir else dx), bas - 28, k, lieu, self.miroir,
                         effort=0.3 if self.exo in ("planche", "planche_cote") else None, halteres=self.halteres)

    def dessiner(self, p, now, cx, bas, h, tenue="", lieu="maison"):
        if self.de_profil():
            self.dessiner_profil(p, cx, bas, h, lieu)
            return None
        self.c.outfit = {"_slug": tenue} if tenue else None
        pm = self.r.frame(now, int(h * self.PD.L / self.PD.H), h, 1.0)
        x0, y0 = cx - pm.width() / 2, bas - pm.height()
        s = pm.height() / self.PD.H
        k = s / 0.6

        def E(q):
            return QPointF(x0 + ((q.x() - self.PD.L / 2) * 0.9 + self.PD.L / 2) * s, y0 + ((q.y() - self.PD.H) * 0.9 + self.PD.H) * s)
        A = self.d.articulations()
        mat = EXOS[self.exo]["materiel"] if self.exo else ""
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawEllipse(QPointF(cx, E(QPointF(300, SOL + 15)).y()), 130 * k, 18 * k)
        _meubles(p, mat, A, E, k)
        p.drawPixmap(QRectF(x0, y0, pm.width(), pm.height()), pm, QRectF(pm.rect()))
        _objets(p, mat, A, E, k)
        return A, E, k


def _meubles(p, mat, A, E, k):
    b = E(A["bassin"])
    sol = E(QPointF(300, SOL + 20)).y()
    assise = E(QPointF(300, 880 + 150 + 20)).y()
    if "chaise" in mat:
        p.setPen(QPen(QColor("#3a2416"), 3 * k))
        p.setBrush(QColor("#9a6a3e"))
        p.drawRoundedRect(QRectF(b.x() - 90 * k, assise - 230 * k, 180 * k, 150 * k), 12 * k, 12 * k)
        p.setBrush(QColor("#7a5030"))
        for dx in (-80, 70):
            p.drawRect(QRectF(b.x() + dx * k, assise - 90 * k, 12 * k, 100 * k))
        p.setBrush(QColor("#b07a48"))
        p.drawRoundedRect(QRectF(b.x() - 110 * k, assise - 8 * k, 220 * k, 26 * k), 8 * k, 8 * k)
        p.setBrush(QColor("#7a5030"))
        for dx in (-100, 88):
            p.drawRect(QRectF(b.x() + dx * k, assise + 18 * k, 12 * k, sol - assise - 18 * k))
    if "banc" in mat:
        p.setPen(QPen(QColor("#111"), 3 * k))
        p.setBrush(QColor("#2b2b33"))
        p.drawRect(QRectF(b.x() - 14 * k, assise - 260 * k, 28 * k, 260 * k))
        p.setBrush(QColor("#d7263d"))
        p.drawRoundedRect(QRectF(b.x() - 70 * k, assise - 300 * k, 140 * k, 190 * k), 16 * k, 16 * k)
        p.drawRoundedRect(QRectF(b.x() - 150 * k, assise - 10 * k, 300 * k, 34 * k), 12 * k, 12 * k)
        p.setBrush(QColor("#3a3e4c"))
        p.drawRect(QRectF(b.x() - 12 * k, assise + 24 * k, 24 * k, sol - assise - 24 * k))
        p.drawRoundedRect(QRectF(b.x() - 110 * k, sol - 14 * k, 220 * k, 16 * k), 6, 6)


def _objets(p, mat, A, E, k):
    mg, md = E(A["main_g"]), E(A["main_d"])
    if "halteres" in mat:
        for q in (mg, md):
            p.save()
            p.translate(q)
            p.setPen(QPen(QColor("#111"), 2.5))
            p.setBrush(QColor("#555b66"))
            p.drawRoundedRect(QRectF(-24 * k, -5 * k, 48 * k, 10 * k), 4, 4)
            p.setBrush(QColor("#2fb8ff"))
            for sg in (-1, 1):
                p.drawRoundedRect(QRectF(sg * 24 * k - 9 * k, -16 * k, 18 * k, 32 * k), 5, 5)
            p.restore()
    if "bouteilles" in mat:
        for q in (mg, md):
            p.save()
            p.translate(q)
            p.setPen(QPen(QColor("#1a4a6a"), 2.5))
            p.setBrush(QColor(159, 224, 255, 210))
            p.drawRoundedRect(QRectF(-13 * k, -40 * k, 26 * k, 70 * k), 9 * k, 9 * k)
            p.setBrush(QColor("#2f7fd0"))
            p.drawRect(QRectF(-7 * k, -50 * k, 14 * k, 12 * k))
            p.restore()
    if "kettlebell" in mat:
        c = QPointF((mg.x() + md.x()) / 2, (mg.y() + md.y()) / 2 + 30 * k)
        p.setPen(QPen(QColor("#111"), 9 * k))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(c.x() - 26 * k, c.y() - 58 * k, 52 * k, 56 * k), 0, 180 * 16)
        p.setPen(QPen(QColor("#111"), 3))
        p.setBrush(QColor("#3a3e4c"))
        p.drawEllipse(c, 44 * k, 40 * k)


# ================================================================== le décor
def _police(px, gras=True):
    f = QFont()
    f.setFamilies(["Inter Display", "Inter", "Noto Sans", "DejaVu Sans", "Segoe UI", "Arial"])
    f.setPixelSize(max(1, int(px)))
    f.setWeight(QFont.Weight.Black if gras else QFont.Weight.Bold)
    return f


def texte(p, s, x, y, px, col="#ffffff", contour="#1a0826", align="l", alpha=1.0, gras=True, ep=None):
    f = _police(px, gras)
    tw = QFontMetricsF(f).horizontalAdvance(s)
    if align == "c":
        x -= tw / 2
    elif align == "r":
        x -= tw
    path = QPainterPath()
    path.addText(QPointF(x, y), f, s)
    p.save()
    p.setOpacity(max(0.0, min(1.0, alpha)))
    if contour:
        p.setPen(QPen(QColor(contour), ep or max(3, px * 0.12), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QColor(contour))
        p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(col))
    p.drawPath(path)
    p.restore()
    return tw


def decor_salle(p, t):
    g = QLinearGradient(0, 0, 0, H0)
    g.setColorAt(0, QColor("#1b1d26"))
    g.setColorAt(1, QColor("#2a2d3a"))
    p.fillRect(QRectF(0, 0, W0, H0), QBrush(g))
    p.setPen(QPen(QColor(255, 255, 255, 14), 2))
    for x in range(0, W0, 160):
        p.drawLine(x, 0, x, 520)
    p.fillRect(QRectF(0, 140, W0, 230), QColor(120, 160, 220, 22))
    p.setPen(QPen(QColor(200, 220, 255, 40), 3))
    p.drawRect(QRectF(0, 140, W0, 230))
    for i in range(4):
        p.setPen(QPen(QColor(255, 255, 255, 18), 18))
        p.drawLine(160 + i * 300, 360, 260 + i * 300, 150)
    glow = 0.85 + 0.15 * math.sin(t * 5)
    texte(p, "VIKI GYM", 640, 110, 50, col="#ffd04a", contour=QColor(255, 170, 20, int(120 * glow)).name(QColor.NameFormat.HexArgb))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#3a3e4c"))
    p.drawRoundedRect(QRectF(40, 410, 300, 22), 6, 6)
    p.drawRoundedRect(QRectF(40, 470, 300, 22), 6, 6)
    cols = ["#2fb8ff", "#ff5fa8", "#ffd36a", "#7be27b", "#b9a7ff"]
    for row, y in enumerate((398, 458)):
        for i in range(5):
            p.setPen(QPen(QColor("#111"), 2))
            p.setBrush(QColor(cols[(i + row) % 5]))
            p.drawEllipse(QPointF(70 + i * 58, y), 15 + row * 3, 15 + row * 3)
    # kettlebells et tapis à droite
    for i, col in enumerate(("#d7263d", "#3a3e4c", "#2fb8ff")):
        cx = 1010 + i * 70
        p.setPen(QPen(QColor("#111"), 6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(cx - 16, 470, 32, 34), 0, 180 * 16)
        p.setPen(QPen(QColor("#111"), 2))
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(cx, 512), 26, 24)
    g2 = QLinearGradient(0, 520, 0, H0)
    g2.setColorAt(0, QColor("#30333f"))
    g2.setColorAt(1, QColor("#17181f"))
    p.fillRect(QRectF(0, 530, W0, H0 - 530), QBrush(g2))
    p.setPen(QPen(QColor(255, 255, 255, 18), 2))
    for x in range(-400, W0 + 400, 120):
        p.drawLine(QPointF(W0 / 2 + (x - W0 / 2) * 0.55, 530), QPointF(x, H0))


def decor_maison(p, t):
    p.fillRect(QRectF(0, 0, W0, H0), QColor("#f3d9c4"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#ecc9ad"))
    for x in range(0, W0, 46):
        p.drawRect(QRectF(x, 0, 18, 540))
    g = QLinearGradient(0, 80, 0, 380)
    g.setColorAt(0, QColor("#8fd3ff"))
    g.setColorAt(1, QColor("#ffe7c2"))
    p.setPen(QPen(QColor("#ffffff"), 14))
    p.setBrush(QBrush(g))
    p.drawRect(QRectF(860, 90, 300, 280))
    p.setPen(QPen(QColor("#ffffff"), 8))
    p.drawLine(1010, 90, 1010, 370)
    p.drawLine(860, 230, 1160, 230)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 200))
    p.drawEllipse(QPointF(900 + (t * 8) % 260, 150), 34, 14)
    p.setBrush(QColor("#c46a3c"))
    p.drawRoundedRect(QRectF(80, 440, 90, 90), 12, 12)
    p.setBrush(QColor("#3f9a52"))
    for a in range(-60, 70, 24):
        p.save()
        p.translate(125, 440)
        p.rotate(a + 4 * math.sin(t * 1.5 + a))
        p.drawEllipse(QRectF(-14, -150, 28, 150))
        p.restore()
    p.setPen(QPen(QColor("#5b3a6e"), 3))
    p.setBrush(QColor("#8a5fa8"))
    p.drawRoundedRect(QRectF(220, 380, 360, 150), 30, 30)
    p.setBrush(QColor("#9d74bb"))
    p.drawRoundedRect(QRectF(250, 420, 140, 70), 18, 18)
    p.drawRoundedRect(QRectF(410, 420, 140, 70), 18, 18)
    pul = 1 + 0.08 * math.exp(-((t * 128 / 60) % 1) * 8)
    p.setPen(QPen(QColor("#111"), 3))
    p.setBrush(QColor("#2b2b33"))
    p.drawRoundedRect(QRectF(1150, 430, 70, 100), 10, 10)
    p.setBrush(QColor("#555b66"))
    p.drawEllipse(QPointF(1185, 495), 22 * pul, 22 * pul)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#c99263"))
    p.drawRect(QRectF(0, 530, W0, H0 - 530))
    p.setPen(QPen(QColor(120, 70, 40, 80), 2))
    for y in range(545, H0, 30):
        p.drawLine(0, y, W0, y)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#40c4b0"))
    p.drawRoundedRect(QRectF(W0 / 2 - 230, 610, 460, 80), 30, 30)


def aura(p, t, cx, bas, haut, a):
    if a < 0.02:
        return
    rnd = random.Random(int(t * 14))
    for col, k in ((QColor(90, 120, 255, int(80 * a)), 1.0), (QColor(120, 230, 255, int(120 * a)), 0.75),
                   (QColor(235, 250, 255, int(160 * a)), 0.5)):
        pts = []
        for i in range(24):
            ang = math.pi * 2 * i / 24
            r = 1.0 + (0.22 * rnd.random() if math.sin(ang) < 0 else 0.05 * rnd.random())
            x = cx + math.cos(ang) * (150 + 50 * a) * k * r
            y = (haut + bas) / 2 + math.sin(ang) * (bas - haut) / 2 * 1.08 * k * r
            if math.sin(ang) < -0.3:
                y -= (40 + 110 * rnd.random()) * a * k
            pts.append(QPointF(x, y))
        path = QPainterPath(pts[0])
        for i in range(len(pts)):
            a1, a2 = pts[i], pts[(i + 1) % len(pts)]
            path.quadTo(a1, QPointF((a1.x() + a2.x()) / 2, (a1.y() + a2.y()) / 2))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawPath(path)
    if a > 0.6:
        p.setPen(QPen(QColor(220, 250, 255, 230), 4))
        for j in range(4):
            x0, y0 = cx + rnd.uniform(-1, 1) * 200, rnd.uniform(haut, bas)
            q = [QPointF(x0, y0)]
            for s in range(4):
                q.append(QPointF(q[-1].x() + rnd.uniform(-26, 26), q[-1].y() + rnd.uniform(20, 46)))
            for u, v in zip(q, q[1:]):
                p.drawLine(u, v)


# ================================================================== la scène
class Scene(QWidget):
    """Le coach, le décor et les compteurs. C'est elle qui mène la séance (minuterie, répétitions, sons)."""

    def __init__(self, fen):
        super().__init__()
        self.fen = fen
        self.setMinimumSize(640, 360)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.coach = None
        self.chrono = False
        self.compte = 0.0
        self.lieu = "maison"
        self.horloge = 0.0             # temps de séance (s'arrête en pause)
        self._t_reel = time.monotonic()
        self.pause = False
        self.plan, self.i, self.t_etape = [], -1, 0.0
        self.reps, self.combo, self.xp, self.xp_seance, self.reps_total = 0, 0, 0, 0, 0
        self.pulse_t = -9
        self.bulle, self.bulle_t = "", -9
        self.fini = False
        self.a_aura, self.mode_bra = 0.0, False
        self.flash_t = -9
        self.tm = QTimer(self)
        self.tm.timeout.connect(self._tic)

    # --- conduite de la séance
    def demarrer(self, plan, coach, lieu, chrono=False, halteres=False):
        self.plan, self.coach, self.lieu = plan, coach, lieu
        self.chrono = chrono
        coach.halteres = halteres
        self.i, self.t_etape, self.horloge = -1, 0.0, 0.0
        self.reps = self.combo = self.xp_seance = self.reps_total = 0
        self.fini, self.mode_bra, self.a_aura = False, False, 0.0
        self.compte = 0.0                # le 3, 2, 1 se fait avant chaque exercice (dans suivant)
        self._dernier_bip = 4
        self._t_reel = time.monotonic()
        self.tm.start(33)
        self.suivant()
        self.dire(tr("Fais de la place autour de toi, un tapis si tu en as un"), 3)

    def etape(self):
        return self.plan[self.i] if 0 <= self.i < len(self.plan) else None

    def suivant(self):
        self.i += 1
        self.t_etape, self.reps, self.rep_vue = 0.0, 0, 0
        e = self.etape()
        if e is None:
            self.terminer()
            return
        typ, exo, n = e
        self.coach.exo = exo if typ != "repos" else None
        self.coach.t_exo = 0.0
        self.coach.miroir = False
        self.coach.content = False
        if typ == "repos":
            self.compte = 0.0
            self.dire(tr("Repos ! Respire, bois une gorgée d'eau."), 3)
            jouer(self.fen.comp, "fin")
        else:
            self.compte = 3.0                 # 3, 2, 1… avant chaque exercice, le temps de se mettre en place
            self._dernier_bip = 4
            self.dire(tr(EXOS[exo]["conseils"][0]), 4)
        self.fen.maj_boutons()

    def passer(self):
        self.combo = 0
        self.suivant()

    def terminer(self):
        self.fini, self.pause = True, False
        self.coach.exo, self.coach.content = None, True
        self.coach.c.react = ("salut", self._now())
        jouer(self.fen.comp, "bravo")
        self.dire(tr("Bravo ! Séance terminée, tu peux être fier de toi."), 6)
        self.fen.seance_finie(self)

    def dire(self, s, duree=3.0):
        self.bulle, self.bulle_t, self.bulle_d = s, self.horloge, duree
        self.coach.c.parle_jusqua = self._now() + min(1.6, duree * 0.5)

    def _now(self):
        return 100.0 + self.horloge

    def _tic(self):
        maint = time.monotonic()
        dt = min(0.1, maint - self._t_reel)
        self._t_reel = maint
        if not self.pause and not self.fini:
            self.horloge += dt
            if self.compte > 0:
                self.compte -= dt
                c = math.ceil(self.compte)
                if c < self._dernier_bip and c >= 1:
                    self._dernier_bip = c
                    jouer(self.fen.comp, "bip")
                if self.compte <= 0:
                    self.compte = 0.0
                    jouer(self.fen.comp, "go")
            else:
                self._avancer(dt)
        elif self.fini:
            self.horloge += dt
        self.update()

    def _avancer(self, dt):
        e = self.etape()
        if e is None:
            return
        typ, exo, n = e
        self.t_etape += dt
        if typ == "repos":
            if self.t_etape >= n:
                self.suivant()
            return
        self.coach.t_exo = self.t_etape
        E = EXOS[exo]
        if E.get("duree") or self.chrono:
            if E.get("cotes"):
                moitie = self.t_etape >= n / 2
                if moitie and not self.coach.miroir:
                    self.dire(tr("Change de côté !"), 2.5)
                    jouer(self.fen.comp, "sifflet", 0.4)
                self.coach.miroir = moitie
            if not E.get("duree"):                     # en circuit : on compte quand même les répétitions
                per = periode(exo)
                faites = int(max(0.0, self.t_etape - E["tempo"][0]) // per) + (1 if self.t_etape > E["tempo"][0] else 0)
                if faites > self.reps:
                    self.reps = faites
                    self.reps_total += 1
                    self.combo += 1
                    self.xp_seance += 10 if self.mode_bra else 5
                    self.pulse_t = self.horloge
                    jouer(self.fen.comp, "ding", 0.6)
            if self.t_etape >= n:
                jouer(self.fen.comp, "fin")
                self.suivant()
            return
        if E.get("cotes"):
            moitie = self.reps >= n // 2
            if moitie and not self.coach.miroir:
                self.dire(tr("Change de côté !"), 2.5)
                jouer(self.fen.comp, "sifflet", 0.4)
            self.coach.miroir = moitie
        per = periode(exo)
        faites = int((self.t_etape - E["tempo"][0] - E["tempo"][1] * 0.5) // per) + 1 if self.t_etape > E["tempo"][0] else 0
        if faites > self.reps:
            self.reps = min(faites, n)
            self.reps_total += 1
            self.combo += 1
            gain = 10 if self.mode_bra else 5
            self.xp_seance += gain
            self.pulse_t = self.horloge
            jouer(self.fen.comp, "ding", 0.6)
            reste = n - self.reps
            brasier = self.fen.coach_nom == "brasier"
            if brasier and not self.mode_bra and self.combo >= 30:
                self.mode_bra, self.flash_t = True, self.horloge
                jouer(self.fen.comp, "boum")
                self.dire(tr("MODE BRASIER ! Double XP jusqu'à la fin !"), 3)
            elif brasier and self.combo == 22:
                jouer(self.fen.comp, "charge", 0.5)
            elif reste == 2:
                self.dire(tr("Plus que deux !"), 2)
            elif reste == 0:
                self.dire(tr("Bien joué !"), 2)
            elif self.reps % 3 == 0:
                pool = ENCOURAGE_BRASIER if brasier and random.random() < 0.6 else ENCOURAGE
                if random.random() < 0.5:
                    self.dire(tr(random.choice(E["conseils"])), 3)
                else:
                    self.dire(tr(random.choice(pool)), 2.5)
        if self.reps >= n and (self.t_etape % per) < 0.2 + dt:
            self.suivant()

    # --- dessin
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#100c18"))
        s = min(self.width() / W0, self.height() / H0)
        p.translate((self.width() - W0 * s) / 2, (self.height() - H0 * s) / 2)
        p.scale(s, s)
        p.setClipRect(QRectF(0, 0, W0, H0))
        t = self.horloge
        try:
            self._dessiner(p, t)
        except Exception:
            pass
        p.end()

    def _dessiner(self, p, t):
        e = self.etape()
        brasier = self.fen.coach_nom == "brasier"
        cible = 0.0
        if brasier:
            cible = 1.0 if self.mode_bra else min(0.9, self.combo / 30.0) if self.combo >= 8 else 0.0
        self.a_aura += (cible - self.a_aura) * 0.05
        (decor_salle if self.lieu == "salle" else decor_maison)(p, t)
        if self.coach is None:
            return
        if brasier and self.a_aura > 0.02:
            p.fillRect(QRectF(0, 0, W0, H0), QColor(40, 70, 180, int(60 * self.a_aura)))
            aura(p, t, W0 / 2, 690, 120, self.a_aura)
        repos = bool(e) and e[0] == "repos" and not self.fini and self.compte <= 0
        self.coach.dessiner(p, self._now(), W0 * 0.3 if repos else W0 / 2, 692, 580, lieu=self.lieu)
        if repos:
            self._carte_suivante(p)
        # --- le haut : nom de l'exercice
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(HUD)
        p.drawRoundedRect(QRectF(24, 20, 560, 96), 22, 22)
        if self.compte > 0 and e and e[0] != "repos":
            titre, sous = tr(EXOS[e[1]]["nom"]), tr("Prépare-toi… ça commence dans") + f" {max(1, math.ceil(self.compte))}"
        elif self.compte > 0:
            titre, sous = tr("Prépare-toi…"), tr("Fais de la place autour de toi, un tapis si tu en as un")
        elif self.fini:
            titre, sous = tr("Séance terminée !"), ""
        elif e:
            typ, exo, n = e
            if typ == "repos":
                titre = tr("Repos")
                nxt = next((x for x in self.plan[self.i + 1:] if x[0] != "repos"), None)
                sous = tr("Ensuite :") + " " + tr(EXOS[nxt[1]]["nom"]) if nxt else ""
            else:
                titre = tr(EXOS[exo]["nom"])
                sous = {"echauffement": tr("Échauffement"), "calme": tr("Retour au calme")}.get(typ, "")
                if typ == "exo":
                    blocs, k = [], 0
                    for j, x in enumerate(self.plan):
                        if x[0] == "exo" and (not blocs or blocs[-1] != x[1]):
                            blocs.append(x[1])
                        if j == self.i:
                            k = len(blocs)
                    serie = 1
                    for y in reversed(self.plan[:self.i]):
                        if y[0] == "exo":
                            if y[1] != exo:
                                break
                            serie += 1
                    reste = 0
                    for y in self.plan[self.i + 1:]:
                        if y[0] == "exo":
                            if y[1] != exo:
                                break
                            reste += 1
                    sous = tr("Exercice") + f" {k}/{len(blocs)}"
                    if serie + reste > 1:
                        sous += " · " + tr("Série") + f" {serie}/{serie + reste}"
        else:
            titre, sous = "", ""
        mus = ""
        if e and not self.fini and e[0] != "repos" and e[1] in MUSCLES:
            mus = tr("Muscles :") + " " + tr(MUSCLES[e[1]])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(HUD)
            p.drawRoundedRect(QRectF(24, 108, 560, 34), 0, 0)
            p.drawRoundedRect(QRectF(24, 108, 560, 44), 22, 22)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(OR))
        p.drawRect(QRectF(24, 28, 6, 80))
        titre = titre.upper()
        texte(p, titre, 48, 72, 40 if len(titre) < 24 else 28, contour=None)
        if sous:
            texte(p, sous, 50, 102, 20, col="#cfd3ff", contour=None, gras=False)
        if mus:
            texte(p, mus, 50, 136, 18 if len(mus) < 52 else 16, col=OR, contour=None, gras=False)
        # barre de séance
        fait = max(0, self.i) / max(1, len(self.plan))
        p.setBrush(QColor(255, 255, 255, 40))
        p.drawRoundedRect(QRectF(24, H0 - 30, W0 - 48, 12), 6, 6)
        p.setBrush(QColor(OR))
        p.drawRoundedRect(QRectF(24, H0 - 30, (W0 - 48) * (1.0 if self.fini else fait), 12), 6, 6)
        # combo et XP
        p.setBrush(HUD)
        p.drawRoundedRect(QRectF(24, 164, 250, 60), 20, 20)
        texte(p, f"COMBO x{self.combo}", 44, 206, 30, col=OR, contour=None)
        p.drawRoundedRect(QRectF(24, 234, 250, 44), 16, 16)
        niv, dans, besoin = niveau_xp(self.fen.xp_total() + self.xp_seance)
        gx = QLinearGradient(34, 0, 264, 0)
        gx.setColorAt(0, QColor(OR))
        gx.setColorAt(1, QColor("#ffffff"))
        p.setBrush(gx)
        p.drawRoundedRect(QRectF(34, 246, 230 * dans / besoin, 20), 10, 10)
        texte(p, tr("NIVEAU") + f" {niv} · +{self.xp_seance} XP", 149, 262, 16, contour="#1a0826", align="c", gras=False, ep=4)
        # compteur à droite
        if e and self.compte <= 0 and not self.fini:
            typ, exo, n = e
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(HUD)
            if typ == "repos" or EXOS[exo].get("duree") or self.chrono:
                reste = max(0.0, n - self.t_etape)
                self._anneau(p, W0 - 140, 120, 90, reste / max(1, n), "#d8d4c8" if typ == "repos" else OR,
                             f"{int(math.ceil(reste))}", tr("secondes"))
            else:
                p.drawRoundedRect(QRectF(W0 - 280, 20, 256, 170), 26, 26)
                k = 1 + 0.25 * math.exp(-(self.horloge - self.pulse_t) * 8)
                texte(p, f"{self.reps}", W0 - 196, 140, 112 * k, col=OR, contour="#111111", align="c", ep=6)
                texte(p, f"/ {n}", W0 - 96, 140, 44, contour=None, align="c")
                texte(p, tr("RÉPÉTITIONS"), W0 - 152, 172, 18, col=GRIS, contour=None, align="c", gras=False)
                if t - self.pulse_t < 0.6:
                    texte(p, f"+{10 if self.mode_bra else 5} XP", W0 / 2 + 180, 300 - 90 * (t - self.pulse_t), 32,
                          col=OR2, alpha=1 - (t - self.pulse_t) / 0.6)
        # compte à rebours
        if self.compte > 0 and not self.fini:
            c = max(1, math.ceil(self.compte))
            frac = c - self.compte
            x_c = W0 / 2 if self.i < 0 else W0 - 250          # à côté du coach, pour qu'on voie sa position de départ
            texte(p, str(c), x_c, 470, 210 * (1 + 0.3 * (1 - frac)), col=OR, contour="#111111", align="c", ep=14,
                  alpha=0.95)
        # bulle du coach
        if self.bulle and self.horloge - self.bulle_t < self.bulle_d:
            a = min(1.0, (self.horloge - self.bulle_t) / 0.2, (self.bulle_d - (self.horloge - self.bulle_t)) / 0.3)
            self._bulle(p, 300, 250, self.bulle, a)
        # sécurité
        texte(p, tr("Douleur ? Arrête-toi : « J'ai mal » ci-dessous."), W0 - 30, H0 - 44, 15, col="#ffffff", contour="#1a0826",
              align="r", gras=False, ep=4)
        if self.mode_bra:
            texte(p, "MODE BRASIER", W0 / 2, 520, 70 * (1 + 0.05 * math.sin(t * 10)), col="#e6fbff", contour="#0b2a6b", align="c")
        if t - self.flash_t < 0.25:
            p.fillRect(QRectF(0, 0, W0, H0), QColor(220, 245, 255, int(200 * (1 - (t - self.flash_t) / 0.25))))
        if self.fini:
            texte(p, tr("BRAVO !"), W0 / 2, 330, 150, col=OR, contour="#1a0826", align="c", ep=14)
            rnd = random.Random(7)
            for i in range(70):
                x = rnd.uniform(0, W0)
                y = (rnd.uniform(-300, 0) + (t - getattr(self, "_t_fin", t)) * rnd.uniform(200, 450)) % (H0 + 300) - 100
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(rnd.choice([OR, OR2, "#ffffff", "#c9c5ba"])))
                p.drawRect(QRectF(x, y, 12, 18))
        if self.pause:
            p.fillRect(QRectF(0, 0, W0, H0), QColor(10, 8, 20, 150))
            texte(p, tr("PAUSE"), W0 / 2, H0 / 2 + 30, 110, align="c")

    def _carte_suivante(self, p):
        """Pendant le repos : l'exercice qui arrive, en boucle, avec sa dose, ses muscles et son conseil."""
        j = next((k for k in range(self.i + 1, len(self.plan)) if self.plan[k][0] != "repos"), None)
        if j is None:
            return
        typ, exo, n = self.plan[j]
        E = EXOS[exo]
        r = QRectF(W0 - 560, 226, 530, 424)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawRoundedRect(r.translated(4, 6), 24, 24)
        p.setBrush(QColor("#1a1b1f"))
        p.setPen(QPen(QColor(OR), 2))
        p.drawRoundedRect(r, 10, 10)
        p.setPen(Qt.PenStyle.NoPen)
        blocs, k, serie, total = [], 0, 1, 1
        for jj, x in enumerate(self.plan):
            if x[0] == "exo" and (not blocs or blocs[-1] != x[1]):
                blocs.append(x[1])
            if jj == j:
                k = len(blocs)
        for y in reversed(self.plan[:j]):
            if y[0] == "exo":
                if y[1] != exo:
                    break
                serie += 1
        total = serie
        for y in self.plan[j + 1:]:
            if y[0] == "exo":
                if y[1] != exo:
                    break
                total += 1
        haut = tr("ENSUITE")
        if typ == "exo":
            haut += " · " + tr("exercice") + f" {k}/{len(blocs)}"
            if total > 1:
                haut += " · " + tr("série") + f" {serie}/{total}"
        elif typ == "calme":
            haut += " · " + tr("retour au calme")
        texte(p, haut, r.left() + 22, r.top() + 38, 20, col=OR, contour=None)
        vr = QRectF(r.left() + 18, r.top() + 54, r.width() - 36, 232)
        path = QPainterPath()
        path.addRoundedRect(vr, 6, 6)
        p.save()
        p.setClipPath(path)
        if not hasattr(self, "_co_suivant"):
            self._co_suivant = {}
        co = None
        if E.get("vue") != "profil":
            co = self._co_suivant.get(exo) or Coach(self.coach.dessin)
            self._co_suivant[exo] = co
        try:
            dessiner_vignette(p, vr, exo, self.coach.dessin, self.lieu, self.horloge, self.coach.halteres, co=co)
        except Exception:
            pass
        p.restore()
        nom = tr(E["nom"])
        texte(p, nom.upper(), r.left() + 22, vr.bottom() + 42, 30 if len(nom) < 22 else 22, col=TEXTE, contour=None)
        if E.get("duree") or (self.chrono and typ == "exo"):
            dose = f"{n} " + tr("secondes")
        elif E.get("cotes") or E.get("alterne"):
            dose = f"{n // 2} " + tr("par côté")
        else:
            dose = f"{n} " + tr("répétitions")
        if E.get("cotes"):
            dose += " · " + tr("le coach change de côté à la moitié")
        texte(p, dose, r.left() + 22, vr.bottom() + 74, 18, col=OR, contour=None)
        texte(p, "💪 " + tr(MUSCLES.get(exo, "")), r.left() + 22, vr.bottom() + 102, 15, col=GRIS, contour=None,
              gras=False)
        texte(p, "✓ " + tr(E["conseils"][0]), r.left() + 22, vr.bottom() + 128, 15 if len(tr(E["conseils"][0])) < 58 else 12,
              col="#e8e4d8", contour=None, gras=False)

    def _anneau(self, p, cx, cy, r, frac, col, txt, sous):
        p.setPen(QPen(QColor(255, 255, 255, 40), 14))
        p.setBrush(HUD)
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(QPen(QColor(col), 14, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), 90 * 16, int(360 * 16 * frac))
        texte(p, txt, cx, cy + r * 0.28, r * 0.8, contour=None, align="c")
        texte(p, sous, cx, cy + r * 0.62, r * 0.22, col=GRIS, contour=None, align="c", gras=False)
        p.setPen(Qt.PenStyle.NoPen)

    def _bulle(self, p, x, y, s, a):
        f = _police(28, False)
        fm = QFontMetricsF(f)
        mots, lignes, cur = s.split(), [], ""
        for m in mots:
            if fm.horizontalAdvance((cur + " " + m).strip()) > 420:
                lignes.append(cur)
                cur = m
            else:
                cur = (cur + " " + m).strip()
        lignes.append(cur)
        w = max(fm.horizontalAdvance(l) for l in lignes) + 44
        h = 26 + 36 * len(lignes)
        y = y - h
        path = QPainterPath()
        path.addRoundedRect(QRectF(x, y, w, h), 22, 22)
        bec = QPainterPath()
        bec.moveTo(x + w - 70, y + h - 2)
        bec.lineTo(x + w - 20, y + h + 34)
        bec.lineTo(x + w - 30, y + h - 2)
        p.save()
        p.setOpacity(max(0.0, min(1.0, a)))
        p.setPen(QPen(QColor("#1a0826"), 4))
        p.setBrush(QColor("#ffffff"))
        p.drawPath(path.united(bec))
        p.restore()
        for i, l in enumerate(lignes):
            texte(p, l, x + 22, y + 46 + 36 * i, 28, col="#1a0826", contour=None, alpha=a, gras=False)


def niveau_xp(xp):
    """(niveau, xp dans ce niveau, xp à atteindre) : chaque niveau demande un peu plus que le précédent."""
    niv, besoin = 1, 200
    while xp >= besoin:
        xp -= besoin
        niv += 1
        besoin = int(besoin * 1.15)
    return niv, xp, besoin


# ================================================================== le thème « Champion » (acier et or)
OR, OR2, ACIER, ACIER2, BORD, TEXTE, GRIS = "#ffc21a", "#ffdb6e", "#1a1b1f", "#24262c", "#4a4a50", "#f6f3ea", "#a8a49a"
HUD = QColor(18, 19, 22, 215)


def biseau(p, r, fond, cut=12, bord=None):
    """Un rectangle aux coins coupés (le style du thème Champion)."""
    from PyQt6.QtGui import QPolygonF
    pts = [QPointF(r.left() + cut, r.top()), QPointF(r.right(), r.top()), QPointF(r.right() - cut, r.bottom()),
           QPointF(r.left(), r.bottom())]
    p.setPen(QPen(QColor(bord), 2) if bord else Qt.PenStyle.NoPen)
    p.setBrush(fond if isinstance(fond, (QColor, QLinearGradient)) else QColor(fond))
    p.drawPolygon(QPolygonF(pts))


def fond_champion(p, r):
    """L'arrière-plan des vignettes : acier sombre, sol, halo doré."""
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0, QColor("#2a2b30"))
    g.setColorAt(1, QColor("#16171a"))
    p.fillRect(r, g)
    p.fillRect(QRectF(r.left(), r.bottom() - r.height() * 0.15, r.width(), r.height() * 0.15), QColor("#3a3b40"))
    halo = QRadialGradient(r.center().x(), r.bottom() - r.height() * 0.22, r.width() * 0.42)
    c = QColor(OR)
    c.setAlpha(55)
    halo.setColorAt(0, c)
    c.setAlpha(0)
    halo.setColorAt(1, c)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(halo)
    p.drawEllipse(QPointF(r.center().x(), r.bottom() - r.height() * 0.22), r.width() * 0.42, r.height() * 0.4)


# ================================================================== la vignette d'un exercice (aperçu animé)
_COACHS_VIGNETTE = {}


def dessiner_vignette(p, r, exo, coach="viki", lieu="maison", t=0.0, halteres=False, fond=True, co=None):
    """Le coach qui fait l'exercice, en petit, dans le rectangle r (pour l'aperçu de la séance et le repos)."""
    E = EXOS[exo]
    p.save()
    p.setClipRect(r)
    if fond:
        fond_champion(p, r)
    sol = r.bottom() - r.height() * 0.1
    if E.get("vue") == "profil":
        import sport_profil as SPR
        per = periode(exo)
        if exo in ("planche", "planche_cote"):
            x = 0.5 + 0.5 * math.sin(t * 1.5)
        elif E.get("duree"):
            x = (t % per) / per
        else:
            x, _n = _tempo(t, *E["tempo"])
        couche = exo in ("pont", "planche", "pompe", "pompe_genoux", "couche", "rowing", "pompe_inclinee", "crunch_inverse",
                         "crunch_croise", "mountain", "planche_cote", "hip_thrust", "couche_sol")
        k = r.height() * (0.82 if couche else 0.78) / (700 if couche else 1050)
        k = min(k, r.width() * 0.8 / 1000)
        SPR.dessiner_exo(p, coach, exo, x, r.center().x() + (20 if couche else 0), sol, k, lieu, False,
                         effort=0.3 if exo in ("planche", "planche_cote") else None, halteres=halteres)
    else:
        if co is None:
            co = _COACHS_VIGNETTE.get(coach)
            if co is None:
                co = _COACHS_VIGNETTE[coach] = Coach(coach)
        co.exo, co.t_exo, co.halteres = exo, t, halteres
        co.dessiner(p, 100.0 + t, r.center().x(), sol + r.height() * 0.02, r.height() * 0.95, lieu=lieu)
    p.restore()


# ================================================================== la carte du corps (clic sur les zones)
class CarteCorps(QWidget):
    """Deux silhouettes (de face, de dos) : un clic sur une zone la sélectionne ou la retire."""
    COUL = {True: OR, False: "#3a3b40"}

    @staticmethod
    def c(hexc):
        """Les couleurs du thème Champion (le sport garde son propre thème)."""
        return QColor({"#26232d": ACIER, "#1a1424": "#0c0d0f", "#34303d": "#2a2b30", "#8f88a3": GRIS}.get(hexc, hexc))

    def __init__(self, fen, k=1.0):
        super().__init__()
        self.fen = fen
        self.k = k
        self.setFixedSize(int(300 * k), int(330 * k))
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setMouseTracking(True)
        self.survol = None
        self.formes = []

    def _zones(self):
        """[(clé, QPainterPath)] dans le repère du widget."""
        out = []

        def rr(x, y, w, h, r=10):
            q = QPainterPath()
            q.addRoundedRect(QRectF(x - w / 2, y - h / 2, w, h), r, r)
            return q

        def el(x, y, w, h):
            q = QPainterPath()
            q.addEllipse(QRectF(x - w / 2, y - h / 2, w, h))
            return q
        for cx, face in ((78, True), (222, False)):
            top = 10
            for sg in (-1, 1):
                out.append(("epaules", el(cx + sg * 41, top + 62, 28, 25)))
            if face:
                for sg in (-1, 1):
                    out.append(("pectoraux", rr(cx + sg * 17, top + 75, 32, 28, 9)))
                out.append(("abdos", rr(cx, top + 115, 38, 48, 8)))
            else:
                out.append(("dos", rr(cx, top + 88, 65, 60, 13)))
                out.append(("fessiers", rr(cx, top + 131, 60, 32, 13)))
            for sg in (-1, 1):
                out.append(("bras", rr(cx + sg * 49, top + 95, 19, 50, 9)))
                out.append(("jambes", rr(cx + sg * 19, top + 180, 28, 70, 12)))
                out.append(("jambes", rr(cx + sg * 19, top + 247, 22, 60, 10)))
        return out

    def zone_en(self, pos):
        pos = QPointF(pos.x() / self.k, pos.y() / self.k)
        for k, path in reversed(self._zones()):
            if path.contains(QPointF(pos)):
                return k
        return None

    def mouseMoveEvent(self, e):
        z = self.zone_en(e.position())
        if z != self.survol:
            self.survol = z
            self.setToolTip(tr(ZONES[z]) if z else "")
            self.update()

    def leaveEvent(self, _e):
        self.survol = None
        self.update()

    def mousePressEvent(self, e):
        z = self.zone_en(e.position())
        if z:
            self.fen.basculer_zone(z)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.c("#26232d"))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 16, 16)
        p.scale(self.k, self.k)
        sel = set(self.fen.zones)
        if "tout" in sel:
            sel = set(ZONES)
        for cx in (78, 222):
            top = 10
            p.setPen(QPen(self.c("#1a1424"), 2))
            p.setBrush(self.c("#34303d"))
            p.drawEllipse(QRectF(cx - 18, top, 36, 40))
            p.drawRoundedRect(QRectF(cx - 9, top + 38, 18, 14), 4, 4)
            p.drawRoundedRect(QRectF(cx - 38, top + 48, 76, 98), 20, 20)
            for sg in (-1, 1):
                p.drawRoundedRect(QRectF(cx + sg * 52 - 8, top + 118, 16, 46), 8, 8)
        for k, path in self._zones():
            c = self.c(self.COUL[k in sel])
            if k == self.survol:
                c = c.lighter(135)
            p.setPen(QPen(self.c("#1a1424"), 2))
            p.setBrush(c)
            p.drawPath(path)
        for cx, t in ((78, tr("DE FACE")), (222, tr("DE DOS"))):
            texte(p, t, cx, 322, 11, col=self.c("#8f88a3").name(), contour=None, align="c", gras=False)
        p.end()


# ================================================================== la carte d'un exercice dans l'aperçu
class CarteExo(QWidget):
    """Une carte de la séance proposée : le coach fait l'exercice en boucle, avec la dose, les muscles et le conseil."""

    def __init__(self, fen, num, exo, dose, coach, lieu, halteres=False):
        super().__init__()
        self.fen, self.num, self.exo, self.dose = fen, num, exo, dose
        self.coach, self.lieu, self.halteres = coach, lieu, halteres
        self.co = Coach(coach) if EXOS[exo].get("vue") != "profil" else None
        self.setMinimumSize(250, 330)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(410)
        self.decal = random.random() * 3

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(QPen(QColor(BORD), 1.5))
        p.setBrush(QColor("#202126"))
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 8, 8)
        vr = QRectF(10, 10, w - 20, h * 0.64)
        path = QPainterPath()
        path.addRoundedRect(vr, 6, 6)
        p.save()
        p.setClipPath(path)
        t = getattr(self.fen, "t_apercu", 0.0) + self.decal
        try:
            dessiner_vignette(p, vr, self.exo, self.coach, self.lieu, t, self.halteres, co=self.co)
        except Exception:
            pass
        p.restore()
        biseau(p, QRectF(vr.left(), vr.top() + 10, 56, 32), OR, 10)
        texte(p, f"#{self.num}", vr.left() + 27, vr.top() + 34, 19, col="#000000", contour=None, align="c")
        y = vr.bottom() + 30
        nom = tr(EXOS[self.exo]["nom"]).upper()
        texte(p, nom, 16, y, 18 if len(nom) < 26 else 14, col=TEXTE, contour=None)
        texte(p, self.dose.upper(), 16, y + 28, 18, col=OR, contour=None)
        texte(p, tr(MUSCLES.get(self.exo, "")), 16, y + 53, 13, col=GRIS, contour=None, gras=False)
        cons = QFontMetricsF(_police(13, False)).elidedText("✓ " + tr(EXOS[self.exo]["conseils"][0]),
                                                           Qt.TextElideMode.ElideRight, w - 32)
        texte(p, cons, 16, y + 77, 13, col="#e8e4d8", contour=None, gras=False)
        p.end()


# ================================================================== la fenêtre
CSS_SPORT = """
QPushButton#prog { background: #26232d; border: 1px solid #3a3644; border-radius: 12px; color: #ece9f2;
                   text-align: left; padding: 10px 12px; font-size: 14px; }
QPushButton#prog:hover { border-color: #ff5fa8; }
QPushButton#choix { background: #26232d; border: 1px solid #3a3644; border-radius: 10px; color: #ece9f2; padding: 8px 10px; }
QPushButton#choix:checked { background: #ff5fa8; border-color: #ff5fa8; color: white; font-weight: 700; }
QPushButton#ctrl { background: #26232d; border: 1px solid #3a3644; border-radius: 10px; color: #ece9f2; padding: 8px 14px; }
QLabel#titre { font-size: 19px; font-weight: 800; color: #ffffff; }
QLabel#titre2 { font-size: 21px; font-weight: 800; color: #ffffff; }
QFrame#panneau { background: #1f1d25; border: 1px solid #3a3644; border-radius: 18px; }
QLabel#bande { background: #2a2731; border-radius: 12px; padding: 10px 14px; font-size: 14px; }
QLabel#seance { background: #26232d; border: 1px solid #3a3644; border-radius: 12px; padding: 10px 12px; font-size: 13px; }
QLabel#recup { border: 1px solid #ffb340; border-radius: 10px; padding: 8px 10px; }
QPushButton#mal { background: #4a1f2a; border: 1px solid #ff4d5e; border-radius: 10px; color: #ffd6da; padding: 8px 14px; }
"""


CSS_CHAMPION = """
#cadre { background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #121316, stop:1 #24262c); border: 1px solid #4a4a50;
         border-radius: 10px; }
QLabel { color: #f6f3ea; background: transparent; }
QLabel#titre { font-size: 22px; font-weight: 900; color: #ffc21a; letter-spacing: 1px; }
QLabel#titre2 { font-size: 21px; font-weight: 900; color: #f6f3ea; letter-spacing: 1px; }
QLabel#desc { color: #a8a49a; font-size: 13px; }
QLabel#petit { color: #8a867c; font-size: 11px; }
QFrame#panneau { background: #1a1b1f; border: 1px solid #4a4a50; border-radius: 8px; }
QLabel#bande { background: #24262c; border-left: 4px solid #ffc21a; border-radius: 4px; padding: 10px 14px; font-size: 14px;
               color: #f6f3ea; }
QLabel#recup { background: #2e2810; border: 1px solid #ffc21a; border-radius: 4px; padding: 8px 10px; color: #ffe9a8; }
QPushButton#choix { background: transparent; border: 2px solid #4a4a50; border-radius: 3px; color: #f6f3ea;
                    padding: 8px 10px; font-weight: 700; }
QPushButton#choix:hover { border-color: #ffc21a; }
QPushButton#choix:checked { background: #ffc21a; border-color: #ffc21a; color: #111111; font-weight: 900; }
QPushButton#gros { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ffdb6e, stop:1 #ffc21a); color: #111111;
                   border: none; border-radius: 3px; font-size: 18px; font-weight: 900; padding: 10px 18px; }
QPushButton#gros:hover { background: #ffe08a; }
QPushButton#ctrl { background: #24262c; border: 2px solid #4a4a50; border-radius: 3px; color: #f6f3ea; padding: 8px 14px;
                   font-weight: 700; }
QPushButton#ctrl:hover, QPushButton#ctrl:checked { border-color: #ffc21a; }
QPushButton#mal { background: #3a1416; border: 2px solid #ff4d5e; border-radius: 3px; color: #ffd6da; padding: 8px 14px;
                  font-weight: 700; }
QPushButton#x { color: #a8a49a; } QPushButton#x:hover { color: #ffc21a; }
QPushButton#onglet { background: #24262c; border: 2px solid #4a4a50; border-radius: 3px; color: #f6f3ea; padding: 6px 16px;
                     font-weight: 900; font-size: 14px; }
QPushButton#onglet:hover { border-color: #ffc21a; }
QPushButton#onglet:checked { background: #ffc21a; border-color: #ffc21a; color: #111111; }
QLabel#slogan { color: #f6f3ea; font-size: 20px; font-weight: 900; letter-spacing: 1px; }
QScrollArea { background: transparent; border: none; }
QWidget#fond { background: transparent; }
QScrollBar:vertical { width: 8px; background: transparent; }
QScrollBar::handle:vertical { background: #4a4a50; border-radius: 3px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #ffc21a; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QToolTip { background: #1a1b1f; color: #f6f3ea; border: 1px solid #ffc21a; }
"""


class SportWin(_Fenetre):
    def __init__(self, comp):
        super().__init__(comp, "💪 " + tr("Sport"), 980, 700)
        self.CSS_TOTAL = self.styleSheet() + CSS_SPORT + CSS_CHAMPION
        self.setStyleSheet(self.CSS_TOTAL)
        self.titre.setText("💪 " + tr("SPORT"))
        self.onglet = "seance"                             # 🏋️ séance · 📅 calendrier · 🥗 recettes
        self.b_onglets = {}
        self.extra_top.addSpacing(24)
        for k, lab in (("seance", "🏋️  " + tr("SÉANCE")), ("calendrier", "📅  " + tr("CALENDRIER")),
                       ("recettes", "🥗  " + tr("RECETTES"))):
            b = QPushButton(lab)
            b.setObjectName("onglet")
            b.setCheckable(True)
            b.setChecked(k == "seance")
            b.setMinimumHeight(38)
            b.setMinimumWidth(170)
            b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            b.clicked.connect(lambda _c=False, k=k: self.afficher_onglet(k))
            self.extra_top.addWidget(b)
            self.b_onglets[k] = b
        self.extra_top.addStretch()
        sl = QLabel(tr("TA MEILLEURE VERSION"))
        sl.setObjectName("slogan")
        self.extra_top.addWidget(sl)
        self.extra_top.addSpacing(18)
        self._marquer()
        self.setMinimumSize(720, 560)
        self.cfg = comp.cfg
        self.coach_nom = self.cfg.get("sport_coach", "viki")
        self.lieu = self.cfg.get("sport_lieu", "maison")
        self.niveau = self.cfg.get("sport_niveau", "normal")
        self.zones = [z for z in self.cfg.get("sport_zones", ["tout"]) if z in ZONES] or ["tout"]
        self.minutes = int(self.cfg.get("sport_minutes", 20))
        self.halteres = bool(self.cfg.get("sport_halteres", False))
        self.format = self.cfg.get("sport_format", "series")
        self.graine = random.randrange(1 << 30)          # change à chaque ouverture et avec « Autre séance »
        self.zone = QVBoxLayout()
        self.lay.addLayout(self.zone, 1)
        self.scene = None
        self.musique = None
        self.t_mus = QTimer(self)
        self.t_mus.timeout.connect(self._boucle_musique)
        self.prog = None
        import threading                                  # la musique se fabrique en fond (quelques secondes, une fois)
        threading.Thread(target=lambda: _essai(chemin_son, "musique"), daemon=True).start()

    def xp_total(self):
        return int(self.cfg.get("sport_xp", 0))

    # --- accueil : les zones à travailler, où, coach, niveau, durée, puis la séance proposée
    def _marquer(self):
        """Le sport garde son thème Champion : le thème de Viki ne repeint pas ses couleurs."""
        try:
            for w in [self] + self.findChildren(QWidget):
                w.setProperty("sans_theme", True)
        except Exception:
            pass

    def montrer(self):
        self.setProperty("theme_fait", None)
        self.setStyleSheet(self.CSS_TOTAL)
        self._marquer()
        super().montrer()
        try:                                              # en grand, pour que tout le monde voie
            ecr = (self.screen() or QApplication.primaryScreen()).availableGeometry()
            if self.width() < ecr.width() * 0.8:
                self.setGeometry(ecr.adjusted(16, 16, -16, -16))
                self.remplir()                            # la disposition suit la nouvelle taille
        except Exception:
            pass

    def afficher_onglet(self, k, recette=None):
        if self.scene is not None:
            return
        self.onglet = k
        for k2, b in self.b_onglets.items():
            b.setChecked(k2 == k)
            b.show()
        if k == "seance":
            self.remplir()
            return
        if hasattr(self, "t_anim"):
            self.t_anim.stop()
        self.cartes_exo = []
        _vider(self.zone)
        if k == "calendrier":
            import sport_calendrier as SC
            self.page = SC.PageCalendrier(self)
        else:
            import sport_recettes as SR
            self.page = SR.PageRecettes(self, recette)
        self.zone.addWidget(self.page, 1)
        self._marquer()

    def remplir(self):
        if self.scene is not None:
            return
        if getattr(self, "onglet", "seance") != "seance":
            return self.afficher_onglet(self.onglet)
        for b in getattr(self, "b_onglets", {}).values():
            b.show()
        _vider(self.zone)
        log = self.cfg.get("sport_log", [])
        niv, _dans, _besoin = niveau_xp(self.xp_total())
        corps = QHBoxLayout()
        corps.setSpacing(16)
        self.zone.addLayout(corps, 1)
        # ---- à gauche : tes choix
        gauche = QFrame()
        gauche.setObjectName("panneau")
        gauche.setFixedWidth(max(470, min(600, int(self.width() * 0.3))))
        gd = QScrollArea()
        gd.setWidgetResizable(True)
        gd.setFrameShape(QFrame.Shape.NoFrame)
        gd.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        pg = QWidget()
        pg.setObjectName("fond")
        G = QVBoxLayout(pg)
        G.setContentsMargins(16, 14, 16, 14)
        G.setSpacing(10)
        gd.setWidget(pg)
        lg = QVBoxLayout(gauche)
        lg.setContentsMargins(0, 0, 0, 0)
        lg.addWidget(gd)
        corps.addWidget(gauche)
        t = QLabel("1 · " + tr("Que veux-tu travailler ?").upper())
        t.setObjectName("titre2")
        G.addWidget(t)
        self.carte = CarteCorps(self, k=min(1.45, (gauche.width() - 40) / 300))
        G.addWidget(self.carte, 0, Qt.AlignmentFlag.AlignHCenter)
        puces = QGridLayout()
        puces.setSpacing(6)
        self.b_zones = {}
        for i, (k, nom) in enumerate(ZONES.items()):
            b = QPushButton(tr(nom).upper().replace("&", "&&"))
            b.setMinimumHeight(b.fontMetrics().height() + 20)
            b.setObjectName("choix")
            b.setCheckable(True)
            b.setChecked(k in self.zones)
            b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            b.clicked.connect(lambda _c=False, k=k: self.basculer_zone(k))
            puces.addWidget(b, i // 3, i % 3)
            self.b_zones[k] = b
        G.addLayout(puces)
        t2 = QLabel("2 · " + tr("Comment ?").upper())
        t2.setObjectName("titre2")
        G.addWidget(t2)
        g = QGridLayout()
        g.setHorizontalSpacing(6)
        g.setVerticalSpacing(6)
        self._groupe(g, 0, tr("Où ?"), [("maison", "🏠 " + tr("Maison")), ("salle", "🏋️ " + tr("Salle"))],
                     self.lieu, self._set_lieu)
        self._groupe(g, 1, tr("Coach"), [("viki", "💜 Viki"), ("brasier", "🔥 Brasier")], self.coach_nom, self._set_coach)
        self._groupe(g, 2, tr("Niveau"), [("doux", tr("Débutant")), ("normal", tr("Normal")), ("costaud", tr("Confirmé"))],
                     self.niveau, self._set_niveau)
        self._groupe(g, 3, tr("Durée"), [(10, "10 min"), (20, "20 min"), (30, "30 min")], self.minutes, self._set_minutes)
        self._groupe(g, 4, tr("Format"), [("series", tr("Séries")), ("circuit", "⏱ " + tr("Circuit"))], self.format,
                     self._set_format)
        if self.lieu == "maison":
            self._groupe(g, 5, tr("Matériel"), [(False, tr("Sans haltères")), (True, "🏋️ " + tr("Haltères"))],
                         self.halteres, self._set_halteres)
        G.addLayout(g)
        G.addStretch()
        # ---- à droite : ta séance
        droite = QFrame()
        droite.setObjectName("panneau")
        corps.addWidget(droite, 1)
        dv = QVBoxLayout(droite)
        dv.setContentsMargins(18, 14, 18, 14)
        dv.setSpacing(10)
        haut = QHBoxLayout()
        tt = QVBoxLayout()
        t3 = QLabel("3 · " + tr("Ta séance").upper())
        t3.setObjectName("titre2")
        tt.addWidget(t3)
        self.l_resume = QLabel()
        self.l_resume.setObjectName("desc")
        tt.addWidget(self.l_resume)
        haut.addLayout(tt, 1)
        st = QLabel(f"{tr('Niveau')} {niv} · {len(log)} " + tr("séance(s)"))
        st.setObjectName("petit")
        haut.addWidget(st, 0, Qt.AlignmentFlag.AlignTop)
        autre = QPushButton("🔀  " + tr("Autre séance").upper())
        autre.setObjectName("choix")
        autre.setMinimumHeight(52)
        autre.setToolTip(tr("Tire d'autres exercices pour les mêmes zones"))
        autre.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        autre.clicked.connect(self.autre_seance)
        haut.addWidget(autre)
        go = QPushButton("▶  " + tr("C'est parti !").upper())
        go.setObjectName("gros")
        go.setMinimumHeight(52)
        go.setMinimumWidth(220)
        go.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        go.clicked.connect(self.lancer_zones)
        haut.addWidget(go)
        dv.addLayout(haut)
        self.l_recup = QLabel()
        self.l_recup.setObjectName("recup")
        self.l_recup.setWordWrap(True)
        dv.addWidget(self.l_recup)
        dd = QScrollArea()
        dd.setWidgetResizable(True)
        dd.setFrameShape(QFrame.Shape.NoFrame)
        dd.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        pd = QWidget()
        pd.setObjectName("fond")
        self.v_seance = QVBoxLayout(pd)
        self.v_seance.setContentsMargins(0, 0, 6, 0)
        self.v_seance.setSpacing(10)
        dd.setWidget(pd)
        dv.addWidget(dd, 1)
        a = QLabel(tr("Chaque séance commence par un échauffement et finit par des étirements. Bois de l'eau, garde "
                      "le dos droit, et si ça fait mal (pas juste « dur »), arrête-toi. En cas de problème de santé, "
                      "demande d'abord l'avis d'un médecin.") + " " +
                   tr("Repères : ACSM et NHS (2 séances de renforcement par semaine, 48 h de repos pour un même muscle)."))
        a.setObjectName("petit")
        a.setWordWrap(True)
        dv.addWidget(a)
        if not hasattr(self, "t_anim"):
            self.t_anim = QTimer(self)
            self.t_anim.timeout.connect(self._animer_apercu)
            self.t0_apercu = time.monotonic()
        self.t_anim.start(40)
        self.maj_apercu()
        self._marquer()

    def _animer_apercu(self):
        if self.scene is not None or not self.isVisible():
            return
        self.t_apercu = time.monotonic() - self.t0_apercu
        for c in getattr(self, "cartes_exo", []):
            try:
                c.update()
            except RuntimeError:
                pass

    def hideEvent(self, e):
        if hasattr(self, "t_anim"):
            self.t_anim.stop()
        super().hideEvent(e)

    def showEvent(self, e):
        if hasattr(self, "t_anim") and self.scene is None:
            self.t_anim.start(40)
        super().showEvent(e)

    def basculer_zone(self, k):
        z = [x for x in self.zones if x != "tout"]
        if k == "tout":
            z = ["tout"]
        elif k in z:
            z.remove(k)
        else:
            z.append(k)
        self.zones = z or ["tout"]
        self.cfg["sport_zones"] = self.zones
        self._sauver()
        for k2, b in getattr(self, "b_zones", {}).items():
            b.setChecked(k2 in self.zones)
        if getattr(self, "carte", None):
            self.carte.update()
        self.maj_apercu()

    def _params(self):
        log = self.cfg.get("sport_log", [])
        eviter = log[-1].get("exos", []) if log else []
        return dict(halteres=self.halteres and self.lieu == "maison", graine=self.graine, eviter=eviter, format=self.format)

    def autre_seance(self):
        self.graine = random.randrange(1 << 30)
        self.maj_apercu()

    def _dose(self, e, series, n, repos, chrono):
        E = EXOS[e]
        if chrono:
            return f"{n} s " + tr("d'effort") + f" · {repos} s " + tr("de repos")
        if E.get("duree") and E.get("cotes"):
            dose = f"{series} × {n // 2} s " + tr("par côté")
        elif E.get("duree"):
            dose = f"{series} × {n} s"
        elif E.get("cotes") or E.get("alterne"):
            dose = f"{series} × {n // 2} " + tr("par côté")
        else:
            dose = f"{series} × {n}"
        return dose + " · " + tr("repos") + f" {repos} s"

    def maj_apercu(self):
        plan, resume = generer_seance(self.zones, self.lieu, self.niveau, self.minutes, **self._params())
        self.plan_prevu = plan
        chrono = self.format == "circuit"
        duree = sum(n if typ == "repos" or chrono or EXOS[e].get("duree") else n * periode(e) for typ, e, n in plan) \
            + 3 * sum(1 for x in plan if x[0] != "repos")
        noms = [tr(ZONES[z]) for z in self.zones]
        coach = "Brasier" if self.coach_nom == "brasier" else "Viki"
        resume_txt = f"{' + '.join(noms)} · {tr('À la maison') if self.lieu == 'maison' else tr('À la salle')} · {coach} · " \
                     f"~{max(1, round(duree / 60))} min · {len(resume)} " + tr("exercices")
        if chrono and resume:
            resume_txt += f" · ⏱ {resume[0][1]} × " + tr("tour(s)")
        self.l_resume.setText(resume_txt)
        _vider(self.v_seance)
        self.cartes_exo = []
        ech = QLabel("🔥 <b>" + tr("Échauffement") + "</b>  ·  " + tr("étirements et montées de genoux"))
        ech.setObjectName("bande")
        self.v_seance.addWidget(ech)
        grille = QGridLayout()
        grille.setSpacing(14)
        ncol = 3 if self.width() > 1300 else 2
        halt = self.halteres and self.lieu == "maison"
        for i, (e, series, n, repos) in enumerate(resume):
            c = CarteExo(self, i + 1, e, self._dose(e, series, n, repos, chrono), self.coach_nom, self.lieu, halt)
            grille.addWidget(c, i // ncol, i % ncol)
            self.cartes_exo.append(c)
        self.v_seance.addLayout(grille)
        calme = QLabel("🧘 <b>" + tr("Retour au calme") + "</b>  ·  " + tr("étirements"))
        calme.setObjectName("bande")
        self.v_seance.addWidget(calme)
        infos = [tr(ZONE_INFO[z]) for z in self.zones if z in ZONE_INFO]
        if duree < self.minutes * 60 * 0.7:
            infos.append(tr("Séance plus courte que prévu : il y a peu d'exercices sûrs pour cette zone ici. "
                            "Ajoute une autre zone pour l'allonger."))
        if infos:
            li = QLabel("\n".join(infos))
            li.setObjectName("desc")
            li.setWordWrap(True)
            self.v_seance.addWidget(li)
        self.v_seance.addStretch()
        rec = zones_recentes(self.cfg.get("sport_log", []))
        cibles = set(ORDRE_TOUT if "tout" in self.zones else self.zones)
        deja = [z for z in rec if z in cibles and z != "cardio"]
        self._marquer()
        if deja:
            self.l_recup.setText("⏳ " + ", ".join(tr(ZONES[z]) for z in deja) + " : " +
                                 tr("travaillé il y a moins de 48 h. Choisis une autre zone, ou passe en Débutant."))
            self.l_recup.show()
        else:
            self.l_recup.hide()

    def _groupe(self, g, ligne, titre, choix, actuel, fn):
        lab = QLabel(titre)
        lab.setObjectName("desc")
        g.addWidget(lab, ligne, 0)
        for i, (k, txt) in enumerate(choix):
            b = QPushButton(txt.upper())
            b.setMinimumHeight(b.fontMetrics().height() + 22)
            b.setObjectName("choix")
            b.setCheckable(True)
            b.setChecked(k == actuel)
            b.clicked.connect(lambda _c=False, k=k: fn(k))
            g.addWidget(b, ligne, 1 + i)

    def _set_lieu(self, k):
        self.lieu = self.cfg["sport_lieu"] = k
        self._sauver()
        self.remplir()

    def _set_coach(self, k):
        self.coach_nom = self.cfg["sport_coach"] = k
        self._sauver()
        self.remplir()

    def _set_format(self, k):
        self.format = self.cfg["sport_format"] = k
        self._sauver()
        self.remplir()

    def _set_halteres(self, k):
        self.halteres = self.cfg["sport_halteres"] = bool(k)
        self._sauver()
        self.remplir()

    def _set_minutes(self, k):
        self.minutes = self.cfg["sport_minutes"] = k
        self._sauver()
        self.remplir()

    def _set_niveau(self, k):
        self.niveau = self.cfg["sport_niveau"] = k
        self._sauver()
        self.remplir()

    def _sauver(self):
        try:
            self.comp.save_cfg()
        except Exception:
            try:
                from compagnon import save_config
                save_config(self.cfg)
            except Exception:
                pass

    # --- la séance
    def lancer_zones(self):
        plan, _r = generer_seance(self.zones, self.lieu, self.niveau, self.minutes, **self._params())
        self.lancer(None, plan=plan, lieu=self.lieu, zones=list(ORDRE_TOUT if "tout" in self.zones else self.zones),
                    chrono=self.format == "circuit")

    def lancer(self, prog, plan=None, lieu=None, zones=None, chrono=False):
        if hasattr(self, "t_anim"):
            self.t_anim.stop()
        self.onglet = "seance"
        for b in getattr(self, "b_onglets", {}).values():
            b.hide()
        self.cartes_exo = []
        self.prog = prog or "+".join(zones or [])
        self.zones_seance = zones or []
        _vider(self.zone)
        self.scene = Scene(self)
        self.zone.addWidget(self.scene, 1)
        bas = QHBoxLayout()
        self.b_pause = QPushButton("⏸ " + tr("Pause"))
        self.b_passer = QPushButton("⏭ " + tr("Passer"))
        self.b_musique = QPushButton("🎵 " + tr("Musique"))
        self.b_mal = QPushButton("😣 " + tr("J'ai mal"))
        self.b_stop = QPushButton("✕ " + tr("Arrêter"))
        for b in (self.b_pause, self.b_passer, self.b_musique, self.b_stop):
            b.setObjectName("ctrl")
        self.b_mal.setObjectName("mal")
        self.b_musique.setCheckable(True)
        self.b_musique.setChecked(self.cfg.get("sport_musique", True))
        self.b_pause.clicked.connect(self._pause)
        self.b_passer.clicked.connect(lambda: self.scene.passer())
        self.b_musique.clicked.connect(self._musique)
        self.b_mal.clicked.connect(self._mal)
        self.b_stop.clicked.connect(self.arreter)
        for b in (self.b_pause, self.b_passer, self.b_musique):
            bas.addWidget(b)
        bas.addStretch()
        bas.addWidget(self.b_mal)
        bas.addWidget(self.b_stop)
        self.zone.addLayout(bas)
        for b in (self.b_pause, self.b_passer, self.b_musique, self.b_stop):
            b.setText(b.text().upper())
        self.b_mal.setText(self.b_mal.text().upper())
        coach = Coach("brasier" if self.coach_nom == "brasier" else "viki")
        if plan is None:
            plan, lieu = plan_seance(prog, self.niveau), PROGRAMMES[prog][2]
        self.scene.demarrer(plan, coach, lieu or self.lieu, chrono=chrono,
                            halteres=self.halteres and (lieu or self.lieu) == "maison")
        self.exos_seance = sorted({x[1] for x in plan if x[0] == "exo"})
        self._marquer()
        self.debut = time.time()
        if self.b_musique.isChecked():
            self._musique_on()

    def maj_boutons(self):
        pass

    def _pause(self):
        if not self.scene:
            return
        self.scene.pause = not self.scene.pause
        self.b_pause.setText(("▶ " + tr("Reprendre")) if self.scene.pause else ("⏸ " + tr("Pause")))
        if self.scene.pause:
            self._musique_off()
        elif self.b_musique.isChecked():
            self._musique_on()

    def _musique(self):
        self.cfg["sport_musique"] = self.b_musique.isChecked()
        if self.b_musique.isChecked():
            self._musique_on()
        else:
            self._musique_off()

    def _musique_prete(self):
        return os.path.exists(os.path.join(_cache(), "musique-house1.wav"))

    def _musique_on(self):
        self._musique_off()
        if not self._musique_prete():                    # encore en fabrication : on réessaie dans un instant
            QTimer.singleShot(1500, lambda: self.scene and not self.scene.pause and self.b_musique.isChecked()
                              and self.musique is None and self._musique_on())
            return
        import sport_musique
        self.musique = jouer(self.comp, "musique", 0.4)
        self.t_mus.start(int(sport_musique.duree() * 1000))

    def _boucle_musique(self):
        if self.scene and not self.scene.pause and not self.scene.fini and self.b_musique.isChecked():
            self.musique = jouer(self.comp, "musique", 0.35)
        else:
            self.t_mus.stop()

    def _musique_off(self):
        self.t_mus.stop()
        try:
            if self.musique and self.musique.poll() is None:
                self.musique.terminate()
        except Exception:
            pass
        self.musique = None

    def _mal(self):
        if not self.scene:
            return
        self.scene.pause = True
        self._musique_off()
        self.scene.dire(tr("Stop ! On arrête cet exercice. Repose-toi, respire calmement. Si la douleur continue, "
                           "parles-en à un médecin."), 8)
        self.b_pause.setText("▶ " + tr("Reprendre"))
        self.scene.combo = 0
        e = self.scene.etape()
        if e and e[0] != "repos":                   # l'exercice qui fait mal est sauté à la reprise
            self.scene.plan = self.scene.plan[:self.scene.i] + [("repos", None, 60)] + \
                [x for x in self.scene.plan[self.scene.i + 1:] if x[1] != e[1]]
            self.scene.i -= 1
            self.scene.pause = False
            self.scene.suivant()
            self.scene.pause = True

    def seance_finie(self, scene):
        self._musique_off()
        minutes = max(1, int((time.time() - self.debut) / 60))
        self.cfg.setdefault("sport_log", []).append({"date": datetime.date.today().isoformat(), "prog": self.prog,
                                                     "quand": datetime.datetime.now().isoformat(timespec="minutes"),
                                                     "zones": self.zones_seance,
                                                     "exos": getattr(self, "exos_seance", []),
                                                     "min": minutes, "reps": scene.reps_total, "xp": scene.xp_seance})
        self.cfg["sport_log"] = self.cfg["sport_log"][-200:]
        try:                                              # 📅 la séance prévue aujourd'hui est faite
            import sport_calendrier
            sport_calendrier.seance_faite(self.cfg)
        except Exception:
            pass
        avant = niveau_xp(self.xp_total())[0]
        self.cfg["sport_xp"] = self.xp_total() + scene.xp_seance + 50
        apres = niveau_xp(self.xp_total())[0]
        self._sauver()
        scene._t_fin = scene.horloge
        msg = tr("Séance finie") + f" : {minutes} min, {scene.reps_total} " + tr("répétitions") + f", +{scene.xp_seance + 50} XP."
        if apres > avant:
            msg += " " + tr("Niveau") + f" {apres} !"
        try:
            self.comp.say(msg)
        except Exception:
            pass
        self.b_passer.setEnabled(False)
        self.b_pause.setEnabled(False)
        self.b_stop.setText("✓ " + tr("Terminer"))

    def arreter(self):
        self._musique_off()
        if self.scene:
            self.scene.tm.stop()
        self.scene = None
        self.remplir()

    def fermer(self):
        self.arreter()
        self.hide()
