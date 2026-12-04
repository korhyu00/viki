"""🎨 Personnages dessinés en code (style gothique-rigolo : gros traits noirs, formes pointues, coutures).

Pas d'image : chaque image est dessinée à la volée, avec un squelette (tête, bras, jambes) qui bouge, un visage
qui change d'expression, des yeux qui suivent la souris, et des tenues. Deux personnages originaux :
  • Vesper — gardienne de lanternes (fille)
  • Ash    — apprenti sorcier maladroit (garçon)

character.json : "type": "dessine", "dessin": "vesper" | "ash", "yeux": 0, "bouche": false
Les tenues sont des dossiers tenues/<nom>/tenue.json (comme les autres personnages) : le dessin lit
le nom du dossier choisi (hiver, noel, pyjama, ete, halloween…).
"""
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
            import pd_armes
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
        import pd_armes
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
        import pd_armes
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
class Vesper(Dessin):
    nom = "Vesper"
    peau, peau_ombre = C("#ffe6d8"), C("#efb8a6")
    iris = (C("#2bc4b6"), C("#f0b43c"))                    # un œil sarcelle, un œil doré
    CHEV, CHEV2, CHEV_OMBRE = C("#1e1a2e"), C("#2bb3a7"), C("#120f1d")
    tenues = {
        "": {"haut": C("#4b2f6b"), "haut2": C("#352049"), "bas": C("#2a1d36"), "collant": (C("#1c1726"), C("#2bb3a7")),
             "botte": C("#2a2230"), "boucle": C("#d9c27a"), "capuche": "chauve-souris", "coeur": C("#e2475f")},
        "hiver": {"haut": C("#1f6f6a"), "haut2": C("#185752"), "bas": C("#2a1d36"),
                  "collant": (C("#2a1d36"), C("#2a1d36")), "botte": C("#5a3a2a"), "boucle": C("#d9c27a"),
                  "echarpe": (C("#c2304a"), C("#2a1d36")), "bonnet": C("#c2304a"), "manteau": True},
        "noel": {"haut": C("#a4243b"), "haut2": C("#7d1a2c"), "bas": C("#a4243b"), "collant": (C("#1c1726"), C("#f4f1ea")),
                 "botte": C("#1c1726"), "boucle": C("#e8c55a"), "fourrure": C("#f8f5ee"), "chapeau": "noel"},
        "pyjama": {"haut": C("#6c5aa8"), "haut2": C("#55468a"), "bas": C("#6c5aa8"), "collant": (C("#6c5aa8"), C("#6c5aa8")),
                   "botte": C("#f2d7e6"), "pantoufle": True, "capuche": "pyjama", "lunes": True},
        "ete": {"haut": C("#f2f0e6"), "haut2": C("#d9d5c5"), "bas": C("#2bb3a7"), "collant": None, "botte": C("#2a2230"),
                "sandale": True, "lunettes": True, "court": True},
        "halloween": {"haut": C("#2a1d36"), "haut2": C("#1c1426"), "bas": C("#e0763a"),
                      "collant": (C("#1c1726"), C("#e0763a")), "botte": C("#1c1726"), "boucle": C("#d9c27a"),
                      "chapeau": "sorciere", "cape": C("#3b2352")},
    }

    def dessin_complet(self, p, A, v, T, e, now):
        self.lanterne(p, A, e, now, devant=False)
        if T.get("cape"):
            self.cape(p, A, T["cape"])
        self.cheveux_arriere(p, A)
        # jambes
        for c in ("g", "d"):
            if T.get("collant"):
                self.jambe(p, A, c, T["collant"][0], T["collant"] if T["collant"][0] != T["collant"][1] else None)
            else:
                self.jambe(p, A, c, self.peau)
            if T.get("pantoufle"):
                self.pantoufle(p, A, c, T["botte"])
            elif T.get("sandale"):
                self.sandale(p, A, c, T["botte"])
            else:
                self.botte(p, A, c, T["botte"], 120, T.get("boucle"))
        self.torse(p, A, T)
        for c in ("g", "d"):
            longue = not T.get("court")
            self.bras(p, A, c, T["haut"], poignet=T.get("fourrure") or T["haut2"], longue=longue)
        if T.get("echarpe"):
            self.echarpe(p, A, T["echarpe"])
        # tête
        tx = self.tete_debut(p, A)
        self.oreilles(p)
        forme(p, self.visage_forme(), self.peau)
        ombre(p, lisse([pt(-130, 60), pt(130, 60), pt(130, 200), pt(-130, 200)]), self.visage_forme(),
              QColor(239, 184, 166, 120))
        self.visage(p, v, tx, e)
        self.cheveux_avant(p, tx)
        self.chapeau(p, T, tx)
        p.restore()
        self.lanterne(p, A, e, now, devant=True)

    # ---- cheveux : carré asymétrique noir, pointes sarcelle
    def cheveux_arriere(self, p, A):
        p.save()
        p.translate(A["tete"])
        p.rotate(-(self.pose["corps"] + self.pose["tete"]))
        sw = 6 * math.sin((self.vu or 0) * 1.6)
        pa = lisse([pt(-150, -60), pt(-128, -175), pt(0, -215), pt(130, -170), pt(148, -60), pt(142, 60),
                    pt(118 + sw * 0.4, 120), pt(84, 90), pt(-70, 120), pt(-120 + sw, 240), pt(-158 + sw, 300),
                    pt(-150 + sw, 190), pt(-178 + sw, 210), pt(-160, 80)], True, 0.16)
        forme(p, pa, self.CHEV)
        pointes = poly([pt(-158 + sw, 300), pt(-150 + sw, 190), pt(-178 + sw, 210), pt(-170, 160), pt(-140, 220)])
        forme(p, pointes, self.CHEV2, 5)
        p.restore()

    def cheveux_avant(self, p, tx):
        mx = tx * 0.6
        frange = lisse([pt(-128, -110), pt(-60, -190), pt(40, -200), pt(126, -130), pt(132, -40),
                        pt(106 + mx, -58), pt(96 + mx, 0), pt(72 + mx, -64), pt(40 + mx, -40), pt(30 + mx, -92),
                        pt(-10 + mx, -34), pt(-26 + mx, -96), pt(-70 + mx, -46), pt(-80 + mx, -100),
                        pt(-118, 20), pt(-130, -40)], True, 0.12)
        forme(p, frange, self.CHEV)
        ombre(p, lisse([pt(-60, -120), pt(80, -150), pt(120, -80), pt(-60, -60)]), frange, self.CHEV_OMBRE)
        stylo(p, 6, QColor(255, 255, 255, 170))                  # reflet
        p.drawArc(QRectF(-80, -186, 120, 70), 30 * 16, 60 * 16)
        meche = poly([pt(-118, 20), pt(-130, -40), pt(-146, 60), pt(-128, 110)])
        forme(p, meche, self.CHEV2, 5)
        # barrette chauve-souris
        p.save()
        p.translate(-96, -122)
        p.rotate(-18)
        ch = poly([pt(-26, 0), pt(-18, -12), pt(-8, -4), pt(0, -14), pt(8, -4), pt(18, -12), pt(26, 0),
                   pt(14, 4), pt(0, 12), pt(-14, 4)])
        forme(p, ch, C("#c64a8a"), 4)
        p.restore()

    def chapeau(self, p, T, tx):
        if T.get("bonnet"):
            b = lisse([pt(-136, -110), pt(-110, -220), pt(0, -262), pt(112, -222), pt(138, -110)], True, 0.2)
            forme(p, b, T["bonnet"])
            bord = QPainterPath()
            bord.addRoundedRect(QRectF(-148, -132, 296, 44), 18, 18)
            forme(p, bord, C("#2a1d36"))
            pompon = QPainterPath()
            pompon.addEllipse(pt(20, -268), 30, 30)
            forme(p, pompon, C("#f4f1ea"))
        ch = T.get("chapeau")
        if ch == "noel":
            b = lisse([pt(-130, -120), pt(-60, -230), pt(40, -300), pt(150, -330), pt(110, -260), pt(126, -120)],
                      True, 0.1)
            forme(p, b, C("#b3203b"))
            bord = QPainterPath()
            bord.addRoundedRect(QRectF(-150, -146, 300, 46), 20, 20)
            forme(p, bord, C("#f8f5ee"))
            pompon = QPainterPath()
            pompon.addEllipse(pt(150, -330), 28, 28)
            forme(p, pompon, C("#f8f5ee"))
        elif ch == "sorciere":
            bord = QPainterPath()
            bord.addEllipse(pt(0, -134), 230, 40)
            forme(p, bord, C("#2a1d36"))
            pointe = lisse([pt(-110, -140), pt(-70, -260), pt(-20, -360), pt(60, -420), pt(30, -330), pt(110, -140)],
                           True, 0.12)
            forme(p, pointe, C("#2a1d36"))
            band = poly([pt(-104, -150), pt(106, -150), pt(98, -186), pt(-94, -186)])
            forme(p, band, C("#e0763a"), 5)
            coutures(p, pt(-60, -200), pt(-20, -300), 3)
        if T.get("capuche") == "pyjama":
            for s in (-1, 1):
                o = poly([pt(s * 70, -180), pt(s * 130, -270), pt(s * 140, -150)])
                forme(p, o, C("#6c5aa8"))
        if T.get("lunettes"):
            for s in (-1, 1):
                q = QPainterPath()
                q.addRoundedRect(QRectF(s * 56 - 34 - 0, -176, 68, 40), 14, 14)
                forme(p, q, C("#20313a"), 6)
            stylo(p, 6)
            p.drawLine(pt(-22, -158), pt(22, -158))

    def torse(self, p, A, T):
        cou, bassin = A["cou"], A["bassin"]
        eg, ed = A["ep_g"], A["ep_d"]
        # cou
        forme(p, capsule(QPointF(cou.x(), cou.y() - 40), QPointF(cou.x(), cou.y() + 20), 50, 54), self.peau)
        if T.get("court"):
            corps = lisse([QPointF(eg.x() + 10, eg.y() - 12), QPointF(ed.x() - 10, ed.y() - 12),
                           QPointF(ed.x() - 22, ed.y() + 150), QPointF(bassin.x() + 80, bassin.y() - 110),
                           QPointF(bassin.x() - 80, bassin.y() - 110), QPointF(eg.x() + 22, eg.y() + 150)], True, 0.14)
            forme(p, corps, T["haut"])
            ventre = capsule(QPointF(bassin.x(), bassin.y() - 130), QPointF(bassin.x(), bassin.y() - 60), 150, 140)
            forme(p, ventre, self.peau)
            short = lisse([QPointF(bassin.x() - 92, bassin.y() - 80), QPointF(bassin.x() + 92, bassin.y() - 80),
                           QPointF(bassin.x() + 110, bassin.y() + 70), QPointF(bassin.x() + 8, bassin.y() + 74),
                           QPointF(bassin.x(), bassin.y() + 30), QPointF(bassin.x() - 8, bassin.y() + 74),
                           QPointF(bassin.x() - 110, bassin.y() + 70)], True, 0.1)
            forme(p, short, T["bas"])
            return
        # le sweat long (ou le manteau, la robe) jusqu'à mi-cuisse
        bas_y = bassin.y() + 150
        corps = lisse([QPointF(eg.x() + 4, eg.y() - 18), QPointF(cou.x(), cou.y() + 10), QPointF(ed.x() - 4, ed.y() - 18),
                       QPointF(ed.x() - 22, ed.y() + 120), QPointF(bassin.x() + 120, bas_y - 10),
                       QPointF(bassin.x() + 60, bas_y + 14), QPointF(bassin.x(), bas_y),
                       QPointF(bassin.x() - 60, bas_y + 16), QPointF(bassin.x() - 120, bas_y - 8),
                       QPointF(eg.x() + 22, eg.y() + 120)], True, 0.14)
        forme(p, corps, T["haut"])
        ombre(p, capsule(QPointF(bassin.x() + 120, cou.y()), QPointF(bassin.x() + 130, bas_y), 120, 130), corps,
              T["haut2"])
        # bas en dents de scie (gothique)
        zig = [QPointF(bassin.x() - 128 + i * 32, bas_y - 8 + (16 if i % 2 else 0)) for i in range(9)]
        stylo(p, 5)
        for a, b in zip(zig, zig[1:]):
            p.drawLine(a, b)
        if T.get("fourrure"):
            f = QPainterPath()
            f.addRoundedRect(QRectF(bassin.x() - 136, bas_y - 26, 272, 40), 20, 20)
            forme(p, f, T["fourrure"])
            col = QPainterPath()
            col.addRoundedRect(QRectF(cou.x() - 80, cou.y() + 6, 160, 38), 18, 18)
            forme(p, col, T["fourrure"])
        if T.get("manteau"):
            stylo(p, 6)
            p.drawLine(QPointF(cou.x() + 6, cou.y() + 30), QPointF(bassin.x() + 6, bas_y))
            for i in range(4):
                b = QPainterPath()
                b.addEllipse(QPointF(cou.x() + 24, cou.y() + 90 + i * 85), 9, 9)
                forme(p, b, C("#d9c27a"), 4)
        if T.get("coeur"):                                   # cœur cousu sur la poitrine
            c = QPointF(cou.x() - 52, cou.y() + 120)
            h = QPainterPath()
            h.moveTo(c.x(), c.y() + 26)
            h.cubicTo(c.x() - 44, c.y() - 4, c.x() - 18, c.y() - 34, c.x(), c.y() - 12)
            h.cubicTo(c.x() + 18, c.y() - 34, c.x() + 44, c.y() - 4, c.x(), c.y() + 26)
            forme(p, h, T["coeur"], 5)
            coutures(p, QPointF(c.x() - 18, c.y() - 16), QPointF(c.x() + 14, c.y() + 10), 3, 10, 3)
        if T.get("lunes"):
            for (dx, dy) in ((-60, 90), (50, 180), (-30, 270), (70, 330)):
                m = QPainterPath()
                m.addEllipse(QPointF(cou.x() + dx, cou.y() + dy), 16, 16)
                n = QPainterPath()
                n.addEllipse(QPointF(cou.x() + dx + 8, cou.y() + dy - 5), 14, 14)
                forme(p, m.subtracted(n), C("#f5e08a"), 3)
        if T.get("capuche") == "chauve-souris":            # la capuche tombée, en ailes de chauve-souris
            for s in (-1, 1):
                w = poly([QPointF(cou.x() + s * 40, cou.y() + 4), QPointF(cou.x() + s * 150, cou.y() - 40),
                          QPointF(cou.x() + s * 128, cou.y() + 10), QPointF(cou.x() + s * 110, cou.y() - 8),
                          QPointF(cou.x() + s * 92, cou.y() + 30)])
                forme(p, w, T["haut2"], 6)

    def cape(self, p, A, c):
        cou, bassin = A["cou"], A["bassin"]
        sw = 10 * math.sin((self.vu or 0) * 1.4)
        pa = lisse([QPointF(cou.x() - 110, cou.y() + 20), QPointF(cou.x() + 110, cou.y() + 20),
                    QPointF(bassin.x() + 190 + sw, bassin.y() + 330), QPointF(bassin.x() + 60, bassin.y() + 300),
                    QPointF(bassin.x() - 60, bassin.y() + 330), QPointF(bassin.x() - 190 + sw, bassin.y() + 300)],
                   True, 0.14)
        forme(p, pa, c)

    def echarpe(self, p, A, cols):
        cou = A["cou"]
        tour = QPainterPath()
        tour.addRoundedRect(QRectF(cou.x() - 86, cou.y() - 14, 172, 56), 26, 26)
        forme(p, tour, cols[0])
        rayures(p, tour, QPointF(cou.x() - 86, cou.y()), QPointF(cou.x() + 86, cou.y()), cols[0], cols[1], 24)
        stylo(p)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(tour)
        sw = 8 * math.sin((self.vu or 0) * 2)
        pan = capsule(QPointF(cou.x() + 40, cou.y() + 30), QPointF(cou.x() + 70 + sw, cou.y() + 230), 52, 46)
        forme(p, pan, cols[0])
        rayures(p, pan, QPointF(cou.x() + 40, cou.y() + 30), QPointF(cou.x() + 70 + sw, cou.y() + 230),
                cols[0], cols[1], 26)
        stylo(p)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(pan)

    def pantoufle(self, p, A, c, col):
        pied = A["pied_" + c]
        s = 1 if c == "d" else -1
        pa = lisse([QPointF(pied.x() - 40 * s, pied.y() - 18), QPointF(pied.x() + 50 * s, pied.y() - 10),
                    QPointF(pied.x() + 62 * s, pied.y() + 34), QPointF(pied.x() - 46 * s, pied.y() + 40)], True, 0.3)
        forme(p, pa, col)
        for k in (-1, 1):
            o = poly([QPointF(pied.x() + (10 + 14 * k) * s, pied.y() - 12), QPointF(pied.x() + (16 + 22 * k) * s,
                                                                               pied.y() - 46),
                      QPointF(pied.x() + (24 + 14 * k) * s, pied.y() - 14)])
            forme(p, o, col, 5)

    def sandale(self, p, A, c, col):
        pied = A["pied_" + c]
        s = 1 if c == "d" else -1
        pa = lisse([QPointF(pied.x() - 30 * s, pied.y() - 10), QPointF(pied.x() + 44 * s, pied.y() + 2),
                    QPointF(pied.x() + 50 * s, pied.y() + 30), QPointF(pied.x() - 36 * s, pied.y() + 34)], True, 0.3)
        forme(p, pa, self.peau)
        sem = QPainterPath()
        sem.addRoundedRect(QRectF(pied.x() - 44, pied.y() + 28, 96, 14), 6, 6)
        forme(p, sem, col, 5)
        stylo(p, 8, col)
        p.drawLine(QPointF(pied.x() - 26, pied.y() + 6), QPointF(pied.x() + 30, pied.y() + 12))

    def lanterne(self, p, A, e, now, devant):
        """Sa petite lanterne qui flotte, avec un visage."""
        c = A["ep_d"]
        x = c.x() + 118 + 10 * math.sin(now * 0.9)
        y = c.y() - 60 + 18 * math.sin(now * 1.7)
        if devant != (math.sin(now * 0.45) > 0.85):
            return
        p.save()
        p.translate(x, y)
        p.rotate(6 * math.sin(now * 1.7))
        stylo(p, 5)
        p.drawLine(pt(0, -70), pt(0, -46))
        anse = QPainterPath()
        anse.addEllipse(pt(0, -78), 12, 10)
        forme(p, anse, None, 5)
        corps = lisse([pt(-36, -46), pt(36, -46), pt(42, 30), pt(-42, 30)], True, 0.12)
        lueur = 0.75 + 0.25 * math.sin(now * 7) * math.sin(now * 3.3)
        forme(p, corps, QColor(255, int(196 + 40 * lueur), 110))
        stylo(p, 5)
        for xx in (-14, 14):
            p.drawLine(pt(xx, -46), pt(xx * 1.15, 30))
        haut = poly([pt(-46, -46), pt(46, -46), pt(30, -64), pt(-30, -64)])
        forme(p, haut, C("#2a2230"), 5)
        bas = QPainterPath()
        bas.addRoundedRect(QRectF(-48, 28, 96, 16), 6, 6)
        forme(p, bas, C("#2a2230"), 5)
        stylo(p, 4)
        if e.dort:
            p.drawLine(pt(-14, -8), pt(-6, -8))
            p.drawLine(pt(6, -8), pt(14, -8))
        else:
            p.drawArc(QRectF(-18, -16, 12, 12), 0, 180 * 16)
            p.drawArc(QRectF(6, -16, 12, 12), 0, 180 * 16)
        p.drawArc(QRectF(-8, -2, 16, 12), 180 * 16, 180 * 16)
        p.restore()


