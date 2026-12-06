"""📅 Le calendrier du sport : les séances faites, celles qu'on prévoit, l'objectif de la semaine (2 à 3 séances de
renforcement, comme le conseillent les guides de santé) et le rappel de Viki 15 minutes avant une séance prévue.

Le module reste léger (il est chargé au démarrage pour les rappels) : le dessin du coach vient de sport.py, à la demande."""
import calendar
import datetime
import time

from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

try:
    from i18n import tr
except Exception:
    def tr(t):
        return t

OR, BORD, TEXTE, GRIS = "#ffc21a", "#4a4a50", "#f6f3ea", "#a8a49a"
OBJECTIF = 3                    # séances par semaine (les guides : 2 à 3 de renforcement)
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
        "décembre"]
JOURS = ["LUN", "MAR", "MER", "JEU", "VEN", "SAM", "DIM"]
JOURS_LONG = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
ABREG = {"jambes": "JAMBES", "fessiers": "FESSIERS", "pectoraux": "PECTO", "dos": "DOS", "epaules": "ÉPAULES",
         "bras": "BRAS", "abdos": "ABDOS", "cardio": "CARDIO", "tout": "CORPS ENTIER"}


# ------------------------------------------------------------------ les données
def _jour(s):
    try:
        return datetime.date.fromisoformat(str(s)[:10])
    except Exception:
        return None


def seances_par_jour(log):
    out = {}
    for s in log or []:
        d = _jour(s.get("date"))
        if d:
            out.setdefault(d, []).append(s)
    return out


def plans(cfg):
    return cfg.setdefault("sport_plan", [])


def plan_du_jour(cfg, d):
    return next((p for p in plans(cfg) if _jour(p.get("date")) == d), None)


def nettoyer(cfg):
    """Les séances prévues dans le passé qu'on n'a pas faites disparaissent après 2 jours."""
    lim = datetime.date.today() - datetime.timedelta(days=2)
    cfg["sport_plan"] = [p for p in plans(cfg) if (_jour(p.get("date")) or lim) >= lim]


def zones_txt(zones):
    z = [tr(ABREG.get(k, k.upper())) for k in zones or ["tout"]]
    return " + ".join(z[:3]) + ("…" if len(z) > 3 else "")


def semaine(d):
    lun = d - datetime.timedelta(days=d.weekday())
    return lun, lun + datetime.timedelta(days=6)


def nb_semaine(log, d=None):
    d = d or datetime.date.today()
    lun, dim = semaine(d)
    return sum(len(v) for k, v in seances_par_jour(log).items() if lun <= k <= dim)


def serie_semaines(log):
    """Combien de semaines d'affilée avec au moins 2 séances (la semaine en cours compte si elle y est déjà)."""
    par = seances_par_jour(log)
    d = datetime.date.today()
    n = 0
    lun = semaine(d)[0]
    if sum(len(v) for k, v in par.items() if lun <= k <= lun + datetime.timedelta(days=6)) >= 2:
        n = 1
    lun -= datetime.timedelta(days=7)
    while sum(len(v) for k, v in par.items() if lun <= k <= lun + datetime.timedelta(days=6)) >= 2:
        n += 1
        lun -= datetime.timedelta(days=7)
    return n


def minutes_mois(log, d=None):
    d = d or datetime.date.today()
    return sum(int(s.get("min", 0) or 0) for k, v in seances_par_jour(log).items() if k.year == d.year and k.month == d.month
               for s in v)


def prochaine(cfg):
    maint = datetime.datetime.now()
    futurs = []
    for p in plans(cfg):
        dt = _dt(p)
        if dt and dt >= maint - datetime.timedelta(minutes=30):
            futurs.append((dt, p))
    futurs.sort(key=lambda x: x[0])
    return futurs[0][1] if futurs else None


def _dt(p):
    d = _jour(p.get("date"))
    if not d:
        return None
    try:
        h, m = (int(x) for x in str(p.get("heure", "18:00")).split(":")[:2])
    except Exception:
        h, m = 18, 0
    return datetime.datetime(d.year, d.month, d.day, h, m)


