# ui/progress_button.py
from PyQt6.QtWidgets import QWidget, QMenu
from PyQt6.QtGui import QPainter, QColor, QAction
from PyQt6.QtCore import Qt
import config


class ProgressButton(QWidget):
    def __init__(self, module_idx, parent_app):
        super().__init__()
        self._value = 0
        self._pixmap = None
        self.module_idx = module_idx
        self.parent_app = parent_app
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent;")

    def setPixmap(self, pixmap):
        self._pixmap = pixmap
        self.update()

    def setValue(self, value):
        self._value = max(0, min(100, value))
        self.update()

    def reset(self):
        self._value = 0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Фоновое изображение (кнопка)
        if self._pixmap and not self._pixmap.isNull():
            scaled_pix = self._pixmap.scaled(self.size(), Qt.AspectRatioMode.IgnoreAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation)
            painter.drawPixmap(0, 0, scaled_pix)
        else:
            painter.fillRect(self.rect(), QColor(60, 60, 60))

        # Зелёная заливка прогресса с закруглёнными углами
        if self._value > 0:
            fill_width = int(self.width() * self._value / 100.0)
            fill_rect = self.rect()
            fill_rect.setWidth(fill_width)
            radius = getattr(config, 'PROGRESS_BAR_ROUND_RADIUS', 6)
            painter.setBrush(QColor(0, 200, 0, 180))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(fill_rect, radius, radius)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.parent_app.request_cancel_update(self.module_idx)
        elif event.button() == Qt.MouseButton.RightButton:
            menu = QMenu()
            cancel_action = QAction("Отменить обновление", self)
            cancel_action.triggered.connect(lambda: self.parent_app.request_cancel_update(self.module_idx))
            menu.addAction(cancel_action)
            menu.exec(event.globalPosition().toPoint())
        super().mousePressEvent(event)