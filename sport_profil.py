"""Les coachs vus de profil (Viki manga, Brasier) pour les exercices qui se montrent de côté.
Repère : x vers la droite (le coach regarde à droite), y vers le bas, le sol est à y = 0.
Chaque exercice part de ses appuis (pieds, mains, genoux, épaules) : les membres sont calculés pour les rejoindre."""
import math
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainterPath, QPen, QPolygonF

NOIR = QColor("#1a1424")
L = dict(tronc=280, cou=36, bras=150, avbras=140, cuisse=235, tibia=225, pied=78, tete_r=118)
CH = 30                              # hauteur de la cheville au-dessus du sol
TRAIT = 7


def P(o, a, d):
    r = math.radians(a)
    return QPointF(o.x() + math.cos(r) * d, o.y() + math.sin(r) * d)


def ang(a, b):
    return math.degrees(math.atan2(b.y() - a.y(), b.x() - a.x()))


def dist(a, b):
    return math.hypot(b.x() - a.x(), b.y() - a.y())


def ik(a, c, l1, l2, sens):
    """Articulation du milieu entre a et c. sens = +1 : plie vers la gauche du trajet a->c, -1 : vers la droite."""
    dx, dy = c.x() - a.x(), c.y() - a.y()
    d = max(1e-6, min(math.hypot(dx, dy), l1 + l2 - 0.5))
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, l1 * l1 - x * x))
    ux, uy = dx / d, dy / d
    return QPointF(a.x() + ux * x + uy * h * sens, a.y() + uy * x - ux * h * sens)


def sombre(c, k):
    c = QColor(c)
    return QColor(int(c.red() * k), int(c.green() * k), int(c.blue() * k))


