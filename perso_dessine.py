"""🎨 Personnages dessinés en code, intégrés à Viki : Viki version manga et Brasier, le coach.

Chaque image est dessinée à la volée (squelette, expressions, yeux qui suivent la souris, tenues de saison).
Les autres personnages dessinés (Kaz, Vesper, Rivet…) sont dans le mod « Personnages déjantés ».
character.json : "type": "dessine_v", "dessin": "viki" | "brasier", "yeux": 0, "bouche": false
"""
import sys
import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QCursor, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

L, H = 600.0, 1500.0          # l'espace de dessin (comme une image 600 × 1500)
NOIR = QColor(24, 18, 28)
TRAIT = 7.0


def C(h):
    return QColor(h)


def pt(x, y):
    return QPointF(x, y)


def lerp(a, b, k):
    return a + (b - a) * k


def ang_pt(o, ang, d):
    """Le point à distance d de o, dans la direction ang (degrés, 0 = vers le bas, positif = vers la droite)."""
    r = math.radians(ang)
    return QPointF(o.x() + math.sin(r) * d, o.y() + math.cos(r) * d)


# =========================================================== petits outils de dessin
def stylo(p, w=TRAIT, c=NOIR):
    pen = QPen(c, w)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)


def forme(p, path, fond, w=TRAIT, trait=NOIR):
    stylo(p, w, trait) if w else p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(fond if isinstance(fond, (QBrush,)) else QBrush(fond) if fond is not None else Qt.BrushStyle.NoBrush)
    p.drawPath(path)


def poly(points, ferme=True):
    pa = QPainterPath()
    pa.moveTo(points[0])
    for q in points[1:]:
        pa.lineTo(q)
    if ferme:
        pa.closeSubpath()
    return pa


def lisse(points, ferme=True, k=0.25):
    """Un contour arrondi qui passe par les points (Catmull-Rom → Bézier)."""
    n = len(points)
    pa = QPainterPath()
    pa.moveTo(points[0])
    rng = range(n) if ferme else range(n - 1)
    for i in rng:
        p0, p1 = points[(i - 1) % n], points[i]
        p2, p3 = points[(i + 1) % n], points[(i + 2) % n]
        if not ferme:
            p0 = points[max(0, i - 1)]
            p3 = points[min(n - 1, i + 2)]
        c1 = QPointF(p1.x() + (p2.x() - p0.x()) * k, p1.y() + (p2.y() - p0.y()) * k)
        c2 = QPointF(p2.x() - (p3.x() - p1.x()) * k, p2.y() - (p3.y() - p1.y()) * k)
        pa.cubicTo(c1, c2, p2)
    if ferme:
        pa.closeSubpath()
    return pa


def capsule(a, b, wa, wb, n=10):
    """Un membre : de a (largeur wa) à b (largeur wb), bouts ronds (un seul contour, sans trou aux jointures)."""
    dx, dy = b.x() - a.x(), b.y() - a.y()
    base = math.atan2(dy, dx)
    pts = []
    for i in range(n + 1):                       # demi-cercle au bout b
        t = base - math.pi / 2 + math.pi * i / n
        pts.append(QPointF(b.x() + math.cos(t) * wb / 2, b.y() + math.sin(t) * wb / 2))
    for i in range(n + 1):                       # demi-cercle au bout a
        t = base + math.pi / 2 + math.pi * i / n
        pts.append(QPointF(a.x() + math.cos(t) * wa / 2, a.y() + math.sin(t) * wa / 2))
    pa = QPainterPath()
    pa.addPolygon(QPolygonF(pts))
    pa.closeSubpath()
    return pa


def rayures(p, path, a, b, c1, c2, pas=26, w=200):
    """Des rayures perpendiculaires à a→b, coupées à la forme (collants rayés, écharpes…)."""
    p.save()
    p.setClipPath(path)
    dx, dy = b.x() - a.x(), b.y() - a.y()
    n = math.hypot(dx, dy) or 1
    ux, uy = dx / n, dy / n
    p.setPen(Qt.PenStyle.NoPen)
    i = -2
    d = -pas * 2
    while d < n + pas * 2:
        cx, cy = a.x() + ux * d, a.y() + uy * d
        q = poly([QPointF(cx - uy * w, cy + ux * w), QPointF(cx + uy * w, cy - ux * w),
                  QPointF(cx + uy * w + ux * pas, cy - ux * w + uy * pas),
                  QPointF(cx - uy * w + ux * pas, cy + ux * w + uy * pas)])
        p.setBrush(c1 if i % 2 else c2)
        p.drawPath(q)
        d += pas
        i += 1
    p.restore()


def coutures(p, a, b, n=4, long=14, w=4):
    """Des points de couture le long de a→b."""
    stylo(p, w)
    dx, dy = b.x() - a.x(), b.y() - a.y()
    m = math.hypot(dx, dy) or 1
    nx, ny = -dy / m, dx / m
    for i in range(n):
        k = (i + 0.5) / n
        cx, cy = a.x() + dx * k, a.y() + dy * k
        p.drawLine(QPointF(cx - nx * long / 2, cy - ny * long / 2), QPointF(cx + nx * long / 2, cy + ny * long / 2))
    p.drawLine(a, b)


def ombre(p, path, clip, c):
    """Un aplat d'ombre (cel-shading) : la partie de path dans clip."""
    p.save()
    p.setClipPath(clip)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    p.drawPath(path)
    p.restore()


# =========================================================== les poses
# angles en degrés : membres 0 = vers le bas, + = vers la droite de l'écran
POSE_REPOS = {"corps": 0.0, "tete": 0.0, "regard_tete": 0.0, "saut": 0.0, "hanches": 0.0, "epaules": 0.0,
              "bg": 16.0, "cg": -10.0, "bd": -16.0, "cd": 10.0,        # bras : épaule, coude
              "jg": 3.0, "gg": 0.0, "jd": -3.0, "gd": 0.0,             # jambes : hanche, genou
              "ecrase": 0.0}


class Etat:
    """Ce que fait Viki en ce moment, lu sur la fenêtre (émotions, parole, sommeil, marche, musique…)."""

    def __init__(self, comp, now):
        c = comp
        self.parle = bool(c and c._talking(now))
        self.bouche = c._mouth_open(now) if c and self.parle else 0.0
        self.dort = bool(c and c.sleeping)
        self.joie = c and now < getattr(c, "happy_until", 0)
        self.surprise = c and now < getattr(c, "surprise_until", 0)
        self.triste = c and (now < getattr(c, "sad_until", 0) or c.cfg.get("mood", 70) < 25)
        self.colere = c and now < getattr(c, "angry_until", 0)
        self.timide = c and now < getattr(c, "blush_until", 0)
        self.vertige = c and now < getattr(c, "dizzy_until", 0)
        r = getattr(c, "react", None) if c else None
        self.react = r[0] if r and now - r[1] < 6 else ""
        self.react_t = now - r[1] if r else 0.0
        self.musique = bool(c and getattr(c, "music_playing", False) and c.cfg.get("music_dance", True))
        self.marche = bool(c and getattr(c, "walk", None))
        act = c.__dict__.get("activite") if c else None
        self.activite = act["type"] if act else ""
        self.tenue = (c.outfit or {}).get("_slug", "") if c and getattr(c, "outfit", None) else ""
        self.inactif = c and now - getattr(c, "last_interaction", now) > 8 * 60
        # où est la souris, par rapport à son visage (pour les yeux)
        self.regard = (0.0, 0.0)
        try:
            g = c.geometry()
            cur = QCursor.pos()
            fx, fy = g.center().x(), g.top() + g.height() * 0.28
            dx, dy = cur.x() - fx, cur.y() - fy
            d = math.hypot(dx, dy) or 1
            k = min(1.0, d / 260.0)
            self.regard = (dx / d * k, dy / d * k)
        except Exception:
            pass


