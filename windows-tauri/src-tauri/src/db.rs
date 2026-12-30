use chrono::{Datelike, Duration, Local, NaiveDate, Utc};
use rusqlite::{params, Connection, OptionalExtension};
use serde::{Deserialize, Serialize};
use serde_json::{json, Map, Value};
use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};
use uuid::Uuid;

pub const MICRO_CHECKINS_PER_LAMP: i64 = 5;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DesktopSettings {
    pub sync_url: String,
    pub sync_token: String,
    pub sync_auto: bool,
    pub last_sync_at: String,
    pub close_to_tray: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ProgressEntry {
    pub id: String,
    pub time: String,
    pub text: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub added_at: Option<String>,
    #[serde(rename = "createdAt", skip_serializing_if = "Option::is_none")]
    pub created_at: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DailyRecord {
    pub date_key: String,
    pub work_plans: Vec<Value>,
    pub life_plans: Vec<Value>,
    pub pomo_count: i64,
    pub focus_minutes: i64,
    pub progress: String,
    pub progress_entries: Vec<ProgressEntry>,
    pub summary: String,
    pub tomorrow: String,
    pub updated_at: String,
    pub focus_updated_at: String,
    pub progress_updated_at: String,
    pub plans_updated_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MicroCheckin {
    pub client_id: String,
    pub date_key: String,
    pub time_str: String,
    pub note: String,
    pub created_at: String,
    pub deleted: i64,
    pub updated_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BacklogItem {
    pub client_id: String,
    pub text: String,
    pub done: i64,
    pub created_at: String,
    pub completed_at: String,
    pub deleted: i64,
    pub updated_at: String,
}

pub fn utc_now_iso() -> String {
    Utc::now().format("%Y-%m-%dT%H:%M:%S%.6fZ").to_string()
}

pub fn local_today_key() -> String {
    Local::now().format("%Y-%m-%d").to_string()
}

pub fn local_time_str() -> String {
    Local::now().format("%H:%M").to_string()
}

pub fn local_created_at() -> String {
    Local::now().format("%Y-%m-%d %H:%M:%S").to_string()
}

pub fn make_hex_id(len: usize) -> String {
    let raw = Uuid::new_v4().simple().to_string();
    raw.chars().take(len).collect()
}

pub fn is_valid_date_key(s: &str) -> bool {
    NaiveDate::parse_from_str(s, "%Y-%m-%d").is_ok()
}

pub fn is_valid_month_key(s: &str) -> bool {
    if s.len() != 7 || &s[4..5] != "-" {
        return false;
    }
    NaiveDate::parse_from_str(&format!("{}-01", s), "%Y-%m-%d").is_ok()
}

pub fn get_app_data_dir() -> PathBuf {
    let base = if cfg!(target_os = "windows") {
        std::env::var_os("APPDATA")
            .or_else(|| std::env::var_os("USERPROFILE"))
            .map(PathBuf::from)
            .unwrap_or_else(|| PathBuf::from("."))
    } else if cfg!(target_os = "macos") {
        std::env::var_os("HOME")
            .map(|h| PathBuf::from(h).join("Library").join("Application Support"))
            .unwrap_or_else(|| PathBuf::from("."))
    } else {
        std::env::var_os("XDG_DATA_HOME")
            .map(PathBuf::from)
            .or_else(|| {
                std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".local").join("share"))
            })
            .unwrap_or_else(|| PathBuf::from("."))
    };
    let dir = base.join("PetFlow");
    let _ = fs::create_dir_all(&dir);
    dir
}

pub fn get_default_db_path() -> PathBuf {
    get_app_data_dir().join("petflow.db")
}

fn format_duration(mins: i64) -> String {
    let m = mins.max(0);
    if m == 0 {
        return "0m".to_string();
    }
    if m < 60 {
        return format!("{}m", m);
    }
    let h = m / 60;
    let rem = m % 60;
    if rem == 0 {
        format!("{}h", h)
    } else {
        format!("{}h {}m", h, rem)
    }
}

fn cosmic_level_name(mins: i64) -> (i64, &'static str) {
    let m = mins.max(0);
    let tiers = [
        (0, 0, "未启程"),
        (1, 1, "陨石"),
        (50, 2, "月亮"),
        (100, 3, "地球"),
        (180, 4, "太阳"),
        (270, 5, "银河系"),
        (360, 6, "宇宙"),
        (480, 7, "黑洞"),
        (600, 8, "多元宇宙"),
    ];
    let mut cur = (0, "未启程");
    for (req, lv, name) in tiers {
        if m >= req {
            cur = (lv, name);
        }
    }
    cur
}

fn parse_json_array(raw: &str) -> Vec<Value> {
    if raw.trim().is_empty() {
        return Vec::new();
    }
    serde_json::from_str::<Vec<Value>>(raw).unwrap_or_default()
}

fn normalize_progress_entries(raw: &Value) -> Vec<ProgressEntry> {
    let items = match raw {
        Value::Array(arr) => arr.clone(),
        Value::String(s) => parse_json_array(s),
        _ => Vec::new(),
    };
    let mut out = Vec::new();
    for item in items {
        let (text, time, mut id, created) = match item {
            Value::Object(map) => {
                let text = map
                    .get("text")
                    .or_else(|| map.get("content"))
                    .and_then(|v| v.as_str())
                    .unwrap_or("")
                    .to_string();
                let time = map
                    .get("time")
                    .and_then(|v| v.as_str())
                    .unwrap_or("")
                    .trim()
                    .to_string();
                let id = map
                    .get("id")
                    .and_then(|v| v.as_str())
                    .unwrap_or("")
                    .trim()
                    .to_string();
                let created = map
                    .get("createdAt")
                    .or_else(|| map.get("added_at"))
                    .and_then(|v| v.as_str())
                    .map(|s| s.trim().to_string())
                    .filter(|s| !s.is_empty());
                (text, time, id, created)
            }
            Value::String(s) => (s, String::new(), String::new(), None),
            _ => continue,
        };
        if id.is_empty() && !text.trim().is_empty() {
            id = make_hex_id(16);
        }
        out.push(ProgressEntry {
            id,
            time,
            text,
            added_at: created.clone(),
            created_at: created,
        });
    }
    out
}

fn normalize_plans(raw: &Value, kind: &str) -> Vec<Value> {
    let items = match raw {
        Value::Array(arr) => arr.clone(),
        Value::String(s) => parse_json_array(s),
        _ => Vec::new(),
    };
    let mut out = Vec::new();
    for raw_item in items {
        let mut map = match raw_item {
            Value::Object(m) => m,
            Value::String(s) => {
                let mut m = Map::new();
                m.insert("text".to_string(), Value::String(s));
                m
            }
            _ => continue,
        };
        let text = map
            .get("text")
            .and_then(|v| v.as_str())
            .unwrap_or("")
            .to_string();
        let id = map
            .get("id")
            .and_then(|v| v.as_str())
            .map(|s| s.trim().to_string())
            .filter(|s| !s.is_empty())
            .unwrap_or_else(|| make_hex_id(32));
        let done = map.get("done").and_then(|v| v.as_bool()).unwrap_or(false);

        let raw_logs = map
            .get("logs")
            .and_then(|v| v.as_array())
            .cloned()
            .unwrap_or_default();
        let mut logs = Vec::new();
        for raw_log in raw_logs {
            let (l_id, l_time, l_created, l_content) = match raw_log {
                Value::Object(lm) => {
                    let lid = lm
                        .get("id")
                        .and_then(|v| v.as_str())
                        .map(|s| s.trim().to_string())
                        .filter(|s| !s.is_empty())
                        .unwrap_or_else(|| make_hex_id(32));
                    let ltime = lm
                        .get("time")
                        .and_then(|v| v.as_str())
                        .unwrap_or("")
                        .trim()
                        .to_string();
                    let lcreated = lm
                        .get("createdAt")
                        .or_else(|| lm.get("added_at"))
                        .and_then(|v| v.as_str())
                        .unwrap_or("")
                        .trim()
                        .to_string();
                    let lcontent = lm
                        .get("content")
                        .or_else(|| lm.get("text"))
                        .and_then(|v| v.as_str())
                        .unwrap_or("")
                        .to_string();
                    (lid, ltime, lcreated, lcontent)
                }
                Value::String(s) => (make_hex_id(32), String::new(), String::new(), s),
                _ => continue,
            };
            if !l_content.trim().is_empty() {
                logs.push(json!({
                    "id": l_id,
                    "time": l_time,
                    "createdAt": l_created,
                    "content": l_content
                }));
            }
        }

        map.insert("id".to_string(), Value::String(id));
        map.insert("text".to_string(), Value::String(text));
        map.insert("done".to_string(), Value::Bool(done));
        map.insert("logs".to_string(), Value::Array(logs));
        if kind == "work" && !map.contains_key("prio") {
            map.insert("prio".to_string(), Value::String("中".to_string()));
        }
        if kind == "life" && !map.contains_key("tag") {
            map.insert("tag".to_string(), Value::String("生活".to_string()));
        }
        out.push(Value::Object(map));
    }
    out
}

fn progress_entries_to_text(entries: &[ProgressEntry]) -> String {
    entries
        .iter()
        .map(|e| e.text.as_str())
        .collect::<Vec<_>>()
        .join("\n")
}

fn record_is_nonempty(rec: &DailyRecord) -> bool {
    !rec.work_plans.is_empty()
        || !rec.life_plans.is_empty()
        || rec.focus_minutes > 0
        || rec.pomo_count > 0
        || !rec.progress.trim().is_empty()
        || rec.progress_entries.iter().any(|e| !e.text.trim().is_empty())
        || !rec.summary.trim().is_empty()
        || !rec.tomorrow.trim().is_empty()
}

pub struct LightFlowDb {
    conn: Connection,
}

impl LightFlowDb {
    pub fn open_default() -> Result<Self, String> {
        Self::open(&get_default_db_path())
    }

    pub fn open(path: &Path) -> Result<Self, String> {
        if let Some(parent) = path.parent() {
            let _ = fs::create_dir_all(parent);
        }
        let conn = Connection::open(path).map_err(|e| format!("打开数据库失败：{}", e))?;
        Self::from_connection(conn)
    }

    #[cfg(test)]
    pub fn open_in_memory() -> Result<Self, String> {
        let conn = Connection::open_in_memory().map_err(|e| e.to_string())?;
        Self::from_connection(conn)
    }

    fn from_connection(conn: Connection) -> Result<Self, String> {
        let db = Self { conn };
        db.init_tables()?;
        db.ensure_default_habit()?;
        db.migrate_sync_metadata()?;
        Ok(db)
    }

    fn init_tables(&self) -> Result<(), String> {
        self.conn
            .execute_batch(
                "
                CREATE TABLE IF NOT EXISTS active_habit (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    habit_name TEXT NOT NULL,
                    pet_name TEXT NOT NULL DEFAULT '橘宝',
                    species TEXT NOT NULL DEFAULT 'cat',
                    color TEXT NOT NULL DEFAULT '#f59e0b',
                    target_days INTEGER NOT NULL DEFAULT 30,
                    check_in_count INTEGER NOT NULL DEFAULT 0,
                    checked_dates TEXT NOT NULL DEFAULT '[]',
                    updated_at TEXT NOT NULL DEFAULT '',
                    companion_type TEXT NOT NULL DEFAULT 'cat'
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

                CREATE INDEX IF NOT EXISTS idx_micro_checkins_date_deleted
                ON micro_checkins (date_key, deleted);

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

                CREATE INDEX IF NOT EXISTS idx_backlog_deleted_done
                ON backlog_items (deleted, done);

                CREATE TABLE IF NOT EXISTS lamp_suns (
                    cycle_index INTEGER PRIMARY KEY,
                    unlocked_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL DEFAULT ''
                );
                ",
            )
            .map_err(|e| format!("初始化数据表失败：{}", e))?;

        // Additive column migrations for older local petflow.db files
        self.ensure_column("active_habit", "updated_at", "TEXT NOT NULL DEFAULT ''")?;
        self.ensure_column("active_habit", "companion_type", "TEXT NOT NULL DEFAULT 'cat'")?;
        self.ensure_column("daily_records", "focus_minutes", "INTEGER NOT NULL DEFAULT 0")?;
        self.ensure_column("daily_records", "progress_entries", "TEXT NOT NULL DEFAULT '[]'")?;
        self.ensure_column("daily_records", "focus_updated_at", "TEXT NOT NULL DEFAULT ''")?;
        self.ensure_column("daily_records", "progress_updated_at", "TEXT NOT NULL DEFAULT ''")?;
        self.ensure_column("daily_records", "plans_updated_at", "TEXT NOT NULL DEFAULT ''")?;
        self.ensure_column("backlog_items", "client_id", "TEXT NOT NULL DEFAULT ''")?;
        self.ensure_column("backlog_items", "deleted", "INTEGER NOT NULL DEFAULT 0")?;
        self.ensure_column("backlog_items", "updated_at", "TEXT NOT NULL DEFAULT ''")?;
        Ok(())
    }

    fn ensure_column(&self, table: &str, col: &str, def: &str) -> Result<(), String> {
        let mut stmt = self
            .conn
            .prepare(&format!("PRAGMA table_info({})", table))
            .map_err(|e| e.to_string())?;
        let cols: HashSet<String> = stmt
            .query_map([], |row| row.get::<_, String>(1))
            .map_err(|e| e.to_string())?
            .filter_map(|r| r.ok())
            .collect();
        if !cols.contains(col) {
            self.conn
                .execute(&format!("ALTER TABLE {} ADD COLUMN {} {}", table, col, def), [])
                .map_err(|e| e.to_string())?;
        }
        Ok(())
    }

    fn ensure_default_habit(&self) -> Result<(), String> {
        let exists: Option<i64> = self
            .conn
            .query_row("SELECT id FROM active_habit WHERE id = 1", [], |r| r.get(0))
            .optional()
            .map_err(|e| e.to_string())?;
        if exists.is_none() {
            self.conn
                .execute(
                    "INSERT INTO active_habit (id, habit_name, pet_name, species, color, target_days, check_in_count, checked_dates, updated_at)
                     VALUES (1, '早起阅读 30 分钟', '橘宝', 'cat', '#f59e0b', 30, 0, '[]', '1970-01-01T00:00:00.000000Z')",
                    [],
                )
                .map_err(|e| e.to_string())?;
        }
        Ok(())
    }

    fn migrate_sync_metadata(&self) -> Result<(), String> {
        let checked_raw: String = self
            .conn
            .query_row(
                "SELECT checked_dates FROM active_habit WHERE id = 1",
                [],
                |r| r.get(0),
            )
            .unwrap_or_else(|_| "[]".to_string());
        let dates: Vec<String> = serde_json::from_str(&checked_raw).unwrap_or_default();
        for d in dates {
            if is_valid_date_key(&d) {
                let _ = self.conn.execute(
                    "INSERT OR IGNORE INTO habit_checkins (date_key, checked, updated_at) VALUES (?, 1, '2020-01-01T00:00:00.000000Z')",
                    params![d],
                );
            }
        }
        self.refresh_checkin_cache()?;

        let now = utc_now_iso();
        let mut stmt = self
            .conn
            .prepare("SELECT id, client_id, updated_at FROM backlog_items")
            .map_err(|e| e.to_string())?;
        let rows: Vec<(i64, String, String)> = stmt
            .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
            .map_err(|e| e.to_string())?
            .filter_map(|r| r.ok())
            .collect();
        for (id, cid, upd) in rows {
            if cid.is_empty() || upd.is_empty() {
                let next_cid = if cid.is_empty() { make_hex_id(32) } else { cid };
                let next_upd = if upd.is_empty() { now.clone() } else { upd };
                let _ = self.conn.execute(
                    "UPDATE backlog_items SET client_id = ?, updated_at = ? WHERE id = ?",
                    params![next_cid, next_upd, id],
                );
            }
        }
        Ok(())
    }

    fn refresh_checkin_cache(&self) -> Result<(), String> {
        let dates = self.get_checked_dates()?;
        let json_dates = serde_json::to_string(&dates).unwrap_or_else(|_| "[]".to_string());
        self.conn
            .execute(
                "UPDATE active_habit SET checked_dates = ?, check_in_count = ? WHERE id = 1",
                params![json_dates, dates.len() as i64],
            )
            .map_err(|e| e.to_string())?;
        Ok(())
    }

    fn get_checked_dates(&self) -> Result<Vec<String>, String> {
        let mut stmt = self
            .conn
            .prepare("SELECT date_key FROM habit_checkins WHERE checked = 1 ORDER BY date_key ASC")
            .map_err(|e| e.to_string())?;
        let dates = stmt
            .query_map([], |r| r.get::<_, String>(0))
            .map_err(|e| e.to_string())?
            .filter_map(|r| r.ok())
            .collect();
        Ok(dates)
    }

    pub fn get_habit_info(&self) -> Result<(String, String), String> {
        self.conn
            .query_row(
                "SELECT habit_name, updated_at FROM active_habit WHERE id = 1",
                [],
                |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?)),
            )
            .map_err(|e| e.to_string())
    }

    pub fn rename_habit(&self, new_name: &str) -> Result<(), String> {
        let cleaned = new_name.trim();
        if cleaned.is_empty() {
            return Err("请填写习惯名称。".to_string());
        }
        let clipped: String = cleaned.chars().take(60).collect();
        self.conn
            .execute(
                "UPDATE active_habit SET habit_name = ?, updated_at = ? WHERE id = 1",
                params![clipped, utc_now_iso()],
            )
            .map_err(|e| e.to_string())?;
        Ok(())
    }

    // ---------- Settings ----------
    fn get_setting(&self, key: &str) -> String {
        self.conn
            .query_row(
                "SELECT value FROM app_settings WHERE key = ?",
                params![key],
                |r| r.get::<_, String>(0),
            )
            .unwrap_or_default()
    }

    fn set_setting(&self, key: &str, value: &str) -> Result<(), String> {
        self.conn
            .execute(
                "INSERT INTO app_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                params![key, value],
            )
            .map_err(|e| e.to_string())?;
        Ok(())
    }

    pub fn get_desktop_settings(&self) -> DesktopSettings {
        DesktopSettings {
            sync_url: self.get_setting("sync_url"),
            sync_token: self.get_setting("sync_token"),
            sync_auto: self.get_setting("sync_auto") == "1",
            last_sync_at: self.get_setting("last_sync_at"),
            close_to_tray: self.get_setting("close_to_tray") != "0",
        }
    }

    pub fn save_desktop_settings(&self, s: &DesktopSettings) -> Result<(), String> {
        self.set_setting("sync_url", s.sync_url.trim())?;
        self.set_setting("sync_token", s.sync_token.trim())?;
        self.set_setting("sync_auto", if s.sync_auto { "1" } else { "0" })?;
        self.set_setting("close_to_tray", if s.close_to_tray { "1" } else { "0" })?;
        Ok(())
    }

    pub fn set_last_sync_at(&self, ts: &str) -> Result<(), String> {
        self.set_setting("last_sync_at", ts)
    }

    // ---------- Check-in & Micro ----------
    pub fn toggle_checkin(&self, date_key: &str) -> Result<bool, String> {
        let cur: Option<i64> = self
            .conn
            .query_row(
                "SELECT checked FROM habit_checkins WHERE date_key = ?",
                params![date_key],
                |r| r.get(0),
            )
            .optional()
            .map_err(|e| e.to_string())?;
        let next = if cur.unwrap_or(0) != 0 { 0 } else { 1 };
        self.conn
            .execute(
                "INSERT INTO habit_checkins (date_key, checked, updated_at) VALUES (?, ?, ?)
                 ON CONFLICT(date_key) DO UPDATE SET checked = excluded.checked, updated_at = excluded.updated_at",
                params![date_key, next, utc_now_iso()],
            )
            .map_err(|e| e.to_string())?;
        self.refresh_checkin_cache()?;
        Ok(next == 1)
    }

    pub fn add_micro(
        &self,
        date_key: &str,
        time_str: &str,
        note: &str,
        client_id: Option<&str>,
    ) -> Result<MicroCheckin, String> {
        let cid = client_id
            .map(|s| s.trim().to_string())
            .filter(|s| !s.is_empty())
            .unwrap_or_else(|| make_hex_id(32));
        let t_str = if time_str.trim().is_empty() {
            local_time_str()
        } else {
            time_str.trim().to_string()
        };
        let cleaned_note: String = note.trim().chars().take(200).collect();
        let created_at = local_created_at();
        let updated_at = utc_now_iso();
        self.conn
            .execute(
                "INSERT INTO micro_checkins (client_id, date_key, time_str, note, created_at, deleted, updated_at)
                 VALUES (?, ?, ?, ?, ?, 0, ?)",
                params![cid, date_key, t_str, cleaned_note, created_at, updated_at],
            )
            .map_err(|e| e.to_string())?;
        Ok(MicroCheckin {
            client_id: cid,
            date_key: date_key.to_string(),
            time_str: t_str,
            note: cleaned_note,
            created_at,
            deleted: 0,
            updated_at,
        })
    }

    pub fn delete_micro(&self, client_id: &str) -> Result<(), String> {
        self.conn
            .execute(
                "UPDATE micro_checkins SET deleted = 1, updated_at = ? WHERE client_id = ?",
                params![utc_now_iso(), client_id],
            )
            .map_err(|e| e.to_string())?;
        Ok(())
    }

    pub fn edit_micro(
        &self,
        client_id: &str,
        note: Option<&str>,
        time_str: Option<&str>,
    ) -> Result<(), String> {
        let cur: Option<(String, String)> = self
            .conn
            .query_row(
                "SELECT note, time_str FROM micro_checkins WHERE client_id = ? AND deleted = 0",
                params![client_id],
                |r| Ok((r.get(0)?, r.get(1)?)),
            )
            .optional()
            .map_err(|e| e.to_string())?;
        let (cur_note, cur_time) = cur.ok_or_else(|| "未找到对应充能记录".to_string())?;
        let next_note: String = note
            .map(|s| s.trim().chars().take(200).collect())
            .unwrap_or(cur_note);
        let next_time: String = time_str
            .map(|s| s.trim().chars().take(16).collect::<String>())
            .filter(|s| !s.is_empty())
            .unwrap_or(cur_time);
        self.conn
            .execute(
                "UPDATE micro_checkins SET note = ?, time_str = ?, updated_at = ? WHERE client_id = ?",
                params![next_note, next_time, utc_now_iso(), client_id],
            )
            .map_err(|e| e.to_string())?;
        Ok(())
    }

    fn get_day_micros(&self, date_key: &str) -> Result<Vec<MicroCheckin>, String> {
        let mut stmt = self
            .conn
            .prepare(
                "SELECT client_id, date_key, time_str, note, created_at, deleted, updated_at
                 FROM micro_checkins WHERE date_key = ? AND deleted = 0 ORDER BY created_at ASC, id ASC",
            )
            .map_err(|e| e.to_string())?;
        let items = stmt
            .query_map(params![date_key], |r| {
                Ok(MicroCheckin {
                    client_id: r.get(0)?,
                    date_key: r.get(1)?,
                    time_str: r.get(2)?,
                    note: r.get(3)?,
                    created_at: r.get(4)?,
                    deleted: r.get(5)?,
                    updated_at: r.get(6)?,
                })
            })
            .map_err(|e| e.to_string())?
            .filter_map(|r| r.ok())
            .collect();
        Ok(items)
    }

    fn get_total_micro_count(&self) -> Result<i64, String> {
        self.conn
            .query_row(
                "SELECT COUNT(*) FROM micro_checkins WHERE deleted = 0",
                [],
                |r| r.get(0),
            )
            .map_err(|e| e.to_string())
    }

    // ---------- Daily Records ----------
    pub fn get_record(&self, date_key: &str) -> Result<DailyRecord, String> {
        let row = self
            .conn
            .query_row(
                "SELECT date_key, work_plans, life_plans, pomo_count, focus_minutes, progress, progress_entries,
                        summary, tomorrow, updated_at, focus_updated_at, progress_updated_at, plans_updated_at
                 FROM daily_records WHERE date_key = ?",
                params![date_key],
                |r| {
                    Ok((
                        r.get::<_, String>(0)?,
                        r.get::<_, String>(1)?,
                        r.get::<_, String>(2)?,
                        r.get::<_, i64>(3)?,
                        r.get::<_, i64>(4)?,
                        r.get::<_, String>(5)?,
                        r.get::<_, String>(6)?,
                        r.get::<_, String>(7)?,
                        r.get::<_, String>(8)?,
                        r.get::<_, String>(9)?,
                        r.get::<_, String>(10)?,
                        r.get::<_, String>(11)?,
                        r.get::<_, String>(12)?,
                    ))
                },
            )
            .optional()
            .map_err(|e| e.to_string())?;

        match row {
            None => Ok(DailyRecord {
                date_key: date_key.to_string(),
                work_plans: Vec::new(),
                life_plans: Vec::new(),
                pomo_count: 0,
                focus_minutes: 0,
                progress: String::new(),
                progress_entries: Vec::new(),
                summary: String::new(),
                tomorrow: String::new(),
                updated_at: String::new(),
                focus_updated_at: String::new(),
                progress_updated_at: String::new(),
                plans_updated_at: String::new(),
            }),
            Some((
                dk,
                wp_s,
                lp_s,
                pomo,
                fmins,
                prog,
                pe_s,
                summary,
                tomorrow,
                upd,
                f_upd,
                pr_upd,
                pl_upd,
            )) => {
                let focus_minutes = if fmins == 0 && pomo > 0 {
                    pomo * 50
                } else {
                    fmins.max(0)
                };
                let entries = normalize_progress_entries(&Value::String(pe_s));
                let progress = if prog.is_empty() {
                    progress_entries_to_text(&entries)
                } else {
                    prog
                };
                Ok(DailyRecord {
                    date_key: dk,
                    work_plans: normalize_plans(&Value::String(wp_s), "work"),
                    life_plans: normalize_plans(&Value::String(lp_s), "life"),
                    pomo_count: pomo.max(0),
                    focus_minutes,
                    progress,
                    progress_entries: entries,
                    summary,
                    tomorrow,
                    updated_at: upd,
                    focus_updated_at: f_upd,
                    progress_updated_at: pr_upd,
                    plans_updated_at: pl_upd,
                })
            }
        }
    }

    pub fn save_record(&self, rec: &DailyRecord) -> Result<(), String> {
        let wp_json = serde_json::to_string(&rec.work_plans).unwrap_or_else(|_| "[]".to_string());
        let lp_json = serde_json::to_string(&rec.life_plans).unwrap_or_else(|_| "[]".to_string());
        let pe_json =
            serde_json::to_string(&rec.progress_entries).unwrap_or_else(|_| "[]".to_string());
        self.conn
            .execute(
                "INSERT INTO daily_records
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
                    plans_updated_at = excluded.plans_updated_at",
                params![
                    rec.date_key,
                    wp_json,
                    lp_json,
                    rec.pomo_count,
                    rec.focus_minutes,
                    rec.progress,
                    pe_json,
                    rec.summary,
                    rec.tomorrow,
                    rec.updated_at,
                    rec.focus_updated_at,
                    rec.progress_updated_at,
                    rec.plans_updated_at,
                ],
            )
            .map_err(|e| e.to_string())?;
        Ok(())
    }

    pub fn add_progress(&self, date_key: &str, time: &str, text: &str) -> Result<(), String> {
        let cleaned: String = text.trim().chars().take(1000).collect();
        if cleaned.is_empty() {
            return Err("进展内容不能为空".to_string());
        }
        let t_str = if time.trim().is_empty() {
            local_time_str()
        } else {
            time.trim().to_string()
        };
        let now_iso = utc_now_iso();
        let mut rec = self.get_record(date_key)?;
        rec.progress_entries.retain(|e| !e.text.trim().is_empty());
        rec.progress_entries.push(ProgressEntry {
            id: make_hex_id(16),
            time: t_str,
            text: cleaned,
            added_at: Some(now_iso.clone()),
            created_at: Some(now_iso.clone()),
        });
        rec.progress = progress_entries_to_text(&rec.progress_entries);
        rec.progress_updated_at = now_iso.clone();
        rec.updated_at = now_iso;
        self.save_record(&rec)
    }

    pub fn delete_progress(&self, date_key: &str, entry_id: &str) -> Result<(), String> {
        let now_iso = utc_now_iso();
        let mut rec = self.get_record(date_key)?;
        rec.progress_entries.retain(|e| e.id != entry_id);
        rec.progress = progress_entries_to_text(&rec.progress_entries);
        rec.progress_updated_at = now_iso.clone();
        rec.updated_at = now_iso;
        self.save_record(&rec)
    }

    pub fn edit_progress(
        &self,
        date_key: &str,
        entry_id: &str,
        text: Option<&str>,
        time: Option<&str>,
    ) -> Result<(), String> {
        let now_iso = utc_now_iso();
        let mut rec = self.get_record(date_key)?;
        let entry = rec
            .progress_entries
            .iter_mut()
            .find(|e| e.id == entry_id)
            .ok_or_else(|| "未找到对应进展记录".to_string())?;
        if let Some(raw_text) = text {
            let cleaned: String = raw_text.trim().chars().take(1000).collect();
            if cleaned.is_empty() {
                return Err("进展内容不能为空".to_string());
            }
            entry.text = cleaned;
        }
        if let Some(raw_time) = time {
            let cleaned_time: String = raw_time.trim().chars().take(16).collect();
            if !cleaned_time.is_empty() {
                entry.time = cleaned_time;
            }
        }
        rec.progress = progress_entries_to_text(&rec.progress_entries);
        rec.progress_updated_at = now_iso.clone();
        rec.updated_at = now_iso;
        self.save_record(&rec)
    }

    pub fn plans_action(&self, body: &Value) -> Result<String, String> {
        let target_date = body
            .get("date_key")
            .and_then(|v| v.as_str())
            .filter(|s| is_valid_date_key(s))
            .map(|s| s.to_string())
            .unwrap_or_else(local_today_key);
        let kind = if body.get("kind").and_then(|v| v.as_str()) == Some("life") {
            "life"
        } else {
            "work"
        };
        let action = body
            .get("action")
            .and_then(|v| v.as_str())
            .ok_or_else(|| "缺少 action 参数".to_string())?;
        let now_iso = utc_now_iso();
        let mut rec = self.get_record(&target_date)?;
        let mut progress_touched = false;

        let list = if kind == "life" {
            &mut rec.life_plans
        } else {
            &mut rec.work_plans
        };

        match action {
            "add_plan" => {
                let text: String = body
                    .get("text")
                    .and_then(|v| v.as_str())
                    .unwrap_or("")
                    .trim()
                    .chars()
                    .take(300)
                    .collect();
                if text.is_empty() {
                    return Err("计划内容不能为空".to_string());
                }
                let mut item = json!({
                    "id": make_hex_id(32),
                    "text": text,
                    "done": false,
                    "logs": []
                });
                if kind == "work" {
                    item["prio"] = Value::String("中".to_string());
                } else {
                    item["tag"] = Value::String("生活".to_string());
                }
                list.push(item);
            }
            "toggle_plan" => {
                let pid = body.get("plan_id").and_then(|v| v.as_str()).unwrap_or("");
                let item = list
                    .iter_mut()
                    .find(|p| p.get("id").and_then(|v| v.as_str()) == Some(pid))
                    .ok_or_else(|| "未找到对应计划".to_string())?;
                let next_done = body
                    .get("done")
                    .and_then(|v| v.as_bool())
                    .unwrap_or_else(|| !item.get("done").and_then(|v| v.as_bool()).unwrap_or(false));
                item["done"] = Value::Bool(next_done);
            }
            "rename_plan" => {
                let pid = body.get("plan_id").and_then(|v| v.as_str()).unwrap_or("");
                let text: String = body
                    .get("text")
                    .and_then(|v| v.as_str())
                    .unwrap_or("")
                    .trim()
                    .chars()
                    .take(300)
                    .collect();
                if text.is_empty() {
                    return Err("计划内容不能为空".to_string());
                }
                let item = list
                    .iter_mut()
                    .find(|p| p.get("id").and_then(|v| v.as_str()) == Some(pid))
                    .ok_or_else(|| "未找到对应计划".to_string())?;
                item["text"] = Value::String(text);
            }
            "delete_plan" => {
                let pid = body.get("plan_id").and_then(|v| v.as_str()).unwrap_or("");
                let pos = list
                    .iter()
                    .position(|p| p.get("id").and_then(|v| v.as_str()) == Some(pid))
                    .ok_or_else(|| "未找到对应计划".to_string())?;
                let removed = list.remove(pos);
                let carried_logs = removed
                    .get("logs")
                    .and_then(|v| v.as_array())
                    .cloned()
                    .unwrap_or_default();
                if !carried_logs.is_empty() {
                    rec.progress_entries.retain(|e| !e.text.trim().is_empty());
                    for l in carried_logs {
                        let content = l
                            .get("content")
                            .or_else(|| l.get("text"))
                            .and_then(|v| v.as_str())
                            .unwrap_or("")
                            .to_string();
                        if content.trim().is_empty() {
                            continue;
                        }
                        let lid = l
                            .get("id")
                            .and_then(|v| v.as_str())
                            .filter(|s| !s.is_empty())
                            .map(|s| s.to_string())
                            .unwrap_or_else(|| make_hex_id(16));
                        let ltime = l
                            .get("time")
                            .and_then(|v| v.as_str())
                            .unwrap_or("")
                            .to_string();
                        let lcreated = l
                            .get("createdAt")
                            .and_then(|v| v.as_str())
                            .filter(|s| !s.is_empty())
                            .map(|s| s.to_string())
                            .unwrap_or_else(|| now_iso.clone());
                        rec.progress_entries.push(ProgressEntry {
                            id: lid,
                            time: ltime,
                            text: content,
                            added_at: Some(lcreated.clone()),
                            created_at: Some(lcreated),
                        });
                    }
                    rec.progress = progress_entries_to_text(&rec.progress_entries);
                    progress_touched = true;
                }
            }
            "add_log" => {
                let pid = body.get("plan_id").and_then(|v| v.as_str()).unwrap_or("");
                let text: String = body
                    .get("text")
                    .and_then(|v| v.as_str())
                    .unwrap_or("")
                    .trim()
                    .chars()
                    .take(1000)
                    .collect();
                if text.is_empty() {
                    return Err("进展内容不能为空".to_string());
                }
                let t_str = body
                    .get("time")
                    .and_then(|v| v.as_str())
                    .map(|s| s.trim().to_string())
                    .filter(|s| !s.is_empty())
                    .unwrap_or_else(local_time_str);
                let item = list
                    .iter_mut()
                    .find(|p| p.get("id").and_then(|v| v.as_str()) == Some(pid))
                    .ok_or_else(|| "未找到对应计划".to_string())?;
                if !item.get("logs").map(|v| v.is_array()).unwrap_or(false) {
                    item["logs"] = Value::Array(Vec::new());
                }
                if let Some(arr) = item.get_mut("logs").and_then(|v| v.as_array_mut()) {
                    arr.push(json!({
                        "id": make_hex_id(32),
                        "time": t_str,
                        "content": text,
                        "createdAt": now_iso
                    }));
                }
            }
            "edit_log" => {
                let pid = body.get("plan_id").and_then(|v| v.as_str()).unwrap_or("");
                let lid = body.get("log_id").and_then(|v| v.as_str()).unwrap_or("");
                let item = list
                    .iter_mut()
                    .find(|p| p.get("id").and_then(|v| v.as_str()) == Some(pid))
                    .ok_or_else(|| "未找到对应计划".to_string())?;
                let log = item
                    .get_mut("logs")
                    .and_then(|v| v.as_array_mut())
                    .and_then(|arr| {
                        arr.iter_mut()
                            .find(|l| l.get("id").and_then(|v| v.as_str()) == Some(lid))
                    })
                    .ok_or_else(|| "未找到对应进展".to_string())?;
                if let Some(raw_text) = body.get("text").and_then(|v| v.as_str()) {
                    let cleaned: String = raw_text.trim().chars().take(1000).collect();
                    if cleaned.is_empty() {
                        return Err("进展内容不能为空".to_string());
                    }
                    log["content"] = Value::String(cleaned);
                }
                if let Some(raw_time) = body.get("time").and_then(|v| v.as_str()) {
                    let cleaned_time: String = raw_time.trim().chars().take(16).collect();
                    if !cleaned_time.is_empty() {
                        log["time"] = Value::String(cleaned_time);
                    }
                }
            }
            "delete_log" => {
                let pid = body.get("plan_id").and_then(|v| v.as_str()).unwrap_or("");
                let lid = body.get("log_id").and_then(|v| v.as_str()).unwrap_or("");
                let item = list
                    .iter_mut()
                    .find(|p| p.get("id").and_then(|v| v.as_str()) == Some(pid))
                    .ok_or_else(|| "未找到对应计划".to_string())?;
                if let Some(arr) = item.get_mut("logs").and_then(|v| v.as_array_mut()) {
                    arr.retain(|l| l.get("id").and_then(|v| v.as_str()) != Some(lid));
                }
            }
            _ => return Err("不支持的操作类型".to_string()),
        }

        rec.plans_updated_at = now_iso.clone();
        if progress_touched {
            rec.progress_updated_at = now_iso.clone();
        }
        rec.updated_at = now_iso;
        self.save_record(&rec)?;
        Ok(target_date)
    }

    pub fn save_reflection(
        &self,
        date_key: &str,
        summary: Option<&str>,
        tomorrow: Option<&str>,
    ) -> Result<(), String> {
        let now_iso = utc_now_iso();
        let mut rec = self.get_record(date_key)?;
        if let Some(s) = summary {
            rec.summary = s.chars().take(8000).collect();
        }
        if let Some(t) = tomorrow {
            rec.tomorrow = t.chars().take(2000).collect();
        }
        rec.plans_updated_at = now_iso.clone();
        rec.updated_at = now_iso;
        self.save_record(&rec)
    }

    pub fn adjust_focus(
        &self,
        date_key: &str,
        delta: Option<i64>,
        minutes: Option<i64>,
    ) -> Result<(), String> {
        let now_iso = utc_now_iso();
        let mut rec = self.get_record(date_key)?;
        let next = match minutes {
            Some(m) => m.max(0),
            None => (rec.focus_minutes + delta.unwrap_or(0)).max(0),
        };
        rec.focus_minutes = next;
        rec.pomo_count = next / 50;
        rec.focus_updated_at = now_iso.clone();
        rec.updated_at = now_iso;
        self.save_record(&rec)
    }

    // ---------- Backlog ----------
    pub fn add_backlog(&self, text: &str) -> Result<(), String> {
        let cleaned: String = text.trim().chars().take(300).collect();
        if cleaned.is_empty() {
            return Err("待办内容不能为空".to_string());
        }
        self.conn
            .execute(
                "INSERT INTO backlog_items (client_id, text, done, created_at, completed_at, deleted, updated_at)
                 VALUES (?, ?, 0, ?, '', 0, ?)",
                params![make_hex_id(32), cleaned, local_created_at(), utc_now_iso()],
            )
            .map_err(|e| e.to_string())?;
        Ok(())
    }

    pub fn update_backlog(
        &self,
        client_id: &str,
        text: Option<&str>,
        done: Option<bool>,
    ) -> Result<(), String> {
        let cur: Option<(String, i64, String)> = self
            .conn
            .query_row(
                "SELECT text, done, completed_at FROM backlog_items WHERE client_id = ? AND deleted = 0",
                params![client_id],
                |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
            )
            .optional()
            .map_err(|e| e.to_string())?;
        let (cur_text, cur_done, cur_completed) =
            cur.ok_or_else(|| "未找到对应待办".to_string())?;
        let next_text = if let Some(raw) = text {
            let cleaned: String = raw.trim().chars().take(300).collect();
            if cleaned.is_empty() {
                return Err("待办内容不能为空".to_string());
            }
            cleaned
        } else {
            cur_text
        };
        let (next_done, next_completed) = match done {
            Some(true) => (
                1i64,
                if cur_done == 1 && !cur_completed.is_empty() {
                    cur_completed
                } else {
                    local_created_at()
                },
            ),
            Some(false) => (0i64, String::new()),
            None => (cur_done, cur_completed),
        };
        self.conn
            .execute(
                "UPDATE backlog_items SET text = ?, done = ?, completed_at = ?, updated_at = ? WHERE client_id = ?",
                params![next_text, next_done, next_completed, utc_now_iso(), client_id],
            )
            .map_err(|e| e.to_string())?;
        Ok(())
    }

    pub fn delete_backlog(&self, client_id: &str) -> Result<(), String> {
        self.conn
            .execute(
                "UPDATE backlog_items SET deleted = 1, updated_at = ? WHERE client_id = ?",
                params![utc_now_iso(), client_id],
            )
            .map_err(|e| e.to_string())?;
        Ok(())
    }

    fn get_backlog_items(&self, include_deleted: bool) -> Result<Vec<BacklogItem>, String> {
        let sql = if include_deleted {
            "SELECT client_id, text, done, created_at, completed_at, deleted, updated_at
             FROM backlog_items ORDER BY created_at ASC, id ASC"
        } else {
            "SELECT client_id, text, done, created_at, completed_at, deleted, updated_at
             FROM backlog_items WHERE deleted = 0 ORDER BY done ASC, created_at DESC, id DESC"
        };
        let mut stmt = self.conn.prepare(sql).map_err(|e| e.to_string())?;
        let items = stmt
            .query_map([], |r| {
                Ok(BacklogItem {
                    client_id: r.get(0)?,
                    text: r.get(1)?,
                    done: r.get(2)?,
                    created_at: r.get(3)?,
                    completed_at: r.get(4)?,
                    deleted: r.get(5)?,
                    updated_at: r.get(6)?,
                })
            })
            .map_err(|e| e.to_string())?
            .filter_map(|r| r.ok())
            .collect();
        Ok(items)
    }

    // ---------- Calendar & Snapshot ----------
    pub fn build_calendar_meta(&self, month_key: &str) -> Result<Value, String> {
        let like_prefix = format!("{}-%", month_key);
        let mut checked = BTreeSet::new();
        {
            let mut stmt = self
                .conn
                .prepare("SELECT date_key FROM habit_checkins WHERE checked = 1 AND date_key LIKE ?")
                .map_err(|e| e.to_string())?;
            for r in stmt
                .query_map(params![&like_prefix], |row| row.get::<_, String>(0))
                .map_err(|e| e.to_string())?
                .flatten()
            {
                checked.insert(r);
            }
        }
        let mut recorded = checked.clone();
        {
            let mut stmt = self
                .conn
                .prepare("SELECT DISTINCT date_key FROM micro_checkins WHERE deleted = 0 AND date_key LIKE ?")
                .map_err(|e| e.to_string())?;
            for r in stmt
                .query_map(params![&like_prefix], |row| row.get::<_, String>(0))
                .map_err(|e| e.to_string())?
                .flatten()
            {
                recorded.insert(r);
            }
        }
        let mut focus_map = BTreeMap::<String, i64>::new();
        let mut record_keys = Vec::new();
        {
            let mut stmt = self
                .conn
                .prepare("SELECT date_key FROM daily_records WHERE date_key LIKE ? ORDER BY date_key ASC")
                .map_err(|e| e.to_string())?;
            for r in stmt
                .query_map(params![&like_prefix], |row| row.get::<_, String>(0))
                .map_err(|e| e.to_string())?
                .flatten()
            {
                record_keys.push(r);
            }
        }
        for dk in record_keys {
            let rec = self.get_record(&dk)?;
            if rec.focus_minutes > 0 {
                focus_map.insert(dk.clone(), rec.focus_minutes);
            }
            if record_is_nonempty(&rec) {
                recorded.insert(dk);
            }
        }

        Ok(json!({
            "month": month_key,
            "checked_dates": checked.into_iter().collect::<Vec<_>>(),
            "recorded_dates": recorded.into_iter().collect::<Vec<_>>(),
            "focus_map": focus_map,
        }))
    }

    fn compute_focus_summary(&self, anchor_date: &str) -> Result<Value, String> {
        let mut stmt = self
            .conn
            .prepare("SELECT date_key, focus_minutes, pomo_count FROM daily_records WHERE focus_minutes > 0 OR pomo_count > 0")
            .map_err(|e| e.to_string())?;
        let mut map = HashMap::<String, i64>::new();
        for row in stmt
            .query_map([], |r| {
                Ok((
                    r.get::<_, String>(0)?,
                    r.get::<_, i64>(1)?,
                    r.get::<_, i64>(2)?,
                ))
            })
            .map_err(|e| e.to_string())?
            .flatten()
        {
            let mins = if row.1 > 0 { row.1 } else { row.2 * 50 };
            if mins > 0 {
                map.insert(row.0, mins);
            }
        }

        let anchor = NaiveDate::parse_from_str(anchor_date, "%Y-%m-%d")
            .unwrap_or_else(|_| Local::now().date_naive());
        let weekday_mon0 = anchor.weekday().num_days_from_monday() as i64;
        let week_start = (anchor - Duration::days(weekday_mon0))
            .format("%Y-%m-%d")
            .to_string();
        let week_end = (anchor + Duration::days(6 - weekday_mon0))
            .format("%Y-%m-%d")
            .to_string();
        let month_prefix = anchor_date.get(..7).unwrap_or(anchor_date);

        let mut week_minutes = 0i64;
        let mut month_minutes = 0i64;
        let mut total_minutes = 0i64;
        let mut active_days = 0i64;
        for (dk, mins) in &map {
            total_minutes += mins;
            active_days += 1;
            if dk.starts_with(month_prefix) {
                month_minutes += mins;
            }
            if dk >= &week_start && dk <= &week_end {
                week_minutes += mins;
            }
        }
        Ok(json!({
            "today_minutes": map.get(anchor_date).copied().unwrap_or(0),
            "week_minutes": week_minutes,
            "month_minutes": month_minutes,
            "total_minutes": total_minutes,
            "active_days": active_days,
        }))
    }

    pub fn build_state_snapshot(
        &self,
        target_date: &str,
        requested_month: Option<&str>,
    ) -> Result<Value, String> {
        let month_key = requested_month
            .filter(|m| is_valid_month_key(m))
            .unwrap_or_else(|| target_date.get(..7).unwrap_or(target_date));
        let (habit_name, _) = self.get_habit_info()?;
        let checked_dates = self.get_checked_dates()?;
        let base_checkins = checked_dates.len() as i64;
        let total_micro = self.get_total_micro_count()?;
        let bonus_lamps = total_micro / MICRO_CHECKINS_PER_LAMP;
        let micro_remainder = total_micro % MICRO_CHECKINS_PER_LAMP;
        let total_lamps = base_checkins + bonus_lamps;
        let current_lamps = total_lamps % 30;
        let current_moons = current_lamps / 10;
        let round_index = total_lamps / 30 + 1;
        let sun_count = total_lamps / 30;
        let day_micros = self.get_day_micros(target_date)?;
        let record = self.get_record(target_date)?;
        let backlog = self.get_backlog_items(false)?;
        let focus_summary = self.compute_focus_summary(target_date)?;
        let calendar_meta = self.build_calendar_meta(month_key)?;

        Ok(json!({
            "ok": true,
            "date_key": target_date,
            "server_time": utc_now_iso(),
            "habit_name": habit_name,
            "lamp_stats": {
                "is_checked_on_date": checked_dates.iter().any(|d| d == target_date),
                "base_checkins": base_checkins,
                "total_micro": total_micro,
                "bonus_lamps": bonus_lamps,
                "micro_remainder": micro_remainder,
                "date_micro_count": day_micros.len(),
                "date_micro_items": day_micros,
                "total_lamps": total_lamps,
                "current_lamps": current_lamps,
                "current_moons": current_moons,
                "round_index": round_index,
                "sun_count": sun_count,
            },
            "focus_summary": focus_summary,
            "calendar_meta": calendar_meta,
            "record": record,
            "backlog_items": backlog,
        }))
    }

    // ---------- Export TXT ----------
    pub fn export_all_records_txt(&self) -> Result<String, String> {
        let today = local_today_key();
        let snap = self.build_state_snapshot(&today, None)?;
        let st = &snap["lamp_stats"];
        let checked_dates = self.get_checked_dates()?;
        let mut all_dates: BTreeSet<String> = checked_dates.iter().cloned().collect();
        {
            let mut stmt = self
                .conn
                .prepare("SELECT DISTINCT date_key FROM micro_checkins WHERE deleted = 0")
                .map_err(|e| e.to_string())?;
            for d in stmt
                .query_map([], |r| r.get::<_, String>(0))
                .map_err(|e| e.to_string())?
                .flatten()
            {
                all_dates.insert(d);
            }
        }
        {
            let mut stmt = self
                .conn
                .prepare("SELECT date_key FROM daily_records")
                .map_err(|e| e.to_string())?;
            for d in stmt
                .query_map([], |r| r.get::<_, String>(0))
                .map_err(|e| e.to_string())?
                .flatten()
            {
                let rec = self.get_record(&d)?;
                if record_is_nonempty(&rec) {
                    all_dates.insert(d);
                }
            }
        }

        let mut lines = vec![
            "============================================================".to_string(),
            "LightFlow — 全部历史记录导出（供 AI 复盘使用）".to_string(),
            format!("导出时间：{}", local_created_at()),
            "============================================================".to_string(),
            String::new(),
            "【一、习惯养成与专注总览】".to_string(),
            format!("- 当前养成习惯：{}", snap["habit_name"].as_str().unwrap_or("")),
            format!("- 有效主打卡天数：{} 天", st["base_checkins"]),
            format!(
                "- 累计充能次数：{} 次（奖励 {} 盏灯，当前 {}/5）",
                st["total_micro"], st["bonus_lamps"], st["micro_remainder"]
            ),
            format!(
                "- 累计点亮灯数：{} 盏（第 {} 轮：{}/30，🌙 {} · ☀️ {}）",
                st["total_lamps"],
                st["round_index"],
                st["current_lamps"],
                st["current_moons"],
                st["sun_count"]
            ),
            format!(
                "- 历史累计专注时长：{}（{} 天有专注记录）",
                format_duration(snap["focus_summary"]["total_minutes"].as_i64().unwrap_or(0)),
                snap["focus_summary"]["active_days"]
            ),
            String::new(),
            "【二、长期待办】".to_string(),
        ];

        let active_bl: Vec<BacklogItem> = self
            .get_backlog_items(false)?
            .into_iter()
            .filter(|b| b.done == 0)
            .collect();
        if active_bl.is_empty() {
            lines.push("- 暂无长期待办".to_string());
        } else {
            for b in active_bl {
                lines.push(format!("- {}（添加于 {}）", b.text, b.created_at));
            }
        }
        lines.push(String::new());
        lines.push("【三、每日记录】".to_string());
        lines.push(String::new());

        for d in all_dates {
            let rec = self.get_record(&d)?;
            let checked = if checked_dates.contains(&d) {
                "已打卡"
            } else {
                "未打卡"
            };
            let (lv, lv_name) = cosmic_level_name(rec.focus_minutes);
            let micros = self.get_day_micros(&d)?;
            lines.push(format!("-------------------- {} --------------------", d));
            lines.push(format!(
                "习惯打卡：{} | 充能：{} 次 | 专注：{}（Lv.{} {}）",
                checked,
                micros.len(),
                format_duration(rec.focus_minutes),
                lv,
                lv_name
            ));
            for (title, plans) in [("工作计划", &rec.work_plans), ("生活计划", &rec.life_plans)] {
                if !plans.is_empty() {
                    lines.push(format!("[{}]", title));
                    for (idx, p) in plans.iter().enumerate() {
                        let mark = if p.get("done").and_then(|v| v.as_bool()).unwrap_or(false) {
                            "✓"
                        } else {
                            "☐"
                        };
                        let text = p.get("text").and_then(|v| v.as_str()).unwrap_or("");
                        lines.push(format!("  {}. [{}] {}", idx + 1, mark, text));
                        if let Some(logs) = p.get("logs").and_then(|v| v.as_array()) {
                            for l in logs {
                                let lt = l.get("time").and_then(|v| v.as_str()).unwrap_or("--:--");
                                let lc = l.get("content").and_then(|v| v.as_str()).unwrap_or("");
                                if !lc.trim().is_empty() {
                                    lines.push(format!("     - {} {}", lt, lc));
                                }
                            }
                        }
                    }
                }
            }
            if !rec.progress_entries.is_empty() {
                lines.push("[其他进展]".to_string());
                for e in &rec.progress_entries {
                    if !e.text.trim().is_empty() {
                        lines.push(format!("  - {} {}", e.time, e.text));
                    }
                }
            }
            if !rec.summary.trim().is_empty() {
                lines.push("[小结]".to_string());
                lines.push(rec.summary.trim().to_string());
            }
            if !rec.tomorrow.trim().is_empty() {
                lines.push("[明日提醒]".to_string());
                lines.push(rec.tomorrow.trim().to_string());
            }
            lines.push(String::new());
        }
        Ok(lines.join("\n"))
    }

    // ---------- Bidirectional Cloud Sync (100% compatible with Mac 1.7.1 & Cloudflare Worker) ----------
    pub fn export_sync_payload(&self) -> Result<Value, String> {
        let (habit_name, habit_updated_at) = self.get_habit_info()?;
        let mut habit_checkins = Vec::new();
        {
            let mut stmt = self
                .conn
                .prepare("SELECT date_key, checked, updated_at FROM habit_checkins ORDER BY date_key ASC")
                .map_err(|e| e.to_string())?;
            for r in stmt
                .query_map([], |row| {
                    Ok(json!({
                        "date_key": row.get::<_, String>(0)?,
                        "checked": row.get::<_, i64>(1)?,
                        "updated_at": row.get::<_, String>(2)?,
                    }))
                })
                .map_err(|e| e.to_string())?
                .flatten()
            {
                habit_checkins.push(r);
            }
        }
        let mut micro_checkins = Vec::new();
        {
            let mut stmt = self
                .conn
                .prepare("SELECT client_id, date_key, time_str, note, created_at, deleted, updated_at FROM micro_checkins ORDER BY date_key ASC, created_at ASC")
                .map_err(|e| e.to_string())?;
            for r in stmt
                .query_map([], |row| {
                    Ok(json!({
                        "client_id": row.get::<_, String>(0)?,
                        "date_key": row.get::<_, String>(1)?,
                        "time_str": row.get::<_, String>(2)?,
                        "note": row.get::<_, String>(3)?,
                        "created_at": row.get::<_, String>(4)?,
                        "deleted": row.get::<_, i64>(5)?,
                        "updated_at": row.get::<_, String>(6)?,
                    }))
                })
                .map_err(|e| e.to_string())?
                .flatten()
            {
                micro_checkins.push(r);
            }
        }
        let backlog_items = self.get_backlog_items(true)?;
        let mut record_keys = Vec::new();
        {
            let mut stmt = self
                .conn
                .prepare("SELECT date_key FROM daily_records ORDER BY date_key ASC")
                .map_err(|e| e.to_string())?;
            for dk in stmt
                .query_map([], |r| r.get::<_, String>(0))
                .map_err(|e| e.to_string())?
                .flatten()
            {
                record_keys.push(dk);
            }
        }
        let mut daily_records = Vec::new();
        for dk in record_keys {
            daily_records.push(self.get_record(&dk)?);
        }

        Ok(json!({
            "habit": {
                "habit_name": habit_name,
                "updated_at": habit_updated_at,
            },
            "habit_checkins": habit_checkins,
            "micro_checkins": micro_checkins,
            "backlog_items": backlog_items,
            "daily_records": daily_records,
        }))
    }

    pub fn merge_sync_payload(&self, remote: &Value) -> Result<bool, String> {
        let mut changed = false;

        // 1. Habit name (LWW)
        if let Some(h) = remote.get("habit").and_then(|v| v.as_object()) {
            let r_name = h.get("habit_name").and_then(|v| v.as_str()).unwrap_or("");
            let r_upd = h.get("updated_at").and_then(|v| v.as_str()).unwrap_or("");
            if !r_name.is_empty() {
                let (_, l_upd) = self.get_habit_info()?;
                if r_upd > l_upd.as_str() {
                    self.conn
                        .execute(
                            "UPDATE active_habit SET habit_name = ?, updated_at = ? WHERE id = 1",
                            params![r_name, r_upd],
                        )
                        .map_err(|e| e.to_string())?;
                    changed = true;
                }
            }
        }

        // 2. habit_checkins (per date_key LWW)
        let mut checkins_changed = false;
        if let Some(arr) = remote.get("habit_checkins").and_then(|v| v.as_array()) {
            for item in arr {
                let d_key = item.get("date_key").and_then(|v| v.as_str()).unwrap_or("").trim();
                if !is_valid_date_key(d_key) {
                    continue;
                }
                let r_upd = item.get("updated_at").and_then(|v| v.as_str()).unwrap_or("");
                let r_chk = if item.get("checked").and_then(|v| v.as_i64()).unwrap_or(0) != 0
                    || item.get("checked").and_then(|v| v.as_bool()).unwrap_or(false)
                {
                    1i64
                } else {
                    0i64
                };
                let cur: Option<(i64, String)> = self
                    .conn
                    .query_row(
                        "SELECT checked, updated_at FROM habit_checkins WHERE date_key = ?",
                        params![d_key],
                        |r| Ok((r.get(0)?, r.get(1)?)),
                    )
                    .optional()
                    .map_err(|e| e.to_string())?;
                if cur.as_ref().map(|(_, u)| r_upd > u.as_str()).unwrap_or(true) {
                    self.conn
                        .execute(
                            "INSERT INTO habit_checkins (date_key, checked, updated_at) VALUES (?, ?, ?)
                             ON CONFLICT(date_key) DO UPDATE SET checked = excluded.checked, updated_at = excluded.updated_at",
                            params![d_key, r_chk, r_upd],
                        )
                        .map_err(|e| e.to_string())?;
                    if cur.map(|(c, _)| c != r_chk).unwrap_or(true) {
                        checkins_changed = true;
                        changed = true;
                    }
                }
            }
        }
        if checkins_changed {
            self.refresh_checkin_cache()?;
        }

        // 3. micro_checkins (per client_id LWW)
        if let Some(arr) = remote.get("micro_checkins").and_then(|v| v.as_array()) {
            for item in arr {
                let cid = item.get("client_id").and_then(|v| v.as_str()).unwrap_or("").trim();
                let d_key = item.get("date_key").and_then(|v| v.as_str()).unwrap_or("").trim();
                if cid.is_empty() || !is_valid_date_key(d_key) {
                    continue;
                }
                let r_upd = item.get("updated_at").and_then(|v| v.as_str()).unwrap_or("");
                let r_del = if item.get("deleted").and_then(|v| v.as_i64()).unwrap_or(0) != 0 {
                    1i64
                } else {
                    0i64
                };
                let cur: Option<String> = self
                    .conn
                    .query_row(
                        "SELECT updated_at FROM micro_checkins WHERE client_id = ?",
                        params![cid],
                        |r| r.get(0),
                    )
                    .optional()
                    .map_err(|e| e.to_string())?;
                if cur.as_ref().map(|u| r_upd > u.as_str()).unwrap_or(true) {
                    self.conn
                        .execute(
                            "INSERT INTO micro_checkins (client_id, date_key, time_str, note, created_at, deleted, updated_at)
                             VALUES (?, ?, ?, ?, ?, ?, ?)
                             ON CONFLICT(client_id) DO UPDATE SET
                                date_key = excluded.date_key,
                                time_str = excluded.time_str,
                                note = excluded.note,
                                deleted = excluded.deleted,
                                updated_at = excluded.updated_at",
                            params![
                                cid,
                                d_key,
                                item.get("time_str").and_then(|v| v.as_str()).unwrap_or(""),
                                item.get("note").and_then(|v| v.as_str()).unwrap_or(""),
                                item.get("created_at").and_then(|v| v.as_str()).unwrap_or(""),
                                r_del,
                                r_upd,
                            ],
                        )
                        .map_err(|e| e.to_string())?;
                    changed = true;
                }
            }
        }

        // 4. backlog_items (per client_id LWW)
        if let Some(arr) = remote.get("backlog_items").and_then(|v| v.as_array()) {
            for item in arr {
                let cid = item.get("client_id").and_then(|v| v.as_str()).unwrap_or("").trim();
                if cid.is_empty() {
                    continue;
                }
                let r_upd = item.get("updated_at").and_then(|v| v.as_str()).unwrap_or("");
                let r_done = if item.get("done").and_then(|v| v.as_i64()).unwrap_or(0) != 0 {
                    1i64
                } else {
                    0i64
                };
                let r_del = if item.get("deleted").and_then(|v| v.as_i64()).unwrap_or(0) != 0 {
                    1i64
                } else {
                    0i64
                };
                let cur: Option<(i64, String)> = self
                    .conn
                    .query_row(
                        "SELECT id, updated_at FROM backlog_items WHERE client_id = ?",
                        params![cid],
                        |r| Ok((r.get(0)?, r.get(1)?)),
                    )
                    .optional()
                    .map_err(|e| e.to_string())?;
                match cur {
                    None => {
                        self.conn
                            .execute(
                                "INSERT INTO backlog_items (client_id, text, done, created_at, completed_at, deleted, updated_at)
                                 VALUES (?, ?, ?, ?, ?, ?, ?)",
                                params![
                                    cid,
                                    item.get("text").and_then(|v| v.as_str()).unwrap_or(""),
                                    r_done,
                                    item.get("created_at").and_then(|v| v.as_str()).unwrap_or(""),
                                    item.get("completed_at").and_then(|v| v.as_str()).unwrap_or(""),
                                    r_del,
                                    r_upd,
                                ],
                            )
                            .map_err(|e| e.to_string())?;
                        changed = true;
                    }
                    Some((_, l_upd)) if r_upd > l_upd.as_str() => {
                        self.conn
                            .execute(
                                "UPDATE backlog_items SET text = ?, done = ?, completed_at = ?, deleted = ?, updated_at = ?
                                 WHERE client_id = ?",
                                params![
                                    item.get("text").and_then(|v| v.as_str()).unwrap_or(""),
                                    r_done,
                                    item.get("completed_at").and_then(|v| v.as_str()).unwrap_or(""),
                                    r_del,
                                    r_upd,
                                    cid,
                                ],
                            )
                            .map_err(|e| e.to_string())?;
                        changed = true;
                    }
                    _ => {}
                }
            }
        }

        // 5. daily_records (field-level LWW)
        if let Some(arr) = remote.get("daily_records").and_then(|v| v.as_array()) {
            for r_rec in arr {
                let d_key = r_rec.get("date_key").and_then(|v| v.as_str()).unwrap_or("").trim();
                if !is_valid_date_key(d_key) {
                    continue;
                }
                let mut merged = self.get_record(d_key)?;
                let mut dirty = false;

                let r_plans_ts = r_rec
                    .get("plans_updated_at")
                    .and_then(|v| v.as_str())
                    .unwrap_or("");
                if r_plans_ts > merged.plans_updated_at.as_str() {
                    if let Some(wp) = r_rec.get("work_plans") {
                        merged.work_plans = normalize_plans(wp, "work");
                    }
                    if let Some(lp) = r_rec.get("life_plans") {
                        merged.life_plans = normalize_plans(lp, "life");
                    }
                    if let Some(s) = r_rec.get("summary").and_then(|v| v.as_str()) {
                        merged.summary = s.to_string();
                    }
                    if let Some(t) = r_rec.get("tomorrow").and_then(|v| v.as_str()) {
                        merged.tomorrow = t.to_string();
                    }
                    merged.plans_updated_at = r_plans_ts.to_string();
                    dirty = true;
                }

                let r_focus_ts = r_rec
                    .get("focus_updated_at")
                    .and_then(|v| v.as_str())
                    .unwrap_or("");
                if r_focus_ts > merged.focus_updated_at.as_str() {
                    let mins = r_rec
                        .get("focus_minutes")
                        .and_then(|v| v.as_i64())
                        .unwrap_or(0)
                        .max(0);
                    merged.focus_minutes = mins;
                    merged.pomo_count = mins / 50;
                    merged.focus_updated_at = r_focus_ts.to_string();
                    dirty = true;
                }

                let r_prog_ts = r_rec
                    .get("progress_updated_at")
                    .and_then(|v| v.as_str())
                    .unwrap_or("");
                if r_prog_ts > merged.progress_updated_at.as_str() {
                    let entries = r_rec
                        .get("progress_entries")
                        .map(normalize_progress_entries)
                        .unwrap_or_default();
                    merged.progress = progress_entries_to_text(&entries);
                    merged.progress_entries = entries;
                    merged.progress_updated_at = r_prog_ts.to_string();
                    dirty = true;
                }

                if dirty {
                    let r_upd = r_rec.get("updated_at").and_then(|v| v.as_str()).unwrap_or("");
                    merged.updated_at = [
                        merged.updated_at.as_str(),
                        r_upd,
                        merged.plans_updated_at.as_str(),
                        merged.focus_updated_at.as_str(),
                        merged.progress_updated_at.as_str(),
                    ]
                    .into_iter()
                    .max()
                    .unwrap_or("")
                    .to_string();
                    self.save_record(&merged)?;
                    changed = true;
                }
            }
        }

        Ok(changed)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn checkin_and_five_micro_bonus_lamp() {
        let db = LightFlowDb::open_in_memory().unwrap();
        assert!(db.toggle_checkin("2026-12-29").unwrap());
        for i in 1..=5 {
            db.add_micro("2026-12-29", &format!("09:0{}", i), &format!("小事 {}", i), None)
                .unwrap();
        }
        let snap = db.build_state_snapshot("2026-12-29", None).unwrap();
        let st = &snap["lamp_stats"];
        assert_eq!(st["is_checked_on_date"], Value::Bool(true));
        assert_eq!(st["base_checkins"], json!(1));
        assert_eq!(st["total_micro"], json!(5));
        assert_eq!(st["bonus_lamps"], json!(1));
        assert_eq!(st["micro_remainder"], json!(0));
        assert_eq!(st["total_lamps"], json!(2));
    }

    #[test]
    fn plans_nested_logs_and_delete_preservation() {
        let db = LightFlowDb::open_in_memory().unwrap();
        db.plans_action(&json!({
            "date_key": "2026-12-29",
            "kind": "work",
            "action": "add_plan",
            "text": "开发 Windows Tauri 版"
        }))
        .unwrap();
        let rec = db.get_record("2026-12-29").unwrap();
        let pid = rec.work_plans[0]["id"].as_str().unwrap().to_string();

        db.plans_action(&json!({
            "date_key": "2026-12-29",
            "kind": "work",
            "action": "add_log",
            "plan_id": pid,
            "time": "14:20",
            "text": "完成 Rust SQLite 引擎"
        }))
        .unwrap();
        db.plans_action(&json!({
            "date_key": "2026-12-29",
            "kind": "work",
            "action": "delete_plan",
            "plan_id": pid
        }))
        .unwrap();

        let after = db.get_record("2026-12-29").unwrap();
        assert!(after.work_plans.is_empty());
        assert_eq!(after.progress_entries.len(), 1);
        assert_eq!(after.progress_entries[0].text, "完成 Rust SQLite 引擎");
    }

    #[test]
    fn focus_summary_and_calendar_heat() {
        let db = LightFlowDb::open_in_memory().unwrap();
        db.toggle_checkin("2026-12-29").unwrap();
        db.adjust_focus("2026-12-28", Some(50), None).unwrap();
        db.adjust_focus("2026-12-29", Some(185), None).unwrap();
        let snap = db.build_state_snapshot("2026-12-29", Some("2026-12")).unwrap();
        assert_eq!(snap["focus_summary"]["today_minutes"], json!(185));
        assert_eq!(snap["focus_summary"]["week_minutes"], json!(235));
        assert_eq!(snap["calendar_meta"]["focus_map"]["2026-12-29"], json!(185));
    }

    #[test]
    fn bidirectional_sync_lww_roundtrip() {
        let db = LightFlowDb::open_in_memory().unwrap();
        let remote = json!({
            "habit": { "habit_name": "每日阅读", "updated_at": "2099-01-01T00:00:00.000Z" },
            "habit_checkins": [{ "date_key": "2026-12-29", "checked": 1, "updated_at": "2099-01-01T00:00:00.000Z" }],
            "micro_checkins": [{
                "client_id": "m1",
                "date_key": "2026-12-29",
                "time_str": "10:00",
                "note": "来自云端",
                "created_at": "2026-12-29 10:00:00",
                "deleted": 0,
                "updated_at": "2099-01-01T00:00:00.000Z"
            }],
            "backlog_items": [{
                "client_id": "b1",
                "text": "同步待办",
                "done": 0,
                "created_at": "2026-12-29 10:00:00",
                "completed_at": "",
                "deleted": 0,
                "updated_at": "2099-01-01T00:00:00.000Z"
            }],
            "daily_records": [{
                "date_key": "2026-12-29",
                "work_plans": [{
                    "id": "wp1",
                    "text": "Mac 计划",
                    "done": true,
                    "logs": [{ "id": "l1", "time": "09:15", "createdAt": "2026-12-29T01:15:00Z", "content": "同步进展" }]
                }],
                "life_plans": [],
                "pomo_count": 3,
                "focus_minutes": 180,
                "progress": "",
                "progress_entries": [],
                "summary": "云端小结",
                "tomorrow": "明日继续",
                "updated_at": "2099-01-01T00:00:00.000Z",
                "plans_updated_at": "2099-01-01T00:00:00.000Z",
                "focus_updated_at": "2099-01-01T00:00:00.000Z",
                "progress_updated_at": "2099-01-01T00:00:00.000Z"
            }]
        });
        assert!(db.merge_sync_payload(&remote).unwrap());
        let exported = db.export_sync_payload().unwrap();
        assert_eq!(exported["habit"]["habit_name"], json!("每日阅读"));
        assert_eq!(exported["daily_records"][0]["summary"], json!("云端小结"));
        assert_eq!(exported["daily_records"][0]["focus_minutes"], json!(180));
        assert_eq!(exported["daily_records"][0]["work_plans"][0]["logs"][0]["content"], json!("同步进展"));
    }

    #[test]
    fn rename_habit_and_export_txt() {
        let db = LightFlowDb::open_in_memory().unwrap();
        db.rename_habit("睡前阅读 20 分钟").unwrap();
        db.toggle_checkin("2026-12-29").unwrap();
        let txt = db.export_all_records_txt().unwrap();
        assert!(txt.contains("睡前阅读 20 分钟"));
        assert!(txt.contains("2026-12-29"));
    }

    #[test]
    fn edit_plan_log_progress_backlog_and_micro() {
        let db = LightFlowDb::open_in_memory().unwrap();

        // 1. Work plan rename & nested log edit (content + time)
        db.plans_action(&json!({
            "date_key": "2026-12-30",
            "kind": "work",
            "action": "add_plan",
            "text": "原工作计划"
        }))
        .unwrap();
        let rec = db.get_record("2026-12-30").unwrap();
        let pid = rec.work_plans[0]["id"].as_str().unwrap().to_string();
        db.plans_action(&json!({
            "date_key": "2026-12-30",
            "kind": "work",
            "action": "rename_plan",
            "plan_id": pid,
            "text": "修改后的工作计划"
        }))
        .unwrap();
        db.plans_action(&json!({
            "date_key": "2026-12-30",
            "kind": "work",
            "action": "add_log",
            "plan_id": pid,
            "time": "09:10",
            "text": "原进展"
        }))
        .unwrap();
        let rec2 = db.get_record("2026-12-30").unwrap();
        let lid = rec2.work_plans[0]["logs"][0]["id"].as_str().unwrap().to_string();
        db.plans_action(&json!({
            "date_key": "2026-12-30",
            "kind": "work",
            "action": "edit_log",
            "plan_id": pid,
            "log_id": lid,
            "time": "09:35",
            "text": "修改后的嵌套进展"
        }))
        .unwrap();
        let rec3 = db.get_record("2026-12-30").unwrap();
        assert_eq!(rec3.work_plans[0]["text"], json!("修改后的工作计划"));
        assert_eq!(rec3.work_plans[0]["logs"][0]["time"], json!("09:35"));
        assert_eq!(rec3.work_plans[0]["logs"][0]["content"], json!("修改后的嵌套进展"));

        // 1b. Life plan rename & nested log edit
        db.plans_action(&json!({
            "date_key": "2026-12-30",
            "kind": "life",
            "action": "add_plan",
            "text": "原生活计划"
        }))
        .unwrap();
        let lpid = db.get_record("2026-12-30").unwrap().life_plans[0]["id"]
            .as_str()
            .unwrap()
            .to_string();
        db.plans_action(&json!({
            "date_key": "2026-12-30",
            "kind": "life",
            "action": "rename_plan",
            "plan_id": lpid,
            "text": "修改后的生活计划"
        }))
        .unwrap();
        db.plans_action(&json!({
            "date_key": "2026-12-30",
            "kind": "life",
            "action": "add_log",
            "plan_id": lpid,
            "time": "19:00",
            "text": "夜跑 3 公里"
        }))
        .unwrap();
        let llid = db.get_record("2026-12-30").unwrap().life_plans[0]["logs"][0]["id"]
            .as_str()
            .unwrap()
            .to_string();
        db.plans_action(&json!({
            "date_key": "2026-12-30",
            "kind": "life",
            "action": "edit_log",
            "plan_id": lpid,
            "log_id": llid,
            "time": "19:30",
            "text": "夜跑 5 公里"
        }))
        .unwrap();
        let rec_life = db.get_record("2026-12-30").unwrap();
        assert_eq!(rec_life.life_plans[0]["text"], json!("修改后的生活计划"));
        assert_eq!(rec_life.life_plans[0]["logs"][0]["time"], json!("19:30"));
        assert_eq!(rec_life.life_plans[0]["logs"][0]["content"], json!("夜跑 5 公里"));

        // 2. Other progress edit (text + time)
        db.add_progress("2026-12-30", "11:00", "原其他进展").unwrap();
        let rec4 = db.get_record("2026-12-30").unwrap();
        let eid = rec4.progress_entries[0].id.clone();
        db.edit_progress("2026-12-30", &eid, Some("新其他进展"), Some("11:45"))
            .unwrap();
        let rec5 = db.get_record("2026-12-30").unwrap();
        assert_eq!(rec5.progress_entries[0].text, "新其他进展");
        assert_eq!(rec5.progress_entries[0].time, "11:45");
        assert_eq!(rec5.progress, "新其他进展");

        // 3. Backlog text edit preserves done state
        db.add_backlog("原待办").unwrap();
        let bl = db.get_backlog_items(false).unwrap();
        let bl_id = bl[0].client_id.clone();
        db.update_backlog(&bl_id, None, Some(true)).unwrap();
        db.update_backlog(&bl_id, Some("修改后的待办"), None).unwrap();
        let bl2 = db.get_backlog_items(false).unwrap();
        assert_eq!(bl2[0].text, "修改后的待办");
        assert_eq!(bl2[0].done, 1);

        // 4. Micro note edit
        let m = db.add_micro("2026-12-30", "14:00", "原备注", None).unwrap();
        db.edit_micro(&m.client_id, Some("新充能备注"), Some("14:15")).unwrap();
        let micros = db.get_day_micros("2026-12-30").unwrap();
        assert_eq!(micros[0].note, "新充能备注");
        assert_eq!(micros[0].time_str, "14:15");
    }
}
