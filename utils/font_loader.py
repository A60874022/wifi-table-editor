# utils/font_loader.py
import os
from PyQt6.QtGui import QFontDatabase

_FONT_FAMILY = None

def get_font_family():
    global _FONT_FAMILY
    if _FONT_FAMILY is None:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        font_path = os.path.join(base_dir, "images", "Montserrat-Regular.ttf")
        if os.path.exists(font_path):
            font_id = QFontDatabase.addApplicationFont(font_path)
            if font_id != -1:
                _FONT_FAMILY = QFontDatabase.applicationFontFamilies(font_id)[0]
            else:
                _FONT_FAMILY = "Montserrat"
        else:
            _FONT_FAMILY = "Montserrat"
    return _FONT_FAMILY