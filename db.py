import sqlite3
from pathlib import Path

DB_PATH = Path("data/country_roleplay.db")

def get_conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def _column_exists(conn, table, column):
    cur = conn.execute(f"PRAGMA table_info({table})")
    cols = [row[1] for row in cur.fetchall()]
    return column in cols

def init_db():
    with get_conn() as conn:
        cur = conn.cursor()
        # Countries
        cur.execute("""
        CREATE TABLE IF NOT EXISTS countries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            population INTEGER,
            gdp INTEGER,
            budget INTEGER,
            budget_raw TEXT,
            development INTEGER,
            military_size INTEGER,
            naval_capacity INTEGER,
            exosphere_cap INTEGER,
            player_name TEXT,
            flag_path TEXT,
            dev_notes TEXT,
            mil_notes TEXT,
            naval_notes TEXT,
            exo_notes TEXT
        )
        """)
        # Add starred/flagged columns if missing (SQLite doesn't support IF NOT EXISTS on columns)
        if not _column_exists(conn, "countries", "starred"):
            conn.execute("ALTER TABLE countries ADD COLUMN starred INTEGER DEFAULT 0")
        if not _column_exists(conn, "countries", "flagged"):
            conn.execute("ALTER TABLE countries ADD COLUMN flagged INTEGER DEFAULT 0")
        if not _column_exists(conn, "countries", "player_name"):
            conn.execute("ALTER TABLE countries ADD COLUMN player_name TEXT")
        conn.commit()

        # Alliances
        cur.execute("""
        CREATE TABLE IF NOT EXISTS alliances (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            type TEXT,
            start_date TEXT,
            end_date TEXT,
            notes TEXT
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS alliance_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            alliance_id INTEGER NOT NULL,
            country_id INTEGER NOT NULL,
            role TEXT,
            UNIQUE(alliance_id, country_id),
            FOREIGN KEY(alliance_id) REFERENCES alliances(id) ON DELETE CASCADE,
            FOREIGN KEY(country_id) REFERENCES countries(id) ON DELETE CASCADE
        )
        """)
        conn.commit()
        # Wars
        cur.execute("""
        CREATE TABLE IF NOT EXISTS wars (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            start_date TEXT,
            attacker_id INTEGER,
            defender_id INTEGER,
            -- New generic entity columns (country or alliance)
            attacker_entity_type TEXT,
            attacker_entity_id INTEGER,
            defender_entity_type TEXT,
            defender_entity_id INTEGER,
            attacker_allies TEXT,
            defender_allies TEXT,
            theaters TEXT,
            notes TEXT,
            war_score INTEGER DEFAULT 0,
            status TEXT DEFAULT 'Ongoing',
            score_mode TEXT DEFAULT 'pushpull',
            failure_threshold INTEGER DEFAULT -25,
            FOREIGN KEY(attacker_id) REFERENCES countries(id) ON DELETE SET NULL,
            FOREIGN KEY(defender_id) REFERENCES countries(id) ON DELETE SET NULL
        )
        """)
        # Ensure new columns exist if upgrading from older schema
        if not _column_exists(conn, "wars", "attacker_allies"):
            conn.execute("ALTER TABLE wars ADD COLUMN attacker_allies TEXT")
        if not _column_exists(conn, "wars", "defender_allies"):
            conn.execute("ALTER TABLE wars ADD COLUMN defender_allies TEXT")
        # Add new entity columns for alliances/countries
        if not _column_exists(conn, "wars", "attacker_entity_type"):
            conn.execute("ALTER TABLE wars ADD COLUMN attacker_entity_type TEXT")
        if not _column_exists(conn, "wars", "attacker_entity_id"):
            conn.execute("ALTER TABLE wars ADD COLUMN attacker_entity_id INTEGER")
        if not _column_exists(conn, "wars", "defender_entity_type"):
            conn.execute("ALTER TABLE wars ADD COLUMN defender_entity_type TEXT")
        if not _column_exists(conn, "wars", "defender_entity_id"):
            conn.execute("ALTER TABLE wars ADD COLUMN defender_entity_id INTEGER")
        conn.commit()

        # Alliances
        cur.execute("""
        CREATE TABLE IF NOT EXISTS alliances (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            type TEXT,
            start_date TEXT,
            end_date TEXT,
            notes TEXT,
            flag_path TEXT
        )
        """)
        if not _column_exists(conn, "alliances", "flag_path"):
            conn.execute("ALTER TABLE alliances ADD COLUMN flag_path TEXT")
        cur.execute("""
        CREATE TABLE IF NOT EXISTS alliance_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            alliance_id INTEGER NOT NULL,
            country_id INTEGER NOT NULL,
            role TEXT,
            UNIQUE(alliance_id, country_id),
            FOREIGN KEY(alliance_id) REFERENCES alliances(id) ON DELETE CASCADE,
            FOREIGN KEY(country_id) REFERENCES countries(id) ON DELETE CASCADE
        )
        """)
        conn.commit()

