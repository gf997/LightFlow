#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod db;
mod sync;

use db::{
    is_valid_date_key, is_valid_month_key, local_time_str, local_today_key, DesktopSettings,
    LightFlowDb,
};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::sync::Mutex;
use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{Emitter, Manager, State, WindowEvent};

struct AppState {
    db: Mutex<LightFlowDb>,
}

fn parse_path_and_query(raw: &str) -> (String, HashMap<String, String>) {
    let mut parts = raw.splitn(2, '?');
    let pathname = parts.next().unwrap_or("/").to_string();
    let mut query = HashMap::new();
    if let Some(qs) = parts.next() {
        for pair in qs.split('&') {
            if pair.is_empty() {
                continue;
            }
            let mut kv = pair.splitn(2, '=');
            let k = kv.next().unwrap_or("").to_string();
            let v = kv.next().unwrap_or("").to_string();
            query.insert(k, percent_decode(&v));
        }
    }
    (pathname, query)
}

fn percent_decode(input: &str) -> String {
    let bytes = input.as_bytes();
    let mut out = Vec::with_capacity(bytes.len());
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'%' && i + 2 < bytes.len() {
            if let Ok(hex) = std::str::from_utf8(&bytes[i + 1..i + 3]) {
                if let Ok(val) = u8::from_str_radix(hex, 16) {
                    out.push(val);
                    i += 3;
                    continue;
                }
            }
        }
        out.push(bytes[i]);
        i += 1;
    }
    String::from_utf8(out).unwrap_or_else(|_| input.to_string())
}

