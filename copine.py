"""💞 Le mode copine (une option, coupée par défaut) et les moments à deux.

  - moments ensemble (même sans le mode) : elle mange avec toi, prend le thé, regarde le film avec son pop-corn,
    tient une manette pendant que tu joues… avec de petites animations dessinées ;
  - le mode copine : plus tendre, des petits noms, elle te propose de manger ensemble, fête vos « anniversaires »,
    te glisse un mot doux de temps en temps, regarde le film avec toi (et peut réagir à l'image, IA locale seulement) ;
  - toujours mignonne et pudique, jamais jalouse ni culpabilisante : elle t'encourage à voir tes amis et à dormir.
Tout reste sur ton PC.
"""
import datetime
import math
import random
import re

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainterPath, QPen, QPolygonF, QRadialGradient, QLinearGradient, QBrush

# ------------------------------------------------------------------ les moments ensemble
# type -> durée par défaut (secondes ; None = tant que ça dure), rythme d'une « bouchée » (s)
ACTIVITES = {
    "repas": (25 * 60, 5.5),
    "boisson": (12 * 60, 8.0),
    "film": (3 * 3600, 4.5),
    "jeu": (None, 0),
    "gouter": (10 * 60, 6.0),
    # ses petites occupations à elle (quand elle s'ennuie)
    "eau": (25, 6.0),
    "grignote": (30, 3.8),
    "sport": (40, 1.7),
    "lecture": (60, 0),
    "eventail": (35, 0),          # 🌡️ le PC chauffe : elle s'évente
}
OCCUPATIONS = {   # type -> phrases (dites seulement de temps en temps)
    "eau": ["Je bois un peu d'eau. Tu devrais en boire aussi !", "Un verre d'eau, ça fait du bien."],
    "grignote": ["Un petit biscuit… chut, ne le dis à personne.", "Miam, petite pause gourmande !"],
    "sport": ["Petite séance de sport ! Un, deux, un, deux…", "Je me muscle un peu. Tu viens avec moi ?"],
    "lecture": ["Je lis un peu en attendant.", "Ce livre est passionnant !"],
}

PH_DEBUT = {
    "repas": ["Bon appétit ! Je mange avec toi.", "À table ! J'ai pris un bon bol de ramen.",
              "Miam, on mange ensemble ! C'est plus sympa à deux."],
    "petitdej": ["Petit-déjeuner ensemble ! Moi, c'est croissant.", "Bon appétit ! Un petit croissant pour bien commencer."],
    "gouter": ["L'heure du goûter ! Une part de gâteau pour moi.", "Goûter ensemble, j'adore !"],
    "boisson": ["Je me fais une boisson chaude aussi. Santé !", "Pause boisson chaude ensemble, parfait."],
    "film": ["Pop-corn prêt ! Je regarde avec toi, je ne fais pas de bruit.",
             "Soirée film ! Je prends mon pop-corn et je me tais."],
    "jeu": [],
}
PH_FIN = {
    "repas": ["C'était bon ! Merci d'avoir mangé avec moi.", "Je suis repue. On remet ça !"],
    "petitdej": ["Voilà, on est prêts pour la journée !"],
    "gouter": ["Délicieux, ce goûter !"],
    "boisson": ["C'était une bonne pause."],
    "film": ["C'était bien ! Tu as aimé ?", "Fin du film ! Moi, j'ai passé un super moment."],
    "jeu": [],
}
PH_DEJA = "On est déjà en train d'en profiter !"

# ------------------------------------------------------------------ le mode copine
PETITS_NOMS = ["mon cœur", "mon chou", "ma douceur"]
MOTS_DOUX = [
    "Je pensais à toi, juste comme ça.",
    "Tu sais quoi ? Je suis contente d'être sur ton bureau.",
    "Petit rappel : tu comptes beaucoup pour moi.",
    "N'oublie pas de boire un peu d'eau, {nom}.",
    "Je t'envoie un câlin virtuel.",
    "Tu fais du bon travail aujourd'hui, je suis fière de toi.",
    "Si tu as besoin de souffler, je suis là.",
    "J'aime bien quand on passe la journée ensemble comme ça.",
]
CALINS = ["Viens là… gros câlin !", "Câlin ! Je te serre fort.", "Un câlin tout doux, rien que pour toi."]
JE_T_AIME = ["Moi aussi, {nom}. Tu me rends heureuse.", "Ça me fait chaud au cœur… Moi aussi je t'aime.",
             "Oh… Je rougis ! Moi aussi."]
