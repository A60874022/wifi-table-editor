# ui/mount_worker.py
import os
import time
from pathlib import Path
from PyQt6.QtCore import QThread, QProcess, pyqtSignal


class MountWorker(QThread):
    mountFinished = pyqtSignal(bool, str)

    def __init__(self, mount_point, cloud_login, cloud_password, cloud_url, timeout_seconds=45):
        super().__init__()
        self.mount_point = mount_point
        self.cloud_login = cloud_login
        self.cloud_password = cloud_password
        self.cloud_url = cloud_url
        self.timeout_seconds = timeout_seconds
        self._is_canceled = False
        self.process = None

    def cancel(self):
        self._is_canceled = True
        self._stop_process()

    def _stop_process(self):
        try:
            if self.process and self.process.state() == QProcess.ProcessState.Running:
                self.process.terminate()
                if not self.process.waitForFinished(1500):
                    self.process.kill()
                    self.process.waitForFinished(1500)
        except Exception:
            pass

    def _check_davfs_installed(self):
        import subprocess
        try:
            result = subprocess.run(['which', 'mount.davfs'], capture_output=True, text=True, timeout=5)
            if result.returncode == 0 and result.stdout.strip():
                return True
        except Exception:
            pass
        try:
            result = subprocess.run(['mount.davfs', '--version'], capture_output=True, text=True, timeout=5)
            return result.returncode == 0
        except Exception:
            return False

    def _read_output(self):
        stdout = ""
        stderr = ""
        try:
            if self.process:
                stdout = bytes(self.process.readAllStandardOutput()).decode(errors="ignore").strip()
                stderr = bytes(self.process.readAllStandardError()).decode(errors="ignore").strip()
        except Exception:
            pass
        return stdout, stderr

    def run(self):
        if not self._check_davfs_installed():
            self.mountFinished.emit(False, "Пакет davfs2 не установлен.\nУстановите: sudo apt install davfs2")
            return

        try:
            Path(self.mount_point).mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.mountFinished.emit(False, f"Не удалось создать точку монтирования: {e}")
            return

        if os.path.ismount(self.mount_point):
            self.mountFinished.emit(True, "")
            return

        try:
            QProcess.execute("umount", [self.mount_point])
        except Exception:
            pass

        pid_file = f"/var/run/mount.davfs/{self.mount_point.replace('/', '-')}.pid"
        try:
            QProcess.execute("/bin/bash", ["-c", f"rm -f {pid_file}"])
        except Exception:
            pass

        self.process = QProcess()
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self.process.start("mount", ["-t", "davfs", self.cloud_url, self.mount_point])

        if not self.process.waitForStarted(5000):
            stdout, stderr = self._read_output()
            msg = stderr or stdout or "Не удалось запустить процесс монтирования."
            self.mountFinished.emit(False, msg)
            return

        try:
            payload = f"{self.cloud_login}\n{self.cloud_password}\ny\n".encode("utf-8", errors="ignore")
            self.process.write(payload)
            self.process.closeWriteChannel()
        except Exception as e:
            self._stop_process()
            self.mountFinished.emit(False, f"Не удалось передать учётные данные: {e}")
            return

        start_time = time.monotonic()

        while self.process.state() == QProcess.ProcessState.Running:
            if self._is_canceled:
                self._stop_process()
                self.mountFinished.emit(False, "Монтирование отменено пользователем.")
                return

            if (time.monotonic() - start_time) > self.timeout_seconds:
                self._stop_process()
                stdout, stderr = self._read_output()
                msg = stderr or stdout or "Превышено время ожидания монтирования."
                self.mountFinished.emit(False, msg)
                return

            self.process.waitForFinished(200)

        exit_code = self.process.exitCode()
        stdout, stderr = self._read_output()

        if exit_code == 0 and os.path.ismount(self.mount_point):
            self.mountFinished.emit(True, "")
            return

        error_text = stderr or stdout or f"Ошибка монтирования (код {exit_code})."
        self.mountFinished.emit(False, error_text)