#[tauri::command]
fn api_request(
    method: String,
    path: String,
    body: Option<Value>,
    state: State<'_, AppState>,
) -> Result<Value, String> {
    let m = method.to_uppercase();
    let (pathname, query) = parse_path_and_query(&path);
    let body_val = body.unwrap_or_else(|| json!({}));
    let db = state
        .db
        .lock()
        .map_err(|_| "本地数据库锁繁忙，请重试".to_string())?;

    if m == "GET" && pathname == "/api/state" {
        let target_date = query
            .get("date")
            .filter(|s| is_valid_date_key(s))
            .cloned()
            .unwrap_or_else(local_today_key);
        let q_month = query.get("month").map(|s| s.as_str());
        return db.build_state_snapshot(&target_date, q_month);
    }

    if m == "GET" && pathname == "/api/calendar" {
        let fallback_month = local_today_key()[..7].to_string();
        let month_key = query
            .get("month")
            .filter(|s| is_valid_month_key(s))
            .cloned()
            .unwrap_or(fallback_month);
        return Ok(json!({
            "ok": true,
            "calendar_meta": db.build_calendar_meta(&month_key)?
        }));
    }

    if m == "POST" && pathname == "/api/quick/checkin" {
        let target_date = body_val
            .get("date_key")
            .and_then(|v| v.as_str())
            .filter(|s| is_valid_date_key(s))
            .map(|s| s.to_string())
            .unwrap_or_else(local_today_key);
        let q_month = body_val.get("month").and_then(|v| v.as_str());
        db.toggle_checkin(&target_date)?;
        return db.build_state_snapshot(&target_date, q_month);
    }

    if m == "POST" && pathname == "/api/quick/micro" {
        let target_date = body_val
            .get("date_key")
            .and_then(|v| v.as_str())
            .filter(|s| is_valid_date_key(s))
            .map(|s| s.to_string())
            .unwrap_or_else(local_today_key);
        let q_month = body_val.get("month").and_then(|v| v.as_str());
        let time_str = body_val
            .get("time_str")
            .and_then(|v| v.as_str())
            .unwrap_or("");
        let note = body_val.get("note").and_then(|v| v.as_str()).unwrap_or("");
        let cid = body_val.get("client_id").and_then(|v| v.as_str());
        let item = db.add_micro(&target_date, time_str, note, cid)?;
        let snapshot = db.build_state_snapshot(&target_date, q_month)?;
        return Ok(json!({ "ok": true, "item": item, "state": snapshot }));
    }

    if m == "PATCH" && pathname.starts_with("/api/quick/micro/") {
        let cid = percent_decode(&pathname["/api/quick/micro/".len()..]);
        let target_date = query
            .get("date")
            .filter(|s| is_valid_date_key(s))
            .cloned()
            .unwrap_or_else(local_today_key);
        let q_month = query.get("month").map(|s| s.as_str());
        let note = body_val.get("note").and_then(|v| v.as_str());
        let time_str = body_val.get("time_str").and_then(|v| v.as_str());
        db.edit_micro(cid.trim(), note, time_str)?;
        return db.build_state_snapshot(&target_date, q_month);
    }

    if m == "DELETE" && pathname.starts_with("/api/quick/micro/") {
        let cid = percent_decode(&pathname["/api/quick/micro/".len()..]);
        let target_date = query
            .get("date")
            .filter(|s| is_valid_date_key(s))
            .cloned()
            .unwrap_or_else(local_today_key);
        let q_month = query.get("month").map(|s| s.as_str());
        db.delete_micro(cid.trim())?;
        return db.build_state_snapshot(&target_date, q_month);
    }

    if m == "POST" && pathname == "/api/quick/progress" {
        let target_date = body_val
            .get("date_key")
            .and_then(|v| v.as_str())
            .filter(|s| is_valid_date_key(s))
            .map(|s| s.to_string())
            .unwrap_or_else(local_today_key);
        let q_month = body_val.get("month").and_then(|v| v.as_str());
        let time_str = body_val.get("time").and_then(|v| v.as_str()).unwrap_or("");
        let text = body_val.get("text").and_then(|v| v.as_str()).unwrap_or("");
        db.add_progress(&target_date, time_str, text)?;
        return db.build_state_snapshot(&target_date, q_month);
    }

    if m == "PATCH" && pathname.starts_with("/api/quick/progress/") {
        let entry_id = percent_decode(&pathname["/api/quick/progress/".len()..]);
        let target_date = query
            .get("date")
            .filter(|s| is_valid_date_key(s))
            .cloned()
            .unwrap_or_else(local_today_key);
        let q_month = query.get("month").map(|s| s.as_str());
        let text = body_val.get("text").and_then(|v| v.as_str());
        let time = body_val.get("time").and_then(|v| v.as_str());
        db.edit_progress(&target_date, entry_id.trim(), text, time)?;
        return db.build_state_snapshot(&target_date, q_month);
    }

    if m == "DELETE" && pathname.starts_with("/api/quick/progress/") {
        let entry_id = percent_decode(&pathname["/api/quick/progress/".len()..]);
        let target_date = query
            .get("date")
            .filter(|s| is_valid_date_key(s))
            .cloned()
            .unwrap_or_else(local_today_key);
        let q_month = query.get("month").map(|s| s.as_str());
        db.delete_progress(&target_date, entry_id.trim())?;
        return db.build_state_snapshot(&target_date, q_month);
    }

    if m == "POST" && pathname == "/api/quick/plans" {
        let target_date = db.plans_action(&body_val)?;
        let q_month = body_val.get("month").and_then(|v| v.as_str());
        return db.build_state_snapshot(&target_date, q_month);
    }

    if m == "POST" && pathname == "/api/quick/reflection" {
        let target_date = body_val
            .get("date_key")
            .and_then(|v| v.as_str())
            .filter(|s| is_valid_date_key(s))
            .map(|s| s.to_string())
            .unwrap_or_else(local_today_key);
        let q_month = body_val.get("month").and_then(|v| v.as_str());
        let summary = body_val.get("summary").and_then(|v| v.as_str());
        let tomorrow = body_val.get("tomorrow").and_then(|v| v.as_str());
        db.save_reflection(&target_date, summary, tomorrow)?;
        return db.build_state_snapshot(&target_date, q_month);
    }

    if m == "POST" && pathname == "/api/quick/focus" {
        let target_date = body_val
            .get("date_key")
            .and_then(|v| v.as_str())
            .filter(|s| is_valid_date_key(s))
            .map(|s| s.to_string())
            .unwrap_or_else(local_today_key);
        let q_month = body_val.get("month").and_then(|v| v.as_str());
        let delta = body_val.get("delta").and_then(|v| v.as_i64());
        let minutes = body_val.get("minutes").and_then(|v| v.as_i64());
        db.adjust_focus(&target_date, delta, minutes)?;
        return db.build_state_snapshot(&target_date, q_month);
    }

    if m == "POST" && pathname == "/api/quick/backlog" {
        let target_date = body_val
            .get("date_key")
            .and_then(|v| v.as_str())
            .filter(|s| is_valid_date_key(s))
            .map(|s| s.to_string())
            .unwrap_or_else(local_today_key);
        let q_month = body_val.get("month").and_then(|v| v.as_str());
        let text = body_val.get("text").and_then(|v| v.as_str()).unwrap_or("");
        db.add_backlog(text)?;
        return db.build_state_snapshot(&target_date, q_month);
    }

    if m == "PATCH" && pathname.starts_with("/api/quick/backlog/") {
        let cid = percent_decode(&pathname["/api/quick/backlog/".len()..]);
        let target_date = query
            .get("date")
            .filter(|s| is_valid_date_key(s))
            .cloned()
            .unwrap_or_else(local_today_key);
        let q_month = query.get("month").map(|s| s.as_str());
        let text = body_val.get("text").and_then(|v| v.as_str());
        let done = body_val
            .get("done")
            .and_then(|v| v.as_bool().or_else(|| v.as_i64().map(|n| n != 0)));
        db.update_backlog(cid.trim(), text, done)?;
        return db.build_state_snapshot(&target_date, q_month);
    }

    if m == "DELETE" && pathname.starts_with("/api/quick/backlog/") {
        let cid = percent_decode(&pathname["/api/quick/backlog/".len()..]);
        let target_date = query
            .get("date")
            .filter(|s| is_valid_date_key(s))
            .cloned()
            .unwrap_or_else(local_today_key);
        let q_month = query.get("month").map(|s| s.as_str());
        db.delete_backlog(cid.trim())?;
        return db.build_state_snapshot(&target_date, q_month);
    }

    Err(format!("未知本地接口：{} {}", m, pathname))
}