# =========================================================== ASH : apprenti sorcier maladroit
class Ash(Dessin):
    nom = "Ash"
    peau, peau_ombre = C("#f6d2b4"), C("#e0a982")
    iris = (C("#7a4fd0"), C("#7a4fd0"))
    cils = False
    CHEV, CHEV2, CHEV_OMBRE = C("#d9572b"), C("#2b1a20"), C("#a73f1d")
    tenues = {
        "": {"chemise": C("#efe9da"), "gilet": C("#3c5b4a"), "short": C("#4a3a5e"), "chaussette": (C("#ece4d2"), C("#7a4fd0")),
             "chaussure": C("#3a2a24"), "echarpe": (C("#7a4fd0"), C("#5fae6a")), "chapeau": "apprenti"},
        "hiver": {"chemise": C("#3c5b4a"), "gilet": C("#2e4a3c"), "short": C("#3a2f4a"), "long": True,
                  "chaussette": (C("#3a2f4a"), C("#3a2f4a")), "chaussure": C("#5a3a2a"),
                  "echarpe": (C("#c2304a"), C("#f2eee4")), "chapeau": "bonnet", "moufles": C("#c2304a")},
        "noel": {"chemise": C("#b3203b"), "gilet": C("#b3203b"), "short": C("#2e4a3c"), "long": True,
                 "chaussette": (C("#2e4a3c"), C("#2e4a3c")), "chaussure": C("#2b1a20"), "pull_noel": True,
                 "chapeau": "noel"},
        "pyjama": {"chemise": C("#7fb3d8"), "gilet": C("#7fb3d8"), "short": C("#7fb3d8"), "long": True,
                   "rayure": C("#f2eee4"), "chaussette": (C("#7fb3d8"), C("#7fb3d8")), "chaussure": C("#f2eee4"),
                   "chapeau": "nuit"},
        "ete": {"chemise": C("#f6c84c"), "gilet": None, "short": C("#2b7bb5"), "court": True,
                "chaussette": None, "chaussure": C("#e9e4d6"), "chapeau": "casquette"},
        "halloween": {"chemise": C("#1c1726"), "gilet": C("#1c1726"), "short": C("#1c1726"), "long": True,
                      "os": True, "chaussette": (C("#1c1726"), C("#1c1726")), "chaussure": C("#1c1726"),
                      "chapeau": "citrouille"},
    }

    def dessin_complet(self, p, A, v, T, e, now):
        self.grimoire(p, A, e, now, devant=False)
        for c in ("g", "d"):
            if T.get("long"):
                self.jambe(p, A, c, T["short"])
                if T.get("rayure"):
                    self.jambe(p, A, c, T["short"], (T["short"], T["rayure"]))
                if T.get("os"):
                    self.os_jambe(p, A, c)
            else:
                self.jambe(p, A, c, self.peau)
                if T.get("chaussette"):
                    self.chaussette(p, A, c, T["chaussette"])
            self.chaussure(p, A, c, T["chaussure"])
        self.torse(p, A, T)
        for c in ("g", "d"):
            court = T.get("court")
            self.bras(p, A, c, T["chemise"], poignet=T["chemise"].darker(115), longue=not court,
                      main=T.get("moufles"))
            if T.get("os") and not court:
                self.os_bras(p, A, c)
        if T.get("echarpe"):
            self.echarpe(p, A, T["echarpe"])
        tx = self.tete_debut(p, A)
        self.oreilles(p)
        forme(p, self.visage_forme(), self.peau)
        ombre(p, lisse([pt(-130, 60), pt(130, 60), pt(130, 200), pt(-130, 200)]), self.visage_forme(),
              QColor(224, 169, 130, 110))
        self.taches(p, tx)
        self.visage(p, v, tx, e)
        self.cheveux(p, tx)
        self.chapeau(p, T, tx, now)
        p.restore()
        self.grimoire(p, A, e, now, devant=True)

    def visage_forme(self):
        return lisse([pt(0, -160), pt(108, -124), pt(124, -20), pt(110, 70), pt(56, 130), pt(0, 146),
                      pt(-56, 130), pt(-110, 70), pt(-124, -20), pt(-108, -124)], True, 0.2)

    def taches(self, p, tx):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(C("#c97a4f"))
        for s in (-1, 1):
            for (dx, dy) in ((0, 0), (14, 6), (-12, 8), (4, 16)):
                p.drawEllipse(QPointF(s * 74 + tx + dx, 64 + dy), 3.2, 3.2)

    def croc(self, p, q):                       # lui : une dent ébréchée, pas de croc
        pa = poly([QPointF(q.x() - 7, q.y() - 2), QPointF(q.x() + 5, q.y() - 2), QPointF(q.x() + 5, q.y() + 7),
                   QPointF(q.x(), q.y() + 4), QPointF(q.x() - 7, q.y() + 8)])
        forme(p, pa, QColor("white"), 3)

    def cheveux(self, p, tx):
        mx = tx * 0.6
        sw = 4 * math.sin((self.vu or 0) * 2)
        pics = [pt(-138, -30), pt(-170, -90), pt(-136, -110), pt(-176, -170), pt(-110, -170), pt(-120, -240),
                pt(-50, -200), pt(-20, -280 + sw), pt(20, -205), pt(80, -262 + sw), pt(84, -190), pt(160, -210),
                pt(130, -140), pt(182, -110), pt(136, -76), pt(150, -20), pt(118, -46),
                pt(100 + mx, -70), pt(86 + mx, -20), pt(62 + mx, -86), pt(30 + mx, -42), pt(18 + mx, -100),
                pt(-20 + mx, -44), pt(-34 + mx, -104), pt(-70 + mx, -60), pt(-90 + mx, -110), pt(-118, -20)]
        pa = poly(pics)
        forme(p, pa, self.CHEV)
        ombre(p, poly([pt(-200, -120), pt(200, -150), pt(200, -60), pt(-200, -20)]), pa, self.CHEV_OMBRE)
        racines = poly([pt(-20, -280 + sw), pt(20, -205), pt(-8, -210)])
        forme(p, racines, self.CHEV2, 4)
        stylo(p, 6, QColor(255, 230, 200, 170))
        p.drawLine(pt(-60, -170), pt(-20, -190))

    def chapeau(self, p, T, tx, now):
        ch = T.get("chapeau")
        if ch == "apprenti":                                 # chapeau pointu tordu, recousu
            p.save()
            p.rotate(-10 + 3 * math.sin(now * 1.3))
            bord = QPainterPath()
            bord.addEllipse(pt(0, -176), 200, 36)
            forme(p, bord, C("#4a3a5e"))
            pointe = lisse([pt(-100, -184), pt(-60, -300), pt(-10, -380), pt(90 + 8 * math.sin(now), -430),
                            pt(52, -350), pt(100, -184)], True, 0.12)
            forme(p, pointe, C("#4a3a5e"))
            band = poly([pt(-96, -196), pt(98, -196), pt(88, -232), pt(-86, -232)])
            forme(p, band, C("#5fae6a"), 5)
            bk = QPainterPath()
            bk.addRoundedRect(QRectF(-20, -234, 40, 40), 6, 6)
            forme(p, bk, C("#e8c55a"), 5)
            coutures(p, pt(-40, -260), pt(10, -340), 4)
            etoile(p, pt(60, -300), 18, C("#f5e08a"))
            p.restore()
        elif ch == "bonnet":
            b = lisse([pt(-140, -110), pt(-112, -230), pt(0, -270), pt(114, -232), pt(142, -110)], True, 0.2)
            forme(p, b, C("#2e4a3c"))
            rayures(p, b, pt(0, -270), pt(0, -100), C("#2e4a3c"), C("#f2eee4"), 34)
            stylo(p)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(b)
            pompon = QPainterPath()
            pompon.addEllipse(pt(0, -280), 32, 32)
            forme(p, pompon, C("#c2304a"))
        elif ch == "noel":
            b = lisse([pt(-134, -120), pt(-60, -240), pt(60, -300), pt(170, -300), pt(116, -250), pt(132, -120)],
                      True, 0.1)
            forme(p, b, C("#b3203b"))
            bord = QPainterPath()
            bord.addRoundedRect(QRectF(-152, -146, 304, 46), 20, 20)
            forme(p, bord, C("#f8f5ee"))
            pompon = QPainterPath()
            pompon.addEllipse(pt(170, -300), 28, 28)
            forme(p, pompon, C("#f8f5ee"))
        elif ch == "nuit":
            b = lisse([pt(-134, -120), pt(-40, -250), pt(90, -230), pt(200, -120), pt(170, -60), pt(134, -120)],
                      True, 0.15)
            forme(p, b, C("#7fb3d8"))
            pompon = QPainterPath()
            pompon.addEllipse(pt(178, -56), 22, 22)
            forme(p, pompon, C("#f5e08a"))
            etoile(p, pt(-20, -190), 16, C("#f5e08a"))
        elif ch == "casquette":
            c = lisse([pt(-130, -120), pt(-100, -210), pt(0, -236), pt(110, -206), pt(132, -120)], True, 0.2)
            forme(p, c, C("#e2384d"))
            visiere = lisse([pt(-130, -130), pt(-250, -110), pt(-240, -90), pt(-120, -104)], True, 0.2)
            forme(p, visiere, C("#e2384d"))
        elif ch == "citrouille":
            c = lisse([pt(-150, -100), pt(-120, -220), pt(0, -250), pt(124, -220), pt(150, -100)], True, 0.2)
            forme(p, c, C("#e0763a"))
            stylo(p, 5)
            for x in (-60, 0, 60):
                p.drawLine(pt(x, -244), pt(x * 1.2, -104))
            queue = capsule(pt(0, -250), pt(14, -296), 22, 16)
            forme(p, queue, C("#3c5b4a"), 5)

    def torse(self, p, A, T):
        cou, bassin = A["cou"], A["bassin"]
        eg, ed = A["ep_g"], A["ep_d"]
        forme(p, capsule(QPointF(cou.x(), cou.y() - 40), QPointF(cou.x(), cou.y() + 20), 54, 58), self.peau)
        short = lisse([QPointF(bassin.x() - 100, bassin.y() - 40), QPointF(bassin.x() + 100, bassin.y() - 40),
                       QPointF(bassin.x() + 116, bassin.y() + 120), QPointF(bassin.x() + 12, bassin.y() + 124),
                       QPointF(bassin.x(), bassin.y() + 50), QPointF(bassin.x() - 12, bassin.y() + 124),
                       QPointF(bassin.x() - 116, bassin.y() + 120)], True, 0.08)
        if not T.get("long"):
            forme(p, short, T["short"])
            coutures(p, QPointF(bassin.x() + 60, bassin.y() + 20), QPointF(bassin.x() + 70, bassin.y() + 100), 3)
        corps = lisse([QPointF(eg.x() + 6, eg.y() - 16), QPointF(cou.x(), cou.y() + 12), QPointF(ed.x() - 6, ed.y() - 16),
                       QPointF(ed.x() + 4, ed.y() + 140), QPointF(bassin.x() + 102, bassin.y() + 6),
                       QPointF(bassin.x() - 102, bassin.y() + 6), QPointF(eg.x() - 4, eg.y() + 140)], True, 0.14)
        forme(p, corps, T["chemise"])
        if T.get("rayure"):
            rayures(p, corps, cou, bassin, T["chemise"], T["rayure"], 34)
            stylo(p)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(corps)
        if T.get("gilet"):
            for s in (-1, 1):
                pan = lisse([QPointF(cou.x() + s * 30, cou.y() + 20), QPointF(cou.x() + s * 96, cou.y() + 30),
                             QPointF(bassin.x() + s * 104, bassin.y() + 4), QPointF(bassin.x() + s * 18, bassin.y() + 26)],
                            True, 0.1)
                forme(p, pan, T["gilet"])
            for i in range(3):
                b = QPainterPath()
                b.addEllipse(QPointF(cou.x() + 24 - i * 2, cou.y() + 120 + i * 80), 8, 8)
                forme(p, b, C("#e8c55a"), 4)
        if T.get("pull_noel"):
            band = QPainterPath()
            band.addRect(QRectF(cou.x() - 120, cou.y() + 150, 240, 50))
            p.save()
            p.setClipPath(corps)
            forme(p, band, C("#f2eee4"), 0)
            for i in range(7):
                etoile(p, QPointF(cou.x() - 96 + i * 32, cou.y() + 175), 10, C("#2e4a3c"))
            p.restore()
        if T.get("os"):                                       # costume de squelette
            stylo(p, 9, C("#f2eee4"))
            p.drawLine(QPointF(cou.x(), cou.y() + 40), QPointF(bassin.x(), bassin.y() - 20))
            for i in range(4):
                y = cou.y() + 80 + i * 55
                pa = QPainterPath()
                pa.moveTo(cou.x() - 80, y + 14)
                pa.quadTo(cou.x(), y - 14, cou.x() + 80, y + 14)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(pa)

    def os_jambe(self, p, A, c):
        stylo(p, 10, C("#f2eee4"))
        p.drawLine(A["hanche_" + c], A["genou_" + c])
        p.drawLine(A["genou_" + c], A["pied_" + c])

    def os_bras(self, p, A, c):
        stylo(p, 8, C("#f2eee4"))
        p.drawLine(A["ep_" + c], A["coude_" + c])
        p.drawLine(A["coude_" + c], A["main_" + c])

    def chaussette(self, p, A, c, cols):
        g, pied = A["genou_" + c], A["pied_" + c]
        a = QPointF(lerp(g.x(), pied.x(), 0.25), lerp(g.y(), pied.y(), 0.25))
        if cols[0] == cols[1]:
            return
        ch = capsule(a, pied, 50, 42)
        forme(p, ch, cols[0])
        rayures(p, ch, a, pied, cols[0], cols[1], 22)
        stylo(p)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(ch)

    def chaussure(self, p, A, c, col):
        pied = A["pied_" + c]
        s = 1 if c == "d" else -1
        pa = lisse([QPointF(pied.x() - 34 * s, pied.y() - 22), QPointF(pied.x() + 30 * s, pied.y() - 18),
                    QPointF(pied.x() + 70 * s, pied.y() + 8), QPointF(pied.x() + 66 * s, pied.y() + 36),
                    QPointF(pied.x() - 40 * s, pied.y() + 38)], True, 0.25)
        forme(p, pa, col)
        sem = QPainterPath()
        sem.addRoundedRect(QRectF(min(pied.x() - 44 * s, pied.x() + 72 * s), pied.y() + 30, 116, 16), 7, 7)
        forme(p, sem, NOIR, 4)
        stylo(p, 4, C("#f2eee4"))
        p.drawLine(QPointF(pied.x() + 4 * s, pied.y() - 10), QPointF(pied.x() + 24 * s, pied.y() - 4))

    def echarpe(self, p, A, cols):
        cou = A["cou"]
        tour = QPainterPath()
        tour.addRoundedRect(QRectF(cou.x() - 90, cou.y() - 12, 180, 54), 26, 26)
        forme(p, tour, cols[0])
        rayures(p, tour, QPointF(cou.x() - 90, cou.y()), QPointF(cou.x() + 90, cou.y()), cols[0], cols[1], 26)
        stylo(p)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(tour)
        t = self.vu or 0
        for k, dx in ((0, -40), (1, -10)):                    # deux longs pans qui volent
            a = QPointF(cou.x() + dx, cou.y() + 30)
            b = QPointF(cou.x() + dx - 70 - 26 * math.sin(t * 2 + k), cou.y() + 300 + 10 * k)
            pan = capsule(a, b, 50, 44)
            forme(p, pan, cols[0])
            rayures(p, pan, a, b, cols[0], cols[1], 28)
            stylo(p)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(pan)
            coutures(p, QPointF(b.x() - 18, b.y() + 6), QPointF(b.x() + 18, b.y() + 6), 3, 10, 3)

    def grimoire(self, p, A, e, now, devant):
        """Son grimoire vivant qui volette en battant des pages."""
        c = A["ep_g"]
        x = c.x() - 120 + 10 * math.sin(now * 1.1)
        y = c.y() - 40 + 16 * math.sin(now * 1.9)
        if devant != (math.sin(now * 0.4) > 0.85):
            return
        p.save()
        p.translate(x, y)
        p.rotate(-8 * math.sin(now * 1.9))
        bat = abs(math.sin(now * 6))
        for s in (-1, 1):
            page = poly([pt(0, -30), pt(s * (60 - 18 * bat), -40 - 14 * bat), pt(s * (62 - 18 * bat), 30 - 10 * bat),
                         pt(0, 34)])
            forme(p, page, C("#7a4f3a") if s < 0 else C("#86583f"), 5)
            inner = poly([pt(s * 6, -24), pt(s * (50 - 16 * bat), -32 - 12 * bat), pt(s * (52 - 16 * bat), 24 - 9 * bat),
                          pt(s * 6, 28)])
            forme(p, inner, C("#f3ead2"), 3)
        stylo(p, 4)
        if e.dort:
            p.drawLine(pt(-22, -4), pt(-12, -4))
            p.drawLine(pt(12, -4), pt(22, -4))
        else:
            for s in (-1, 1):
                q = QPainterPath()
                q.addEllipse(pt(s * 17, -4), 6, 7)
                forme(p, q, NOIR, 0)
        p.drawArc(QRectF(-8, 6, 16, 10), 180 * 16, 180 * 16)
        p.restore()


def etoile(p, c, r, col):
    pts = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append(QPointF(c.x() + math.cos(a) * rr, c.y() - math.sin(a) * rr))
    forme(p, poly(pts), col, 4)


DESSINS = {"vesper": Vesper, "ash": Ash}


# =========================================================== le « rendu » branché dans Viki
class Rendu:
    """Ce que Viki appelle à chaque image : frame(now, w, h, dpr) -> QPixmap."""
    fps = 24
    visage = True                    # Viki ne dessine pas ses propres yeux / bouche par-dessus

    def __init__(self, comp, dossier, fiche, choix_arme=None, classes=None):
        self.comp = comp
        cls = (classes or DESSINS).get(str(fiche.get("dessin", "")).lower(), Vesper)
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
