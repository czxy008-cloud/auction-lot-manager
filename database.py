import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "auction.db")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS lots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    temp_id TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    era TEXT DEFAULT '',
    material TEXT DEFAULT '',
    estimate_low REAL DEFAULT 0,
    estimate_high REAL DEFAULT 0,
    consignor_name TEXT DEFAULT '',
    consignor_phone TEXT DEFAULT '',
    consignor_id_number TEXT DEFAULT '',
    description TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lot_images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id INTEGER NOT NULL,
    file_path TEXT NOT NULL,
    sort_order INTEGER DEFAULT 0,
    FOREIGN KEY (lot_id) REFERENCES lots(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS exhibitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id INTEGER NOT NULL,
    booth_number TEXT NOT NULL DEFAULT '',
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    FOREIGN KEY (lot_id) REFERENCES lots(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS bidders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL DEFAULT '',
    phone TEXT DEFAULT '',
    email TEXT DEFAULT '',
    address TEXT DEFAULT '',
    interest_categories TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
"""


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    conn.executescript(SCHEMA_SQL)
    conn.close()


class LotDB:
    @staticmethod
    def create_lot(temp_id, name="", era="", material="",
                   estimate_low=0, estimate_high=0,
                   consignor_name="", consignor_phone="",
                   consignor_id_number="", description=""):
        now = datetime.now().isoformat()
        conn = get_connection()
        try:
            cur = conn.execute(
                """INSERT INTO lots (temp_id, name, era, material,
                   estimate_low, estimate_high, consignor_name,
                   consignor_phone, consignor_id_number, description,
                   created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (temp_id, name, era, material, estimate_low, estimate_high,
                 consignor_name, consignor_phone, consignor_id_number,
                 description, now, now))
            conn.commit()
            return cur.lastrowid
        except sqlite3.IntegrityError:
            return None
        finally:
            conn.close()

    @staticmethod
    def update_lot(lot_id, **kwargs):
        if not kwargs:
            return
        kwargs["updated_at"] = datetime.now().isoformat()
        sets = ", ".join(f"{k}=?" for k in kwargs)
        vals = list(kwargs.values()) + [lot_id]
        conn = get_connection()
        conn.execute(f"UPDATE lots SET {sets} WHERE id=?", vals)
        conn.commit()
        conn.close()

    @staticmethod
    def delete_lot(lot_id):
        conn = get_connection()
        conn.execute("DELETE FROM lots WHERE id=?", (lot_id,))
        conn.commit()
        conn.close()

    @staticmethod
    def get_lot(lot_id):
        conn = get_connection()
        row = conn.execute("SELECT * FROM lots WHERE id=?", (lot_id,)).fetchone()
        conn.close()
        return dict(row) if row else None

    @staticmethod
    def get_all_lots():
        conn = get_connection()
        rows = conn.execute("SELECT * FROM lots ORDER BY id DESC").fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def search_lots(keyword):
        conn = get_connection()
        rows = conn.execute(
            """SELECT * FROM lots WHERE temp_id LIKE ? OR name LIKE ?
               OR consignor_name LIKE ? ORDER BY id DESC""",
            (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%")).fetchall()
        conn.close()
        return [dict(r) for r in rows]


class LotImageDB:
    @staticmethod
    def add_image(lot_id, file_path, sort_order=0):
        conn = get_connection()
        conn.execute(
            "INSERT INTO lot_images (lot_id, file_path, sort_order) VALUES (?,?,?)",
            (lot_id, file_path, sort_order))
        conn.commit()
        conn.close()

    @staticmethod
    def get_images(lot_id):
        conn = get_connection()
        rows = conn.execute(
            "SELECT * FROM lot_images WHERE lot_id=? ORDER BY sort_order",
            (lot_id,)).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def delete_image(image_id):
        conn = get_connection()
        conn.execute("DELETE FROM lot_images WHERE id=?", (image_id,))
        conn.commit()
        conn.close()

    @staticmethod
    def delete_images_by_lot(lot_id):
        conn = get_connection()
        conn.execute("DELETE FROM lot_images WHERE lot_id=?", (lot_id,))
        conn.commit()
        conn.close()


class ExhibitionDB:
    @staticmethod
    def create_exhibition(lot_id, booth_number, start_time, end_time):
        conn = get_connection()
        cur = conn.execute(
            """INSERT INTO exhibitions (lot_id, booth_number, start_time, end_time)
               VALUES (?,?,?,?)""",
            (lot_id, booth_number, start_time, end_time))
        conn.commit()
        eid = cur.lastrowid
        conn.close()
        return eid

    @staticmethod
    def update_exhibition(exhibition_id, **kwargs):
        if not kwargs:
            return
        sets = ", ".join(f"{k}=?" for k in kwargs)
        vals = list(kwargs.values()) + [exhibition_id]
        conn = get_connection()
        conn.execute(f"UPDATE exhibitions SET {sets} WHERE id=?", vals)
        conn.commit()
        conn.close()

    @staticmethod
    def delete_exhibition(exhibition_id):
        conn = get_connection()
        conn.execute("DELETE FROM exhibitions WHERE id=?", (exhibition_id,))
        conn.commit()
        conn.close()

    @staticmethod
    def get_all_exhibitions():
        conn = get_connection()
        rows = conn.execute(
            """SELECT e.*, l.temp_id, l.name as lot_name
               FROM exhibitions e LEFT JOIN lots l ON e.lot_id = l.id
               ORDER BY e.start_time""").fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def check_conflict(booth_number, start_time, end_time, exclude_id=None):
        conn = get_connection()
        if exclude_id:
            rows = conn.execute(
                """SELECT * FROM exhibitions
                   WHERE booth_number=? AND id!=?
                   AND (start_time < ? AND end_time > ?)""",
                (booth_number, exclude_id, end_time, start_time)).fetchall()
        else:
            rows = conn.execute(
                """SELECT * FROM exhibitions
                   WHERE booth_number=?
                   AND (start_time < ? AND end_time > ?)""",
                (booth_number, end_time, start_time)).fetchall()
        conn.close()
        return [dict(r) for r in rows]


class BidderDB:
    @staticmethod
    def create_bidder(name, phone="", email="", address="", interest_categories=""):
        now = datetime.now().isoformat()
        conn = get_connection()
        cur = conn.execute(
            """INSERT INTO bidders (name, phone, email, address,
               interest_categories, created_at) VALUES (?,?,?,?,?,?)""",
            (name, phone, email, address, interest_categories, now))
        conn.commit()
        bid = cur.lastrowid
        conn.close()
        return bid

    @staticmethod
    def update_bidder(bidder_id, **kwargs):
        if not kwargs:
            return
        sets = ", ".join(f"{k}=?" for k in kwargs)
        vals = list(kwargs.values()) + [bidder_id]
        conn = get_connection()
        conn.execute(f"UPDATE bidders SET {sets} WHERE id=?", vals)
        conn.commit()
        conn.close()

    @staticmethod
    def delete_bidder(bidder_id):
        conn = get_connection()
        conn.execute("DELETE FROM bidders WHERE id=?", (bidder_id,))
        conn.commit()
        conn.close()

    @staticmethod
    def get_all_bidders():
        conn = get_connection()
        rows = conn.execute("SELECT * FROM bidders ORDER BY id DESC").fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def search_bidders(keyword):
        conn = get_connection()
        rows = conn.execute(
            """SELECT * FROM bidders WHERE name LIKE ? OR phone LIKE ?
               OR interest_categories LIKE ? ORDER BY id DESC""",
            (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%")).fetchall()
        conn.close()
        return [dict(r) for r in rows]