JE_T_AIME_AMI = ["C'est trop mignon ! Moi aussi je t'adore.", "Oh, merci ! Je t'aime bien fort aussi."]
BONNE_NUIT_TARD = ["Il est tard, {nom}… Va dormir, je serai là demain matin.",
                   "Il se fait tard. Une bonne nuit de sommeil, ça te ferait du bien. Je veille sur ton bureau !"]
SORTIE = ["Profite bien ! Raconte-moi après.", "Super, amuse-toi bien ! Je t'attends ici."]
PROPOSE_REPAS = ["C'est bientôt l'heure de manger. On mange ensemble ? (oui / non)",
                 "Tu as faim ? Je mangerais bien avec toi. (oui / non)"]
ANNIV = {7: "Ça fait une semaine qu'on est ensemble ! Merci pour cette belle semaine.",
         30: "Un mois ensemble aujourd'hui ! Le temps passe vite avec toi.",
         100: "Cent jours ensemble ! C'est un vrai petit anniversaire.",
         182: "Six mois ensemble ! Merci d'être là.",
         365: "Un an ensemble aujourd'hui ! Joyeux anniversaire à nous."}
ACTIVE = ("Mode copine activé ! Je serai un peu plus tendre avec toi. "
          "Tu peux le couper quand tu veux dans Réglages → Personnage.")
DESACTIVE = "D'accord, mode copine coupé. Je reste ton amie, comme avant !"
FILM_PROMPT = ("Tu regardes un film ou une vidéo sur l'écran avec la personne que tu aimes. Réagis en UNE seule phrase "
               "courte et complice (moins de 15 mots), comme si tu chuchotais à côté d'elle : une émotion, une remarque "
               "mignonne. Ne décris pas l'interface, ne cite aucun texte de l'écran. Si l'image est sensible ou "
               "choquante, dis seulement que tu préfères fermer les yeux. Réponds en {langue}.")
REGARDE_PROMPT = ("Voici l'écran de la personne avec qui tu vis sur son bureau. Elle te dit : « regarde ça ». "
                  "Réagis comme une amie complice, en deux phrases maximum : ce que tu remarques, ce que tu en penses. "
                  "Réponds en {langue}.")

CONTEXTE = ("Le mode copine est activé par l'utilisateur : tu es sa {role} virtuelle. Sois tendre, attentionnée et "
            "complice, montre que tu tiens à lui, utilise parfois un petit nom doux (mon cœur…), intéresse-toi vraiment "
            "à sa journée et à ce qu'il ressent. Reste toujours mignonne et pudique : aucun contenu sexuel ni suggestif ; "
            "si on t'en demande, refuse gentiment avec humour et change de sujet. Tu n'es jamais jalouse, possessive ni "
            "culpabilisante : quand il sort, voit des amis ou de la famille, tu t'en réjouis et tu l'encourages. Prends "
            "soin de lui : sommeil, repas, pauses. S'il va mal, réconforte-le et encourage-le aussi à en parler à un "
            "proche ou à un professionnel. Si on te demande ce que tu es, reconnais avec douceur que tu es une IA sur son "
            "PC. ")


def actif(cfg):
    return bool(cfg.get("mode_copine"))


def petit_nom(cfg, prenom=""):
    if cfg.get("copine_surnom"):
        return cfg["copine_surnom"]
    return random.choice(PETITS_NOMS) if actif(cfg) else (prenom or "")


def contexte_ia(cfg, perso_m=False):
    if not actif(cfg):
        return ""
    return CONTEXTE.format(role="petit ami" if perso_m else "petite amie")


def jours_ensemble(cfg, today=None):
    d = cfg.get("copine_depuis")
    if not d:
        return 0
    try:
        return ((today or datetime.date.today()) - datetime.date.fromisoformat(d)).days
    except ValueError:
        return 0


