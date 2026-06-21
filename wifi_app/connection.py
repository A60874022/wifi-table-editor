# wifi_app/connection.py
from __future__ import annotations

import subprocess
from typing import Callable

from wifi_manager import WiFiManager, WiFiManagerError


def get_current_ssid(interface: str = "wlan0") -> str | None:
    try:
        res = subprocess.run(
            ["iwgetid", "-r"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode == 0:
            ssid = res.stdout.strip()
            return ssid or None
    except Exception:
        pass
    return None


def perform_connection(
    wifi: WiFiManager,
    ssid: str,
    password: str | None,
    show_status: Callable[[str], None],
    show_message: Callable[[str, str, bool], None],
) -> bool:
    print(f"[CONN] Подключение к {ssid}, пароль={'***' if password else None}", flush=True)
    show_status("Подключение...")
    try:
        wifi.connect_to_network(ssid, password)
        show_message("Успех", f"Подключение к {ssid} выполнено", False)
        return True
    except WiFiManagerError as e:
        error_str = str(e).lower()
        auth_words = ["secrets", "password", "invalid", "authentication", "key", "preshared"]
        if any(word in error_str for word in auth_words):
            show_message("Неверный пароль", "Пароль неверный. Проверьте правильность и попробуйте снова.", True)
        else:
            show_message("Ошибка подключения", f"Не удалось подключиться:\n{e}", True)
        return False
    finally:
        try:
            show_status(f"Версия прошивки: {wifi.get_firmware_version()}")
        except Exception:
            pass