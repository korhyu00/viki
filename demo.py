"""🎬 Le mode démo : en quelques minutes, elle montre (presque) tout ce qu'elle sait faire — pratique pour une
vidéo ou pour présenter Viki à quelqu'un. Chaque étape ouvre une fenêtre, la montre, puis la referme toute seule.
« Arrête la démo » (ou le bouton Arrêter) arrête tout et referme ce qu'elle a ouvert."""
import datetime

from PyQt6.QtCore import QPoint, QPointF, Qt, QTimer
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import QApplication, QPushButton, QWidget


BLAGUES = {   # déjà dans la bonne langue (pas traduites)
    "en": "Why did the computer go to the doctor? Because it had a virus… but don't worry, it's feeling byte-ter now!",
    "es": "¿Qué le dice un semáforo a otro? ¡No me mires, que me estoy cambiando!",
    "ru": "Почему компьютер замёрз? Он оставил все окна открытыми!",
    "zh": "电脑为什么感冒了？因为它把所有窗口都开着！",
    "ja": "パソコンが風邪をひいたのはなぜ？ウィンドウを全部開けっぱなしにしてたから！",
    "hi": "कंप्यूटर को ठंड क्यों लग गई? क्योंकि उसने सारी विंडोज़ खुली छोड़ दी थीं!",
}