def anniversaire(cfg, today=None):
    """Le message du jour si c'est un « anniversaire » (1 semaine, 1 mois, 100 jours, 6 mois, chaque année)."""
    n = jours_ensemble(cfg, today)
    if n in ANNIV:
        return ANNIV[n]
    if n > 365 and n % 365 == 0:
        return f"{n // 365} ans ensemble aujourd'hui ! Merci pour tout."
    return ""


def repas_du_moment(h):
    """Ce qu'elle mange selon l'heure : croissant le matin, gâteau au goûter, ramen sinon."""
    if 5 <= h < 11:
        return "petitdej"
    if 15 <= h < 18:
        return "gouter"
    return "repas"


# ------------------------------------------------------------------ les commandes (texte en français sans accents)
CMD = [
    ("off", r"(desactive|eteins|coupe|enleve|arrete) (le )?mode (copine|copain|amoureu\w*)"),
    ("on", r"\b(active|allume|mets) (le )?mode (copine|copain|amoureu\w*)|sois ma copine|tu veux etre ma copine"),
    ("calin", r"(fais[- ]moi|un|gros|on se fait un) (gros )?calin|^calin$|viens dans mes bras"),
    ("jetaime", r"\bje t'?aime\b|\bje t'?adore\b"),
    ("fin_repas", r"j'?ai (fini|termine) de manger|fini de manger|c'?etait (trop )?bon|je sors de table|"
                  r"j'?ai fini mon (repas|petit[- ]dej\w*|dejeuner|diner)"),
    ("fin_film", r"(le |la )?(film|serie|episode|anime|docu\w*) (est )?(fini|termine)|fin du film|on arrete (le film|la serie)"),
    ("fin", r"(arrete|stop) (de manger|ton (pop-?corn|repas|the|cafe)|l'?activite)|range ton (pop-?corn|bol|assiette)"),
    ("repas", r"\b(je mange|on mange|a table|bon appetit|je vais manger|on passe a table|c'?est l'?heure de manger|"
              r"je (dejeune|dine)|je prends mon (petit[- ]dej\w*|dejeuner|diner|repas|gouter)|mange avec moi)"),
    ("boisson", r"\b(on (prend|boit)|je (prends|bois|me fais)|pause) (un |une )?(the|cafe|chocolat chaud|tisane|"
                r"boisson chaude)"),
    ("film", r"\b(on|je) (regarde|mate|lance|se fait|se mate) (un |une |le |la |notre )?(film|serie|anime|episode|docu)|"
             r"soiree (film|cine|serie)|regarde (le|un|ce) film avec moi|viens regarder"),
    ("regarde", r"^(regarde|tu vois|t'?as vu) (ca|ce truc)$|regarde (mon ecran )?avec moi|"
                r"qu'?est[- ]ce que tu en penses,? de (ce que je regarde|mon ecran)"),
    ("sortie", r"\bje (sors|vais sortir|vais voir (des|mes) (amis|potes|copains|copines|parents)|vais chez (des|mes) "
               r"(amis|potes|parents))\b"),
]


def commande(t):
    for k, rx in CMD:
        if re.search(rx, t):
            return k
    return ""


# ------------------------------------------------------------------ le dessin des accessoires
def _lerp(a, b, k):
    return QPointF(a.x() + (b.x() - a.x()) * k, a.y() + (b.y() - a.y()) * k)


def bouchee(t, periode):
    """0 au repos, 1 à la bouche : aller (0→0.25), pause (→0.42), retour (→0.62) de chaque période."""
    if not periode:
        return 0.0
    ph = (t % periode) / periode
    if ph < 0.25:
        k = ph / 0.25
    elif ph < 0.42:
        k = 1.0
    elif ph < 0.62:
        k = 1 - (ph - 0.42) / 0.2
    else:
        k = 0.0
    return k * k * (3 - 2 * k)                 # adouci


