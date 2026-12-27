# -*- coding: utf-8 -*-
"""
PetFlow SQLite 本地数据存储模块
数据库固定保存在用户数据目录，程序更新不会覆盖个人记录；
同时支持高频微打卡（跨天每 5 次额外亮 1 盏灯）与多端双向云同步合并。
"""
import json
import os
import shutil
import sqlite3
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from text_format import (
    micro_checkin_lines,
    numbered_plan_lines,
    progress_entries_to_text,
    text_to_progress_entries,
    timestamped_progress_lines,
)

MICRO_CHECKINS_PER_LAMP = 5

# Keep the storage namespace stable when the macOS product name changes.
APP_DISPLAY_NAME = "LightFlow" if sys.platform == "darwin" else "PetFlow"

COSMIC_STAGES = [
    ("☄️", "陨石"),
    ("🌙", "月亮"),
    ("🌍", "地球"),
    ("☀️", "太阳"),
    ("🌌", "银河系"),
    ("✨", "宇宙"),
    ("🕳️", "黑洞"),
    ("💫", "多元宇宙"),
]

COSMIC_LEVELS = [
    {"level": 0, "min_minutes": 0, "icon": "🌑", "name": "未启程"},
    {"level": 1, "min_minutes": 1, "icon": "☄️", "name": "陨石"},
    {"level": 2, "min_minutes": 50, "icon": "🌙", "name": "月亮"},
    {"level": 3, "min_minutes": 100, "icon": "🌍", "name": "地球"},
    {"level": 4, "min_minutes": 180, "icon": "☀️", "name": "太阳"},
    {"level": 5, "min_minutes": 270, "icon": "🌌", "name": "银河系"},
    {"level": 6, "min_minutes": 360, "icon": "✨", "name": "宇宙"},
    {"level": 7, "min_minutes": 480, "icon": "🕳️", "name": "黑洞"},
    {"level": 8, "min_minutes": 600, "icon": "💫", "name": "多元宇宙"},
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def get_cosmic_stage(index: int):
    return COSMIC_STAGES[min(max(index, 0), len(COSMIC_STAGES) - 1)]


def format_duration(minutes: int) -> str:
    mins = max(0, int(minutes))
    if mins == 0:
        return "0m"
    if mins < 60:
        return f"{mins}m"
    hours, rem = divmod(mins, 60)
    return f"{hours}h" if rem == 0 else f"{hours}h {rem}m"


def get_focus_level_info(minutes: int) -> Dict[str, Any]:
    mins = max(0, int(minutes))
    current = COSMIC_LEVELS[0]
    for tier in COSMIC_LEVELS:
        if mins >= tier["min_minutes"]:
            current = tier
        else:
            break

    idx = current["level"]
    if idx + 1 < len(COSMIC_LEVELS):
        nxt = COSMIC_LEVELS[idx + 1]
        span = max(1, nxt["min_minutes"] - current["min_minutes"])
        gained = max(0, mins - current["min_minutes"])
        progress_pct = min(100, max(0, round(gained / span * 100)))
        remaining = max(0, nxt["min_minutes"] - mins)
        return {
            **current,
            "minutes": mins,
            "next_level": nxt["level"],
            "next_icon": nxt["icon"],
            "next_name": nxt["name"],
            "next_min_minutes": nxt["min_minutes"],
            "remaining_minutes": remaining,
            "progress_pct": progress_pct,
        }

    return {
        **current,
        "minutes": mins,
        "next_level": None,
        "next_icon": None,
        "next_name": None,
        "next_min_minutes": None,
        "remaining_minutes": 0,
        "progress_pct": 100,
    }


def _legacy_id(*parts):
    # Stable across reads and devices without rewriting the legacy database.
    return uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(parts, ensure_ascii=False)).hex


def _normalize_progress_entries(raw_entries, day=""):
    normalized = []
    if isinstance(raw_entries, str):
        raw_entries = text_to_progress_entries(raw_entries)
    for i, raw in enumerate(raw_entries or []):
        item = raw if isinstance(raw, dict) else {"text": str(raw)}
        text = str(item.get("text", item.get("content", "")) or "")
        ts = str(item.get("time") or "").strip()
        entry = dict(item, time=ts, text=text)
        if text.strip():
            entry["id"] = str(item.get("id") or _legacy_id(day, "progress", i, ts, text))
            created = item.get("createdAt") or item.get("added_at")
            if created:
                entry["createdAt"] = entry["added_at"] = created
        normalized.append(entry)
    return normalized


def _normalize_plans(raw, day, kind):
    plans = []
    if isinstance(raw, str):
        raw = raw.splitlines()
    for i, value in enumerate(raw or []):
        item = dict(value) if isinstance(value, dict) else {"text": str(value)}
        item["text"] = str(item.get("text", ""))
        item.setdefault("done", False)
        item["id"] = str(item.get("id") or _legacy_id(day, kind, i, item["text"]))
        logs = []
        for j, raw_log in enumerate(item.get("logs") or []):
            log = dict(raw_log) if isinstance(raw_log, dict) else {"content": str(raw_log)}
            log["id"] = str(log.get("id") or _legacy_id(item["id"], j))
            log["time"] = str(log.get("time") or "")
            log["createdAt"] = str(log.get("createdAt") or log.get("added_at") or "")
            log["content"] = str(log.get("content", log.get("text")) or "")
            logs.append(log)
        item["logs"] = logs
        plans.append(item)
    return plans


def _incoming_plans(raw, day, kind, local):
    # Older clients may send only titles. An explicit logs=[] is a real deletion.
    raw = raw.splitlines() if isinstance(raw, str) else raw or []
    plans = _normalize_plans(raw, day, kind)
    previous = {p["id"]: p for p in local}
    used = {p["id"] for p in plans}
    for source, plan in zip(raw, plans):
        if isinstance(source, dict) and "logs" in source:
            continue
        old = previous.get(plan["id"])
        if not old and not (isinstance(source, dict) and source.get("id")):
            matches = [p for p in local if p["text"] == plan["text"] and p["id"] not in used]
            if len(matches) == 1:
                old = matches[0]
        if old:
            plan["id"], plan["logs"] = old["id"], old["logs"]
            used.add(old["id"])
    return plans


def _daily_entries(day, raw, text):
    entries = _normalize_progress_entries(raw, day)
    if text and not any(e["text"].strip() for e in entries):
        return _normalize_progress_entries(text_to_progress_entries(text), day)
    return entries


def get_app_data_dir() -> str:
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    data_dir = os.path.join(os.path.abspath(base), "PetFlow")
    os.makedirs(data_dir, exist_ok=True)
    return data_dir


