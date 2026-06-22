import os
import shutil
from datetime import datetime

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QFormLayout,
    QLabel, QLineEdit, QTextEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QFileDialog, QMessageBox,
    QListWidget, QListWidgetItem, QDoubleSpinBox, QHeaderView,
    QGroupBox, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QMimeData, QSize
from PySide6.QtGui import QPixmap, QIcon, QDragEnterEvent, QDropEvent, QFont

from database import LotDB, LotImageDB

THUMB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "thumbnails")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".webp"}


def ensure_thumb_dir():
    os.makedirs(THUMB_DIR, exist_ok=True)


class DropArea(QLabel):
    files_dropped = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumHeight(120)
        self.setText("将图片文件夹拖拽至此处\n或点击下方按钮选择文件夹")
        self.setStyleSheet("""
            DropArea {
                border: 2px dashed #8B7355;
                border-radius: 8px;
                background-color: #FAF8F5;
                color: #8B7355;
                font-size: 14px;
                padding: 20px;
            }
        """)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        paths = []
        for url in urls:
            path = url.toLocalFile()
            if os.path.isdir(path):
                for f in os.listdir(path):
                    fp = os.path.join(path, f)
                    if os.path.isfile(fp) and os.path.splitext(f)[1].lower() in IMAGE_EXTENSIONS:
                        paths.append(fp)
            elif os.path.isfile(path) and os.path.splitext(path)[1].lower() in IMAGE_EXTENSIONS:
                paths.append(path)
        if paths:
            self.files_dropped.emit(paths)