def seance_faite(cfg, d=None):
    """Après une séance, celle prévue ce jour-là est cochée (elle disparaît des « prévues »)."""
    d = d or datetime.date.today()
    cfg["sport_plan"] = [p for p in plans(cfg) if _jour(p.get("date")) != d]


def date_longue(d, heure=None):
    txt = f"{tr(JOURS_LONG[d.weekday()])} {d.day} {tr(MOIS[d.month - 1])}"
    if heure:
        txt += " · " + heure.replace(":", " h ").replace(" h 00", " h")
    return txt


# ------------------------------------------------------------------ le rappel de Viki (15 min avant)
def installer_rappels(comp):
    t = QTimer(comp)
    t.timeout.connect(lambda: verifier_rappels(comp))
    t.start(30000)
    comp._sport_rappels = t


def verifier_rappels(comp):
    try:
        cfg = comp.cfg
        if not cfg.get("sport_plan"):
            return
        maint = datetime.datetime.now()
        change = False
        for p in plans(cfg):
            if not p.get("rappel", True) or p.get("rappele"):
                continue
            dt = _dt(p)
            if dt and dt - datetime.timedelta(minutes=15) <= maint <= dt + datetime.timedelta(minutes=20):
                p["rappele"] = True
                change = True
                msg = tr("Ta séance de sport commence bientôt : {} ! Prépare ta gourde 💪").format(zones_txt(p.get("zones")))
                try:
                    comp.say(msg)
                except Exception:
                    pass
        if change:
            try:
                comp.save_cfg()
            except Exception:
                pass
    except Exception:
        pass