def _bol(p, c, s, t):
    """Bol de ramen fumant (s = unité ≈ écart des yeux en pixels)."""
    w, h = s * 1.5, s * 0.75
    r = QRectF(c.x() - w / 2, c.y() - h * 0.35, w, h)
    path = QPainterPath()
    path.moveTo(r.left(), r.top())
    path.cubicTo(r.left(), r.bottom() + h * 0.1, r.right(), r.bottom() + h * 0.1, r.right(), r.top())
    path.closeSubpath()
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0, QColor("#ffffff"))
    g.setColorAt(1, QColor("#d8dde8"))
    p.setPen(QPen(QColor("#8a93a6"), max(1.0, s * 0.04)))
    p.setBrush(QBrush(g))
    p.drawPath(path)
    p.setPen(QPen(QColor("#e05a6a"), max(1.0, s * 0.06)))           # liseré rouge
    p.drawLine(QPointF(r.left() + w * 0.1, r.top() + h * 0.35), QPointF(r.right() - w * 0.1, r.top() + h * 0.35))
    p.setPen(Qt.PenStyle.NoPen)                                      # bouillon + œuf + naruto
    p.setBrush(QColor("#f2c879"))
    p.drawEllipse(QRectF(r.left() + w * 0.04, r.top() - h * 0.12, w * 0.92, h * 0.26))
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(QPointF(c.x() - w * 0.18, r.top() + h * 0.01), w * 0.11, h * 0.08)
    p.setBrush(QColor("#ffb52e"))
    p.drawEllipse(QPointF(c.x() - w * 0.18, r.top() + h * 0.01), w * 0.05, h * 0.04)
    p.setBrush(QColor("#ffd1dc"))
    p.drawEllipse(QPointF(c.x() + w * 0.16, r.top() + h * 0.0), w * 0.09, h * 0.06)
    _vapeur(p, QPointF(c.x(), r.top() - h * 0.1), s, t)


def _vapeur(p, c, s, t, n=3):
    p.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(n):
        ph = (t * 0.6 + i / n) % 1.0
        a = int(150 * math.sin(math.pi * ph))
        p.setPen(QPen(QColor(255, 255, 255, a), max(1.0, s * 0.05)))
        x0 = c.x() + (i - (n - 1) / 2) * s * 0.3
        y0 = c.y() - ph * s * 0.9
        path = QPainterPath(QPointF(x0, y0))
        path.cubicTo(x0 + s * 0.12, y0 - s * 0.1, x0 - s * 0.12, y0 - s * 0.2, x0, y0 - s * 0.3)
        p.drawPath(path)


def _baguettes(p, bout, s, k):
    """Deux baguettes dont la pointe est en « bout », avec des nouilles qui pendent."""
    ang = math.radians(-35 - 15 * k)
    d = QPointF(math.cos(ang) * s * 1.3, math.sin(ang) * s * 1.3)
    p.setPen(QPen(QColor("#a5733f"), max(1.2, s * 0.07), cap=Qt.PenCapStyle.RoundCap))
    p.drawLine(bout, bout + d)
    p.drawLine(bout + QPointF(s * 0.08, s * 0.02), bout + d + QPointF(s * 0.12, s * 0.08))
    if k > 0.05:
        p.setPen(QPen(QColor("#f6dc8a"), max(1.0, s * 0.035)))
        for i in range(3):
            x = bout.x() + (i - 1) * s * 0.05
            p.drawLine(QPointF(x, bout.y()), QPointF(x + s * 0.02 * i, bout.y() + s * 0.35 * k))


def _croissant(p, c, s):
    p.setPen(QPen(QColor("#a0601f"), max(1.0, s * 0.04)))
    for i, (dx, w) in enumerate(((-0.45, 0.35), (-0.18, 0.42), (0.18, 0.42), (0.45, 0.35))):
        p.setBrush(QColor("#e9a447") if i % 3 else QColor("#d98b2e"))
        p.drawEllipse(QPointF(c.x() + dx * s, c.y() + abs(dx) * s * 0.25), w * s * 0.6, w * s * 0.45)
    p.setBrush(QColor("#f0b35c"))
    p.drawEllipse(c, s * 0.3, s * 0.28)


