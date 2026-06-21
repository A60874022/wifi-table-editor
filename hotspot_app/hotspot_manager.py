# hotspot_app/hotspot_manager.py
import subprocess
import time
import re
from base_network_manager import NetworkManagerBase, NetworkManagerError


class HotspotManager(NetworkManagerBase):
    def __init__(self, interface='wlan0'):
        super().__init__(interface)

    def _unblock_wifi(self):
        """Снимает программную блокировку Wi‑Fi (rfkill)."""
        try:
            subprocess.run(['sudo', 'rfkill', 'unblock', 'wifi'], check=True, timeout=5)
        except Exception as e:
            print(f"[HotspotManager] Не удалось разблокировать rfkill: {e}")

    def _is_wifi_blocked(self):
        """Проверяет, заблокирован ли Wi‑Fi через rfkill."""
        try:
            result = subprocess.run(['rfkill', 'list'], capture_output=True, text=True, timeout=5)
            for line in result.stdout.split('\n'):
                if 'wlan' in line and 'Soft blocked: yes' in line:
                    return True
            return False
        except Exception:
            return False

    def start_hotspot(self, ssid, password=None):
        print(f"[HotspotManager] Запуск точки доступа: {ssid}")
        self._validate_ssid(ssid)

        # Принудительно разблокируем радио
        self._unblock_wifi()
        if self._is_wifi_blocked():
            raise NetworkManagerError("Wi‑Fi заблокирован (rfkill). Попробуйте выполнить вручную: sudo rfkill unblock wifi")

        # Включаем радио через nmcli
        self._run(['nmcli', 'radio', 'wifi', 'on'])

        # Удаляем старые hotspot-профили
        self._remove_all_hotspots()
        self.enable_interface()
        try:
            self._run(['nmcli', 'device', 'disconnect', self.interface], check=False)
        except Exception:
            pass
        time.sleep(1)

        cmd = ['nmcli', 'device', 'wifi', 'hotspot',
               'ifname', self.interface, 'ssid', ssid]
        if password:
            cmd += ['password', password]

        for attempt in range(3):
            try:
                self._run(cmd)
                break
            except NetworkManagerError as e:
                if attempt == 2:
                    raise NetworkManagerError(f"Не удалось создать точку доступа: {e}")
                time.sleep(2)
        time.sleep(2)

    def stop_hotspot(self):
        print("[HotspotManager] Остановка точки доступа")
        try:
            res = subprocess.run(['nmcli', '-t', '-f', 'NAME,DEVICE,TYPE', 'con', 'show', '--active'],
                                 capture_output=True, text=True, timeout=10)
            for line in res.stdout.strip().split('\n'):
                if line and self.interface in line:
                    parts = line.split(':')
                    if len(parts) >= 2:
                        con_name = parts[0]
                        if 'hotspot' in con_name.lower():
                            self._run(['nmcli', 'con', 'down', con_name], check=False)
                            time.sleep(1)
        except Exception as e:
            print(f"[HotspotManager] Ошибка при поиске активного hotspot: {e}")

        try:
            self._run(['nmcli', 'device', 'disconnect', self.interface], check=False)
        except Exception:
            pass
        time.sleep(1)
        self._remove_all_hotspots()

    def _remove_all_hotspots(self):
        self._remove_connections_by_pattern('hotspot')

    def _validate_ssid(self, ssid):
        if not ssid:
            raise NetworkManagerError("SSID не может быть пустым")
        if len(ssid) > 32:
            raise NetworkManagerError(f"SSID слишком длинный (максимум 32 символа): {len(ssid)}")
        if not re.match(r'^[a-zA-Z0-9 _-]+$', ssid):
            raise NetworkManagerError(f"SSID содержит недопустимые символы. Разрешены: a-z, A-Z, 0-9, пробел, _, -")
        return ssid

    def _get_hostname_from_mac(self, mac):
        """Попытаться получить имя устройства по MAC из ARP-таблицы или dnsmasq.leases."""
        try:
            arp = subprocess.run(['arp', '-a'], capture_output=True, text=True, timeout=5)
            for line in arp.stdout.split('\n'):
                if mac.upper() in line.upper():
                    match = re.search(r'^([^\s]+)\s+\(', line)
                    if match:
                        return match.group(1)
        except Exception as e:
            print(f"[HotspotManager] Ошибка arp: {e}")

        try:
            with open('/var/lib/misc/dnsmasq.leases', 'r') as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 4 and parts[1].upper() == mac.upper():
                        return parts[3]
        except Exception as e:
            print(f"[HotspotManager] Ошибка чтения dnsmasq.leases: {e}")
        return None

    def get_clients(self):
        try:
            res = self._run(['iw', 'dev', self.interface, 'station', 'dump'])
            clients = []
            current = {}
            for line in res.stdout.split('\n'):
                line = line.strip()
                if line.startswith('Station'):
                    if current:
                        clients.append(current)
                    mac = line.split()[1]
                    current = {'mac': mac}
                elif '=' in line:
                    key, val = line.split('=', 1)
                    current[key.strip()] = val.strip()
            if current:
                clients.append(current)

            for client in clients:
                mac = client.get('mac')
                if mac:
                    name = self._get_hostname_from_mac(mac)
                    client['name'] = name if name else "Неизвестно"
            return clients
        except NetworkManagerError as e:
            print(f"[HotspotManager] Ошибка получения клиентов: {e}")
            return []


HotspotManagerError = NetworkManagerError