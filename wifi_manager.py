# wifi_manager.py
import subprocess
import time
from base_network_manager import NetworkManagerBase, NetworkManagerError


class WiFiManager(NetworkManagerBase):
    def __init__(self, interface='wlan0'):
        super().__init__(interface)

    def enable_wifi(self):
        self._run(['nmcli', 'radio', 'wifi', 'on'])
        self.enable_interface()

    def disable_wifi(self):
        self._run(['nmcli', 'radio', 'wifi', 'off'])
        self.disable_interface()

    def is_wifi_enabled(self):
        res = subprocess.run(['nmcli', 'radio', 'wifi'], capture_output=True, text=True)
        return res.stdout.strip() == 'enabled'

    def force_restart_wifi(self):
        self.disable_wifi()
        time.sleep(1)
        self.enable_wifi()
        time.sleep(2)

    def scan_networks(self):
        print("[WiFiManager] Сканирование сетей...")
        if not self.is_wifi_enabled():
            self.enable_wifi()
            time.sleep(1)
        self._run(['nmcli', 'device', 'wifi', 'rescan'])
        time.sleep(2)
        result = self._run(['nmcli', '-t', '-f', 'SSID,BSSID,SIGNAL,SECURITY', 'device', 'wifi', 'list'])
        networks = []
        for line in result.stdout.strip().split('\n'):
            if not line:
                continue
            parts = line.split(':')
            if len(parts) >= 4:
                ssid = parts[0]
                bssid = parts[1]
                signal = int(parts[2]) if parts[2].isdigit() else 0
                security = parts[3] if parts[3] else 'Открытая'
                if ssid and ssid != '--':
                    networks.append({
                        'ssid': ssid,
                        'bssid': bssid,
                        'signal': signal,
                        'security': security
                    })
        print(f"[WiFiManager] Найдено сетей: {len(networks)}")
        return networks

    def get_current_connection(self):
        result = self._run(['nmcli', '-t', '-f', 'NAME,DEVICE', 'con', 'show', '--active'])
        for line in result.stdout.strip().split('\n'):
            if line and self.interface in line.split(':')[1]:
                return line.split(':')[0]
        return None

    def delete_all_wifi_connections(self):
        self._remove_connections_by_pattern('', '802-11-wireless')

    def connect_to_network(self, ssid, password=None):
        print(f"[WiFiManager] Подключение к {ssid}")
        if not self.is_wifi_enabled():
            self.enable_wifi()
            time.sleep(1)
        self.enable_interface()

        try:
            self._run(['nmcli', 'device', 'disconnect', self.interface], check=False)
        except Exception:
            pass

        try:
            res = subprocess.run(['nmcli', '-t', '-f', 'NAME,TYPE', 'con', 'show'],
                                 capture_output=True, text=True)
            for line in res.stdout.strip().split('\n'):
                if ':' in line:
                    name, con_type = line.split(':', 1)
                    if con_type.startswith('802-11-wireless') and name == ssid:
                        self._run(['nmcli', 'con', 'delete', name], check=False)
        except Exception as e:
            print(f"[WiFiManager] Ошибка удаления старого профиля: {e}")

        if password:
            security = 'wpa-psk'
            cmd = [
                'nmcli', 'con', 'add',
                'type', 'wifi',
                'con-name', ssid,
                'connection.interface-name', self.interface,
                '802-11-wireless.ssid', ssid,
                '802-11-wireless-security.key-mgmt', security,
                '802-11-wireless-security.psk', password
            ]
        else:
            cmd = [
                'nmcli', 'con', 'add',
                'type', 'wifi',
                'con-name', ssid,
                'connection.interface-name', self.interface,
                '802-11-wireless.ssid', ssid
            ]

        self._run(cmd)

        try:
            self._run(['nmcli', 'con', 'up', ssid, 'ifname', self.interface])
            time.sleep(2)
        except NetworkManagerError as e:
            self._run(['nmcli', 'con', 'delete', ssid], check=False)
            raise e

    def disconnect_current(self):
        self._run(['nmcli', 'device', 'disconnect', self.interface])

    def get_firmware_version(self):
        try:
            uname = subprocess.run(['uname', '-a'], capture_output=True, text=True).stdout.strip()
            with open('/etc/os-release', 'r') as f:
                for line in f:
                    if line.startswith('PRETTY_NAME='):
                        os_name = line.split('=')[1].strip().strip('"')
                        return f"{os_name} | {uname.split()[2]}"
            return uname.split()[2]
        except Exception as e:
            print(f"[WiFiManager] Ошибка получения версии: {e}")
            return "Неизвестно"


WiFiManagerError = NetworkManagerError