def get_default_db_path() -> str:
    data_dir = get_app_data_dir()
    target = os.path.join(data_dir, "petflow.db")
    if not os.path.exists(target):
        candidates = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "petflow.db")]
        if getattr(sys, "frozen", False):
            candidates.append(os.path.join(os.path.dirname(sys.executable), "petflow.db"))
        candidates.append(os.path.join(os.getcwd(), "petflow.db"))
        for candidate in candidates:
            if os.path.isfile(candidate) and os.path.abspath(candidate) != os.path.abspath(target):
                temporary = target + ".migrating"
                try:
                    shutil.copy2(candidate, temporary)
                    os.replace(temporary, target)
                finally:
                    if os.path.exists(temporary):
                        os.remove(temporary)
                break
    return target


class PetFlowDB:
    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            db_path = get_default_db_path()
        else:
            os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_tables()
        self._ensure_default_habit()
        self._migrate_sync_metadata()

    def _init_tables(self):
        cur = self.conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS active_habit (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                habit_name TEXT NOT NULL,
                pet_name TEXT NOT NULL,
                species TEXT NOT NULL DEFAULT 'cat',
                color TEXT NOT NULL DEFAULT '#f59e0b',
                target_days INTEGER NOT NULL DEFAULT 21,
                check_in_count INTEGER NOT NULL DEFAULT 0,
                checked_dates TEXT NOT NULL DEFAULT '[]',
                updated_at TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS habit_checkins (
                date_key TEXT PRIMARY KEY,
                checked INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS habit_archives (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                habit_name TEXT NOT NULL,
                checked_dates TEXT NOT NULL,
                archived_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS micro_checkins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id TEXT UNIQUE NOT NULL,
                date_key TEXT NOT NULL,
                time_str TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                deleted INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS graduated_pets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                habit_name TEXT NOT NULL,
                pet_name TEXT NOT NULL,
                species TEXT NOT NULL DEFAULT 'cat',
                days INTEGER NOT NULL DEFAULT 21,
                finished_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS daily_records (
                date_key TEXT PRIMARY KEY,
                work_plans TEXT NOT NULL DEFAULT '[]',
                life_plans TEXT NOT NULL DEFAULT '[]',
                pomo_count INTEGER NOT NULL DEFAULT 0,
                focus_minutes INTEGER NOT NULL DEFAULT 0,
                progress TEXT NOT NULL DEFAULT '',
                progress_entries TEXT NOT NULL DEFAULT '[]',
                summary TEXT NOT NULL DEFAULT '',
                tomorrow TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT '',
                focus_updated_at TEXT NOT NULL DEFAULT '',
                progress_updated_at TEXT NOT NULL DEFAULT '',
                plans_updated_at TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS backlog_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id TEXT NOT NULL DEFAULT '',
                text TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                completed_at TEXT NOT NULL DEFAULT '',
                deleted INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS companion_progress (
                companion_type TEXT PRIMARY KEY,
                target_days INTEGER NOT NULL DEFAULT 30,
                check_in_count INTEGER NOT NULL DEFAULT 0,
                checked_dates TEXT NOT NULL DEFAULT '[]'
            );

            CREATE TABLE IF NOT EXISTS lamp_suns (
                cycle_index INTEGER PRIMARY KEY,
                unlocked_at TEXT NOT NULL
            );
            """
        )

        # Additive column migrations for older local DBs
        habit_cols = {row[1] for row in cur.execute("PRAGMA table_info(active_habit)").fetchall()}
        if "companion_type" not in habit_cols:
            cur.execute("ALTER TABLE active_habit ADD COLUMN companion_type TEXT NOT NULL DEFAULT 'cat'")
        if "updated_at" not in habit_cols:
            cur.execute("ALTER TABLE active_habit ADD COLUMN updated_at TEXT NOT NULL DEFAULT ''")

        record_cols = {row[1] for row in cur.execute("PRAGMA table_info(daily_records)").fetchall()}
        if "focus_minutes" not in record_cols:
            cur.execute("ALTER TABLE daily_records ADD COLUMN focus_minutes INTEGER NOT NULL DEFAULT 0")
            cur.execute(
                "UPDATE daily_records SET focus_minutes = pomo_count * 50 WHERE pomo_count > 0 AND focus_minutes = 0"
            )
        if "progress_entries" not in record_cols:
            cur.execute("ALTER TABLE daily_records ADD COLUMN progress_entries TEXT NOT NULL DEFAULT '[]'")
        if "focus_updated_at" not in record_cols:
            cur.execute("ALTER TABLE daily_records ADD COLUMN focus_updated_at TEXT NOT NULL DEFAULT ''")
        if "progress_updated_at" not in record_cols:
            cur.execute("ALTER TABLE daily_records ADD COLUMN progress_updated_at TEXT NOT NULL DEFAULT ''")
        if "plans_updated_at" not in record_cols:
            cur.execute("ALTER TABLE daily_records ADD COLUMN plans_updated_at TEXT NOT NULL DEFAULT ''")

        backlog_cols = {row[1] for row in cur.execute("PRAGMA table_info(backlog_items)").fetchall()}
        if "client_id" not in backlog_cols:
            cur.execute("ALTER TABLE backlog_items ADD COLUMN client_id TEXT NOT NULL DEFAULT ''")
        if "deleted" not in backlog_cols:
            cur.execute("ALTER TABLE backlog_items ADD COLUMN deleted INTEGER NOT NULL DEFAULT 0")
        if "updated_at" not in backlog_cols:
            cur.execute("ALTER TABLE backlog_items ADD COLUMN updated_at TEXT NOT NULL DEFAULT ''")

        cur.execute(
            """
            UPDATE companion_progress
            SET check_in_count = MIN(30, ROUND(check_in_count * 30.0 / 14.0)), target_days = 30
            WHERE companion_type = 'lotus' AND target_days = 14
            """
        )
        self.conn.commit()

    def _ensure_default_habit(self):
        cur = self.conn.cursor()
        row = cur.execute("SELECT id FROM active_habit WHERE id = 1").fetchone()
        if not row:
            # A local placeholder must lose to an existing synced name on first launch.
            # A deliberate rename still gets its own current timestamp.
            cur.execute(
                """
                INSERT INTO active_habit (id, habit_name, pet_name, species, color, target_days, check_in_count, checked_dates, updated_at)
                VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                ("早起阅读 30 分钟", "橘宝", "cat", "#f59e0b", 30, 0, "[]", "1970-01-01T00:00:00.000000Z"),
            )
            self.conn.commit()

    def _migrate_sync_metadata(self):
        cur = self.conn.cursor()
        now_iso = utc_now_iso()

        # Backfill habit_checkins from existing active_habit.checked_dates
        habit = self.get_active_habit()
        for d_key in habit["checked_dates"]:
            cur.execute(
                "INSERT OR IGNORE INTO habit_checkins (date_key, checked, updated_at) VALUES (?, 1, ?)",
                (d_key, "2020-01-01T00:00:00.000000Z"),
            )

        # Repair cached dates even when an earlier sync already received the latest rows.
        self._refresh_checkin_cache()

        # Backfill backlog client_id & updated_at
        rows = cur.execute("SELECT id, client_id, updated_at FROM backlog_items").fetchall()
        for row in rows:
            cid = row["client_id"] or uuid.uuid4().hex
            upd = row["updated_at"] or now_iso
            if not row["client_id"] or not row["updated_at"]:
                cur.execute(
                    "UPDATE backlog_items SET client_id = ?, updated_at = ? WHERE id = ?",
                    (cid, upd, row["id"]),
                )

        # Backfill active_habit.updated_at
        cur.execute("UPDATE active_habit SET updated_at = ? WHERE id = 1 AND updated_at = ''", ("2020-01-01T00:00:00.000000Z",))
        self.conn.commit()

    # ---------- Active Habit & Lamp Check-ins ----------
    def _refresh_checkin_cache(self):
        dates = [row[0] for row in self.conn.execute(
            "SELECT date_key FROM habit_checkins WHERE checked = 1 ORDER BY date_key"
        )]
        values = (json.dumps(dates), len(dates))
        self.conn.execute(
            "UPDATE active_habit SET checked_dates = ?, check_in_count = ? WHERE id = 1", values
        )
        self.conn.execute("""
            INSERT INTO companion_progress (companion_type, checked_dates, check_in_count)
            SELECT companion_type, ?, ? FROM active_habit WHERE id = 1 AND companion_type != 'cat'
            ON CONFLICT(companion_type) DO UPDATE SET
                checked_dates = excluded.checked_dates, check_in_count = excluded.check_in_count
        """, values)

    def get_active_habit(self) -> Dict[str, Any]:
        row = self.conn.execute("SELECT * FROM active_habit WHERE id = 1").fetchone()
        kind = row["companion_type"] or "cat"
        result = {
            "habit_name": row["habit_name"],
            "pet_name": row["pet_name"],
            "species": row["species"],
            "color": row["color"],
            "companion_type": kind,
            "target_days": int(row["target_days"]),
            "check_in_count": int(row["check_in_count"]),
            "checked_dates": json.loads(row["checked_dates"] or "[]"),
            "updated_at": row["updated_at"] or "",
        }
        if kind != "cat":
            progress = self.conn.execute(
                "SELECT * FROM companion_progress WHERE companion_type = ?", (kind,)
            ).fetchone()
            if progress:
                result["target_days"] = int(progress["target_days"])
                result["check_in_count"] = int(progress["check_in_count"])
                result["checked_dates"] = json.loads(progress["checked_dates"] or "[]")
            else:
                result["target_days"] = 30
                result["check_in_count"] = 0
                result["checked_dates"] = []
        return result

    def rename_habit(self, new_name: str, *, expected_version=None, updated_at=None):
        """A rename must not write any daily check-in or cached progress."""
        name = new_name.strip()
        if not name:
            raise ValueError("请填写习惯名称。")
        with self.conn:
            self.conn.execute("BEGIN IMMEDIATE")
            current = self.get_active_habit()
            if expected_version is not None and current["updated_at"] != expected_version:
                raise ValueError("习惯已在其他地方更新，请重新打开窗口。")
            if name != current["habit_name"]:
                self.conn.execute(
                    "UPDATE active_habit SET habit_name = ?, updated_at = ? WHERE id = 1",
                    (name, updated_at or utc_now_iso()),
                )

    def list_habit_archives(self):
        rows = self.conn.execute("SELECT * FROM habit_archives ORDER BY id DESC")
        return [dict(row, checked_dates=json.loads(row["checked_dates"])) for row in rows]

    def _archive_current(self, current, stamp):
        dates = [r[0] for r in self.conn.execute(
            "SELECT date_key FROM habit_checkins WHERE checked = 1 ORDER BY date_key"
        )]
        self.conn.execute(
            "INSERT INTO habit_archives(habit_name, checked_dates, archived_at) VALUES (?, ?, ?)",
            (current["habit_name"], json.dumps(dates), stamp),
        )

    def switch_habit(self, new_name=None, *, archive_id=None, expected_version=None):
        """Snapshot the outgoing habit before changing the single synchronized timeline."""
        if (new_name is None) == (archive_id is None):
            raise ValueError("请选择新习惯或一份归档。")
        with self.conn:
            self.conn.execute("BEGIN IMMEDIATE")
            current = self.get_active_habit()
            if expected_version is not None and current["updated_at"] != expected_version:
                raise ValueError("习惯已在其他地方更新，请重新打开窗口。")
            if archive_id is not None:
                row = self.conn.execute(
                    "SELECT * FROM habit_archives WHERE id = ?", (archive_id,)
                ).fetchone()
                if row is None:
                    raise ValueError("没有找到这份归档。")
                name, dates = row["habit_name"], set(json.loads(row["checked_dates"]))
            else:
                name, dates = new_name.strip(), set()
                if not name or name == current["habit_name"]:
                    raise ValueError("请为新习惯填写不同的名称。")
            ts = utc_now_iso()
            self._archive_current(current, ts)
            self.conn.execute(
                "UPDATE active_habit SET habit_name = ?, updated_at = ? WHERE id = 1",
                (name, ts),
            )
            # Keep tombstones for the existing Cloudflare per-date sync protocol.
            self.conn.execute(
                "UPDATE habit_checkins SET checked = 0, updated_at = ? WHERE checked = 1", (ts,)
            )
            self.conn.executemany(
                """INSERT INTO habit_checkins(date_key, checked, updated_at) VALUES (?, 1, ?)
                   ON CONFLICT(date_key) DO UPDATE SET checked = 1, updated_at = excluded.updated_at""",
                [(day, ts) for day in sorted(dates)],
            )
            self._refresh_checkin_cache()

    def save_active_habit(self, habit: Dict[str, Any], updated_at: Optional[str] = None):
        kind = habit.get("companion_type", "cat")
        existing = self.conn.execute("SELECT * FROM active_habit WHERE id = 1").fetchone()
        # A different name in a legacy settings form never means "erase dates".
        if habit["habit_name"].strip() != existing["habit_name"]:
            return self.rename_habit(habit["habit_name"], updated_at=updated_at)
        ts = updated_at or utc_now_iso()
        new_checked_dates = sorted(set(habit.get("checked_dates", self.get_active_habit()["checked_dates"])))

        if kind == "cat":
            if existing["companion_type"] == "cat":
                target_days = int(habit.get("target_days", 30))
                check_in_count = len(new_checked_dates)
                checked_dates = json.dumps(new_checked_dates, ensure_ascii=False)
            else:
                target_days = int(existing["target_days"])
                check_in_count = int(existing["check_in_count"])
                checked_dates = existing["checked_dates"]
        else:
            target_days = int(existing["target_days"])
            check_in_count = int(existing["check_in_count"])
            checked_dates = existing["checked_dates"]
            existing_progress = self.conn.execute(
                "SELECT * FROM companion_progress WHERE companion_type = ?", (kind,)
            ).fetchone()
            if existing["companion_type"] == kind:
                progress_target = 30 if kind == "lotus" else int(habit.get("target_days", 30))
                progress_count = len(new_checked_dates) if existing_progress else 0
                progress_dates = new_checked_dates if existing_progress else []
            elif existing_progress:
                progress_target = int(existing_progress["target_days"])
                progress_count = int(existing_progress["check_in_count"])
                progress_dates = json.loads(existing_progress["checked_dates"] or "[]")
            else:
                progress_target = 30 if kind == "lotus" else int(habit.get("target_days", 30))
                progress_count = 0
                progress_dates = []
            self.conn.execute(
                """
                INSERT INTO companion_progress (companion_type, target_days, check_in_count, checked_dates)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(companion_type) DO UPDATE SET
                    target_days = excluded.target_days,
                    check_in_count = excluded.check_in_count,
                    checked_dates = excluded.checked_dates
                """,
                (
                    kind,
                    progress_target,
                    progress_count,
                    json.dumps(sorted(set(progress_dates)), ensure_ascii=False),
                ),
            )

        self.conn.execute(
            """
            UPDATE active_habit
            SET habit_name = ?, pet_name = ?, species = ?, color = ?,
                target_days = ?, check_in_count = ?, checked_dates = ?, companion_type = ?, updated_at = ?
            WHERE id = 1
            """,
            (
                habit["habit_name"],
                habit["pet_name"],
                habit.get("species", "cat"),
                habit.get("color", "#f59e0b"),
                target_days,
                check_in_count,
                checked_dates,
                kind,
                ts,
            ),
        )
        # Keep habit_checkins aligned when habit is reset (e.g. switched habit)
        old_dates = {row[0] for row in self.conn.execute(
            "SELECT date_key FROM habit_checkins WHERE checked = 1"
        )}
        new_dates_set = set(new_checked_dates)
        for removed in old_dates - new_dates_set:
            self.conn.execute(
                """
                INSERT INTO habit_checkins (date_key, checked, updated_at) VALUES (?, 0, ?)
                ON CONFLICT(date_key) DO UPDATE SET checked = 0, updated_at = excluded.updated_at
                """,
                (removed, ts),
            )
        for added in new_dates_set - old_dates:
            self.conn.execute(
                """
                INSERT INTO habit_checkins (date_key, checked, updated_at) VALUES (?, 1, ?)
                ON CONFLICT(date_key) DO UPDATE SET checked = 1, updated_at = excluded.updated_at
                """,
                (added, ts),
            )
        self.conn.commit()

    def toggle_habit_checkin(self, date_key: str) -> Dict[str, Any]:
        habit = self.get_active_habit()
        checked = date_key not in habit["checked_dates"]
        ts = utc_now_iso()
        self.conn.execute(
            """
            INSERT INTO habit_checkins (date_key, checked, updated_at) VALUES (?, ?, ?)
            ON CONFLICT(date_key) DO UPDATE SET checked = excluded.checked, updated_at = excluded.updated_at
            """,
            (date_key, 1 if checked else 0, ts),
        )
        self._refresh_checkin_cache()
        self.conn.commit()
        return {"habit": self.get_active_habit(), "checked": checked}

    # ---------- High-Frequency Micro Check-ins (5 micro -> +1 bonus lamp, cumulative) ----------
    def add_micro_checkin(
        self,
        date_key: str,
        note: str = "",
        time_str: Optional[str] = None,
        client_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        cid = client_id or uuid.uuid4().hex
        now_local = datetime.now()
        t_str = (time_str if time_str is not None else now_local.strftime("%H:%M")).strip()
        created_at = now_local.strftime("%Y-%m-%d %H:%M:%S")
        updated_at = utc_now_iso()
        cleaned_note = note.strip()
        self.conn.execute(
            """
            INSERT INTO micro_checkins (client_id, date_key, time_str, note, created_at, deleted, updated_at)
            VALUES (?, ?, ?, ?, ?, 0, ?)
            """,
            (cid, date_key, t_str, cleaned_note, created_at, updated_at),
        )
        self.conn.commit()
        return {
            "client_id": cid,
            "date_key": date_key,
            "time_str": t_str,
            "note": cleaned_note,
            "created_at": created_at,
            "deleted": 0,
            "updated_at": updated_at,
        }

    def get_micro_checkins(
        self, date_key: Optional[str] = None, include_deleted: bool = False
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if date_key is not None:
            clauses.append("date_key = ?")
            params.append(date_key)
        if not include_deleted:
            clauses.append("deleted = 0")
        query = "SELECT * FROM micro_checkins"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY date_key ASC, created_at ASC, id ASC"
        return [dict(row) for row in self.conn.execute(query, params).fetchall()]

    def delete_micro_checkin(self, client_id: str) -> bool:
        cur = self.conn.execute(
            "UPDATE micro_checkins SET deleted = 1, updated_at = ? WHERE client_id = ? AND deleted = 0",
            (utc_now_iso(), client_id),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def undo_last_micro_checkin(self, date_key: str) -> Optional[Dict[str, Any]]:
        row = self.conn.execute(
            "SELECT * FROM micro_checkins WHERE date_key = ? AND deleted = 0 ORDER BY created_at DESC, id DESC LIMIT 1",
            (date_key,),
        ).fetchone()
        if not row:
            return None
        self.delete_micro_checkin(row["client_id"])
        return dict(row)

    def get_total_micro_count(self) -> int:
        row = self.conn.execute("SELECT COUNT(*) AS cnt FROM micro_checkins WHERE deleted = 0").fetchone()
        return int(row["cnt"]) if row else 0

    def get_lamp_stats(self, date_key: Optional[str] = None) -> Dict[str, Any]:
        target_date = date_key or date.today().isoformat()
        habit = self.get_active_habit()
        base_checkins = len(habit["checked_dates"])
        total_micro = self.get_total_micro_count()
        bonus_lamps = total_micro // MICRO_CHECKINS_PER_LAMP
        micro_remainder = total_micro % MICRO_CHECKINS_PER_LAMP
        date_micro_items = self.get_micro_checkins(date_key=target_date)
        total_lamps = base_checkins + bonus_lamps
        current_lamps = total_lamps % 30
        current_moons = current_lamps // 10
        round_index = total_lamps // 30 + 1
        suns = self.sync_lamp_suns(total_lamps_override=total_lamps)
        return {
            "habit_name": habit["habit_name"],
            "checked_dates": habit["checked_dates"],
            "is_checked_on_date": target_date in habit["checked_dates"],
            "base_checkins": base_checkins,
            "total_micro": total_micro,
            "bonus_lamps": bonus_lamps,
            "micro_remainder": micro_remainder,
            "date_micro_count": len(date_micro_items),
            "date_micro_items": date_micro_items,
            "total_lamps": total_lamps,
            "current_lamps": current_lamps,
            "current_moons": current_moons,
            "round_index": round_index,
            "sun_count": len(suns),
        }

    def add_graduated_pet(self, habit_name: str, pet_name: str, species: str, days: int):
        self.conn.execute(
            """
            INSERT INTO graduated_pets (habit_name, pet_name, species, days, finished_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (habit_name, pet_name, species, days, date.today().isoformat()),
        )
        self.conn.commit()

    def get_graduated_pets(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute("SELECT * FROM graduated_pets ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

    # ---------- Daily Records ----------
    @staticmethod
    def _extract_focus_minutes(row: sqlite3.Row) -> int:
        mins = int(row["focus_minutes"] or 0) if "focus_minutes" in row.keys() else 0
        if mins == 0 and int(row["pomo_count"] or 0) > 0:
            mins = int(row["pomo_count"]) * 50
        return max(0, mins)

    def get_record(self, date_key: str) -> Dict[str, Any]:
        row = self.conn.execute(
            "SELECT * FROM daily_records WHERE date_key = ?", (date_key,)
        ).fetchone()
        if not row:
            return {
                "date_key": date_key,
                "work_plans": [],
                "life_plans": [],
                "pomo_count": 0,
                "focus_minutes": 0,
                "progress": "",
                "progress_entries": [],
                "summary": "",
                "tomorrow": "",
                "updated_at": "",
                "focus_updated_at": "",
                "progress_updated_at": "",
                "plans_updated_at": "",
            }
        focus_minutes = self._extract_focus_minutes(row)
        progress_text = row["progress"] or ""
        raw_entries = json.loads(row["progress_entries"] or "[]") if "progress_entries" in row.keys() else []
        entries = _daily_entries(date_key, raw_entries, progress_text)
        if not progress_text and any(e["text"].strip() for e in entries):
            progress_text = progress_entries_to_text(entries)
        return {
            "date_key": row["date_key"],
            "work_plans": _normalize_plans(json.loads(row["work_plans"] or "[]"), date_key, "work"),
            "life_plans": _normalize_plans(json.loads(row["life_plans"] or "[]"), date_key, "life"),
            "pomo_count": int(row["pomo_count"] or 0),
            "focus_minutes": focus_minutes,
            "progress": progress_text,
            "progress_entries": entries,
            "summary": row["summary"] or "",
            "tomorrow": row["tomorrow"] or "",
            "updated_at": row["updated_at"] or "",
            "focus_updated_at": row["focus_updated_at"] or "",
            "progress_updated_at": row["progress_updated_at"] or "",
            "plans_updated_at": row["plans_updated_at"] or "",
        }

    def save_record(self, date_key: str, record: Dict[str, Any], *, from_sync=False):
        existing = self.get_record(date_key)
        now_iso = utc_now_iso()
        focus_minutes = max(0, int(record.get("focus_minutes", 0)))
        if focus_minutes == 0 and int(record.get("pomo_count", 0)) > 0 and "focus_minutes" not in record:
            focus_minutes = int(record["pomo_count"]) * 50
        pomo_count = int(record.get("pomo_count", focus_minutes // 50))
        if "focus_minutes" in record:
            pomo_count = focus_minutes // 50

        progress_text = record.get("progress", "")
        entries = _daily_entries(date_key, record.get("progress_entries"), progress_text)
        if not progress_text:
            progress_text = progress_entries_to_text(entries)
        work_plans = _normalize_plans(record.get("work_plans"), date_key, "work")
        life_plans = _normalize_plans(record.get("life_plans"), date_key, "life")
        summary = record.get("summary", "")
        tomorrow = record.get("tomorrow", "")

        focus_updated_at = record.get("focus_updated_at") or existing["focus_updated_at"]
        if focus_minutes != existing["focus_minutes"]:
            focus_updated_at = now_iso

        progress_updated_at = record.get("progress_updated_at") or existing["progress_updated_at"]
        if entries != existing["progress_entries"] or progress_text != existing["progress"]:
            progress_updated_at = now_iso

        plans_updated_at = record.get("plans_updated_at") or existing["plans_updated_at"]
        if (
            work_plans != existing["work_plans"]
            or life_plans != existing["life_plans"]
            or summary != existing["summary"]
            or tomorrow != existing["tomorrow"]
        ):
            plans_updated_at = now_iso

        if from_sync:
            # Preserve the server's field versions so the next poll is idempotent.
            focus_updated_at = record["focus_updated_at"]
            progress_updated_at = record["progress_updated_at"]
            plans_updated_at = record["plans_updated_at"]
        updated_at = max(record.get("updated_at") or now_iso, plans_updated_at, progress_updated_at, focus_updated_at)
        self.conn.execute(
            """
            INSERT INTO daily_records
                (date_key, work_plans, life_plans, pomo_count, focus_minutes, progress, progress_entries,
                 summary, tomorrow, updated_at, focus_updated_at, progress_updated_at, plans_updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date_key) DO UPDATE SET
                work_plans = excluded.work_plans,
                life_plans = excluded.life_plans,
                pomo_count = excluded.pomo_count,
                focus_minutes = excluded.focus_minutes,
                progress = excluded.progress,
                progress_entries = excluded.progress_entries,
                summary = excluded.summary,
                tomorrow = excluded.tomorrow,
                updated_at = excluded.updated_at,
                focus_updated_at = excluded.focus_updated_at,
                progress_updated_at = excluded.progress_updated_at,
                plans_updated_at = excluded.plans_updated_at
            """,
            (
                date_key,
                json.dumps(work_plans, ensure_ascii=False),
                json.dumps(life_plans, ensure_ascii=False),
                pomo_count,
                focus_minutes,
                progress_text,
                json.dumps(entries, ensure_ascii=False),
                summary,
                tomorrow,
                updated_at,
                focus_updated_at,
                progress_updated_at,
                plans_updated_at,
            ),
        )
        self.conn.commit()

    @staticmethod
    def _record_is_nonempty(rec: Dict[str, Any]) -> bool:
        return bool(
            rec.get("work_plans")
            or rec.get("life_plans")
            or (rec.get("focus_minutes", 0) > 0)
            or (rec.get("pomo_count", 0) > 0)
            or (rec.get("progress", "").strip())
            or any(str(item.get("text", "")).strip() for item in rec.get("progress_entries", []))
            or (rec.get("summary", "").strip())
            or (rec.get("tomorrow", "").strip())
        )

    def get_recorded_dates(self) -> List[str]:
        habit = self.get_active_habit()
        dates = set(habit["checked_dates"])
        for row in self.conn.execute("SELECT DISTINCT date_key FROM micro_checkins WHERE deleted = 0").fetchall():
            dates.add(row["date_key"])
        rows = self.conn.execute("SELECT * FROM daily_records").fetchall()
        for row in rows:
            raw_entries = json.loads(row["progress_entries"] or "[]") if "progress_entries" in row.keys() else []
            rec = {
                "work_plans": json.loads(row["work_plans"] or "[]"),
                "life_plans": json.loads(row["life_plans"] or "[]"),
                "pomo_count": int(row["pomo_count"] or 0),
                "focus_minutes": self._extract_focus_minutes(row),
                "progress": row["progress"] or "",
                "progress_entries": _normalize_progress_entries(raw_entries, row["date_key"]),
                "summary": row["summary"] or "",
                "tomorrow": row["tomorrow"] or "",
            }
            if self._record_is_nonempty(rec):
                dates.add(row["date_key"])
        return sorted(dates)

    def get_focus_minutes_map(self) -> Dict[str, int]:
        rows = self.conn.execute("SELECT date_key, pomo_count, focus_minutes FROM daily_records").fetchall()
        result: Dict[str, int] = {}
        for row in rows:
            mins = self._extract_focus_minutes(row)
            if mins > 0:
                result[row["date_key"]] = mins
        return result

    def get_focus_summary(self, date_key: str) -> Dict[str, int]:
        focus_map = self.get_focus_minutes_map()
        try:
            anchor = date.fromisoformat(date_key)
        except ValueError:
            anchor = date.today()
        week_start = anchor - timedelta(days=anchor.weekday())
        week_end = week_start + timedelta(days=6)
        month_prefix = anchor.strftime("%Y-%m")

        today_minutes = focus_map.get(date_key, 0)
        week_minutes = 0
        month_minutes = 0
        total_minutes = 0
        active_days = 0
        for d_str, mins in focus_map.items():
            total_minutes += mins
            if mins > 0:
                active_days += 1
            if d_str.startswith(month_prefix):
                month_minutes += mins
            try:
                d_obj = date.fromisoformat(d_str)
                if week_start <= d_obj <= week_end:
                    week_minutes += mins
            except ValueError:
                pass
        return {
            "today_minutes": today_minutes,
            "week_minutes": week_minutes,
            "month_minutes": month_minutes,
            "total_minutes": total_minutes,
            "active_days": active_days,
        }

    # ---------- Lamp Achievements ----------
    def sync_lamp_suns(self, total_lamps_override: Optional[int] = None):
        if total_lamps_override is None:
            base = len(self.get_active_habit()["checked_dates"])
            bonus = self.get_total_micro_count() // MICRO_CHECKINS_PER_LAMP
            total = base + bonus
        else:
            total = total_lamps_override
        completed = total // 30
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for cycle_index in range(1, completed + 1):
            self.conn.execute(
                "INSERT OR IGNORE INTO lamp_suns (cycle_index, unlocked_at) VALUES (?, ?)",
                (cycle_index, now_str),
            )
        self.conn.commit()
        return self.get_lamp_suns()

    def get_lamp_suns(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT cycle_index, unlocked_at FROM lamp_suns ORDER BY cycle_index DESC"
        ).fetchall()
        return [dict(row) for row in rows]

    # ---------- Long-term Backlog ----------
    def get_backlog_items(self, include_completed: bool = False, include_deleted: bool = False) -> List[Dict[str, Any]]:
        clauses = []
        if not include_deleted:
            clauses.append("deleted = 0")
        if not include_completed:
            clauses.append("done = 0")
        query = "SELECT * FROM backlog_items"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY done ASC, id ASC"
        return [dict(row) for row in self.conn.execute(query).fetchall()]

    def add_backlog_item(self, text: str, client_id: Optional[str] = None) -> int:
        cleaned = text.strip()
        if not cleaned:
            raise ValueError("待处理工作不能为空")
        cid = client_id or uuid.uuid4().hex
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur = self.conn.execute(
            "INSERT INTO backlog_items (client_id, text, done, created_at, completed_at, deleted, updated_at) VALUES (?, ?, 0, ?, '', 0, ?)",
            (cid, cleaned, now_str, utc_now_iso()),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def set_backlog_item_done(self, item_id: int, done: bool):
        completed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if done else ""
        self.conn.execute(
            "UPDATE backlog_items SET done = ?, completed_at = ?, updated_at = ? WHERE id = ?",
            (1 if done else 0, completed_at, utc_now_iso(), int(item_id)),
        )
        self.conn.commit()

    def delete_backlog_item(self, item_id: int):
        self.conn.execute(
            "UPDATE backlog_items SET deleted = 1, updated_at = ? WHERE id = ?",
            (utc_now_iso(), int(item_id)),
        )
        self.conn.commit()

    # ---------- Bidirectional Cloud Sync Helpers ----------
    def export_sync_payload(self) -> Dict[str, Any]:
        habit = self.get_active_habit()
        habit_checkins = [
            dict(row)
            for row in self.conn.execute("SELECT date_key, checked, updated_at FROM habit_checkins").fetchall()
        ]
        micro_checkins = self.get_micro_checkins(include_deleted=True)
        backlog_items = self.get_backlog_items(include_completed=True, include_deleted=True)
        daily_records = [
            self.get_record(row["date_key"])
            for row in self.conn.execute("SELECT date_key FROM daily_records ORDER BY date_key ASC").fetchall()
        ]
        return {
            "habit": {
                "habit_name": habit["habit_name"],
                "updated_at": habit["updated_at"],
            },
            "habit_checkins": habit_checkins,
            "micro_checkins": [
                {
                    "client_id": m["client_id"],
                    "date_key": m["date_key"],
                    "time_str": m["time_str"],
                    "note": m["note"],
                    "created_at": m["created_at"],
                    "deleted": int(m["deleted"]),
                    "updated_at": m["updated_at"],
                }
                for m in micro_checkins
            ],
            "backlog_items": [
                {
                    "client_id": b["client_id"],
                    "text": b["text"],
                    "done": int(b["done"]),
                    "created_at": b["created_at"],
                    "completed_at": b["completed_at"],
                    "deleted": int(b["deleted"]),
                    "updated_at": b["updated_at"],
                }
                for b in backlog_items
            ],
            "daily_records": daily_records,
        }

    @staticmethod
    def _merge_progress_entries(
        local_entries: List[Dict[str, str]],
        local_ts: str,
        remote_entries: List[Dict[str, str]],
        remote_ts: str,
    ) -> List[Dict[str, str]]:
        # If one side is empty and the other has data, or timestamps strictly dominate without extra ids
        if remote_ts > local_ts:
            base = _normalize_progress_entries(remote_entries)
            return base
        if local_ts > remote_ts:
            return _normalize_progress_entries(local_entries)
        # Equal timestamps: union by id preserving order
        seen = set()
        merged = []
        for entry in _normalize_progress_entries(local_entries) + _normalize_progress_entries(remote_entries):
            key = entry.get("id") or (entry["time"], entry["text"])
            if key in seen and entry["text"].strip():
                continue
            if entry["text"].strip():
                seen.add(key)
            merged.append(entry)
        return merged

    def merge_sync_payload(self, remote: Dict[str, Any]) -> bool:
        """将云端返回的全量/增量状态与本地安全合并；返回是否有本地可见变更。"""
        changed = False
        cur = self.conn.cursor()

        # 1. Habit name (LWW)
        r_habit = remote.get("habit") or {}
        if r_habit.get("habit_name"):
            local_habit = self.get_active_habit()
            if (r_habit.get("updated_at") or "") > (local_habit.get("updated_at") or ""):
                stamp = r_habit["updated_at"]
                if any(
                    not row.get("checked") and row.get("updated_at") == stamp
                    and row.get("date_key") in local_habit["checked_dates"]
                    for row in remote.get("habit_checkins", [])
                ):
                    self._archive_current(local_habit, utc_now_iso())
                cur.execute(
                    "UPDATE active_habit SET habit_name = ?, updated_at = ? WHERE id = 1",
                    (r_habit["habit_name"], r_habit["updated_at"]),
                )
                changed = True

        # 2. Per-date habit_checkins (LWW per date_key)
        checkins_changed = False
        for item in remote.get("habit_checkins", []):
            d_key = str(item.get("date_key", "")).strip()
            if not d_key:
                continue
            r_upd = str(item.get("updated_at", ""))
            r_chk = 1 if item.get("checked") else 0
            row = cur.execute("SELECT checked, updated_at FROM habit_checkins WHERE date_key = ?", (d_key,)).fetchone()
            if row is None or r_upd > (row["updated_at"] or ""):
                cur.execute(
                    """
                    INSERT INTO habit_checkins (date_key, checked, updated_at) VALUES (?, ?, ?)
                    ON CONFLICT(date_key) DO UPDATE SET checked = excluded.checked, updated_at = excluded.updated_at
                    """,
                    (d_key, r_chk, r_upd),
                )
                if row is None or int(row["checked"]) != r_chk:
                    checkins_changed = True
                    changed = True

        if checkins_changed:
            self._refresh_checkin_cache()

        # 3. Micro check-ins (per client_id LWW)
        for item in remote.get("micro_checkins", []):
            cid = str(item.get("client_id", "")).strip()
            if not cid:
                continue
            r_upd = str(item.get("updated_at", ""))
            row = cur.execute("SELECT updated_at, deleted, note FROM micro_checkins WHERE client_id = ?", (cid,)).fetchone()
            if row is None:
                cur.execute(
                    """
                    INSERT INTO micro_checkins (client_id, date_key, time_str, note, created_at, deleted, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cid,
                        str(item.get("date_key", "")),
                        str(item.get("time_str", "")),
                        str(item.get("note", "")),
                        str(item.get("created_at", "")),
                        1 if item.get("deleted") else 0,
                        r_upd,
                    ),
                )
                changed = True
            elif r_upd > (row["updated_at"] or ""):
                cur.execute(
                    """
                    UPDATE micro_checkins
                    SET date_key = ?, time_str = ?, note = ?, deleted = ?, updated_at = ?
                    WHERE client_id = ?
                    """,
                    (
                        str(item.get("date_key", "")),
                        str(item.get("time_str", "")),
                        str(item.get("note", "")),
                        1 if item.get("deleted") else 0,
                        r_upd,
                        cid,
                    ),
                )
                changed = True

        # 4. Backlog items (per client_id LWW)
        for item in remote.get("backlog_items", []):
            cid = str(item.get("client_id", "")).strip()
            if not cid:
                continue
            r_upd = str(item.get("updated_at", ""))
            row = cur.execute("SELECT id, updated_at FROM backlog_items WHERE client_id = ?", (cid,)).fetchone()
            if row is None:
                cur.execute(
                    """
                    INSERT INTO backlog_items (client_id, text, done, created_at, completed_at, deleted, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cid,
                        str(item.get("text", "")),
                        1 if item.get("done") else 0,
                        str(item.get("created_at", "")),
                        str(item.get("completed_at", "")),
                        1 if item.get("deleted") else 0,
                        r_upd,
                    ),
                )
                changed = True
            elif r_upd > (row["updated_at"] or ""):
                cur.execute(
                    """
                    UPDATE backlog_items
                    SET text = ?, done = ?, completed_at = ?, deleted = ?, updated_at = ?
                    WHERE client_id = ?
                    """,
                    (
                        str(item.get("text", "")),
                        1 if item.get("done") else 0,
                        str(item.get("completed_at", "")),
                        1 if item.get("deleted") else 0,
                        r_upd,
                        cid,
                    ),
                )
                changed = True

        # 5. Daily records (field-level LWW so mobile quick-progress/focus never overwrites PC plans/summary)
        for r_rec in remote.get("daily_records", []):
            d_key = str(r_rec.get("date_key", "")).strip()
            if not d_key:
                continue
            local_rec = self.get_record(d_key)
            merged = dict(local_rec)
            rec_dirty = False

            r_plans_ts = str(r_rec.get("plans_updated_at") or "")
            l_plans_ts = str(local_rec.get("plans_updated_at") or "")
            if r_plans_ts > l_plans_ts:
                for kind in ("work", "life"):
                    field = kind + "_plans"
                    if field not in r_rec:
                        continue
                    merged[field] = _incoming_plans(r_rec[field], d_key, kind, local_rec[field])
                merged["summary"] = r_rec.get("summary", local_rec["summary"])
                merged["tomorrow"] = r_rec.get("tomorrow", local_rec["tomorrow"])
                merged["plans_updated_at"] = r_plans_ts
                rec_dirty = True

            r_focus_ts = str(r_rec.get("focus_updated_at") or "")
            l_focus_ts = str(local_rec.get("focus_updated_at") or "")
            if r_focus_ts > l_focus_ts:
                merged["focus_minutes"] = max(0, int(r_rec.get("focus_minutes", 0)))
                merged["focus_updated_at"] = r_focus_ts
                rec_dirty = True

            r_prog_ts = str(r_rec.get("progress_updated_at") or "")
            l_prog_ts = str(local_rec.get("progress_updated_at") or "")
            if r_prog_ts > l_prog_ts:
                r_entries = _daily_entries(d_key, r_rec.get("progress_entries"), r_rec.get("progress", ""))
                merged["progress_entries"] = r_entries
                merged["progress"] = progress_entries_to_text(r_entries)
                merged["progress_updated_at"] = r_prog_ts
                rec_dirty = True

            if rec_dirty:
                merged["updated_at"] = max(
                    str(local_rec.get("updated_at") or ""),
                    str(r_rec.get("updated_at") or ""),
                    merged["plans_updated_at"],
                    merged["focus_updated_at"],
                    merged["progress_updated_at"],
                )
                self.save_record(d_key, merged, from_sync=True)
                changed = True

        self.conn.commit()
        if changed:
            self.sync_lamp_suns()
        return changed

    # ---------- Export All Records to TXT for AI Review ----------
    def build_all_records_txt(self) -> str:
        stats = self.get_lamp_stats()
        recorded_dates = self.get_recorded_dates()
        total_focus_minutes = 0
        focus_active_days = 0
        records_map: Dict[str, Dict[str, Any]] = {}
        for d in recorded_dates:
            rec = self.get_record(d)
            records_map[d] = rec
            mins = rec["focus_minutes"]
            total_focus_minutes += mins
            if mins > 0:
                focus_active_days += 1

        pct = round(stats["current_lamps"] / 30 * 100)
        avg_focus_min = round(total_focus_minutes / focus_active_days) if focus_active_days else 0

        lines = [
            "============================================================",
            f"{APP_DISPLAY_NAME} 努力点灯 — 全部历史记录导出（供 AI 复盘使用）",
            f"导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "============================================================",
            "",
            "【一、习惯养成与专注总览】",
            f"- 当前唯一养成习惯：{stats['habit_name']}",
            f"- 有效主打卡天数：{stats['base_checkins']} 天",
            f"- 累计充能次数：{stats['total_micro']} 次（额外点亮 {stats['bonus_lamps']} 盏灯，距下一盏 {stats['micro_remainder']}/5）",
            f"- 累计总点亮灯数：{stats['total_lamps']} 盏（当前第 {stats['round_index']} 轮：{stats['current_lamps']} / 30 盏，{pct}%）",
            f"- 本轮月亮：{stats['current_moons']} / 3 个",
            f"- 永久太阳成就：{stats['sun_count']} 颗",
            f"- 已打卡日期：{', '.join(stats['checked_dates']) if stats['checked_dates'] else '暂无'}",
            f"- 历史累计记录天数：{len(recorded_dates)} 天",
            f"- 历史累计专注时长：{format_duration(total_focus_minutes)}（共 {total_focus_minutes} 分钟 / {total_focus_minutes / 60:.1f} 小时）",
            f"- 专注投入天数：{focus_active_days} 天（有专注日均 {format_duration(avg_focus_min)}）",
            "",
            "【二、长期待处理工作】",
            *([f"- {item['text']}（添加于 {item['created_at']}）" for item in self.get_backlog_items()] or ["- 暂无长期待办"]),
            "",
            "【三、每日工作与生活详细记录】",
            "",
        ]

        if not recorded_dates:
            lines.append("暂无任何历史记录。")
        else:
            for d in recorded_dates:
                rec = records_map[d]
                checked_str = "已打卡" if d in stats["checked_dates"] else "未打卡"
                mins = rec["focus_minutes"]
                lvl = get_focus_level_info(mins)
                day_micros = self.get_micro_checkins(date_key=d)
                lines.append(f"-------------------- {d} --------------------")
                lines.append(f"习惯主打卡（{stats['habit_name']}）：{checked_str}")
                lines.append(f"充能打卡：{len(day_micros)} 次")
                if day_micros:
                    lines.extend([f"  - {line}" for line in micro_checkin_lines(day_micros)])
                lines.append(
                    f"当日专注时长：{format_duration(mins)}（{mins} 分钟）· 宇宙等级：{lvl['icon']} {lvl['name']} (Lv.{lvl['level']})"
                )
                lines.append("")
                lines.append("[工作计划]")
                lines.extend([f"  {line}" for line in numbered_plan_lines(rec["work_plans"])] or ["  无"])
                lines.append("[生活计划]")
                lines.extend([f"  {line}" for line in numbered_plan_lines(rec["life_plans"])] or ["  无"])
                lines.append("[其他进展]")
                prog_lines = timestamped_progress_lines(rec.get("progress_entries", []), rec["progress"])
                lines.extend([f"  {line}" for line in prog_lines] or ["  无"])
                lines.append("[小结]")
                lines.append(rec["summary"].strip() or "  无")
                if rec["tomorrow"].strip():
                    lines.append("[明日计划]")
                    lines.append(rec["tomorrow"].strip())
                lines.append("")

        lines.extend(
            [
                "============================================================",
                "【AI 复盘提示词参考】",
                "请根据以上全部记录，帮我总结这段时间的核心产出、每日专注时长与宇宙等级分布、每日充能与习惯坚持节奏、未完成任务的共性原因，并给出下一阶段的习惯与时间管理优化建议。",
                "============================================================",
            ]
        )
        return "\n".join(lines)

    def close(self):
        self.conn.close()