def etapes(comp):
    """[(texte dit, action, durée en s)] : seulement ce qui existe sur ce PC."""
    nom = comp.char.get("name", "Viki")
    E = []

    def a(attr):
        return callable(getattr(comp, attr, None))

    def appel(attr, *args, **kw):
        return lambda: getattr(comp, attr)(*args, **kw)

    def ajoute(texte, action=None, duree=7, si=True):
        if si:
            E.append((texte, action, duree))

    ajoute(f"Coucou ! Moi c'est {nom}. Je vis sur ton bureau, et tout reste sur ton PC. Je te fais la visite ?",
           None, 6)
    ajoute("Tu peux me parler directement au micro : clique sur 🎤, ou appelle-moi par mon prénom. Par exemple : "
           "« {}, quel temps fera-t-il demain ? », « mets un minuteur de dix minutes », « raconte-moi une blague » "
           "ou « on joue au Puissance 4 ».".format(nom), None, 13)
    # ---- au quotidien
    ajoute("D'abord, ta journée : la météo, ton agenda et tes rappels, au même endroit.",
           appel("open_aujourdhui"), 8, a("open_aujourdhui"))
    ajoute("Je garde ta liste de séries, de films et de mangas à suivre.", appel("open_liste"), 6, a("open_liste"))
    ajoute("Ton planning de la semaine.", appel("open_planning"), 6, a("open_planning"))
    ajoute("Autour de moi : je te trouve les restos, cafés, boulangeries ou pharmacies près de chez toi, sur une "
           "carte (ici un exemple : la vraie recherche passe par internet seulement quand tu me la demandes).",
           lambda: _autour(comp), 10, a("nearby") and _a_autour())
    ajoute("En cuisine, je te guide pas à pas, avec le minuteur dans chaque étape.", appel("open_cuisine"), 8,
           a("open_cuisine"))
    ajoute("Et des recettes sportives, avec les protéines et les calories.", appel("open_cuisine", sportif=True), 7,
           a("open_cuisine"))
    ajoute("Pour bouger : des séances de muscu et d'étirements, à ton niveau.", appel("open_muscu"), 7, a("open_muscu"))
    ajoute("Je t'aide aussi à prendre soin de toi : eau, sommeil, médicaments, humeur.", appel("open_sante"), 7,
           a("open_sante"))
    # ---- les jeux
    def p4():
        comp.start_game("p4")
        g = (getattr(comp, "jeux_win", {}) or {}).get("p4")
        if g:
            QTimer.singleShot(2500, lambda: g.peut_jouer() and g.jouer(3))
            QTimer.singleShot(6500, lambda: g.peut_jouer() and g.jouer(4))
    ajoute("On joue ensemble ! Un Puissance 4 ? Je joue pour de vrai… et je commente en direct.", p4, 10,
           a("start_game"))

    def dames():
        comp.start_game("dames")
        g = comp.jeux_win.get("dames")
        if g:
            g.c_theme_pl.setCurrentIndex(1)
    ajoute("Les dames, avec plein de couleurs de plateau : bois, marbre, menthe, nuit…", dames, 7, a("start_game"))

    def chevaux():
        comp.start_game("chevaux")
        g = comp.jeux_win.get("chevaux")
        if g:
            QTimer.singleShot(1200, g.lancer)
    ajoute("Les petits chevaux : on prend le dé avec la main, on le secoue… et on peut jouer jusqu'à quatre !",
           chevaux, 8, a("start_game"))

    def cartes():
        comp.start_game("bataille")
        g = comp.jeux_win.get("bataille")
        if g:
            QTimer.singleShot(1500, lambda: g.poser(0))
    ajoute("Des jeux de cartes, au rythme que tu veux : c'est toi qui poses et qui ramasses.", cartes, 9,
           a("start_game"))

    def joueurs():
        comp.start_game("huit")
        g = comp.jeux_win.get("huit")
        if g:
            QTimer.singleShot(800, g.ouvrir_joueurs)
    ajoute("Et tous les jeux se jouent à plusieurs : tes amis sur ce PC, ou de petits ordinateurs.", joueurs, 8,
           a("start_game"))
    ajoute("Le memory, le pendu, le morpion, pierre-feuille-ciseaux… il y en a plein !", appel("start_game", "memory"),
           6, a("start_game"))
    # ---- détente
    def peche():
        comp.open_detente("peche")
        QTimer.singleShot(1500, lambda: _lac(comp))
    ajoute("Mon coin détente : la pêche. Plus on lance loin, plus les poissons sont rares !", peche, 10,
           a("open_detente"))
    ajoute("Mon jardin pousse même quand je suis fermée. Tu m'aides à arroser ?", appel("open_detente", "jardin"), 8,
           a("open_detente"))
    ajoute("On dessine aussi : un thème différent chaque jour.", appel("open_dessin"), 7, a("open_dessin"))

    # ---- elle et toi
    ajoute("Je me souviens de ce que tu me racontes. Tu peux tout relire, corriger ou effacer.",
           appel("open_memoire"), 7, a("open_memoire"))
    ajoute("Et je garde nos meilleurs moments dans un album.", appel("open_album"), 6, a("open_album"))
    if datetime.date.today().month == 12:
        ajoute("En décembre, on ouvre ensemble le calendrier de l'Avent !", appel("open_avent"), 7, a("open_avent"))
    ajoute("Tu peux changer mon look…", appel("open_look"), 6, a("open_look"))
    ajoute("…choisir une autre amie dans la galerie, ou ajouter tes propres personnages : une image, un GIF, une "
           "vidéo ou un modèle Spine. Je retire le fond toute seule !", appel("open_gallery"), 9, a("open_gallery"))
    lang = (comp.cfg.get("langue") or "fr")[:2]
    def blague():
        d = getattr(comp, "_demo", None)
        if d is not None:
            d.libre(4)                      # (cette fois, elle a le droit de parler en plus de la démo)
        comp.say("😄 " + BLAGUES[lang]) if lang in BLAGUES else comp.tell_joke()
    if lang in BLAGUES:                     # (les blagues françaises sont des jeux de mots intraduisibles)
        ajoute("Tiens, une blague pour la route :", lambda: QTimer.singleShot(2500, blague), 8)
    else:
        ajoute("Tiens, une blague pour la route :", lambda: QTimer.singleShot(2500, blague), 7, a("tell_joke"))
    # ---- les mails, les images, la musique
    ajoute("Tes mails : je te dis qui t'a écrit, je te les lis à voix haute, et je t'aide à répondre.",
           appel("ouvrir_mails"), 8, a("ouvrir_mails"))

    def images():
        comp.open_studio(prompt="un chat astronaute qui flotte au-dessus de la Terre, couleurs douces")
    ajoute("Je crée des images à partir de ce que tu décris…", images, 8, a("open_studio"))

    def musique():
        comp.open_music_studio()
        w = getattr(comp, "music_studio", None)
        try:
            w.theme.setText("Un petit matin d'hiver, un chocolat chaud et la neige qui tombe")
            w.tags.setText("pop douce, piano, guitare acoustique")
        except Exception:
            pass
    ajoute("…et de la musique : tu donnes un thème et un style, et je compose une chanson.", musique, 9,
           a("open_music_studio"))
    ajoute("Je traduis les mangas page par page, et je te lis tes livres à voix haute.", appel("open_manga"), 7,
           a("open_manga"))
    # ---- le coin des développeurs
    def commandes():
        comp.montrer_commandes([{"type": "commande", "texte": "sudo pacman -Syu"},
                                {"type": "commande", "texte": 'git commit -m "Ajoute le mode démo"'},
                                {"type": "code", "texte": "def bonjour(nom):\n    return f\"Coucou {nom} !\""}],
                               titre="💻 Exemple")
    ajoute("Pour les développeurs : chaque commande que je donne arrive dans une carte, prête à copier.",
           commandes, 8, a("montrer_commandes"))
    ajoute("Je garde tes commandes préférées dans un carnet…", appel("ouvrir_carnet"), 6, a("ouvrir_carnet"))
    ajoute("…et tes bouts de code dans tes snippets.", appel("show_snippets"), 6, a("show_snippets"))
    ajoute("Je tiens le journal de tes projets : ce que tu as fait, commit après commit.",
           appel("show_project_journal"), 7, a("show_project_journal"))
    ajoute("Je surveille tes conteneurs Docker.", appel("open_docker"), 6, a("open_docker"))
    ajoute("Tu copies une erreur ? Je te l'explique simplement. Et dans le terminal, Alt+E t'explique une commande "
           "avant que tu la lances.", None, 8)
    # ---- le PC
    ajoute("Ton PC rame ? Je te montre tout de suite ce qui consomme.", appel("why_slow", muet=True), 8, a("why_slow"))
    ajoute("Je veille sur ton PC : ce qui consomme, la place sur le disque, les mises à jour.",
           appel("open_dashboard"), 8, a("open_dashboard"))
    ajoute("Je t'aide pour ta sécurité : des mots de passe solides, que je ne garde jamais.",
           appel("open_passwords"), 7, a("open_passwords"))
    ajoute("Ta vie privée aussi : qui a accès à quoi, ce qui est ouvert sur ta box.", appel("open_privacy", 0), 7,
           a("open_privacy"))
    ajoute("Je range ton bureau et tes téléchargements (et je peux tout remettre comme avant).",
           appel("open_rangement"), 7, a("open_rangement"))
    ajoute("Et si tu cherches quoi me demander, tout est rangé ici, en grandes fiches.", appel("ouvrir_livre"), 8,
           a("ouvrir_livre"))
    ajoute("Mon curseur : ta souris devient la mienne, rose avec mon visage. Et avec Meta+Alt+Espace, une roue "
           "s'ouvre autour du pointeur : « C'est quoi ça ? », copier ou traduire le texte juste là, prendre une "
           "couleur, ou « Montre-moi… » pour que je te guide sur l'écran.", lambda: _curseur(comp), 16, _a_curseur())
    ajoute("Je papote aussi avec toi, je te lis l'actu quand tu me la demandes, je te réveille le matin… "
           "et je parle plusieurs langues !", None, 8)
    ajoute("Et ce n'est qu'un aperçu : je sais faire un tas d'autres choses ! Des minuteurs, des notes, des rappels, "
           "regarder ton écran, traduire, corriger tes textes… Demande-moi, tout simplement.", None, 10)

    def fin():
        if hasattr(comp, "confetti"):
            comp.confetti(4)
    ajoute("Et pour tout retrouver : un clic droit sur moi. Tout est rangé dans ces menus !",
           lambda: _clic_droit(comp), 30, hasattr(comp, "menu"))
    ajoute("Voilà ! À toi de jouer ! 💜", fin, 6)
    return E