# =========================================================== le personnage dessiné (base commune)
class Dessin:
    nom = "?"
    peau, peau_ombre = C("#ffe2d2"), C("#f2b9a5")
    iris = (C("#2fb7b0"), C("#2fb7b0"))
    tenues = {}
    cils = True

    def __init__(self):
        self.pose = dict(POSE_REPOS)
        self.cible = dict(POSE_REPOS)
        self.vu = None
        self.cligne = 0.0
        self.prochain_cligne = 2.0
        self.clin = None
        self.prochain_tic = 8.0
        self.tic = None
        self.larmes = []
        self.reg = [0.0, 0.0]

    # ---------- l'animation : poses visées puis lissées
    def animer(self, e, now):
        dt = 0.04 if self.vu is None else max(0.0, min(0.2, now - self.vu))
        self.vu = now
        t = now
        c = dict(POSE_REPOS)
        resp = math.sin(t * 2.1)
        c["epaules"] = 2.5 * resp
        c["corps"] = 1.2 * math.sin(t * 0.7)
        c["tete"] = 2.5 * math.sin(t * 0.55 + 1)
        c["bg"] += 3 * math.sin(t * 0.9)
        c["bd"] -= 3 * math.sin(t * 0.9 + 0.6)
        visage = {"yeux": "normal", "bouche": "sourire", "sourcils": 0.0, "rougir": 0.0, "colere": False,
                  "sueur": False, "larmes": False, "ouvert": 0.0}
        if self.tic and t - self.tic[1] > self.tic[2]:
            self.tic = None
        if not self.tic and t > self.prochain_tic and not e.parle:          # petits gestes au repos
            self.tic = (random.choice(["malice", "tete", "pied", "gratte", "regarde"]), t, 2.4)
            self.prochain_tic = t + random.uniform(9, 20)

        if e.dort:
            c.update(corps=3, tete=16, bg=6, cg=-20, bd=-6, cd=20, epaules=4 * math.sin(t * 1.1))
            visage.update(yeux="ferme", bouche="dodo")
        elif e.vertige:
            c.update(corps=6 * math.sin(t * 5), tete=12 * math.sin(t * 4), bg=40, bd=-40, cg=-30, cd=30)
            visage.update(yeux="spirale", bouche="vague")
        elif e.colere or e.react in ("ecrasee",):
            c.update(bg=55, cg=-115, bd=-55, cd=115, tete=-4, jd=-10 + 8 * abs(math.sin(t * 9)),
                     saut=-3 * abs(math.sin(t * 9)))
            visage.update(yeux="colere", bouche="boude", sourcils=-1.0, colere=True)
        elif e.surprise:
            c.update(bg=158, cg=-12, bd=-158, cd=12, saut=-18, tete=-6)
            visage.update(yeux="surprise", bouche="o", sourcils=1.0)
        elif e.triste:
            c.update(corps=2, tete=12, bg=4, cg=-2, bd=-4, cd=2, epaules=-6 + c["epaules"])
            visage.update(yeux="triste", bouche="triste", sourcils=0.8, larmes=True)
        elif e.timide or e.react in ("timide", "joue", "caresse"):
            c.update(bg=-28, cg=-60, bd=28, cd=60, tete=9, corps=-2, jg=-6, jd=6, gg=10)
            visage.update(yeux="timide", bouche="timide", rougir=1.0, sourcils=0.5)
        elif e.joie or e.react in ("content",):
            h = abs(math.sin(t * 7))
            c.update(bg=150 + 10 * h, cg=-20, bd=-150 - 10 * h, cd=20, saut=-22 * h, tete=-5)
            visage.update(yeux="joie", bouche="grand")
        elif e.react == "salut":
            v = math.sin(e.react_t * 12)
            c.update(bd=-150, cd=25 * v - 5, tete=-6, corps=-2)
            visage.update(yeux="joie", bouche="grand")
        elif e.react in ("reflexion",):
            c.update(bd=-35, cd=150, bg=18, cg=-70, tete=8)
            visage.update(yeux="pense", bouche="hmm", sourcils=0.4)
        elif e.react in ("etirement",):
            c.update(bg=170, cg=-5, bd=-170, cd=5, saut=-6, tete=-8)
            visage.update(yeux="ferme", bouche="baille")
        elif e.react in ("frisson",):
            c.update(bg=-35, cg=-100, bd=35, cd=100, corps=2 * math.sin(t * 40))
            visage.update(yeux="triste", bouche="vague", sueur=False)
        elif e.react in ("eternue",):
            visage.update(yeux="ferme", bouche="o" if e.react_t > 0.9 else "vague")
            c.update(tete=-12 if e.react_t < 0.9 else 10, corps=-3 if e.react_t < 0.9 else 5)
        elif e.musique or e.react in ("danse", "rythme", "fredonne", "pieds"):
            b = math.sin(t * 6.3)
            c.update(bg=140 + 25 * b, cg=-25, bd=-140 + 25 * b, cd=25, hanches=14 * b, corps=6 * b,
                     tete=-8 * b, saut=-10 * abs(b), jg=8 + 10 * b, jd=-8 + 10 * b)
            visage.update(yeux="joie" if b > 0.6 else "normal", bouche="chante")
        elif e.marche:
            m = math.sin(t * 8)
            c.update(jg=22 * m, gg=max(0, -25 * m), jd=-22 * m, gd=max(0, 25 * m), bg=10 - 26 * m,
                     bd=-10 - 26 * m, saut=-5 * abs(math.cos(t * 8)))
        elif e.activite in ("repas", "gouter", "grignote", "boisson", "eau", "lecture", "jeu", "film"):
            c.update(bd=-55, cd=110, bg=50, cg=-110)
        elif e.inactif:
            c.update(tete=10, corps=2)
            visage.update(yeux="mi", bouche="neutre")
        if self.tic and visage["yeux"] == "normal" and not e.parle:
            k, t0 = self.tic[0], self.tic[1]
            d = t - t0
            if k == "malice":
                visage.update(yeux="clin", bouche="malice")
            elif k == "tete":
                c["tete"] += 14 * math.sin(min(1, d / 2.4) * math.pi)
            elif k == "pied":
                c["jd"] = -14 * abs(math.sin(d * 6))
            elif k == "gratte":
                c.update(bd=-165, cd=60 + 15 * math.sin(d * 18))
                visage.update(bouche="hmm", sourcils=0.3)
            elif k == "regarde":
                self.reg_force = (math.sin(d * 2) * 0.9, -0.3)
        if e.parle:                                          # elle fait des gestes en parlant
            g = math.sin(t * 3.3)
            c["bd"] = min(c["bd"], -40 - 25 * g)
            c["cd"] = max(c["cd"], 50 + 20 * g)
            c["tete"] += 3 * math.sin(t * 4.7)
            visage["ouvert"] = e.bouche
            if visage["bouche"] in ("sourire", "neutre", "malice", "hmm"):
                visage["bouche"] = "parle"
        if self.arme_id:
            self.pose_arme(c, e, t)
        self.ajuster_pose(c, visage, e, t)
        # lissage : les membres glissent vers la pose visée
        k = 1 - math.exp(-dt * 9)
        for cle, v in c.items():
            self.pose[cle] = lerp(self.pose[cle], v, k)
        # clignements
        if t > self.prochain_cligne:
            self.cligne = t
            self.prochain_cligne = t + random.uniform(2.5, 6.0) * (0.4 if random.random() < 0.15 else 1)
        bl = t - self.cligne
        visage["paupiere"] = max(0.0, 1 - abs(bl - 0.07) / 0.07) if bl < 0.14 else 0.0
        # le regard suit la souris (en douceur)
        cible = getattr(self, "reg_force", None) if self.tic and self.tic[0] == "regarde" else None
        rx, ry = cible if cible else e.regard
        self.reg[0] = lerp(self.reg[0], rx, 1 - math.exp(-dt * 8))
        self.reg[1] = lerp(self.reg[1], ry, 1 - math.exp(-dt * 8))
        self.pose["regard_tete"] = self.reg[0]
        return visage

    # ---------- le squelette
    def articulations(self):
        P = self.pose
        bassin = QPointF(300 + P["hanches"], 880 + P["saut"])
        cou = ang_pt(bassin, 180 + P["corps"], 370)
        ep_y = -P["epaules"]
        dx = math.cos(math.radians(P["corps"]))
        ep_g = QPointF(cou.x() - 112 * dx, cou.y() + 34 + ep_y)
        ep_d = QPointF(cou.x() + 112 * dx, cou.y() + 34 + ep_y)
        out = {"bassin": bassin, "cou": cou, "ep_g": ep_g, "ep_d": ep_d}
        # angles des membres : positif = vers la GAUCHE de l'écran (le bras gauche s'écarte en +, le droit en −)
        for c, ep, a, k in (("g", ep_g, P["bg"], P["cg"]), ("d", ep_d, P["bd"], P["cd"])):
            a1 = -a + P["corps"]
            a2 = -(a + k) + P["corps"]
            coude = ang_pt(ep, a1, 160)
            main = ang_pt(coude, a2, 145)
            out["coude_" + c], out["main_" + c], out["ang_main_" + c] = coude, main, a2
        for c, dx2, a, k in (("g", -50, P["jg"], P["gg"]), ("d", 50, P["jd"], P["gd"])):
            hanche = QPointF(bassin.x() + dx2, bassin.y() - 10)
            genou = ang_pt(hanche, -a, 272)
            pied = ang_pt(genou, -(a + k), 262)
            out["hanche_" + c], out["genou_" + c], out["pied_" + c] = hanche, genou, pied
        out["tete"] = ang_pt(cou, 180 + P["corps"] + P["tete"], 150)
        return out

    # ---------- le dessin d'une image
    def dessiner(self, p, e, now):
        p.translate(L / 2, H)                     # un peu plus petit, pour que les chapeaux tiennent
        p.scale(0.9, 0.9)
        p.translate(-L / 2, -H)
        visage = self.animer(e, now)
        A = self.articulations()
        tenue = self.tenues.get(e.tenue, self.tenues.get("", {}))
        self.dessin_complet(p, A, visage, tenue, e, now)
        if self.arme_id and not self.arme_integree:          # (Vesper, Ash : l'arme par-dessus, dans la main)
            self.dessiner_arme(p, A, e, now, "d")
            if self.arme_id in pd_armes.DOUBLES:
                self.dessiner_arme(p, A, e, now, "g")

    arme_defaut = ""                  # l'arme qu'il a par défaut ("" = mains libres)
    arme_id = ""                      # celle choisie maintenant
    arme_integree = False             # True : dessin_complet dessine l'arme lui-même (entre le corps et le bras)

    def pose_arme(self, c, e, t):
        """Tenir son arme : posée sur l'épaule au repos, brandie quand il est content / fâché / surpris."""
        if e.dort or e.timide or e.react in ("timide", "joue", "caresse", "reflexion", "etirement", "salut"):
            return
        double = self.arme_id in pd_armes.DOUBLES
        if e.joie or e.colere or e.surprise:
            c.update(bd=-140, cd=-20 if e.joie else -10)              # brandie au-dessus de l'épaule
            if double:
                c.update(bg=140, cg=20)
        elif e.musique:
            c.update(bd=-150 + 20 * math.sin(t * 6.3), cd=10)
            if double:
                c.update(bg=150 + 20 * math.sin(t * 6.3), cg=-10)
        else:
            c.update(bd=-28, cd=128)
            if double:
                c.update(bg=28, cg=-128)

    def angle_arme(self, e):
        """Penchée en arrière sur l'épaule au repos, droite quand il la brandit."""
        if e.joie or e.colere or e.surprise:
            return -12.0 + (8 * math.sin((self.vu or 0) * 10) if e.colere else 0)
        if e.musique:
            return -8.0 + 10 * math.sin((self.vu or 0) * 6)
        return -28.0

    def dessiner_arme(self, p, A, e, now, cote="d"):
        a = pd_armes.ARMES.get(self.arme_id)
        if not a:
            return
        m = A["main_" + cote]
        p.save()
        p.translate(ang_pt(m, A["ang_main_" + cote], 16))
        if cote == "g":
            p.scale(-1, 1)
        p.rotate(self.angle_arme(e))
        k = 0.6 if (e.joie or e.colere or e.surprise or e.musique) else 0.82
        p.scale(k, k)                             # plus petites quand il les lève : elles restent dans l'image
        try:
            a[1](p, e, now)
        finally:
            p.restore()

    def ajuster_pose(self, c, visage, e, t):
        """À la façon de chaque personnage : modifie la pose visée c."""

    # à remplir par chaque personnage
    def dessin_complet(self, p, A, visage, tenue, e, now):
        raise NotImplementedError

    # ---------- pièces communes
    def bras(self, p, A, cote, manche, poignet=None, main=None, longue=True, ombre_c=None):
        ep, coude, m = A["ep_" + cote], A["coude_" + cote], A["main_" + cote]
        haut = capsule(ep, coude, 62, 52)
        bas = capsule(coude, m, 52 if longue else 40, 46 if longue else 34)
        self.main(p, m, A["ang_main_" + cote], main)
        if longue:
            forme(p, haut.united(bas), manche)
            if poignet is not None:
                pg = ang_pt(m, A["ang_main_" + cote] + 180, 22)
                forme(p, capsule(pg, ang_pt(pg, A["ang_main_" + cote], 8), 54, 54), poignet, 5)
        else:
            mi = QPointF(lerp(ep.x(), coude.x(), 0.75), lerp(ep.y(), coude.y(), 0.75))
            forme(p, capsule(mi, coude, 46, 42).united(bas), self.peau)
            forme(p, capsule(ep, mi, 66, 60), manche)

    def main(self, p, m, ang, gant=None):
        c = gant or self.peau
        q = ang_pt(m, ang, 18)
        pa = capsule(ang_pt(q, ang + 180, 12), ang_pt(q, ang, 16), 48, 40)
        pouce = capsule(ang_pt(q, ang + 180, 6), ang_pt(q, ang - 60, 22), 15, 12)
        forme(p, pa.united(pouce), c, 6)

    def jambe(self, p, A, cote, couleur, rayure=None, short=None):
        h, g, pied = A["hanche_" + cote], A["genou_" + cote], A["pied_" + cote]
        jambe = capsule(h, g, 70, 52).united(capsule(g, pied, 52, 40))
        forme(p, jambe, couleur)
        if rayure:
            rayures(p, jambe, h, pied, rayure[0], rayure[1], 30)
            stylo(p)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(jambe)

    def botte(self, p, A, cote, couleur, haut=110, boucle=None, semelle=NOIR):
        g, pied = A["genou_" + cote], A["pied_" + cote]
        dx, dy = pied.x() - g.x(), pied.y() - g.y()
        n = math.hypot(dx, dy) or 1
        ux, uy = dx / n, dy / n
        tige_h = QPointF(pied.x() - ux * haut, pied.y() - uy * haut)
        sens = 1 if cote == "d" else -1
        tige = capsule(tige_h, pied, 66, 64)
        pied_f = QPainterPath()
        pied_f.addEllipse(QPointF(pied.x() + sens * 20, pied.y() + 22), 54, 28)
        forme(p, tige.united(pied_f), couleur)
        sem = QPainterPath()
        sem.addRoundedRect(QRectF(pied.x() + sens * 20 - 58, pied.y() + 38, 116, 16), 7, 7)
        forme(p, sem, semelle, 5)
        revers = capsule(QPointF(tige_h.x() - 34, tige_h.y()), QPointF(tige_h.x() + 34, tige_h.y()), 22, 22)
        forme(p, revers, couleur.darker(125), 5)
        if boucle:
            b = QPainterPath()
            b.addRoundedRect(QRectF(pied.x() - 15, pied.y() - 58, 30, 20), 4, 4)
            forme(p, b, boucle, 5)

    def tete_debut(self, p, A):
        """Place le repère de la tête (centre du visage = 0, 0) ; renvoie le décalage du regard."""
        P = self.pose
        p.save()
        p.translate(A["tete"])
        p.rotate(-(P["corps"] + P["tete"]))
        return P["regard_tete"] * 16

    def visage_forme(self):
        return lisse([pt(0, -165), pt(105, -128), pt(122, -20), pt(102, 70), pt(44, 132), pt(0, 150),
                      pt(-44, 132), pt(-102, 70), pt(-122, -20), pt(-105, -128)], True, 0.2)

    def oreilles(self, p):
        for s in (-1, 1):
            pa = lisse([pt(s * 112, -10), pt(s * 138, -4), pt(s * 134, 34), pt(s * 108, 42)], True, 0.25)
            forme(p, pa, self.peau, 6)

    def visage(self, p, v, tx, e):
        # yeux
        for i, s in enumerate((-1, 1)):
            self.oeil(p, QPointF(s * 54 + tx, 8), s, v, self.iris[i], e)
        # sourcils
        sb = v.get("sourcils", 0.0)
        stylo(p, 8)
        for s in (-1, 1):
            cx = s * 54 + tx
            inner = QPointF(cx - s * 30, -48 + (16 if sb < 0 else -10 * sb))
            outer = QPointF(cx + s * 32, -60 + (-4 if sb < 0 else 6 * sb))
            p.drawLine(inner, outer)
        # nez
        stylo(p, 5)
        p.drawLine(pt(tx * 1.3 + 4, 58), pt(tx * 1.3 - 4, 66))
        self.bouche(p, v, tx)
        if v.get("rougir", 0) > 0 or e.joie:                  # joues hachurées
            stylo(p, 4, C("#ff6f8f"))
            for s in (-1, 1):
                for j in range(4):
                    x = s * 74 + tx + j * 9 - 14
                    p.drawLine(pt(x + 6, 66), pt(x - 2, 82))
        if v.get("colere"):                                    # la marque de colère (une croix qui pulse)
            k = 1 + 0.12 * math.sin(time_pulse(e))
            p.save()
            p.translate(78, -118)
            p.scale(k, k)
            stylo(p, 6, C("#e2384d"))
            for a in (0, 90, 180, 270):
                p.save()
                p.rotate(a + 45)
                pa = QPainterPath()
                pa.moveTo(4, 4)
                pa.quadTo(16, 4, 18, 16)
                p.drawPath(pa)
                p.restore()
            p.restore()
        if v.get("larmes"):
            self.dessiner_larmes(p, tx)

    def oeil(self, p, o, s, v, iris, e):
        typ = v["yeux"]
        pau = v.get("paupiere", 0.0)
        if typ in ("ferme",) or pau > 0.75:
            stylo(p, 8)
            pa = QPainterPath()
            pa.moveTo(o.x() - 30, o.y() + 4)
            pa.quadTo(o.x(), o.y() + 20, o.x() + 30, o.y() + 4)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(pa)
            p.drawLine(QPointF(o.x() + s * 30, o.y() + 4), QPointF(o.x() + s * 40, o.y() - 4))
            return
        if typ == "joie" or (typ == "clin" and s > 0):
            stylo(p, 9)
            pa = QPainterPath()
            pa.moveTo(o.x() - 30, o.y() + 12)
            pa.quadTo(o.x(), o.y() - 26, o.x() + 30, o.y() + 12)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(pa)
            return
        if typ == "spirale":
            stylo(p, 5)
            p.setBrush(QColor("white"))
            p.drawEllipse(o, 34, 38)
            pa = QPainterPath()
            pa.moveTo(o)
            for i in range(1, 40):
                a = i * 0.5 + time_pulse(e) * 3
                r = i * 0.8
                pa.lineTo(o.x() + math.cos(a) * r, o.y() + math.sin(a) * r)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(pa)
            return
        haut = {"surprise": 46, "colere": 28, "triste": 34, "mi": 26, "pense": 38, "timide": 36}.get(typ, 42)
        bas = 34 if typ != "surprise" else 40
        larg = 36 if typ != "surprise" else 40
        # le blanc de l'œil (forme en amande pointue vers l'extérieur)
        pa = lisse([QPointF(o.x() - s * larg, o.y() + 4), QPointF(o.x() - s * 16, o.y() - haut),
                    QPointF(o.x() + s * 22, o.y() - haut + 6), QPointF(o.x() + s * (larg + 8), o.y() - 10),
                    QPointF(o.x() + s * 20, o.y() + bas), QPointF(o.x() - s * 18, o.y() + bas - 2)], True, 0.2)
        forme(p, pa, QColor("white"), 0)
        p.save()
        p.setClipPath(pa)
        gx, gy = self.reg[0] * 13, self.reg[1] * 9
        if typ == "timide":
            gx, gy = -s * 6 - 8, 10
        elif typ == "pense":
            gx, gy = 10, -14
        r = 27 if typ != "surprise" else 21
        ic = QPointF(o.x() + gx, o.y() + gy + 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(iris.darker(140))
        p.drawEllipse(ic, r, r * 1.1)
        p.setBrush(iris)
        p.drawEllipse(ic, r - 6, r * 1.1 - 6)
        p.setBrush(iris.lighter(135))
        p.drawEllipse(QPointF(ic.x(), ic.y() + 9), r - 12, r * 0.6 - 6)
        p.setBrush(NOIR)
        if typ == "colere":
            p.drawEllipse(ic, 6, 14)
        else:
            p.drawEllipse(ic, 11 if typ != "surprise" else 6, 13 if typ != "surprise" else 7)
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(ic.x() - 9, ic.y() - 12), 8, 9)
        p.drawEllipse(QPointF(ic.x() + 9, ic.y() + 10), 4, 4)
        # paupière qui se ferme (clignement, air las, colère)
        ferme = max(pau, {"mi": 0.45, "colere": 0.25, "triste": 0.2}.get(typ, 0.0))
        if ferme > 0:
            p.setBrush(self.peau)
            p.drawRect(QRectF(o.x() - 60, o.y() - haut - 10, 120, (haut + bas + 10) * ferme + 6))
        p.restore()
        # le trait du haut, épais, avec des cils pointus
        stylo(p, 10)
        p.setBrush(Qt.BrushStyle.NoBrush)
        haut_y = o.y() - haut + (haut + bas) * (max(0.0, 0) if typ != "colere" else 0.25)
        pa = QPainterPath()
        pa.moveTo(o.x() - s * larg, o.y() + 4 - (haut + 4) * 0 if typ != "colere" else o.y() - 4)
        pa.quadTo(o.x() - s * 10, haut_y - 6, o.x() + s * (larg + 8), o.y() - 10)
        p.drawPath(pa)
        stylo(p, 7)
        for j, (dx, dy) in enumerate(((12, -16), (20, -6), (16, 6)) if self.cils else ()):
            b = QPointF(o.x() + s * (larg + 2), o.y() - 12 + j * 7)
            p.drawLine(b, QPointF(b.x() + s * dx, b.y() + dy))
        stylo(p, 4)
        p.drawLine(QPointF(o.x() - s * 14, o.y() + bas + 2), QPointF(o.x() + s * 18, o.y() + bas))

    def bouche(self, p, v, tx):
        typ, o = v["bouche"], v.get("ouvert", 0.0)
        c = QPointF(tx * 1.2, 96)
        stylo(p, 6)
        p.setBrush(Qt.BrushStyle.NoBrush)
        rouge = C("#b83a4b")
        if typ == "parle":
            h = 6 + 26 * o
            pa = lisse([QPointF(c.x() - 20, c.y() - 4), QPointF(c.x(), c.y() - 8), QPointF(c.x() + 20, c.y() - 4),
                        QPointF(c.x() + 10, c.y() + h), QPointF(c.x() - 10, c.y() + h)], True, 0.2)
            forme(p, pa, rouge, 6)
            if o > 0.4:
                lg = QPainterPath()
                lg.addEllipse(QPointF(c.x(), c.y() + h - 6), 9, 5)
                forme(p, lg, C("#ff8a9a"), 0)
        elif typ in ("grand", "chante"):
            h = 34 if typ == "grand" else 22 + 10 * abs(math.sin(self.vu * 5))
            pa = QPainterPath()
            pa.moveTo(c.x() - 34, c.y() - 6)
            pa.quadTo(c.x(), c.y() - 2, c.x() + 34, c.y() - 6)
            pa.quadTo(c.x() + 22, c.y() + h, c.x(), c.y() + h)
            pa.quadTo(c.x() - 22, c.y() + h, c.x() - 34, c.y() - 6)
            forme(p, pa, rouge, 6)
            dents = QPainterPath()
            dents.moveTo(c.x() - 24, c.y() - 4)
            dents.lineTo(c.x() + 24, c.y() - 4)
            dents.lineTo(c.x() + 20, c.y() + 5)
            dents.lineTo(c.x() - 20, c.y() + 5)
            dents.closeSubpath()
            forme(p, dents, QColor("white"), 3)
            lg = QPainterPath()
            lg.addEllipse(QPointF(c.x(), c.y() + h - 8), 13, 7)
            forme(p, lg, C("#ff8a9a"), 0)
        elif typ == "o":
            pa = QPainterPath()
            pa.addEllipse(QPointF(c.x(), c.y() + 8), 14, 18)
            forme(p, pa, rouge, 6)
        elif typ == "baille":
            pa = QPainterPath()
            pa.addEllipse(QPointF(c.x(), c.y() + 10), 18, 26)
            forme(p, pa, rouge, 6)
        elif typ == "triste":
            pa = QPainterPath()
            pa.moveTo(c.x() - 22, c.y() + 12)
            pa.quadTo(c.x(), c.y() - 10, c.x() + 22, c.y() + 12)
            p.drawPath(pa)
        elif typ == "boude":
            pa = QPainterPath()
            pa.moveTo(c.x() - 18, c.y() + 6)
            pa.lineTo(c.x() - 6, c.y())
            pa.lineTo(c.x() + 6, c.y() + 6)
            pa.lineTo(c.x() + 18, c.y())
            p.drawPath(pa)
            joue = QPainterPath()
            joue.addEllipse(QPointF(c.x() + 52, c.y() - 16), 20, 16)
            forme(p, joue, self.peau_ombre.lighter(108), 0)
        elif typ == "vague":
            pa = QPainterPath()
            pa.moveTo(c.x() - 22, c.y())
            for i in range(1, 5):
                pa.quadTo(c.x() - 22 + i * 11 - 5.5, c.y() + (8 if i % 2 else -8), c.x() - 22 + i * 11, c.y())
            p.drawPath(pa)
        elif typ == "timide":
            pa = QPainterPath()
            pa.moveTo(c.x() - 14, c.y() + 4)
            pa.quadTo(c.x() - 5, c.y() + 10, c.x(), c.y() + 4)
            pa.quadTo(c.x() + 5, c.y() + 10, c.x() + 14, c.y() + 4)
            p.drawPath(pa)
        elif typ == "hmm":
            p.drawLine(QPointF(c.x() - 14, c.y() + 6), QPointF(c.x() + 12, c.y() + 2))
        elif typ == "dodo":
            pa = QPainterPath()
            pa.addEllipse(QPointF(c.x(), c.y() + 6), 7, 8 + 2 * math.sin(self.vu * 1.1))
            forme(p, pa, rouge, 5)
        elif typ == "malice":
            pa = QPainterPath()
            pa.moveTo(c.x() - 20, c.y() + 2)
            pa.quadTo(c.x() + 4, c.y() + 18, c.x() + 26, c.y() - 8)
            p.drawPath(pa)
            self.croc(p, QPointF(c.x() + 12, c.y() + 6))
        elif typ == "neutre":
            p.drawLine(QPointF(c.x() - 14, c.y() + 4), QPointF(c.x() + 14, c.y() + 4))
        else:                                                # sourire
            pa = QPainterPath()
            pa.moveTo(c.x() - 24, c.y())
            pa.quadTo(c.x(), c.y() + 22, c.x() + 24, c.y())
            p.drawPath(pa)
            self.croc(p, QPointF(c.x() + 10, c.y() + 9))

    def croc(self, p, q):
        pa = poly([QPointF(q.x() - 5, q.y() - 1), QPointF(q.x() + 5, q.y() - 2), QPointF(q.x() + 1, q.y() + 10)])
        forme(p, pa, QColor("white"), 3)

    def dessiner_larmes(self, p, tx):
        t = self.vu or 0
        for s in (-1, 1):
            for j in range(2):
                k = ((t * 0.8 + j * 0.5 + (0.25 if s > 0 else 0)) % 1.0)
                x = s * 64 + tx
                y = 40 + k * 140
                pa = QPainterPath()
                pa.moveTo(x, y - 14)
                pa.quadTo(x + 9, y + 2, x, y + 8)
                pa.quadTo(x - 9, y + 2, x, y - 14)
                forme(p, pa, C("#8fd8ff"), 4)


