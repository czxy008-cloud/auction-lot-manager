from datetime import datetime

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView,
    QMessageBox, QGroupBox, QFileDialog, QSplitter
)
from PySide6.QtCore import Qt, Signal

from database import BidderDB

CATEGORY_PRESETS = [
    "瓷器", "书画", "玉器", "青铜器", "家具",
    "珠宝首饰", "钱币邮品", "古籍善本", "油画雕塑", "杂项"
]


class BidderFormWidget(QWidget):
    bidder_saved = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_bidder_id = None
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)

        form_group = QGroupBox("竞买人信息")
        form_layout = QFormLayout(form_group)
        form_layout.setLabelAlignment(Qt.AlignRight)

        self.edit_name = QLineEdit()
        self.edit_name.setPlaceholderText("姓名")
        form_layout.addRow("姓名:", self.edit_name)

        self.edit_phone = QLineEdit()
        self.edit_phone.setPlaceholderText("联系电话")
        form_layout.addRow("电话:", self.edit_phone)

        self.edit_email = QLineEdit()
        self.edit_email.setPlaceholderText("电子邮箱")
        form_layout.addRow("邮箱:", self.edit_email)

        self.edit_address = QLineEdit()
        self.edit_address.setPlaceholderText("通讯地址")
        form_layout.addRow("地址:", self.edit_address)

        self.edit_categories = QLineEdit()
        self.edit_categories.setPlaceholderText(
            "感兴趣品类，用逗号分隔，如: 瓷器,书画,玉器")
        form_layout.addRow("感兴趣品类:", self.edit_categories)

        cat_row = QHBoxLayout()
        for cat in CATEGORY_PRESETS:
            btn = QPushButton(cat)
            btn.setFixedSize(70, 28)
            btn.setStyleSheet("""
                QPushButton {
                    font-size: 11px;
                    border: 1px solid #8B7355;
                    border-radius: 3px;
                    background-color: #FAF8F5;
                    color: #3C2F2F;
                    padding: 2px;
                }
                QPushButton:hover {
                    background-color: #E8DDD0;
                }
            """)
            btn.clicked.connect(lambda checked, c=cat: self._append_category(c))
            cat_row.addWidget(btn)
        form_layout.addRow("", cat_row)

        layout.addWidget(form_group)

        btn_row = QHBoxLayout()
        self.btn_save = QPushButton("保存竞买人")
        self.btn_save.setObjectName("btnPrimary")
        self.btn_save.clicked.connect(self._save)
        self.btn_clear = QPushButton("清空表单")
        self.btn_clear.clicked.connect(self._clear_form)
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(self.btn_clear)
        layout.addLayout(btn_row)

        layout.addStretch()

    def _append_category(self, cat):
        current = self.edit_categories.text().strip()
        if current:
            cats = [c.strip() for c in current.split(",")]
            if cat not in cats:
                self.edit_categories.setText(current + ", " + cat)
        else:
            self.edit_categories.setText(cat)

    def _save(self):
        name = self.edit_name.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "请输入竞买人姓名")
            return

        phone = self.edit_phone.text().strip()
        email = self.edit_email.text().strip()
        address = self.edit_address.text().strip()
        categories = self.edit_categories.text().strip()

        if self._current_bidder_id:
            BidderDB.update_bidder(
                self._current_bidder_id,
                name=name, phone=phone, email=email,
                address=address, interest_categories=categories)
        else:
            BidderDB.create_bidder(
                name=name, phone=phone, email=email,
                address=address, interest_categories=categories)

        QMessageBox.information(self, "成功", "竞买人信息已保存")
        self._clear_form()
        self.bidder_saved.emit()

    def load_bidder(self, bidder_id):
        bidders = BidderDB.get_all_bidders()
        bidder = None
        for b in bidders:
            if b["id"] == bidder_id:
                bidder = b
                break
        if not bidder:
            return
        self._current_bidder_id = bidder_id
        self.edit_name.setText(bidder["name"])
        self.edit_phone.setText(bidder["phone"] or "")
        self.edit_email.setText(bidder["email"] or "")
        self.edit_address.setText(bidder["address"] or "")
        self.edit_categories.setText(bidder["interest_categories"] or "")

    def _clear_form(self):
        self._current_bidder_id = None
        self.edit_name.clear()
        self.edit_phone.clear()
        self.edit_email.clear()
        self.edit_address.clear()
        self.edit_categories.clear()