EXEMPLES_AUTOUR = [("Le Petit Bistrot", "restaurant", "français", 120, 0.0004, 0.0011),
                   ("Pâtisserie des Lilas", "boulangerie", "", 210, -0.0012, 0.0006),
                   ("Café du Coin", "café", "", 260, 0.0016, -0.0009),
                   ("Sakura Ramen", "restaurant", "japonais", 340, -0.0006, -0.0024),
                   ("Pizzeria Bella", "restaurant", "pizza", 450, 0.0029, 0.0017)]


TEMP = []          # ce que la démo dessine elle-même (faux curseur, roue, menus) : refermé à chaque étape


def _a_curseur():
    try:
        import curseur_viki  # noqa: F401
        return True
    except Exception:
        return False


class FauxCurseur(QWidget):
    """Le pointeur de Viki, dessiné et promené sur l'écran (le vrai thème n'est jamais changé par la démo)."""

    def __init__(self, img):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.img = img
        self.resize(img.width(), img.height())

    def paintEvent(self, _e):
        p = QPainter(self)
        p.drawImage(0, 0, self.img)


def _curseur(comp):
    import math
    import curseur_viki as cv
    if cv.AVATAR.get("img") is None and hasattr(comp, "_avatar_viki"):
        try:
            cv.AVATAR["img"] = comp._avatar_viki()
        except Exception:
            pass
    f = FauxCurseur(cv.image("fleche", 64))
    TEMP.append(f)
    scr = QApplication.primaryScreen().availableGeometry()
    droite = comp.frameGeometry().center().x() > scr.center().x()     # la roue du côté où elle n'est pas
    cx, cy = scr.x() + scr.width() * (0.27 if droite else 0.73), scr.y() + scr.height() * 0.45
    t = {"k": 0}

    def bouge():
        if not f.isVisible():
            return
        t["k"] += 1
        k = t["k"] / 60
        if k <= 1:                                   # une jolie boucle jusqu'au centre
            x = cx + (1 - k) * 360 * math.cos(k * 5)
            y = cy + (1 - k) * 220 * math.sin(k * 5)
            f.move(int(x), int(y))
            QTimer.singleShot(30, bouge)
        else:
            roue()
    f.move(int(cx + 360), int(cy))
    f.show()
    bouge()

    def roue():
        police = ""
        try:
            import compagnon
            police = compagnon.icon_family()
        except Exception:
            pass
        r = cv.Roue(QPoint(int(cx), int(cy)), police)
        TEMP.append(r)
        r.show()
        for i in range(len(cv.ACTIONS)):              # elle survole chaque choix, l'un après l'autre
            QTimer.singleShot(900 + i * 1100, lambda i=i: _survol(r, i))
        f.raise_()

    def _survol(r, i):
        try:
            if r.isVisible():
                r.survol = i
                r.update()
                q = r.mapToGlobal(r._pos(i).toPoint())
                f.move(q.x() - 4, q.y() - 4)
                f.raise_()
        except RuntimeError:
            pass