def time_pulse(e):
    import time
    return time.monotonic() * 6


# =========================================================== VESPER : gardienne de lanternes

def etoile(p, c, r, col):
    pts = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append(QPointF(c.x() + math.cos(a) * rr, c.y() - math.sin(a) * rr))
    forme(p, poly(pts), col, 4)




# =========================================================== les armes


def _eclat(p, x, y, now, col=C("#ffd34d")):
    stylo(p, 5, col)
    for a in range(0, 360, 60):
        r = math.radians(a + now * 200)
        p.drawLine(pt(x + math.cos(r) * 26, y + math.sin(r) * 26), pt(x + math.cos(r) * 44, y + math.sin(r) * 44))


def _grip(p, haut, col=C("#2a2230"), larg=30):
    g = capsule(pt(0, 70), pt(0, haut), larg, larg)
    forme(p, g, col)
    stylo(p, 4, col.lighter(160))
    for y in range(60, int(haut), -16):
        p.drawLine(pt(-larg / 2 + 3, y), pt(larg / 2 - 3, y - 10))
        p.drawLine(pt(larg / 2 - 3, y), pt(-larg / 2 + 3, y - 10))


def katana(p, e, now):
    _grip(p, -40, C("#1d1b22"))
    stylo(p, 4, C("#e8e8f0"))
    for y in range(60, -40, -18):                          # tressage en losanges
        p.drawLine(pt(-12, y), pt(0, y - 9))
        p.drawLine(pt(0, y - 9), pt(12, y))
    tsuba = QPainterPath()
    tsuba.addEllipse(pt(0, -46), 40, 14)
    forme(p, tsuba, C("#c9a24a"), 5)
    lame = lisse([pt(-11, -56), pt(10, -56), pt(22, -300), pt(34, -470), pt(18, -520), pt(6, -470), pt(-8, -300)],
                 True, 0.15)
    forme(p, lame, C("#e6eef2"))
    ombre(p, lisse([pt(4, -60), pt(40, -60), pt(40, -520), pt(16, -520)]), lame, C("#c4d0d8"))
    stylo(p, 3, C("#9fb0bc"))
    pa = QPainterPath()
    pa.moveTo(2, -70)
    for i in range(1, 12):
        pa.lineTo(6 + (4 if i % 2 else -2) + i * 1.4, -70 - i * 36)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(pa)
    if e.joie or e.colere:
        stylo(p, 4, QColor(255, 255, 255, 230))
        p.drawLine(pt(30, -480), pt(60, -510))
        p.drawLine(pt(40, -440), pt(66, -446))


