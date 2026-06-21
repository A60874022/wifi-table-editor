# base_network_manager.py
import subprocess
import time

class NetworkManagerError(Exception):
    pass

class NetworkManagerBase:
    def __init__(self, interface='wlan0'):
        self.interface = interface

    def _run(self, cmd, check=True, timeout=15):
        full_cmd = ['sudo'] + cmd if not cmd[0] == 'sudo' else cmd
        try:
            res = subprocess.run(full_cmd, capture_output=True, text=True,
                                 check=check, timeout=timeout)
            return res
        except subprocess.CalledProcessError as e:
            raise NetworkManagerError(e.stderr.strip()) from e
        except subprocess.TimeoutExpired as e:
            raise NetworkManagerError(f"Таймаут: {' '.join(full_cmd)}")

    def enable_interface(self):
        self._run(['ip', 'link', 'set', self.interface, 'up'])

    def disable_interface(self):
        self._run(['ip', 'link', 'set', self.interface, 'down'])

    def _remove_connections_by_pattern(self, pattern, type_filter=None):
        try:
            res = subprocess.run(['nmcli', '-t', '-f', 'NAME,TYPE', 'con', 'show'],
                                 capture_output=True, text=True, timeout=10)
            for line in res.stdout.strip().split('\n'):
                if ':' in line:
                    name, con_type = line.split(':', 1)
                    if pattern in name.lower():
                        if type_filter is None or con_type.startswith(type_filter):
                            self._run(['nmcli', 'con', 'delete', name], check=False, timeout=10)
                            time.sleep(0.2)
        except Exception as e:
            print(f"[NetworkManagerBase] Ошибка при удалении соединений: {e}")