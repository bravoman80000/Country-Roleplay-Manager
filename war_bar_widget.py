
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QHBoxLayout
from PySide6.QtGui import QPainter, QColor, QPixmap, QFont
from PySide6.QtCore import Qt, QRectF, Signal

class WarBarWidget(QWidget):
    # Emitted when the user adjusts the score via mouse wheel
    scoreChanged = Signal(int)

    def __init__(self, attacker_flag_path="", defender_flag_path="", score=0, parent=None):
        super().__init__(parent)
        self.attacker_flag_path = attacker_flag_path
        self.defender_flag_path = defender_flag_path
        self.score = score  # -100 to +100
        self.mode = "pushpull"  # or "oneway"
        self.setMinimumHeight(60)
        self.setMaximumHeight(60)
        self.setContentsMargins(0, 0, 0, 0)

    def set_data(self, attacker_flag_path, defender_flag_path, score):
        self.attacker_flag_path = attacker_flag_path
        self.defender_flag_path = defender_flag_path
        self.set_score(score)

    def set_mode(self, mode):
        mode = (mode or "pushpull").lower()
        if mode not in ("pushpull", "oneway"):
            mode = "pushpull"
        if mode != getattr(self, "mode", "pushpull"):
            self.mode = mode
            self.update()

    def set_score(self, score):
        score = max(-100, min(100, int(score)))
        if score != getattr(self, "score", 0):
            self.score = score
            self.update()
            self.scoreChanged.emit(self.score)
        else:
            self.score = score
            self.update()

    def wheelEvent(self, event):
        # Typical delta is +/-120 per wheel notch
        delta = event.angleDelta().y()
        steps = int(delta / 120)
        if steps != 0:
            self.set_score(getattr(self, "score", 0) + steps)
            event.accept()
        else:
            event.ignore()

    # Click/drag to set score directly
    def _set_from_pos(self, x, buttons=Qt.LeftButton, modifiers=Qt.NoModifier):
        width = max(1, self.rect().width())
        x = max(0, min(width, int(x)))
        negative = (buttons & Qt.RightButton) or (modifiers & Qt.ShiftModifier)
        if self.mode == "oneway":
            if negative:
                # map distance from right to negative score
                s = -int(round((width - x) / width * 100))
            else:
                s = int(round(x / width * 100))
        else:
            mid = width / 2.0
            frac = (x - mid) / mid  # -1..+1
            s = int(round(frac * 100))
        self.set_score(s)

    def mousePressEvent(self, event):
        self._set_from_pos(event.position().x(), event.buttons(), event.modifiers())
        event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() & (Qt.LeftButton | Qt.RightButton):
            self._set_from_pos(event.position().x(), event.buttons(), event.modifiers())
            event.accept()
        else:
            event.ignore()

    def paintEvent(self, event):
        painter = QPainter(self)
        rect = self.rect()
        bar_height = 20
        margin = 10
        mid_x = rect.width() // 2
        width = rect.width()
        bar_top = rect.height() // 2 - bar_height // 2 + 10

        # Background bar
        painter.setBrush(QColor("#222222"))
        painter.setPen(Qt.NoPen)
        painter.drawRect(0, bar_top, rect.width(), bar_height)

        # Threshold markers: 10% (small), 40% (advantage) and 75% (overwhelming)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QColor("#888888"))
        if self.mode == "oneway":
            # Markers from ends (left for attacker, right for defender)
            ax10 = int(0.10 * width)
            ax40 = int(0.40 * width)
            ax75 = int(0.75 * width)
            dx10 = int(width - 0.10 * width)
            dx40 = int(width - 0.40 * width)
            dx75 = int(width - 0.75 * width)
        else:
            # Push-pull: symmetric from center
            ax10 = int(mid_x + 0.10 * mid_x)
            ax40 = int(mid_x + 0.40 * mid_x)
            ax75 = int(mid_x + 0.75 * mid_x)
            dx10 = int(mid_x - 0.10 * mid_x)
            dx40 = int(mid_x - 0.40 * mid_x)
            dx75 = int(mid_x - 0.75 * mid_x)
        painter.drawLine(ax10, bar_top - 3, ax10, bar_top + bar_height + 3)
        painter.drawLine(ax40, bar_top - 3, ax40, bar_top + bar_height + 3)
        painter.drawLine(ax75, bar_top - 3, ax75, bar_top + bar_height + 3)
        painter.drawLine(dx10, bar_top - 3, dx10, bar_top + bar_height + 3)
        painter.drawLine(dx40, bar_top - 3, dx40, bar_top + bar_height + 3)
        painter.drawLine(dx75, bar_top - 3, dx75, bar_top + bar_height + 3)

        # Fill according to mode
        if self.mode == "oneway":
            if self.score >= 0:
                # Attacker progress from left edge toward right
                percent = min(1.0, self.score / 100)
                painter.setBrush(QColor("#4CAF50"))  # green
                painter.drawRect(0, bar_top, int(percent * width), bar_height)
            else:
                # Defender push from right edge toward left
                percent = min(1.0, -self.score / 100)
                painter.setBrush(QColor("#F44336"))  # red
                w = int(percent * width)
                painter.drawRect(width - w, bar_top, w, bar_height)
        else:
            # Push-pull centered at mid
            if self.score > 0:
                percent = min(1.0, self.score / 100)
                painter.setBrush(QColor("#4CAF50"))  # green
                painter.drawRect(mid_x, bar_top, int(percent * mid_x), bar_height)
            elif self.score < 0:
                percent = min(1.0, -self.score / 100)
                painter.setBrush(QColor("#F44336"))  # red
                painter.drawRect(mid_x - int(percent * mid_x), bar_top, int(percent * mid_x), bar_height)

        # Draw flags as small circles
        flag_size = 32
        circle_diam = flag_size
        circle_radius = flag_size // 2

        # Attacker flag
        if self.attacker_flag_path:
            try:
                attacker_pixmap = QPixmap(self.attacker_flag_path).scaled(flag_size, flag_size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                attacker_circle = QRectF(margin, margin, circle_diam, circle_diam)
                painter.setBrush(Qt.white)
                painter.drawEllipse(attacker_circle)
                painter.setBrush(QColor("#000000"))
                painter.setPen(Qt.NoPen)
                painter.setClipPath(self._circle_clip(attacker_circle))
                painter.drawPixmap(attacker_circle, attacker_pixmap, QRectF(0, 0, flag_size, flag_size))
                painter.setClipping(False)
            except:
                pass

        # Defender flag
        if self.defender_flag_path:
            try:
                defender_pixmap = QPixmap(self.defender_flag_path).scaled(flag_size, flag_size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                defender_circle = QRectF(rect.width() - margin - circle_diam, margin, circle_diam, circle_diam)
                painter.setBrush(Qt.white)
                painter.drawEllipse(defender_circle)
                painter.setBrush(QColor("#000000"))
                painter.setPen(Qt.NoPen)
                painter.setClipPath(self._circle_clip(defender_circle))
                painter.drawPixmap(defender_circle, defender_pixmap, QRectF(0, 0, flag_size, flag_size))
                painter.setClipping(False)
            except:
                pass

        # Draw message + numeric score
        painter.setPen(Qt.white)
        painter.setFont(QFont("Arial", 10, QFont.Bold))
        s = getattr(self, "score", 0)
        if s >= 75:
            message = "Attacker has an overwhelming advantage"
        elif s >= 40:
            message = "Attacker has an advantage"
        elif s > 10:
            message = "Attacker has a small advantage"
        elif s <= -75:
            message = "Defender has an overwhelming advantage"
        elif s <= -40:
            message = "Defender has an advantage"
        elif s < -10:
            message = "Defender has a small advantage"
        else:
            message = "Stalemate"
        painter.drawText(rect, Qt.AlignTop | Qt.AlignHCenter, message)

        # Numeric score display just beneath the message
        painter.setFont(QFont("Arial", 9))
        painter.drawText(rect.adjusted(0, 18, 0, 0), Qt.AlignTop | Qt.AlignHCenter, f"Score: {s}")

    def _circle_clip(self, rectf):
        from PySide6.QtGui import QPainterPath
        path = QPainterPath()
        path.addEllipse(rectf)
        return path
