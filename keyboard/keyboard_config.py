from dataclasses import dataclass, field
from typing import List, Tuple
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGES_DIR = os.path.join(BASE_DIR, "images")
FONT_PATH = os.path.join(IMAGES_DIR, "Montserrat-Regular.ttf")
FONT_FAMILY = "Montserrat"


@dataclass
class KeyboardConfig:
    background_file: str = "keyboard_background_1.png"

    # Подложка для букв и цифр
    text_button_base_name: str = "keyboard_button"
    text_button_off_filename: str = "keyboard_button_off.png"
    text_button_on_filename: str = "keyboard_button_on.png"

    # Параметры текста на кнопках букв и цифр
    text_button_font_family: str = FONT_FAMILY
    text_button_font_color: str = "#111111"
    text_button_font_weight: int = 400

    # Отступы и масштабирование
    text_button_padding_x: int = 4
    text_button_padding_y: int = 6          # увеличено с 3 до 6, чтобы текст не касался краёв
    text_button_small_scale: float = 0.56
    text_button_caps_scale: float = 0.67
    text_button_digit_scale: float = 0.62
    text_button_min_pixel_size: int = 8

    # Размеры панели
    display_x: int = 46
    display_y: int = 40
    display_w: int = 628
    display_h: int = 52

    display_border_width: int = 1
    display_border_color: str = "#ffffff"
    display_border_radius: int = 30

    # Настройки метки
    display_label_x: int = 20
    display_label_w: int = 250
    display_label_font_size: int = 11
    display_font_family: str = FONT_FAMILY
    display_label_color: str = "#aeb4c6"
    display_text_color: str = "#ffffff"

    prompt_template: str = "выбранный параметр: {}: {}:"

    # Параметры клавиатуры
    key_w: int = 54
    key_h: int = 54
    gap: int = 10

    num_w: int = 54
    num_h: int = 54

    letters_digits_gap: int = 29
    top_margin: int = 65

    keyboard_offset_x: int = 0
    keyboard_offset_y: int = -60

    letters_offset_x: int = 0
    letters_offset_y: int = 0

    digits_offset_x: int = 0
    digits_offset_y: int = 0

    keyboard_rows: List[List[str]] = field(default_factory=lambda: [
        list("QWERTYUIOP"),
        list("ASDFGHJKL") + ["⌫"],
        ["⇧"] + list("ZXCVBNM") + [",", "✓"],
        ["?123", "🌐", "space", "⌨▼"],
    ])

    digit_pairs: List[Tuple[str, str]] = field(default_factory=lambda: [
        ("1", "2"),
        ("3", "4"),
        ("5", "6"),
        ("7", "8"),
        ("9", "0"),
    ])

    key_to_base_name: dict = field(default_factory=lambda: {
        "⌫": "keyboard_button_backspace",
        "⇧": "keyboard_button_caps",
        ",": "keyboard_button_comma",
        "?123": "keyboard_button_sign",
        "🌐": "keyboard_button_language",
        "space": "keyboard_button_space",
        "✓": "keyboard_button_save",
        "⌨▼": "keyboard_button_exit",
    })

    special_button_suffixes: dict = field(default_factory=lambda: {
        "🌐": "language",
        "?123": "sign",
    })

    @property
    def space_width(self) -> int:
        return 7 * self.key_w + 6 * self.gap

    @property
    def letters_width(self) -> int:
        return 10 * self.key_w + 9 * self.gap

    @property
    def digits_width(self) -> int:
        return 2 * self.num_w + self.gap

    @property
    def total_width(self) -> int:
        return self.letters_width + self.letters_digits_gap + self.digits_width

    @property
    def total_height(self) -> int:
        last_row_y = self.top_margin + 3 * (self.key_h + self.gap) + self.key_h
        return last_row_y + self.gap


window_border_width: int = 2
window_border_color: str = "#ffffff"
window_border_radius: int = 20