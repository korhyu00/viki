"""🌙 Le mode bonne nuit : à l'heure que tu choisis, Viki baisse sa lumière, met une petite musique douce
(si la musique est allumée) et te souhaite bonne nuit. Le matin, elle retrouve sa lumière.
Une fois par soir seulement, et jamais pendant un jeu en plein écran ou une séance de concentration."""
import datetime
import random

from PyQt6.QtCore import QTime, QTimer
from PyQt6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QTimeEdit, QVBoxLayout

try:
    from i18n import tr
except Exception:                                    # pragma: no cover
    def tr(t):
        return t

PHRASES = ["Il est l'heure de se reposer{p}. Bonne nuit, fais de beaux rêves. 🌙",
           "La journée est finie{p} ! Je baisse la lumière… Dors bien. 💤",
           "Bonne nuit{p} ! Pose l'écran, tu l'as bien mérité. ✨",
           "C'est l'heure du dodo{p}. Demain on fera de belles choses ensemble. 🌙"]


def reglages(cfg):
    r = cfg.setdefault("bonne_nuit", {})
    r.setdefault("actif", True)
    r.setdefault("heure", "23:00")
    return r


def installer(comp):
    t = QTimer(comp)
    t.timeout.connect(lambda: verifier(comp))
    t.start(60_000)
    comp._bonne_nuit_timer = t
    QTimer.singleShot(20_000, lambda: verifier(comp))


def verifier(comp):
    r = reglages(comp.cfg)
    now = datetime.datetime.now()
    if comp.__dict__.get("_bn_nuit") and 6 <= now.hour < 12:      # ☀️ le matin : la lumière revient
        reveil(comp)
    if not r.get("actif"):
        return
    try:
        hh, mm = (int(x) for x in str(r.get("heure", "23:00")).split(":"))
    except Exception:
        hh, mm = 23, 0
    cible = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    jour = (now - datetime.timedelta(hours=6)).date().isoformat()     # « ce soir » dure jusqu'à 6 h
    if r.get("fait") == jour:
        return
    ecart = (now - cible).total_seconds()
    if ecart < 0 and hh < 6:                                  # heure après minuit : on compare au bon jour
        ecart = (now - (cible - datetime.timedelta(days=1))).total_seconds() if now.hour >= 12 else ecart
    if not 0 <= ecart < 90 * 60:
        return
    occupe = getattr(comp, "fs_hidden", False) or (hasattr(comp, "in_focus") and comp.in_focus()) \
        or getattr(comp, "sleeping", False)
    if occupe:
        return
    r["fait"] = jour
    try:
        comp.save_cfg()
    except Exception:
        pass
    coucher(comp)


def coucher(comp):
    """Viki baisse sa lumière, met une musique douce et dit bonne nuit."""
    comp._bn_nuit = True
    try:
        if not comp.cfg.get("ghost"):
            comp.setWindowOpacity(0.72)
    except Exception:
        pass
    p = comp.cfg.get("prenom", "").strip()
    comp.say(tr(random.choice(PHRASES)).format(p=f" {p}" if p else "") +
             " " + tr("(Dis « raconte une histoire » si tu veux une histoire du soir.)"))
    try:
        comp._spawn_emoji("🌙", 3)
    except Exception:
        pass
    try:
        if comp.cfg.get("musique_detente", True) and not (hasattr(comp, "is_muted") and comp.is_muted()):
            import detente
            m = detente.MusiqueJardin(comp, "nuit")
            comp._bn_musique = m
            m.jouer()
            QTimer.singleShot(6 * 60_000, m.arreter)             # six minutes de douceur, puis le silence
    except Exception:
        pass


def reveil(comp):
    comp._bn_nuit = False
    try:
        comp.setWindowOpacity(0.55 if comp.cfg.get("ghost") else 1.0)
    except Exception:
        pass
    m = comp.__dict__.get("_bn_musique")
    if m is not None:
        m.arreter()


def dialogue(comp):
    """🌙 Choisir l'heure du mode bonne nuit."""
    r = reglages(comp.cfg)
    d = QDialog()
    d.setWindowTitle("🌙 " + tr("Mode bonne nuit"))
    v = QVBoxLayout(d)
    lab = QLabel(tr("À cette heure-là, je baisse ma lumière, je mets une musique douce et je te souhaite bonne nuit. "
                    "Le matin, je me rallume."))
    lab.setWordWrap(True)
    v.addWidget(lab)
    cb = QCheckBox(tr("Activer le mode bonne nuit"))
    cb.setChecked(bool(r.get("actif")))
    v.addWidget(cb)
    te = QTimeEdit()
    try:
        hh, mm = (int(x) for x in str(r.get("heure", "23:00")).split(":"))
    except Exception:
        hh, mm = 23, 0
    te.setTime(QTime(hh, mm))
    te.setDisplayFormat("HH:mm")
    v.addWidget(te)
    bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    v.addWidget(bb)
    if d.exec() == QDialog.DialogCode.Accepted:
        r["actif"] = cb.isChecked()
        r["heure"] = te.time().toString("HH:mm")
        r.pop("fait", None)
        try:
            comp.save_cfg()
        except Exception:
            pass
        comp.say(tr("D'accord ! Bonne nuit à") + f" {r['heure']}." if r["actif"] else tr("Mode bonne nuit coupé."))