def faux(p, e, now):
    manche = capsule(pt(0, 120), pt(0, -460), 26, 22)
    forme(p, manche, C("#3a2a3a"))
    rayures(p, manche, pt(0, 120), pt(0, -460), C("#3a2a3a"), C("#5a3a5a"), 50)
    stylo(p)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(manche)
    lame = lisse([pt(-6, -440), pt(-60, -500), pt(-190, -520), pt(-300, -470), pt(-220, -480), pt(-120, -460),
                  pt(-40, -420)], True, 0.18)
    forme(p, lame, C("#d8dde4"))
    stylo(p, 9, C("#8a2a4a"))
    pa = QPainterPath()
    pa.moveTo(-40, -428)
    pa.quadTo(-170, -486, -290, -468)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(pa)
    stylo(p)
    p.drawPath(lame)
    oeil = QPainterPath()
    oeil.addEllipse(pt(-40, -470), 16, 12)
    forme(p, oeil, C("#ffd34d"), 4)
    p.setBrush(NOIR)
    p.drawEllipse(pt(-40, -470), 4, 9)


def lance(p, e, now):
    hampe = capsule(pt(0, 120), pt(0, -420), 22, 20)
    forme(p, hampe, C("#8a5a3a"))
    pointe = lisse([pt(0, -560), pt(34, -470), pt(14, -420), pt(-14, -420), pt(-34, -470)], True, 0.1)
    forme(p, pointe, C("#e6eef2"))
    stylo(p, 4, C("#9fb0bc"))
    p.drawLine(pt(0, -548), pt(0, -430))
    b = QPainterPath()
    b.addRoundedRect(QRectF(-22, -430, 44, 20), 6, 6)
    forme(p, b, C("#c9a24a"), 5)
    sw = 20 * math.sin(now * 4)
    for k, col in ((0, C("#e2384d")), (1, C("#ffd34d"))):
        r = QPainterPath()
        r.moveTo(-4, -416)
        r.cubicTo(-40 + sw, -380, 30 + sw, -340, -20 + sw * 1.4 + k * 14, -300)
        stylo(p, 10, col)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(r)


def marteau(p, e, now):
    manche = capsule(pt(0, 100), pt(0, -330), 30, 28)
    forme(p, manche, C("#6b4a32"))
    coutures(p, pt(0, 40), pt(0, 90), 3, 30, 4)
    tete = QPainterPath()
    tete.addRoundedRect(QRectF(-110, -430, 220, 120), 18, 18)
    forme(p, tete, C("#6a6a78"))
    for x in (-110, 110):
        bout = QPainterPath()
        bout.addRoundedRect(QRectF(x - 16, -440, 32, 140), 10, 10)
        forme(p, bout, C("#4a4a56"))
    for x in (-60, 0, 60):
        pic = poly([pt(x - 14, -430), pt(x, -470), pt(x + 14, -430)])
        forme(p, pic, C("#d8dde4"), 5)
    # un crâne rigolo gravé
    c = QPainterPath()
    c.addEllipse(pt(0, -372), 28, 24)
    forme(p, c, C("#f2eee4"), 4)
    p.setBrush(NOIR)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(pt(-10, -376), 6, 7)
    p.drawEllipse(pt(10, -376), 6, 7)
    if e.colere:
        _eclat(p, 0, -470, now)


def pistolet(p, e, now):
    """Un gros pistolet de dessin animé (canon vers le haut)."""
    crosse = lisse([pt(-22, 60), pt(22, 60), pt(26, -20), pt(-26, -20)], True, 0.2)
    forme(p, crosse, C("#3a2a3a"))
    stylo(p, 4, C("#6a4a6a"))
    for y in (40, 20, 0):
        p.drawLine(pt(-14, y), pt(14, y - 6))
    corps = QPainterPath()
    corps.addRoundedRect(QRectF(-34, -150, 68, 140), 14, 14)
    forme(p, corps, C("#2a2a33"))
    canon = QPainterPath()
    canon.addRoundedRect(QRectF(-20, -230, 40, 90), 8, 8)
    forme(p, canon, C("#4a4a56"))
    bouche = QPainterPath()
    bouche.addEllipse(pt(0, -228), 14, 6)
    forme(p, bouche, NOIR, 4)
    for x in (-20, 20):
        b = QPainterPath()
        b.addEllipse(pt(x, -100), 7, 7)
        forme(p, b, C("#c9a24a"), 3)
    etoile(p, pt(0, -60), 14, C("#ffd34d"))
    if e.colere or e.joie:
        k = abs(math.sin(now * 12))
        flamme = poly([pt(-24, -236), pt(0, -290 - 30 * k), pt(24, -236), pt(10, -260), pt(0, -248), pt(-10, -260)])
        forme(p, flamme, C("#ffb03a"), 4)