def list_countries():
    with get_conn() as conn:
        return [dict(row) for row in conn.execute("SELECT * FROM countries ORDER BY name")]

def get_country(cid):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM countries WHERE id=?", (cid,)).fetchone()
        return dict(row) if row else None

def add_country(data):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO countries (
                name, population, gdp, budget, budget_raw,
                development, military_size, naval_capacity, exosphere_cap, player_name, flag_path,
                dev_notes, mil_notes, naval_notes, exo_notes, starred, flagged
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data.get("name"),
            data.get("population"),
            data.get("gdp"),
            data.get("budget"),
            data.get("budget_raw"),
            data.get("development"),
            data.get("military_size"),
            data.get("naval_capacity"),
            data.get("exosphere_cap"),
            data.get("player_name"),
            data.get("flag_path"),
            data.get("dev_notes"),
            data.get("mil_notes"),
            data.get("naval_notes"),
            data.get("exo_notes"),
            int(bool(data.get("starred", 0))),
            int(bool(data.get("flagged", 0))),
        ))
        cid = cur.lastrowid
        conn.commit()
        return cid

def update_country(cid, data):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            UPDATE countries SET
                name=?, population=?, gdp=?, budget=?, budget_raw=?,
                development=?, military_size=?, naval_capacity=?, exosphere_cap=?, player_name=?, flag_path=?,
                dev_notes=?, mil_notes=?, naval_notes=?, exo_notes=?, starred=?, flagged=?
            WHERE id=?
        """, (
            data.get("name"),
            data.get("population"),
            data.get("gdp"),
            data.get("budget"),
            data.get("budget_raw"),
            data.get("development"),
            data.get("military_size"),
            data.get("naval_capacity"),
            data.get("exosphere_cap"),
            data.get("player_name"),
            data.get("flag_path"),
            data.get("dev_notes"),
            data.get("mil_notes"),
            data.get("naval_notes"),
            data.get("exo_notes"),
            int(bool(data.get("starred", 0))),
            int(bool(data.get("flagged", 0))),
            cid
        ))
        conn.commit()

def delete_country(cid):
    with get_conn() as conn:
        conn.execute("DELETE FROM countries WHERE id=?", (cid,))
        conn.commit()

# === WAR TABLE SYSTEM ===

def add_war(data):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
        INSERT INTO wars (
            name, start_date,
            attacker_id, defender_id,
            attacker_entity_type, attacker_entity_id,
            defender_entity_type, defender_entity_id,
            attacker_allies, defender_allies, theaters, notes, war_score, status, score_mode, failure_threshold
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data.get("name"),
            data.get("start_date"),
            # Legacy country-specific columns (kept for compatibility)
            data.get("attacker_id"),
            data.get("defender_id"),
            # Generic entity columns
            data.get("attacker_entity_type"),
            data.get("attacker_entity_id"),
            data.get("defender_entity_type"),
            data.get("defender_entity_id"),
            data.get("attacker_allies"),
            data.get("defender_allies"),
            data.get("theaters"),
            data.get("notes"),
            data.get("war_score", 0),
            data.get("status", "Ongoing"),
            data.get("score_mode", "pushpull"),
            data.get("failure_threshold", -25),
        ))
        wid = cur.lastrowid
        conn.commit()
        return wid

def update_war(war_id, data):
    with get_conn() as conn:
        conn.execute("""
        UPDATE wars SET
            name=?, start_date=?,
            attacker_id=?, defender_id=?,
            attacker_entity_type=?, attacker_entity_id=?,
            defender_entity_type=?, defender_entity_id=?,
            attacker_allies=?, defender_allies=?, theaters=?,
            notes=?, war_score=?, status=?, score_mode=?, failure_threshold=?
        WHERE id=?
        """, (
            data.get("name"),
            data.get("start_date"),
            data.get("attacker_id"),
            data.get("defender_id"),
            data.get("attacker_entity_type"),
            data.get("attacker_entity_id"),
            data.get("defender_entity_type"),
            data.get("defender_entity_id"),
            data.get("attacker_allies"),
            data.get("defender_allies"),
            data.get("theaters"),
            data.get("notes"),
            data.get("war_score", 0),
            data.get("status", "Ongoing"),
            data.get("score_mode", "pushpull"),
            data.get("failure_threshold", -25),
            war_id
        ))
        conn.commit()

def delete_war(war_id):
    with get_conn() as conn:
        conn.execute("DELETE FROM wars WHERE id=?", (war_id,))
        conn.commit()

def list_wars():
    with get_conn() as conn:
        return [dict(row) for row in conn.execute("""
            SELECT wars.*, a.name AS attacker_name, d.name AS defender_name
            FROM wars
            LEFT JOIN countries a ON a.id = wars.attacker_id
            LEFT JOIN countries d ON d.id = wars.defender_id
            ORDER BY wars.id DESC
        """)]

# === ALLIANCES ===

def list_alliances():
    with get_conn() as conn:
        return [dict(row) for row in conn.execute("SELECT * FROM alliances ORDER BY name")]

def get_alliance(aid):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM alliances WHERE id=?", (aid,)).fetchone()
        return dict(row) if row else None

def add_alliance(data):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO alliances (name, type, start_date, end_date, notes, flag_path) VALUES (?, ?, ?, ?, ?, ?)",
            (
                data.get("name"), data.get("type"), data.get("start_date"),
                data.get("end_date"), data.get("notes"), data.get("flag_path")
            )
        )
        aid = cur.lastrowid
        conn.commit()
        return aid

def update_alliance(aid, data):
    with get_conn() as conn:
        conn.execute(
            "UPDATE alliances SET name=?, type=?, start_date=?, end_date=?, notes=?, flag_path=? WHERE id=?",
            (
                data.get("name"), data.get("type"), data.get("start_date"), data.get("end_date"),
                data.get("notes"), data.get("flag_path"), aid
            )
        )
        conn.commit()

def delete_alliance(aid):
    with get_conn() as conn:
        conn.execute("DELETE FROM alliance_members WHERE alliance_id=?", (aid,))
        conn.execute("DELETE FROM alliances WHERE id=?", (aid,))
        conn.commit()

def list_alliance_members(aid):
    with get_conn() as conn:
        return [dict(row) for row in conn.execute(
            """
            SELECT m.*, c.name AS country_name
            FROM alliance_members m
            LEFT JOIN countries c ON c.id = m.country_id
            WHERE m.alliance_id=?
            ORDER BY country_name
            """,
            (aid,)
        )]

def set_alliance_members(aid, country_ids, role="member"):
    with get_conn() as conn:
        conn.execute("DELETE FROM alliance_members WHERE alliance_id=?", (aid,))
        for cid in country_ids:
            conn.execute(
                "INSERT OR IGNORE INTO alliance_members (alliance_id, country_id, role) VALUES (?, ?, ?)",
                (aid, cid, role)
            )
        conn.commit()

def list_alliances_for_country(country_id):
    with get_conn() as conn:
        return [dict(row) for row in conn.execute(
            """
            SELECT a.*
            FROM alliances a
            JOIN alliance_members m ON m.alliance_id = a.id
            WHERE m.country_id = ?
            ORDER BY a.name
            """,
            (country_id,)
        )]
