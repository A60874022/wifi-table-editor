# ui/top_message.py
from PyQt6.QtWidgets import QLabel
from PyQt6.QtGui import QPainter, QColor, QFont
from PyQt6.QtCore import Qt
from utils.font_loader import get_font_family
import config


class TopMessageWidget(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(False)
        font = QFont(get_font_family(), config.MESSAGE_FONT_SIZE)
        font.setBold(True)
        self.setFont(font)
        self.setStyleSheet("color: white; background: transparent;")
        self.hide()

    def setText(self, text):
        super().setText(text)
        self.adjustSize()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QColor(255, 255, 255))
        painter.setFont(self.font())
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.text())