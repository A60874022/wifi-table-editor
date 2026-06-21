# ui/progress_widget.py
from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QPixmap, QColor
from PyQt6.QtCore import Qt
import config


class ProgressBarWidget(QWidget):
    """
    Прогресс-бар с фоновой картинкой (update_background_button.png) и зелёной заливкой.
    Зелёная заливка отступает от краёв виджета на 4 пикселя.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 0
        self._pixmap = None
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent;")
        self._margin = 4  # отступ зелёной заливки от краёв (пиксели)

    def setPixmap(self, pixmap: QPixmap):
        self._pixmap = pixmap
        self.update()

    def setValue(self, value: int):
        self._value = max(0, min(100, value))
        self.update()

    def reset(self):
        self._value = 0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Рисуем фоновую картинку (подложка) на всю область
        if self._pixmap and not self._pixmap.isNull():
            scaled = self._pixmap.scaled(self.size(), Qt.AspectRatioMode.IgnoreAspectRatio,
                                         Qt.TransformationMode.SmoothTransformation)
            painter.drawPixmap(0, 0, scaled)
        else:
            painter.fillRect(self.rect(), QColor(60, 60, 60))

        # Рисуем зелёную заливку прогресса с отступом margin от краёв
        if self._value > 0:
            margin = self._margin
            # Внутренний прямоугольник
            rect = self.rect().adjusted(margin, margin, -margin, -margin)
            # Ширина заливки пропорциональна проценту
            fill_width = int(rect.width() * self._value / 100.0)
            fill_rect = rect
            fill_rect.setWidth(fill_width)
            # Радиус скругления (можно взять из config)
            radius = getattr(config, 'PROGRESS_BAR_ROUND_RADIUS', 10)
            painter.setBrush(QColor(0, 200, 0, 180))  # зелёный с полупрозрачностью
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(fill_rect, radius, radius)