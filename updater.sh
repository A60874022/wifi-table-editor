#!/bin/bash

REMOTE_DIR="/home/anton/nextcloud_update"   # куда смонтировано облако
APP_DIR="/home/anton/Documents/panel/wifi_table_editor"  # рабочая папка приложения
BACKUP_DIR="/home/anton/Documents/panel/backup_$(date +%Y%m%d_%H%M%S)"

echo "=== Запуск обновления $(date) ==="

# Проверяем, примонтирована ли папка
if ! mount | grep -q "$REMOTE_DIR"; then
    echo "ОШИБКА: Облачная папка не примонтирована!"
    exit 1
fi

# Резервное копирование текущей версии
echo "Создаю резервную копию..."
mkdir -p "$BACKUP_DIR"
cp -r "$APP_DIR"/* "$BACKUP_DIR/" 2>/dev/null

# Останавливаем программу (если запущена)
pkill -f "python3 main.py" 2>/dev/null
sleep 2

# Копируем новые файлы из облака
echo "Устанавливаю новую версию..."
cp -r "$REMOTE_DIR"/* "$APP_DIR/"

# Размонтируем облако
sudo umount "$REMOTE_DIR"

# Запускаем обновлённую программу
echo "Запускаю приложение..."
cd "$APP_DIR"
python3 main.py &
echo "Обновление завершено."