class BidderListWidget(QWidget):
    bidder_selected = None
    bidder_deleted = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索姓名/电话/品类...")
        self.search_input.textChanged.connect(self._on_search)
        search_row.addWidget(self.search_input)
        layout.addLayout(search_row)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["姓名", "电话", "邮箱", "地址", "感兴趣品类"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.cellDoubleClicked.connect(self._on_double_click)
        layout.addWidget(self.table)

        btn_row = QHBoxLayout()
        self.btn_refresh = QPushButton("刷新")
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_delete = QPushButton("删除选中")
        self.btn_delete.setObjectName("btnDanger")
        self.btn_delete.clicked.connect(self._delete_selected)
        self.btn_export = QPushButton("导出Excel")
        self.btn_export.setObjectName("btnSecondary")
        self.btn_export.clicked.connect(self._export_excel)
        btn_row.addWidget(self.btn_refresh)
        btn_row.addWidget(self.btn_delete)
        btn_row.addWidget(self.btn_export)
        layout.addLayout(btn_row)

    def refresh(self):
        keyword = self.search_input.text().strip()
        bidders = BidderDB.search_bidders(keyword) if keyword else BidderDB.get_all_bidders()
        self.table.setRowCount(len(bidders))
        for row, b in enumerate(bidders):
            self.table.setItem(row, 0, QTableWidgetItem(b["name"]))
            self.table.setItem(row, 1, QTableWidgetItem(b["phone"] or ""))
            self.table.setItem(row, 2, QTableWidgetItem(b["email"] or ""))
            self.table.setItem(row, 3, QTableWidgetItem(b["address"] or ""))
            self.table.setItem(row, 4, QTableWidgetItem(b["interest_categories"] or ""))
            self.table.item(row, 0).setData(Qt.UserRole, b["id"])

    def _on_search(self):
        self.refresh()

    def _on_double_click(self, row, _col):
        item = self.table.item(row, 0)
        if item and self.bidder_selected:
            bidder_id = item.data(Qt.UserRole)
            self.bidder_selected(bidder_id)

    def _delete_selected(self):
        rows = set(i.row() for i in self.table.selectedItems())
        if not rows:
            return
        reply = QMessageBox.question(
            self, "确认删除", f"确定删除选中的 {len(rows)} 位竞买人？",
            QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        for row in rows:
            item = self.table.item(row, 0)
            if item:
                bidder_id = item.data(Qt.UserRole)
                BidderDB.delete_bidder(bidder_id)
        self.refresh()

    def _export_excel(self):
        try:
            from openpyxl import Workbook
        except ImportError:
            QMessageBox.warning(
                self, "依赖缺失",
                "导出Excel需要openpyxl库，请运行: pip install openpyxl")
            return

        save_path, _ = QFileDialog.getSaveFileName(
            self, "导出竞买人名单",
            f"竞买人名单_{datetime.now().strftime('%Y%m%d')}.xlsx",
            "Excel文件 (*.xlsx)")
        if not save_path:
            return

        bidders = BidderDB.get_all_bidders()
        wb = Workbook()
        ws = wb.active
        ws.title = "竞买人名单"
        headers = ["编号", "姓名", "电话", "邮箱", "地址", "感兴趣品类", "登记日期"]
        ws.append(headers)

        for idx, b in enumerate(bidders, 1):
            ws.append([
                idx,
                b["name"],
                b["phone"] or "",
                b["email"] or "",
                b["address"] or "",
                b["interest_categories"] or "",
                b["created_at"][:10] if b.get("created_at") else ""
            ])

        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        header_font = Font(name="微软雅黑", bold=True, size=11, color="FFFFFF")
        header_fill = PatternFill(start_color="3C2F2F", end_color="3C2F2F", fill_type="solid")
        thin_border = Border(
            left=Side(style='thin', color='8B7355'),
            right=Side(style='thin', color='8B7355'),
            top=Side(style='thin', color='8B7355'),
            bottom=Side(style='thin', color='8B7355'))

        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = thin_border

        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=ws.max_column):
            for cell in row:
                cell.alignment = Alignment(vertical='center')
                cell.border = thin_border

        for col in ws.columns:
            max_len = 0
            col_letter = col[0].column_letter
            for cell in col:
                if cell.value:
                    max_len = max(max_len, len(str(cell.value)))
            ws.column_dimensions[col_letter].width = min(max_len + 4, 40)

        wb.save(save_path)
        QMessageBox.information(self, "导出成功", f"竞买人名单已导出至:\n{save_path}")


class BidderManagerWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QHBoxLayout(self)
        splitter = QSplitter(Qt.Horizontal)

        self.bidder_list = BidderListWidget()
        self.bidder_list.bidder_selected = self._on_bidder_selected
        self.bidder_form = BidderFormWidget()
        self.bidder_form.bidder_saved.connect(self.bidder_list.refresh)

        splitter.addWidget(self.bidder_list)
        splitter.addWidget(self.bidder_form)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 1)

        layout.addWidget(splitter)

    def refresh(self):
        self.bidder_list.refresh()

    def _on_bidder_selected(self, bidder_id):
        self.bidder_form.load_bidder(bidder_id)