def kusarigama(p, e, now):
    manche = capsule(pt(0, 80), pt(0, -200), 26, 24)
    forme(p, manche, C("#8a5a3a"))
    lame = lisse([pt(-4, -190), pt(-30, -250), pt(-140, -260), pt(-200, -220), pt(-120, -232), pt(-40, -214)], True, 0.2)
    forme(p, lame, C("#d8dde4"))
    # la chaîne qui pend et le poids qui se balance
    a = math.sin(now * 2.4) * 0.6
    n = 9
    prec = pt(0, 80)
    for i in range(1, n + 1):
        x = math.sin(a) * i * 26
        y = 80 + math.cos(a) * i * 26
        maillon = QPainterPath()
        maillon.addEllipse(pt(x, y), 9 if i % 2 else 6, 6 if i % 2 else 9)
        forme(p, maillon, None, 4)
        prec = pt(x, y)
    poids = QPainterPath()
    poids.addEllipse(prec, 22, 22)
    forme(p, poids, C("#4a4a56"))
    for k in range(4):
        r = math.radians(k * 90 + 45)
        pic = poly([pt(prec.x() + math.cos(r) * 18, prec.y() + math.sin(r) * 18),
                    pt(prec.x() + math.cos(r) * 36, prec.y() + math.sin(r) * 36),
                    pt(prec.x() + math.cos(r + 0.4) * 18, prec.y() + math.sin(r + 0.4) * 18)])
        forme(p, pic, C("#d8dde4"), 3)


def shuriken(p, e, now):
    stylo(p, 5)
    poignee = capsule(pt(0, 60), pt(0, -60), 26, 26)
    forme(p, poignee, C("#2a2230"))
    p.save()
    p.translate(0, -210)
    p.rotate(now * (300 if e.joie or e.colere else 60))
    pts = []
    for i in range(8):
        r = 170 if i % 2 == 0 else 46
        a = math.radians(i * 45)
        pts.append(pt(math.cos(a) * r, math.sin(a) * r))
    forme(p, poly(pts), C("#d8dde4"))
    ombre(p, poly([pt(0, 0), pt(200, 0), pt(200, 200), pt(0, 200)]), poly(pts), C("#aab4bc"))
    stylo(p)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(poly(pts))
    trou = QPainterPath()
    trou.addEllipse(pt(0, 0), 22, 22)
    forme(p, trou, C("#e2384d"), 5)
    p.restore()
    stylo(p, 6)
    p.drawLine(pt(0, -60), pt(0, -188))


def scie(p, e, now):
    """Épée à dents de scie, en zigzag, un peu démoniaque."""
    _grip(p, -30, C("#3a1e2a"))
    garde = poly([pt(-60, -30), pt(60, -30), pt(40, -60), pt(-40, -60)])
    forme(p, garde, C("#8a2a4a"))
    pts = [pt(-26, -60)]
    for i in range(1, 10):
        pts.append(pt(-26 - (16 if i % 2 else 0), -60 - i * 46))
    pts.append(pt(0, -560))
    for i in range(9, 0, -1):
        pts.append(pt(26 + (16 if i % 2 == 0 else 0), -60 - i * 46))
    pts.append(pt(26, -60))
    lame = poly(pts)
    forme(p, lame, C("#2a2a33"))
    p.save()
    p.setClipPath(lame)
    stylo(p, 10, C("#e2384d"))
    p.drawLine(pt(0, -70), pt(0, -540))
    p.restore()
    stylo(p)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(lame)
    oeil = QPainterPath()
    oeil.addEllipse(pt(0, -46), 14, 10)
    forme(p, oeil, C("#ffd34d"), 4)


def eventail(p, e, now):
    ouvert = 1.0 if (e.joie or e.colere or e.musique) else 0.65 + 0.1 * math.sin(now * 2)
    lames = 9
    for i in range(lames):
        a = math.radians(-60 * ouvert + i * (120 * ouvert) / (lames - 1))
        q = poly([pt(0, 0), pt(math.sin(a - 0.08) * 240, -math.cos(a - 0.08) * 240),
                  pt(math.sin(a + 0.08) * 250, -math.cos(a + 0.08) * 250)])
        forme(p, q, C("#e2384d") if i % 2 else C("#1d1b22"), 4)
    stylo(p, 6, C("#d8dde4"))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(-250, -250, 500, 500), int((90 - 60 * ouvert) * 16), int(120 * ouvert * 16))
    pivot = QPainterPath()
    pivot.addEllipse(pt(0, 0), 14, 14)
    forme(p, pivot, C("#c9a24a"), 4)


def guitare(p, e, now):
    """Guitare-hache électrique."""
    manche = capsule(pt(0, 20), pt(0, -360), 30, 26)
    forme(p, manche, C("#5a3a2a"))
    stylo(p, 3, C("#e8e8f0"))
    for x in (-6, 0, 6):
        p.drawLine(pt(x, 0), pt(x, -360))
    tete = poly([pt(-24, -360), pt(24, -360), pt(60, -440), pt(10, -420), pt(-40, -460)])
    forme(p, tete, C("#2a2a33"))
    corps = poly([pt(-110, 40), pt(-60, -80), pt(-10, -30), pt(60, -120), pt(130, -40), pt(90, 60), pt(140, 140),
                  pt(10, 120), pt(-90, 170)])
    forme(p, corps, C("#2aa0e8"))
    ombre(p, poly([pt(0, -200), pt(200, -200), pt(200, 200), pt(0, 200)]), corps, C("#1f7ab3"))
    stylo(p)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(corps)
    eclair = poly([pt(-30, 10), pt(10, 10), pt(-10, 50), pt(30, 50), pt(-20, 120), pt(0, 70), pt(-36, 70)])
    forme(p, eclair, C("#ffd34d"), 4)
    if e.musique or e.joie:
        stylo(p, 5, C("#8af0ff"))
        k = math.sin(now * 20)
        for i in range(3):
            p.drawLine(pt(150 + i * 14, -60 + k * 10 * (i % 2 * 2 - 1)), pt(180 + i * 14, -90 - k * 10))


def ciseaux(p, e, now):
    o = math.radians(10 + (16 if e.colere or e.joie else 6) * abs(math.sin(now * (8 if e.colere else 2))))
    for s in (-1, 1):
        p.save()
        p.rotate(math.degrees(o) * s)
        lame = lisse([pt(-10, -40), pt(10, -40), pt(16 * s + 6, -260), pt(0, -400), pt(-12 * s, -260)], True, 0.1)
        forme(p, lame, C("#d8dde4"))
        anneau = QPainterPath()
        anneau.addEllipse(pt(-s * 34, 30), 34, 40)
        inner = QPainterPath()
        inner.addEllipse(pt(-s * 34, 30), 18, 24)
        forme(p, anneau.subtracted(inner), C("#e2384d") if s < 0 else C("#3fbf5f"))
        p.restore()
    vis = QPainterPath()
    vis.addEllipse(pt(0, -40), 12, 12)
    forme(p, vis, C("#c9a24a"), 4)


def baguette(p, e, now):
    b = capsule(pt(0, 60), pt(0, -260), 18, 12)
    forme(p, b, C("#5a3a2a"))
    rayures(p, b, pt(0, 60), pt(0, -260), C("#5a3a2a"), C("#7a54b5"), 30)
    stylo(p)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(b)
    k = 1 + 0.15 * math.sin(now * 6)
    etoile(p, pt(0, -300), 46 * k, C("#ffd34d"))
    stylo(p, 4, QColor(255, 255, 255, 220))
    for i in range(5):
        a = now * 2 + i * 1.25
        x, y = math.cos(a) * 70, -300 + math.sin(a) * 60
        p.drawLine(pt(x - 6, y), pt(x + 6, y))
        p.drawLine(pt(x, y - 6), pt(x, y + 6))


def fleau(p, e, now):
    """Fléau-lanterne : une lanterne au bout d'une chaîne."""
    manche = capsule(pt(0, 70), pt(0, -150), 28, 26)
    forme(p, manche, C("#2a2230"))
    a = math.sin(now * 2.2) * 0.9
    prec = pt(0, -150)
    for i in range(1, 7):
        x = math.sin(a) * i * 26
        y = -150 - math.cos(a) * i * 26
        m = QPainterPath()
        m.addEllipse(pt(x, y), 8, 6)
        forme(p, m, None, 4)
        prec = pt(x, y)
    p.save()
    p.translate(prec.x(), prec.y() - 40)
    corps = lisse([pt(-36, -40), pt(36, -40), pt(42, 36), pt(-42, 36)], True, 0.12)
    l = 0.75 + 0.25 * math.sin(now * 7)
    forme(p, corps, QColor(255, int(196 + 40 * l), 110))
    haut = poly([pt(-44, -40), pt(44, -40), pt(28, -60), pt(-28, -60)])
    forme(p, haut, C("#2a2230"), 5)
    stylo(p, 4)
    p.drawArc(QRectF(-18, -10, 12, 12), 0, 180 * 16)
    p.drawArc(QRectF(6, -10, 12, 12), 0, 180 * 16)
    p.restore()


# ---- les armes « signature » des personnages déjantés
def cle(p, e, now):
    manche = capsule(pt(0, 80), pt(0, -330), 34, 30)
    forme(p, manche, C("#8a8a96"))
    ombre(p, capsule(pt(10, 80), pt(10, -330), 18, 16), manche, C("#6b6b78"))
    stylo(p, 4)
    for y in range(40, 80, 12):
        p.drawLine(pt(-14, y), pt(14, y))
    tete = lisse([pt(-60, -310), pt(-80, -400), pt(-40, -470), pt(-10, -430), pt(-26, -380), pt(26, -380),
                  pt(10, -430), pt(40, -470), pt(80, -400), pt(60, -310)], True, 0.12)
    forme(p, tete, C("#a0a0ac"))
    for i in range(4):
        d = poly([pt(-20 + i * 12, -380), pt(-14 + i * 12, -364), pt(-8 + i * 12, -380)])
        forme(p, d, QColor("white"), 3)
    boulon = QPainterPath()
    boulon.addEllipse(pt(0, -330), 14, 14)
    forme(p, boulon, C("#e8c55a"), 4)
    if e.colere or e.joie:
        _eclat(p, 0, -420, now)


def sucette(p, e, now):
    baton = capsule(pt(0, 90), pt(0, -300), 26, 24)
    forme(p, baton, QColor("white"))
    rayures(p, baton, pt(0, 90), pt(0, -300), QColor("white"), C("#ff5fa8"), 26)
    stylo(p)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(baton)
    c = pt(0, -390)
    disque = QPainterPath()
    disque.addEllipse(c, 110, 110)
    forme(p, disque, C("#ffe8f3"))
    p.save()
    p.setClipPath(disque)
    stylo(p, 26, C("#ff5fa8"))
    p.setBrush(Qt.BrushStyle.NoBrush)
    sp = QPainterPath()
    sp.moveTo(c)
    rot = now * (5 if e.joie else 1.5)
    for i in range(1, 120):
        a = i * 0.2 + rot
        sp.lineTo(c.x() + math.cos(a) * i, c.y() + math.sin(a) * i)
    p.drawPath(sp)
    p.restore()
    stylo(p)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(c, 110, 110)


