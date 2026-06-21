# ui/table_items.py
from PyQt6.QtWidgets import QGraphicsTextItem
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont
from .button_item import ButtonItem
import config
from utils.font_loader import get_font_family


class TextCell:
    def __init__(self, scene, text="", x=0, y=0, font_size=12, color=Qt.GlobalColor.white):
        self.scene = scene
        self.x = x
        self.y = y
        self.ssid = text          # сохраняем текст для доступа из main_window

        self.item = QGraphicsTextItem(text)
        self.item.setDefaultTextColor(color)
        font = QFont(get_font_family(), font_size)
        self.item.setFont(font)
        self.item.setZValue(5)
        self.item.setPos(x, y)
        self.scene.addItem(self.item)

    def set_text(self, text):
        self.ssid = text
        self.item.setPlainText(text)

    def set_position(self, x, y):
        self.x = x
        self.y = y
        self.item.setPos(x, y)

    def remove(self):
        self.scene.removeItem(self.item)


class ButtonCell:
    def __init__(self, scene, image_path, x, y, size, callback=None, tooltip=""):
        self.scene = scene
        self.x = x
        self.y = y
        self.size = size
        self.callback = callback
        self.tooltip = tooltip
        self.button_item = None
        self.image_path = image_path

    def create(self):
        if self.button_item is None:
            self.button_item = ButtonItem(
                scene=self.scene,
                button_image_path=self.image_path,
                x=self.x,
                y=self.y,
                size=self.size,
                callback=self.callback,
                tooltip=self.tooltip
            )

    def remove(self):
        if self.button_item is not None:
            self.button_item.remove()
            self.button_item = None

    def set_icon(self, new_path):
        if self.button_item:
            self.button_item.set_icon(new_path)

    def set_tooltip(self, tooltip):
        if self.button_item:
            self.button_item.set_tooltip(tooltip)
        else:
            self.tooltip = tooltip