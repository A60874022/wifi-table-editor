# keyboard/keyboard.py
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPixmap
from PyQt6.QtWidgets import QLineEdit, QPushButton, QSizePolicy, QWidget

from .keyboard_config import KeyboardConfig

# Папка, в которой лежит этот файл (keyboard/keyboard.py) → keyboard/
BASE_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class ButtonSpec:
    action: str
    base_name: str
    x: float
    y: float
    w: float
    h: float
    group: str
    on_filename: str
    off_filename: str
    draw_text: bool = False
    invert_on_state: bool = False


class ImageKeyboardButton(QPushButton):
    """
    Кнопка виртуальной клавиатуры.

    - Буквы и цифры: подложка off/on общая, символ рисуется QPainter.
    - Специальные кнопки (space, backspace, caps и т.д.): свои изображения, текст не рисуется.
    """

    def __init__(self, spec: ButtonSpec, parent=None):
        super().__init__(parent)
        self.spec = spec

        # Гарантированно убираем любой текст (даже случайно установленный)
        self.setText("")

        self._flash_on = False

        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self._clear_flash)

        self.setFlat(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(1, 1)
        self.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                padding: 0px;
                margin: 0px;
            }
            QPushButton:pressed {
                background: transparent;
            }
            QPushButton:hover {
                background: transparent;
            }
        """)

        # Загружаем изображения
        self._pix_off = self._load_pixmap(spec.off_filename)
        self._pix_on = self._load_pixmap(spec.on_filename)

        self.pressed.connect(self._on_pressed)
        self.released.connect(self._on_released)

    def _load_pixmap(self, filename: str) -> QPixmap:
        """
        Ищем файл изображения в нескольких местах.
        Структура папок: keyboard/keyboard.py и keyboard/keyboard/*.png
        """
        # Основные кандидаты с учётом вашей структуры
        candidates = [
            BASE_DIR / "keyboard" / filename,          # keyboard/keyboard/*.png
            BASE_DIR / filename,                       # keyboard/*.png (на случай)
            BASE_DIR.parent / "images" / filename,     # images/*.png
            Path(filename),                            # абсолютный путь
        ]
        for path in candidates:
            pix = QPixmap(str(path))
            if not pix.isNull():
                return pix
        # Если ничего не нашли, возвращаем пустой QPixmap
        return QPixmap()

    def _on_pressed(self) -> None:
        self._flash_on = True
        self.update()

    def _on_released(self) -> None:
        self._flash_timer.start(90)

    def _clear_flash(self) -> None:
        self._flash_on = False
        self.update()

    def set_visual_state(self, enabled: bool) -> None:
        """Используется для постоянного состояния (сейчас не активно)."""
        if enabled:
            self._flash_on = False
        self.update()

    def _current_text(self) -> str:
        """Возвращает текст для отрисовки (только для букв/цифр)."""
        action = self.spec.action
        # Для space и других служебных кнопок текст не нужен
        if not self.spec.draw_text:
            return ""
        if action.isalpha():
            keyboard = self.parentWidget()
            caps_lock = bool(getattr(keyboard, "caps_lock", False))
            return action.upper() if caps_lock else action.lower()
        return action

    def _draw_text_overlay(self, painter: QPainter) -> None:
        """Рисует символ поверх кнопки (только если draw_text=True)."""
        if not self.spec.draw_text:
            return

        text = self._current_text()
        if not text:
            return

        keyboard = self.parentWidget()
        cfg = getattr(keyboard, "config", None)
        font_family = str(getattr(keyboard, "font_family", "Montserrat"))

        padding_x = int(getattr(cfg, "text_button_padding_x", 4))
        padding_y = int(getattr(cfg, "text_button_padding_y", 3))
        base_scale = float(getattr(cfg, "text_button_small_scale", 0.56))
        caps_scale = float(getattr(cfg, "text_button_caps_scale", 0.67))
        digit_scale = float(getattr(cfg, "text_button_digit_scale", 0.62))
        min_pixel_size = int(getattr(cfg, "text_button_min_pixel_size", 8))
        font_color = QColor(str(getattr(cfg, "text_button_font_color", "#111111")))
        font_weight = int(getattr(cfg, "text_button_font_weight", 400))

        rect = self.rect().adjusted(padding_x, padding_y, -padding_x, -padding_y)
        if rect.width() <= 0 or rect.height() <= 0:
            return

        font = QFont(font_family)
        font.setWeight(font_weight)

        if text.isdigit():
            scale = digit_scale
        elif text.isalpha() and text.isupper():
            scale = caps_scale
        else:
            scale = base_scale

        size = max(min_pixel_size, int(rect.height() * scale))
        font.setPixelSize(size)

        metrics = QFontMetrics(font)
        while size > min_pixel_size and (
            metrics.horizontalAdvance(text) > rect.width()
            or metrics.height() > rect.height()
        ):
            size -= 1
            font.setPixelSize(size)
            metrics = QFontMetrics(font)

        painter.setFont(font)
        painter.setPen(font_color)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def paintEvent(self, event):
        """Отрисовка кнопки: сначала изображение, затем (опционально) текст."""
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform,
            True,
        )

        # Выбираем изображение в зависимости от состояния нажатия
        pix = self._pix_on if self._flash_on else self._pix_off
        if pix.isNull():
            # Если одно из изображений не загрузилось, пробуем другое
            pix = self._pix_off if not self._pix_off.isNull() else self._pix_on

        if not pix.isNull():
            painter.drawPixmap(self.rect(), pix)
        else:
            # На самый крайний случай – стандартная отрисовка (без текста)
            super().paintEvent(event)

        # Рисуем текст только для букв/цифр
        self._draw_text_overlay(painter)


class Keyboard(QWidget):
    accepted = pyqtSignal(str)
    rejected = pyqtSignal()

    def __init__(self, config: KeyboardConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self.caps_lock = False
        self.target_edit: QLineEdit | None = None

        self.font_family = self.config.display_font_family

        self.buttons: list[ImageKeyboardButton] = []
        self._specs: list[ButtonSpec] = []

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent; border: none;")
        self.setMinimumSize(1, 1)

        self._create_buttons()
        self._layout_buttons()

    def set_target(self, edit: QLineEdit | None) -> None:
        self.target_edit = edit

    def _resolve_button_files(self, action: str, base_name: str, draw_text: bool) -> tuple[str, str, bool]:
        """
        Определяет имена файлов on/off для кнопки.

        - Буквы/цифры → общая подложка keyboard_button_on/off.png
        - Специальные кнопки → свои файлы (например, для space: keyboard_button_space_*.png)
        """
        if draw_text:
            # Для букв и цифр – общие текстурки
            return (
                self.config.text_button_on_filename,
                self.config.text_button_off_filename,
                False,
            )

        # Для специальных кнопок
        special_base = self.config.key_to_base_name.get(action)
        if special_base is not None:
            base_name = special_base

        return f"{base_name}_on.png", f"{base_name}_off.png", False

    def _create_buttons(self):
        cfg = self.config
        specs: list[ButtonSpec] = []

        start_y = float(cfg.top_margin)

        # Буквенные ряды + специальные кнопки
        for r_idx, row in enumerate(cfg.keyboard_rows):
            y = start_y + r_idx * (cfg.key_h + cfg.gap)
            current_x = 0.0

            for key in row:
                # Ширина пробела отличается
                w = float(cfg.space_width) if key == "space" else float(cfg.key_w)

                # Текст рисуем только для букв и цифр, НО НЕ ДЛЯ ПРОБЕЛА
                draw_text = (key.isalpha() or key.isdigit()) and key != "space"

                # Определяем базовое имя для поиска файлов
                if draw_text:
                    base_name = cfg.text_button_base_name
                else:
                    base_name = cfg.key_to_base_name.get(key)
                    if base_name is None:
                        base_name = "keyboard_button_off"  # fallback

                # Приводим action к удобному виду
                action = key
                if key == "⇧":
                    action = "caps"
                elif key == "✓":
                    action = "save"
                elif key == "⌨▼":
                    action = "exit"

                on_file, off_file, invert = self._resolve_button_files(action, base_name, draw_text)

                specs.append(
                    ButtonSpec(
                        action=action,
                        base_name=base_name,
                        x=current_x,
                        y=y,
                        w=w,
                        h=float(cfg.key_h),
                        group="letters",
                        on_filename=on_file,
                        off_filename=off_file,
                        draw_text=draw_text,
                        invert_on_state=invert,
                    )
                )
                current_x += w + cfg.gap

        # Цифровой блок (пары 1-2, 3-4, …)
        num_start_x = float(cfg.letters_width + cfg.letters_digits_gap)
        # Первая цифра в самом верху (y=0), затем сдвиг по строкам
        digit_y_positions = [
            0.0,
            start_y,
            start_y + 1 * (cfg.key_h + cfg.gap),
            start_y + 2 * (cfg.key_h + cfg.gap),
            start_y + 3 * (cfg.key_h + cfg.gap),
        ]

        digit_pairs = list(cfg.digit_pairs)
        if len(digit_pairs) < 5:
            digit_pairs = digit_pairs + [("9", "0")] * (5 - len(digit_pairs))
        else:
            digit_pairs = digit_pairs[:5]

        for (d1, d2), ny in zip(digit_pairs, digit_y_positions):
            for idx, d in enumerate((d1, d2)):
                base_name = cfg.text_button_base_name
                on_file, off_file, invert = self._resolve_button_files(d, base_name, True)  # цифры всегда с текстом

                specs.append(
                    ButtonSpec(
                        action=d,
                        base_name=base_name,
                        x=num_start_x if idx == 0 else num_start_x + cfg.num_w + cfg.gap,
                        y=ny,
                        w=float(cfg.num_w),
                        h=float(cfg.num_h),
                        group="digits",
                        on_filename=on_file,
                        off_filename=off_file,
                        draw_text=True,
                        invert_on_state=invert,
                    )
                )

        self._specs = specs

        # Создаём виджеты кнопок
        for spec in specs:
            btn = ImageKeyboardButton(spec, parent=self)
            btn.clicked.connect(lambda _checked=False, a=spec.action: self.on_button_click(a))
            self.buttons.append(btn)

        self._refresh_caps_visuals()

    def _refresh_caps_visuals(self) -> None:
        """Обновляет только кнопки, у которых есть текст (буквы)."""
        for btn in self.buttons:
            if btn.spec.draw_text:
                btn.update()

    def _layout_buttons(self):
        cfg = self.config

        raw_positions = []
        for spec in self._specs:
            if spec.group == "digits":
                ox = cfg.digits_offset_x
                oy = cfg.digits_offset_y
            else:
                ox = cfg.letters_offset_x
                oy = cfg.letters_offset_y

            ox += cfg.keyboard_offset_x
            oy += cfg.keyboard_offset_y

            x = spec.x + ox
            y = spec.y + oy
            raw_positions.append((x, y, spec.w, spec.h))

        # Определяем границы, чтобы вместить все кнопки
        min_x = min(x for x, _, _, _ in raw_positions)
        min_y = min(y for _, y, _, _ in raw_positions)
        max_x = max(x + w for x, _, w, _ in raw_positions)
        max_y = max(y + h for _, y, _, h in raw_positions)

        shift_x = -min(0, min_x)
        shift_y = -min(0, min_y)

        self.setFixedSize(int(round(max_x + shift_x)), int(round(max_y + shift_y)))

        for btn, (x, y, w, h) in zip(self.buttons, raw_positions):
            btn.setGeometry(
                int(round(x + shift_x)),
                int(round(y + shift_y)),
                int(round(w)),
                int(round(h)),
            )

    def _append_text(self, text: str) -> None:
        if self.target_edit is None:
            return
        self.target_edit.setText(self.target_edit.text() + text)

    def _backspace(self) -> None:
        if self.target_edit is None:
            return
        current = self.target_edit.text()
        self.target_edit.setText(current[:-1])

    def on_button_click(self, action: str):
        if action == "caps":
            self.caps_lock = not self.caps_lock
            self._refresh_caps_visuals()
            return

        if action == "save":
            self.accepted.emit(self.target_edit.text() if self.target_edit else "")
            return

        if action == "exit":
            self.rejected.emit()
            return

        if action == "⌫":
            self._backspace()
            return

        if action == "space":
            self._append_text(" ")
            return

        if action in ("?123", "🌐"):
            return

        if action.isalpha():
            char = action.upper() if self.caps_lock else action.lower()
        else:
            char = action

        self._append_text(char)