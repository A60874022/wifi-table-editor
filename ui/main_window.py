# ui/main_window.py
import os
os.environ["QT_QPA_PLATFORM"] = "xcb"

import sys
import json
import re
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

import config
from ui.module_list import ModuleListView
from ui.network_list import NetworkListView
from wifi_manager import WiFiManager, WiFiManagerError
from hotspot_app.hotspot_manager import HotspotManager, HotspotManagerError
from wifi_app.connection import get_current_ssid, perform_connection
from utils.font_loader import get_font_family
from ui.module_updater import ModuleUpdater
from ui.mount_worker import MountWorker
from ui.top_message import TopMessageWidget
from keyboard import VirtualKeyboard


class WiFiTableApp(QMainWindow):
    def __init__(self, device_name, serial, modules, cloud_login, cloud_password, cloud_url, temp_dir, mount_point):
        super().__init__()

        self.device_name = self._sanitize_name(device_name, "Device")
        self.serial = self._sanitize_name(serial, "0000")
        self.modules = modules
        self.cloud_login = cloud_login
        self.cloud_password = cloud_password
        self.cloud_url = cloud_url
        self.temp_dir = temp_dir
        self.mount_point = mount_point

        self.wifi = WiFiManager(interface=config.WIFI_INTERFACE)
        self.hotspot_manager = HotspotManager(interface=config.WIFI_INTERFACE)

        self.hotspot_active = False
        self.hotspot_info_timer = QTimer()
        self.hotspot_info_timer.timeout.connect(self._update_hotspot_info)

        self.networks = []
        self.selected_network_ssid = None
        self.selected_module_index = None
        self.connecting = False
        self.password_keyboard = None

        # Фон
        self.background_label = QLabel(self)
        self.background_pixmap = QPixmap(config.TABLE_IMAGE)
        if not self.background_pixmap.isNull():
            self.background_label.setPixmap(self.background_pixmap)
            self.background_label.setScaledContents(True)
            self.background_label.resize(self.size())
            self.background_label.lower()

        # Центральный виджет
        central = QWidget()
        central.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(config.NETWORK_LIST_LEFT_MARGIN,
                                  getattr(config, 'CENTER_WIDGET_TOP_MARGIN', 0),
                                  0, 0)
        layout.setSpacing(0)

        self.module_list = ModuleListView(self)
        self.network_list = NetworkListView(self)
        layout.addWidget(self.module_list, 1)
        layout.addWidget(self.network_list, 1)

        # Сообщения
        self.message_widget = TopMessageWidget(self)
        self.message_timer = QTimer()
        self.message_timer.setSingleShot(True)
        self.message_timer.timeout.connect(self._hide_message_widget)

        self.tool_buttons = {}
        self.setWindowTitle(config.WINDOW_TITLE)
        self.resize(config.WINDOW_WIDTH, config.WINDOW_HEIGHT)

        self.network_list.rowClicked.connect(self.on_row_clicked_ssid)
        self.network_list.deselectRequested.connect(self.deselect_if_not_connected)

        self.init_toolbar()
        self.create_static_buttons()

        # Инициализация модуля обновлений
        self.module_updater = ModuleUpdater(self, self.module_list, self.temp_dir, self.mount_point)

        self.message_widget.raise_()
        self._position_message_widget()

        self.connection_timer = QTimer()
        self.connection_timer.timeout.connect(self.update_network_colors)
        self.connection_timer.start(2000)

        self.populate_modules()
        self.scan_networks()
        self.start_status_timer()
        self.show_firmware_version()
        self.update_wifi_icon()
        self.update_hotspot_icon()

    # ---------- Вспомогательные методы ----------
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self.background_pixmap.isNull():
            self.background_label.resize(self.size())
        self._position_message_widget()
        if not hasattr(self, '_exit_fixed_coords') or not self._exit_fixed_coords:
            self.position_static_buttons()

    def _position_message_widget(self):
        if not self.centralWidget():
            return
        x = config.MESSAGE_LEFT_MARGIN
        y = config.MESSAGE_TOP_MARGIN
        self.message_widget.move(x, y)

    def _show_temporary_message(self, text, is_error=False, duration=3000):
        if self.hotspot_active:
            return
        self.message_widget.setText(text)
        if is_error:
            self.message_widget.setStyleSheet("color: #ff9999; background: transparent;")
        else:
            self.message_widget.setStyleSheet("color: white; background: transparent;")
        self.message_widget.adjustSize()
        self._position_message_widget()
        self.message_widget.show()
        self.message_timer.start(duration)

    def _show_permanent_message(self, text, is_error=False):
        self.message_timer.stop()
        self.message_widget.setText(text)
        if is_error:
            self.message_widget.setStyleSheet("color: #ff9999; background: transparent;")
        else:
            self.message_widget.setStyleSheet("color: #00FF00; background: transparent;")
        self.message_widget.adjustSize()
        self._position_message_widget()
        self.message_widget.show()

    def _hide_message_widget(self):
        if not self.hotspot_active:
            self.message_widget.hide()

    # ---------- Иконки кнопок ----------
    def update_wifi_icon(self):
        if not hasattr(self, 'wifi_btn'):
            return
        enabled = self.wifi.is_wifi_enabled()
        icon_path = config.BUTTON_PATHS["wifi_on"] if enabled else config.BUTTON_PATHS["wifi_off"]
        icon = QIcon(icon_path)
        if not icon.isNull():
            self.wifi_btn.setIcon(icon)
            self.wifi_btn.setIconSize(QSize(config.STATIC_BUTTON_SIZE, config.STATIC_BUTTON_SIZE))
        self.wifi_btn.setToolTip("Выключить Wi-Fi" if enabled else "Включить Wi-Fi")

    def update_hotspot_icon(self):
        if not hasattr(self, 'hotspot_btn'):
            return
        path = config.BUTTON_PATHS["hotspot_on"] if self.hotspot_active else config.BUTTON_PATHS["hotspot_off"]
        icon = QIcon(path)
        if not icon.isNull():
            self.hotspot_btn.setIcon(icon)
            self.hotspot_btn.setIconSize(QSize(config.STATIC_BUTTON_SIZE, config.STATIC_BUTTON_SIZE))
        self.hotspot_btn.setToolTip("Остановить раздачу" if self.hotspot_active else "Раздать Wi-Fi")

    # ---------- Монтирование ----------
    def mount_cloud_async(self, on_finished=None):
        self.mount_worker = MountWorker(self.mount_point, self.cloud_login, self.cloud_password, self.cloud_url)
        self.mount_dialog = QProgressDialog("Монтирование облака...", "Отмена", 0, 0, self)
        self.mount_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        self.mount_dialog.canceled.connect(self.mount_worker.cancel)
        self.mount_worker.mountFinished.connect(self.mount_dialog.close)
        self.mount_worker.start()
        if on_finished:
            self.mount_worker.mountFinished.connect(on_finished)
        self.mount_dialog.show()

    def on_remount(self):
        def after_mount(success, error_msg):
            if not success:
                if "отменено" in error_msg.lower():
                    self._show_temporary_message(error_msg, False)
                else:
                    self._show_temporary_message(f"Не удалось смонтировать облако: {error_msg}", True, 5000)
                return
            self._show_temporary_message("Облако смонтировано", False, 2000)
            self.module_updater.scan_and_show_updates()
        self.mount_cloud_async(after_mount)

    # ---------- Обновления модулей ----------
    def request_cancel_update(self, idx):
        self.module_updater.request_cancel_update(idx)

    # ---------- Модули ----------
    def populate_modules(self):
        self.module_list.clear()
        for idx, mod in enumerate(self.modules):
            name = mod.get("name", "Неизвестно")
            version = mod.get("version", "?")
            self.module_list.add_row(idx, name, version)
        self.highlight_selected_module()

    def highlight_selected_module(self):
        for idx, (name_cell, ver_cur, ver_new, *_) in enumerate(self.module_list.rows):
            color = Qt.GlobalColor.green if idx == self.selected_module_index else config.TEXT_COLOR
            name_cell.item.setDefaultTextColor(color)
            ver_cur.item.setDefaultTextColor(color)
            ver_new.item.setDefaultTextColor(color)

    # ---------- Wi-Fi сети ----------
    def scan_networks(self, quiet=False):
        if not quiet:
            print("Сканирование сетей...")
        try:
            if not self.wifi.is_wifi_enabled():
                self._show_temporary_message("Wi-Fi выключен. Включите его перед сканированием.", False, 3000)
                return
            self.wifi.force_restart_wifi()
            new_networks = self.wifi.scan_networks()
            self.networks = new_networks
            self.refresh_network_table()
            self.position_static_buttons()
            self.update_wifi_icon()
        except Exception as e:
            self._show_temporary_message(f"Ошибка сканирования: {e}", True, 5000)

    def refresh_network_table(self):
        self.network_list.clear()
        for i, net in enumerate(self.networks):
            self.network_list.add_row(i, net["ssid"])
        self.update_network_colors()

    def update_network_colors(self):
        current_ssid = get_current_ssid()
        for idx, row in enumerate(self.network_list.rows):
            ssid = row.ssid
            if ssid == self.selected_network_ssid:
                self.network_list.set_text_color(idx, Qt.GlobalColor.green)
            else:
                self.network_list.set_text_color(idx, config.TEXT_COLOR)
        self.network_list.set_connected_ssid(current_ssid)

    def on_row_clicked_ssid(self, ssid: str):
        net = next((n for n in self.networks if n["ssid"] == ssid), None)
        if not net:
            return
        if ssid == self.selected_network_ssid:
            return
        self.selected_network_ssid = ssid
        self.update_network_colors()
        self._connect_to_network_by_ssid(ssid)

    def _connect_to_network_by_ssid(self, ssid: str):
        net = next((n for n in self.networks if n.get("ssid") == ssid), None)
        if not net:
            self._show_temporary_message(f"Сеть {ssid} не найдена", True, 3000)
            return
        security = net.get("security", "Открытая")
        if security == "Открытая":
            self._perform_connection(ssid, None)
        else:
            self._show_keyboard_for_password(ssid)

    def _show_keyboard_for_password(self, ssid: str):
        temp_edit = QLineEdit()
        keyboard = VirtualKeyboard(param_name="пароль WiFi", param_value=ssid)
        keyboard.set_external_target(temp_edit)
        keyboard.accepted.connect(lambda password: self._on_password_entered(ssid, password))
        keyboard.rejected.connect(lambda: self._show_temporary_message("Ввод пароля отменён", False, 2000))
        keyboard.show()
        self.password_keyboard = keyboard

    def _on_password_entered(self, ssid: str, password: str):
        if self.password_keyboard:
            self.password_keyboard.close()
            self.password_keyboard = None
        if password:
            self._perform_connection(ssid, password)
        else:
            self._show_temporary_message("Пароль не введён", True, 2000)

    def _perform_connection(self, ssid: str, password: str | None):
        if self.connecting:
            return
        self.connecting = True
        try:
            def show_status(msg):
                self.statusBar().showMessage(msg)
            def show_message(title, msg, warning=False):
                self._show_temporary_message(msg, warning, 4000)
            success = perform_connection(self.wifi, ssid, password, show_status, show_message)
            if success:
                self.network_list.set_connected_ssid(ssid)
                self.update_network_colors()
        except Exception as e:
            self._show_temporary_message(f"Ошибка подключения: {e}", True, 5000)
        finally:
            self.connecting = False

    def deselect_if_not_connected(self):
        if get_current_ssid() != self.selected_network_ssid:
            self.selected_network_ssid = None
            self.update_network_colors()

    # ---------- Панель инструментов ----------
    def _get_button_coords(self, key):
        attr_x = f"BUTTON_{key.upper()}_X"
        attr_y = f"BUTTON_{key.upper()}_Y"
        default_x = getattr(config, "TOOLBAR_START_X", 610)
        default_y = getattr(config, "TOOLBAR_START_Y", 110)
        x = getattr(config, attr_x, None)
        y = getattr(config, attr_y, None)
        if x is None:
            spacing = getattr(config, "TOOLBAR_SPACING", config.STATIC_BUTTON_SIZE)
            order = ["refresh_networks", "hotspot", "wifi", "remount"]
            if key in order:
                idx = order.index(key)
                x = config.TOOLBAR_START_X + idx * spacing
                y = config.TOOLBAR_START_Y
            else:
                x = default_x
                y = default_y
        return x, y

    def init_toolbar(self):
        btn_size = config.STATIC_BUTTON_SIZE
        # Убираем :hover и :pressed фоны
        button_style = f"""
            QPushButton {{
                border: none;
                background: transparent;
                outline: none;
                font-family: "{get_font_family()}";
                font-size: {config.TEXT_FONT_SIZE}px;
            }}
            QPushButton:focus {{
                outline: none;
            }}
        """

        buttons_def = [
            ("refresh_networks", config.BUTTON_PATHS["refresh_networks"], self.on_refresh_networks, "Обновить список сетей"),
            ("hotspot", config.BUTTON_PATHS["hotspot_off"], self.toggle_hotspot, "Раздать Wi-Fi"),
            ("wifi", config.BUTTON_PATHS["wifi_off"], self.toggle_connection, "Включить/Выключить Wi-Fi"),
            ("remount", config.BUTTON_PATHS["remount"], self.on_remount, "Перемонтировать каталог"),
            ("export", config.BUTTON_PATHS["export_off"], lambda: None, "Зарезервировано"),
        ]

        for key, img_path, callback, tooltip in buttons_def:
            btn = QPushButton()
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            icon = QIcon(img_path)
            if not icon.isNull():
                btn.setIcon(icon)
                btn.setIconSize(QSize(btn_size, btn_size))
            else:
                btn.setText(key)
            btn.setFixedSize(btn_size, btn_size)
            btn.setStyleSheet(button_style)
            btn.setToolTip(tooltip)
            btn.clicked.connect(callback)

            btn.setParent(self)
            x, y = self._get_button_coords(key)
            btn.move(x, y)
            btn.raise_()
            self.tool_buttons[key] = btn

            if key == "hotspot":
                self.hotspot_btn = btn
            elif key == "wifi":
                self.wifi_btn = btn

    def create_static_buttons(self):
        btn_size = config.STATIC_BUTTON_SIZE
        exit_btn = QPushButton()
        exit_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        exit_icon = QIcon(config.BUTTON_PATHS["exit"])
        if not exit_icon.isNull():
            exit_btn.setIcon(exit_icon)
            exit_btn.setIconSize(QSize(btn_size, btn_size))
        else:
            exit_btn.setText("✕")
        exit_btn.setFixedSize(btn_size, btn_size)
        # Убираем :hover и :pressed фоны
        exit_btn.setStyleSheet(f"""
            QPushButton {{
                border: none;
                background: transparent;
                outline: none;
                font-family: "{get_font_family()}";
                font-size: {config.TEXT_FONT_SIZE}px;
            }}
            QPushButton:focus {{
                outline: none;
            }}
        """)
        exit_btn.setToolTip("Завершить программу")
        exit_btn.clicked.connect(self.close)

        exit_btn.setParent(self)
        self.exit_btn_proxy = exit_btn
        self._exit_fixed_coords = (getattr(config, "BUTTON_EXIT_X", None) is not None and
                                   getattr(config, "BUTTON_EXIT_Y", None) is not None)
        self.position_static_buttons()
        exit_btn.raise_()

    def position_static_buttons(self):
        w = self.width()
        h = self.height()
        btn_size = config.STATIC_BUTTON_SIZE
        if self._exit_fixed_coords:
            x = config.BUTTON_EXIT_X
            y = config.BUTTON_EXIT_Y
        else:
            margin = config.EXIT_BUTTON_MARGIN
            x = w - btn_size - margin
            y = h - btn_size - margin
        self.exit_btn_proxy.move(x, y)
        self.exit_btn_proxy.raise_()

    # ---------- Раздача Wi-Fi ----------
    def _sanitize_ssid(self, raw_ssid):
        if not raw_ssid:
            return "Device_0000"
        cleaned = re.sub(r'[^a-zA-Z0-9_-]', '-', raw_ssid)
        cleaned = re.sub(r'-+', '-', cleaned)
        cleaned = cleaned.strip('-')
        if len(cleaned) > 32:
            cleaned = cleaned[:32]
        if not cleaned:
            return "Device_0000"
        return cleaned

    def toggle_hotspot(self):
        if self.hotspot_active:
            try:
                self.hotspot_manager.stop_hotspot()
            except Exception as e:
                self._show_temporary_message(f"Ошибка остановки раздачи: {e}", True, 5000)
                return
            self.hotspot_active = False
            self.hotspot_info_timer.stop()
            self._show_temporary_message("Раздача Wi-Fi остановлена", False, 3000)
            self.update_hotspot_icon()
        else:
            raw_ssid = config.HOTSPOT_SSID_TEMPLATE.format(device_name=self.device_name, serial=self.serial)
            ssid = self._sanitize_ssid(raw_ssid)
            password = config.HOTSPOT_DEFAULT_PASSWORD
            if ssid != raw_ssid:
                print(f"[Hotspot] SSID был изменён для совместимости: {raw_ssid} -> {ssid}")

            try:
                self.hotspot_manager.start_hotspot(ssid, password)
                self.hotspot_active = True
                self.current_ssid = ssid
                self.current_password = password
                self.update_hotspot_icon()
                self._show_permanent_message(f"Раздача Wi-Fi: {ssid} | Пароль: {password} | Подключено: 0")
                self.hotspot_info_timer.start(3000)
                self._update_hotspot_info()
            except Exception as e:
                self._show_temporary_message(f"Не удалось запустить раздачу: {e}", True, 5000)

    def _update_hotspot_info(self):
        if not self.hotspot_active:
            return
        try:
            clients = self.hotspot_manager.get_clients()
            count = len(clients)
            text = f"Раздача Wi-Fi: {self.current_ssid} | Пароль: {self.current_password} | Подключено: {count}"
            self._show_permanent_message(text, False)
        except Exception as e:
            print(f"[Hotspot] Ошибка обновления информации: {e}")

    # ---------- Слайдер Wi-Fi ----------
    def toggle_connection(self):
        if self.connecting:
            return
        self.connecting = True
        try:
            if self.wifi.is_wifi_enabled():
                self.wifi.disable_wifi()
                self._show_temporary_message("Wi-Fi выключен", False, 2000)
                self.networks = []
                self.network_list.clear()
                self.selected_network_ssid = None
                self.network_list.set_connected_ssid(None)
                self.update_network_colors()
            else:
                self.wifi.enable_wifi()
                self._show_temporary_message("Wi-Fi включён", False, 2000)
                self.scan_networks()
        except Exception as e:
            self._show_temporary_message(f"Ошибка переключения Wi-Fi: {e}", True, 4000)
        finally:
            self.connecting = False
            self.update_wifi_icon()

    # ---------- Статические методы ----------
    def _sanitize_name(self, name, default):
        if not name or not name.strip():
            return default
        name = name.strip()
        sanitized = re.sub(r'[^a-zA-Z0-9_-]', '-', name)
        sanitized = re.sub(r'-+', '-', sanitized)
        sanitized = sanitized.strip('-')
        if not sanitized:
            return default
        return sanitized

    def show_firmware_version(self):
        v = self.wifi.get_firmware_version()
        self.statusBar().showMessage(f"Версия прошивки: {v}")

    def start_status_timer(self):
        self.status_timer = QTimer()
        self.status_timer.timeout.connect(self.update_status)
        self.status_timer.start(5000)

    def update_status(self):
        pass

    def on_refresh_networks(self):
        if self.wifi.is_wifi_enabled():
            self.scan_networks()
        else:
            self._show_temporary_message("Wi-Fi выключен. Включите его перед сканированием.", False, 3000)

    def closeEvent(self, event):
        if self.hotspot_active:
            reply = QMessageBox.question(
                self, "Подтверждение",
                "Раздача Wi-Fi активна. Остановить и закрыть?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.No:
                event.ignore()
                return

        for idx, process in list(self.module_updater.update_processes.items()):
            if process.state() == QProcess.ProcessState.Running:
                process.terminate()
                process.waitForFinished(3000)
                process.kill()
            temp_dir = self.module_updater.temp_dirs.pop(idx, None)
            if temp_dir and os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)
        self.module_updater.update_processes.clear()
        for timer in self.module_updater.progress_timers.values():
            timer.stop()
        self.module_updater.progress_timers.clear()

        if hasattr(self, 'connection_timer'):
            self.connection_timer.stop()

        if self.password_keyboard:
            try:
                self.password_keyboard.close()
            except Exception as e:
                print(f"[closeEvent] Ошибка при закрытии клавиатуры: {e}")

        if self.hotspot_active:
            try:
                self.hotspot_manager.stop_hotspot()
            except Exception as e:
                print(f"[closeEvent] Ошибка при остановке хотспота: {e}")

        event.accept()