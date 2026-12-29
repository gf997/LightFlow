use serde_json::{json, Value};
use std::time::Duration;

pub fn normalize_base_url(url: &str) -> String {
    let cleaned = url.trim().trim_end_matches('/');
    if cleaned.is_empty() {
        return String::new();
    }
    if cleaned.starts_with("http://") || cleaned.starts_with("https://") {
        cleaned.to_string()
    } else {
        format!("https://{}", cleaned)
    }
}

fn build_client() -> Result<reqwest::Client, String> {
    reqwest::Client::builder()
        .timeout(Duration::from_secs(15))
        .user_agent("LightFlow-Windows/1.7.1")
        .build()
        .map_err(|e| format!("初始化网络客户端失败：{}", e))
}

pub async fn test_cloud_connection(base_url: &str, token: &str) -> Result<Value, String> {
    let root = normalize_base_url(base_url);
    if root.is_empty() {
        return Err("请先填写云端地址。".to_string());
    }
    let client = build_client()?;
    let mut req = client
        .get(format!("{}/api/state", root))
        .header("Accept", "application/json");
    if !token.trim().is_empty() {
        req = req.header("Authorization", format!("Bearer {}", token.trim()));
    }
    let resp = req
        .send()
        .await
        .map_err(|e| format!("网络连接失败：{}", e))?;
    let status = resp.status();
    let text = resp.text().await.unwrap_or_default();
    if !status.is_success() {
        let detail = serde_json::from_str::<Value>(&text)
            .ok()
            .and_then(|v| v.get("error").and_then(|e| e.as_str()).map(|s| s.to_string()))
            .unwrap_or_else(|| {
                if text.trim().is_empty() {
                    status.to_string()
                } else {
                    text
                }
            });
        return Err(format!("HTTP {}: {}", status.as_u16(), detail));
    }
    serde_json::from_str::<Value>(&text).map_err(|e| format!("解析云端响应失败：{}", e))
}

pub async fn sync_with_cloud(
    base_url: &str,
    token: &str,
    payload: Value,
    last_sync_at: &str,
) -> Result<Value, String> {
    let root = normalize_base_url(base_url);
    if root.is_empty() {
        return Err("请先填写云端地址。".to_string());
    }
    let client = build_client()?;
    let body = json!({
        "last_sync_at": last_sync_at,
        "data": payload
    });
    let mut req = client
        .post(format!("{}/api/sync", root))
        .header("Accept", "application/json")
        .json(&body);
    if !token.trim().is_empty() {
        req = req.header("Authorization", format!("Bearer {}", token.trim()));
    }
    let resp = req
        .send()
        .await
        .map_err(|e| format!("网络连接失败：{}", e))?;
    let status = resp.status();
    let text = resp.text().await.unwrap_or_default();
    if !status.is_success() {
        let detail = serde_json::from_str::<Value>(&text)
            .ok()
            .and_then(|v| v.get("error").and_then(|e| e.as_str()).map(|s| s.to_string()))
            .unwrap_or_else(|| {
                if text.trim().is_empty() {
                    status.to_string()
                } else {
                    text
                }
            });
        return Err(format!("HTTP {}: {}", status.as_u16(), detail));
    }
    serde_json::from_str::<Value>(&text).map_err(|e| format!("解析同步结果失败：{}", e))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn normalize_url_adds_https_and_trims() {
        assert_eq!(
            normalize_base_url("  pet.example.com/  "),
            "https://pet.example.com"
        );
        assert_eq!(
            normalize_base_url("https://pet.example.com///"),
            "https://pet.example.com"
        );
        assert_eq!(
            normalize_base_url("http://127.0.0.1:8787/"),
            "http://127.0.0.1:8787"
        );
        assert_eq!(normalize_base_url("   "), "");
    }
}