def segment(p, a, b, r, col):
    """Un membre : un trait noir épais puis la couleur par-dessus (bouts ronds)."""
    p.setPen(QPen(NOIR, 2 * r + 2 * TRAIT, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(a, b)
    p.setPen(QPen(QColor(col), 2 * r, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(a, b)


def remplir(p, path, col, ep=TRAIT):
    p.setPen(QPen(NOIR, ep, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QColor(col))
    p.drawPath(path)


STYLES = {
    "viki": dict(peau="#fbe3d6", haut="#efe6d4", haut2="#e2d6bf", bas="#26305a", jambe="#3b2c27", chaussure="#7a4a2e",
                 cheveux="#b3a6e0", cheveux2="#8d7cc6", oeil="#e8902a", jupe=True),
    "brasier": dict(peau="#e9b48c", haut="#178a8a", haut2="#0f5f60", bas="#1b1e2b", jambe="#1b1e2b", chaussure="#e8e2d4",
                    cheveux="#dfe3ee", cheveux2="#aab3cc", oeil="#3fd0ff", jupe=False, ceinture="#111111", bandeau="#d7263d",
                    sportif=True),
}


def corps(bassin, tronc, tete=None):
    """Bassin, épaule, cou, tête à partir de l'angle du tronc (degrés, -90 = droit vers le haut)."""
    ep = P(bassin, tronc, L["tronc"])
    cou = P(ep, tronc, L["cou"])
    ta = tronc if tete is None else tete
    return {"bassin": bassin, "epaule": ep, "cou": cou, "tete": P(cou, ta, L["tete_r"] * 0.9), "tete_ang": ta, "tronc_ang": tronc}


def bras(A, c, main=None, angles=None, sens=1):
    ep = A["epaule"]
    if main is not None:
        A["coude_" + c] = ik(ep, main, L["bras"], L["avbras"], sens)
        A["main_" + c] = main
    else:
        a1, a2 = angles
        A["coude_" + c] = P(ep, a1, L["bras"])
        A["main_" + c] = P(A["coude_" + c], a2, L["avbras"])


def jambe(A, c, cheville=None, angles=None, sens=-1, pied=0.0):
    b = A["bassin"]
    if cheville is not None:
        A["genou_" + c] = ik(b, cheville, L["cuisse"], L["tibia"], sens)
        A["cheville_" + c] = cheville
    else:
        a1, a2 = angles
        A["genou_" + c] = P(b, a1, L["cuisse"])
        A["cheville_" + c] = P(A["genou_" + c], a2, L["tibia"])
    A["orteil_" + c] = P(A["cheville_" + c], pied, L["pied"])


def dessiner(p, nom, A, effort=0.0, dos=False):
    S = STYLES[nom]
    tra, ta = A["tronc_ang"], A["tete_ang"]
    t, cou = A["tete"], A["cou"]
    R = L["tete_r"]
    ux, uy = math.cos(math.radians(ta)), math.sin(math.radians(ta))            # vers le haut de la tête
    fa = ta - 90 if dos else ta + 90
    fx, fy = math.cos(math.radians(fa)), math.sin(math.radians(fa))            # vers le visage

    def pt(av, haut):
        return QPointF(t.x() + fx * av + ux * haut, t.y() + fy * av + uy * haut)

    fort = S.get("sportif", False)

    def membre_jambe(c, k):
        segment(p, A["bassin"], A["genou_" + c], 50 if fort else 40, sombre(S["jambe"] if S["jupe"] else S["bas"], k))
        if fort:                                            # le mollet
            g, ch = A["genou_" + c], A["cheville_" + c]
            mo = QPointF(g.x() + (ch.x() - g.x()) * 0.3, g.y() + (ch.y() - g.y()) * 0.3)
            segment(p, g, mo, 40, sombre(S["jambe"], k))
        segment(p, A["genou_" + c], A["cheville_" + c], 32, sombre(S["jambe"], k))
        segment(p, A["cheville_" + c], A["orteil_" + c], 26, sombre(S["chaussure"], k))

    def membre_bras(c, k):
        if fort:                                            # bras nus et musclés, poignet de force rouge
            ep, co, mn = A["epaule"], A["coude_" + c], A["main_" + c]
            mi = QPointF(ep.x() + (co.x() - ep.x()) * 0.5, ep.y() + (co.y() - ep.y()) * 0.5)
            segment(p, co, mn, 31, sombre(S["peau"], k))
            segment(p, mi, co, 38, sombre(S["peau"], k))
            segment(p, ep, mi, 46, sombre(S["peau"], k))            # épaule et biceps, d'un seul trait épais
            po = QPointF(mn.x() + (co.x() - mn.x()) * 0.18, mn.y() + (co.y() - mn.y()) * 0.18)
            segment(p, po, mn, 33, sombre(QColor(S["bandeau"]), k))
        else:
            segment(p, A["epaule"], A["coude_" + c], 30, sombre(S["haut"], k))
            segment(p, A["coude_" + c], A["main_" + c], 26, sombre(S["haut"], k))
        m = QPainterPath(); m.addEllipse(A["main_" + c], 25, 25)
        remplir(p, m, sombre(S["peau"], k))

    # cheveux de Viki derrière la tête (ils tombent vers le bas, quelle que soit la position)
    if nom == "viki" and not dos:
        dos_tete = pt(-R * 0.7, R * 0.2)
        q = QPainterPath()
        q.moveTo(pt(-R * 0.95, R * 0.5))
        bas = QPointF(dos_tete.x() - 30 * fx, dos_tete.y() + 230)
        q.cubicTo(QPointF(dos_tete.x() - 40 * fx, dos_tete.y() + 60), QPointF(bas.x() - 30, bas.y() - 60), bas)
        q.lineTo(QPointF(bas.x() + 70, bas.y() - 40))
        q.lineTo(pt(R * 0.1, -R * 0.2))
        q.closeSubpath()
        remplir(p, q, S["cheveux2"])
    membre_jambe("l", 0.7)
    membre_bras("l", 0.7)
    if A.get("bras_dos"):                                     # bras levés : ils passent derrière la tête
        membre_bras("p", 0.92)
    # tronc : une forme pleine, un peu plus large aux épaules
    b, ep = A["bassin"], A["epaule"]
    n = tra + 90
    if fort:                                                 # buste en V : torse bombé, dos large, taille fine
        tr = QPolygonF([P(b, n, 58), P(P(ep, tra, -110), n, 96), P(P(ep, tra, -30), n, 100), P(P(ep, tra, 20), n, 70),
                        P(P(ep, tra, 20), n + 180, 70), P(P(ep, tra, -40), n + 180, 98), P(b, n + 180, 62)])
        pa = QPainterPath(); pa.addPolygon(tr); pa.closeSubpath()
        remplir(p, pa, S["peau"])
        gi = QPolygonF([P(b, n, 34), P(P(ep, tra, -110), n, 18), P(P(ep, tra, 8), n, 8), P(P(ep, tra, 20), n + 180, 70),
                        P(P(ep, tra, -40), n + 180, 98), P(b, n + 180, 62)])
        pg = QPainterPath(); pg.addPolygon(gi); pg.closeSubpath()
        remplir(p, pg, S["haut"])
        p.setPen(QPen(sombre(S["peau"], 0.75), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(P(P(ep, tra, -120), n, 80), P(P(ep, tra, -116), n, 94))      # le bas du pectoral
    else:
        tr = QPolygonF([P(b, n, 66), P(ep, n, 72), P(P(ep, tra, 18), n, 54), P(P(ep, tra, 18), n + 180, 54), P(ep, n + 180, 72),
                        P(b, n + 180, 66)])
        pa = QPainterPath(); pa.addPolygon(tr); pa.closeSubpath()
        remplir(p, pa, S["haut"])
    if S["jupe"]:
        u = P(b, tra, 70)
        j = QPainterPath()
        j.addPolygon(QPolygonF([P(u, n, 74), P(u, n + 180, 74), P(P(b, tra, -80), n + 180, 112), P(P(b, tra, -80), n, 112)]))
        j.closeSubpath()
        remplir(p, j, S["bas"])
    else:
        c = QPainterPath()
        c.addPolygon(QPolygonF([P(P(b, tra, 34), n, 72), P(P(b, tra, 34), n + 180, 72), P(P(b, tra, 70), n + 180, 74),
                                P(P(b, tra, 70), n, 74)]))
        c.closeSubpath()
        remplir(p, c, S["ceinture"], 5)
    membre_jambe("p", 1.0)
    segment(p, ep, cou, 36 if fort else 26, S["peau"])
    # tête de profil
    tete = QPainterPath(); tete.addEllipse(t, R, R * 1.04)
    remplir(p, tete, S["peau"])
    menton = QPainterPath()
    menton.moveTo(pt(R * 0.55, -R * 0.55)); menton.quadTo(pt(R * 0.95, -R * 0.55), pt(R * 0.98, -R * 0.2))
    menton.lineTo(pt(R * 0.6, -R * 0.1)); menton.closeSubpath()
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(S["peau"])); p.drawPath(menton)
    nez = QPainterPath(); nez.moveTo(pt(R * 0.96, R * 0.02)); nez.lineTo(pt(R * 1.12, -R * 0.12)); nez.lineTo(pt(R * 0.96, -R * 0.2))
    remplir(p, nez, S["peau"], 5)
    oe = QPainterPath(); oe.addEllipse(pt(R * 0.56, R * 0.1), R * 0.14, R * 0.2)
    remplir(p, oe, "#ffffff", 4)
    oi = QPainterPath(); oi.addEllipse(pt(R * 0.62, R * 0.08), R * 0.09, R * 0.14)
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(S["oeil"])); p.drawPath(oi)
    pu = QPainterPath(); pu.addEllipse(pt(R * 0.64, R * 0.06), R * 0.045, R * 0.07)
    p.setBrush(NOIR); p.drawPath(pu)
    p.setPen(QPen(NOIR, 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(pt(R * 0.42, R * 0.42 - 6 * effort), pt(R * 0.78, R * 0.36 + 6 * effort))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if effort > 0.6:
        p.drawLine(pt(R * 0.66, -R * 0.42), pt(R * 0.9, -R * 0.42))
    else:
        bo = QPainterPath(); bo.moveTo(pt(R * 0.64, -R * 0.4)); bo.quadTo(pt(R * 0.78, -R * 0.52), pt(R * 0.92, -R * 0.42))
        p.drawPath(bo)
    joue = QPainterPath(); joue.addEllipse(pt(R * 0.4, -R * 0.18), R * 0.14, R * 0.08)
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(255, 140, 150, 120)); p.drawPath(joue)
    oreille = QPainterPath(); oreille.addEllipse(pt(-R * 0.1, 0), R * 0.14, R * 0.2)
    remplir(p, oreille, S["peau"], 5)
    if nom == "viki":
        h = QPainterPath()
        h.moveTo(pt(-R * 1.02, -R * 0.1))
        h.cubicTo(pt(-R * 1.1, R * 0.9), pt(R * 0.2, R * 1.35), pt(R * 0.9, R * 0.7))
        h.lineTo(pt(R * 1.04, R * 0.3)); h.lineTo(pt(R * 0.6, R * 0.5)); h.lineTo(pt(R * 0.36, R * 0.28))
        h.lineTo(pt(R * 0.12, R * 0.5)); h.lineTo(pt(-R * 0.2, R * 0.2)); h.lineTo(pt(-R * 0.36, -R * 0.4))
        h.lineTo(pt(-R * 0.7, -R * 0.2)); h.closeSubpath()
        remplir(p, h, S["cheveux"])
        for k in (0, 1):
            segment(p, pt(R * 0.08 + k * 22, R * 0.72 + k * 6), pt(R * 0.36 + k * 22, R * 0.82 + k * 6), 5, "#d8b25a")
    else:
        pts = [(-1.0, 0.0), (-1.3, 0.6), (-0.8, 0.7), (-1.1, 1.2), (-0.45, 0.98), (-0.35, 1.5), (0.1, 1.02), (0.45, 1.38),
               (0.55, 0.92), (0.95, 0.72), (0.6, 0.5), (-0.3, 0.42), (-0.55, 0.05)]
        h = QPainterPath(); h.moveTo(pt(pts[0][0] * R, pts[0][1] * R))
        for x, y in pts[1:]:
            h.lineTo(pt(x * R, y * R))
        h.closeSubpath()
        remplir(p, h, S["cheveux"])
        segment(p, pt(-R * 1.0, R * 0.46), pt(R * 0.96, R * 0.5), 15, S["bandeau"])
        for k in (0, 1):
            if dos:                                           # allongé : les rubans reposent sur le tapis
                segment(p, pt(-R * 1.0, R * 0.46), QPointF(t.x() + 60 + 70 * k, -14), 10, S["bandeau"])
            else:
                segment(p, pt(-R * 1.0, R * 0.46), pt(-R * 1.75 - 20 * k, R * 0.2 - 34 * k), 10, S["bandeau"])
    if effort > 0.5:
        g = QPainterPath(); g.addEllipse(pt(-R * 0.2, R * 0.95), 10, 15)
        remplir(p, g, "#9fe0ff", 3)
    if not A.get("bras_dos"):
        membre_bras("p", 1.0)


# ================================================================== les exercices de profil
def _debout(x0=0.0):
    return x0, -(L["cuisse"] + L["tibia"] + CH - 6)


def ex_squat(x):
    """Squat : pieds à plat, hanches en arrière, dos droit (penché vers l'avant), genoux au-dessus des pieds."""
    hx = -30 - 140 * x
    hy = _debout()[1] + 200 * x
    tr = -88 + 36 * x
    A = corps(QPointF(hx, hy), tr, tr + 6 * x)
    jambe(A, "p", QPointF(10, -CH), sens=1)
    jambe(A, "l", QPointF(-4, -CH), sens=1)
    bras(A, "p", angles=(100 - 100 * x, 96 - 96 * x))           # bras tendus devant pour l'équilibre
    bras(A, "l", angles=(92 - 92 * x, 90 - 90 * x))
    return A


def ex_fente(x):
    """Fente avant sur place : on descend droit, genou avant au-dessus du pied, genou arrière vers le sol."""
    avant, arriere = QPointF(190, -CH), QPointF(-250, -CH - 26)
    hy = _debout()[1] + 30 + 190 * x
    A = corps(QPointF(-20, hy), -90)
    jambe(A, "p", avant, sens=1)
    jambe(A, "l", arriere, sens=1, pied=-30)
    bras(A, "p", angles=(96, 90)); bras(A, "l", angles=(86, 88))
    return A


def ex_pompe_inclinee(x):
    """Pompes inclinées, mains sur le bord d'une chaise : corps gainé en ligne droite, coudes à ~45° du corps."""
    pied, main = QPointF(-430, -CH), QPointF(330, -262)
    lg = L["cuisse"] + L["tibia"] - 4
    a0 = ang(pied, main)
    a = a0 - 17 + 8 * x                      # le corps pivote autour des pieds
    A = corps(P(pied, a, lg), a, a - 4)
    jambe(A, "p", pied, sens=1, pied=66); jambe(A, "l", QPointF(pied.x() - 8, pied.y()), sens=1, pied=66)
    bras(A, "p", main, sens=-1); bras(A, "l", QPointF(main.x() - 10, main.y()), sens=-1)
    return A


def ex_pompe(x, genoux=False):
    """Pompes (ou sur les genoux pour commencer) : corps droit, on descend la poitrine entre les mains."""
    if genoux:
        genou = QPointF(-160, -36)
        a = -20 + 11 * x
        A = corps(P(genou, a, L["cuisse"]), a, a - 4)
        for c, dx in (("p", 0), ("l", -8)):
            A["genou_" + c] = QPointF(genou.x() + dx, genou.y())
            A["cheville_" + c] = QPointF(genou.x() + dx - L["tibia"] * 0.9, -46 - 60)
            A["orteil_" + c] = P(A["cheville_" + c], 200, L["pied"])
        bras(A, "p", QPointF(300, -22), sens=-1); bras(A, "l", QPointF(292, -22), sens=-1)
        return A
    pied = QPointF(-430, -CH)
    a = -17 + 10 * x
    A = corps(P(pied, a, L["cuisse"] + L["tibia"] - 4), a, a - 4)
    jambe(A, "p", pied, sens=1, pied=78); jambe(A, "l", QPointF(pied.x() - 8, pied.y()), sens=1, pied=78)
    bras(A, "p", QPointF(300, -22), sens=-1); bras(A, "l", QPointF(292, -22), sens=-1)
    return A


def ex_planche(x):
    """Gainage sur les avant-bras : corps en ligne droite des épaules aux chevilles, on respire."""
    pied = QPointF(-430, -CH)
    a = -12 - 0.8 * math.sin(x * math.pi)
    A = corps(P(pied, a, L["cuisse"] + L["tibia"] - 4), a, a - 2)
    jambe(A, "p", pied, sens=1, pied=78); jambe(A, "l", QPointF(pied.x() - 8, pied.y()), sens=1, pied=78)
    ep = A["epaule"]
    for c, dx in (("p", 0), ("l", -8)):
        A["coude_" + c] = QPointF(ep.x() + dx, -32)
        A["main_" + c] = QPointF(ep.x() + dx + L["avbras"], -30)
    return A


def ex_pont(x):
    """Pont fessier : allongé sur le dos, pieds à plat largeur de hanches ; on monte le bassin jusqu'à la ligne épaules-genoux."""
    ep = QPointF(180, -62)
    hy = -70 - 180 * x
    dx = math.sqrt(max(0.0, L["tronc"] ** 2 - (ep.y() - hy) ** 2))
    b = QPointF(ep.x() - dx, hy)
    tr = ang(b, ep)
    A = corps(b, tr, 0)
    A["epaule"] = ep
    A["cou"] = P(ep, 0, L["cou"])
    A["tete"] = QPointF(A["cou"].x() + L["tete_r"] * 0.8, -L["tete_r"] * 1.02)      # la tête repose sur le tapis
    cheville = QPointF(b.x() - 330 + 90 * x, -CH)
    jambe(A, "p", cheville, sens=-1, pied=180); jambe(A, "l", QPointF(cheville.x() - 8, cheville.y()), sens=-1, pied=180)
    bras(A, "p", QPointF(ep.x() - 230, -26), sens=1); bras(A, "l", QPointF(ep.x() - 238, -26), sens=1)
    return A


def ex_rowing(x):
    """Rowing un bras : genou et main côté lointain sur le banc, dos plat ; le coude monte, la main vient vers la hanche."""
    b = QPointF(-170, -470)
    A = corps(b, -4, 10)
    A["genou_l"] = QPointF(-150, -300)
    A["cheville_l"] = QPointF(-150 - L["tibia"], -300)
    A["orteil_l"] = P(A["cheville_l"], 180, L["pied"])
    jambe(A, "p", QPointF(-200, -CH), sens=1)
    bras(A, "l", QPointF(A["epaule"].x() + 10, -300), sens=-1)
    ep = A["epaule"]
    main = QPointF(ep.x() - 40 - 110 * x, ep.y() + 275 - 160 * x)
    bras(A, "p", main, sens=1)
    return A


def ex_couche(x):
    """Développé couché haltères sur un banc : pieds au sol, on pousse vers le plafond sans verrouiller les coudes."""
    b = QPointF(-80, -372)                                 # allongé SUR le banc (dessus du banc à y = -300)
    A = corps(b, 0, 0)
    A["tete"] = QPointF(A["cou"].x() + L["tete_r"] * 0.8, -300 - L["tete_r"] * 1.02)
    jambe(A, "p", QPointF(-330, -CH), sens=-1); jambe(A, "l", QPointF(-342, -CH), sens=-1)
    ep = A["epaule"]
    for c, dx in (("p", 0), ("l", -8)):
        bras(A, c, QPointF(ep.x() + dx, ep.y() - 70 - 200 * x), sens=1)
    return A


def ex_rdl(x):
    """Soulevé de terre jambes semi-tendues : charnière de hanche, dos plat, haltères le long des jambes."""
    hx = -20 - 130 * x
    hy = _debout()[1] + 30 + 40 * x
    tr = -88 + 66 * x
    A = corps(QPointF(hx, hy), tr, tr + 8)
    jambe(A, "p", QPointF(10, -CH), sens=1); jambe(A, "l", QPointF(-4, -CH), sens=1)
    ep = A["epaule"]
    for c, dx in (("p", 0), ("l", -8)):
        bras(A, c, QPointF(ep.x() + 14 * x + dx, ep.y() + 280), sens=-1)
    return A


def ex_genoux(x):
    """Montées de genoux sur place : le genou monte à hauteur de hanche, bras opposé qui balance."""
    k = math.sin(x * math.pi * 2)
    hp, hl = max(0.0, k), max(0.0, -k)
    A = corps(QPointF(0, _debout()[1] - 6 * abs(k)), -90)
    for c, h in (("p", hp), ("l", hl)):
        if h > 0.02:
            jambe(A, c, angles=(90 - 95 * h, 90 + 4 * h))
        else:
            jambe(A, c, QPointF(0 if c == "p" else -10, -CH), sens=1)
    bras(A, "p", angles=(96 - 80 * hl + 40 * hp, 92 - 160 * hl)); bras(A, "l", angles=(96 - 80 * hp + 40 * hl, 92 - 160 * hp))
    return A


def _au_sol_tete(A):
    """Allongé sur le dos : la tête repose sur le tapis, juste après les épaules."""
    ep = A["epaule"]
    A["cou"] = P(ep, 0, L["cou"])
    A["tete"] = QPointF(A["cou"].x() + L["tete_r"] * 0.8, -L["tete_r"] * 1.02)
    A["tete_ang"] = 0


def ex_crunch_inverse(x):
    """Crunch inversé : sur le dos, cuisses à la verticale ; on décolle juste un peu le bassin, le bas du dos reste au sol."""
    ep = QPointF(200, -62)
    b = QPointF(-80, -72 - 60 * x)
    A = corps(b, ang(b, ep), 0)
    A["epaule"] = ep
    _au_sol_tete(A)
    a1 = -90 + 40 * x
    for c, dx in (("p", 0), ("l", -8)):
        jambe(A, c, angles=(a1, a1 - 95), pied=a1 - 95 - 90)
        A["genou_" + c] = QPointF(A["genou_" + c].x() + dx, A["genou_" + c].y())
    bras(A, "p", QPointF(ep.x() - 240, -26), sens=1); bras(A, "l", QPointF(ep.x() - 248, -26), sens=1)
    return A


def ex_crunch_croise(x):
    """Crunch croisé : sur le dos, mains aux tempes ; on rapproche un genou du coude opposé, sans tirer sur la nuque."""
    b = QPointF(-60, -72)
    tr = -2 - 26 * math.sin(x * math.pi)
    A = corps(b, tr, tr - 10)
    jambe(A, "l", QPointF(-330, -CH), sens=-1, pied=180)
    ch = QPointF(-330 + 150 * math.sin(x * math.pi), -CH - 260 * math.sin(x * math.pi))
    jambe(A, "p", ch, sens=-1, pied=200)
    t = A["tete"]
    for c, dx in (("p", 0), ("l", -10)):
        bras(A, c, QPointF(t.x() - 40 + dx, t.y() - 10), sens=-1)
    return A


def ex_mountain(x):
    """Mountain climber : en appui sur les mains, bras tendus ; un genou puis l'autre vient vers la poitrine."""
    pied = QPointF(-430, -CH)
    a = -17
    k = math.sin(x * math.pi * 2)
    A = corps(P(pied, a, L["cuisse"] + L["tibia"] - 4), a, a - 4)
    A = corps(QPointF(A["bassin"].x(), A["bassin"].y() - 18 * abs(k)), a - 2 * abs(k), a - 4)
    base = ang(A["bassin"], pied)
    for c, h, dx in (("p", max(0.0, k), 0), ("l", max(0.0, -k), -8)):
        if h < 0.05:
            jambe(A, c, QPointF(pied.x() + dx, pied.y()), sens=1, pied=78)
        else:
            jambe(A, c, angles=(base + (28 - base) * h, base + (192 - base) * h), pied=78 + 30 * h)
    bras(A, "p", QPointF(300, -22), sens=-1); bras(A, "l", QPointF(292, -22), sens=-1)
    return A


def ex_planche_cote(x):
    """Gainage latéral : sur un avant-bras, le corps bien aligné, l'autre main sur la hanche."""
    pied = QPointF(-430, -CH)
    a = -15 - 1.5 * math.sin(x * math.pi)
    A = corps(P(pied, a, L["cuisse"] + L["tibia"] - 4), a, a - 6)
    jambe(A, "p", pied, sens=1, pied=78); jambe(A, "l", QPointF(pied.x() + 10, pied.y() - 30), sens=1, pied=78)
    ep = A["epaule"]
    A["coude_p"] = QPointF(ep.x() + 6, -32)
    A["main_p"] = QPointF(ep.x() + 6 + L["avbras"], -30)
    bras(A, "l", QPointF(A["bassin"].x() + 30, A["bassin"].y() - 30), sens=1)
    return A


def ex_squat_bras(x):
    """Squat bras levés : les bras restent dans le prolongement du buste, le regard droit devant."""
    A = ex_squat(x)
    tr = A["tronc_ang"]
    bras(A, "p", angles=(tr - 26, tr - 22)); bras(A, "l", angles=(tr - 30, tr - 26))
    A["tete_ang"] = -90 + 10 * x
    A["tete"] = P(A["cou"], A["tete_ang"], L["tete_r"] * 0.9)
    A["bras_dos"] = True
    return A


def ex_hip_thrust(x):
    """Hip thrust : le haut du dos sur le bord du canapé (ou d'un banc), on monte le bassin jusqu'à l'horizontale."""
    ep = QPointF(200, -330)
    hy = -140 - 190 * x
    dx = math.sqrt(max(0.0, L["tronc"] ** 2 - (ep.y() - hy) ** 2))
    b = QPointF(ep.x() - dx, hy)
    tr = ang(b, ep)
    A = corps(b, tr, 0)
    A["epaule"] = ep
    A["cou"] = P(ep, -10, L["cou"])
    A["tete"] = P(A["cou"], -10, L["tete_r"] * 0.9)
    A["tete_ang"] = -10
    ch = QPointF(b.x() - 240 + 40 * x, -CH)
    jambe(A, "p", ch, sens=-1); jambe(A, "l", QPointF(ch.x() - 8, ch.y()), sens=-1)
    for c, dx in (("p", 0), ("l", -10)):                   # les mains posées sur les hanches
        bras(A, c, QPointF(b.x() + 70 + dx, b.y() - 40), sens=-1)
    return A


def ex_couche_sol(x):
    """Développé au sol : allongé, genoux pliés ; les coudes touchent le sol en bas, on pousse sans verrouiller."""
    ep = QPointF(200, -62)
    b = QPointF(ep.x() - L["tronc"], -70)
    A = corps(b, 0, 0)
    A["epaule"] = ep
    _au_sol_tete(A)
    jambe(A, "p", QPointF(b.x() - 300, -CH), sens=-1, pied=180); jambe(A, "l", QPointF(b.x() - 308, -CH), sens=-1, pied=180)
    for c, dx in (("p", 0), ("l", -8)):
        if x < 0.05:
            A["coude_" + c] = QPointF(ep.x() + dx - 30, -30)
            A["main_" + c] = QPointF(ep.x() + dx - 20, -30 - L["avbras"])
        else:
            bras(A, c, QPointF(ep.x() + dx, -30 - L["avbras"] - (L["bras"] + 30) * x), sens=1)
    return A


def ex_fente_sautee(x):
    """Fentes sautées : on descend en fente, on saute en changeant de jambe, on atterrit en douceur."""
    cycle = int(x * 2) % 2
    u = (x * 2) % 1.0
    prof = math.sin(min(1.0, u / 0.6) * math.pi / 2) if u < 0.6 else 1 - (u - 0.6) / 0.4
    saut = 90 * math.sin((u - 0.6) / 0.4 * math.pi) if u > 0.6 else 0.0
    avant, arriere = QPointF(190, -CH - saut), QPointF(-250, -CH - 26 - saut)
    hy = _debout()[1] + 30 + 170 * prof - saut
    A = corps(QPointF(-20, hy), -90)
    cp, cl = ("p", "l") if cycle == 0 else ("l", "p")
    jambe(A, cp, avant, sens=1)
    jambe(A, cl, arriere, sens=1, pied=-30)
    bras(A, "p", angles=(96 - 60 * (1 - prof), 90)); bras(A, "l", angles=(86 + 30 * (1 - prof), 88))
    return A


def _melange(A1, A2, k):
    out = {}
    for key in A1:
        a, b = A1[key], A2.get(key, A1[key])
        if isinstance(a, QPointF):
            out[key] = QPointF(a.x() + (b.x() - a.x()) * k, a.y() + (b.y() - a.y()) * k)
        else:
            out[key] = a + (b - a) * k
    return out


def _accroupi():
    A = ex_squat(1.0)
    bras(A, "p", QPointF(130, -26), sens=-1); bras(A, "l", QPointF(122, -26), sens=-1)
    return A


def ex_burpee(x):
    """Burpee : accroupi mains au sol, pieds en arrière (planche), retour accroupi, saut bras levés."""
    debout = ex_squat_bras(0.0)
    acc, pl = _accroupi(), ex_pompe(0.0)
    haut = ex_squat_bras(0.0)
    for k in list(haut):
        if isinstance(haut[k], QPointF):
            haut[k] = QPointF(haut[k].x(), haut[k].y() - 80)
    etapes = [(0.0, debout), (0.2, acc), (0.4, pl), (0.55, pl), (0.72, acc), (0.86, haut), (1.0, debout)]
    for (t1, a1), (t2, a2) in zip(etapes, etapes[1:]):
        if t1 <= x <= t2:
            k = (x - t1) / (t2 - t1) if t2 > t1 else 0
            k = k * k * (3 - 2 * k)
            return _melange(a1, a2, k)
    return debout


EXOS_PROFIL = {"squat": ex_squat, "fente": ex_fente, "pompe_inclinee": ex_pompe_inclinee, "pompe_genoux": lambda x: ex_pompe(x, True),
               "pompe": ex_pompe, "planche": ex_planche, "pont": ex_pont, "rowing": ex_rowing, "couche": ex_couche, "rdl": ex_rdl,
               "genoux": ex_genoux, "crunch_inverse": ex_crunch_inverse, "crunch_croise": ex_crunch_croise,
               "mountain": ex_mountain, "planche_cote": ex_planche_cote, "squat_bras": ex_squat_bras,
               "hip_thrust": ex_hip_thrust, "couche_sol": ex_couche_sol, "fente_sautee": ex_fente_sautee, "burpee": ex_burpee}
DOS = {"pont", "couche", "crunch_inverse", "crunch_croise", "hip_thrust", "couche_sol"}


# ================================================================== le matériel vu de côté, et le dessin d'un exercice
def _meuble(p, ex, lieu):
    p.setPen(QPen(NOIR, 6))
    if ex in ("pont", "planche", "pompe", "pompe_genoux", "crunch_inverse", "crunch_croise", "mountain", "planche_cote",
              "couche_sol", "burpee"):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#40c4b0" if lieu == "maison" else "#3a3e4c"))
        p.drawRoundedRect(QRectF(-520, -12, 1000, 14), 7, 7)
    if ex == "pompe_inclinee":                      # une chaise solide, collée au mur
        p.setBrush(QColor("#b07a48")); p.drawRoundedRect(QRectF(250, -276, 240, 26), 8, 8)
        p.setBrush(QColor("#7a5030")); p.drawRect(QRectF(262, -250, 18, 250)); p.drawRect(QRectF(460, -250, 18, 250))
        p.setBrush(QColor("#9a6a3e")); p.drawRect(QRectF(462, -580, 22, 310))
    if ex in ("rowing", "couche", "hip_thrust"):
        x0, x1 = {"rowing": (-470, 200), "couche": (-260, 470), "hip_thrust": (120, 520)}[ex]
        if lieu == "maison":                        # à la maison : un banc en bois (ou le bord du canapé)
            p.setBrush(QColor("#b07a48")); p.drawRoundedRect(QRectF(x0, -300, x1 - x0, 40), 10, 10)
            p.setBrush(QColor("#7a5030"))
        else:
            p.setBrush(QColor("#d7263d")); p.drawRoundedRect(QRectF(x0, -300, x1 - x0, 40), 12, 12)
            p.setBrush(QColor("#3a3e4c"))
        p.drawRect(QRectF(x0 + 40, -262, 22, 262)); p.drawRect(QRectF(x1 - 62, -262, 22, 262))


def _poids(p, q, lieu):
    p.save(); p.translate(q)
    if lieu == "maison":                            # une bouteille d'eau
        p.setPen(QPen(QColor("#1a4a6a"), 4)); p.setBrush(QColor(159, 224, 255, 220))
        p.drawRoundedRect(QRectF(-22, -60, 44, 110), 14, 14)
        p.setBrush(QColor("#2f7fd0")); p.drawRect(QRectF(-11, -76, 22, 18))
    else:
        p.setPen(QPen(QColor("#111"), 4)); p.setBrush(QColor("#555b66")); p.drawRoundedRect(QRectF(-12, -40, 24, 80), 6, 6)
        p.setBrush(QColor("#2fb8ff")); p.drawRoundedRect(QRectF(-28, -58, 56, 30), 8, 8); p.drawRoundedRect(QRectF(-28, 28, 56, 30), 8, 8)
    p.restore()


def dessiner_exo(p, nom, ex, x, cx, sol, k, lieu="maison", miroir=False, effort=None, halteres=False):
    """Dessine le coach `nom` en train de faire `ex` (avancée x de 0 à 1), pieds sur la ligne `sol`, à l'échelle k."""
    A = EXOS_PROFIL[ex](x)
    p.save()
    p.translate(cx, sol)
    p.scale(-k if miroir else k, k)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 60))
    p.drawEllipse(QPointF(-40, 4), 380, 30)
    _meuble(p, ex, lieu)
    dessiner(p, nom if nom in STYLES else "viki", A, effort=x if effort is None else effort, dos=ex in DOS)
    poids = "salle" if halteres else lieu
    if ex in ("couche", "rdl", "couche_sol"):
        _poids(p, A["main_l"], poids)
    if ex in ("rowing", "couche", "rdl", "couche_sol"):
        _poids(p, A["main_p"], poids)
    p.restore()
    return A