# ------------------------------------------------------------------ le mois en grand
class Mois(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setMinimumHeight(560)
        self.setMouseTracking(True)
        self.cases = []
        self.survol = None

    def mouseMoveEvent(self, e):
        d = self._jour_en(e.position())
        if d != self.survol:
            self.survol = d
            self.setCursor(Qt.CursorShape.PointingHandCursor if d else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, _e):
        self.survol = None
        self.update()

    def _jour_en(self, pos):
        for r, d in self.cases:
            if r.contains(pos):
                return d
        return None

    def mousePressEvent(self, e):
        d = self._jour_en(e.position())
        if d:
            self.page.ouvrir_jour(d)
        elif e.position().y() < 60:
            if e.position().x() < 70:
                self.page.changer_mois(-1)
            elif e.position().x() > self.width() - 70:
                self.page.changer_mois(1)

    def paintEvent(self, _e):
        from sport import texte
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        an, mo = self.page.an, self.page.mois
        texte(p, "‹", 34, 46, 34, col=OR, contour=None, align="c")
        texte(p, f"{tr(MOIS[mo - 1]).upper()} {an}", w / 2, 44, 28, col=TEXTE, contour=None, align="c")
        texte(p, "›", w - 34, 46, 34, col=OR, contour=None, align="c")
        cw = (w - 20) / 7
        y0 = 76
        for i, j in enumerate(JOURS):
            texte(p, tr(j), 10 + i * cw + cw / 2, y0, 13, col=GRIS, contour=None, align="c")
        sem = calendar.Calendar(0).monthdatescalendar(an, mo)
        ch = max(70.0, (h - y0 - 50) / len(sem))
        par = seances_par_jour(self.page.fen.cfg.get("sport_log", []))
        auj = datetime.date.today()
        self.cases = []
        for r_, ligne in enumerate(sem):
            for c_, d in enumerate(ligne):
                r = QRectF(10 + c_ * cw + 3, y0 + 14 + r_ * ch, cw - 6, ch - 6)
                hors = d.month != mo
                faites = par.get(d, [])
                pl = plan_du_jour(self.page.fen.cfg, d)
                self.cases.append((r, d))
                if faites:
                    g = QLinearGradient(r.topLeft(), r.bottomLeft())
                    g.setColorAt(0, QColor("#3a3110"))
                    g.setColorAt(1, QColor("#2a240c"))
                    p.setPen(QPen(QColor(OR), 2))
                    p.setBrush(g)
                elif pl:
                    p.setPen(QPen(QColor(OR), 2, Qt.PenStyle.DashLine))
                    p.setBrush(QColor("#1f2024"))
                else:
                    p.setPen(QPen(QColor("#33343a"), 1.5))
                    p.setBrush(QColor("#1d1e22"))
                if d == self.survol:
                    p.setBrush(QColor("#2c2d33") if not faites else p.brush())
                al = 0.35 if hors else 1.0
                p.setOpacity(al)
                p.drawRoundedRect(r, 6, 6)
                if d == auj:
                    p.setPen(QPen(QColor("#ffffff"), 3))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawRoundedRect(r.adjusted(-2, -2, 2, 2), 8, 8)
                texte(p, str(d.day), r.left() + 10, r.top() + 24, 19, col=OR if faites else TEXTE, contour=None, alpha=al)
                if faites:
                    texte(p, "✔", r.right() - 10, r.top() + 24, 17, col=OR, contour=None, align="r", alpha=al)
                    zones = []
                    for s in faites:
                        zones += [z for z in s.get("zones", []) if z not in zones]
                    texte(p, zones_txt(zones) if zones else tr("SÉANCE"), r.left() + 10, r.bottom() - 26, 11, col=TEXTE,
                          contour=None, alpha=al)
                    mn = sum(int(s.get("min", 0) or 0) for s in faites)
                    xp = sum(int(s.get("xp", 0) or 0) for s in faites)
                    texte(p, f"{mn} MIN · +{xp} XP", r.left() + 10, r.bottom() - 10, 10, col=GRIS, contour=None, gras=False, alpha=al)
                elif pl:
                    texte(p, tr("PRÉVU"), r.right() - 10, r.top() + 22, 10, col=OR, contour=None, align="r", alpha=al)
                    texte(p, pl.get("heure", ""), r.left() + 10, r.bottom() - 26, 11, col=GRIS, contour=None, gras=False, alpha=al)
                    texte(p, zones_txt(pl.get("zones")), r.left() + 10, r.bottom() - 10, 11, col=TEXTE, contour=None, alpha=al)
                elif not hors and d < auj and (d - datetime.timedelta(days=1)) in par:
                    texte(p, "😴 " + tr("repos"), r.left() + 10, r.bottom() - 10, 11, col="#6a6a70", contour=None, gras=False, alpha=al)
                p.setOpacity(1.0)
        ly = h - 14
        for i, (lab, st) in enumerate([("Séance faite", "f"), ("Séance prévue", "p"), ("Aujourd'hui", "a"),
                                       ("Clique sur un jour pour planifier", "")]):
            x = 14 + i * 210
            r = QRectF(x, ly - 14, 22, 18)
            if st == "f":
                p.setPen(QPen(QColor(OR), 2))
                p.setBrush(QColor("#3a3110"))
            elif st == "p":
                p.setPen(QPen(QColor(OR), 2, Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
            elif st == "a":
                p.setPen(QPen(QColor("#ffffff"), 3))
                p.setBrush(Qt.BrushStyle.NoBrush)
            if st:
                p.drawRoundedRect(r, 4, 4)
            texte(p, tr(lab), x + (32 if st else 0), ly, 12, col=GRIS, contour=None, gras=False)
        p.end()


class Vignette(QWidget):
    """Le coach qui montre un exercice de la prochaine séance (animé)."""

    def __init__(self, exo, coach, lieu):
        super().__init__()
        self.exo, self.coach, self.lieu = exo, coach, lieu
        self.co = None
        self.setFixedSize(160, 190)
        self.t0 = time.monotonic()
        self.tm = QTimer(self, interval=45, timeout=self.update)
        self.tm.start()

    def paintEvent(self, _e):
        import sport
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(0, 0, self.width(), self.height())
        path = QPainterPath()
        path.addRoundedRect(r, 6, 6)
        p.setClipPath(path)
        if self.co is None and sport.EXOS[self.exo].get("vue") != "profil":
            self.co = sport.Coach(self.coach)
        try:
            sport.dessiner_vignette(p, r, self.exo, self.coach, self.lieu, time.monotonic() - self.t0, co=self.co)
        except Exception:
            pass
        p.end()


class PageCalendrier(QWidget):
    def __init__(self, fen):
        super().__init__()
        self.fen = fen
        nettoyer(fen.cfg)
        auj = datetime.date.today()
        self.an, self.mois = auj.year, auj.month
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)
        g = QFrame()
        g.setObjectName("panneau")
        gv = QVBoxLayout(g)
        gv.setContentsMargins(12, 8, 12, 8)
        self.vue = Mois(self)
        gv.addWidget(self.vue)
        lay.addWidget(g, 1)
        self.droite = QFrame()
        self.droite.setObjectName("panneau")
        self.droite.setFixedWidth(max(440, min(520, int(fen.width() * 0.28))))
        lay.addWidget(self.droite)
        self.dv = QVBoxLayout(self.droite)
        self.dv.setContentsMargins(20, 16, 20, 16)
        self.dv.setSpacing(10)
        self.resume()

    def changer_mois(self, sens):
        m = self.mois + sens
        self.an += (m - 1) // 12
        self.mois = (m - 1) % 12 + 1
        self.vue.update()

    def _vider(self, lay=None):
        lay = lay or self.dv
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
            elif it.layout() is not None:
                self._vider(it.layout())
                it.layout().deleteLater()

    def _titre(self, txt):
        t = QLabel(txt.upper())
        t.setObjectName("titre2")
        self.dv.addWidget(t)

    # ---- la colonne de droite : la semaine, la série, la prochaine séance, une recette
    def resume(self):
        self._vider()
        cfg = self.fen.cfg
        log = cfg.get("sport_log", [])
        self._titre(tr("Cette semaine"))
        n = nb_semaine(log)
        ligne = QHBoxLayout()
        for i in range(OBJECTIF):
            b = QLabel("✔" if i < n else str(i + 1))
            b.setAlignment(Qt.AlignmentFlag.AlignCenter)
            b.setFixedSize(54, 54)
            b.setStyleSheet(f"background: {OR if i < n else '#24262c'}; color: {'#111' if i < n else GRIS};"
                            f" border: 2px solid {OR if i < n else BORD}; border-radius: 3px; font-size: 22px; font-weight: 900;")
            ligne.addWidget(b)
        ligne.addStretch()
        self.dv.addLayout(ligne)
        obj = QLabel(f"{min(n, 99)} / {OBJECTIF} " + tr("séances") + " · " +
                     (tr("objectif atteint !") if n >= OBJECTIF else
                      tr("les guides conseillent 2 à 3 séances de renforcement par semaine")))
        obj.setObjectName("desc")
        obj.setWordWrap(True)
        self.dv.addWidget(obj)
        sr = serie_semaines(log)
        bande = QLabel(f"🔥&nbsp;&nbsp;<b style='color:{OR}'>" +
                       (tr("{} semaine(s) d'affilée à l'objectif").format(sr) if sr else tr("Lance ta série cette semaine !")) +
                       f"</b><br><span style='color:{GRIS}'>" + tr("{} min de sport ce mois-ci").format(minutes_mois(log)) +
                       "</span>")
        bande.setObjectName("bande")
        self.dv.addWidget(bande)
        self._titre(tr("Prochaine séance"))
        pr = prochaine(cfg)
        if pr:
            cadre = QFrame()
            cadre.setStyleSheet(f"QFrame {{ background: #1d1e22; border: 2px solid {OR}; border-radius: 6px; }}"
                                "QLabel { border: none; }")
            cl = QHBoxLayout(cadre)
            cl.setContentsMargins(10, 10, 10, 10)
            import sport
            zones = pr.get("zones") or ["tout"]
            ex = (sport.exos_zone(zones[0] if zones[0] != "tout" else "jambes", pr.get("lieu", "maison"),
                                  cfg.get("sport_niveau", "normal")) or ["squat"])[0]
            cl.addWidget(Vignette(ex, pr.get("coach", "viki"), pr.get("lieu", "maison")))
            info = QVBoxLayout()
            d = _jour(pr["date"])
            for txt, css in ((date_longue(d, pr.get("heure")).upper(), f"color:{OR}; font-size:15px; font-weight:900"),
                             (zones_txt(zones), f"color:{TEXTE}; font-size:20px; font-weight:900"),
                             (f"{tr('Maison') if pr.get('lieu') == 'maison' else tr('Salle')} · "
                              f"{'Brasier' if pr.get('coach') == 'brasier' else 'Viki'} · {pr.get('minutes', 20)} min",
                              f"color:{GRIS}; font-size:13px"),
                             ("⏰ " + tr("Viki te le rappelle 15 min avant") if pr.get("rappel", True) else "",
                              "color:#e8e4d8; font-size:13px")):
                if txt:
                    l = QLabel(txt)
                    l.setStyleSheet(css)
                    l.setWordWrap(True)
                    info.addWidget(l)
            info.addStretch()
            go = QPushButton("▶  " + tr("LANCER"))
            go.setObjectName("gros")
            go.setMinimumHeight(40)
            go.clicked.connect(lambda _c=False, p=pr: self.lancer(p))
            info.addWidget(go)
            cl.addLayout(info, 1)
            self.dv.addWidget(cadre)
        else:
            l = QLabel(tr("Aucune séance prévue. Clique sur un jour du calendrier pour en planifier une."))
            l.setObjectName("desc")
            l.setWordWrap(True)
            self.dv.addWidget(l)
        self._titre(tr("Après ta séance"))
        import sport_recettes as SR
        cle = SR.recette_apres(datetime.date.today().toordinal())
        r = SR.RECETTES[cle]
        b = QPushButton(f"🥗  {tr(r[0])}\n⏱ {r[2]} min · {tr('glucides + protéines pour récupérer')}   ›")
        b.setObjectName("ctrl")
        b.setStyleSheet("text-align: left;")
        b.setMinimumHeight(64)
        b.clicked.connect(lambda _c=False, k=cle: self.fen.afficher_onglet("recettes", recette=k))
        self.dv.addWidget(b)
        self.dv.addStretch()
        plus = QPushButton("+  " + tr("PLANIFIER UNE SÉANCE"))
        plus.setObjectName("gros")
        plus.setMinimumHeight(52)
        plus.clicked.connect(lambda: self.ouvrir_jour(self._prochain_jour_libre()))
        self.dv.addWidget(plus)
        self.fen._marquer()

    def _prochain_jour_libre(self):
        d = datetime.date.today()
        par = seances_par_jour(self.fen.cfg.get("sport_log", []))
        for k in range(0, 14):
            j = d + datetime.timedelta(days=k)
            if not plan_du_jour(self.fen.cfg, j) and j not in par:
                return j
        return d

    def lancer(self, pl):
        f = self.fen
        f.zones = [z for z in pl.get("zones", []) if z] or ["tout"]
        f.lieu = pl.get("lieu", f.lieu)
        f.coach_nom = pl.get("coach", f.coach_nom)
        f.minutes = int(pl.get("minutes", f.minutes))
        f.afficher_onglet("seance")
        f.lancer_zones()

    # ---- planifier un jour
    def ouvrir_jour(self, d):
        cfg = self.fen.cfg
        if d < datetime.date.today():
            faites = seances_par_jour(cfg.get("sport_log", [])).get(d)
            self._vider()
            self._titre(date_longue(d))
            if faites:
                import sport
                for s in faites:
                    l = QLabel(f"✔ <b>{zones_txt(s.get('zones'))}</b> · {s.get('min', 0)} min · +{s.get('xp', 0)} XP<br>"
                               f"<span style='color:{GRIS}'>" +
                               ", ".join(tr(sport.EXOS[e]["nom"]) for e in s.get("exos", []) if e in sport.EXOS) + "</span>")
                    l.setObjectName("bande")
                    l.setWordWrap(True)
                    self.dv.addWidget(l)
            else:
                l = QLabel(tr("Pas de séance ce jour-là. Le repos fait aussi partie de l'entraînement !"))
                l.setObjectName("desc")
                l.setWordWrap(True)
                self.dv.addWidget(l)
            self.dv.addStretch()
            ret = QPushButton("‹  " + tr("RETOUR"))
            ret.setObjectName("choix")
            ret.setMinimumHeight(44)
            ret.clicked.connect(self.resume)
            self.dv.addWidget(ret)
            self.fen._marquer()
            return
        pl = plan_du_jour(cfg, d)
        self.edition = dict(pl) if pl else {"date": d.isoformat(), "heure": "18:00", "zones": list(self.fen.zones),
                                            "lieu": self.fen.lieu, "coach": self.fen.coach_nom,
                                            "minutes": self.fen.minutes, "rappel": True}
        self.existe = pl is not None
        self.formulaire()

    def formulaire(self):
        import sport
        e = self.edition
        self._vider()
        self._titre(tr("Planifier") + " · " + date_longue(_jour(e["date"])))
        g = QGridLayout()
        g.setHorizontalSpacing(6)
        g.setVerticalSpacing(6)

        def groupe(ligne, titre, choix, actuel, cle):
            lab = QLabel(titre)
            lab.setObjectName("desc")
            g.addWidget(lab, ligne, 0)
            for i, (k, txt) in enumerate(choix):
                b = QPushButton(txt.upper())
                b.setObjectName("choix")
                b.setCheckable(True)
                b.setChecked(k == actuel)
                b.setMinimumHeight(b.fontMetrics().height() + 18)
                b.clicked.connect(lambda _c=False, k=k: self._maj(cle, k))
                g.addWidget(b, ligne, 1 + i)
        groupe(0, tr("Heure"), [("08:00", "8 h"), ("12:30", "12 h 30"), ("18:00", "18 h"), ("20:00", "20 h")],
               e["heure"], "heure")
        groupe(1, tr("Où ?"), [("maison", tr("Maison")), ("salle", tr("Salle"))], e["lieu"], "lieu")
        groupe(2, tr("Coach"), [("viki", "Viki"), ("brasier", "Brasier")], e["coach"], "coach")
        groupe(3, tr("Durée"), [(10, "10 min"), (20, "20 min"), (30, "30 min")], e["minutes"], "minutes")
        groupe(4, tr("Rappel"), [(True, tr("15 min avant")), (False, tr("Non"))], e.get("rappel", True), "rappel")
        self.dv.addLayout(g)
        lz = QLabel(tr("Zones à travailler"))
        lz.setObjectName("desc")
        self.dv.addWidget(lz)
        pz = QGridLayout()
        pz.setSpacing(6)
        for i, (k, nom) in enumerate(sport.ZONES.items()):
            b = QPushButton(tr(nom).upper().replace("&", "&&"))
            b.setObjectName("choix")
            b.setCheckable(True)
            b.setChecked(k in e["zones"])
            b.setMinimumHeight(b.fontMetrics().height() + 16)
            b.clicked.connect(lambda _c=False, k=k: self._zone(k))
            pz.addWidget(b, i // 3, i % 3)
        self.dv.addLayout(pz)
        self.dv.addStretch()
        bas = QHBoxLayout()
        ann = QPushButton(tr("ANNULER"))
        ann.setObjectName("choix")
        ann.setMinimumHeight(48)
        ann.clicked.connect(self.resume)
        bas.addWidget(ann)
        if self.existe:
            sup = QPushButton(tr("SUPPRIMER"))
            sup.setObjectName("mal")
            sup.setMinimumHeight(48)
            sup.clicked.connect(self.supprimer)
            bas.addWidget(sup)
        ok = QPushButton("✔  " + tr("ENREGISTRER"))
        ok.setObjectName("gros")
        ok.setMinimumHeight(48)
        ok.clicked.connect(self.enregistrer)
        bas.addWidget(ok, 1)
        self.dv.addLayout(bas)
        self.fen._marquer()

    def _maj(self, cle, k):
        self.edition[cle] = k
        self.formulaire()

    def _zone(self, k):
        z = [x for x in self.edition["zones"] if x != "tout"]
        if k == "tout":
            z = ["tout"]
        elif k in z:
            z.remove(k)
        else:
            z.append(k)
        self.edition["zones"] = z or ["tout"]
        self.formulaire()

    def enregistrer(self):
        cfg = self.fen.cfg
        d = _jour(self.edition["date"])
        cfg["sport_plan"] = [p for p in plans(cfg) if _jour(p.get("date")) != d]
        e = dict(self.edition)
        e.pop("rappele", None)
        cfg["sport_plan"].append(e)
        cfg["sport_plan"].sort(key=lambda p: (p.get("date", ""), p.get("heure", "")))
        self.fen._sauver()
        self.vue.update()
        self.resume()

    def supprimer(self):
        cfg = self.fen.cfg
        d = _jour(self.edition["date"])
        cfg["sport_plan"] = [p for p in plans(cfg) if _jour(p.get("date")) != d]
        self.fen._sauver()
        self.vue.update()
        self.resume()