class LotFormWidget(QWidget):
    lot_saved = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_lot_id = None
        self._image_paths = []
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)

        drop_group = QGroupBox("图片导入")
        drop_layout = QVBoxLayout(drop_group)
        self.drop_area = DropArea()
        self.drop_area.files_dropped.connect(self._on_files_dropped)
        drop_layout.addWidget(self.drop_area)

        btn_row = QHBoxLayout()
        self.btn_select_folder = QPushButton("选择文件夹")
        self.btn_select_folder.clicked.connect(self._select_folder)
        self.btn_select_files = QPushButton("选择文件")
        self.btn_select_files.clicked.connect(self._select_files)
        self.btn_clear_images = QPushButton("清空图片")
        self.btn_clear_images.clicked.connect(self._clear_images)
        btn_row.addWidget(self.btn_select_folder)
        btn_row.addWidget(self.btn_select_files)
        btn_row.addWidget(self.btn_clear_images)
        drop_layout.addLayout(btn_row)

        self.image_list = QListWidget()
        self.image_list.setViewMode(QListWidget.IconMode)
        self.image_list.setIconSize(QSize(96, 96))
        self.image_list.setResizeMode(QListWidget.Adjust)
        self.image_list.setMaximumHeight(160)
        drop_layout.addWidget(self.image_list)

        layout.addWidget(drop_group)

        form_group = QGroupBox("拍品信息")
        form_layout = QFormLayout(form_group)
        form_layout.setLabelAlignment(Qt.AlignRight)

        self.edit_temp_id = QLineEdit()
        self.edit_temp_id.setPlaceholderText("自动生成或手动输入")
        form_layout.addRow("临时编号:", self.edit_temp_id)

        self.edit_name = QLineEdit()
        self.edit_name.setPlaceholderText("拍品名称")
        form_layout.addRow("名称:", self.edit_name)

        self.edit_era = QLineEdit()
        self.edit_era.setPlaceholderText("如: 清乾隆、民国")
        form_layout.addRow("年代:", self.edit_era)

        self.edit_material = QLineEdit()
        self.edit_material.setPlaceholderText("如: 青花瓷、和田玉")
        form_layout.addRow("材质:", self.edit_material)

        est_row = QHBoxLayout()
        self.spin_low = QDoubleSpinBox()
        self.spin_low.setRange(0, 999999999)
        self.spin_low.setDecimals(2)
        self.spin_low.setPrefix("¥ ")
        self.spin_low.setSingleStep(1000)
        self.spin_high = QDoubleSpinBox()
        self.spin_high.setRange(0, 999999999)
        self.spin_high.setDecimals(2)
        self.spin_high.setPrefix("¥ ")
        self.spin_high.setSingleStep(1000)
        est_row.addWidget(self.spin_low)
        est_row.addWidget(QLabel(" — "))
        est_row.addWidget(self.spin_high)
        form_layout.addRow("估价区间:", est_row)

        self.edit_consignor = QLineEdit()
        self.edit_consignor.setPlaceholderText("委托人姓名")
        form_layout.addRow("委托人:", self.edit_consignor)

        self.edit_phone = QLineEdit()
        self.edit_phone.setPlaceholderText("联系电话")
        form_layout.addRow("联系电话:", self.edit_phone)

        self.edit_id_number = QLineEdit()
        self.edit_id_number.setPlaceholderText("身份证号")
        form_layout.addRow("身份证号:", self.edit_id_number)

        self.edit_desc = QTextEdit()
        self.edit_desc.setMaximumHeight(80)
        self.edit_desc.setPlaceholderText("拍品描述（可选）")
        form_layout.addRow("描述:", self.edit_desc)

        layout.addWidget(form_group)

        btn_row2 = QHBoxLayout()
        self.btn_save = QPushButton("保存拍品")
        self.btn_save.setObjectName("btnPrimary")
        self.btn_save.clicked.connect(self._save_lot)
        self.btn_receipt = QPushButton("生成征集收据(PDF)")
        self.btn_receipt.setObjectName("btnSecondary")
        self.btn_receipt.clicked.connect(self._generate_receipt)
        self.btn_clear = QPushButton("清空表单")
        self.btn_clear.clicked.connect(self._clear_form)
        btn_row2.addWidget(self.btn_save)
        btn_row2.addWidget(self.btn_receipt)
        btn_row2.addWidget(self.btn_clear)
        layout.addLayout(btn_row2)

        layout.addStretch()

    def _on_files_dropped(self, paths):
        for p in paths:
            if p not in self._image_paths:
                self._image_paths.append(p)
                self._add_image_item(p)
        if self._image_paths and not self.edit_temp_id.text().strip():
            basename = os.path.splitext(os.path.basename(self._image_paths[0]))[0]
            self.edit_temp_id.setText(basename)

    def _add_image_item(self, path):
        item = QListWidgetItem(os.path.basename(path))
        pixmap = QPixmap(path)
        if not pixmap.isNull():
            scaled = pixmap.scaled(96, 96, Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
            item.setIcon(QIcon(scaled))
        item.setData(Qt.UserRole, path)
        item.setToolTip(path)
        self.image_list.addItem(item)

    def _select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "选择图片文件夹")
        if folder:
            paths = []
            for f in sorted(os.listdir(folder)):
                fp = os.path.join(folder, f)
                if os.path.isfile(fp) and os.path.splitext(f)[1].lower() in IMAGE_EXTENSIONS:
                    paths.append(fp)
            self._on_files_dropped(paths)

    def _select_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择图片文件", "",
            "图片文件 (*.jpg *.jpeg *.png *.bmp *.tiff *.tif *.webp)")
        if files:
            self._on_files_dropped(files)

    def _clear_images(self):
        self._image_paths.clear()
        self.image_list.clear()

    def _save_lot(self):
        temp_id = self.edit_temp_id.text().strip()
        if not temp_id:
            QMessageBox.warning(self, "提示", "请输入临时编号")
            return
        name = self.edit_name.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "请输入拍品名称")
            return

        if self._current_lot_id:
            LotDB.update_lot(
                self._current_lot_id,
                temp_id=temp_id,
                name=name,
                era=self.edit_era.text().strip(),
                material=self.edit_material.text().strip(),
                estimate_low=self.spin_low.value(),
                estimate_high=self.spin_high.value(),
                consignor_name=self.edit_consignor.text().strip(),
                consignor_phone=self.edit_phone.text().strip(),
                consignor_id_number=self.edit_id_number.text().strip(),
                description=self.edit_desc.toPlainText().strip()
            )
            lot_id = self._current_lot_id
        else:
            lot_id = LotDB.create_lot(
                temp_id=temp_id,
                name=name,
                era=self.edit_era.text().strip(),
                material=self.edit_material.text().strip(),
                estimate_low=self.spin_low.value(),
                estimate_high=self.spin_high.value(),
                consignor_name=self.edit_consignor.text().strip(),
                consignor_phone=self.edit_phone.text().strip(),
                consignor_id_number=self.edit_id_number.text().strip(),
                description=self.edit_desc.toPlainText().strip()
            )
            if lot_id is None:
                QMessageBox.warning(self, "错误", "临时编号已存在，请使用其他编号")
                return

        if self._current_lot_id:
            LotImageDB.delete_images_by_lot(lot_id)
        for i, path in enumerate(self._image_paths):
            saved_path = self._copy_image(lot_id, path, i)
            LotImageDB.add_image(lot_id, saved_path, i)

        self.lot_saved.emit()
        QMessageBox.information(self, "成功", "拍品已保存")
        self._clear_form()

    def _copy_image(self, lot_id, src_path, idx):
        ensure_thumb_dir()
        lot_dir = os.path.join(THUMB_DIR, str(lot_id))
        os.makedirs(lot_dir, exist_ok=True)
        ext = os.path.splitext(src_path)[1]
        dst = os.path.join(lot_dir, f"{idx}{ext}")
        shutil.copy2(src_path, dst)
        return dst

    def _generate_receipt(self):
        temp_id = self.edit_temp_id.text().strip()
        name = self.edit_name.text().strip()
        if not temp_id or not name:
            QMessageBox.warning(self, "提示", "请至少填写临时编号和名称后再生成收据")
            return

        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.units import mm
            from reportlab.pdfgen import canvas as pdf_canvas
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
        except ImportError:
            QMessageBox.warning(self, "依赖缺失",
                                "生成PDF需要reportlab库，请运行: pip install reportlab")
            return

        font_path = self._find_chinese_font()
        if font_path:
            try:
                pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
                font_name = 'ChineseFont'
            except Exception:
                font_name = 'Helvetica'
        else:
            font_name = 'Helvetica'

        save_path, _ = QFileDialog.getSaveFileName(
            self, "保存征集收据", f"征集收据_{temp_id}.pdf", "PDF文件 (*.pdf)")
        if not save_path:
            return

        c = pdf_canvas.Canvas(save_path, pagesize=A4)
        w, h = A4
        y = h - 30 * mm

        c.setFont(font_name, 20)
        c.drawCentredString(w / 2, y, "拍品征集收据")
        y -= 10 * mm

        c.setStrokeColorRGB(0.55, 0.45, 0.33)
        c.setLineWidth(1.5)
        c.line(20 * mm, y, w - 20 * mm, y)
        y -= 12 * mm

        c.setFont(font_name, 11)
        fields = [
            ("临时编号", temp_id),
            ("拍品名称", name),
            ("年代", self.edit_era.text().strip()),
            ("材质", self.edit_material.text().strip()),
            ("估价区间", f"¥{self.spin_low.value():,.2f} — ¥{self.spin_high.value():,.2f}"),
            ("委托人", self.edit_consignor.text().strip()),
            ("联系电话", self.edit_phone.text().strip()),
            ("身份证号", self.edit_id_number.text().strip()),
            ("描述", self.edit_desc.toPlainText().strip()),
        ]
        for label, value in fields:
            c.setFont(font_name, 11)
            c.drawString(25 * mm, y, f"{label}:")
            c.drawString(55 * mm, y, str(value) if value else "—")
            y -= 8 * mm

        y -= 5 * mm
        c.setFont(font_name, 10)
        c.drawString(25 * mm, y, f"开具日期: {datetime.now().strftime('%Y年%m月%d日')}")
        y -= 15 * mm
        c.drawString(25 * mm, y, "委托人签字: ________________")
        c.drawString(110 * mm, y, "经办人签字: ________________")

        c.save()
        QMessageBox.information(self, "成功", f"收据已保存至:\n{save_path}")

    @staticmethod
    def _find_chinese_font():
        candidates = [
            "C:/Windows/Fonts/simhei.ttf",
            "C:/Windows/Fonts/simsun.ttc",
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/msyhbd.ttc",
        ]
        for f in candidates:
            if os.path.exists(f):
                return f
        return None

    def load_lot(self, lot_id):
        lot = LotDB.get_lot(lot_id)
        if not lot:
            return
        self._current_lot_id = lot_id
        self.edit_temp_id.setText(lot["temp_id"])
        self.edit_name.setText(lot["name"])
        self.edit_era.setText(lot["era"] or "")
        self.edit_material.setText(lot["material"] or "")
        self.spin_low.setValue(lot["estimate_low"])
        self.spin_high.setValue(lot["estimate_high"])
        self.edit_consignor.setText(lot["consignor_name"] or "")
        self.edit_phone.setText(lot["consignor_phone"] or "")
        self.edit_id_number.setText(lot["consignor_id_number"] or "")
        self.edit_desc.setPlainText(lot["description"] or "")

        self._image_paths.clear()
        self.image_list.clear()
        images = LotImageDB.get_images(lot_id)
        for img in images:
            self._image_paths.append(img["file_path"])
            self._add_image_item(img["file_path"])

    def _clear_form(self):
        self._current_lot_id = None
        self.edit_temp_id.clear()
        self.edit_name.clear()
        self.edit_era.clear()
        self.edit_material.clear()
        self.spin_low.setValue(0)
        self.spin_high.setValue(0)
        self.edit_consignor.clear()
        self.edit_phone.clear()
        self.edit_id_number.clear()
        self.edit_desc.clear()
        self._clear_images()


