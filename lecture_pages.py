"""📖 Lire page par page, comme un vrai livre ou un vrai manga.
- VueLivre : le texte du chapitre mis en pages (deux pages côte à côte si la fenêtre est assez large),
  sur du papier crème ; on tourne avec les flèches, la molette ou un clic sur le bord.
  La phrase lue à voix haute reste surlignée, et la page tourne toute seule.
- VueManga : les images d'un manga (CBZ, CBR, dossier, PDF…), une page ou une double page,
  sens japonais (droite → gauche) ou occidental, zoom avec Ctrl + molette."""
from PyQt6.QtCore import QPointF, QRectF, QSizeF, Qt, pyqtSignal
from PyQt6.QtGui import (QAbstractTextDocumentLayout, QColor, QFont, QPainter, QPen, QPixmap, QTextCharFormat,
                         QTextCursor, QTextDocument, QTextOption)
from PyQt6.QtWidgets import QWidget

try:
    from i18n import tr
except Exception:                                    # pragma: no cover
    def tr(t):
        return t

PAPIER = QColor("#fffaf0")
COUV = QColor("#e9c98f")
ENCRE = QColor("#3a2a1a")


class VueLivre(QWidget):
    tourne = pyqtSignal(int)          # position (caractère) du haut de la page affichée, quand on tourne à la main
    fin = pyqtSignal(int)             # +1 : on a dépassé la dernière page ; -1 : avant la première
    choisi = pyqtSignal(int)          # double-clic sur un mot : sa position

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(420, 320)
        self.doc = QTextDocument(self)
        self.texte = ""
        self.taille = 14.0
        self.sel = None               # (début, fin) de la phrase lue
        self.page = 0                 # première page affichée (paire en double page)
        self.titre = ""
        self._ph = 1.0
        self._pw = 1.0
        self._maj()

    # ---------- contenu
    def set_texte(self, texte, titre=""):
        self.texte, self.titre = texte, titre
        self.doc.setPlainText(texte)
        self.page = 0
        self._maj()

    def set_taille(self, t):
        self.taille = t
        self._maj()

    def double(self):
        return self.width() >= 820

    def _geometrie(self):
        m = 22
        n = 2 if self.double() else 1
        pw = (self.width() - 2 * m - (n - 1) * 8) / n
        ph = self.height() - 2 * m - 24
        return m, n, max(200.0, pw), max(200.0, ph)

    def _maj(self):
        f = QFont("serif")
        f.setPointSizeF(self.taille)
        self.doc.setDefaultFont(f)
        o = QTextOption()
        o.setWrapMode(QTextOption.WrapMode.WordWrap)
        o.setAlignment(Qt.AlignmentFlag.AlignJustify)
        self.doc.setDefaultTextOption(o)
        self.doc.setDocumentMargin(28)
        _m, _n, pw, ph = self._geometrie()
        self._pw, self._ph = pw, ph - 30                  # le bas de la page garde la place du numéro
        self.doc.setPageSize(QSizeF(pw, self._ph))
        # un peu d'air entre les paragraphes, et un retrait comme dans les livres
        c = QTextCursor(self.doc)
        c.select(QTextCursor.SelectionType.Document)
        bf = c.blockFormat()
        bf.setBottomMargin(self.taille * 0.6)
        bf.setTextIndent(self.taille * 1.4)
        bf.setLineHeight(118, 1)                       # 1 = ProportionalHeight
        c.setBlockFormat(bf)
        self.update()

    def pages(self):
        return max(1, self.doc.pageCount())

    def page_de(self, pos):
        b = self.doc.findBlock(max(0, min(pos, self.doc.characterCount() - 1)))
        if not b.isValid():
            return 0
        lay = b.layout()
        y = self.doc.documentLayout().blockBoundingRect(b).y()
        if lay is not None and lay.lineCount():
            ln = lay.lineForTextPosition(pos - b.position())
            if ln.isValid():
                y += ln.y() + ln.height() / 2
        return int(y // self._ph)

    def debut_page(self, page):
        h = self.doc.documentLayout().hitTest(QPointF(40, page * self._ph + 30), Qt.HitTestAccuracy.FuzzyHit)
        return max(0, h)

    def _cale(self, page):
        n = 2 if self.double() else 1
        return max(0, page - page % n)

    def montrer_pos(self, pos):
        p = self._cale(self.page_de(pos))
        if p != self.page:
            self.page = p
        self.update()

    def surligner(self, a, b):
        self.sel = (a, b)
        self.montrer_pos(a)

    def tourner(self, d):
        n = 2 if self.double() else 1
        np_ = self.page + d * n
        if np_ >= self.pages():
            return self.fin.emit(1)
        if np_ < 0:
            return self.fin.emit(-1)
        self.page = np_
        self.update()
        self.tourne.emit(self.debut_page(self.page))

    def aller_fin(self):
        self.page = self._cale(self.pages() - 1)
        self.update()

    # ---------- dessin
    def resizeEvent(self, e):
        super().resizeEvent(e)
        pos = self.debut_page(self.page) if self.texte else 0
        self._maj()
        if self.texte:
            self.page = self._cale(self.page_de(pos))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#f3e6cf"))
        m, n, pw, ph = self._geometrie()
        livre = QRectF(m - 8, m - 8, n * pw + (n - 1) * 8 + 16, ph + 16)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(COUV)
        p.drawRoundedRect(livre, 10, 10)
        fpied = QFont("serif")
        fpied.setPointSizeF(max(8.0, self.taille * 0.7))
        for k in range(n):
            pg = self.page + k
            x = m + k * (pw + 8)
            r = QRectF(x, m, pw, ph)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(PAPIER)
            p.drawRect(r)
            if n == 2:                                  # l'ombre de la reliure au milieu
                for j in range(14):
                    c = QColor(120, 80, 30, int(40 * (1 - j / 14)))
                    p.setPen(QPen(c, 1))
                    xx = x + pw - j if k == 0 else x + j
                    p.drawLine(QPointF(xx, m), QPointF(xx, m + ph))
            if pg >= self.pages():
                continue
            p.save()
            p.setClipRect(r)
            th = self._ph
            p.setClipRect(QRectF(x, m, pw, th))
            p.translate(x, m - pg * th)
            ctx = QAbstractTextDocumentLayout.PaintContext()
            ctx.clip = QRectF(0, pg * th, pw, th)
            ctx.palette.setColor(ctx.palette.ColorRole.Text, ENCRE)
            if self.sel:
                s = QAbstractTextDocumentLayout.Selection()
                cur = QTextCursor(self.doc)
                cur.setPosition(self.sel[0])
                cur.setPosition(min(self.sel[1], self.doc.characterCount() - 1), QTextCursor.MoveMode.KeepAnchor)
                f = QTextCharFormat()
                f.setBackground(QColor("#fde0ec"))
                f.setForeground(QColor("#8a1f4f"))
                s.cursor, s.format = cur, f
                ctx.selections = [s]
            self.doc.documentLayout().draw(p, ctx)
            p.restore()
            p.setPen(QColor("#9a7a55"))
            p.setFont(fpied)
            p.drawText(QRectF(x, m + ph - 26, pw, 20), Qt.AlignmentFlag.AlignCenter, str(pg + 1))
        p.setPen(QColor("#7a5a35"))
        f = QFont()
        f.setPointSizeF(9)
        p.setFont(f)
        der = min(self.pages(), self.page + n)
        info = f"{self.titre[:60]}  ·  " if self.titre else ""
        p.drawText(QRectF(0, self.height() - 22, self.width(), 18), Qt.AlignmentFlag.AlignCenter,
                   info + (f"{tr('page')} {self.page + 1}" + (f"-{der}" if der > self.page + 1 else "")
                           + f" / {self.pages()}") + "   ←  →")
        p.end()

    # ---------- souris et clavier
    def mousePressEvent(self, e):
        self.setFocus()
        x = e.position().x()
        if x < self.width() * 0.18:
            self.tourner(-1)
        elif x > self.width() * 0.82:
            self.tourner(1)

    def mouseDoubleClickEvent(self, e):
        m, n, pw, ph = self._geometrie()
        x, y = e.position().x(), e.position().y()
        k = 0 if n == 1 or x < m + pw + 4 else 1
        px = x - (m + k * (pw + 8))
        py = y - m + (self.page + k) * self._ph
        h = self.doc.documentLayout().hitTest(QPointF(px, py), Qt.HitTestAccuracy.FuzzyHit)
        if h >= 0:
            self.choisi.emit(h)

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        if d:
            self.tourner(-1 if d > 0 else 1)

    def keyPressEvent(self, e):
        k = e.key()
        if k in (Qt.Key.Key_Right, Qt.Key.Key_PageDown, Qt.Key.Key_Space, Qt.Key.Key_Down):
            self.tourner(1)
        elif k in (Qt.Key.Key_Left, Qt.Key.Key_PageUp, Qt.Key.Key_Backspace, Qt.Key.Key_Up):
            self.tourner(-1)
        else:
            super().keyPressEvent(e)


class VueManga(QWidget):
    change = pyqtSignal(int)          # nouvelle page

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(420, 320)
        self.pages = []
        self.i = 0
        self.rtl = True               # sens japonais : on tourne vers la gauche
        self.double_ = False
        self.zoom = 1.0
        self.dec = QPointF(0, 0)      # déplacement quand on a zoomé
        self._cache = {}
        self._glisse = None
        self.titre = ""

    def set_pages(self, pages, i=0, titre=""):
        self.pages, self.titre = list(pages), titre
        self._cache = {}
        self.aller(i)

    def _pix(self, k):
        if not 0 <= k < len(self.pages):
            return None
        if k not in self._cache:
            if len(self._cache) > 12:
                for c in list(self._cache)[:6]:
                    self._cache.pop(c, None)
            self._cache[k] = QPixmap(str(self.pages[k]))
        return self._cache[k]

    def pas(self):
        return 2 if self.double_ else 1

    def aller(self, i):
        if not self.pages:
            return
        i = max(0, min(i, len(self.pages) - 1))
        if self.double_ and i > 0:                     # la couverture seule, puis les pages par deux
            i = i - ((i - 1) % 2)
        self.i = i
        self.zoom, self.dec = 1.0, QPointF(0, 0)
        self.update()
        self.change.emit(self.i)

    def suivante(self, d=1):
        if self.double_:
            if self.i == 0:
                return self.aller(1) if d > 0 else None
            return self.aller(self.i + 2 * d if self.i + 2 * d >= 1 else 0)
        self.aller(self.i + d)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor("#232323"))
        if not self.pages:
            p.setPen(QColor("#cccccc"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       tr("Ouvre un manga : CBZ, CBR, dossier d'images ou PDF"))
            p.end()
            return
        ks = [self.i]
        if self.double_ and self.i > 0 and self.i + 1 < len(self.pages):
            ks = [self.i, self.i + 1]
        if self.rtl:
            ks = ks[::-1]                              # en japonais, la 1re page est à droite
        pix = [self._pix(k) for k in ks]
        pix = [x for x in pix if x is not None and not x.isNull()]
        if pix:
            W, H = self.width() - 20, self.height() - 34
            tw = sum(x.width() / x.height() for x in pix)
            h = min(H, W / tw) * self.zoom
            total = sum(h * x.width() / x.height() for x in pix)
            x0 = (self.width() - total) / 2 + self.dec.x()
            y0 = 8 + (H - h) / 2 + self.dec.y()
            for x in pix:
                w = h * x.width() / x.height()
                p.drawPixmap(QRectF(x0, y0, w, h), x, QRectF(x.rect()))
                x0 += w
        p.setPen(QColor("#bbbbbb"))
        f = QFont()
        f.setPointSizeF(9)
        p.setFont(f)
        sens = tr("droite → gauche") if self.rtl else tr("gauche → droite")
        der = self.i + (1 if len(ks) > 1 else 0)
        num = f"{self.i + 1}" + (f"-{der + 1}" if der > self.i else "")
        p.drawText(QRectF(0, self.height() - 22, self.width(), 18), Qt.AlignmentFlag.AlignCenter,
                   (f"{self.titre[:50]}  ·  " if self.titre else "") + f"{tr('page')} {num} / {len(self.pages)}  ·  "
                   + sens + (f"  ·  zoom {int(self.zoom * 100)} %" if self.zoom > 1.01 else ""))
        p.end()

    def mousePressEvent(self, e):
        self.setFocus()
        x = e.position().x()
        if self.zoom > 1.01 and self.width() * 0.2 < x < self.width() * 0.8:
            self._glisse = (e.position(), QPointF(self.dec))
            return
        if x < self.width() * 0.35:
            self.suivante(1 if self.rtl else -1)
        elif x > self.width() * 0.65:
            self.suivante(-1 if self.rtl else 1)

    def mouseMoveEvent(self, e):
        if self._glisse:
            a, d0 = self._glisse
            self.dec = d0 + (e.position() - a)
            self.update()

    def mouseReleaseEvent(self, e):
        self._glisse = None

    def mouseDoubleClickEvent(self, e):
        self.zoom = 1.0 if self.zoom > 1.01 else 2.0
        self.dec = QPointF(0, 0)
        self.update()

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        if not d:
            return
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom = max(1.0, min(4.0, self.zoom * (1.15 if d > 0 else 1 / 1.15)))
            if self.zoom <= 1.01:
                self.dec = QPointF(0, 0)
            return self.update()
        self.suivante(-1 if d > 0 else 1)

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key.Key_Left:
            self.suivante(1 if self.rtl else -1)
        elif k == Qt.Key.Key_Right:
            self.suivante(-1 if self.rtl else 1)
        elif k in (Qt.Key.Key_PageDown, Qt.Key.Key_Space, Qt.Key.Key_Down):
            self.suivante(1)
        elif k in (Qt.Key.Key_PageUp, Qt.Key.Key_Backspace, Qt.Key.Key_Up):
            self.suivante(-1)
        elif k == Qt.Key.Key_Home:
            self.aller(0)
        elif k == Qt.Key.Key_End:
            self.aller(len(self.pages) - 1)
        else:
            super().keyPressEvent(e)
