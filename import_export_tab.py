from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QCheckBox,
    QFileDialog, QMessageBox, QGroupBox, QListWidget, QListWidgetItem, QScrollArea, QSizePolicy
)
from PySide6.QtCore import Qt
import shutil
import json
import base64
from pathlib import Path
import db


class ImportExportTab(QWidget):
    def __init__(self):
        super().__init__()
        self.setLayout(QVBoxLayout())

        # Scroll container so content stays usable on smaller screens
        container = QWidget()
        container.setLayout(QVBoxLayout())
        container.layout().setAlignment(Qt.AlignTop)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(container)
        self.layout().addWidget(scroll)

        # Export box
        export_box = QGroupBox("Export")
        export_box.setLayout(QVBoxLayout())
        self.btn_export_all = QPushButton("Export Everything (JSON)…")
        self.btn_export_countries = QPushButton("Export Countries Only (JSON)…")
        self.btn_export_alliances = QPushButton("Export Alliances Only (JSON)…")
        self.btn_export_wars = QPushButton("Export Wars Only (JSON)…")
        for b in (self.btn_export_all, self.btn_export_countries, self.btn_export_alliances, self.btn_export_wars):
            export_box.layout().addWidget(b)
        container.layout().addWidget(export_box)

        # Import box
        import_box = QGroupBox("Import")
        import_box.setLayout(QVBoxLayout())
        self.overwrite_chk = QCheckBox("Overwrite existing records with same name")
        self.btn_import_all = QPushButton("Import from JSON…")
        import_box.layout().addWidget(self.overwrite_chk)
        import_box.layout().addWidget(self.btn_import_all)
        container.layout().addWidget(import_box)

        # Backup/Restore box
        backup_box = QGroupBox("Database Backup")
        backup_box.setLayout(QVBoxLayout())
        self.btn_backup_db = QPushButton("Backup SQLite Database…")
        self.btn_restore_db = QPushButton("Restore SQLite Database…")
        info = QLabel("Backup/restore operates on file 'data/country_roleplay.db'. JSON export embeds flag images; import restores them under 'data/flags/'.")
        info.setWordWrap(True)
        backup_box.layout().addWidget(self.btn_backup_db)
        backup_box.layout().addWidget(self.btn_restore_db)
        backup_box.layout().addWidget(info)
        container.layout().addWidget(backup_box)

        # Wiring
        self.btn_export_all.clicked.connect(self.export_everything)
        self.btn_export_countries.clicked.connect(lambda: self.export_json("countries"))
        self.btn_export_alliances.clicked.connect(lambda: self.export_json("alliances"))
        self.btn_export_wars.clicked.connect(lambda: self.export_json("wars"))
        self.btn_import_all.clicked.connect(self.import_everything)
        self.btn_backup_db.clicked.connect(self.backup_db)
        self.btn_restore_db.clicked.connect(self.restore_db)

    # ---------- Export helpers ----------
    def _read_image_b64(self, path_str):
        try:
            if not path_str:
                return None
            p = Path(path_str)
            if not p.exists() or not p.is_file():
                return None
            data = p.read_bytes()
            return {
                "filename": p.name,
                "data": base64.b64encode(data).decode("ascii"),
            }
        except Exception:
            return None

    def _export_countries(self):
        data = []
        for c in db.list_countries():
            # Remove internal id; keep everything else
            cpy = dict(c)
            cpy.pop("id", None)
            fp = (cpy.get("flag_path") or "").strip()
            emb = self._read_image_b64(fp)
            if emb:
                cpy["flag_embed"] = emb
            data.append(cpy)
        return data

    def _export_alliances(self):
        res = []
        for a in db.list_alliances():
            aid = a.get("id")
            item = {
                "name": a.get("name"),
                "type": a.get("type"),
                "start_date": a.get("start_date"),
                "end_date": a.get("end_date"),
                "notes": a.get("notes"),
                "flag_path": a.get("flag_path"),
                "members": [m.get("country_name") or str(m.get("country_id")) for m in db.list_alliance_members(aid)],
            }
            emb = self._read_image_b64(item.get("flag_path"))
            if emb:
                item["flag_embed"] = emb
            res.append(item)
        return res

    def _country_name_by_id(self, cid):
        for c in db.list_countries():
            if c["id"] == cid:
                return c["name"]
        return None

    def _export_wars(self):
        wars = []
        for w in db.list_wars():
            # Base
            item = {
                "name": w.get("name"),
                "start_date": w.get("start_date"),
                "score_mode": w.get("score_mode"),
                "war_score": w.get("war_score"),
                "failure_threshold": w.get("failure_threshold"),
                "status": w.get("status"),
                "notes": w.get("notes"),
            }
            # Entities by name/type
            atype = w.get("attacker_entity_type") or ("country" if w.get("attacker_id") else None)
            aid = w.get("attacker_entity_id") or w.get("attacker_id")
            dtype = w.get("defender_entity_type") or ("country" if w.get("defender_id") else None)
            did = w.get("defender_entity_id") or w.get("defender_id")
            if atype == "country" and aid:
                item["attacker"] = {"type": "country", "name": self._country_name_by_id(aid)}
            elif atype == "alliance" and aid:
                a = db.get_alliance(aid)
                if a:
                    item["attacker"] = {"type": "alliance", "name": a.get("name")}
            if dtype == "country" and did:
                item["defender"] = {"type": "country", "name": self._country_name_by_id(did)}
            elif dtype == "alliance" and did:
                a = db.get_alliance(did)
                if a:
                    item["defender"] = {"type": "alliance", "name": a.get("name")}

            # Allies by country names
            try:
                a_allies = json.loads(w.get("attacker_allies") or "[]")
            except Exception:
                a_allies = []
            try:
                d_allies = json.loads(w.get("defender_allies") or "[]")
            except Exception:
                d_allies = []
            item["attacker_allies"] = [self._country_name_by_id(cid) for cid in a_allies if self._country_name_by_id(cid)]
            item["defender_allies"] = [self._country_name_by_id(cid) for cid in d_allies if self._country_name_by_id(cid)]

            # Theaters (already JSON-serializable dicts)
            try:
                item["theaters"] = json.loads(w.get("theaters") or "[]")
            except Exception:
                item["theaters"] = []

            wars.append(item)
        return wars

    def export_everything(self):
        payload = {
            "countries": self._export_countries(),
            "alliances": self._export_alliances(),
            "wars": self._export_wars(),
        }
        self._save_json_dialog(payload, default_name="country_roleplay_export.json")

    def export_json(self, which: str):
        if which == "countries":
            payload = {"countries": self._export_countries()}
            name = "countries.json"
        elif which == "alliances":
            payload = {"alliances": self._export_alliances()}
            name = "alliances.json"
        else:
            payload = {"wars": self._export_wars()}
            name = "wars.json"
        self._save_json_dialog(payload, default_name=name)

    def _save_json_dialog(self, data, default_name="export.json"):
        path, _ = QFileDialog.getSaveFileName(self, "Save JSON", default_name, "JSON Files (*.json)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            QMessageBox.information(self, "Export", f"Exported to:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))

    # ---------- Import helpers ----------
    def import_everything(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open JSON", "", "JSON Files (*.json)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            QMessageBox.critical(self, "Import Failed", f"Could not read file:\n{e}")
            return
        overwrite = self.overwrite_chk.isChecked()
        try:
            self._import_data(data, overwrite=overwrite)
            QMessageBox.information(self, "Import", "Import completed successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Import Failed", str(e))

    def _country_id_by_name(self, name):
        if not name:
            return None
        for c in db.list_countries():
            if (c.get("name") or "").strip().lower() == name.strip().lower():
                return c["id"]
        return None

    def _alliance_id_by_name(self, name):
        if not name:
            return None
        for a in db.list_alliances():
            if (a.get("name") or "").strip().lower() == name.strip().lower():
                return a["id"]
        return None

    def _slug(self, text):
        safe = []
        t = (text or "").lower()
        for ch in t:
            if ch.isalnum():
                safe.append(ch)
            elif ch in [' ', '-', '_']:
                safe.append('-')
        s = ''.join(safe).strip('-')
        return s or "img"

    def _write_embedded_image(self, base_name, embed):
        try:
            if not embed or not embed.get("data"):
                return None
            flags_dir = db.DB_PATH.parent / "flags"
            flags_dir.mkdir(parents=True, exist_ok=True)
            ext = ''.join(Path(embed.get("filename") or "").suffixes) or ".png"
            fname = f"{self._slug(base_name)}{ext}"
            target = flags_dir / fname
            i = 1
            # Avoid overwriting different content
            while target.exists():
                try:
                    if target.read_bytes() == base64.b64decode(embed["data"]):
                        break
                except Exception:
                    pass
                target = flags_dir / f"{self._slug(base_name)}_{i}{ext}"
                i += 1
            if not target.exists():
                target.write_bytes(base64.b64decode(embed["data"]))
            return str(target)
        except Exception:
            return None

    def _ensure_country(self, cdata, overwrite=False):
        name = (cdata.get("name") or "").strip()
        if not name:
            return None
        # Handle embedded flag image
        if cdata.get("flag_embed"):
            new_path = self._write_embedded_image(name, cdata.get("flag_embed"))
            if new_path:
                cdata["flag_path"] = new_path
            cdata.pop("flag_embed", None)
        cid = self._country_id_by_name(name)
        if cid and overwrite:
            db.update_country(cid, cdata)
            return cid
        elif cid:
            return cid
        else:
            db.add_country(cdata)
            # fetch id again
            return self._country_id_by_name(name)

    def _ensure_alliance(self, adata, overwrite=False):
        name = (adata.get("name") or "").strip()
        if not name:
            return None
        # Handle embedded flag image
        if adata.get("flag_embed"):
            new_path = self._write_embedded_image(name, adata.get("flag_embed"))
            if new_path:
                adata["flag_path"] = new_path
            adata.pop("flag_embed", None)
        aid = self._alliance_id_by_name(name)
        clean = {
            "name": adata.get("name"),
            "type": adata.get("type"),
            "start_date": adata.get("start_date"),
            "end_date": adata.get("end_date"),
            "notes": adata.get("notes"),
            "flag_path": adata.get("flag_path"),
        }
        if aid and overwrite:
            db.update_alliance(aid, clean)
            return aid
        elif aid:
            return aid
        else:
            return db.add_alliance(clean)

    def _import_data(self, data, overwrite=False):
        # Countries first
        for c in data.get("countries", []):
            # Normalize booleans to int for sqlite columns
            c = dict(c)
            c["starred"] = int(bool(c.get("starred", 0)))
            c["flagged"] = int(bool(c.get("flagged", 0)))
            # If budget_raw present, keep; otherwise compute from budget
            self._ensure_country(c, overwrite=overwrite)

        # Alliances without members
        alliances_list = data.get("alliances", [])
        for a in alliances_list:
            self._ensure_alliance(a, overwrite=overwrite)

        # Alliances members
        for a in alliances_list:
            aid = self._alliance_id_by_name(a.get("name"))
            if not aid:
                continue
            member_names = a.get("members") or []
            member_ids = []
            for nm in member_names:
                cid = self._country_id_by_name(nm)
                if cid:
                    member_ids.append(cid)
            db.set_alliance_members(aid, member_ids)

        # Wars
        for w in data.get("wars", []):
            # Build entity references by name
            a_ent = w.get("attacker") or {}
            d_ent = w.get("defender") or {}
            attacker_entity_type = a_ent.get("type") if a_ent else None
            defender_entity_type = d_ent.get("type") if d_ent else None
            attacker_entity_id = None
            defender_entity_id = None
            attacker_id_legacy = None
            defender_id_legacy = None
            if attacker_entity_type == "country":
                attacker_entity_id = self._country_id_by_name(a_ent.get("name"))
                attacker_id_legacy = attacker_entity_id
            elif attacker_entity_type == "alliance":
                attacker_entity_id = self._alliance_id_by_name(a_ent.get("name"))
            if defender_entity_type == "country":
                defender_entity_id = self._country_id_by_name(d_ent.get("name"))
                defender_id_legacy = defender_entity_id
            elif defender_entity_type == "alliance":
                defender_entity_id = self._alliance_id_by_name(d_ent.get("name"))

            # Allies by names -> ids
            a_allies = [self._country_id_by_name(nm) for nm in (w.get("attacker_allies") or [])]
            d_allies = [self._country_id_by_name(nm) for nm in (w.get("defender_allies") or [])]
            a_allies = [cid for cid in a_allies if cid]
            d_allies = [cid for cid in d_allies if cid]

            theaters_json = json.dumps(w.get("theaters") or [])
            data_row = {
                "name": w.get("name"),
                "start_date": w.get("start_date"),
                "attacker_id": attacker_id_legacy,
                "defender_id": defender_id_legacy,
                "attacker_entity_type": attacker_entity_type,
                "attacker_entity_id": attacker_entity_id,
                "defender_entity_type": defender_entity_type,
                "defender_entity_id": defender_entity_id,
                "attacker_allies": json.dumps(a_allies),
                "defender_allies": json.dumps(d_allies),
                "theaters": theaters_json,
                "notes": w.get("notes"),
                "war_score": int(w.get("war_score", 0) or 0),
                "status": w.get("status") or "Ongoing",
                "score_mode": w.get("score_mode") or "pushpull",
                "failure_threshold": int(w.get("failure_threshold", -25) or -25),
            }
            # We do not attempt to merge wars by name; always add as new
            db.add_war(data_row)

    # ---------- Backup helpers ----------
    def backup_db(self):
        # Choose destination file
        default_name = "country_roleplay_backup.db"
        path, _ = QFileDialog.getSaveFileName(self, "Save SQLite Backup", default_name, "SQLite DB (*.db);;All Files (*.*)")
        if not path:
            return
        try:
            src = db.DB_PATH
            src.parent.mkdir(parents=True, exist_ok=True)
            # Ensure DB is initialized so file exists
            db.init_db()
            shutil.copyfile(src, path)
            QMessageBox.information(self, "Backup", f"Database backed up to:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Backup Failed", str(e))

    def restore_db(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select SQLite Database", "", "SQLite DB (*.db);;All Files (*.*)")
        if not path:
            return
        if QMessageBox.question(
            self,
            "Restore Database",
            "This will overwrite the current database. Continue?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        ) != QMessageBox.Yes:
            return
        try:
            dst = db.DB_PATH
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dst)
            QMessageBox.information(self, "Restore", "Database restored. You may need to reload tabs.")
        except Exception as e:
            QMessageBox.critical(self, "Restore Failed", str(e))
