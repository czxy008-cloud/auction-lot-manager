from datetime import datetime, timedelta

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QPushButton, QComboBox, QDateTimeEdit,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QMessageBox, QGroupBox, QSplitter,
    QScrollArea, QSizePolicy, QMenu
)
from PySide6.QtCore import Qt, Signal, QMimeData
from PySide6.QtGui import QColor, QDrag, QFont, QAction

from database import LotDB, ExhibitionDB

BOOTH_COLORS = [
    "#C9B99A", "#A8C4D7", "#D4A5A5", "#B5C9A8",
    "#D4C5A9", "#A9B8C9", "#C9A9B8", "#B8D4C1",
]

HOURS = [f"{h:02d}:00" for h in range(8, 21)]


class ScheduleItemWidget(QLabel):
    def __init__(self, exhibition, lot_name, color, parent=None):
        super().__init__(parent)
        self.exhibition = exhibition
        self.lot_name = lot_name
        self.color = color
        self.setText(f"{lot_name}\n{exhibition['booth_number']}")
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet(f"""
            ScheduleItemWidget {{
                background-color: {color};
                border: 1px solid #8B7355;
                border-radius: 4px;
                padding: 4px;
                font-size: 11px;
            }}
        """)
        self.setMinimumHeight(40)
        self.setCursor(Qt.OpenHandCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_start = event.pos()

    def mouseMoveEvent(self, event):
        if not (event.buttons() & Qt.LeftButton):
            return
        if (event.pos() - self._drag_start).manhattanLength() < 10:
            return
        drag = QDrag(self)
        mime = QMimeData()
        mime.setText(str(self.exhibition["id"]))
        drag.setMimeData(mime)
        drag.exec(Qt.MoveAction)


class DayColumnWidget(QWidget):
    exhibition_dropped = Signal(int, str, str)

    def __init__(self, date_str, parent=None):
        super().__init__(parent)
        self.date_str = date_str
        self.setAcceptDrops(True)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(2, 2, 2, 2)
        self._layout.setSpacing(2)

        header = QLabel(date_str)
        header.setAlignment(Qt.AlignCenter)
        header.setStyleSheet("""
            font-weight: bold;
            font-size: 12px;
            padding: 4px;
            background-color: #3C2F2F;
            color: #FAF8F5;
            border-radius: 3px;
        """)
        self._layout.addWidget(header)
        self._layout.addStretch()

    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event):
        if event.mimeData().hasText():
            exhibition_id = int(event.mimeData().text())
            self.exhibition_dropped.emit(exhibition_id, self.date_str, "")
            event.acceptProposedAction()

    def add_item(self, widget):
        count = self._layout.count()
        self._layout.insertWidget(count - 1, widget)

    def clear_items(self):
        while self._layout.count() > 1:
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._layout.addStretch()