#[tauri::command]
fn rename_habit(
    new_name: String,
    date_key: Option<String>,
    month: Option<String>,
    state: State<'_, AppState>,
) -> Result<Value, String> {
    let db = state
        .db
        .lock()
        .map_err(|_| "本地数据库锁繁忙，请重试".to_string())?;
    db.rename_habit(&new_name)?;
    let target_date = date_key
        .filter(|s| is_valid_date_key(s))
        .unwrap_or_else(local_today_key);
    db.build_state_snapshot(&target_date, month.as_deref())
}

#[tauri::command]
fn export_records_txt(state: State<'_, AppState>) -> Result<String, String> {
    let db = state
        .db
        .lock()
        .map_err(|_| "本地数据库锁繁忙，请重试".to_string())?;
    db.export_all_records_txt()
}

#[tauri::command]
fn get_desktop_settings(state: State<'_, AppState>) -> Result<DesktopSettings, String> {
    let db = state
        .db
        .lock()
        .map_err(|_| "本地数据库锁繁忙，请重试".to_string())?;
    Ok(db.get_desktop_settings())
}

#[tauri::command]
fn save_desktop_settings(
    settings: DesktopSettings,
    state: State<'_, AppState>,
) -> Result<DesktopSettings, String> {
    let db = state
        .db
        .lock()
        .map_err(|_| "本地数据库锁繁忙，请重试".to_string())?;
    db.save_desktop_settings(&settings)?;
    Ok(db.get_desktop_settings())
}

#[tauri::command]
async fn test_sync_connection(url: String, token: String) -> Result<Value, String> {
    let data = sync::test_cloud_connection(&url, &token).await?;
    Ok(json!({
        "ok": true,
        "habit_name": data.get("habit_name").and_then(|v| v.as_str()).unwrap_or(""),
        "server_time": data.get("server_time").and_then(|v| v.as_str()).unwrap_or(""),
    }))
}

