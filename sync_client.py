# -*- coding: utf-8 -*-
"""PetFlow 桌面端轻量云同步客户端（基于标准库 urllib + QThread，无额外三方依赖）。"""
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Tuple

from PyQt6.QtCore import QThread, pyqtSignal


def _normalize_base_url(url: str) -> str:
    cleaned = url.strip().rstrip("/")
    if cleaned and not cleaned.startswith(("http://", "https://")):
        cleaned = "https://" + cleaned
    return cleaned


def _request_json(
    method: str,
    url: str,
    token: str,
    body: Any = None,
    timeout: float = 12.0,
) -> Tuple[int, Dict[str, Any]]:
    headers = {
        "Accept": "application/json",
        "User-Agent": "PetFlow-Desktop/1.0",
    }
    if token.strip():
        headers["Authorization"] = f"Bearer {token.strip()}"
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    opener = (
        urllib.request.build_opener(urllib.request.ProxyHandler({}))
        if host in ("127.0.0.1", "localhost", "::1")
        else urllib.request.build_opener()
    )
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="ignore")
        try:
            detail = json.loads(raw).get("error", raw)
        except Exception:
            detail = raw or exc.reason
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"网络连接失败：{exc.reason}") from exc


def test_cloud_connection(base_url: str, token: str) -> Dict[str, Any]:
    root = _normalize_base_url(base_url)
    if not root:
        raise ValueError("请先填写云端地址。")
    _, data = _request_json("GET", f"{root}/api/state", token)
    return data


def sync_with_cloud(
    base_url: str,
    token: str,
    payload: Dict[str, Any],
    last_sync_at: str = "",
) -> Dict[str, Any]:
    root = _normalize_base_url(base_url)
    if not root:
        raise ValueError("请先填写云端地址。")
    request_body = {
        "last_sync_at": last_sync_at,
        "data": payload,
    }
    _, data = _request_json("POST", f"{root}/api/sync", token, body=request_body)
    return data


class SyncWorker(QThread):
    succeeded = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, base_url: str, token: str, payload: Dict[str, Any], last_sync_at: str = "", parent=None):
        super().__init__(parent)
        self._base_url = base_url
        self._token = token
        self._payload = payload
        self._last_sync_at = last_sync_at

    def run(self):
        try:
            result = sync_with_cloud(self._base_url, self._token, self._payload, self._last_sync_at)
            self.succeeded.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))