def _clic_droit(comp):
    """Ouvre le menu du clic droit à côté d'elle, puis chaque sous-menu, l'un après l'autre."""
    m = comp.menu
    scr = QApplication.primaryScreen().availableGeometry()
    g = comp.frameGeometry()
    if g.center().x() > scr.center().x():          # elle est à droite : le menu (et ses sous-menus) à sa gauche
        x = g.left() + int(getattr(comp, "char_cx", g.width() / 2) - getattr(comp, "cw", 160) / 2) - 760
    else:
        x = g.right() + 40
    x = max(scr.x() + 10, min(x, scr.right() - 760))
    y = max(scr.y() + 20, min(g.top() + 60, scr.bottom() - 720))
    pos = QPoint(x, y)
    m.popup(pos)
    TEMP.append(m)
    subs = [a for a in m.actions() if a.menu() is not None and a.isVisible() and a.isEnabled()]
    pas = max(1500, min(2600, int(26000 / max(1, len(subs)))))

    def ouvre(i):
        if not m.isVisible():
            return
        for a in subs:
            try:
                a.menu().hide()
            except RuntimeError:
                pass
        if i >= len(subs):
            return
        a = subs[i]
        m.setActiveAction(a)
        g = m.actionGeometry(a)
        sm = a.menu()
        TEMP.append(sm)
        sm.popup(m.mapToGlobal(g.topRight()))
        QTimer.singleShot(pas, lambda: ouvre(i + 1))
    QTimer.singleShot(1200, lambda: ouvre(0))


