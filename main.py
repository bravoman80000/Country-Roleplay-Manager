import sys
import os
import shutil
import logging
from datetime import datetime
from PySide6.QtWidgets import QApplication, QMainWindow, QTabWidget
from PySide6.QtGui import QPixmap, QIcon, QAction
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QListWidget, QLabel, QLineEdit, QTextEdit,
    QPushButton, QHBoxLayout, QFormLayout, QFileDialog, QComboBox, QSpinBox,
    QListWidgetItem, QMessageBox, QCheckBox, QScrollArea, QSplitter, QSizePolicy,
    QMenu, QMenuBar
)
from PySide6.QtCore import Qt, QSize
import db
from core_api import get_core, set_core

APP_VERSION = "1.0.0"

BUDGET_WARNING = 0.10
BUDGET_WARTIME = 0.25
BUDGET_COLLAPSE = 0.40

class CountryRegistry(QWidget):
    def __init__(self):
        super().__init__()
        self.current_id = None
        self.init_ui()
        self.refresh_list()

    def init_ui(self):
        layout = QHBoxLayout(self)
        splitter = QSplitter()
        splitter.setOrientation(Qt.Horizontal)
        layout.addWidget(splitter)

        # Left: country list
        leftw = QWidget()
        leftw.setMinimumWidth(240)
        left_layout = QVBoxLayout(leftw)
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.refresh_list)
        left_layout.addWidget(self.refresh_btn)
        self.list_widget = QListWidget()
        self.list_widget.setIconSize(QSize(24, 24))
        self.list_widget.itemClicked.connect(self.on_item_clicked)
        # Right-click context menu
        self.list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self.show_list_menu)
        left_layout.addWidget(self.list_widget, 1)
        splitter.addWidget(leftw)

        # Right: scrollable form
        formw = QWidget()
        form_layout = QFormLayout(formw)
        form_layout.setLabelAlignment(Qt.AlignRight)
        form_layout.setFormAlignment(Qt.AlignTop)
        form_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        formw.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.name_input = QLineEdit()
        self.player_name_input = QLineEdit()
        self.population_input = QLineEdit()
        self.gdp_input = QLineEdit()
        self.budget_input = QLineEdit()
        self.budget_warning_label = QLabel("")
        self.budget_warning_label.setStyleSheet("font-weight: bold; color: red")

        self.development_input = QLineEdit()
        self.mil_size_input = QLineEdit()
        self.naval_cap_input = QLineEdit()
        self.exo_cap_input = QLineEdit()

        self.dev_notes = QTextEdit()
        self.mil_notes = QTextEdit()
        self.naval_notes = QTextEdit()
        self.exo_notes = QTextEdit()
        for _w in (self.dev_notes, self.mil_notes, self.naval_notes, self.exo_notes):
            _w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        self.star_chk = QCheckBox("Starred")
        self.flag_chk = QCheckBox("Flagged")

        self.flag_label = QLabel("No flag selected")
        self.flag_btn = QPushButton("Select Flag")
        self.flag_btn.clicked.connect(self.select_flag)
        # Flag preview image
        self.flag_preview = QLabel()
        self.flag_preview.setFixedHeight(90)
        self.flag_preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.flag_preview.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        form_layout.addRow("Name", self.name_input)
        form_layout.addRow("Population", self.population_input)
        form_layout.addRow("Player Name", self.player_name_input)
        form_layout.addRow("GDP", self.gdp_input)
        form_layout.addRow("Budget", self.budget_input)
        form_layout.addRow("", self.budget_warning_label)
        form_layout.addRow("Development", self.development_input)
        form_layout.addRow("Military Size", self.mil_size_input)
        form_layout.addRow("Naval Capacity", self.naval_cap_input)
        form_layout.addRow("Exosphere Capacity", self.exo_cap_input)
        form_layout.addRow("Dev Notes", self.dev_notes)
        form_layout.addRow("Mil Notes", self.mil_notes)
        form_layout.addRow("Naval Notes", self.naval_notes)
        form_layout.addRow("Exo Notes", self.exo_notes)
        form_layout.addRow(self.star_chk)
        form_layout.addRow(self.flag_chk)
        form_layout.addRow("Flag Path", self.flag_label)
        form_layout.addRow("", self.flag_btn)
        form_layout.addRow("Preview", self.flag_preview)

        # --- Label tooltips (so hovering the label also shows help) ---
        form_layout.labelForField(self.name_input).setToolTip("Official name of the country.")
        form_layout.labelForField(self.population_input).setToolTip("Total population count (numerical only).")
        form_layout.labelForField(self.player_name_input).setToolTip("Name of the player controlling this country (optional).")
        form_layout.labelForField(self.gdp_input).setToolTip("Gross Domestic Product in local currency.")
        form_layout.labelForField(self.budget_input).setToolTip("Military budget: enter a whole number (absolute), a decimal (e.g., 0.1 = 10% of GDP), or a percent (e.g., 10%). Fractions like 1/10 are not supported.")
        form_layout.labelForField(self.development_input).setToolTip("0–100% development level across infrastructure sectors.")
        form_layout.labelForField(self.mil_size_input).setToolTip("Total personnel or general level of military capacity.")
        form_layout.labelForField(self.naval_cap_input).setToolTip("Total operational naval tonnage or ship points.")
        form_layout.labelForField(self.exo_cap_input).setToolTip("Ability to project power beyond the atmosphere (Space).")
        form_layout.labelForField(self.dev_notes).setToolTip("Optional notes about civilian or economic development.")
        form_layout.labelForField(self.mil_notes).setToolTip("Optional notes about the military.")
        form_layout.labelForField(self.naval_notes).setToolTip("Optional notes about naval capability.")
        form_layout.labelForField(self.exo_notes).setToolTip("Optional notes about space-related infrastructure.")

        buttons = QHBoxLayout()
        self.save_button = QPushButton("Save Country")
        self.clear_button = QPushButton("Clear Form")
        self.delete_button = QPushButton("Delete Country")
        self.save_button.clicked.connect(self.save_country)
        self.clear_button.clicked.connect(self.clear_form)
        self.delete_button.clicked.connect(self.delete_country)
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.clear_button)
        buttons.addWidget(self.delete_button)
        form_layout.addRow(buttons)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(formw)
        splitter.addWidget(scroll)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)

        self.budget_input.textChanged.connect(self.update_budget_warning)
        self.gdp_input.textChanged.connect(self.update_budget_warning)

    def refresh_list(self):
        self.list_widget.clear()
        for c in db.list_countries():
            prefix = ("★ " if int(c.get("starred") or 0) else "") + ("⚑ " if int(c.get("flagged") or 0) else "")
            item = QListWidgetItem(f"{prefix}{c['name']}")
            # Try add flag icon if available
            flag_path = (c.get("flag_path") or "").strip()
            if flag_path and flag_path.lower() != "no flag selected":
                try:
                    pm = QPixmap(flag_path)
                    if not pm.isNull():
                        item.setIcon(QIcon(pm.scaled(24, 24, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
                except Exception:
                    pass
            item.setData(Qt.UserRole, c["id"])
            self.list_widget.addItem(item)

    def on_item_clicked(self, item):
        cid = item.data(Qt.UserRole)
        country = db.get_country(cid)
        if country:
            self.current_id = cid
            self.name_input.setText(country["name"] or "")
            self.population_input.setText(str(country["population"] or ""))
            self.player_name_input.setText(country.get("player_name") or "")
            self.gdp_input.setText(str(country["gdp"] or ""))
            self.budget_input.setText(country["budget_raw"] or str(country["budget"] or ""))
            self.development_input.setText(str(country["development"] or ""))
            self.mil_size_input.setText(str(country["military_size"] or ""))
            self.naval_cap_input.setText(str(country["naval_capacity"] or ""))
            self.exo_cap_input.setText(str(country["exosphere_cap"] or ""))
            self.dev_notes.setPlainText(country["dev_notes"] or "")
            self.mil_notes.setPlainText(country["mil_notes"] or "")
            self.naval_notes.setPlainText(country["naval_notes"] or "")
            self.exo_notes.setPlainText(country["exo_notes"] or "")
            self.star_chk.setChecked(bool(country["starred"]))
            self.flag_chk.setChecked(bool(country["flagged"]))
            self.flag_label.setText(country["flag_path"] or "No flag selected")
            self._set_flag_preview(country.get("flag_path") or "")
            self.update_budget_warning()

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

    def select_flag(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Flag Image", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if path:
            self.flag_label.setText(path)
            self._set_flag_preview(path)

    def show_list_menu(self, pos):
        item = self.list_widget.itemAt(pos)
        if not item:
            return
        cid = item.data(Qt.UserRole)
        menu = QMenu(self)
        act_open = menu.addAction("Open")
        act_delete = menu.addAction("Delete Country…")
        action = menu.exec(self.list_widget.mapToGlobal(pos))
        if action == act_open:
            self.on_item_clicked(item)
        elif action == act_delete:
            self.delete_country(cid)

    def _parse_int(self, text):
        try:
            return int(str(text).replace(",", "").strip())
        except Exception:
            return None

    def _compute_budget(self, budget_text, gdp):
        try:
            if budget_text.endswith("%"):
                pct = float(budget_text[:-1]) / 100
                return int(pct * gdp), budget_text
            elif 0 < float(budget_text) <= 1:
                return int(float(budget_text) * gdp), budget_text
            else:
                return int(float(budget_text)), budget_text
        except:
            return None, budget_text

    def update_budget_warning(self):
        gdp = self._parse_int(self.gdp_input.text())
        budget, _ = self._compute_budget(self.budget_input.text(), gdp or 0)
        if not budget or not gdp:
            self.budget_warning_label.setText("")
            return
        ratio = budget / gdp
        if ratio >= BUDGET_COLLAPSE:
            self.budget_warning_label.setText("⚠ Risk of collapse! Budget exceeds 40% of GDP.")
        elif ratio >= BUDGET_WARTIME:
            self.budget_warning_label.setText("⚠ Wartime budget! Above 25% of GDP.")
        elif ratio >= BUDGET_WARNING:
            self.budget_warning_label.setText("⚠ High budget! Above 10% of GDP.")
        else:
            self.budget_warning_label.setText("")

    def delete_country(self, cid=None):
        # Determine which country to delete
        cid = cid or self.current_id
        if not cid:
            QMessageBox.information(self, "Delete Country", "No country selected.")
            return
        c = db.get_country(cid)
        name = (c.get("name") if c else None) or "this country"
        if QMessageBox.question(
            self,
            "Delete Country",
            f"Are you sure you want to delete '{name}'? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        ) == QMessageBox.Yes:
            db.delete_country(cid)
            core = get_core()
            if core:
                core.signals.country_changed.emit(int(cid), 'delete')
            self.clear_form()
            self.refresh_list()

    def save_country(self):
        gdp = self._parse_int(self.gdp_input.text())
        budget, budget_raw = self._compute_budget(self.budget_input.text(), gdp or 0)
        data = {
            "name": self.name_input.text(),
            "population": self._parse_int(self.population_input.text()),
            "gdp": gdp,
            "budget": budget,
            "budget_raw": budget_raw,
            "development": self._parse_int(self.development_input.text()),
            "military_size": self._parse_int(self.mil_size_input.text()),
            "naval_capacity": self._parse_int(self.naval_cap_input.text()),
            "exosphere_cap": self._parse_int(self.exo_cap_input.text()),
            "player_name": self.player_name_input.text().strip(),
            "flag_path": self.flag_label.text(),
            "dev_notes": self.dev_notes.toPlainText(),
            "mil_notes": self.mil_notes.toPlainText(),
            "naval_notes": self.naval_notes.toPlainText(),
            "exo_notes": self.exo_notes.toPlainText(),
            "starred": int(self.star_chk.isChecked()),
            "flagged": int(self.flag_chk.isChecked()),
        }
        if self.current_id:
            db.update_country(self.current_id, data)
            core = get_core()
            if core:
                core.signals.country_changed.emit(int(self.current_id), 'update')
        else:
            new_id = db.add_country(data)
            core = get_core()
            if core and new_id is not None:
                core.signals.country_changed.emit(int(new_id), 'add')
        self.clear_form()
        self.refresh_list()

    def clear_form(self):
        self.current_id = None
        self.name_input.clear()
        self.player_name_input.clear()
        self.population_input.clear()
        self.gdp_input.clear()
        self.budget_input.clear()
        self.development_input.clear()
        self.mil_size_input.clear()
        self.naval_cap_input.clear()
        self.exo_cap_input.clear()
        self.dev_notes.clear()
        self.mil_notes.clear()
        self.naval_notes.clear()
        self.exo_notes.clear()
        self.flag_label.setText("No flag selected")
        self.flag_preview.clear()
        self.star_chk.setChecked(False)
        self.flag_chk.setChecked(False)
        self.budget_warning_label.setText("")

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Steel Systems — Country Roleplay Manager v{APP_VERSION}")
        self.setMinimumSize(1000, 600)
        self._apply_window_icon()
        self.tabs = QTabWidget()
        self.tabs.addTab(CountryRegistry(), "Country Registry")
        from war_tab import WarTab
        from alliances_tab import AlliancesTab
        from import_export_tab import ImportExportTab
        from comparison_tab import ComparisonTab
        self.tabs.addTab(WarTab(), "War Database")
        self.tabs.addTab(AlliancesTab(), "Alliances")
        self.tabs.addTab(ImportExportTab(), "Import / Export")
        self.tabs.addTab(ComparisonTab(), "Comparison")
        self.setCentralWidget(self.tabs)

        # Menu: Help
        menubar = QMenuBar(self)
        self.setMenuBar(menubar)
        help_menu = menubar.addMenu("Help")
        act_about = QAction("About Country Roleplay Manager", self)
        act_open_data = QAction("Open Data Folder", self)
        act_open_logs = QAction("Open Logs Folder", self)
        act_open_plugins = QAction("Open Plugins Folder", self)
        help_menu.addAction(act_about)
        help_menu.addSeparator()
        help_menu.addAction(act_open_data)
        help_menu.addAction(act_open_logs)
        help_menu.addAction(act_open_plugins)
        act_about.triggered.connect(self.show_about)
        act_open_data.triggered.connect(self.open_data_folder)
        act_open_logs.triggered.connect(self.open_logs_folder)
        act_open_plugins.triggered.connect(self.open_plugins_folder)

    def add_plugin_tab(self, widget, title: str):
        self.tabs.addTab(widget, title)

    def _apply_window_icon(self):
        # Try a few common filenames; PNG works for window icon when running from source.
        candidates = [
            'Steel Systems Logo.ico',
            'steel_logo.png',
            'steel_logo.jpg',
            'assets/steel_logo.png',
            'assets/steel_logo.jpg',
            'app_icon.ico',
        ]
        for path in candidates:
            try:
                if os.path.exists(path):
                    icon = QIcon(path)
                    if not icon.isNull():
                        self.setWindowIcon(icon)
                        return
            except Exception:
                continue

    def show_about(self):
        text = (
            f"<b>Country Roleplay Manager</b><br>"
            f"Version {APP_VERSION}<br>"
            f"© Steel Systems<br><br>"
            "A lightweight manager for countries, alliances, and wars with import/export and plugin support."
        )
        QMessageBox.information(self, "About", text)

    def open_data_folder(self):
        try:
            os.startfile(str(db.DB_PATH.parent))
        except Exception:
            QMessageBox.information(self, "Open Folder", str(db.DB_PATH.parent))

    def open_logs_folder(self):
        try:
            logs_dir = db.DB_PATH.parent.parent / "logs"
            logs_dir.mkdir(parents=True, exist_ok=True)
            os.startfile(str(logs_dir))
        except Exception:
            pass

    def open_plugins_folder(self):
        try:
            from core_api import get_core
            core = get_core()
            if core:
                core.plugins_dir.mkdir(parents=True, exist_ok=True)
                os.startfile(str(core.plugins_dir))
        except Exception:
            pass

def init_logging():
    logs_dir = db.DB_PATH.parent.parent / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / "app.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
        ],
    )


def backup_db_if_needed():
    # Use meta table to track last version
    try:
        from sqlite3 import Connection
        with db.get_conn() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
            row = conn.execute("SELECT value FROM meta WHERE key='app_version'").fetchone()
            last = row[0] if row else None
            if last != APP_VERSION:
                backups = db.DB_PATH.parent / "backups"
                backups.mkdir(parents=True, exist_ok=True)
                ts = datetime.now().strftime("%Y%m%d-%H%M%S")
                dst = backups / f"country_roleplay_{last or 'first'}_{ts}.db"
                try:
                    if db.DB_PATH.exists():
                        shutil.copyfile(db.DB_PATH, dst)
                except Exception:
                    pass
                conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('app_version', ?)", (APP_VERSION,))
                conn.commit()
    except Exception:
        pass


if __name__ == "__main__":
    db.init_db()
    app = QApplication(sys.argv)
    # Brand for QSettings / OS integration
    app.setOrganizationName("Steel Systems")
    app.setApplicationName("Country Roleplay Manager")
    try:
        import qdarkstyle
        app.setStyleSheet(qdarkstyle.load_stylesheet() + "\nQToolTip { color: #eee; background-color: #2b2b2b; border: 1px solid #555; padding: 4px; }")
    except Exception:
        pass
    init_logging()
    backup_db_if_needed()
    from core_api import Core
    from plugin_manager import PluginManager
    # Set application icon early so titlebar displays it when running from an interpreter
    def _choose_icon_path():
        for p in [
            'Steel Systems Logo.ico',
            'assets/steel_logo.png',
            'assets/steel_logo.jpg',
            'steel_logo.png',
            'steel_logo.jpg',
            'app_icon.ico',
        ]:
            if os.path.exists(p):
                return p
        return None
    ip = _choose_icon_path()
    if ip:
        try:
            app.setWindowIcon(QIcon(ip))
        except Exception:
            pass
    window = MainWindow()
    # Load plugins after window/tabs exist
    core = Core(app)
    set_core(core)
    pm = PluginManager(core.plugins_dir, core, window.add_plugin_tab)
    pm.load_all()
    window.show()
    sys.exit(app.exec())