def parapluie(p, e, now):
    tsuka = capsule(pt(0, 100), pt(0, -10), 28, 28)
    forme(p, tsuka, C("#e2384d"))
    stylo(p, 4)
    for y in range(90, -6, -18):
        p.drawLine(pt(-14, y), pt(14, y - 10))
        p.drawLine(pt(14, y), pt(-14, y - 10))
    tsuba = QPainterPath()
    tsuba.addEllipse(pt(0, -16), 34, 12)
    forme(p, tsuba, C("#e8c55a"), 5)
    toile = lisse([pt(-22, -26), pt(22, -26), pt(46, -260), pt(10, -390), pt(-10, -390), pt(-46, -260)], True, 0.1)
    forme(p, toile, C("#5b3a8f"))
    rayures(p, toile, pt(-60, -200), pt(60, -200), C("#5b3a8f"), C("#7a54b5"), 24)
    stylo(p)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(toile)
    lame = poly([pt(-6, -386), pt(6, -386), pt(4, -440), pt(-2, -460), pt(-6, -440)])
    forme(p, lame, C("#e6eef2"), 5)


def theiere(p, e, now):
    corps = lisse([pt(-70, -10), pt(-60, -90), pt(60, -90), pt(70, -10), pt(40, 30), pt(-40, 30)], True, 0.2)
    forme(p, corps, C("#c94a6a"))
    couvercle = lisse([pt(-40, -90), pt(-20, -120), pt(20, -120), pt(40, -90)], True, 0.3)
    forme(p, couvercle, C("#a83a56"))
    bouton = QPainterPath()
    bouton.addEllipse(pt(0, -128), 12, 12)
    forme(p, bouton, C("#ffd34d"), 4)
    bec = poly([pt(-66, -40), pt(-150, -96), pt(-170, -84), pt(-160, -70), pt(-70, -10)])
    forme(p, bec, C("#c94a6a"))
    ent = poly([pt(-160, -100), pt(-210, -130), pt(-210, -40), pt(-160, -64)])
    forme(p, ent, C("#c0c0c8"))
    anse = QPainterPath()
    anse.moveTo(66, -70)
    anse.cubicTo(130, -80, 130, 20, 50, 20)
    stylo(p, 14, C("#a83a56"))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(anse)
    if e.joie or e.colere or e.surprise:
        k = abs(math.sin(now * 8))
        r = QPainterPath()
        r.moveTo(-210, -84)
        for i in range(1, 6):
            r.lineTo(-210 - i * 34, -84 + (24 if i % 2 else -24) * k)
        stylo(p, 12, C("#8af0ff"))
        p.drawPath(r)
        stylo(p, 4, QColor("white"))
        p.drawPath(r)
    else:
        stylo(p, 6, QColor(255, 255, 255, 170))
        for i in range(3):
            y = -140 - ((now * 40 + i * 30) % 90)
            p.drawArc(QRectF(-14 + 8 * math.sin(now + i), y, 28, 20), 0, 180 * 16)


def cuillere(p, e, now):
    """Cuillère-massue géante (pour Moka)."""
    manche = capsule(pt(0, 90), pt(0, -260), 26, 30)
    forme(p, manche, C("#c0c0c8"))
    tete = QPainterPath()
    tete.addEllipse(pt(0, -360), 80, 110)
    forme(p, tete, C("#d8dde4"))
    creux = QPainterPath()
    creux.addEllipse(pt(0, -360), 56, 84)
    forme(p, creux, C("#6b3a2a"), 4)
    stylo(p, 6, QColor(255, 255, 255, 200))
    p.drawArc(QRectF(-40, -430, 40, 60), 90 * 16, 90 * 16)
    for k in range(3):                                     # la vapeur du café
        y = -470 - ((now * 30 + k * 30) % 80)
        stylo(p, 5, QColor(255, 255, 255, 150))
        p.drawArc(QRectF(-20 + k * 14, y, 24, 18), 0, 180 * 16)


ARMES = {
    "katana": ("Katana", katana), "faux": ("Faux", faux), "lance": ("Lance à rubans", lance),
    "marteau": ("Marteau à pointes", marteau), "pistolets": ("Pistolets jumeaux", pistolet),
    "kusarigama": ("Faucille à chaîne", kusarigama), "shuriken": ("Shuriken géant", shuriken),
    "scie": ("Épée en dents de scie", scie), "eventails": ("Éventails de combat", eventail),
    "guitare": ("Guitare-hache", guitare), "ciseaux": ("Ciseaux géants", ciseaux),
    "baguette": ("Baguette magique", baguette), "fleau": ("Fléau-lanterne", fleau),
    "cle": ("Clé à molette géante", cle), "sucette": ("Marteau-sucette", sucette),
    "parapluie": ("Parapluie-katana", parapluie), "theiere": ("Pistolet-théière", theiere),
    "cuillere": ("Cuillère-massue", cuillere),
}
DOUBLES = {"pistolets", "eventails"}                        # une dans chaque main


# =========================================================== la base des personnages dessinés
class Dejante(Dessin):
    """Base des déjantés : l'arme est dessinée entre le corps et le bras qui la tient ; accessoires de saison."""
    arme_integree = True

    def dessin_complet(self, p, A, v, T, e, now):
        self.derriere(p, A, T, e, now)
        for c in ("g", "d"):
            self.jambe_tenue(p, A, c, T)
            self.pied(p, A, c, T)
        self.torse(p, A, T)
        self.saison_corps(p, A, e)
        double = self.arme_id in pd_armes.DOUBLES
        if double:
            self.dessiner_arme(p, A, e, now, "g")
        self.bras(p, A, "g", T["manche"], poignet=T.get("poignet"), longue=T.get("longue", True), main=T.get("gant"))
        tx = self.tete_debut(p, A)
        self.oreilles(p)
        forme(p, self.visage_forme(), self.peau)
        ombre(p, lisse([pt(-130, 60), pt(130, 60), pt(130, 200), pt(-130, 200)]), self.visage_forme(),
              QColor(self.peau_ombre.red(), self.peau_ombre.green(), self.peau_ombre.blue(), 120))
        self.visage(p, v, tx, e)
        self.details_visage(p, v, tx, e)
        self.cheveux(p, tx, now, T)
        self.saison_tete(p, e, now)
        p.restore()
        if self.arme_id:
            self.dessiner_arme(p, A, e, now, "d")
        self.bras(p, A, "d", T["manche"], poignet=T.get("poignet"), longue=T.get("longue", True), main=T.get("gant"))
        self.devant(p, A, T, e, now)

    # ---- les tenues de saison : des accessoires par-dessus sa tenue habituelle
    def saison_corps(self, p, A, e):
        if e.tenue in ("hiver", "noel"):
            cou = A["cou"]
            cols = (C("#c2304a"), C("#f2eee4")) if e.tenue == "noel" else (C("#2bb3a7"), C("#1d1b22"))
            tour = QPainterPath()
            tour.addRoundedRect(QRectF(cou.x() - 88, cou.y() - 12, 176, 54), 26, 26)
            forme(p, tour, cols[0])
            rayures(p, tour, QPointF(cou.x() - 88, cou.y()), QPointF(cou.x() + 88, cou.y()), cols[0], cols[1], 26)
            stylo(p)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(tour)
            pan = capsule(QPointF(cou.x() + 44, cou.y() + 30), QPointF(cou.x() + 64, cou.y() + 220), 50, 44)
            forme(p, pan, cols[0])
            rayures(p, pan, QPointF(cou.x() + 44, cou.y() + 30), QPointF(cou.x() + 64, cou.y() + 220), cols[0],
                    cols[1], 26)
            stylo(p)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(pan)

    def saison_tete(self, p, e, now):
        t = e.tenue
        if t == "noel":
            b = lisse([pt(-136, -150), pt(-60, -260), pt(60, -320), pt(176, -320), pt(120, -270), pt(136, -150)],
                      True, 0.1)
            forme(p, b, C("#b3203b"))
            bord = QPainterPath()
            bord.addRoundedRect(QRectF(-156, -176, 312, 46), 20, 20)
            forme(p, bord, C("#f8f5ee"))
            pompon = QPainterPath()
            pompon.addEllipse(pt(176, -320), 28, 28)
            forme(p, pompon, C("#f8f5ee"))
        elif t == "hiver":
            for s in (-1, 1):                               # cache-oreilles en fourrure
                o = QPainterPath()
                o.addEllipse(pt(s * 128, 0), 34, 40)
                forme(p, o, C("#f2eee4"))
            stylo(p, 12, C("#2bb3a7"))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(-128, -190, 256, 380), 0, 180 * 16)
        elif t == "pyjama":
            b = lisse([pt(-134, -150), pt(-40, -280), pt(90, -260), pt(210, -150), pt(180, -90), pt(134, -150)],
                      True, 0.15)
            forme(p, b, C("#9fb8e8"))
            etoile(p, pt(-20, -210), 18, C("#f5e08a"))
            pompon = QPainterPath()
            pompon.addEllipse(pt(188, -86), 22, 22)
            forme(p, pompon, C("#f5e08a"))
        elif t == "ete":
            for s in (-1, 1):
                q = QPainterPath()
                q.addRoundedRect(QRectF(s * 54 - 40, -24, 80, 52), 16, 16)
                forme(p, q, C("#1d2a33"), 6)
                stylo(p, 4, QColor(255, 255, 255, 160))
                p.drawLine(pt(s * 54 - 24, -10), pt(s * 54 - 8, -18))
            stylo(p, 7)
            p.drawLine(pt(-14, 0), pt(14, 0))
        elif t == "halloween":
            bord = QPainterPath()
            bord.addEllipse(pt(0, -170), 230, 40)
            forme(p, bord, C("#2a1d36"))
            pointe = lisse([pt(-110, -176), pt(-70, -300), pt(-20, -390), pt(60, -450), pt(30, -360), pt(110, -176)],
                           True, 0.12)
            forme(p, pointe, C("#2a1d36"))
            band = poly([pt(-104, -186), pt(106, -186), pt(98, -220), pt(-94, -220)])
            forme(p, band, C("#e0763a"), 5)

    # à remplir
    def derriere(self, p, A, T, e, now):
        pass

    def devant(self, p, A, T, e, now):
        pass

    def details_visage(self, p, v, tx, e):
        pass

    def jambe_tenue(self, p, A, c, T):
        self.jambe(p, A, c, T.get("jambe", self.peau), T.get("rayure"))

    def pied(self, p, A, c, T):
        self.botte(p, A, c, T.get("botte", NOIR), T.get("botte_h", 120), T.get("boucle"))


# =========================================================== RIVET : mécano punk

