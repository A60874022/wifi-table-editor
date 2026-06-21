import os
from PyQt6.QtCore import Qt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMAGES_DIR = os.path.join(BASE_DIR, "images")

TABLE_IMAGE = os.path.join(IMAGES_DIR, "update_background_2.png")

BUTTON_PATHS = {
    "refresh_networks": os.path.join(IMAGES_DIR, "update_background_button_wi-fi_reboot_off.png"),
    "hotspot_off": os.path.join(IMAGES_DIR, "update_background_button_wi-fi_hotspot_off.png"),
    "hotspot_on": os.path.join(IMAGES_DIR, "update_background_button_wi-fi_hotspot_on.png"),
    "wifi_off": os.path.join(IMAGES_DIR, "update_background_button_wi-fi_off.png"),
    "wifi_on": os.path.join(IMAGES_DIR, "update_background_button_wi-fi_on.png"),
    "remount": os.path.join(IMAGES_DIR, "update_background_button_update_off.png"),
    "exit": os.path.join(IMAGES_DIR, "update_background_button_exit.png"),
    "update_module": os.path.join(IMAGES_DIR, "update_background_button.png"),
    "progress_bg": os.path.join(IMAGES_DIR, "update_background_button.png"),
    "wifi_connected_icon": os.path.join(IMAGES_DIR, "update_sign_wi-fi_on.png"),
    "export_off": os.path.join(IMAGES_DIR, "update_background_button_export_off.png"),
    "progress_bg_download": os.path.join(IMAGES_DIR, "update_background_button_download.png"),
}

# ---------- ГЕОМЕТРИЯ ТАБЛИЦЫ ----------
TABLE_ROW_HEIGHT_PX = 45
MODULES_X = 45
MODULES_VERSION_X = 270          # (оставлено для обратной совместимости)
MODULES_VERSION_X_CURRENT = 193  # X-позиция текущей версии
MODULES_VERSION_X_NEW = 340     # X-позиция новой версии (обновления)
TEXT_OFFSET_X = 105
MODULES_OFFSET_Y = 0
TEXT_OFFSET_Y = 60
MODULE_LIST_MAX_HEIGHT = 406
NETWORK_LIST_MAX_HEIGHT = 406
MODULE_LIST_MIN_WIDTH = 600
NETWORK_LIST_MIN_WIDTH = 450
NETWORK_LIST_LEFT_MARGIN = -20
LIST_VIEW_TOP_OFFSET = 0

# ---------- ГРАНИЦЫ ВИДИМОЙ ОБЛАСТИ СПИСКОВ ----------
MODULE_SCROLLBAR_TOP_OFFSET = 100
MODULE_SCROLLBAR_LENGTH = 406
NETWORK_SCROLLBAR_TOP_OFFSET = 10
NETWORK_SCROLLBAR_LENGTH = 406

# ---------- ТЕКСТ ----------
TEXT_FONT_SIZE = 12
TEXT_COLOR = Qt.GlobalColor.white
FONT_PATH = os.path.join(IMAGES_DIR, "Montserrat-Regular.ttf")

# ---------- ПОДКЛЮЧЕНИЕ (индикаторы) ----------
CONNECTED_ICON_WIDTH = TABLE_ROW_HEIGHT_PX // 5
CONNECTED_ICON_HEIGHT = TABLE_ROW_HEIGHT_PX // 5
CONNECTED_ICON_X_OFFSET = 15
CONNECTED_TEXT_FONT_SIZE = TEXT_FONT_SIZE - 2
CONNECTED_TEXT_COLOR = "#AAAAAA"
CONNECTED_TEXT_VERTICAL_GAP = 5
CONNECTED_EXTRA_HEIGHT = 80
FIXED_CONNECTED_TOP_MARGIN = 85
SCROLL_LIST_GAP = -40

# ---------- КНОПКИ ИНСТРУМЕНТОВ (независимые координаты) ----------
STATIC_BUTTON_SIZE = 100
BUTTON_REFRESH_NETWORKS_X = 825    # ← новое имя
BUTTON_REFRESH_NETWORKS_Y = 210      # ← новое
BUTTON_HOTSPOT_X = 735
BUTTON_HOTSPOT_Y = 45
BUTTON_WIFI_X = 810
BUTTON_WIFI_Y = 45
BUTTON_REMOUNT_X = 908
BUTTON_REMOUNT_Y = 340
BUTTON_EXIT_X = 908
BUTTON_EXIT_Y = 428
BUTTON_EXPORT_X = 908
BUTTON_EXPORT_Y = 252
                

# Старые параметры для обратной совместимости (не используются, если заданы новые)
TOOLBAR_START_X = 610
TOOLBAR_START_Y = 110
TOOLBAR_SPACING = STATIC_BUTTON_SIZE
EXIT_BUTTON_MARGIN = 20
CHECK_VERSION_BUTTON_X = 20
CHECK_VERSION_BUTTON_Y = 20

# ---------- WIFI / ОКНО ----------
WIFI_INTERFACE = "wlan0"
WINDOW_TITLE = "Управление Wi-Fi (Raspberry Pi)"
WINDOW_WIDTH = 1300
WINDOW_HEIGHT = 600
UPDATE_INTERVAL = 5000

# ---------- HOTSPOT ----------
HOTSPOT_DEFAULT_PASSWORD = "12345678"
HOTSPOT_SSID_TEMPLATE = "{device_name}_{serial}"
NETWORK_COMMAND_TIMEOUT = 15
APP_VERSION = "1.3.2"

# ---------- ПРОЧЕЕ ----------
PROGRESS_BAR_HEIGHT_DIVISOR = 3
PROGRESS_BAR_ROUND_RADIUS = 10
PROGRESS_BAR_HEIGHT_PX = 35

CLOUD_URL = "https://nc.amplink.ru/remote.php/dav/files/Update"

MESSAGE_FONT_SIZE = 12
MESSAGE_PADDING_H = 16
MESSAGE_DURATION_MS = 5000

# ---------- ОТОБРАЖЕНИЕ СЕТЕЙ ----------
MAX_SSID_DISPLAY_LENGTH = 18

# ---------- КНОПКИ ОБНОВЛЕНИЯ МОДУЛЕЙ ----------
MODULE_UPDATE_BUTTON_X = 500
MODULE_UPDATE_BUTTON_SIZE = 100



SCROLL_VIEW_TOP_MARGIN = 10
MESSAGE_TOP_MARGIN = 26
MESSAGE_HORIZONTAL_OFFSET = 0   # отрицательное — влево, положительное — вправо
          # вертикальный отступ от верха (Y)
MESSAGE_HORIZONTAL_OFFSET = -200    # горизонтальное смещение от центра (отрицательное — влево)
MESSAGE_LEFT_MARGIN = 200   # для теста
MESSAGE_TOP_MARGIN = 26