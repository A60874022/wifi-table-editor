import os
from PyQt6.QtWidgets import (
    QWidget,
    QGraphicsView,
    QGraphicsScene,
    QSizePolicy,
    QLabel,
)
from PyQt6.QtCore import Qt, pyqtSignal, QPoint
from PyQt6.QtGui import QPainter, QBrush, QPixmap, QColor, QFont, QFontMetrics

import config
from ui.table_items import TextCell
from utils.font_loader import get_font_family


def truncate_ssid(ssid: str) -> str:
    """Обрезает название сети до MAX_SSID_DISPLAY_LENGTH символов и добавляет '...' при необходимости."""
    max_len = config.MAX_SSID_DISPLAY_LENGTH
    if len(ssid) > max_len:
        return ssid[:max_len] + "..."
    return ssid


class NetworkGraphicsView(QGraphicsView):
    """QGraphicsView для списка сетей с поддержкой тач-скролла и кликов."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setStyleSheet("background: transparent; border: none;")
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)

        self._press_pos = None

    def mousePressEvent(self, event):
        self._press_pos = event.pos()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        is_click = self._press_pos and (event.pos() - self._press_pos).manhattanLength() < 5
        if is_click:
            scene_pos = self.mapToScene(event.pos())
            parent = self.parent()
            if hasattr(parent, '_on_view_click'):
                parent._on_view_click(scene_pos)
        super().mouseReleaseEvent(event)
        self._press_pos = None


class NetworkRow:
    """Обычная строка в прокручиваемом списке."""
    def __init__(self, ssid, scene, base_y, font_size, color):
        self.ssid = ssid
        self.base_y = base_y
        self.scene = scene

        font = QFont(get_font_family(), font_size)
        metrics = QFontMetrics(font)
        self.text_height = metrics.height()
        self.centered_y = base_y + (config.TABLE_ROW_HEIGHT_PX - self.text_height) // 2

        display_text = truncate_ssid(ssid)
        self.name_cell = TextCell(scene, display_text, config.TEXT_OFFSET_X, self.centered_y,
                                  font_size=font_size, color=color)
        self.name_cell.item.setFont(font)

    @property
    def full_height(self):
        return config.TABLE_ROW_HEIGHT_PX

    def update_position(self, new_base_y):
        self.base_y = new_base_y
        self.centered_y = new_base_y + (config.TABLE_ROW_HEIGHT_PX - self.text_height) // 2
        self.name_cell.item.setPos(config.TEXT_OFFSET_X, self.centered_y)

    def remove(self):
        self.name_cell.remove()


class NetworkListView(QWidget):
    rowClicked = pyqtSignal(str)         # передаёт полный SSID
    deselectRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self.setFixedHeight(config.NETWORK_LIST_MAX_HEIGHT)
        self.setMinimumWidth(config.NETWORK_LIST_MIN_WIDTH)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.scene = QGraphicsScene(self)
        self.scene.setBackgroundBrush(QBrush(Qt.BrushStyle.NoBrush))

        self.view = NetworkGraphicsView(self)
        self.view.setScene(self.scene)

        self.fixed_widget = None
        self.rows = []
        self._top_offset = getattr(config, "LIST_VIEW_TOP_OFFSET", 0)
        self._offset_y = config.TEXT_OFFSET_Y + self._top_offset

        self._connected_ssid = None
        self._connected_icon_pixmap = None

        icon_path = config.BUTTON_PATHS.get("wifi_connected_icon", "")
        if icon_path and os.path.exists(icon_path):
            self._connected_icon_pixmap = QPixmap(icon_path)

        # Заголовок "Доступные сети"
        self.header_label = QLabel("Доступные сети", self)
        header_font = QFont(get_font_family(), config.TEXT_FONT_SIZE)
        self.header_label.setFont(header_font)
        self.header_label.setStyleSheet(f"color: {QColor(config.TEXT_COLOR).name()}; background: transparent;")
        self.header_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self._apply_geometry()
        self._update_scene_rect()

    def _reserved_top_height(self):
        """Высота зарезервированного места под фиксированную плашку (даже если её нет)."""
        return (config.FIXED_CONNECTED_TOP_MARGIN +
                config.TABLE_ROW_HEIGHT_PX +
                config.CONNECTED_EXTRA_HEIGHT)

    def _apply_geometry(self):
        full_w = self.width()
        full_h = self.height()
        top_y = max(0, int(config.NETWORK_SCROLLBAR_TOP_OFFSET))
        max_visible_h = int(config.NETWORK_SCROLLBAR_LENGTH)

        header_height = config.TABLE_ROW_HEIGHT_PX
        # Отступ от плашки до заголовка
        header_gap = config.SCROLL_LIST_GAP
        # Отступ от заголовка до начала прокручиваемой области (границы обрезки)
        view_top_margin = getattr(config, 'SCROLL_VIEW_TOP_MARGIN', config.SCROLL_LIST_GAP)

        if self.fixed_widget:
            fixed_height = config.TABLE_ROW_HEIGHT_PX + config.CONNECTED_EXTRA_HEIGHT
            fixed_top = top_y + config.FIXED_CONNECTED_TOP_MARGIN
            self.fixed_widget.setGeometry(0, fixed_top, full_w, fixed_height)

            header_y = fixed_top + fixed_height + header_gap
        else:
            reserved = self._reserved_top_height()
            header_y = top_y + reserved + header_gap

        # Заголовок
        self.header_label.setGeometry(config.TEXT_OFFSET_X, header_y,
                                      full_w - config.TEXT_OFFSET_X, header_height)

        # Прокручиваемая область – с новым отступом
        view_top = header_y + header_height + view_top_margin
        view_height = min(max_visible_h - (view_top - top_y), full_h - view_top)
        view_height = max(1, view_height)
        self.view.setGeometry(0, view_top, full_w, view_height)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_geometry()
        self._update_scene_rect()

    def _create_fixed_widget(self):
        if self.fixed_widget is not None:
            return self.fixed_widget

        widget = QWidget(self)
        widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        widget.setStyleSheet("background: transparent;")

        icon_label = QLabel(widget)
        icon_label.setFixedSize(config.CONNECTED_ICON_WIDTH, config.CONNECTED_ICON_HEIGHT)
        icon_label.setStyleSheet("background: transparent;")

        name_label = QLabel(widget)
        name_label.setFont(QFont(get_font_family(), config.TEXT_FONT_SIZE))
        name_label.setStyleSheet(f"color: {QColor(config.TEXT_COLOR).name()}; background: transparent;")

        connected_label = QLabel("Подключено", widget)
        connected_label.setFont(QFont(get_font_family(), config.CONNECTED_TEXT_FONT_SIZE))
        connected_label.setStyleSheet(f"color: {config.CONNECTED_TEXT_COLOR}; background: transparent;")

        widget.icon_label = icon_label
        widget.name_label = name_label
        widget.connected_label = connected_label

        self.fixed_widget = widget
        return widget

    def _update_fixed_widget(self, ssid):
        widget = self._create_fixed_widget()

        name_x = config.TEXT_OFFSET_X
        icon_w = config.CONNECTED_ICON_WIDTH
        icon_h = config.CONNECTED_ICON_HEIGHT
        icon_x = name_x - config.CONNECTED_ICON_X_OFFSET - icon_w

        font = QFont(get_font_family(), config.TEXT_FONT_SIZE)
        metrics = QFontMetrics(font)
        text_height = metrics.height()
        centered_y = (config.TABLE_ROW_HEIGHT_PX - text_height) // 2

        icon_y = centered_y + (text_height - icon_h) // 2

        widget.icon_label.move(icon_x, icon_y)

        display_ssid = truncate_ssid(ssid)
        widget.name_label.setText(display_ssid)
        widget.name_label.move(name_x, centered_y)
        widget.name_label.adjustSize()

        connected_y = centered_y + text_height + config.CONNECTED_TEXT_VERTICAL_GAP
        widget.connected_label.move(name_x, connected_y)
        widget.connected_label.adjustSize()

        if self._connected_icon_pixmap and not self._connected_icon_pixmap.isNull():
            scaled = self._connected_icon_pixmap.scaled(
                icon_w, icon_h,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            widget.icon_label.setPixmap(scaled)
        else:
            widget.icon_label.clear()

        widget.show()
        self._apply_geometry()

    def _remove_fixed_widget(self):
        if self.fixed_widget is not None:
            self.fixed_widget.hide()
            self.fixed_widget.deleteLater()
            self.fixed_widget = None
        self._apply_geometry()

    def _get_scroll_start_y(self):
        """Начальная Y-координата для прокручиваемых строк (в координатах сцены)."""
        return self._offset_y

    def _recalc_scrollable_positions(self):
        y = self._get_scroll_start_y()
        for row in self.rows:
            row.update_position(y)
            y += row.full_height
        self._update_scene_rect()

    def _update_scene_rect(self):
        if not self.rows:
            content_h = self.view.height()
        else:
            content_h = self.rows[-1].base_y + self.rows[-1].full_height + 20
        visible_h = max(1, self.view.viewport().height())
        scene_h = max(content_h, visible_h)
        scene_w = max(1, self.view.viewport().width())
        self.scene.setSceneRect(0, 0, scene_w, scene_h)

    def clear(self):
        for row in self.rows:
            row.remove()
        self.rows.clear()
        self._remove_fixed_widget()
        self._connected_ssid = None
        self.view.verticalScrollBar().setValue(0)
        self._update_scene_rect()

    def add_row(self, idx, ssid):
        y = self._get_scroll_start_y() + len(self.rows) * config.TABLE_ROW_HEIGHT_PX
        row = NetworkRow(ssid, self.scene, y,
                         font_size=config.TEXT_FONT_SIZE,
                         color=config.TEXT_COLOR)
        self.rows.append(row)
        self._recalc_scrollable_positions()
        return row

    def set_text_color(self, idx, color):
        if 0 <= idx < len(self.rows):
            self.rows[idx].name_cell.item.setDefaultTextColor(color)

    def set_connected_ssid(self, ssid):
        if self._connected_ssid == ssid:
            return

        self._remove_fixed_widget()
        self._connected_ssid = None

        if ssid is not None:
            for row in self.rows:
                if row.ssid == ssid:
                    self.rows.remove(row)
                    row.remove()
                    break
            self._update_fixed_widget(ssid)
            self._connected_ssid = ssid

        self._recalc_scrollable_positions()
        self._apply_geometry()

    def _on_view_click(self, scene_pos):
        y = self._get_scroll_start_y()
        for row in self.rows:
            if y <= scene_pos.y() < y + row.full_height:
                self.rowClicked.emit(row.ssid)
                return
            y += row.full_height
        self.deselectedRequested.emit()