class LotListWidget(QWidget):
    lot_selected = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索编号/名称/委托人...")
        self.search_input.textChanged.connect(self._on_search)
        search_row.addWidget(self.search_input)
        layout.addLayout(search_row)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            ["临时编号", "名称", "年代", "材质", "估价区间", "委托人"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.cellDoubleClicked.connect(self._on_double_click)
        layout.addWidget(self.table)

        btn_row = QHBoxLayout()
        self.btn_refresh = QPushButton("刷新列表")
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_delete = QPushButton("删除选中")
        self.btn_delete.setObjectName("btnDanger")
        self.btn_delete.clicked.connect(self._delete_selected)
        btn_row.addWidget(self.btn_refresh)
        btn_row.addWidget(self.btn_delete)
        layout.addLayout(btn_row)

    def refresh(self):
        keyword = self.search_input.text().strip()
        lots = LotDB.search_lots(keyword) if keyword else LotDB.get_all_lots()
        self.table.setRowCount(len(lots))
        for row, lot in enumerate(lots):
            self.table.setItem(row, 0, QTableWidgetItem(lot["temp_id"]))
            self.table.setItem(row, 1, QTableWidgetItem(lot["name"]))
            self.table.setItem(row, 2, QTableWidgetItem(lot["era"] or ""))
            self.table.setItem(row, 3, QTableWidgetItem(lot["material"] or ""))
            est = f"¥{lot['estimate_low']:,.0f}—¥{lot['estimate_high']:,.0f}"
            self.table.setItem(row, 4, QTableWidgetItem(est))
            self.table.setItem(row, 5, QTableWidgetItem(lot["consignor_name"] or ""))
            self.table.item(row, 0).setData(Qt.UserRole, lot["id"])

    def _on_search(self):
        self.refresh()

    def _on_double_click(self, row, _col):
        item = self.table.item(row, 0)
        if item:
            lot_id = item.data(Qt.UserRole)
            self.lot_selected.emit(lot_id)

    def _delete_selected(self):
        rows = set(i.row() for i in self.table.selectedItems())
        if not rows:
            return
        reply = QMessageBox.question(
            self, "确认删除", f"确定删除选中的 {len(rows)} 条拍品记录？",
            QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        for row in rows:
            item = self.table.item(row, 0)
            if item:
                lot_id = item.data(Qt.UserRole)
                LotDB.delete_lot(lot_id)
        self.refresh()


class LotManagerWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QHBoxLayout(self)
        splitter = QSplitter(Qt.Horizontal)

        self.lot_list = LotListWidget()
        self.lot_list.lot_selected.connect(self._on_lot_selected)
        self.lot_form = LotFormWidget()
        self.lot_form.lot_saved.connect(self.lot_list.refresh)

        splitter.addWidget(self.lot_list)
        splitter.addWidget(self.lot_form)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)

        layout.addWidget(splitter)

    def refresh(self):
        self.lot_list.refresh()

    def _on_lot_selected(self, lot_id):
        self.lot_form.load_lot(lot_id)