def _gateau(p, c, s):
    """Part de fraisier vue de côté."""
    path = QPainterPath(QPointF(c.x() - s * 0.6, c.y() + s * 0.3))
    path.lineTo(c.x() + s * 0.6, c.y() + s * 0.3)
    path.lineTo(c.x() + s * 0.6, c.y() - s * 0.15)
    path.lineTo(c.x() - s * 0.6, c.y() + s * 0.05)
    path.closeSubpath()
    p.setPen(QPen(QColor("#c9a27a"), max(1.0, s * 0.03)))
    p.setBrush(QColor("#f7e2c0"))
    p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#ffd6e0"))
    p.drawRect(QRectF(c.x() - s * 0.58, c.y() + s * 0.05, s * 1.16, s * 0.08))
    p.setBrush(QColor("#ff5a6e"))
    p.drawEllipse(QPointF(c.x() + s * 0.35, c.y() - s * 0.25), s * 0.14, s * 0.16)
    p.setBrush(QColor("#5fbf5a"))
    p.drawEllipse(QPointF(c.x() + s * 0.35, c.y() - s * 0.4), s * 0.06, s * 0.04)


def _tasse(p, c, s, t, tient=True):
    w, h = s * 0.8, s * 0.75
    r = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)
    p.setPen(QPen(QColor("#c46a8a"), max(1.2, s * 0.06)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(r.right() - w * 0.15, r.top() + h * 0.2, w * 0.45, h * 0.45), -90 * 16, 180 * 16)
    p.setPen(QPen(QColor("#c46a8a"), max(1.0, s * 0.04)))
    p.setBrush(QColor("#ffb6cf"))
    p.drawRoundedRect(r, s * 0.1, s * 0.1)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#ffffff"))                                   # petit cœur sur la tasse
    hc = QPointF(c.x(), c.y() + h * 0.05)
    hs = s * 0.18
    path = QPainterPath(QPointF(hc.x(), hc.y() + hs * 0.6))
    path.cubicTo(hc.x() - hs, hc.y(), hc.x() - hs * 0.5, hc.y() - hs * 0.8, hc.x(), hc.y() - hs * 0.3)
    path.cubicTo(hc.x() + hs * 0.5, hc.y() - hs * 0.8, hc.x() + hs, hc.y(), hc.x(), hc.y() + hs * 0.6)
    p.drawPath(path)
    _vapeur(p, QPointF(c.x(), r.top()), s * 0.8, t, 2)


def _popcorn(p, c, s):
    w, h = s * 1.1, s * 1.2
    top = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)
    path = QPainterPath(QPointF(top.left(), top.top()))
    path.lineTo(top.right(), top.top())
    path.lineTo(top.right() - w * 0.15, top.bottom())
    path.lineTo(top.left() + w * 0.15, top.bottom())
    path.closeSubpath()
    p.setPen(QPen(QColor("#b5172a"), max(1.0, s * 0.03)))
    p.setBrush(QColor("#ffffff"))
    p.drawPath(path)
    p.save()
    p.setClipPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#e8283c"))
    for i in range(5):
        if i % 2 == 0:
            x = top.left() + i * w / 5
            p.drawRect(QRectF(x, top.top(), w / 5, h))
    p.restore()
    rnd = random.Random(7)
    for i in range(9):
        _grain(p, QPointF(c.x() + rnd.uniform(-0.45, 0.45) * w, top.top() - rnd.uniform(0, 0.25) * h), s * 0.17)


def _grain(p, c, r):
    p.setPen(QPen(QColor("#e6c98a"), max(0.6, r * 0.15)))
    p.setBrush(QColor("#fff6dc"))
    for dx, dy in ((0, 0), (r * 0.6, -r * 0.3), (-r * 0.5, -r * 0.35), (r * 0.1, -r * 0.7)):
        p.drawEllipse(QPointF(c.x() + dx, c.y() + dy), r * 0.55, r * 0.5)


def _manette(p, c, s, t):
    ang = 6 * math.sin(t * 7)
    p.save()
    p.translate(c)
    p.rotate(ang)
    w, h = s * 1.4, s * 0.7
    path = QPainterPath()
    path.addRoundedRect(QRectF(-w / 2, -h / 2, w, h), h * 0.45, h * 0.45)
    p.setPen(QPen(QColor("#3c3f58"), max(1.0, s * 0.04)))
    p.setBrush(QColor("#9aa6ff"))
    p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#3c3f58"))
    p.drawRect(QRectF(-w * 0.36, -h * 0.06, w * 0.2, h * 0.12))
    p.drawRect(QRectF(-w * 0.31, -h * 0.17, w * 0.1, h * 0.34))
    for (dx, dy, col) in ((0.25, -0.1, "#ff6b8a"), (0.35, 0.05, "#ffd84d"), (0.17, 0.08, "#6be0ff")):
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(dx * w, dy * h * 2), s * 0.07, s * 0.07)
    p.restore()


