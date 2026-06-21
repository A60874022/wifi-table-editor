# keyboard/virtual_keyboard.py
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap, QFont, QFontDatabase
from PyQt6.QtWidgets import QWidget, QLabel, QLineEdit

from .keyboard import Keyboard
from .keyboard_config import KeyboardConfig

BASE_DIR = Path(__file__).resolve().parent
FONT_PATH = BASE_DIR.parent / "images" / "Montserrat-Regular.ttf"


def _load_font_family():
    if FONT_PATH.exists():
        font_id = QFontDatabase.addApplicationFont(str(FONT_PATH))
        if font_id != -1:
            return QFontDatabase.applicationFontFamilies(font_id)[0]
    return "Montserrat"


class RoundedBorderPanel(QWidget):
    def __init__(self, border_width: int, border_color: str, border_radius: int, parent=None):
        super().__init__(parent)
        self.border_width = border_width
        self.border_color = border_color
        self.border_radius = border_radius
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent; border: none;")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(QColor(self.border_color))
        pen.setWidthF(float(self.border_width))
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        offset = self.border_width / 2.0 + 1.0
        rect_x = int(offset)
        rect_y = int(offset)
        rect_w = self.width() - 2 * rect_x
        rect_h = self.height() - 2 * rect_y
        painter.drawRoundedRect(rect_x, rect_y, rect_w, rect_h,
                                float(self.border_radius), float(self.border_radius))


class VirtualKeyboard(QWidget):
    accepted = pyqtSignal(str)
    rejected = pyqtSignal()

    def __init__(self, keyboard_config: KeyboardConfig | None = None, parent=None, param_name="пароль WiFi", param_value=""):
        super().__init__(parent)
        self.kb_cfg = keyboard_config or KeyboardConfig()
        self._drag_position = None
        self._external_edit = None
        self._param_name = param_name
        self._param_value = param_value

        self.font_family = _load_font_family()

        self.setWindowTitle("Клавиатура")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        bg_path = BASE_DIR / "keyboard" / self.kb_cfg.background_file
        pix = QPixmap(str(bg_path))
        if pix.isNull():
            raise FileNotFoundError(f"Не найден файл фона: {bg_path}")
        self.setFixedSize(pix.size())

        self.bg_label = QLabel(self)
        self.bg_label.setGeometry(0, 0, pix.width(), pix.height())
        self.bg_label.setPixmap(pix)
        self.bg_label.setScaledContents(True)

        self.value_panel = RoundedBorderPanel(
            self.kb_cfg.display_border_width,
            self.kb_cfg.display_border_color,
            self.kb_cfg.display_border_radius,
            self,
        )
        self.value_panel.setGeometry(
            self.kb_cfg.display_x,
            self.kb_cfg.display_y,
            self.kb_cfg.display_w,
            self.kb_cfg.display_h,
        )

        # Единая метка для отображения текста
        self.value_label = QLabel("", self.value_panel)
        self.value_label.setGeometry(
            self.kb_cfg.display_label_x,
            0,
            self.kb_cfg.display_label_w,
            self.kb_cfg.display_h,
        )
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        self.value_label.setWordWrap(False)
        label_font = QFont(self.font_family, self.kb_cfg.display_label_font_size)
        self.value_label.setFont(label_font)
        self.value_label.setStyleSheet(f"""
            QLabel {{
                background: transparent;
                color: {self.kb_cfg.display_text_color};
            }}
        """)
        self.value_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.keyboard = Keyboard(self.kb_cfg, self)
        self.keyboard.set_target(None)
        self.keyboard.accepted.connect(self._on_keyboard_accepted)
        self.keyboard.rejected.connect(self._on_keyboard_rejected)

        self._place_keyboard()
        self.bg_label.lower()
        self.value_panel.raise_()
        self.keyboard.raise_()

        self._update_display()

    def set_parameters(self, param_name: str, param_value: str):
        self._param_name = param_name
        self._param_value = param_value
        self._update_display()

    def _get_prompt_text(self):
        template = self.kb_cfg.prompt_template
        return template.format(self._param_name, self._param_value)

    def _update_display(self):
        if self._external_edit:
            current_text = self._external_edit.text()
            full_text = f"{self._get_prompt_text()} {current_text}"
            self.value_label.setText(full_text)
            self._adjust_label_width(full_text)
        else:
            self.value_label.setText(self._get_prompt_text())

    def _adjust_label_width(self, text: str):
        font_metrics = self.value_label.fontMetrics()
        text_width = font_metrics.horizontalAdvance(text)
        needed_width = min(text_width + 20, self.kb_cfg.display_w - 40)  # отступы
        self.value_label.setFixedWidth(needed_width)

    def _place_keyboard(self):
        cfg = self.kb_cfg
        kb_w = self.keyboard.width()
        kb_h = self.keyboard.height()
        x = (self.width() - kb_w) // 2
        available_top = cfg.display_y + cfg.display_h + 12
        available_bottom = 12
        available_h = self.height() - available_top - available_bottom
        if available_h > kb_h:
            y = available_top + (available_h - kb_h) // 2
        else:
            y = available_top
        self.keyboard.setGeometry(x + cfg.keyboard_offset_x, y + cfg.keyboard_offset_y, kb_w, kb_h)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_keyboard()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_position is not None and event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_position)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_position = None
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def set_external_target(self, external_edit: QLineEdit):
        self._external_edit = external_edit
        self.keyboard.set_target(external_edit)
        external_edit.textChanged.connect(self._update_display)
        self._update_display()

    def _on_keyboard_accepted(self, text: str):
        if self._external_edit:
            self.accepted.emit(self._external_edit.text())
        else:
            self.accepted.emit(text)
        self.close()

    def _on_keyboard_rejected(self):
        self.rejected.emit()
        self.close()