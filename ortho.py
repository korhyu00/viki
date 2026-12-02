"""✏️ La fenêtre orthographe, à côté de Viki :
  - « Corriger un texte » : tu écris ou colles ton texte, elle le corrige, montre en couleur ce qui a changé et
    t'explique chaque faute avec une règle simple ; un clic pour copier le texte corrigé ;
  - « Chercher un mot » : même mal écrit (« apeller »), elle te donne la bonne orthographe, le sens, un exemple,
    des synonymes et une astuce pour ne plus se tromper ; 🔊 pour l'entendre.
Elle se sert de l'IA choisie (sur ton PC avec Ollama, ou celle que tu as branchée)."""
import difflib
import html
import re

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QTabWidget,
                             QTextBrowser, QVBoxLayout, QWidget)

try:
    from i18n import tr
except Exception:                                   # pragma: no cover
    def tr(t):
        return t

CSS = """
QPushButton#go { background: #e94e8a; color: white; border: none; border-radius: 10px; padding: 6px 14px;
                 font-weight: 700; }
QPushButton#go:hover { background: #d63c78; }
QPushButton#go:disabled { background: #b98aa0; }
"""

CORRIGE_PROMPT = ("Corrige toutes les fautes du texte ci-dessous : orthographe, accords, conjugaison, ponctuation, "
                  "majuscules. Ne change ni le sens, ni le style, ni la langue du texte. Réponds EXACTEMENT dans ce "
                  "format, sans rien d'autre :\nTEXTE:\n<le texte corrigé>\nFAUTES:\n- <mot faux> → <mot juste> : "
                  "<explication très courte et simple, une règle facile à retenir>\n(au plus 10 lignes ; écris "
                  "« aucune » s'il n'y a pas de faute). Les explications sont en {langue}.\n\nTexte :\n{texte}")
MOT_PROMPT = ("La personne cherche ce mot ou cette expression : « {mot} ». Elle a du mal avec l'orthographe : il est "
              "peut-être mal écrit, retrouve le mot qu'elle veut dire. Réponds EXACTEMENT ainsi, en {langue}, sans rien "
              "d'autre :\nMOT: <le mot bien écrit>\nNATURE: <nom masculin, verbe, adjectif…>\nDEFINITION: <une "
              "définition simple en une phrase>\nEXEMPLE: <une phrase d'exemple>\nSYNONYMES: <2 à 4 synonymes>\n"
              "ASTUCE: <une astuce pour bien l'écrire, ou rien>")
SYSTEM = "Tu es un correcteur précis et bienveillant. Tu suis le format demandé à la lettre."


def analyser_correction(rep):
    """-> (texte corrigé, [lignes d'explication])."""
    rep = re.sub(r"<think>.*?</think>", "", rep or "", flags=re.S).strip()
    m = re.search(r"TEXTE\s*:\s*\n?(.*?)(?:\n\s*FAUTES\s*:|\Z)(.*)", rep, re.S | re.I)
    if not m:
        return rep.strip(), []
    texte = m.group(1).strip().strip("«»\"").strip()
    fautes = []
    for l in m.group(2).splitlines():
        l = l.strip().lstrip("-•* ").strip()
        if l and not re.match(r"^(aucune|none|ninguna|нет|无|なし|कोई नहीं)\.?$", l, re.I):
            fautes.append(l)
    return texte, fautes[:10]


def analyser_mot(rep):
    rep = re.sub(r"<think>.*?</think>", "", rep or "", flags=re.S).strip()
    out = {}
    for k in ("MOT", "NATURE", "DEFINITION", "EXEMPLE", "SYNONYMES", "ASTUCE"):
        m = re.search(rf"^\s*{k}\s*:\s*(.+)$", rep, re.M | re.I)
        if m and m.group(1).strip().lower() not in ("rien", "-", "aucune", "none", ""):
            out[k] = m.group(1).strip()
    if not out:
        out["DEFINITION"] = rep
    return out