def _a_autour():
    try:
        import autour  # noqa: F401
        return True
    except Exception:
        return False


def _autour(comp):
    """Une carte d'exemple, sans internet (lieux inventés, plan dessiné)."""
    import autour as au
    w = getattr(comp, "nearby_win", None)
    if w is None:
        comp.nearby_win = w = au.make_window(comp)
    la, lo = 48.8566, 2.3522
    places = [{"nom": n, "lat": la + dla, "lon": lo + dlo, "type": t, "cuisine": c, "adresse": "", "ville": "",
               "horaires": "", "site": "", "tel": "", "vegan": "", "emporter": "", "osm": "", "dist": d}
              for n, t, c, d, dla, dlo in EXEMPLES_AUTOUR]
    w.map.hors_ligne = True
    w.show_results((la, lo), "toi (exemple)", places, "restaurant", None, 500)
    w.show()
    QTimer.singleShot(2500, lambda: w.select(0))


def _lac(comp):
    d = getattr(comp, "detente_win", None)
    try:
        d.lac.lancer(QPointF(0.6, 0.55))
    except Exception:
        pass


# ce qui fait partie d'elle (on ne le ferme jamais) : sa barre, ses effets, la saisie, la guirlande…
GARDER = {"Guirlande", "Citrouille", "Overlay", "Oeuf", "DemoBarre", "Bar", "Etoile", "Calque", "Points", "Tuto",
          "ClipPopup", "EnCours", "InputBox", "Companion", "Particle", "Bulle", "Ronds"}


def _fenetres(comp):
    """Les vraies fenêtres ouvertes (pas Viki, ni ses bulles, menus, guirlande…)."""
    out = set()
    for w in QApplication.topLevelWidgets():
        try:
            if w is comp or not w.isVisible() or not w.isWindow():
                continue
            if w.windowType() not in (Qt.WindowType.Window, Qt.WindowType.Dialog, Qt.WindowType.Tool):
                continue
            if w.__class__.__name__ in GARDER:
                continue
            out.add(w)
        except RuntimeError:
            pass
    return out


