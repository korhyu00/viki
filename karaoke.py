"""🎤 Le karaoké de Viki : elle invente une mélodie (jamais une chanson existante), tu écris les paroles,
et vous chantez ensemble : la petite balle saute de mot en mot. Les chansons sont gardées sur le PC."""
import math
import random
import time
import wave
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget)

try:
    from i18n import tr
except Exception:
    def tr(t):
        return t

GAMMES = {"Joyeuse": [0, 2, 4, 7, 9], "Douce": [0, 3, 5, 7, 10], "Rêveuse": [0, 2, 4, 6, 7, 9, 11]}
RYTHMES = [[1, 1, 1, 1, 1, 1, 2], [1, 1, 2, 1, 1, 2], [0.5, 0.5, 1, 1, 1, 2, 2], [1, 0.5, 0.5, 1, 1, 1, 1, 2]]


def inventer(graine=None, ambiance="Joyeuse"):
    """Une mélodie de 4 phrases : [(phrase, [(note midi, durée en temps), …]), …]. Rien de copié : du hasard."""
    rnd = random.Random(graine)
    gamme = GAMMES.get(ambiance, GAMMES["Joyeuse"])
    base = rnd.choice((60, 62, 64, 65, 67))
    motif = rnd.choice(RYTHMES)
    phrases = []
    pos = 2
    for k in range(4):
        notes = []
        rythme = motif if k != 2 else rnd.choice(RYTHMES)
        for i, d in enumerate(rythme):
            pos = max(0, min(len(gamme) * 2 - 1, pos + rnd.choice((-2, -1, -1, 0, 1, 1, 2))))
            if k in (1, 3) and i == len(rythme) - 1:
                pos = 0 if k == 3 else len(gamme) // 2           # on finit sur la note de base : ça « retombe »
            oct_, deg = divmod(pos, len(gamme))
            notes.append((base + 12 * oct_ + gamme[deg], d))
        phrases.append(notes)
    return phrases


