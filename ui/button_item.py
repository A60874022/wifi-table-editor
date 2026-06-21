# ui/button_item.py
from PyQt6.QtWidgets import QPushButton, QGraphicsProxyWidget
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtCore import Qt, QSize
import config
from utils.font_loader import get_font_family


class ButtonItem:
    def __init__(self, scene, button_image_path, x, y, size, callback=None, tooltip=""):
        self.scene = scene
        self.x = x
        self.y = y
        self.size = size
        self.callback = callback

        self.button = QPushButton()
        self.button.setFocusPolicy(Qt.FocusPolicy.NoFocus)   # убираем фокусную рамку
        self._set_icon_from_path(button_image_path)
        if tooltip:
            self.button.setToolTip(tooltip)
        self.button.clicked.connect(self._on_click)

        # Убираем фоны при наведении и нажатии, оставляем только иконку
        self.button.setStyleSheet(f"""
            QPushButton {{
                border: none;
                background: transparent;
                outline: none;
                font-family: "{get_font_family()}";
                font-size: {config.TEXT_FONT_SIZE}px;
                color: white;
            }}
            QPushButton:focus {{
                outline: none;
            }}
        """)

        self.button.setFixedSize(size, size)
        self.button.setIconSize(QSize(size, size))

        self.proxy = QGraphicsProxyWidget()
        self.proxy.setWidget(self.button)
        self.proxy.setPos(x, y)
        self.proxy.setZValue(10)
        self.scene.addItem(self.proxy)

    def set_tooltip(self, tooltip):
        self.button.setToolTip(tooltip)

    def _set_icon_from_path(self, path):
        pixmap = QPixmap(path)
        if not pixmap.isNull():
            self.button.setIcon(QIcon(pixmap))
            self.button.setText("")
        else:
            self.button.setText("⚙")
            self.button.setStyleSheet(
                "border: none; background: rgba(255,0,0,150); color: white; font-size: 16px;"
            )

    def set_icon(self, new_path):
        self._set_icon_from_path(new_path)

    def _on_click(self):
        if self.callback:
            self.callback()

    def remove(self):
        self.scene.removeItem(self.proxy)
        self.button.deleteLater()
        self.proxy.deleteLater()