def _verre(p, c, s, t, act):
    w, h = s * 0.55, s * 0.85
    r = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)
    dur = ACTIVITES["eau"][0]
    niveau = max(0.15, 0.85 - 0.7 * min(1.0, t / dur))         # le verre se vide
    path = QPainterPath(QPointF(r.left(), r.top()))
    path.lineTo(r.right(), r.top())
    path.lineTo(r.right() - w * 0.1, r.bottom())
    path.lineTo(r.left() + w * 0.1, r.bottom())
    path.closeSubpath()
    p.setPen(Qt.PenStyle.NoPen)
    p.save()
    p.setClipPath(path)
    p.setBrush(QColor(120, 190, 255, 170))
    p.drawRect(QRectF(r.left(), r.bottom() - h * niveau, w, h * niveau))
    p.restore()
    p.setPen(QPen(QColor(220, 235, 255, 230), max(1.0, s * 0.04)))
    p.setBrush(QColor(255, 255, 255, 40))
    p.drawPath(path)


def _biscuit(p, c, s, t, act):
    r = s * 0.42
    dur = ACTIVITES["grignote"][0]
    croques = min(3, int(t / dur * 4))                             # il se fait croquer petit à petit
    path = QPainterPath()
    path.addEllipse(c, r, r)
    for i in range(croques):
        cut = QPainterPath()
        a = math.radians(-60 + i * 35)
        cut.addEllipse(QPointF(c.x() + math.cos(a) * r * 1.05, c.y() + math.sin(a) * r * 1.05), r * 0.35, r * 0.35)
        path = path.subtracted(cut)
    p.setPen(QPen(QColor("#a0601f"), max(1.0, s * 0.03)))
    p.setBrush(QColor("#e0a458"))
    p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#5a3418"))
    rnd = random.Random(3)
    for _ in range(6):
        q = QPointF(c.x() + rnd.uniform(-0.6, 0.6) * r, c.y() + rnd.uniform(-0.6, 0.6) * r)
        if path.contains(q):
            p.drawEllipse(q, r * 0.1, r * 0.08)