def synthetiser(phrases, chemin, tempo=96, timbre="piano"):
    """Fabrique le .wav de la mélodie (un petit piano doux), avec un temps de silence au début."""
    import numpy as np
    sr = 22050
    temps = 60.0 / tempo
    morceaux = [np.zeros(int(sr * temps))]
    for notes in phrases:
        for note, duree in notes:
            f = 440.0 * 2 ** ((note - 69) / 12)
            t = np.arange(int(sr * duree * temps)) / sr
            env = np.minimum(1.0, t / 0.015) * np.exp(-t * (2.2 if timbre == "piano" else 0.8))
            v = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) + 0.12 * np.sin(6 * np.pi * f * t)) * env
            morceaux.append(v * 0.32)
        morceaux.append(np.zeros(int(sr * temps * 0.5)))
    a = np.clip(np.concatenate(morceaux), -1, 1)
    with wave.open(str(chemin), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((a * 32000).astype("<i2").tobytes())
    return temps


def chronologie(phrases, tempo=96):
    """[(début, fin, phrase, n° de note)] en secondes, à partir du début du .wav."""
    temps = 60.0 / tempo
    t = temps
    out = []
    for k, notes in enumerate(phrases):
        for i, (_n, d) in enumerate(notes):
            out.append((t, t + d * temps, k, i))
            t += d * temps
        t += temps * 0.5
    return out, t


# ------------------------------------------------------------------ 🎙️ sa voix qui chante
def _lire_wav(chemin):
    import numpy as np
    with wave.open(str(chemin), "rb") as w:
        sr, n, ch, sw = w.getframerate(), w.getnframes(), w.getnchannels(), w.getsampwidth()
        data = w.readframes(n)
    if sw != 2:
        raise ValueError("wav 16 bits attendu")
    x = np.frombuffer(data, "<i2").astype(np.float32) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x, sr


def _reechantillonner(x, n):
    import numpy as np
    if n <= 1 or len(x) < 2:
        return x[:max(0, n)]
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def _rogner(x, seuil=0.03):
    import numpy as np
    if not len(x):
        return x
    m = np.abs(x)
    idx = np.where(m > seuil * max(1e-6, float(m.max())))[0]
    return x[idx[0]:idx[-1] + 1] if len(idx) else x


def _f0(x, sr):
    """La hauteur moyenne de la voix (Hz), par autocorrélation sur les morceaux voisés."""
    import numpy as np
    fr = int(0.04 * sr)
    if len(x) < fr * 2:
        return 210.0
    rms_g = float(np.sqrt(np.mean(x ** 2))) or 1e-6
    lo, hi = int(sr / 420), int(sr / 70)
    vals = []
    for i in range(0, len(x) - fr, fr // 2):
        f = x[i:i + fr]
        if np.sqrt(np.mean(f ** 2)) < 0.5 * rms_g:
            continue
        f = f - f.mean()
        ac = np.correlate(f, f, "full")[fr - 1:]
        if ac[0] <= 0 or hi >= len(ac):
            continue
        seg = ac[lo:hi]
        k = int(np.argmax(seg))
        if seg[k] / ac[0] > 0.3:
            vals.append(sr / (lo + k))
    return float(np.median(vals)) if vals else 210.0


def etirer(x, facteur, n=1024):
    """Allonge (ou raccourcit) un son sans changer sa hauteur (WSOLA)."""
    import numpy as np
    lg = int(len(x) * facteur)
    if abs(facteur - 1) < 0.02:
        return x
    if len(x) < n * 2:
        return _reechantillonner(x, lg)
    hs = n // 4
    ha = hs / facteur
    tol = 160
    fen = np.hanning(n).astype(np.float32)
    y = np.zeros(lg + n, np.float32)
    poids = np.zeros(lg + n, np.float32)
    xp = np.concatenate([np.zeros(tol, np.float32), x, np.zeros(n + tol + int(ha) + 2, np.float32)])
    prec, k = tol, 0
    while k * hs + n <= len(y):
        nominal = int(k * ha) + tol
        if k == 0:
            pos = nominal
        else:
            modele = xp[prec + hs:prec + hs + n]
            zone = xp[max(0, nominal - tol):nominal + tol + n]
            if len(modele) < n or len(zone) < n:
                break
            c = np.correlate(zone, modele, "valid")
            pos = max(0, nominal - tol) + int(np.argmax(c))
        cadre = xp[pos:pos + n]
        if len(cadre) < n:
            break
        y[k * hs:k * hs + n] += cadre * fen
        poids[k * hs:k * hs + n] += fen
        prec = pos
        k += 1
    poids[poids < 1e-4] = 1.0
    return (y / poids)[:lg]


def morceaux(phrases, lignes, tempo=96):
    """Ce qu'elle chante, et quand : [(texte, début en s, durée en s, note midi)]."""
    chrono, _fin = chronologie(phrases, tempo)
    debuts = {(k, i): (d, f) for d, f, k, i in chrono}
    out = []
    for k, notes in enumerate(phrases):
        mots = (lignes[k] if k < len(lignes) else "").split()
        if not mots:
            continue
        nn, nm = len(notes), len(mots)
        if nm <= nn:                                   # un mot sur une ou plusieurs notes
            for j, mot in enumerate(mots):
                idx = [i for i in range(nn) if min(nm - 1, int(i * nm / nn)) == j]
                if not idx:
                    continue
                d0 = debuts[(k, idx[0])][0]
                d1 = debuts[(k, idx[-1])][1]
                out.append((mot, d0, d1 - d0, notes[idx[0]][0]))
        else:                                          # plusieurs mots sur une note
            for i in range(nn):
                grp = [mots[j] for j in range(nm) if min(nn - 1, int(j * nn / nm)) == i]
                if grp:
                    d0, d1 = debuts[(k, i)]
                    out.append((" ".join(grp), d0, d1 - d0, notes[i][0]))
    return out


def chanter(comp, phrases, lignes, melodie, sortie, dossier, tempo=96, progres=None):
    """Fabrique le .wav de Viki qui chante tes paroles sur la mélodie (sa vraie voix, recalée sur les notes).
    Renvoie le chemin, ou None si elle n'a pas de voix."""
    import numpy as np
    sr = 22050
    mel, sr_m = _lire_wav(melodie)
    if sr_m != sr:
        mel = _reechantillonner(mel, int(len(mel) * sr / sr_m))
    voix = np.zeros(len(mel) + sr * 2, np.float32)
    parts = morceaux(phrases, lignes, tempo)
    if not parts:
        return None
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    f0_voix, reussi = None, 0
    for n, (texte, debut, duree, note) in enumerate(parts):
        if progres:
            progres(n, len(parts))
        cle = "".join(c for c in texte.lower() if c.isalnum())[:40] or "la"
        f = dossier / f"mot-{cle}.wav"
        if not f.exists():
            ok, _ = comp._synth_file(texte, str(f))
            if not ok or not f.exists():
                continue
        try:
            x, sr_x = _lire_wav(f)
        except Exception:
            continue
        if sr_x != sr:
            x = _reechantillonner(x, int(len(x) * sr / sr_x))
        x = _rogner(x)
        if len(x) < 200:
            continue
        if f0_voix is None:
            f0_voix = _f0(x, sr)
        f0 = _f0(x, sr) if len(x) > sr * 0.15 else f0_voix
        cible = 440.0 * 2 ** ((note - 69) / 12)
        while cible > f0_voix * 1.9:                   # la mélodie, mise à la hauteur de sa voix
            cible /= 2
        while cible < f0_voix * 0.62:
            cible *= 2
        ratio = max(0.5, min(2.0, cible / max(60.0, f0)))
        x = _reechantillonner(x, int(len(x) / ratio))  # plus aigu ou plus grave…
        voulu = max(0.12, duree * 0.96)
        x = etirer(x, max(0.45, min(3.5, voulu * sr / max(1, len(x)))))   # …mais à la bonne durée
        env = np.ones(len(x), np.float32)
        r = min(len(x) // 4, int(0.02 * sr))
        if r > 1:
            env[:r] = np.linspace(0, 1, r)
            env[-r:] = np.linspace(1, 0, r)
        x = x * env
        x = x / max(1e-4, float(np.sqrt(np.mean(x ** 2)))) * 0.16
        i0 = int(debut * sr)
        place = max(0, len(voix) - i0)
        voix[i0:i0 + min(len(x), place)] += x[:place]
        reussi += 1
    if not reussi:
        return None
    nz = np.nonzero(voix)[0]
    lg = max(len(mel), int(nz[-1]) + 1 if len(nz) else len(mel))
    mix = np.zeros(lg, np.float32)
    mix[:len(mel)] += mel * 0.5
    mix += voix[:lg]
    mix *= 0.9 / max(1e-4, float(np.max(np.abs(mix))))
    with wave.open(str(sortie), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((mix * 32000).astype("<i2").tobytes())
    return str(sortie)


class Scene(QWidget):
    """Les paroles qui défilent et la petite balle qui saute de mot en mot."""

    def __init__(self, fen):
        super().__init__()
        self.fen = fen
        self.setMinimumSize(560, 260)
        self.horloge = QTimer(self, interval=30, timeout=self.update)
        self.horloge.start()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        g = QLinearGradient(0, 0, w, h)
        g.setColorAt(0, QColor("#2a1b4a"))
        g.setColorAt(1, QColor("#5b2a6e"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(0, 0, w, h), 18, 18)
        fen = self.fen
        t = time.monotonic() - fen.debut if fen.joue else -1
        rnd = random.Random(4)
        for _ in range(26):                                     # des petites notes qui flottent
            x = rnd.random() * w
            y = (rnd.random() * h - (t if t > 0 else 0) * 12) % h
            p.setPen(QColor(255, 255, 255, 40))
            f = QFont()
            f.setPixelSize(14)
            p.setFont(f)
            p.drawText(QPointF(x, y), rnd.choice("♪♫♩"))
        actuel = None
        for d, fin, k, i in fen.chrono:
            if d <= t < fin:
                actuel = (k, i, (t - d) / max(0.01, fin - d))
        f = QFont()
        for k in range(4):
            mots = fen.mots(k)
            y = 46 + k * (h - 70) / 4
            f.setPixelSize(22 if actuel and actuel[0] == k else 17)
            f.setBold(bool(actuel and actuel[0] == k))
            p.setFont(f)
            fm = p.fontMetrics()
            largeurs = [fm.horizontalAdvance(m + " ") for m in mots] or [0]
            x = (w - sum(largeurs)) / 2
            notes = len(fen.phrases[k]) if fen.phrases else 1
            for j, m in enumerate(mots):
                chante = actuel and actuel[0] == k and fen.mot_de_note(k, actuel[1], len(mots), notes) >= j
                p.setPen(QColor("#ffd166") if chante else QColor(255, 255, 255, 220 if not actuel or actuel[0] == k
                                                                    else 110))
                p.drawText(QPointF(x, y), m)
                if actuel and actuel[0] == k and fen.mot_de_note(k, actuel[1], len(mots), notes) == j:
                    saut = math.sin(actuel[2] * math.pi) * 14             # la balle saute sur le mot
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor("#ff6fae"))
                    p.drawEllipse(QPointF(x + largeurs[j] / 2 - 4, y - 28 - saut), 7, 7)
                x += largeurs[j]
        if not fen.joue:
            f.setPixelSize(13)
            f.setBold(False)
            p.setFont(f)
            p.setPen(QColor(255, 255, 255, 170))
            p.drawText(QRectF(0, h - 26, w, 20), Qt.AlignmentFlag.AlignCenter,
                       tr("Écris tes paroles en bas, puis clique sur « Chanter ! »"))


class KaraokeFenetre(QWidget):
    def __init__(self, comp):
        super().__init__(None, Qt.WindowType.Window)
        self.comp = comp
        self.setWindowTitle(tr("🎤 Karaoké") + " — " + comp.char.get("name", "Viki"))
        self.setStyleSheet("QWidget { background: #faf5ff; color: #2e1624; } QLineEdit, QComboBox { background: white; "
                           "border: 1px solid #e2d3f0; border-radius: 8px; padding: 6px; } QPushButton { background: "
                           "white; border: 1px solid #e2d3f0; border-radius: 10px; padding: 8px 12px; } "
                           "QPushButton:hover { background: #f3e8ff; }")
        self.resize(660, 600)
        self.joue, self.debut, self.player = False, 0.0, None
        self.graine = random.randrange(10 ** 9)
        v = QVBoxLayout(self)
        self.scene = Scene(self)
        v.addWidget(self.scene, 1)
        h = QHBoxLayout()
        self.c_ambiance = QComboBox()
        try:
            niveau = comp.level()
        except Exception:
            niveau = 10
        for a in GAMMES:
            self.c_ambiance.addItem(tr(a) + ("  🔒" if a == "Rêveuse" and niveau < 4 else ""), a)
        if niveau < 4:                                        # 💗 débloquée au niveau 4 de votre amitié
            it = self.c_ambiance.model().item(2)
            if it is not None:
                it.setEnabled(False)
                it.setToolTip(tr("Se débloque au niveau 4 de votre amitié"))
        self.c_ambiance.currentIndexChanged.connect(lambda _i: self.nouvelle_melodie(garder=True))
        h.addWidget(QLabel(tr("Ambiance :")))
        h.addWidget(self.c_ambiance)
        b = QPushButton("🎲 " + tr("Une autre mélodie"))
        b.clicked.connect(lambda: self.nouvelle_melodie())
        h.addWidget(b)
        b = QPushButton("🎵 " + tr("Écouter"))
        b.clicked.connect(lambda: self.jouer(fredonne=True))
        h.addWidget(b)
        v.addLayout(h)
        self.lignes = []
        exemples = ["Un petit matin sur mon bureau", "Viki me dit bonjour en chantant", "On joue, on rit, il fait beau",
                    "Et la journée passe en dansant"]
        for k in range(4):
            e = QLineEdit()
            e.setPlaceholderText(tr("Ligne") + f" {k + 1} — " + tr(exemples[k]))
            e.textChanged.connect(lambda _t: self.scene.update())
            v.addWidget(e)
            self.lignes.append(e)
        h = QHBoxLayout()
        self.b_chanter = QPushButton("🎤 " + tr("Chanter !"))
        self.b_chanter.clicked.connect(lambda: self.jouer())
        h.addWidget(self.b_chanter, 1)
        from PyQt6.QtWidgets import QCheckBox
        self.cb_voix = QCheckBox(tr("Elle chante avec sa voix"))
        self.cb_voix.setChecked(bool(comp.cfg.get("karaoke_voix", True)))
        self.cb_voix.toggled.connect(lambda on: comp.cfg.__setitem__("karaoke_voix", bool(on)))
        h.addWidget(self.cb_voix)
        b = QPushButton("⏹ " + tr("Stop"))
        b.clicked.connect(self.stop)
        h.addWidget(b)
        b = QPushButton("💾 " + tr("Garder la chanson"))
        b.clicked.connect(self.garder)
        h.addWidget(b)
        self.c_chansons = QComboBox()
        self.c_chansons.setMinimumWidth(150)
        self._remplir_chansons()
        self.c_chansons.activated.connect(self._charger)
        h.addWidget(self.c_chansons)
        v.addLayout(h)
        self.nouvelle_melodie()

    # ---- la mélodie
    def nouvelle_melodie(self, garder=False):
        self.stop()
        if not garder:
            self.graine = random.randrange(10 ** 9)
        self.ambiance = self.c_ambiance.currentData() or "Joyeuse"
        self.phrases = inventer(self.graine, self.ambiance)
        self.chrono, self.duree = chronologie(self.phrases)
        self.scene.update()

    def mots(self, k):
        t = self.lignes[k].text().strip() if k < len(self.lignes) else ""
        return t.split() if t else ["la", "la", "la", "la"] if not any(e.text().strip() for e in self.lignes) else ["…"]

    @staticmethod
    def mot_de_note(k, i, n_mots, n_notes):
        """Quel mot chante-t-on sur la i-ème note de la phrase ? (les mots se répartissent sur les notes)"""
        return min(n_mots - 1, int(i * n_mots / max(1, n_notes)))

    def _wav(self):
        d = Path.home() / ".cache" / "viki" / "karaoke"
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"m{self.graine}-{self.ambiance}.wav"
        if not f.exists():
            synthetiser(self.phrases, f)
        return f

    def _voix_possible(self):
        c = self.comp
        return bool(getattr(c, "piper", None) and (getattr(c, "voice_model", None) or getattr(c, "espeak", None)))

    def jouer(self, fredonne=False, chante=None):
        """fredonne : la mélodie seule ; sinon, si elle a une voix, elle chante tes paroles."""
        paroles = [e.text().strip() for e in self.lignes]
        if chante is None:
            chante = not fredonne and self.cb_voix.isChecked() and any(paroles) and self._voix_possible()
        if chante:
            return self._preparer_chant(paroles)
        self._lancer(self._wav(), fredonne)

    def _cache(self):
        d = Path.home() / ".cache" / "viki" / "karaoke"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _preparer_chant(self, paroles):
        import hashlib
        voix = str(getattr(self.comp, "voice_model", "") or "") + str(self.comp.cfg.get("piper_speaker", ""))
        cle = hashlib.md5(f"{self.graine}|{self.ambiance}|{paroles}|{voix}".encode()).hexdigest()[:16]
        sortie = self._cache() / f"chant-{cle}.wav"
        if sortie.exists():
            return self._lancer(sortie, False)
        self.stop()
        self.b_chanter.setEnabled(False)
        self.b_chanter.setText("⏳ " + tr("Je chauffe ma voix…"))
        self.comp.say(random.choice(["Je chauffe ma voix… la la la !", "Une seconde, je m'échauffe !",
                                     "Je prépare ma plus belle voix…"]))
        melodie = self._wav()
        dossier = self._cache() / ("mots-" + hashlib.md5(voix.encode()).hexdigest()[:8])
        phrases = self.phrases

        def travail():
            return chanter(self.comp, phrases, paroles, melodie, sortie, dossier)

        def ensuite(r):
            self.b_chanter.setEnabled(True)
            self.b_chanter.setText("🎤 " + tr("Chanter !"))
            if isinstance(r, Exception) or not r:
                self.comp.say("Ma voix ne veut pas chanter aujourd'hui… Je te joue la mélodie !")
                return self._lancer(melodie, False)
            self._lancer(r, False)
        self.comp._bg(travail, ensuite)

    def _lancer(self, f, fredonne):
        self.stop()
        try:

            cmd = self.comp._play_cmd(str(f)) if hasattr(self.comp, "_play_cmd") else None
            if cmd:
                import subprocess
                self.player = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                import sons
                sons.jouer_fichier(self.comp, str(f)) if hasattr(sons, "jouer_fichier") else None
        except Exception:
            self.player = None
        self.joue, self.debut = True, time.monotonic()
        try:
            self.comp.react = ("danse", time.monotonic())
        except Exception:
            pass
        if fredonne:
            self.comp.say(random.choice(["Écoute ma mélodie… la la la ♪", "Je l'ai inventée rien que pour toi ! ♫",
                                         "Hm hm hmmm ♪ Tu trouves des paroles ?"]))
        QTimer.singleShot(int(self.duree * 1000) + 600, self._fin)

    def _fin(self):
        if self.joue and time.monotonic() - self.debut >= self.duree:
            self.joue = False
            if any(e.text().strip() for e in self.lignes):
                self.comp.say(random.choice(["Bravo ! Quelle voix ! 👏", "On fait un super duo, non ?",
                                             "J'adore tes paroles ! On la garde ?"]))

    def stop(self):
        self.joue = False
        if self.player and self.player.poll() is None:
            try:
                self.player.terminate()
            except Exception:
                pass
        self.player = None

    def closeEvent(self, e):
        self.stop()
        super().closeEvent(e)

    # ---- les chansons gardées
    def _chansons(self):
        return self.comp.cfg.setdefault("chansons", [])

    def _remplir_chansons(self):
        self.c_chansons.clear()
        self.c_chansons.addItem("📂 " + tr("Mes chansons"), None)
        for k, c in enumerate(self._chansons()):
            self.c_chansons.addItem("♪ " + (c.get("titre") or c["paroles"][0] or tr("Sans titre"))[:28], k)

    def _charger(self, i):
        k = self.c_chansons.itemData(i)
        if k is None:
            return
        c = self._chansons()[k]
        self.graine = c["graine"]
        idx = self.c_ambiance.findData(c.get("ambiance", "Joyeuse"))
        self.c_ambiance.blockSignals(True)
        self.c_ambiance.setCurrentIndex(max(0, idx))
        self.c_ambiance.blockSignals(False)
        for e, t in zip(self.lignes, c["paroles"]):
            e.setText(t)
        self.nouvelle_melodie(garder=True)

    def garder(self):
        paroles = [e.text().strip() for e in self.lignes]
        if not any(paroles):
            return self.comp.say("Écris d'abord quelques paroles, et je garde notre chanson !")
        self._chansons().append({"graine": self.graine, "ambiance": self.ambiance, "paroles": paroles,
                                 "titre": next((p for p in paroles if p), "")[:40], "t": time.time()})
        del self._chansons()[:-50]
        try:
            self.comp.sauver_cfg()
        except Exception:
            pass
        self._remplir_chansons()
        self.comp.say("Notre chanson est gardée ! 🎶")
        if hasattr(self.comp, "stat"):
            self.comp.stat("chansons")
        try:
            import souvenirs
            souvenirs.ajouter(self.comp, "Notre chanson : « " + next((p for p in paroles if p), "")[:40] + " »",
                              self.scene, "🎤")
        except Exception:
            pass