#[tauri::command]
async fn sync_now(
    date_key: Option<String>,
    month: Option<String>,
    state: State<'_, AppState>,
) -> Result<Value, String> {
    let (settings, payload) = {
        let db = state
            .db
            .lock()
            .map_err(|_| "本地数据库锁繁忙，请重试".to_string())?;
        let s = db.get_desktop_settings();
        if s.sync_url.trim().is_empty() {
            return Err("请先在「云同步设置」中填写 Cloudflare Worker 地址与密钥。".to_string());
        }
        let p = db.export_sync_payload()?;
        (s, p)
    };

    let resp = sync::sync_with_cloud(
        &settings.sync_url,
        &settings.sync_token,
        payload,
        &settings.last_sync_at,
    )
    .await?;

    let server_time = resp
        .get("server_time")
        .and_then(|v| v.as_str())
        .unwrap_or("")
        .to_string();

    let (changed, snapshot) = {
        let db = state
            .db
            .lock()
            .map_err(|_| "本地数据库锁繁忙，请重试".to_string())?;
        let changed = if let Some(remote_data) = resp.get("data") {
            db.merge_sync_payload(remote_data)?
        } else {
            false
        };
        if !server_time.is_empty() {
            db.set_last_sync_at(&server_time)?;
        }
        let target_date = date_key
            .filter(|s| is_valid_date_key(s))
            .unwrap_or_else(local_today_key);
        let snap = db.build_state_snapshot(&target_date, month.as_deref())?;
        (changed, snap)
    };

    Ok(json!({
        "ok": true,
        "changed": changed,
        "server_time": server_time,
        "state": snapshot,
    }))
}

fn main() {
    let database = LightFlowDb::open_default().expect("Failed to initialize LightFlow SQLite database");

    tauri::Builder::default()
        .manage(AppState {
            db: Mutex::new(database),
        })
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(win) = app.get_webview_window("main") {
                let _ = win.unminimize();
                let _ = win.show();
                let _ = win.set_focus();
            }
        }))
        .setup(|app| {
            let show_item =
                MenuItem::with_id(app, "show", "显示 LightFlow", true, None::<&str>)?;
            let charge_item =
                MenuItem::with_id(app, "quick_charge", "⚡ 快速充能 +1", true, None::<&str>)?;
            let quit_item =
                MenuItem::with_id(app, "quit", "退出 LightFlow", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&show_item, &charge_item, &quit_item])?;

            let mut tray_builder = TrayIconBuilder::new()
                .menu(&menu)
                .tooltip("LightFlow · 点亮习惯与专注星轨")
                .show_menu_on_left_click(false)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "show" => {
                        if let Some(win) = app.get_webview_window("main") {
                            let _ = win.unminimize();
                            let _ = win.show();
                            let _ = win.set_focus();
                        }
                    }
                    "quick_charge" => {
                        let state = app.state::<AppState>();
                        if let Ok(db) = state.db.lock() {
                            let today = local_today_key();
                            let hm = local_time_str();
                            let _ = db.add_micro(&today, &hm, "托盘快速充能", None);
                        }
                        let _ = app.emit("lightflow-data-changed", ());
                    }
                    "quit" => {
                        app.exit(0);
                    }
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click {
                        button: MouseButton::Left,
                        button_state: MouseButtonState::Up,
                        ..
                    } = event
                    {
                        let app = tray.app_handle();
                        if let Some(win) = app.get_webview_window("main") {
                            let _ = win.unminimize();
                            let _ = win.show();
                            let _ = win.set_focus();
                        }
                    }
                });

            if let Some(icon) = app.default_window_icon() {
                tray_builder = tray_builder.icon(icon.clone());
            }
            let _tray = tray_builder.build(app)?;
            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { api, .. } = event {
                let state = window.state::<AppState>();
                let close_to_tray = state
                    .db
                    .lock()
                    .map(|db| db.get_desktop_settings().close_to_tray)
                    .unwrap_or(true);
                if close_to_tray {
                    api.prevent_close();
                    let _ = window.hide();
                }
            }
        })
        .invoke_handler(tauri::generate_handler![
            api_request,
            rename_habit,
            export_records_txt,
            get_desktop_settings,
            save_desktop_settings,
            test_sync_connection,
            sync_now,
        ])
        .run(tauri::generate_context!())
        .expect("error while running LightFlow Tauri application");
}