# =========================================================== VIKI, version manga
class VikiManga(Dejante):
    nom = "Viki"
    arme_defaut = ""
    peau, peau_ombre = C("#fbe3d6"), C("#e9bba6")
    iris = (C("#e8902a"), C("#e8902a"))
    LAV, LAV_O = C("#b3a6e0"), C("#8d7cc6")
    tenues = {"": {"manche": C("#efe6d4"), "poignet": C("#e2d6bf"), "jambe": C("#3b2c27"), "rayure": None,
                   "botte": C("#7a4a2e"), "botte_h": 130, "boucle": None}}

    def derriere(self, p, A, T, e, now):
        """Les longs cheveux lavande ondulés, qui bougent un peu."""
        P = self.pose
        p.save()
        p.translate(A["tete"])
        p.rotate(-(P["corps"] + P["tete"]))
        sw = 8 * math.sin(now * 1.6)
        dos = lisse([pt(-140, -90), pt(0, -200), pt(140, -90), pt(160, 60), pt(190 + sw, 200), pt(170 + sw, 330),
                     pt(120, 300), pt(80, 360 + sw), pt(0, 250), pt(-80, 360 - sw), pt(-120, 300), pt(-170 - sw, 330),
                     pt(-190 - sw, 200), pt(-160, 60)], True, 0.2)
        forme(p, dos, self.LAV)
        stylo(p, 5, self.LAV_O)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for s in (-1, 1):                                       # les ondulations
            p.drawArc(QRectF(s * 150 - 40, 140, 80, 120), (90 if s < 0 else -90) * 16, 160 * 16)
        p.restore()

    def torse(self, p, A, T):
        cou, b = A["cou"], A["bassin"]
        eg, ed = A["ep_g"], A["ep_d"]
        forme(p, capsule(QPointF(cou.x(), cou.y() - 40), QPointF(cou.x(), cou.y() + 20), 46, 50), self.peau)
        # le gros pull crème torsadé, ample
        pull = lisse([QPointF(eg.x() + 4, eg.y() - 10), QPointF(ed.x() - 4, ed.y() - 10), QPointF(ed.x() + 4, ed.y() + 150),
                      QPointF(b.x() + 116, b.y() - 70), QPointF(b.x() - 116, b.y() - 70), QPointF(eg.x() - 4, eg.y() + 150)],
                     True, 0.15)
        forme(p, pull, T["manche"])
        p.save()
        p.setClipPath(pull)
        stylo(p, 4, C("#d9ccb2"))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for x in (-70, 70):                                     # les torsades
            for i in range(7):
                y = cou.y() + 60 + i * 34
                p.drawArc(QRectF(cou.x() + x - 18, y, 36, 34), 30 * 16, 120 * 16)
                p.drawArc(QRectF(cou.x() + x - 18, y, 36, 34), 210 * 16, 120 * 16)
        p.restore()
        # col en V sage, bordé de côtes
        v = poly([QPointF(cou.x() - 40, cou.y() + 4), QPointF(cou.x() + 40, cou.y() + 4), QPointF(cou.x(), cou.y() + 70)])
        forme(p, v, self.peau, 5)
        stylo(p, 12, C("#e2d6bf"))
        p.drawLine(QPointF(cou.x() - 44, cou.y() + 2), QPointF(cou.x(), cou.y() + 76))
        p.drawLine(QPointF(cou.x() + 44, cou.y() + 2), QPointF(cou.x(), cou.y() + 76))
        # la jupe plissée bleu marine, ceinture à deux boutons dorés
        jupe = lisse([QPointF(b.x() - 110, b.y() - 80), QPointF(b.x() + 110, b.y() - 80), QPointF(b.x() + 170, b.y() + 130),
                      QPointF(b.x() - 170, b.y() + 130)], True, 0.06)
        forme(p, jupe, C("#26305a"))
        stylo(p, 4, C("#151b3a"))
        for i in range(-3, 4):
            p.drawLine(QPointF(b.x() + i * 30, b.y() - 40), QPointF(b.x() + i * 48, b.y() + 126))
        ceint = QPainterPath()
        ceint.addRoundedRect(QRectF(b.x() - 114, b.y() - 92, 228, 40), 10, 10)
        forme(p, ceint, C("#26305a"), 5)
        for s in (-1, 1):
            bt = QPainterPath()
            bt.addEllipse(QPointF(b.x() + s * 40, b.y() - 72), 9, 9)
            forme(p, bt, C("#c9a24a"), 3)

    def pied(self, p, A, c, T):
        Dejante.pied(self, p, A, c, T)
        pied = A["pied_" + c]                                   # les lacets des bottines
        stylo(p, 4, C("#e8d6b8"))
        for i in range(3):
            y = pied.y() - 30 - i * 26
            p.drawLine(QPointF(pied.x() - 16, y), QPointF(pied.x() + 16, y - 12))
            p.drawLine(QPointF(pied.x() + 16, y), QPointF(pied.x() - 16, y - 12))

    def cheveux(self, p, tx, now, T):
        frange = lisse([pt(-134, -70), pt(-100, -178), pt(0, -204), pt(110, -170), pt(136, -60), pt(132, 60),
                        pt(104, -40), pt(80, -100), pt(40, -60), pt(20, -120), pt(-30, -70), pt(-60, -126),
                        pt(-100, -50), pt(-128, 70)], True, 0.16)
        forme(p, frange, self.LAV)
        stylo(p, 6, QColor(255, 255, 255, 160))
        p.drawArc(QRectF(-80, -190, 130, 60), 30 * 16, 70 * 16)
        # les deux barrettes dorées
        for i in range(2):
            p.save()
            p.translate(84 + i * 18, -110 + i * 6)
            p.rotate(-35)
            bar = QPainterPath()
            bar.addRoundedRect(QRectF(-30, -6, 60, 12), 6, 6)
            forme(p, bar, C("#d8b25a"), 4)
            p.restore()

    def croc(self, p, q):                                       # pas de croc : c'est Viki !
        pass

    def details_visage(self, p, v, tx, e):
        stylo(p, 3, C("#f0a49a"))                               # un léger rose aux joues, toujours
        for s in (-1, 1):
            p.drawLine(pt(s * 76 + tx - 8, 70), pt(s * 76 + tx - 14, 80))
            p.drawLine(pt(s * 76 + tx + 4, 70), pt(s * 76 + tx - 2, 80))