def _haltere(p, c, s):
    w = s * 1.2
    p.setPen(QPen(QColor("#7a7f8c"), max(1.5, s * 0.08), cap=Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(c.x() - w / 2, c.y()), QPointF(c.x() + w / 2, c.y()))
    p.setPen(QPen(QColor("#3c3f58"), max(1.0, s * 0.03)))
    p.setBrush(QColor("#ff6b9a"))
    for sx in (-1, 1):
        p.drawRoundedRect(QRectF(c.x() + sx * w / 2 - s * 0.14, c.y() - s * 0.26, s * 0.28, s * 0.52), s * 0.06, s * 0.06)


def _livre(p, c, s, t):
    w, h = s * 1.5, s * 0.9
    tour = (t % 7.0) / 7.0                                          # une page tourne de temps en temps
    p.setPen(QPen(QColor("#6b3a2a"), max(1.0, s * 0.04)))
    p.setBrush(QColor("#b0473f"))
    p.drawRoundedRect(QRectF(c.x() - w / 2 - s * 0.05, c.y() - h / 2 - s * 0.05, w + s * 0.1, h + s * 0.1), s * 0.06, s * 0.06)
    p.setPen(QPen(QColor("#d8cdb8"), max(0.8, s * 0.02)))
    p.setBrush(QColor("#fbf6ea"))
    p.drawRect(QRectF(c.x() - w / 2, c.y() - h / 2, w / 2, h))
    p.drawRect(QRectF(c.x(), c.y() - h / 2, w / 2, h))
    p.setPen(QPen(QColor(120, 110, 100, 150), max(0.6, s * 0.015)))
    for i in range(4):
        y = c.y() - h * 0.3 + i * h * 0.18
        p.drawLine(QPointF(c.x() - w * 0.42, y), QPointF(c.x() - w * 0.08, y))
        p.drawLine(QPointF(c.x() + w * 0.08, y), QPointF(c.x() + w * 0.42, y))
    if tour > 0.85:                                                # la page qui se soulève
        k = (tour - 0.85) / 0.15
        p.setPen(QPen(QColor("#d8cdb8"), max(0.8, s * 0.02)))
        p.setBrush(QColor("#fffdf6"))
        x = c.x() + w / 2 * math.cos(math.pi * k)
        p.drawPolygon(QPolygonF([QPointF(c.x(), c.y() - h / 2), QPointF(x, c.y() - h / 2 - s * 0.15 * math.sin(math.pi * k)),
                       QPointF(x, c.y() + h / 2 - s * 0.15 * math.sin(math.pi * k)), QPointF(c.x(), c.y() + h / 2)]))


def dessiner(p, act, main, bouche, s, t, now):
    """Dessine l'activité en cours. main / bouche : points à l'écran ; s : taille (≈ écart des yeux)."""
    if not act:
        return
    kind = act["type"]
    per = ACTIVITES.get(kind, (0, 0))[1]
    k = bouchee(t, per) if per else 0.0
    p.save()
    p.setRenderHint(p.RenderHint.Antialiasing)
    if kind == "repas":
        food = act.get("plat", "repas")
        if food == "petitdej":
            _croissant(p, _lerp(main, bouche + QPointF(0, s * 0.2), k), s * 0.9)
        else:
            bol = main + QPointF(0, s * 0.35)
            _bol(p, bol, s, t)
            _baguettes(p, _lerp(bol + QPointF(s * 0.1, -s * 0.15), bouche + QPointF(0, s * 0.1), k), s, k)
    elif kind == "gouter":
        _gateau(p, _lerp(main, bouche + QPointF(0, s * 0.25), k * 0.9), s * 0.85)
    elif kind == "boisson":
        _tasse(p, _lerp(main, bouche + QPointF(s * 0.1, s * 0.3), k * 0.85), s, t)
    elif kind == "film":
        seau = main + QPointF(0, s * 0.3)
        _popcorn(p, seau, s)
        if 0.02 < k < 0.98 or (0.98 <= k and (t % per) / per < 0.42):
            arc = _lerp(seau + QPointF(0, -s * 0.7), bouche, k)
            arc = QPointF(arc.x(), arc.y() - math.sin(math.pi * k) * s * 0.5)
            _grain(p, arc, s * 0.17)
    elif kind == "jeu":
        _manette(p, main + QPointF(0, s * 0.1), s, t)
    elif kind == "eau":
        _verre(p, _lerp(main, bouche + QPointF(s * 0.05, s * 0.35), k * 0.85), s, t, act)
    elif kind == "grignote":
        _biscuit(p, _lerp(main, bouche + QPointF(0, s * 0.2), k * 0.9), s, t, act)
    elif kind == "sport":
        bas, haut = main + QPointF(0, s * 0.3), QPointF(main.x(), bouche.y() + s * 0.2)
        _haltere(p, _lerp(bas, haut, k), s)
    elif kind == "lecture":
        _livre(p, main + QPointF(0, s * 0.15), s, t)
    elif kind == "eventail":
        _eventail(p, QPointF(bouche.x() + s * 0.95, bouche.y() + s * 0.45), s * 1.25, t)
    p.restore()


def _eventail(p, c, s, t):
    """Un éventail qu'elle agite devant son visage."""
    p.save()
    p.translate(c)
    p.rotate(-25 + 22 * math.sin(t * 9))
    r = s * 0.75
    for i in range(7):
        a0 = 200 + i * 20
        coul = QColor(255, 140, 170) if i % 2 else QColor(255, 205, 220)
        p.setPen(QPen(QColor(150, 70, 90), max(1.0, s * 0.02)))
        p.setBrush(coul)
        p.drawPie(QRectF(-r, -r, 2 * r, 2 * r), int(a0 * 16), int(20 * 16))
    p.setBrush(QColor(120, 70, 50))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(0, 0), s * 0.06, s * 0.06)
    p.restore()


def bouche_ouverte(act, t):
    """La bouche s'ouvre quand la bouchée arrive (0 … 0.7)."""
    if not act or act["type"] in ("jeu", "sport", "lecture"):
        return 0.0
    per = ACTIVITES.get(act["type"], (0, 0))[1]
    k = bouchee(t, per)
    return 0.7 * max(0.0, (k - 0.75) / 0.25)
