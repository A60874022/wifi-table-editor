# ui/module_list.py
import os
from PyQt6.QtWidgets import (
    QWidget,
    QGraphicsView,
    QGraphicsScene,
    QGraphicsProxyWidget,
    QSizePolicy,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter, QPixmap, QBrush, QFont, QFontMetrics

import config
from ui.table_items import TextCell, ButtonCell
from ui.progress_widget import ProgressBarWidget
from utils.font_loader import get_font_family


class ModuleGraphicsView(QGraphicsView):
    """QGraphicsView для списка модулей с поддержкой скролла пальцем (через drag)."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        self.setStyleSheet("background: transparent; border: none;")
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)


class ModuleListView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self.setFixedHeight(config.MODULE_LIST_MAX_HEIGHT)
        self.setMinimumWidth(config.MODULE_LIST_MIN_WIDTH)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.scene = QGraphicsScene(self)
        self.scene.setBackgroundBrush(QBrush(Qt.BrushStyle.NoBrush))

        self.view = ModuleGraphicsView(self)
        self.view.setScene(self.scene)

        # rows: list of (name_cell, ver_current_cell, ver_new_cell, centered_y, text_height)
        self.rows = []
        self.widgets = {}        # idx -> widget (ButtonCell или proxy)
        self._row_height = config.TABLE_ROW_HEIGHT_PX
        self._top_offset = getattr(config, "LIST_VIEW_TOP_OFFSET", 0)
        self._offset_y = config.MODULES_OFFSET_Y + self._top_offset

        self._apply_geometry()
        self._update_scene_rect()

    def _apply_geometry(self):
        """Позиционирует QGraphicsView внутри виджета с верхним отступом и заданной высотой."""
        top_y = max(0, int(config.MODULE_SCROLLBAR_TOP_OFFSET))
        max_visible_h = int(config.MODULE_SCROLLBAR_LENGTH)
        available_h = self.height() - top_y
        visible_h = max(1, min(max_visible_h, available_h))
        self.view.setGeometry(0, top_y, self.width(), visible_h)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_geometry()
        self._update_scene_rect()

    def _update_scene_rect(self):
        content_h = self._offset_y + len(self.rows) * self._row_height + 20
        visible_h = max(1, self.view.viewport().height())
        scene_h = max(content_h, visible_h)
        scene_w = max(1, self.view.viewport().width())
        self.scene.setSceneRect(0, 0, scene_w, scene_h)

    def clear(self):
        for name_cell, ver_cur, ver_new, _, _ in self.rows:
            name_cell.remove()
            ver_cur.remove()
            ver_new.remove()

        for widget in self.widgets.values():
            if isinstance(widget, ButtonCell):
                widget.remove()
            elif isinstance(widget, QGraphicsProxyWidget):
                self.scene.removeItem(widget)

        self.rows.clear()
        self.widgets.clear()
        self.view.verticalScrollBar().setValue(0)
        self._update_scene_rect()

    def add_row(self, idx, name, version):
        base_y = self._offset_y + idx * self._row_height

        # Шрифт для вычисления высоты текста
        font = QFont(get_font_family(), config.TEXT_FONT_SIZE)
        metrics = QFontMetrics(font)
        text_height = metrics.height()
        centered_y = base_y + (config.TABLE_ROW_HEIGHT_PX - text_height) // 2

        # Название модуля
        name_cell = TextCell(
            self.scene,
            name,
            config.MODULES_X,
            centered_y,
            font_size=config.TEXT_FONT_SIZE,
            color=config.TEXT_COLOR,
        )

        # Текущая версия
        x_cur = getattr(config, 'MODULES_VERSION_X_CURRENT', config.MODULES_VERSION_X)
        ver_current = TextCell(
            self.scene,
            f"v{version}",
            x_cur,
            centered_y,
            font_size=config.TEXT_FONT_SIZE,
            color=config.TEXT_COLOR,
        )

        # Новая версия (изначально скрыта)
        x_new = getattr(config, 'MODULES_VERSION_X_NEW', config.MODULES_VERSION_X + 130)
        ver_new = TextCell(
            self.scene,
            "",
            x_new,
            centered_y,
            font_size=config.TEXT_FONT_SIZE,
            color=config.TEXT_COLOR,
        )

        self.rows.append((name_cell, ver_current, ver_new, centered_y, text_height))
        self._update_scene_rect()
        return name_cell, ver_current  # для обратной совместимости

    def set_current_version(self, idx, version_text):
        if idx < len(self.rows):
            _, ver_cur, _, _, _ = self.rows[idx]
            ver_cur.set_text(version_text)

    def set_new_version(self, idx, version_text):
        if idx < len(self.rows):
            _, _, ver_new, _, _ = self.rows[idx]
            ver_new.set_text(version_text)

    def clear_new_version(self, idx):
        if idx < len(self.rows):
            _, _, ver_new, _, _ = self.rows[idx]
            ver_new.set_text("")

    def update_version_cell(self, idx, new_text):
        self.set_current_version(idx, new_text)
        self.clear_new_version(idx)

    def set_text_color(self, idx, color):
        if idx < len(self.rows):
            name_cell, ver_cur, ver_new, _, _ = self.rows[idx]
            name_cell.item.setDefaultTextColor(color)
            ver_cur.item.setDefaultTextColor(color)
            ver_new.item.setDefaultTextColor(color)

    def _get_row_vertical_center(self, idx):
        """Возвращает Y-координату центра текста строки для центрирования кнопки."""
        if idx < len(self.rows):
            _, _, _, centered_y, text_height = self.rows[idx]
            return centered_y + text_height / 2.0
        return self._offset_y + idx * self._row_height + self._row_height / 2

    def create_update_button(self, idx, module_name, callback):
        self.remove_widget(idx)
        btn_size = getattr(config, 'MODULE_UPDATE_BUTTON_SIZE', 100)
        btn_x = getattr(config, 'MODULE_UPDATE_BUTTON_X', 500)
        text_center_y = self._get_row_vertical_center(idx)
        btn_y = int(text_center_y - btn_size / 2)

        btn = ButtonCell(
            self.scene,
            config.BUTTON_PATHS.get("update_module", ""),
            btn_x,
            btn_y,
            btn_size,
            callback=callback,
            tooltip="Обновить модуль",
        )
        btn.create()
        self.widgets[idx] = btn
        return btn

    def show_progress_bar(self, idx):
        self.remove_widget(idx)
        bar_height = getattr(config, 'PROGRESS_BAR_HEIGHT_PX', 35)
        bar_width = getattr(config, 'MODULE_UPDATE_BUTTON_SIZE', 100)
        bar_x = getattr(config, 'MODULE_UPDATE_BUTTON_X', 500)
        text_center_y = self._get_row_vertical_center(idx)
        bar_y = int(text_center_y - bar_height / 2)

        progress = ProgressBarWidget()
        bg_path = config.BUTTON_PATHS.get("progress_bg", "")
        if bg_path and os.path.exists(bg_path):
            pixmap = QPixmap(bg_path)
            # Масштабируем под размер кнопки (сохраняя пропорции, но 1:1 по размеру)
            if not pixmap.isNull():
                pixmap = pixmap.scaled(bar_width, bar_height, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            progress.setPixmap(pixmap)
        progress.setFixedSize(bar_width, bar_height)
        progress.setValue(0)

        proxy = QGraphicsProxyWidget()
        proxy.setWidget(progress)
        proxy.setPos(bar_x, bar_y)
        self.scene.addItem(proxy)
        self.widgets[idx] = proxy
        return progress

    def remove_widget(self, idx):
        if idx in self.widgets:
            w = self.widgets[idx]
            if isinstance(w, ButtonCell):
                w.remove()
            elif isinstance(w, QGraphicsProxyWidget):
                self.scene.removeItem(w)
            del self.widgets[idx]