from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton, QLabel,
    QLineEdit, QTextEdit, QFormLayout, QListWidgetItem, QGroupBox, QInputDialog, QMessageBox,
    QFileDialog, QScrollArea, QSplitter, QSizePolicy, QMenu
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap, QIcon
from core_api import get_core
import db


class AlliancesTab(QWidget):
    def __init__(self):
        super().__init__()
        self.setLayout(QHBoxLayout())
        splitter = QSplitter()
        splitter.setOrientation(Qt.Horizontal)
        self.layout().addWidget(splitter)

        # Left pane: reload/new + list
        leftw = QWidget()
        leftw.setMinimumWidth(220)
        left = QVBoxLayout(leftw)
        header = QHBoxLayout()
        self.reload_btn = QPushButton("Reload")
        self.new_btn = QPushButton("New Alliance")
        header.addWidget(self.reload_btn)
        header.addWidget(self.new_btn)
        left.addLayout(header)
        self.list_widget = QListWidget()
        self.list_widget.setIconSize(QSize(24, 24))
        self.list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self.show_context_menu)
        left.addWidget(self.list_widget, 1)
        splitter.addWidget(leftw)

        # Right pane: scrollable form
        rightw = QWidget()
        self.form = QFormLayout(rightw)
        self.form.setLabelAlignment(Qt.AlignRight)
        self.form.setFormAlignment(Qt.AlignTop)
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        rightw.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(rightw)
        splitter.addWidget(scroll)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)

        self.name = QLineEdit()
        self.type = QLineEdit()
        self.start_date = QLineEdit()
        self.end_date = QLineEdit()
        self.notes = QTextEdit()
        self.notes.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.form.addRow("Name", self.name)
        self.form.addRow("Type", self.type)
        self.form.addRow("Start Date", self.start_date)
        self.form.addRow("End Date", self.end_date)
        self.form.addRow("Notes", self.notes)

        # Flag picker (like Countries)
        self.flag_label = QLabel("No flag selected")
        self.flag_btn = QPushButton("Select Flag")
        self.flag_btn.clicked.connect(self.select_flag)
        self.form.addRow("Flag Path", self.flag_label)
        self.form.addRow("", self.flag_btn)

        # Flag preview (like Countries)
        self.flag_preview = QLabel()
        self.flag_preview.setFixedHeight(90)
        self.flag_preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.flag_preview.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.form.addRow("Preview", self.flag_preview)

        self.members_box = QGroupBox("Members")
        self.members_box.setLayout(QVBoxLayout())
        self.members = QListWidget()
        self.member_add = QPushButton("+ Add Member")
        self.member_del = QPushButton("🗑 Remove Selected")
        self.members_box.layout().addWidget(self.members)
        self.members_box.layout().addWidget(self.member_add)
        self.members_box.layout().addWidget(self.member_del)
        self.form.addRow(self.members_box)

        actions = QHBoxLayout()
        self.save_btn = QPushButton("Save")
        self.delete_btn = QPushButton("Delete")
        actions.addWidget(self.save_btn)
        actions.addWidget(self.delete_btn)
        self.form.addRow(actions)

        # wiring
        self.current_id = None
        self.reload_btn.clicked.connect(self.refresh)
        self.new_btn.clicked.connect(self.clear_form)
        self.list_widget.itemClicked.connect(self.load_selected)
        self.save_btn.clicked.connect(self.save)
        self.delete_btn.clicked.connect(self.delete_current)
        self.member_add.clicked.connect(self.add_member)
        self.member_del.clicked.connect(self.remove_member)

        self.refresh()

    def show_context_menu(self, pos):
        item = self.list_widget.itemAt(pos)
        if not item:
            return
        aid = item.data(Qt.UserRole)
        menu = QMenu(self)
        act_open = menu.addAction("Open")
        act_delete = menu.addAction("Delete Alliance…")
        action = menu.exec(self.list_widget.mapToGlobal(pos))
        if action == act_open:
            self.load_selected(item)
        elif action == act_delete:
            # Confirm and delete
            if QMessageBox.question(self, "Delete Alliance", "Are you sure?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
                db.delete_alliance(aid)
                self.clear_form()
                self.refresh()

    def refresh(self):
        self.list_widget.clear()
        for a in db.list_alliances():
            it = QListWidgetItem(a["name"])
            # Try add flag icon if available
            flag_path = (a.get("flag_path") or "").strip()
            if flag_path and flag_path.lower() != "no flag selected":
                try:
                    pm = QPixmap(flag_path)
                    if not pm.isNull():
                        it.setIcon(QIcon(pm.scaled(24, 24, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
                except Exception:
                    pass
            it.setData(Qt.UserRole, a["id"])
            self.list_widget.addItem(it)

    def clear_form(self):
        self.current_id = None
        self.name.clear()
        self.type.clear()
        self.start_date.clear()
        self.end_date.clear()
        self.notes.clear()
        self.flag_label.setText("No flag selected")
        self.flag_preview.clear()
        self.members.clear()

    def load_selected(self, item):
        aid = item.data(Qt.UserRole)
        a = db.get_alliance(aid)
        if not a:
            return
        self.current_id = aid
        self.name.setText(a.get("name", ""))
        self.type.setText(a.get("type", ""))
        self.start_date.setText(a.get("start_date", ""))
        self.end_date.setText(a.get("end_date", ""))
        self.notes.setPlainText(a.get("notes", "") or "")
        self.flag_label.setText(a.get("flag_path") or "No flag selected")
        self._set_flag_preview(a.get("flag_path") or "")
        self.members.clear()
        for m in db.list_alliance_members(aid):
            it = QListWidgetItem(m.get("country_name") or str(m.get("country_id")))
            it.setData(Qt.UserRole, m.get("country_id"))
            self.members.addItem(it)

    def _set_flag_preview(self, path: str):
        try:
            if path and path.lower() != "no flag selected":
                pm = QPixmap(path)
                if not pm.isNull():
                    self.flag_preview.setPixmap(pm.scaledToHeight(90, Qt.SmoothTransformation))
                    return
        except Exception:
            pass
        self.flag_preview.clear()

    def save(self):
        name = self.name.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing", "Alliance name is required.")
            return
        data = {
            "name": name,
            "type": self.type.text().strip(),
            "start_date": self.start_date.text().strip(),
            "end_date": self.end_date.text().strip(),
            "notes": self.notes.toPlainText().strip(),
            "flag_path": self.flag_label.text() if self.flag_label.text() != "No flag selected" else None,
        }
        if self.current_id:
            db.update_alliance(self.current_id, data)
            aid = self.current_id
            core = get_core()
            if core:
                core.signals.alliance_changed.emit(int(aid), 'update')
        else:
            aid = db.add_alliance(data)
            self.current_id = aid
            core = get_core()
            if core and aid is not None:
                core.signals.alliance_changed.emit(int(aid), 'add')
        ids = []
        for i in range(self.members.count()):
            ids.append(self.members.item(i).data(Qt.UserRole))
        db.set_alliance_members(aid, ids)
        self.refresh()

    def delete_current(self):
        if not self.current_id:
            return
        if QMessageBox.question(self, "Delete Alliance", "Are you sure?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            db.delete_alliance(self.current_id)
            core = get_core()
            if core:
                core.signals.alliance_changed.emit(int(self.current_id), 'delete')
            self.clear_form()
            self.refresh()

    def add_member(self):
        exclude = set()
        for i in range(self.members.count()):
            exclude.add(self.members.item(i).data(Qt.UserRole))
        choices = [(c["name"], c["id"]) for c in db.list_countries() if c["id"] not in exclude]
        if not choices:
            QMessageBox.information(self, "No Countries", "No available countries to add.")
            return
        names = [n for n, _ in choices]
        name, ok = QInputDialog.getItem(self, "Add Member", "Country:", names, editable=False)
        if not ok:
            return
        cid = next(cid for n, cid in choices if n == name)
        it = QListWidgetItem(name)
        it.setData(Qt.UserRole, cid)
        self.members.addItem(it)

    def remove_member(self):
        row = self.members.currentRow()
        if row >= 0:
            self.members.takeItem(row)

    def select_flag(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Flag Image", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if path:
            self.flag_label.setText(path)
            self._set_flag_preview(path)