class DemoBarre(QPushButton):
    """Un petit bouton « ⏹ Arrêter la démo » en haut de l'écran."""

    def __init__(self, demo):
        try:
            import i18n
            txt = i18n.tr("⏹ Arrêter la démo")
        except Exception:
            txt = "⏹ Arrêter la démo"
        super().__init__(txt)
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setStyleSheet("QPushButton { background: #2e1624; color: white; border: none; border-radius: 14px; "
                           "padding: 8px 16px; font-weight: 700; } QPushButton:hover { background: #4a2540; }")
        self.clicked.connect(demo.comp.stop_demo)
        scr = QApplication.primaryScreen().availableGeometry()
        self.adjustSize()
        self.move(scr.x() + scr.width() // 2 - self.width() // 2, scr.y() + 8)


class Demo:
    def __init__(self, comp):
        self.comp = comp
        self.etapes = etapes(comp)
        self.k = -1
        self.actif = True
        self.ouvertes = set()                   # ce que la démo a ouvert (on le referme)
        self.initiales = _fenetres(comp)        # ce qui était déjà ouvert avant : on n'y touche pas
        self.minuteur = QTimer(singleShot=True, timeout=self._fin_etape)
        self.attente = 0
        self.blanc = False
        self.barre = None

    def libre(self, secondes):
        import time
        self._libre = time.monotonic() + secondes

    def _filtre_say(self, texte, *a, **k):
        """Juste après chaque étape, seules ses phrases de démo passent : une fenêtre qui s'ouvre ne lui coupe plus la
        parole. Le reste du temps (si tu lui parles pendant la démo), elle répond normalement."""
        import time
        now = time.monotonic()
        if texte in self.a_dire or now < getattr(self, "_libre", 0) or now > getattr(self, "_muet", 0):
            return self._say(texte, *a, **k)

    def lancer(self):
        self.a_dire = {t for t, _a, _d in self.etapes if t}
        self._say_avant = self.comp.__dict__.get("say")
        self._say = self.comp.say
        self.comp.say = self._filtre_say
        try:
            self.barre = DemoBarre(self)
            self.barre.show()
        except Exception:
            self.barre = None
        self.suivante()

    def _fermer(self):
        """Referme tout ce qui s'est ouvert depuis le début de la démo (même ce qui s'est ouvert en retard)."""
        while TEMP:
            w = TEMP.pop()
            try:
                w.hide() if hasattr(w, "menuAction") else w.close()
            except RuntimeError:
                pass
        a_fermer = (_fenetres(self.comp) - self.initiales) | self.ouvertes
        for w in list(a_fermer):
            try:
                w.close()
                if w.isVisible():                   # (une fenêtre qui refuse de se fermer : on la cache)
                    w.hide()
            except RuntimeError:
                pass
        self.ouvertes = set()

    def suivante(self):
        if not self.actif:
            return
        self._fermer()
        self.k += 1
        if self.k >= len(self.etapes):
            return self.arreter(fini=True)
        texte, action, duree = self.etapes[self.k]
        avant = _fenetres(self.comp)
        if texte:
            self.comp.say(texte)
        if action:
            import time
            self._muet = time.monotonic() + 3
            try:
                action()
            except Exception as e:
                print("Démo :", e)

        def noter():
            self.ouvertes |= _fenetres(self.comp) - avant
        QTimer.singleShot(1500, noter)
        QTimer.singleShot(max(1600, int(duree * 1000) - 300), noter)   # (une fenêtre un peu lente à s'ouvrir)
        self.attente = 0
        self.minuteur.start(int(duree * 1000))

    def _parle(self):
        try:
            return bool(self.comp.is_speaking())
        except Exception:
            return False

    def _fin_etape(self):
        """La durée est passée : si elle parle encore, on attend qu'elle ait fini sa phrase (puis un petit blanc)."""
        if not self.actif:
            return
        if self._parle() and self.attente < 60 * 1000:
            self.attente += 300
            self.blanc = True
            return QTimer.singleShot(300, self._fin_etape)
        if getattr(self, "blanc", False):
            self.blanc = False
            return QTimer.singleShot(700, self._fin_etape)
        self.suivante()

    def arreter(self, fini=False):
        self.actif = False
        if self.comp.__dict__.get("say") == self._filtre_say:
            if self._say_avant is not None:
                self.comp.say = self._say_avant
            else:
                del self.comp.say
        self.minuteur.stop()
        QTimer.singleShot(0 if not fini else 100, self._fermer)
        QTimer.singleShot(1500, self._fermer)          # (et ce qui s'ouvrirait juste après)
        if self.barre is not None:
            self.barre.close()
            self.barre = None
