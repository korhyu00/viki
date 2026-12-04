"""🗡️ Les armes (dessinées dans la main : l'origine est la poignée, l'arme monte vers y négatif).
Chaque arme : (nom affiché, fonction de dessin, à deux mains ?)."""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainterPath

from pd_base import NOIR, C, capsule, coutures, etoile, forme, lisse, ombre, poly, pt, rayures, stylo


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