class CalendarViewWidget(QWidget):
    exhibition_moved = Signal(int, str, str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(4, 4, 4, 4)
        self._day_columns = {}
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._container = QWidget()
        self._container_layout = QHBoxLayout(self._container)
        self._container_layout.setSpacing(4)
        self._scroll.setWidget(self._container)
        self._layout.addWidget(self._scroll)

        self._time_label_layout = QVBoxLayout()
        self._time_label_layout.setSpacing(0)
        for h in HOURS:
            lbl = QLabel(h)
            lbl.setFixedHeight(40)
            lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            lbl.setStyleSheet("color: #8B7355; font-size: 10px; padding-right: 4px;")
            self._time_label_layout.addWidget(lbl)
        self._time_label_layout.addStretch()

    def set_date_range(self, start_date, end_date):
        for i in reversed(range(self._container_layout.count())):
            w = self._container_layout.itemAt(i).widget()
            if w:
                w.deleteLater()
        self._day_columns.clear()

        self._container_layout.addLayout(self._time_label_layout)

        current = start_date
        idx = 0
        while current <= end_date:
            date_str = current.strftime("%Y-%m-%d")
            col = DayColumnWidget(date_str)
            col.exhibition_dropped.connect(
                lambda eid, ds, bt, _start=current.strftime("%Y-%m-%d"):
                    self.exhibition_moved.emit(eid, ds, "", _start))
            col.setMinimumWidth(160)
            self._day_columns[date_str] = (col, idx)
            self._container_layout.addWidget(col)
            current += timedelta(days=1)
            idx += 1

    def refresh(self):
        exhibitions = ExhibitionDB.get_all_exhibitions()
        for (col, idx) in self._day_columns.values():
            col.clear_items()

        for exh in exhibitions:
            start = exh["start_time"][:10]
            if start in self._day_columns:
                col, idx = self._day_columns[start]
                color = BOOTH_COLORS[idx % len(BOOTH_COLORS)]
                lot_name = exh.get("lot_name") or exh.get("temp_id", "")
                item = ScheduleItemWidget(exh, lot_name, color)
                col.add_item(item)


class ExhibitionFormWidget(QWidget):
    exhibition_saved = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)

        form_group = QGroupBox("添加/编辑预展排期")
        form_layout = QFormLayout(form_group)

        self.combo_lot = QComboBox()
        self._refresh_lots()
        form_layout.addRow("选择拍品:", self.combo_lot)

        self.edit_booth = QComboBox()
        self.edit_booth.setEditable(True)
        self.edit_booth.addItems(
            [f"A-{i}" for i in range(1, 11)] +
            [f"B-{i}" for i in range(1, 11)] +
            [f"C-{i}" for i in range(1, 6)])
        form_layout.addRow("展位号:", self.edit_booth)

        self.edit_start = QDateTimeEdit()
        self.edit_start.setCalendarPopup(True)
        self.edit_start.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.edit_start.setDateTime(datetime.now())
        form_layout.addRow("开始时间:", self.edit_start)

        self.edit_end = QDateTimeEdit()
        self.edit_end.setCalendarPopup(True)
        self.edit_end.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.edit_end.setDateTime(datetime.now() + timedelta(hours=4))
        form_layout.addRow("结束时间:", self.edit_end)

        layout.addWidget(form_group)

        btn_row = QHBoxLayout()
        self.btn_save = QPushButton("保存排期")
        self.btn_save.setObjectName("btnPrimary")
        self.btn_save.clicked.connect(self._save)
        self.btn_delete = QPushButton("删除选中排期")
        self.btn_delete.setObjectName("btnDanger")
        self.btn_delete.clicked.connect(self._delete_selected)
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(self.btn_delete)
        layout.addLayout(btn_row)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["拍品", "展位号", "开始时间", "结束时间", "ID"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.hideColumn(4)
        layout.addWidget(self.table)

        layout.addStretch()

    def _refresh_lots(self):
        self.combo_lot.clear()
        lots = LotDB.get_all_lots()
        for lot in lots:
            self.combo_lot.addItem(
                f"{lot['temp_id']} - {lot['name']}", lot["id"])

    def refresh(self):
        self._refresh_lots()
        self._refresh_table()

    def _refresh_table(self):
        exhibitions = ExhibitionDB.get_all_exhibitions()
        self.table.setRowCount(len(exhibitions))
        for row, exh in enumerate(exhibitions):
            name = exh.get("lot_name") or exh.get("temp_id", "")
            self.table.setItem(row, 0, QTableWidgetItem(name))
            self.table.setItem(row, 1, QTableWidgetItem(exh["booth_number"]))
            self.table.setItem(row, 2, QTableWidgetItem(exh["start_time"]))
            self.table.setItem(row, 3, QTableWidgetItem(exh["end_time"]))
            self.table.setItem(row, 4, QTableWidgetItem(str(exh["id"])))

    def _save(self):
        lot_id = self.combo_lot.currentData()
        if not lot_id:
            QMessageBox.warning(self, "提示", "请选择拍品")
            return

        booth = self.edit_booth.currentText().strip()
        if not booth:
            QMessageBox.warning(self, "提示", "请输入展位号")
            return

        start = self.edit_start.dateTime().toString("yyyy-MM-dd HH:mm")
        end = self.edit_end.dateTime().toString("yyyy-MM-dd HH:mm")

        if start >= end:
            QMessageBox.warning(self, "提示", "结束时间必须晚于开始时间")
            return

        conflicts = ExhibitionDB.check_conflict(booth, start, end)
        if conflicts:
            conflict_info = "\n".join(
                f"  - 展位{c['booth_number']}: {c['start_time']}~{c['end_time']}"
                for c in conflicts)
            QMessageBox.warning(
                self, "展位冲突",
                f"展位 {booth} 在该时段已有排期:\n{conflict_info}\n请调整时间或展位。")
            return

        ExhibitionDB.create_exhibition(lot_id, booth, start, end)
        self.exhibition_saved.emit()
        QMessageBox.information(self, "成功", "排期已添加")
        self._refresh_table()

    def _delete_selected(self):
        rows = set(i.row() for i in self.table.selectedItems())
        if not rows:
            return
        reply = QMessageBox.question(
            self, "确认删除", f"确定删除选中的 {len(rows)} 条排期？",
            QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        for row in rows:
            item = self.table.item(row, 4)
            if item:
                ExhibitionDB.delete_exhibition(int(item.text()))
        self._refresh_table()

    def move_exhibition(self, exhibition_id, new_date, new_booth):
        exhibitions = ExhibitionDB.get_all_exhibitions()
        exh = None
        for e in exhibitions:
            if e["id"] == exhibition_id:
                exh = e
                break
        if not exh:
            return

        old_start = datetime.strptime(exh["start_time"], "%Y-%m-%d %H:%M")
        old_end = datetime.strptime(exh["end_time"], "%Y-%m-%d %H:%M")
        duration = old_end - old_start

        new_start = datetime.strptime(new_date, "%Y-%m-%d")
        new_start = new_start.replace(hour=old_start.hour, minute=old_start.minute)
        new_end = new_start + duration

        new_start_str = new_start.strftime("%Y-%m-%d %H:%M")
        new_end_str = new_end.strftime("%Y-%m-%d %H:%M")
        booth = new_booth if new_booth else exh["booth_number"]

        conflicts = ExhibitionDB.check_conflict(
            booth, new_start_str, new_end_str, exclude_id=exhibition_id)
        if conflicts:
            QMessageBox.warning(self, "展位冲突",
                                f"目标时段存在冲突，无法移动到 {new_date}")
            return

        ExhibitionDB.update_exhibition(
            exhibition_id, booth_number=booth,
            start_time=new_start_str, end_time=new_end_str)
        self._refresh_table()


class ScheduleManagerWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        toolbar = QHBoxLayout()
        self.btn_today = QPushButton("本周")
        self.btn_today.clicked.connect(self._show_this_week)
        self.btn_prev = QPushButton("◀ 上一周")
        self.btn_prev.clicked.connect(self._prev_week)
        self.btn_next = QPushButton("下一周 ▶")
        self.btn_next.clicked.connect(self._next_week)
        self.label_week = QLabel()
        self.label_week.setStyleSheet("font-weight: bold; font-size: 13px; color: #3C2F2F;")

        self._week_start = datetime.now() - timedelta(days=datetime.now().weekday())
        self._week_end = self._week_start + timedelta(days=6)

        toolbar.addWidget(self.btn_prev)
        toolbar.addWidget(self.btn_today)
        toolbar.addWidget(self.btn_next)
        toolbar.addWidget(self.label_week)
        toolbar.addStretch()
        layout.addLayout(toolbar)

        splitter = QSplitter(Qt.Horizontal)
        self.calendar_view = CalendarViewWidget()
        self.calendar_view.exhibition_moved.connect(self._on_exhibition_moved)

        self.form_widget = ExhibitionFormWidget()
        self.form_widget.exhibition_saved.connect(self._refresh_all)

        splitter.addWidget(self.calendar_view)
        splitter.addWidget(self.form_widget)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter)

        self._update_week_label()
        self._show_this_week()

    def _update_week_label(self):
        s = self._week_start.strftime("%Y.%m.%d")
        e = self._week_end.strftime("%Y.%m.%d")
        self.label_week.setText(f"{s} — {e}")

    def _show_this_week(self):
        today = datetime.now()
        self._week_start = today - timedelta(days=today.weekday())
        self._week_end = self._week_start + timedelta(days=6)
        self._update_calendar()
        self._update_week_label()

    def _prev_week(self):
        self._week_start -= timedelta(days=7)
        self._week_end -= timedelta(days=7)
        self._update_calendar()
        self._update_week_label()

    def _next_week(self):
        self._week_start += timedelta(days=7)
        self._week_end += timedelta(days=7)
        self._update_calendar()
        self._update_week_label()

    def _update_calendar(self):
        self.calendar_view.set_date_range(
            self._week_start.date(), self._week_end.date())
        self.calendar_view.refresh()

    def _refresh_all(self):
        self.calendar_view.refresh()
        self.form_widget.refresh()

    def _on_exhibition_moved(self, exhibition_id, new_date, new_booth):
        self.form_widget.move_exhibition(exhibition_id, new_date, new_booth)
        self.calendar_view.refresh()

    def refresh(self):
        self._refresh_all()