def diff_html(avant, apres):
    """Le texte corrigé, avec en vert ce qui a changé (et l'ancien mot barré en rouge)."""
    a = re.findall(r"\s+|\w+|[^\w\s]", avant)
    b = re.findall(r"\s+|\w+|[^\w\s]", apres)
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            out.append(html.escape("".join(b[j1:j2])))
            continue
        vieux = "".join(a[i1:i2]).strip()
        neuf = "".join(b[j1:j2])
        if vieux:
            out.append(f"<span style='color:#c0392b;text-decoration:line-through;font-size:12px'>"
                       f"{html.escape(vieux)}</span> ")
        if neuf.strip():
            out.append(f"<span style='background:#d9f7df;color:#17733a;font-weight:700;border-radius:4px'>"
                       f"{html.escape(neuf)}</span>")
        elif neuf:
            out.append(neuf)
    return "".join(out).replace("\n", "<br>")


class OrthoFenetre(QWidget):
    def __init__(self, comp):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.comp = comp
        self.setObjectName("ortho")
        self.setStyleSheet(CSS)
        self.setWindowTitle(tr("✏️ Orthographe"))
        self.resize(460, 560)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs)
        # --- corriger
        w1 = QWidget()
        l1 = QVBoxLayout(w1)
        self.entree = QPlainTextEdit()
        self.entree.setPlaceholderText(tr("Écris ou colle ton texte ici…"))
        l1.addWidget(self.entree, 2)
        r = QHBoxLayout()
        b_coller = QPushButton(tr("📋 Coller"))
        b_coller.clicked.connect(lambda: self.entree.setPlainText(QApplication.clipboard().text()))
        self.b_corr = QPushButton(tr("✏️ Corriger"))
        self.b_corr.setObjectName("go")
        self.b_corr.clicked.connect(self.corriger)
        r.addWidget(b_coller)
        r.addStretch(1)
        r.addWidget(self.b_corr)
        l1.addLayout(r)
        self.resultat = QTextBrowser()
        self.resultat.setOpenExternalLinks(False)
        l1.addWidget(self.resultat, 3)
        r2 = QHBoxLayout()
        self.b_copier = QPushButton(tr("📋 Copier le texte corrigé"))
        self.b_copier.clicked.connect(self.copier)
        self.b_copier.setEnabled(False)
        self.b_lire = QPushButton("🔊")
        self.b_lire.setToolTip(tr("Lire à voix haute"))
        self.b_lire.clicked.connect(lambda: self.corrige and self.comp.read_aloud(self.corrige))
        r2.addWidget(self.b_copier, 1)
        r2.addWidget(self.b_lire)
        l1.addLayout(r2)
        self.info = QLabel(tr("Astuce : Ctrl+Entrée pour corriger."))
        self.info.setObjectName("info")
        self.info.setWordWrap(True)
        l1.addWidget(self.info)
        self.tabs.addTab(w1, tr("✏️ Corriger un texte"))
        # --- un mot
        w2 = QWidget()
        l2 = QVBoxLayout(w2)
        r3 = QHBoxLayout()
        self.mot = QLineEdit()
        self.mot.setPlaceholderText(tr("Un mot, même mal écrit (ex. « apeller »)"))
        self.mot.returnPressed.connect(self.chercher)
        b_ch = QPushButton(tr("🔎 Chercher"))
        b_ch.setObjectName("go")
        b_ch.clicked.connect(self.chercher)
        r3.addWidget(self.mot, 1)
        r3.addWidget(b_ch)
        l2.addLayout(r3)
        self.fiche = QTextBrowser()
        l2.addWidget(self.fiche, 1)
        r4 = QHBoxLayout()
        self.b_ecouter = QPushButton(tr("🔊 L'entendre"))
        self.b_ecouter.clicked.connect(lambda: self.mot_juste and self.comp.say(self.mot_juste))
        self.b_copier_mot = QPushButton(tr("📋 Copier le mot"))
        self.b_copier_mot.clicked.connect(lambda: self.mot_juste and self._copie(self.mot_juste))
        r4.addWidget(self.b_ecouter)
        r4.addWidget(self.b_copier_mot)
        l2.addLayout(r4)
        self.tabs.addTab(w2, tr("📖 Chercher un mot"))
        self.corrige = ""
        self.mot_juste = ""
        QShortcut(QKeySequence("Ctrl+Return"), self.entree, activated=self.corriger)
        QShortcut(QKeySequence("Escape"), self, activated=self.hide)

    # ------------------------------------------------------------ placement à côté d'elle
    def a_cote(self):
        c = self.comp
        g = c.geometry()
        scr = (c.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        cx = int(g.left() + getattr(c, "char_cx", g.width() / 2))
        demi = int(getattr(c, "cw", 300) / 2) + 12
        x = cx + demi if cx + demi + self.width() <= scr.right() else cx - demi - self.width()
        y = int(g.bottom() - self.height() - 20)
        self.move(max(scr.left(), min(x, scr.right() - self.width())), max(scr.top(), min(y, scr.bottom() - self.height())))

    def montrer(self, onglet=0, texte="", mot=""):
        self.tabs.setCurrentIndex(onglet)
        if texte:
            self.entree.setPlainText(texte)
        if mot:
            self.mot.setText(mot)
        self.a_cote()
        self.show()
        self.raise_()
        self.activateWindow()
        if texte and onglet == 0:
            QTimer.singleShot(50, self.corriger)
        elif mot and onglet == 1:
            QTimer.singleShot(50, self.chercher)
        elif onglet == 0:
            self.entree.setFocus()
        else:
            self.mot.setFocus()

    # ------------------------------------------------------------ IA
    def _ia_ok(self):
        c = self.comp
        if c.ollama_ok or c.ia_remote():
            return True
        self.resultat.setHtml(tr("Il me faut une IA pour corriger : Réglages → Discussion (Ollama sur ton PC, ou une IA en ligne)."))
        return False

    def _langue(self):
        try:
            return self.comp._langue_nom()
        except Exception:
            return "français"

    def corriger(self):
        txt = self.entree.toPlainText().strip()
        if not txt:
            return
        if not self._ia_ok():
            return
        self.b_corr.setEnabled(False)
        self.resultat.setHtml("<i>" + html.escape(tr("Je relis ton texte…")) + "</i>")
        self.avant = txt
        self.comp.ask_ai(CORRIGE_PROMPT.format(texte=txt[:6000], langue=self._langue()), self._corrige_fini,
                         system=SYSTEM, timeout=300, model=self.comp.tools_model())

    def _corrige_fini(self, rep):
        self.b_corr.setEnabled(True)
        if not rep:
            self.resultat.setHtml(html.escape(tr("Oups, l'IA n'a pas répondu. Réessaie.")))
            return
        texte, fautes = analyser_correction(rep)
        self.corrige = texte
        self.b_copier.setEnabled(bool(texte))
        if texte.strip() == self.avant.strip():
            corps = "<p style='color:#17733a;font-weight:700'>" + html.escape(tr("Aucune faute, bravo ! ✨")) + "</p>"
        else:
            corps = "<p style='font-size:15px;line-height:150%'>" + diff_html(self.avant, texte) + "</p>"
        if fautes:
            corps += "<p style='color:#c0306a;font-weight:700;margin-top:10px'>" + html.escape(tr("Pourquoi :")) + "</p><ul>"
            corps += "".join(f"<li style='margin-bottom:4px'>{html.escape(f)}</li>" for f in fautes) + "</ul>"
        self.resultat.setHtml(corps)
        n = len(fautes)
        try:
            self.comp.say(tr("Aucune faute, bravo !") if texte.strip() == self.avant.strip() else
                          tr("C'est corrigé ! Les changements sont en vert."))
        except Exception:
            pass
        _ = n

    def copier(self):
        if self.corrige:
            self._copie(self.corrige)
            self.info.setText(tr("Copié ✓ (Ctrl+V pour le coller)"))

    def _copie(self, t):
        QApplication.clipboard().setText(t)

    def chercher(self):
        m = self.mot.text().strip()
        if not m:
            return
        if not (self.comp.ollama_ok or self.comp.ia_remote()):
            self.fiche.setHtml(html.escape(tr("Il me faut une IA pour chercher un mot : Réglages → Discussion.")))
            return
        self.fiche.setHtml("<i>" + html.escape(tr("Je cherche…")) + "</i>")
        self.comp.ask_ai(MOT_PROMPT.format(mot=m[:80], langue=self._langue()), self._mot_fini, system=SYSTEM,
                         timeout=180, model=self.comp.tools_model())

    def _mot_fini(self, rep):
        if not rep:
            self.fiche.setHtml(html.escape(tr("Oups, l'IA n'a pas répondu. Réessaie.")))
            return
        d = analyser_mot(rep)
        self.mot_juste = d.get("MOT", self.mot.text().strip())
        tape = self.mot.text().strip()
        h = f"<p style='font-size:26px;font-weight:800;color:#c0306a;margin:0'>{html.escape(self.mot_juste)}</p>"
        if tape and self.mot_juste and tape.lower() != self.mot_juste.lower():
            h += ("<p style='color:#a88a9a;margin-top:2px'>" + html.escape(tr("Tu avais écrit :")) +
                  f" <s>{html.escape(tape)}</s></p>")
        if d.get("NATURE"):
            h += f"<p style='color:#a88a9a;font-style:italic'>{html.escape(d['NATURE'])}</p>"
        for cle, titre in (("DEFINITION", "📖 Sens"), ("EXEMPLE", "💬 Exemple"), ("SYNONYMES", "🔁 Synonymes"),
                           ("ASTUCE", "💡 Astuce")):
            if d.get(cle):
                h += (f"<p style='margin-top:10px'><b style='color:#e94e8a'>{html.escape(tr(titre))}</b><br>"
                      f"{html.escape(d[cle])}</p>")
        self.fiche.setHtml(h)


# ------------------------------------------------------------------ les demandes
def commande(t, brut):
    """t : texte sans accents en minuscules ; brut : le texte tel quel.
    -> ("corriger", texte) / ("mot", mot) / ("ouvrir", "") / None."""
    if re.search(r"^(ouvre |montre )?(la fenetre |le )?(correcteur|orthographe|dictionnaire)$|fenetre (d'?)?orthographe", t):
        return ("ouvrir", "")
    m = re.match(r"^(correct|check|proofread|fix|corrige|corrige[- ]moi|verifie|relis|corrige|revisa)( l'?orthographe( de)?| mon texte| ce texte| ma phrase| "
                 r"cette phrase| les fautes( de)?| mes fautes| my spelling( of)?| my text| this text| the spelling( of)?| "
                 r"mi texto| la ortografia( de)?)?\s*[:,]?\s*(?P<reste>.*)$", t, re.S)
    if m and re.match(r"^(ca|ce texte|le presse-papiers?|ce que j'?ai copie)$", m.group("reste") or ""):
        return ("corriger", "")
    libre = m and m.group(1) in ("correct", "proofread", "corrige", "corrige-moi", "corrige moi", "relis", "revisa")
    if m and (m.group(2) or (libre and (not m.group("reste") or len(m.group("reste").split()) > 2))):
        reste = brut[len(brut) - len(m.group("reste")):] if m.group("reste") else ""
        if re.match(r"^(ca|ce texte|le presse-papiers?|ce que j'?ai copie)$", m.group("reste") or ""):
            reste = ""
        return ("corriger", reste.strip())
    m = re.search(r"(comment (ca|on|tu|je|est-ce qu'?on) (s'?ecrit|ecri[st]|ecrire)|ca s'?ecrit comment|"
                  r"(l'?)?orthographe (de|du mot)|definition (de|du mot|d')|que veut dire|qu'?est[- ]ce que (ca )?veut dire|"
                  r"c'?est quoi le mot|cherche le mot|le sens (de|du mot)|synonymes? (de|du mot|d')|"
                  r"how (do you|do i|to) spell|spelling of|what does|meaning of|define|definition of|synonyms? (of|for)|"
                  r"como se escribe|que significa|definicion de)\s*[:,]?\s*(.*)$", t)
    if m:
        mot = brut[len(brut) - len(m.group(m.lastindex)):] if m.group(m.lastindex) else ""
        mot = re.sub(r"^(le mot |l'expression |le |la |les |l'|the word )", "", mot.strip(), flags=re.I).strip(" «»\"'?!.")
        mot = re.sub(r"\s+(mean|means|veut dire)$", "", mot, flags=re.I)
        return ("mot", mot)
    return None
