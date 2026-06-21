from PySide6.QtWidgets import (
    QMainWindow, QTabWidget, QWidget, QLabel,
    QVBoxLayout, QHBoxLayout, QStatusBar
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFont, QIcon

from lot_manager import LotManagerWidget
from schedule_manager import ScheduleManagerWidget
from bidder_manager import BidderManagerWidget
from database import init_db, LotDB, ExhibitionDB, BidderDB


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("拍卖行拍品征集与预展管理系统")
        self.setMinimumSize(1200, 750)
        self.resize(1400, 850)
        self._init_ui()
        self._init_status_bar()
        self._refresh_stats()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        header = QWidget()
        header.setFixedHeight(52)
        header.setObjectName("appHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 0, 20, 0)

        title = QLabel("拍卖行拍品征集与预展管理系统")
        title.setObjectName("headerTitle")
        header_layout.addWidget(title)
        header_layout.addStretch()

        main_layout.addWidget(header)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("mainTabs")

        self.lot_manager = LotManagerWidget()
        self.schedule_manager = ScheduleManagerWidget()
        self.bidder_manager = BidderManagerWidget()

        self.tabs.addTab(self.lot_manager, "拍品录入")
        self.tabs.addTab(self.schedule_manager, "预展排期")
        self.tabs.addTab(self.bidder_manager, "竞买人登记")

        self.tabs.currentChanged.connect(self._on_tab_changed)
        main_layout.addWidget(self.tabs)

    def _init_status_bar(self):
        self.statusBar().showMessage("就绪")
        self.statusBar().setStyleSheet("""
            QStatusBar {
                background-color: #3C2F2F;
                color: #FAF8F5;
                font-size: 12px;
                padding: 4px 12px;
            }
        """)

    def _refresh_stats(self):
        lot_count = len(LotDB.get_all_lots())
        exh_count = len(ExhibitionDB.get_all_exhibitions())
        bidder_count = len(BidderDB.get_all_bidders())
        self.statusBar().showMessage(
            f"拍品: {lot_count}  |  预展排期: {exh_count}  |  竞买人: {bidder_count}")

    def _on_tab_changed(self, index):
        if index == 0:
            self.lot_manager.refresh()
        elif index == 1:
            self.schedule_manager.refresh()
        elif index == 2:
            self.bidder_manager.refresh()
        self._refresh_stats()

    def showEvent(self, event):
        super().showEvent(event)
        self.lot_manager.refresh()
        self._refresh_stats()
