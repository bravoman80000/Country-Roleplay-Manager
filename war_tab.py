from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton, QLabel,
    QLineEdit, QTextEdit, QComboBox, QSpinBox, QFormLayout, QMessageBox,
    QListWidgetItem, QGroupBox,  QInputDialog, QScrollArea, QSplitter, QSizePolicy, QMenu,
    QGridLayout, QFrame
)
from PySide6.QtCore import Qt
from core_api import get_core
from war_bar_widget import WarBarWidget
import json
import db

def mode_to_code(text):
    t = (text or "").strip().lower()
    return "oneway" if "one" in t else "pushpull"

def code_to_mode(code):
    return "One Way" if code == "oneway" else "Push-Pull"

def is_concluded(status):
    s = (status or "").strip().lower()
    return s in ["repelled", "peace proposed", "concluded", "ceased", "ended"]

class WarTab(QWidget):
    def __init__(self):
        super().__init__()
        main_splitter = QSplitter()
        main_splitter.setOrientation(Qt.Horizontal)
        self.setLayout(QHBoxLayout())
        self.layout().addWidget(main_splitter)

        # Left panel with Reload + list
        self.left_panel = QWidget()
        self.left_panel.setMinimumWidth(220)
        self.left_layout = QVBoxLayout(self.left_panel)
        self.reload_btn = QPushButton("Reload")
        self.left_layout.addWidget(self.reload_btn)
        self.war_list = QListWidget()
        self.war_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.war_list.customContextMenuRequested.connect(self.show_list_menu)
        self.left_layout.addWidget(self.war_list, 1)
        main_splitter.addWidget(self.left_panel)

        # Right panel: scrollable form
        self.form_widget = QWidget()
        self.form_layout = QFormLayout(self.form_widget)
        self.form_layout.setLabelAlignment(Qt.AlignRight)
        self.form_layout.setFormAlignment(Qt.AlignTop)
        self.form_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.form_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.form_widget)
        main_splitter.addWidget(scroll)
        main_splitter.setStretchFactor(0, 1)
        main_splitter.setStretchFactor(1, 3)

        self.name = QLineEdit()
        self.start_date = QLineEdit()
        self.attacker = QComboBox()
        self.defender = QComboBox()
        self.score_mode = QComboBox()
        self.score_mode.addItems(["Push-Pull", "One Way"])
        self.war_score = QSpinBox()
        self.war_score.setRange(-100, 100)
        self.failure_threshold = QSpinBox()
        self.failure_threshold.setRange(-100, 0)
        self.failure_warning = QLabel("")
        self.failure_warning.setStyleSheet("color: red; font-weight: bold;")
        self.war_bar = WarBarWidget()
        self.status = QLineEdit()
        self.notes = QTextEdit()
        self.notes.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        self.form_layout.addRow("War Name", self.name)
        self.form_layout.addRow("Start Date", self.start_date)
        self.form_layout.addRow("Attacker", self.attacker)
        self.form_layout.addRow("Defender", self.defender)
        self.form_layout.addRow("Score Mode", self.score_mode)
        self.form_layout.addRow("War Score", self.war_score)
        self.form_layout.addRow("Failure Threshold", self.failure_threshold)
        self.form_layout.addRow("", self.failure_warning)
        self.form_layout.addRow("War Bar", self.war_bar)
        
        # Participants (allies on each side)
        self.participants_box = QGroupBox("Participants")
        parts_layout = QHBoxLayout(self.participants_box)
        # Attacker side
        self.attacker_box = QGroupBox("Attacker Allies")
        self.attacker_box.setLayout(QVBoxLayout())
        self.attacker_allies = QListWidget()
        self.attacker_add_btn = QPushButton("+ Add Ally")
        self.attacker_del_btn = QPushButton("🗑 Remove Selected")
        self.attacker_box.layout().addWidget(self.attacker_allies)
        self.attacker_box.layout().addWidget(self.attacker_add_btn)
        self.attacker_box.layout().addWidget(self.attacker_del_btn)
        self.attacker_import_btn = QPushButton("Import Alliances…")
        self.attacker_box.layout().addWidget(self.attacker_import_btn)
        parts_layout.addWidget(self.attacker_box)
        # Defender side
        self.defender_box = QGroupBox("Defender Allies")
        self.defender_box.setLayout(QVBoxLayout())
        self.defender_allies = QListWidget()
        self.defender_add_btn = QPushButton("+ Add Ally")
        self.defender_del_btn = QPushButton("🗑 Remove Selected")
        self.defender_box.layout().addWidget(self.defender_allies)
        self.defender_box.layout().addWidget(self.defender_add_btn)
        self.defender_box.layout().addWidget(self.defender_del_btn)
        self.defender_import_btn = QPushButton("Import Alliances…")
        self.defender_box.layout().addWidget(self.defender_import_btn)
        parts_layout.addWidget(self.defender_box)
        self.form_layout.addRow(self.participants_box)
        # Power overview
        self.power_box = QGroupBox("Power Overview (incl. allies)")
        self.power_box.setLayout(QVBoxLayout())
        self.power_box.layout().setContentsMargins(8, 6, 8, 6)
        self.power_grid = QGridLayout()
        self.power_grid.setContentsMargins(6, 2, 6, 2)
        self.power_grid.setHorizontalSpacing(8)
        self.power_grid.setVerticalSpacing(2)
        # Headers
        hdr_empty = QLabel("")
        hdr_att = QLabel("Attacker")
        hdr_def = QLabel("Defender")
        font = hdr_att.font(); font.setBold(True)
        hdr_att.setFont(font); hdr_def.setFont(font)
        hdr_att.setAlignment(Qt.AlignCenter)
        hdr_def.setAlignment(Qt.AlignCenter)
        self.power_grid.addWidget(hdr_empty, 0, 0)
        self.power_grid.addWidget(hdr_att, 0, 1)
        self.power_grid.addWidget(hdr_def, 0, 2)
        # Header separator
        sep_header = QFrame(); sep_header.setFrameShape(QFrame.HLine); sep_header.setFrameShadow(QFrame.Plain)
        self.power_grid.addWidget(sep_header, 1, 0, 1, 3)
        # Rows
        self.power_attacker_labels = {}
        self.power_defender_labels = {}
        rows = [
            ("count", "Countries"),
            ("population", "Population"),
            ("gdp", "GDP"),
            ("budget", "Budget"),
            ("military_size", "Military"),
            ("naval_capacity", "Naval"),
            ("exosphere_cap", "Exosphere"),
            ("development", "Dev (avg)"),
            ("power_index", "Power Index"),
        ]
        r = 2  # start after header separator
        for idx, (key, label) in enumerate(rows):
            # metric label
            ml = QLabel(label + ":")
            self.power_grid.addWidget(ml, r, 0)
            # values
            la = QLabel("-"); ld = QLabel("-")
            la.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            ld.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.power_attacker_labels[key] = la
            self.power_defender_labels[key] = ld
            self.power_grid.addWidget(la, r, 1)
            self.power_grid.addWidget(ld, r, 2)
            r += 1
            # Themed horizontal separator after each metric row (except last)
            if idx < len(rows) - 1:
                sep = QFrame(); sep.setFrameShape(QFrame.HLine); sep.setFrameShadow(QFrame.Plain)
                self.power_grid.addWidget(sep, r, 0, 1, 3)
                r += 1
        self.power_box.layout().addLayout(self.power_grid)
        self.form_layout.addRow(self.power_box)
        self.form_layout.addRow("Status", self.status)
        self.form_layout.addRow("Notes", self.notes)

        self.theaters_box = QGroupBox("Theaters")
        self.theaters_layout = QVBoxLayout(self.theaters_box)
        self.theaters_list = QListWidget()
        self.theaters_list.itemDoubleClicked.connect(self.edit_theater_dialog)
        self.theaters_add = QPushButton("+ Add Theater")
        self.theaters_del = QPushButton("🗑 Remove Selected")
        self.theaters_layout.addWidget(self.theaters_list)
        self.theaters_layout.addWidget(self.theaters_add)
        self.theaters_layout.addWidget(self.theaters_del)
        self.form_layout.addRow(self.theaters_box)

        self.theaters_add.clicked.connect(self.add_theater)
        self.theaters_del.clicked.connect(self.remove_selected_theater)

        buttons = QHBoxLayout()
        self.save_btn = QPushButton("Save War")
        self.new_btn = QPushButton("New")
        self.attacker_victory_btn = QPushButton("Attacker Victory")
        self.defender_victory_btn = QPushButton("Defender Victory")
        buttons.addWidget(self.save_btn)
        buttons.addWidget(self.new_btn)
        buttons.addWidget(self.attacker_victory_btn)
        buttons.addWidget(self.defender_victory_btn)
        self.form_layout.addRow(buttons)

        self.save_btn.clicked.connect(self.save_war)
        self.new_btn.clicked.connect(self.clear_form)
        self.attacker_victory_btn.clicked.connect(lambda: self.set_victory("attacker"))
        self.defender_victory_btn.clicked.connect(lambda: self.set_victory("defender"))
        self.reload_btn.clicked.connect(self.refresh)
        self.score_mode.currentTextChanged.connect(self.update_score_mode_display)
        self.war_score.valueChanged.connect(self.update_score_mode_display)
        # Sync bar wheel changes back to the spinbox
        self.war_bar.scoreChanged.connect(self.war_score.setValue)
        # Allies signals
        self.attacker_add_btn.clicked.connect(lambda: self.add_ally(side="attacker"))
        self.attacker_del_btn.clicked.connect(lambda: self.remove_selected_ally(side="attacker"))
        self.defender_add_btn.clicked.connect(lambda: self.add_ally(side="defender"))
        self.defender_del_btn.clicked.connect(lambda: self.remove_selected_ally(side="defender"))
        self.attacker_import_btn.clicked.connect(lambda: self.import_alliances(side="attacker"))
        self.defender_import_btn.clicked.connect(lambda: self.import_alliances(side="defender"))

        # --- Label tooltips ---
        self.form_layout.labelForField(self.name).setToolTip("Enter the title of the conflict.")
        self.form_layout.labelForField(self.start_date).setToolTip("Optional: YYYY-MM-DD or narrative description.")
        self.form_layout.labelForField(self.attacker).setToolTip("Select the primary initiating country or alliance (attacker).")
        self.form_layout.labelForField(self.defender).setToolTip("Select the primary responding country or alliance (defender).")
        self.form_layout.labelForField(self.score_mode).setToolTip("Push-Pull: both sides can gain/lose. One Way: attacker pushes from 0 to 100.")
        self.form_layout.labelForField(self.war_score).setToolTip("Tracks progress from -100 to +100 (Push-Pull) or 0 to 100 (One Way).")
        self.form_layout.labelForField(self.failure_threshold).setToolTip("One Way only: if the score drops below this value, the attacker is repelled.")
        self.form_layout.labelForField(self.war_bar).setToolTip("Visual war progress with flags; green = attacker push, red = defender push.")
        self.form_layout.labelForField(self.status).setToolTip("Text status, e.g., Ongoing, Peace Proposed, Repelled.")
        self.form_layout.labelForField(self.notes).setToolTip("Optional: write events, terms, or contextual info here.")
        self.theaters_box.setToolTip("Add areas of operation, fronts, or named regions of fighting.")

        self.current_id = None
        self.war_list.itemClicked.connect(self.load_selected_war)
        # Update bar when changing attacker/defender selection
        self.attacker.currentIndexChanged.connect(self.update_score_mode_display)
        self.defender.currentIndexChanged.connect(self.update_score_mode_display)
        # Recompute power overview on changes
        self.attacker.currentIndexChanged.connect(self.compute_power_overview)
        self.defender.currentIndexChanged.connect(self.compute_power_overview)
        self.refresh()
        # Ensure failure threshold visibility is correct on startup
        self.update_score_mode_display()
        self.compute_power_overview()

    def refresh(self):
        self.war_list.clear()
        self._populate_entity_combo(self.attacker)
        self._populate_entity_combo(self.defender)
        for w in db.list_wars():
            label = f"{w['name']} ({w['status']})"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, w)
            self.war_list.addItem(item)

    def set_combo_entity(self, combo, etype, eid):
        for i in range(combo.count()):
            data = combo.itemData(i)
            if isinstance(data, dict) and data.get("type") == etype and data.get("id") == eid:
                combo.setCurrentIndex(i)
                return

    def load_selected_war(self, item):
        w = item.data(Qt.UserRole)
        self.current_id = w["id"]
        self.name.setText(w.get("name", ""))
        self.start_date.setText(w.get("start_date", ""))
        atype = w.get("attacker_entity_type") or ("country" if w.get("attacker_id") else None)
        aid = w.get("attacker_entity_id") or w.get("attacker_id")
        dtype = w.get("defender_entity_type") or ("country" if w.get("defender_id") else None)
        did = w.get("defender_entity_id") or w.get("defender_id")
        if atype and aid is not None:
            self.set_combo_entity(self.attacker, atype, aid)
        if dtype and did is not None:
            self.set_combo_entity(self.defender, dtype, did)
        self.score_mode.setCurrentText(code_to_mode(w.get("score_mode", "pushpull")))
        self.war_score.setValue(int(w.get("war_score", 0)))
        self.failure_threshold.setValue(int(w.get("failure_threshold", -25)))
        self.status.setText(w.get("status", "Ongoing"))
        self.notes.setPlainText(w.get("notes", "") or "")
        self.theaters_list.clear()
        # Load allies
        self.attacker_allies.clear()
        self.defender_allies.clear()
        try:
            a_allies = json.loads(w.get("attacker_allies") or "[]")
            d_allies = json.loads(w.get("defender_allies") or "[]")
            for cid in a_allies:
                name = self._country_name(cid)
                if name:
                    it = QListWidgetItem(name)
                    it.setData(Qt.UserRole, cid)
                    self.attacker_allies.addItem(it)
            for cid in d_allies:
                name = self._country_name(cid)
                if name:
                    it = QListWidgetItem(name)
                    it.setData(Qt.UserRole, cid)
                    self.defender_allies.addItem(it)
        except Exception:
            pass
        try:
            theaters = json.loads(w.get("theaters") or "[]")
            for t in theaters:
                label = t["name"]
                if t.get("notes"):
                    label += f" — {t['notes']}"
                item = QListWidgetItem(label)
                item.setData(Qt.UserRole, t)
                self.theaters_list.addItem(item)
        except Exception:
            pass
        self.update_score_mode_display()

    def clear_form(self):
        self.current_id = None
        self.name.clear()
        self.start_date.clear()
        # Try to select first valid entries (skip headers if present)
        if self.attacker.count() > 1:
            self.attacker.setCurrentIndex(1)
        else:
            self.attacker.setCurrentIndex(0)
        if self.defender.count() > 1:
            self.defender.setCurrentIndex(1)
        else:
            self.defender.setCurrentIndex(0)
        self.score_mode.setCurrentIndex(0)
        self.war_score.setValue(0)
        self.failure_threshold.setValue(-25)
        self.status.setText("Ongoing")
        self.notes.clear()
        self.failure_warning.setText("")
        self.theaters_list.clear()
        self.attacker_allies.clear()
        self.defender_allies.clear()
        # Reset bar
        self.war_bar.set_data(
            self._entity_flag_path(self.attacker.currentData()),
            self._entity_flag_path(self.defender.currentData()),
            0,
        )
        self.compute_power_overview()

    def show_list_menu(self, pos):
        item = self.war_list.itemAt(pos)
        if not item:
            return
        w = item.data(Qt.UserRole) or {}
        wid = w.get("id")
        menu = QMenu(self)
        act_open = menu.addAction("Open")
        act_delete = menu.addAction("Delete War…")
        action = menu.exec(self.war_list.mapToGlobal(pos))
        if action == act_open:
            self.load_selected_war(item)
        elif action == act_delete and wid:
            if QMessageBox.question(self, "Delete War", "Are you sure?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
                db.delete_war(wid)
                core = get_core()
                if core:
                    core.signals.war_changed.emit(int(wid), 'delete')
                self.clear_form()
                self.refresh()

    def collect_theaters(self):
        theaters = []
        for i in range(self.theaters_list.count()):
            item = self.theaters_list.item(i)
            data = item.data(Qt.UserRole)
            if isinstance(data, dict):
                theaters.append(data)
        return json.dumps(theaters)

    def _country_name(self, cid):
        for c in db.list_countries():
            if c["id"] == cid:
                return c["name"]
        return ""

    def _available_countries(self, exclude_ids):
        items = []
        for c in db.list_countries():
            if c["id"] not in exclude_ids:
                items.append((c["name"], c["id"]))
        return items

    def add_ally(self, side="attacker"):
        exclude = set()
        a_data = self.attacker.currentData()
        d_data = self.defender.currentData()
        if isinstance(a_data, dict) and a_data.get("type") == "country":
            exclude.add(a_data.get("id"))
        if isinstance(d_data, dict) and d_data.get("type") == "country":
            exclude.add(d_data.get("id"))
        # Exclude already selected allies
        if side == "attacker":
            for i in range(self.attacker_allies.count()):
                exclude.add(self.attacker_allies.item(i).data(Qt.UserRole))
        else:
            for i in range(self.defender_allies.count()):
                exclude.add(self.defender_allies.item(i).data(Qt.UserRole))
        choices = self._available_countries(exclude)
        if not choices:
            QMessageBox.information(self, "No Countries", "No available countries to add.")
            return
        names = [n for n, _ in choices]
        name, ok = QInputDialog.getItem(self, "Choose Country", "Country:", names, editable=False)
        if not ok:
            return
        cid = next(cid for n, cid in choices if n == name)
        item = QListWidgetItem(name)
        item.setData(Qt.UserRole, cid)
        if side == "attacker":
            self.attacker_allies.addItem(item)
        else:
            self.defender_allies.addItem(item)
        self.compute_power_overview()

    def remove_selected_ally(self, side="attacker"):
        lst = self.attacker_allies if side == "attacker" else self.defender_allies
        row = lst.currentRow()
        if row >= 0:
            lst.takeItem(row)
        self.compute_power_overview()

    def add_theater(self):
        name, notes = "Unnamed Theater", ""
        item = QListWidgetItem(name)
        item.setData(Qt.UserRole, {"name": name, "notes": notes})
        self.theaters_list.addItem(item)

    def remove_selected_theater(self):
        row = self.theaters_list.currentRow()
        if row >= 0:
            self.theaters_list.takeItem(row)

    def save_war(self):
        if not self.name.text().strip():
            QMessageBox.warning(self, "Missing", "Name is required.")
            return
        a_data = self.attacker.currentData()
        d_data = self.defender.currentData()
        # Legacy ids only when entity is a country
        attacker_id_legacy = a_data.get("id") if isinstance(a_data, dict) and a_data.get("type") == "country" else None
        defender_id_legacy = d_data.get("id") if isinstance(d_data, dict) and d_data.get("type") == "country" else None
        data = {
            "name": self.name.text().strip(),
            "start_date": self.start_date.text().strip(),
            "attacker_id": attacker_id_legacy,
            "defender_id": defender_id_legacy,
            "attacker_entity_type": a_data.get("type") if isinstance(a_data, dict) else None,
            "attacker_entity_id": a_data.get("id") if isinstance(a_data, dict) else None,
            "defender_entity_type": d_data.get("type") if isinstance(d_data, dict) else None,
            "defender_entity_id": d_data.get("id") if isinstance(d_data, dict) else None,
            "attacker_allies": self.collect_allies_ids(self.attacker_allies),
            "defender_allies": self.collect_allies_ids(self.defender_allies),
            "score_mode": mode_to_code(self.score_mode.currentText()),
            "war_score": self.war_score.value(),
            "failure_threshold": self.failure_threshold.value(),
            "status": self.status.text().strip(),
            "notes": self.notes.toPlainText().strip(),
            "theaters": self.collect_theaters()
        }
        if self.current_id:
            db.update_war(self.current_id, data)
            core = get_core()
            if core:
                core.signals.war_changed.emit(int(self.current_id), 'update')
        else:
            new_id = db.add_war(data)
            core = get_core()
            if core and new_id is not None:
                core.signals.war_changed.emit(int(new_id), 'add')
        self.clear_form()
        self.refresh()

    def collect_allies_ids(self, lst):
        ids = []
        for i in range(lst.count()):
            ids.append(lst.item(i).data(Qt.UserRole))
        return json.dumps(ids)

    def import_alliances(self, side="attacker"):
        # Pick base entity by side
        base = self.attacker.currentData() if side == "attacker" else self.defender.currentData()
        alliances = []
        if not isinstance(base, dict):
            return
        if base.get("type") == "country":
            base_cid = base.get("id")
            if not base_cid:
                return
            alliances = db.list_alliances_for_country(base_cid)
        elif base.get("type") == "alliance":
            a = db.get_alliance(base.get("id"))
            if a:
                alliances = [a]
        if not alliances:
            QMessageBox.information(self, "No Alliances", "This country has no alliances.")
            return
        names = [a["name"] for a in alliances]
        names_with_all = ["All (merge)"] + names
        choice, ok = QInputDialog.getItem(self, "Import Alliances", "Choose alliance:", names_with_all, editable=False)
        if not ok:
            return
        chosen = alliances if choice.startswith("All") else [a for a in alliances if a["name"] == choice]
        # Build exclude set
        exclude = set()
        a_data = self.attacker.currentData()
        d_data = self.defender.currentData()
        if isinstance(a_data, dict) and a_data.get("type") == "country":
            exclude.add(a_data.get("id"))
        if isinstance(d_data, dict) and d_data.get("type") == "country":
            exclude.add(d_data.get("id"))
        if side == "attacker":
            for i in range(self.attacker_allies.count()):
                exclude.add(self.attacker_allies.item(i).data(Qt.UserRole))
            target_list = self.attacker_allies
        else:
            for i in range(self.defender_allies.count()):
                exclude.add(self.defender_allies.item(i).data(Qt.UserRole))
            target_list = self.defender_allies
        # Merge members
        added = 0
        for a in chosen:
            for m in db.list_alliance_members(a["id"]):
                cid = m["country_id"]
                if cid in exclude:
                    continue
                name = m.get("country_name") or str(cid)
                it = QListWidgetItem(name)
                it.setData(Qt.UserRole, cid)
                target_list.addItem(it)
                exclude.add(cid)
                added += 1
        if added == 0:
            QMessageBox.information(self, "No Members Added", "No new members to add from selected alliances.")
        self.compute_power_overview()

    def set_victory(self, side):
        if not self.current_id:
            return
        if side == "attacker":
            self.status.setText("Attacker Victory")
        else:
            self.status.setText("Defender Victory")
        self.save_war()

    def update_score_mode_display(self):
        mode = mode_to_code(self.score_mode.currentText())
        score = self.war_score.value()
        threshold = self.failure_threshold.value()
        # Show/Hide failure threshold and warning for One Way only
        is_oneway = (mode == "oneway")
        thr_label = self.form_layout.labelForField(self.failure_threshold)
        if thr_label is not None:
            thr_label.setVisible(is_oneway)
        self.failure_threshold.setVisible(is_oneway)
        self.failure_warning.setVisible(is_oneway)
        if mode == "oneway" and score < threshold:
            self.failure_warning.setText("⚠ Attacker has been repelled (auto)")
        else:
            self.failure_warning.setText("")
        # Update visual bar
        self.war_bar.set_mode(mode)
        self.war_bar.set_data(
            self._entity_flag_path(self.attacker.currentData()),
            self._entity_flag_path(self.defender.currentData()),
            score,
        )
        # Also update power overview
        self.compute_power_overview()

    # Internal helper for brevity
    def _entity_flag_path(self, data):
        # data is a dict like {type: 'country'|'alliance'|'header', id: int}
        if isinstance(data, dict):
            if data.get("type") == "country":
                cid = data.get("id")
                for c in db.list_countries():
                    if c["id"] == cid:
                        return c.get("flag_path", "")
            elif data.get("type") == "alliance":
                a = db.get_alliance(data.get("id"))
                if a:
                    return a.get("flag_path", "") or ""
        return ""

    def _populate_entity_combo(self, combo: QComboBox):
        combo.clear()
        # Nations header
        combo.addItem("— Nations —", {"type": "header"})
        self._disable_combo_row(combo, 0)
        for c in db.list_countries():
            combo.addItem(c["name"], {"type": "country", "id": c["id"]})
        # Separator
        combo.insertSeparator(combo.count())
        # Alliances header
        combo.addItem("— Alliances —", {"type": "header"})
        self._disable_combo_row(combo, combo.count() - 1)
        for a in db.list_alliances():
            combo.addItem(a["name"], {"type": "alliance", "id": a["id"]})

    def _disable_combo_row(self, combo: QComboBox, row: int):
        try:
            # Disable selection of header rows
            combo.setItemData(row, 0, Qt.UserRole - 1)
        except Exception:
            pass

    def edit_theater_dialog(self, item):
        data = item.data(Qt.UserRole) or {}
        current_name = data.get("name", "Unnamed Theater")
        current_notes = data.get("notes", "")

        name, ok = QInputDialog.getText(self, "Edit Theater Name", "Theater Name:", text=current_name)
        if not ok or not name.strip():
            return

        notes, _ = QInputDialog.getText(self, "Edit Theater Notes", "Optional Notes:", text=current_notes)

        new_data = {"name": name.strip(), "notes": notes.strip()}
        label = new_data["name"]
        if new_data["notes"]:
            label += f" — {new_data['notes']}"
        item.setText(label)
        item.setData(Qt.UserRole, new_data)

    def _collect_side_country_ids(self, entity_data, allies_list):
        ids = set()
        # Base entity
        if isinstance(entity_data, dict):
            if entity_data.get("type") == "country" and entity_data.get("id"):
                ids.add(entity_data.get("id"))
            elif entity_data.get("type") == "alliance" and entity_data.get("id"):
                for m in db.list_alliance_members(entity_data.get("id")):
                    ids.add(m.get("country_id"))
        # Allies from list widget
        for i in range(allies_list.count()):
            cid = allies_list.item(i).data(Qt.UserRole)
            if cid:
                ids.add(cid)
        return ids

    def compute_power_overview(self):
        # Build quick lookup
        countries = db.list_countries()
        by_id = {c["id"]: c for c in countries}

        a_ids = self._collect_side_country_ids(self.attacker.currentData(), self.attacker_allies)
        d_ids = self._collect_side_country_ids(self.defender.currentData(), self.defender_allies)

        def summarize(ids):
            s = {
                "count": 0,
                "population": 0,
                "gdp": 0,
                "budget": 0,
                "military_size": 0,
                "naval_capacity": 0,
                "exosphere_cap": 0,
                "dev_sum": 0,
                "dev_count": 0,
            }
            for cid in ids:
                c = by_id.get(cid)
                if not c:
                    continue
                s["count"] += 1
                s["population"] += c.get("population") or 0
                s["gdp"] += c.get("gdp") or 0
                s["budget"] += c.get("budget") or 0
                s["military_size"] += c.get("military_size") or 0
                s["naval_capacity"] += c.get("naval_capacity") or 0
                s["exosphere_cap"] += c.get("exosphere_cap") or 0
                if c.get("development") is not None:
                    s["dev_sum"] += c.get("development") or 0
                    s["dev_count"] += 1
            s["development"] = int(s["dev_sum"] / s["dev_count"]) if s["dev_count"] else 0
            s["power_index"] = s["military_size"] + s["naval_capacity"] + s["exosphere_cap"]
            return s

        def fmt(n):
            try:
                return f"{int(n):,}"
            except Exception:
                return str(n)

        a = summarize(a_ids)
        d = summarize(d_ids)
        a_html = (
            f"<b>Attacker Total ({a['count']} countries)</b><br>"
            f"Pop: {fmt(a['population'])} | GDP: {fmt(a['gdp'])} | Budget: {fmt(a['budget'])}<br>"
            f"Mil: {fmt(a['military_size'])} | Naval: {fmt(a['naval_capacity'])} | Exo: {fmt(a['exosphere_cap'])} | Dev(avg): {fmt(a['development'])}<br>"
            f"Power Index: <b>{fmt(a['power_index'])}</b>"
        )
        d_html = (
            f"<b>Defender Total ({d['count']} countries)</b><br>"
            f"Pop: {fmt(d['population'])} | GDP: {fmt(d['gdp'])} | Budget: {fmt(d['budget'])}<br>"
            f"Mil: {fmt(d['military_size'])} | Naval: {fmt(d['naval_capacity'])} | Exo: {fmt(d['exosphere_cap'])} | Dev(avg): {fmt(d['development'])}<br>"
            f"Power Index: <b>{fmt(d['power_index'])}</b>"
        )
        # Fill grid labels (aligned values)
        self.power_attacker_labels["count"].setText(str(a["count"]))
        self.power_defender_labels["count"].setText(str(d["count"]))
        self.power_attacker_labels["population"].setText(fmt(a["population"]))
        self.power_defender_labels["population"].setText(fmt(d["population"]))
        self.power_attacker_labels["gdp"].setText(fmt(a["gdp"]))
        self.power_defender_labels["gdp"].setText(fmt(d["gdp"]))
        self.power_attacker_labels["budget"].setText(fmt(a["budget"]))
        self.power_defender_labels["budget"].setText(fmt(d["budget"]))
        self.power_attacker_labels["military_size"].setText(fmt(a["military_size"]))
        self.power_defender_labels["military_size"].setText(fmt(d["military_size"]))
        self.power_attacker_labels["naval_capacity"].setText(fmt(a["naval_capacity"]))
        self.power_defender_labels["naval_capacity"].setText(fmt(d["naval_capacity"]))
        self.power_attacker_labels["exosphere_cap"].setText(fmt(a["exosphere_cap"]))
        self.power_defender_labels["exosphere_cap"].setText(fmt(d["exosphere_cap"]))
        self.power_attacker_labels["development"].setText(fmt(a["development"]))
        self.power_defender_labels["development"].setText(fmt(d["development"]))
        # Emphasize power index by bold font
        boldf = self.power_attacker_labels["power_index"].font(); boldf.setBold(True)
        self.power_attacker_labels["power_index"].setFont(boldf)
        self.power_defender_labels["power_index"].setFont(boldf)
        self.power_attacker_labels["power_index"].setText(fmt(a["power_index"]))
        self.power_defender_labels["power_index"].setText(fmt(d["power_index"]))