# =========================================================== BRASIER, le coach
class Brasier(Dejante):
    nom = "Brasier"
    arme_defaut = ""
    peau, peau_ombre = C("#e9b48c"), C("#c98d66")
    iris = (C("#3fd0ff"), C("#3fd0ff"))
    cils = False
    GI, GI_O = C("#178a8a"), C("#0f5f60")
    tenues = {"": {"manche": C("#178a8a"), "poignet": C("#e8e2d4"), "jambe": C("#1b1e2b"), "rayure": None,
                   "botte": C("#e8e2d4"), "botte_h": 60, "boucle": None}}
    aura = 0.0                       # 0 = calme, 1 = à fond

    def derriere(self, p, A, T, e, now):
        a = self.aura if getattr(self, 'aura_interne', False) else 0
        if a > 0.02:
            b, tete = A["bassin"], A["tete"]
            cx = (b.x() + tete.x()) / 2
            haut, bas = tete.y() - 330, max(A["pied_g"].y(), A["pied_d"].y()) + 20
            larg = 330 + 60 * a
            rnd = random.Random(int(now * 14))
            for couche, (col, k) in enumerate(((QColor(90, 120, 255, int(70 * a)), 1.0), (QColor(120, 230, 255, int(110 * a)), 0.78),
                                               (QColor(235, 250, 255, int(150 * a)), 0.52))):
                pts = []
                n = 22
                for i in range(n):
                    ang = math.pi * 2 * i / n
                    r = 1.0 + (0.18 * rnd.random() if math.sin(ang) < 0 else 0.04 * rnd.random())
                    x = cx + math.cos(ang) * larg * k * r
                    y = (haut + bas) / 2 + math.sin(ang) * (bas - haut) / 2 * k * r
                    if math.sin(ang) < -0.2:                       # des flammes qui montent
                        y -= (60 + 120 * rnd.random()) * a * k
                    pts.append(QPointF(x, y))
                path = lisse(pts, True, 0.25)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(col)
                p.drawPath(path)
            if a > 0.6:                                            # des éclairs
                p.setPen(QPen(QColor(220, 250, 255, 230), 7))
                for j in range(3):
                    x0 = cx + rnd.uniform(-larg, larg) * 0.9
                    y0 = rnd.uniform(haut, bas)
                    pts = [QPointF(x0, y0)]
                    for s in range(4):
                        pts.append(QPointF(pts[-1].x() + rnd.uniform(-40, 40), pts[-1].y() + rnd.uniform(30, 70)))
                    for u, v in zip(pts, pts[1:]):
                        p.drawLine(u, v)
        # le chignon et les rubans du bandeau, derrière la tête
        P = self.pose
        p.save()
        p.translate(A["tete"])
        p.rotate(-(P["corps"] + P["tete"]))
        sw = 14 * math.sin(now * 5)
        for s, dy in ((1, 0), (1, 34)):
            ruban = lisse([pt(110, -120 + dy), pt(210, -100 + dy + sw), pt(300, -60 + dy - sw), pt(290, -30 + dy),
                           pt(200, -70 + dy + sw), pt(110, -90 + dy)], True, 0.2)
            forme(p, ruban, C("#d7263d"))
        p.restore()

    # ---- une carrure de sportif : épaules larges, taille fine, bras et cuisses musclés
    def articulations(self):
        A = super().articulations()
        cou = A["cou"]
        for c, s in (("g", -1), ("d", 1)):                 # épaules plus larges : les bras suivent
            ep = A["ep_" + c]
            dx = s * 34
            A["ep_" + c] = QPointF(ep.x() + dx, ep.y() + 6)
            for k in ("coude_", "main_"):
                q = A[k + c]
                A[k + c] = QPointF(q.x() + dx, q.y() + 6)
        A["cou"] = cou
        return A

    def bras(self, p, A, cote, manche, poignet=None, main=None, longue=True, ombre_c=None):
        ep, coude, m = A["ep_" + cote], A["coude_" + cote], A["main_" + cote]
        s = -1 if cote == "g" else 1
        self.main(p, m, A["ang_main_" + cote], main)
        avant = capsule(coude, m, 70, 52)
        mi = QPointF(lerp(ep.x(), coude.x(), 0.45), lerp(ep.y(), coude.y(), 0.45))
        dx, dy = coude.x() - ep.x(), coude.y() - ep.y()
        n = math.hypot(dx, dy) or 1
        nx, ny = -dy / n, dx / n                               # perpendiculaire au bras
        if nx * s < 0:
            nx, ny = -nx, -ny
        biceps = QPainterPath()
        biceps.addEllipse(QPointF(mi.x() + nx * 14, mi.y() + ny * 14), 50, 50)
        haut = capsule(ep, coude, 92, 70).united(biceps)
        forme(p, haut.united(avant), self.peau)
        stylo(p, 5, self.peau_ombre.darker(130))                # le relief du biceps et de l'avant-bras
        p.setBrush(Qt.BrushStyle.NoBrush)
        c1 = QPointF(lerp(ep.x(), coude.x(), 0.25) + nx * 30, lerp(ep.y(), coude.y(), 0.25) + ny * 30)
        c2 = QPointF(lerp(ep.x(), coude.x(), 0.8) + nx * 22, lerp(ep.y(), coude.y(), 0.8) + ny * 22)
        q = QPainterPath(c1)
        q.quadTo(QPointF(mi.x() - nx * 6, mi.y() - ny * 6), c2)
        p.drawPath(q)
        delt = QPainterPath()                                   # l'épaule ronde (deltoïde)
        delt.addEllipse(QPointF(ep.x() + s * 4, ep.y() + 22), 52, 50)
        forme(p, delt, self.peau)
        stylo(p, 5, self.peau_ombre.darker(130))
        p.setBrush(Qt.BrushStyle.NoBrush)
        pg = ang_pt(m, A["ang_main_" + cote] + 180, 26)        # le poignet de force
        forme(p, capsule(pg, ang_pt(pg, A["ang_main_" + cote], 14), 60, 58), C("#d7263d"), 5)

    def jambe(self, p, A, cote, couleur, rayure=None, short=None):
        h, g, pied = A["hanche_" + cote], A["genou_" + cote], A["pied_" + cote]
        mollet = QPointF(lerp(g.x(), pied.x(), 0.3), lerp(g.y(), pied.y(), 0.3))
        forme(p, capsule(h, g, 106, 70).united(capsule(g, mollet, 70, 74)).united(capsule(mollet, pied, 74, 46)), couleur)

    def torse(self, p, A, T):
        cou, b = A["cou"], A["bassin"]
        eg, ed = A["ep_g"], A["ep_d"]
        # cou épais et trapèzes
        forme(p, capsule(QPointF(cou.x(), cou.y() - 40), QPointF(cou.x(), cou.y() + 30), 70, 80), self.peau)
        trap = lisse([QPointF(cou.x() - 40, cou.y() - 6), QPointF(eg.x() + 10, eg.y() - 4), QPointF(eg.x() + 30, eg.y() + 40),
                      QPointF(ed.x() - 30, ed.y() + 40), QPointF(ed.x() - 10, ed.y() - 4), QPointF(cou.x() + 40, cou.y() - 6)], True, 0.2)
        forme(p, trap, self.peau)
        # le buste en V : large aux épaules, fin à la taille (débardeur de gi ouvert)
        buste = lisse([QPointF(eg.x() + 4, eg.y() + 10), QPointF(ed.x() - 4, ed.y() + 10), QPointF(ed.x() + 4, ed.y() + 150),
                       QPointF(b.x() + 104, b.y() - 30), QPointF(b.x() - 104, b.y() - 30), QPointF(eg.x() - 4, eg.y() + 150)], True, 0.12)
        forme(p, buste, self.peau)
        # pectoraux et abdos
        stylo(p, 6, self.peau_ombre.darker(135))
        p.setBrush(Qt.BrushStyle.NoBrush)
        y0 = cou.y() + 100
        for s in (-1, 1):
            pec = QPainterPath(QPointF(cou.x() + s * 8, y0 - 40))
            pec.cubicTo(QPointF(cou.x() + s * 30, y0 + 40), QPointF(cou.x() + s * 110, y0 + 46), QPointF(cou.x() + s * 150, y0 - 6))
            p.drawPath(pec)
        p.drawLine(QPointF(cou.x(), y0 + 40), QPointF(cou.x(), b.y() - 80))
        stylo(p, 5, self.peau_ombre.darker(125))
        for k in range(3):
            yy = y0 + 80 + k * 52
            for s in (-1, 1):
                p.drawLine(QPointF(cou.x() + s * 10, yy), QPointF(cou.x() + s * 46, yy - 4))
        # le gi sans manches, croisé et ouvert en V sur le torse
        for s, e in ((-1, eg), (1, ed)):
            pan = lisse([QPointF(e.x() - s * 34, e.y() - 2), QPointF(cou.x() + s * 58, cou.y() + 2),
                         QPointF(cou.x() + s * 70, y0 + 60), QPointF(cou.x() + s * 30, y0 + 210), QPointF(b.x() + s * 36, b.y() - 30),
                         QPointF(b.x() + s * 106, b.y() - 30), QPointF(e.x() + s * 2, e.y() + 150)], True, 0.08)
            forme(p, pan, self.GI)
            stylo(p, 12, self.GI_O)
            q = QPainterPath(QPointF(cou.x() + s * 60, cou.y() + 8))
            q.quadTo(QPointF(cou.x() + s * 76, y0 + 70), QPointF(cou.x() + s * 32, y0 + 204))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(q)
        ceint = QPainterPath()
        ceint.addRoundedRect(QRectF(b.x() - 112, b.y() - 64, 224, 40), 10, 10)
        forme(p, ceint, C("#111111"), 5)
        for s in (-1, 1):                                            # les pans de la ceinture
            pan = poly([QPointF(b.x() + s * 10, b.y() - 34), QPointF(b.x() + s * 40, b.y() + 60), QPointF(b.x() + s * 66, b.y() + 52),
                        QPointF(b.x() + s * 30, b.y() - 34)])
            forme(p, pan, C("#111111"), 4)
        pant = lisse([QPointF(b.x() - 112, b.y() - 30), QPointF(b.x() + 112, b.y() - 30), QPointF(b.x() + 124, b.y() + 60),
                      QPointF(b.x() - 124, b.y() + 60)], True, 0.1)
        forme(p, pant, C("#1b1e2b"))

    def _torse_ancien(self, p, A, T):
        cou, b = A["cou"], A["bassin"]
        eg, ed = A["ep_g"], A["ep_d"]
        forme(p, capsule(QPointF(cou.x(), cou.y() - 40), QPointF(cou.x(), cou.y() + 20), 54, 58), self.peau)
        gi = lisse([QPointF(eg.x() - 6, eg.y() - 10), QPointF(ed.x() + 6, ed.y() - 10), QPointF(ed.x() + 10, ed.y() + 120),
                    QPointF(b.x() + 120, b.y() - 30), QPointF(b.x() - 120, b.y() - 30), QPointF(eg.x() - 10, eg.y() + 120)], True, 0.12)
        forme(p, gi, self.GI)
        v = poly([QPointF(cou.x() - 52, cou.y() + 6), QPointF(cou.x() + 52, cou.y() + 6), QPointF(cou.x() + 10, cou.y() + 150)])
        forme(p, v, self.peau, 5)
        stylo(p, 16, self.GI_O)                                     # le col croisé
        p.drawLine(QPointF(cou.x() - 58, cou.y() + 2), QPointF(cou.x() + 14, cou.y() + 160))
        p.drawLine(QPointF(cou.x() + 58, cou.y() + 2), QPointF(cou.x() - 6, cou.y() + 120))
        ceint = QPainterPath()
        ceint.addRoundedRect(QRectF(b.x() - 124, b.y() - 64, 248, 40), 10, 10)
        forme(p, ceint, C("#111111"), 5)
        for s in (-1, 1):                                            # les pans de la ceinture
            pan = poly([QPointF(b.x() + s * 10, b.y() - 34), QPointF(b.x() + s * 40, b.y() + 60), QPointF(b.x() + s * 66, b.y() + 52),
                        QPointF(b.x() + s * 30, b.y() - 34)])
            forme(p, pan, C("#111111"), 4)
        pant = lisse([QPointF(b.x() - 110, b.y() - 30), QPointF(b.x() + 110, b.y() - 30), QPointF(b.x() + 116, b.y() + 60),
                      QPointF(b.x() - 116, b.y() + 60)], True, 0.1)
        forme(p, pant, C("#1b1e2b"))

    def cheveux(self, p, tx, now, T):
        # cheveux argentés coiffés en arrière en mèches, petite queue haute, bandeau rouge
        sw = 4 * math.sin(now * 6)
        queue = lisse([pt(-26, -196), pt(-40, -268), pt(-10, -318 + sw), pt(30, -300 + sw), pt(36, -250), pt(26, -196)], True, 0.2)
        forme(p, queue, C("#dfe3ee"))
        pts = [pt(-140, -20), pt(-160, -110), pt(-196, -150), pt(-130, -170), pt(-150, -236), pt(-80, -206),
               pt(-60, -268), pt(-10, -214), pt(40, -270), pt(64, -208), pt(130, -246), pt(122, -172), pt(196, -160),
               pt(150, -110), pt(140, -20), pt(112, -84), pt(70, -116), pt(0, -112), pt(-70, -116), pt(-112, -84)]
        masse = poly(pts)
        forme(p, masse, C("#dfe3ee"))
        ombre(p, poly([pt(-220, -40), pt(220, -40), pt(220, -140), pt(-220, -120)]), masse, C("#aab3cc"))
        stylo(p, 4, C("#aab3cc"))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for x0, x1 in ((-90, -120), (-30, -50), (30, 52), (90, 116)):
            p.drawLine(pt(x0, -120), pt(x1, -196))
        band = lisse([pt(-146, -120), pt(146, -120), pt(146, -84), pt(-146, -84)], True, 0.1)
        forme(p, band, C("#d7263d"))
        nd = QPainterPath()
        nd.addEllipse(pt(132, -102), 20, 18)
        forme(p, nd, C("#b51d31"), 4)

    def details_visage(self, p, v, tx, e):
        stylo(p, 4, self.peau_ombre)                                # une petite cicatrice au sourcil
        p.drawLine(pt(-70 + tx, -54), pt(-56 + tx, -30))

    def croc(self, p, q):
        pass


DESSINS = {"viki": VikiManga, "brasier": Brasier}
pd_armes = sys.modules[__name__]


# =========================================================== le « rendu » branché dans Viki
class Rendu:
    """Ce que Viki appelle à chaque image : frame(now, w, h, dpr) -> QPixmap."""
    fps = 24
    visage = True                    # Viki ne dessine pas ses propres yeux / bouche par-dessus

    def __init__(self, comp, dossier, fiche, choix_arme=None, classes=None):
        self.comp = comp
        cls = (classes or DESSINS).get(str(fiche.get("dessin", "")).lower(), VikiManga)
        self.d = cls()
        self.nom = fiche.get("name", cls.nom)
        self.choix_arme = choix_arme                 # fonction(nom) -> id d'arme, "" ou None (= celle par défaut)

    def frame(self, now, w, h, dpr=1.0):
        w, h = max(1, int(w)), max(1, int(h))
        pm = QPixmap(int(w * dpr), int(h * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(w / L, h / H)
        try:
            a = self.choix_arme(self.nom) if self.choix_arme else None
            self.d.arme_id = self.d.arme_defaut if a is None else a
            self.d.dessiner(p, Etat(self.comp, now), now)
        finally:
            p.end()
        return pm


def image_fixe(nom, tenue="", taille=(600, 1500), classes=None, arme=None):
    """Une image immobile du personnage (pour la galerie, la zone de clic…)."""
    from PyQt6.QtGui import QImage
    d = (classes or DESSINS)[nom]()
    d.arme_id = d.arme_defaut if arme is None else arme
    img = QImage(taille[0], taille[1], QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(taille[0] / L, taille[1] / H)

    class _E:
        parle = dort = joie = surprise = triste = colere = timide = vertige = musique = marche = inactif = False
        bouche, react, react_t, activite, regard = 0.0, "", 0.0, "", (0.0, 0.0)
    e = _E()
    e.tenue = tenue
    d.prochain_cligne = d.prochain_tic = 1e9
    for i in range(60):                                       # laisse la pose se poser
        d.animer(e, 100 + i * 0.05)
    d.vu = None
    p.translate(L / 2, H)
    p.scale(0.9, 0.9)
    p.translate(-L / 2, -H)
    A = d.articulations()
    d.dessin_complet(p, A, {"yeux": "normal", "bouche": "sourire", "sourcils": 0.0, "paupiere": 0.0},
                     d.tenues.get(tenue, d.tenues[""]), e, 100.0)
    if d.arme_id and not d.arme_integree:
        d.dessiner_arme(p, A, e, 100.0, "d")
    p.end()
    return img
