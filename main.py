"""
Точка входа в приложение.
Принимает параметры из командной строки и запускает главное окно.
"""

import sys
import json
import argparse
from PyQt6.QtWidgets import QApplication
from ui.main_window import WiFiTableApp
import config


def parse_args():
    parser = argparse.ArgumentParser(description="Wi-Fi и модули управления")
    parser.add_argument("--device-name", default="MyDevice", help="Имя устройства (для раздачи Wi-Fi), по умолчанию MyDevice")
    parser.add_argument("--serial", default="0000", help="Серийный номер, по умолчанию 0000")
    parser.add_argument("--modules", default="[]", help="JSON-строка со списком модулей: [{\"name\":...,\"version\":...,\"path\":...}], по умолчанию пустой список")
    parser.add_argument("--cloud-login", default="", help="Логин для облака")
    parser.add_argument("--cloud-password", default="", help="Пароль для облака")
    parser.add_argument("--cloud-url", default=config.CLOUD_URL, help=f"URL облака (WebDAV), по умолчанию {config.CLOUD_URL}")
    parser.add_argument("--temp-dir", default="/tmp/update", help="Временная папка")
    parser.add_argument("--mount-point", default="/mnt/cloud", help="Точка монтирования облака")
    return parser.parse_args()


def main():
    args = parse_args()

    modules = []
    if args.modules and args.modules.strip():
        try:
            modules = json.loads(args.modules)
            if not isinstance(modules, list):
                raise ValueError("modules must be a list")
        except Exception as e:
            print(f"Ошибка парсинга modules: {e}", file=sys.stderr)
            modules = []

    app = QApplication(sys.argv)
    window = WiFiTableApp(
        device_name=args.device_name,
        serial=args.serial,
        modules=modules,
        cloud_login=args.cloud_login,
        cloud_password=args.cloud_password,
        cloud_url=args.cloud_url,
        temp_dir=args.temp_dir,
        mount_point=args.mount_point,
    )
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()