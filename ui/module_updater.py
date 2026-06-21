# ui/module_updater.py
import os
import re
import shutil
import hashlib
from PyQt6.QtCore import QObject, QTimer, QProcess, pyqtSignal, QThread
from PyQt6.QtGui import QPixmap
import config
from ui.module_list import ModuleListView


class CopyWorker(QThread):
    progress = pyqtSignal(int)
    finished = pyqtSignal(bool, str)

    def __init__(self, source_path, temp_dir, module_name, new_version):
        super().__init__()
        self.source_path = source_path
        self.temp_dir = temp_dir
        self.module_name = module_name
        self.new_version = new_version
        self._is_canceled = False

    def cancel(self):
        self._is_canceled = True

    def run(self):
        all_files = []
        for root, _, files in os.walk(self.source_path):
            for f in files:
                full_path = os.path.join(root, f)
                rel_path = os.path.relpath(full_path, self.source_path)
                all_files.append((full_path, rel_path))

        total = len(all_files)
        if total == 0:
            self.finished.emit(False, "Нет файлов для обновления")
            return

        for i, (src, rel) in enumerate(all_files):
            if self._is_canceled:
                self.finished.emit(False, "Копирование отменено")
                return
            dst = os.path.join(self.temp_dir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                shutil.copy2(src, dst)
            except Exception as e:
                self.finished.emit(False, f"Ошибка копирования {rel}: {e}")
                return
            self.progress.emit(int((i + 1) / total * 100))
        self.finished.emit(True, "")


class ModuleUpdaterSignals(QObject):
    show_temporary_message = pyqtSignal(str, bool, int)
    update_check_button_state = pyqtSignal(bool)


class ModuleUpdater:
    def __init__(self, parent_window, module_list: ModuleListView, temp_dir, mount_point):
        self.parent = parent_window
        self.module_list = module_list
        self.temp_dir = temp_dir
        self.mount_point = mount_point

        self.updates_info = {}
        self.update_processes = {}
        self.progress_timers = {}
        self.cancel_requests = set()
        self.temp_dirs = {}
        self.updating_modules = set()
        self.global_update_lock = False
        self.copy_worker = None

        self.signals = ModuleUpdaterSignals()
        self.signals.show_temporary_message.connect(parent_window._show_temporary_message)

    def is_updating(self) -> bool:
        return self.global_update_lock

    def scan_and_show_updates(self):
        if self.global_update_lock:
            self.signals.show_temporary_message.emit("Сначала дождитесь завершения обновлений.", False, 2000)
            return

        for idx in list(self.module_list.widgets.keys()):
            self.module_list.remove_widget(idx)
        self.updates_info.clear()

        updates_found = False
        for idx, mod in enumerate(self.parent.modules):
            name = mod['name']
            current_version = mod['version']
            module_path = os.path.join(self.mount_point, mod['path'])
            if not os.path.isdir(module_path):
                continue

            versions = []
            for entry in os.listdir(module_path):
                full = os.path.join(module_path, entry)
                if os.path.isdir(full) and re.match(r'^\d+(\.\d+)*$', entry):
                    versions.append(entry)
            if not versions:
                continue

            versions.sort(key=self._parse_version)
            latest = versions[-1]

            if self._parse_version(latest) > self._parse_version(current_version):
                updates_found = True
                self.updates_info[name] = (latest, os.path.join(module_path, latest))

                self.module_list.set_current_version(idx, f"v{current_version}")
                self.module_list.set_new_version(idx, f"v{latest}")

                if idx not in self.updating_modules:
                    self.module_list.create_update_button(idx, name, lambda n=name: self.start_update(n))

        if not updates_found:
            self.signals.show_temporary_message.emit("Нет доступных обновлений модулей.", False, 2000)

    def start_update(self, module_name: str):
        if self.global_update_lock:
            self.signals.show_temporary_message.emit("Не завершена установка предыдущего модуля", False, 3000)
            return

        if module_name not in self.updates_info:
            return

        idx = self._find_module_index(module_name)
        if idx is None or idx in self.updating_modules:
            self.signals.show_temporary_message.emit("Обновление этого модуля уже запущено.", False, 2000)
            return

        self.global_update_lock = True
        self.updating_modules.add(idx)
        self.signals.update_check_button_state.emit(False)

        new_version, source_path = self.updates_info[module_name]

        # Создаём прогресс-бар (первая подложка — progress_bg)
        progress_widget = self.module_list.show_progress_bar(idx)

        # Фаза 1: копирование
        temp_dir = os.path.join(self.temp_dir, f"{module_name}_{new_version}")
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
        os.makedirs(temp_dir, exist_ok=True)
        self.temp_dirs[idx] = temp_dir

        self.copy_worker = CopyWorker(source_path, temp_dir, module_name, new_version)
        self.copy_worker.progress.connect(progress_widget.setValue)
        self.copy_worker.finished.connect(lambda success, msg: self._on_copy_finished(idx, module_name, new_version, temp_dir, progress_widget, success, msg))
        self.copy_worker.start()

    def _on_copy_finished(self, idx, module_name, new_version, temp_dir, progress_widget, success, error_msg):
        if not success:
            self._finalize_with_error(idx, error_msg, restore_button=True)
            return

        if not self._verify_checksums(temp_dir):
            self._finalize_with_error(idx, "Ошибка проверки контрольных сумм", restore_button=True)
            return

        # Замена подложки на вторую (прогресс установки)
        download_bg_path = config.BUTTON_PATHS.get("progress_bg_download", "")
        if download_bg_path and os.path.exists(download_bg_path):
            pixmap = QPixmap(download_bg_path)
            if not pixmap.isNull():
                progress_widget.setPixmap(pixmap)

        progress_widget.reset()
        print(f"[update] Фаза 2: запуск скрипта для {module_name}")

        script = None
        for script_name in ["update.sh", "updater.sh", "update.py", "updater.py"]:
            path = os.path.join(temp_dir, script_name)
            if os.path.isfile(path):
                script = path
                break

        if not script:
            self._finalize_with_error(idx, f"Скрипт обновления не найден в {temp_dir}", restore_button=True)
            return

        if script.endswith(".sh"):
            os.chmod(script, 0o755)

        process = QProcess()
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        process.readyReadStandardOutput.connect(lambda: self._on_update_output(idx, progress_widget))
        process.errorOccurred.connect(lambda err: self._on_update_error(idx, err))
        process.finished.connect(lambda code, status: self._on_update_finished(code, status, idx, progress_widget))

        self.update_processes[idx] = process

        args = [module_name, new_version, temp_dir]
        if script.endswith(".py"):
            process.start("python3", [script] + args)
        else:
            process.start("/bin/bash", [script] + args)

        if not process.waitForStarted(5000):
            self._finalize_with_error(idx, "Не удалось запустить процесс обновления", restore_button=True)
            return

        timer = QTimer()
        timer.timeout.connect(lambda: self._fake_progress(progress_widget))
        timer.start(1000)
        self.progress_timers[idx] = timer

    def _on_update_output(self, idx, progress_widget):
        process = self.update_processes.get(idx)
        if not process:
            return
        data = bytes(process.readAllStandardOutput()).decode(errors="ignore")
        if not data:
            return
        match = re.search(r'(\d+)/(\d+)', data)
        if match:
            cur, total = int(match.group(1)), int(match.group(2))
            if total > 0:
                progress_widget.setValue(int(cur / total * 100))
        else:
            match_percent = re.search(r'(\d+)%', data)
            if match_percent:
                progress_widget.setValue(int(match_percent.group(1)))

    def _on_update_error(self, idx, error):
        if idx in self.cancel_requests:
            return
        print(f"[update] Ошибка процесса: {error}")

    def _fake_progress(self, progress_widget):
        if progress_widget._value < 90:
            progress_widget.setValue(progress_widget._value + 5)

    def _on_update_finished(self, exit_code, exit_status, idx, progress_widget):
        was_canceled = idx in self.cancel_requests
        self.cancel_requests.discard(idx)

        timer = self.progress_timers.pop(idx, None)
        if timer:
            timer.stop()

        process = self.update_processes.pop(idx, None)
        if process and process.state() == QProcess.ProcessState.Running:
            process.terminate()

        module_name = self._get_module_name(idx)
        if not module_name:
            self._finalize_with_error(idx, "Ошибка идентификации модуля", restore_button=False)
            return

        if was_canceled:
            self._restore_version_display(idx, module_name)
            self._cleanup_update(idx, restore_button=True)
            self.signals.show_temporary_message.emit(f"Обновление {module_name} отменено.", False, 3000)
            self.global_update_lock = False
            self.updating_modules.discard(idx)
            self.signals.update_check_button_state.emit(True)
            return

        new_version = self._get_new_version(idx)
        if exit_code == 0:
            for mod in self.parent.modules:
                if mod['name'] == module_name:
                    mod['version'] = new_version
                    break
            self.module_list.set_current_version(idx, f"v{new_version}")
            self.module_list.clear_new_version(idx)
            self.updates_info.pop(module_name, None)
            self.signals.show_temporary_message.emit(f"Модуль {module_name} обновлён до v{new_version}.", False, 3000)
            self._cleanup_update(idx, restore_button=False)
        else:
            self._restore_version_display(idx, module_name)
            stderr = process.readAllStandardError().data().decode() if process else ""
            error_msg = stderr if stderr else f"Ошибка обновления (код {exit_code})"
            self.signals.show_temporary_message.emit(f"Ошибка обновления {module_name}: {error_msg}", True, 5000)
            self._cleanup_update(idx, restore_button=True)

        self.global_update_lock = False
        self.updating_modules.discard(idx)
        self.signals.update_check_button_state.emit(True)

    def request_cancel_update(self, idx: int):
        if idx not in self.updating_modules:
            return
        self.cancel_requests.add(idx)
        if self.copy_worker and self.copy_worker.isRunning():
            self.copy_worker.cancel()
            self.copy_worker.wait(1000)
        process = self.update_processes.get(idx)
        if process and process.state() == QProcess.ProcessState.Running:
            process.terminate()
            QTimer.singleShot(2000, lambda: self._force_kill(idx))
        timer = self.progress_timers.get(idx)
        if timer:
            timer.stop()
        self.signals.show_temporary_message.emit("Отмена обновления...", False, 2000)

    def _force_kill(self, idx):
        process = self.update_processes.get(idx)
        if process and process.state() == QProcess.ProcessState.Running:
            try:
                process.kill()
            except Exception:
                pass

    def _finalize_with_error(self, idx: int, error_msg: str, restore_button=False):
        self.signals.show_temporary_message.emit(error_msg, True, 5000)
        self._cleanup_update(idx, restore_button=restore_button)
        self.global_update_lock = False
        self.updating_modules.discard(idx)
        self.signals.update_check_button_state.emit(True)

    def _cleanup_update(self, idx: int, restore_button=False):
        self.module_list.remove_widget(idx)
        temp_dir = self.temp_dirs.pop(idx, None)
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)

        if restore_button:
            module_name = self._get_module_name(idx)
            if module_name and module_name in self.updates_info:
                self.module_list.create_update_button(idx, module_name, lambda n=module_name: self.start_update(n))

    def _restore_version_display(self, idx, module_name):
        current_ver = next((m['version'] for m in self.parent.modules if m['name'] == module_name), None)
        if current_ver:
            self.module_list.set_current_version(idx, f"v{current_ver}")
            self.module_list.clear_new_version(idx)

    def _verify_checksums(self, directory):
        checksums_file = os.path.join(directory, "checksums.txt")
        if not os.path.exists(checksums_file):
            return True
        expected = {}
        with open(checksums_file, 'r') as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) >= 2:
                    filename = parts[1].lstrip('*')
                    expected[filename] = parts[0]
        for filename, expected_md5 in expected.items():
            file_path = os.path.join(directory, filename)
            if not os.path.exists(file_path):
                self.signals.show_temporary_message.emit(f"Файл {filename} отсутствует", True, 5000)
                return False
            actual = self._compute_md5(file_path)
            if actual != expected_md5:
                self.signals.show_temporary_message.emit(f"Контрольная сумма не совпадает для {filename}", True, 5000)
                return False
        return True

    def _compute_md5(self, file_path):
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()

    def _parse_version(self, v):
        if not v:
            return [0]
        return [int(x) for x in v.split('.')]

    def _find_module_index(self, module_name):
        for i, m in enumerate(self.parent.modules):
            if m['name'] == module_name:
                return i
        return None

    def _get_module_name(self, idx):
        if idx < len(self.parent.modules):
            return self.parent.modules[idx]['name']
        return None

    def _get_new_version(self, idx):
        module_name = self._get_module_name(idx)
        if module_name and module_name in self.updates_info:
            return self.updates_info[module_name][0]
        return "?"