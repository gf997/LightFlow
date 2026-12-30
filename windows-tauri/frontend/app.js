(function () {
  "use strict";

  const THEME_KEY = "lightflow_win_theme";
  const FX_KEY = "lightflow_win_fx";
  const SOUND_KEY = "lightflow_win_sound";
  const ACTIVE_PLAN_PREFIX = "lightflow_active_plan_";
  const WEEKDAYS = ["星期日", "星期一", "星期二", "星期三", "星期四", "星期五", "星期六"];

  const COSMIC_TIERS = [
    { min: 0, level: 0, name: "未启程", ink: "#94a3b8", lightInk: "#526580", orbA: "rgba(148,163,184,0.16)", orbB: "rgba(99,102,241,0.14)", orbC: "rgba(56,189,248,0.10)" },
    { min: 1, level: 1, name: "陨石", ink: "#ffb476", lightInk: "#b5490b", orbA: "rgba(251,146,60,0.24)", orbB: "rgba(234,88,12,0.16)", orbC: "rgba(253,186,116,0.12)" },
    { min: 50, level: 2, name: "月亮", ink: "#b7b7ff", lightInk: "#514acb", orbA: "rgba(129,140,248,0.24)", orbB: "rgba(99,102,241,0.18)", orbC: "rgba(199,210,254,0.12)" },
    { min: 100, level: 3, name: "地球", ink: "#70ceff", lightInk: "#006eae", orbA: "rgba(56,189,248,0.24)", orbB: "rgba(52,211,153,0.18)", orbC: "rgba(14,165,233,0.14)" },
    { min: 180, level: 4, name: "太阳", ink: "#ffd36a", lightInk: "#995900", orbA: "rgba(245,158,11,0.25)", orbB: "rgba(251,191,36,0.18)", orbC: "rgba(99,102,241,0.12)" },
    { min: 270, level: 5, name: "银河系", ink: "#cda4ff", lightInk: "#7735c3", orbA: "rgba(139,92,246,0.26)", orbB: "rgba(56,189,248,0.18)", orbC: "rgba(232,121,249,0.14)" },
    { min: 360, level: 6, name: "宇宙", ink: "#a5b4ff", lightInk: "#3f46c6", orbA: "rgba(79,70,229,0.28)", orbB: "rgba(56,189,248,0.20)", orbC: "rgba(250,204,21,0.12)" },
    { min: 480, level: 7, name: "黑洞", ink: "#f2afc7", lightInk: "#6a435f", orbA: "rgba(245,158,11,0.24)", orbB: "rgba(244,114,182,0.18)", orbC: "rgba(30,41,59,0.34)" },
    { min: 600, level: 8, name: "多元宇宙", ink: "#ff96d8", lightInk: "#ab217b", orbA: "rgba(236,72,153,0.24)", orbB: "rgba(168,85,247,0.22)", orbC: "rgba(59,130,246,0.20)" }
  ];

  function cosmicSvg(level, size) {
    const s = size || 20;
    if (level === 1) return '<svg width="' + s + '" height="' + s + '" viewBox="0 0 64 64"><line x1="14" y1="22" x2="28" y2="36" stroke="#fdba74" stroke-width="4" stroke-linecap="round"/><line x1="22" y1="14" x2="34" y2="26" stroke="#fdba74" stroke-width="4" stroke-linecap="round"/><circle cx="40" cy="40" r="13" fill="#fb923c" stroke="#c2410c" stroke-width="2"/><circle cx="36" cy="36" r="3.5" fill="#ffedd5"/></svg>';
    if (level === 2) return '<svg width="' + s + '" height="' + s + '" viewBox="0 0 64 64"><path d="M40 16A18 18 0 1 0 48 44A14 14 0 1 1 40 16Z" fill="#a5b4fc" stroke="#818cf8" stroke-width="1.5"/></svg>';
    if (level === 3) return '<svg width="' + s + '" height="' + s + '" viewBox="0 0 64 64"><circle cx="32" cy="32" r="18" fill="#38bdf8" stroke="#0284c7" stroke-width="2"/><path d="M20 26c6-4 13-1 11 7-2 5-8 6-12 1z" fill="#34d399"/><path d="M36 22c8-1 13 6 11 15-3 6-10 5-12-2z" fill="#34d399"/></svg>';
    if (level === 4) return '<svg width="' + s + '" height="' + s + '" viewBox="0 0 64 64"><g stroke="#d97706" stroke-width="3" stroke-linecap="round"><line x1="32" y1="10" x2="32" y2="15"/><line x1="32" y1="49" x2="32" y2="54"/><line x1="10" y1="32" x2="15" y2="32"/><line x1="49" y1="32" x2="54" y2="32"/><line x1="17" y1="17" x2="20" y2="20"/><line x1="44" y1="44" x2="47" y2="47"/><line x1="47" y1="17" x2="44" y2="20"/><line x1="20" y1="44" x2="17" y2="47"/></g><circle cx="32" cy="32" r="12" fill="#f4c762" stroke="#c99a3d" stroke-width="2"/><circle cx="29" cy="29" r="3.5" fill="#fef3c7"/></svg>';
    if (level === 5) return '<svg width="' + s + '" height="' + s + '" viewBox="0 0 64 64"><g transform="rotate(-22 32 32)"><path d="M12 34c5-14 34-13 40-2" fill="none" stroke="#38bdf8" stroke-width="4.5" stroke-linecap="round"/><path d="M52 30c-5 14-34 13-40 2" fill="none" stroke="#a855f7" stroke-width="4.5" stroke-linecap="round"/><ellipse cx="32" cy="32" rx="6.5" ry="4.5" fill="#fde047"/></g></svg>';
    if (level === 6) return '<svg width="' + s + '" height="' + s + '" viewBox="0 0 64 64"><circle cx="32" cy="32" r="18" fill="#4f46e5" stroke="#818cf8" stroke-width="2"/><path d="M32 19l2.5 10.5L45 32l-10.5 2.5L32 45l-2.5-10.5L19 32l10.5-2.5z" fill="#fde047"/></svg>';
    if (level === 7) return '<svg width="' + s + '" height="' + s + '" viewBox="0 0 64 64"><g transform="rotate(-22 32 32)"><ellipse cx="32" cy="32" rx="22" ry="7" fill="none" stroke="#f59e0b" stroke-width="3.5"/><circle cx="32" cy="32" r="11" fill="#0f172a" stroke="#64748b" stroke-width="1.5"/><path d="M10 32a22 7 0 0 0 44 0" fill="none" stroke="#fbbf24" stroke-width="3.5"/></g></svg>';
    if (level === 8) return '<svg width="' + s + '" height="' + s + '" viewBox="0 0 64 64"><circle cx="26" cy="28" r="11" fill="none" stroke="#3b82f6" stroke-width="3"/><circle cx="38" cy="28" r="11" fill="none" stroke="#a855f7" stroke-width="3"/><circle cx="32" cy="39" r="11" fill="none" stroke="#ec4899" stroke-width="3"/><circle cx="32" cy="32" r="3.5" fill="#facc15"/></svg>';
    return '<svg width="' + s + '" height="' + s + '" viewBox="0 0 64 64"><circle cx="32" cy="32" r="16" fill="none" stroke="#94a3b8" stroke-width="3" stroke-dasharray="5 5"/><circle cx="32" cy="32" r="4" fill="#94a3b8"/></svg>';
  }

  function $(id) { return document.getElementById(id); }
  function escapeHtml(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }
  function localDateKey(d) {
    const dt = d || new Date();
    return dt.getFullYear() + "-" + String(dt.getMonth() + 1).padStart(2, "0") + "-" + String(dt.getDate()).padStart(2, "0");
  }
  function localTimeStr(d) {
    const dt = d || new Date();
    return String(dt.getHours()).padStart(2, "0") + ":" + String(dt.getMinutes()).padStart(2, "0");
  }
  function parseLocalDate(str) {
    const p = str.split("-").map(Number);
    return new Date(p[0], p[1] - 1, p[2]);
  }
  function shiftDate(dateStr, deltaDays) {
    const d = parseLocalDate(dateStr);
    d.setDate(d.getDate() + deltaDays);
    return localDateKey(d);
  }
  function shiftMonth(monthStr, deltaMonths) {
    const p = monthStr.split("-").map(Number);
    const d = new Date(p[0], p[1] - 1 + deltaMonths, 1);
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0");
  }
  function formatDuration(mins) {
    const m = Math.max(0, Math.round(Number(mins) || 0));
    if (m === 0) return "0m";
    if (m < 60) return m + "m";
    const h = Math.floor(m / 60), rem = m % 60;
    return rem ? h + "h " + rem + "m" : h + "h";
  }
  function cosmicInfo(mins) {
    const m = Math.max(0, Number(mins) || 0);
    let cur = COSMIC_TIERS[0], next = null;
    for (let i = 0; i < COSMIC_TIERS.length; i++) {
      if (m >= COSMIC_TIERS[i].min) { cur = COSMIC_TIERS[i]; next = COSMIC_TIERS[i + 1] || null; }
    }
    const pct = next ? Math.min(100, Math.max(0, Math.round(((m - cur.min) / Math.max(1, next.min - cur.min)) * 100))) : 100;
    return { cur, next, pct };
  }

  // ========= Tauri v2 桌面桥接 =========
  function hasTauri() {
    return Boolean(window.__TAURI__ && window.__TAURI__.core && typeof window.__TAURI__.core.invoke === "function");
  }

  async function invokeTauri(cmd, args) {
    if (!hasTauri()) {
      throw new Error("当前运行在非 Tauri 预览环境，请在 LightFlow 桌面端中使用此功能。");
    }
    return window.__TAURI__.core.invoke(cmd, args || {});
  }

  // ========= 应用状态 =========
  let currentDate = localDateKey();
  let lastToday = currentDate;
  let calendarMonth = currentDate.slice(0, 7);
  let stateCache = null;
  let desktopSettings = { sync_url: "", sync_token: "", sync_auto: false, last_sync_at: "", close_to_tray: true };
  let focusPeriod = "day";
  let showCompletedBacklog = false;
  let showMicroList = false;
  let collapsedPlans = {};
  let inlineLogTarget = null;
  let overrideTarget = null;
  let reflectionDirty = false;
  let reflectionTimer = null;
  let autoSyncTimer = null;
  let syncInFlight = false;
  let lastCosmicLevel = null;
  let toastTimer = null;
  let loadSeq = 0;

  const pomo = {
    mode: "focus",
    durations: { focus: 25 * 60, short: 5 * 60, long: 15 * 60 },
    total: 25 * 60,
    remaining: 25 * 60,
    running: false,
    endAt: 0,
    timer: null,
    soundEnabled: localStorage.getItem(SOUND_KEY) !== "off"
  };

  function getActivePlanId() { return localStorage.getItem(ACTIVE_PLAN_PREFIX + currentDate) || ""; }
  function setActivePlanId(id) {
    if (id) localStorage.setItem(ACTIVE_PLAN_PREFIX + currentDate, id);
    else localStorage.removeItem(ACTIVE_PLAN_PREFIX + currentDate);
    overrideTarget = null;
    if (stateCache) renderPlansAndProgress(stateCache);
    updateZenTaskLabel();
  }

  // ========= 主题与光效 =========
  function applyTheme(mode) {
    const t = mode === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", t);
    localStorage.setItem(THEME_KEY, t);
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", t === "light" ? "#f3f5fa" : "#0b0e15");
    const icon = t === "light" ? "☀️" : "🌙";
    ["btnThemeRail", "btnThemeTop"].forEach((id) => { const el = $(id); if (el) el.textContent = icon; });
    if (stateCache) {
      applyCosmicAtmosphere(Number(stateCache.record && stateCache.record.focus_minutes || 0));
      renderLampRing(stateCache.lamp_stats);
    }
    drawStarfield();
  }

  function applyFxMode(mode) {
    const m = mode === "lite" ? "lite" : "full";
    document.documentElement.setAttribute("data-fx", m);
    localStorage.setItem(FX_KEY, m);
    const el = $("btnFxToggle");
    if (el) el.textContent = m === "lite" ? "⚡ 极简" : "✨ 流光";
    drawStarfield();
  }

  function applyCosmicAtmosphere(mins) {
    const info = cosmicInfo(mins);
    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    const root = document.documentElement.style;
    root.setProperty("--orb-a", info.cur.orbA);
    root.setProperty("--orb-b", info.cur.orbB);
    root.setProperty("--orb-c", info.cur.orbC);
    root.setProperty("--level-ink", isLight ? info.cur.lightInk : info.cur.ink);
  }

  function showToast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2400);
  }

  function setSyncVisual(status, text) {
    const btn = $("btnSyncStatus");
    if (!btn) return;
    btn.classList.remove("syncing", "error");
    if (status === "syncing") btn.classList.add("syncing");
    if (status === "error") btn.classList.add("error");
    const lbl = $("lblSyncText");
    if (lbl) lbl.textContent = text;
  }

  function updateIdleSyncBadge() {
    if (desktopSettings.sync_url && desktopSettings.sync_url.trim()) {
      setSyncVisual("ok", desktopSettings.sync_auto ? "云同步已开" : "云同步");
    } else {
      setSyncVisual("ok", "本地离线");
    }
  }

  function popElement(el) {
    if (!el) return;
    el.classList.remove("digit-pop");
    void el.offsetWidth;
    el.classList.add("digit-pop");
  }

  function isCommitEnter(ev) {
    return ev.key === "Enter" && !ev.isComposing && ev.keyCode !== 229;
  }

  function hasTextSelectionInside(el) {
    const sel = window.getSelection ? window.getSelection() : null;
    if (!sel || sel.isCollapsed || !String(sel).trim()) return false;
    return Boolean(sel.anchorNode && el.contains(sel.anchorNode));
  }

  function normalizeHmTime(raw) {
    const cleaned = String(raw || "").trim().replace("：", ":");
    const m = cleaned.match(/^(\d{1,2}):(\d{1,2})$/);
    if (!m) return null;
    const hh = Number(m[1]), mm = Number(m[2]);
    if (hh < 0 || hh > 23 || mm < 0 || mm > 59) return null;
    return String(hh).padStart(2, "0") + ":" + String(mm).padStart(2, "0");
  }

  function startInlineEdit(el, opts) {
    if (!el || el.dataset.editing === "1") return;
    const initial = String(opts.initialValue == null ? "" : opts.initialValue);
    const allowEmpty = Boolean(opts.allowEmpty);
    const isTime = Boolean(opts.isTime);
    const origText = el.textContent;
    el.dataset.editing = "1";

    const input = document.createElement("input");
    input.type = "text";
    input.className = "inline-edit-input" + (isTime ? " time-edit" : "");
    input.value = initial;
    if (opts.placeholder) input.placeholder = opts.placeholder;
    if (opts.maxLength) input.maxLength = opts.maxLength;

    el.textContent = "";
    el.appendChild(input);
    input.focus();
    try { input.setSelectionRange(input.value.length, input.value.length); } catch (_) {}

    let finished = false;
    async function finish(commit) {
      if (finished) return;
      finished = true;
      delete el.dataset.editing;
      if (!commit) {
        el.textContent = origText;
        return;
      }
      let nextVal = input.value.trim();
      if (isTime) {
        const norm = normalizeHmTime(nextVal);
        if (!norm) {
          el.textContent = origText;
          showToast("请输入正确时间格式，例如 09:30");
          return;
        }
        nextVal = norm;
      } else if (!allowEmpty && !nextVal) {
        el.textContent = origText;
        showToast("内容不能为空");
        return;
      }
      if (nextVal === initial.trim()) {
        el.textContent = origText;
        return;
      }
      el.textContent = nextVal || origText;
      try {
        await opts.onSave(nextVal);
      } catch (err) {
        el.textContent = origText;
        showToast("修改失败：" + (err && err.message ? err.message : String(err)));
      }
    }

    input.addEventListener("click", (ev) => ev.stopPropagation());
    input.addEventListener("keydown", (ev) => {
      if (isCommitEnter(ev)) {
        ev.preventDefault();
        ev.stopPropagation();
        finish(true);
      } else if (ev.key === "Escape") {
        ev.preventDefault();
        ev.stopPropagation();
        finish(false);
      }
    });
    input.addEventListener("blur", () => finish(true));
  }

  // ========= 本地 SQLite API 路由 + 触发自动云同步 =========
  async function api(path, options) {
    const opts = options || {};
    const method = (opts.method || "GET").toUpperCase();
    const parsedBody = typeof opts.body === "string" ? JSON.parse(opts.body) : (opts.body || null);

    let data;
    if (hasTauri()) {
      data = await invokeTauri("api_request", { method, path, body: parsedBody });
    } else {
      // 浏览器直接打开 index.html 时的只读演示兜底
      const resp = await fetch(path, opts);
      data = await resp.json();
    }

    if (method !== "GET" && desktopSettings.sync_auto && desktopSettings.sync_url.trim()) {
      scheduleAutoSync();
    }
    return data;
  }

  function scheduleAutoSync() {
    clearTimeout(autoSyncTimer);
    autoSyncTimer = setTimeout(() => {
      runCloudSync(true);
    }, 1500);
  }

  async function runCloudSync(silent) {
    if (!hasTauri()) {
      if (!silent) showToast("云同步需在 Windows 客户端内运行");
      return;
    }
    if (!desktopSettings.sync_url || !desktopSettings.sync_url.trim()) {
      if (!silent) openSyncModal();
      return;
    }
    if (syncInFlight) return;
    syncInFlight = true;
    setSyncVisual("syncing", "同步中…");
    try {
      const res = await invokeTauri("sync_now", { dateKey: currentDate, month: calendarMonth });
      if (res && res.state && res.state.date_key === currentDate) {
        renderState(res.state);
      }
      if (res && res.server_time) {
        desktopSettings.last_sync_at = res.server_time;
      }
      setSyncVisual("ok", "已同步");
      if (!silent) showToast(res && res.changed ? "云端已同步并更新最新记录 ✨" : "云端已是最新状态 ✓");
    } catch (err) {
      setSyncVisual("error", "同步失败");
      if (!silent) showToast("同步失败：" + (err && err.message ? err.message : String(err)));
    } finally {
      syncInFlight = false;
    }
  }

  // ========= Web Audio 合成提示音 =========
  function playChime() {
    if (!pomo.soundEnabled) return;
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      [523.25, 659.25, 783.99, 1046.5].forEach((freq, i) => {
        const osc = ctx.createOscillator(), gain = ctx.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(freq, ctx.currentTime + i * 0.14);
        gain.gain.setValueAtTime(0.0001, ctx.currentTime + i * 0.14);
        gain.gain.exponentialRampToValueAtTime(0.16, ctx.currentTime + i * 0.14 + 0.03);
        gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + i * 0.14 + 0.9);
        osc.connect(gain); gain.connect(ctx.destination);
        osc.start(ctx.currentTime + i * 0.14);
        osc.stop(ctx.currentTime + i * 0.14 + 0.95);
      });
    } catch (_) {}
  }

  // ========= Canvas 粒子与跨卡片飞光引擎 =========
  const fxCanvas = $("fxCanvas"), fxCtx = fxCanvas.getContext("2d");
  let fxParticles = [], fxRings = [], fxBeams = [], fxRaf = null;

  function resizeFxCanvas() {
    const dpr = window.devicePixelRatio || 1;
    fxCanvas.width = Math.round(window.innerWidth * dpr);
    fxCanvas.height = Math.round(window.innerHeight * dpr);
    fxCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function spawnBurstAt(x, y, label, milestone) {
    if (document.documentElement.getAttribute("data-fx") === "lite") return;
    const count = milestone ? 30 : 16;
    const colors = milestone
      ? ["#f59e0b", "#fbbf24", "#fde047", "#34d399", "#a855f7"]
      : ["#f59e0b", "#fbbf24", "#fde68a", "#fb923c"];
    for (let i = 0; i < count; i++) {
      const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.4;
      const spd = milestone ? 2.6 + Math.random() * 5.2 : 1.9 + Math.random() * 3.4;
      fxParticles.push({
        x, y,
        vx: Math.cos(angle) * spd,
        vy: Math.sin(angle) * spd - (milestone ? 1.8 : 1.1),
        size: milestone ? 2.8 + Math.random() * 3.2 : 2.1 + Math.random() * 2.2,
        color: colors[i % colors.length],
        diamond: i % 3 === 0,
        life: 1,
        decay: milestone ? 0.014 + Math.random() * 0.01 : 0.02 + Math.random() * 0.014
      });
    }
    fxRings.push({ x, y, r: 10, maxR: milestone ? 88 : 52, life: 1, label: label || "", ly: y - 8, milestone: !!milestone });
    if (!fxRaf) fxRaf = requestAnimationFrame(renderFxFrame);
  }

  function spawnBurstOnEl(el, label, milestone) {
    const r = el && el.getBoundingClientRect ? el.getBoundingClientRect() : null;
    spawnBurstAt(r && r.width ? r.left + r.width / 2 : window.innerWidth / 2, r && r.height ? r.top + r.height / 2 : window.innerHeight / 2, label, milestone);
  }

  function spawnEnergyBeam(fromEl, toEl, onArrive) {
    if (document.documentElement.getAttribute("data-fx") === "lite") { if (onArrive) onArrive(); return; }
    const r1 = fromEl && fromEl.getBoundingClientRect ? fromEl.getBoundingClientRect() : null;
    const r2 = toEl && toEl.getBoundingClientRect ? toEl.getBoundingClientRect() : null;
    if (!r1 || !r2 || !r1.width || !r2.width) {
      spawnBurstOnEl(fromEl, "⚡ 满格 · 点亮 +1 灯！", true);
      if (onArrive) onArrive();
      return;
    }
    const sx = r1.left + r1.width / 2, sy = r1.top + r1.height / 2;
    const ex = r2.left + r2.width / 2, ey = r2.top + r2.height / 2;
    fxBeams.push({
      sx, sy, ex, ey,
      cx: (sx + ex) / 2,
      cy: Math.min(sy, ey) - Math.min(130, Math.max(60, Math.abs(ex - sx) * 0.25)),
      t: 0,
      trail: [],
      onArrive: onArrive || null
    });
    if (!fxRaf) fxRaf = requestAnimationFrame(renderFxFrame);
  }

  function renderFxFrame() {
    fxCtx.clearRect(0, 0, window.innerWidth, window.innerHeight);

    for (let i = fxBeams.length - 1; i >= 0; i--) {
      const b = fxBeams[i]; b.t += 0.036;
      const t = Math.min(1, b.t), u = 1 - t;
      const px = u * u * b.sx + 2 * u * t * b.cx + t * t * b.ex;
      const py = u * u * b.sy + 2 * u * t * b.cy + t * t * b.ey;
      b.trail.push({ x: px, y: py });
      if (b.trail.length > 20) b.trail.shift();
      for (let k = 1; k < b.trail.length; k++) {
        const p0 = b.trail[k - 1], p1 = b.trail[k], ratio = k / b.trail.length;
        fxCtx.beginPath();
        fxCtx.moveTo(p0.x, p0.y);
        fxCtx.lineTo(p1.x, p1.y);
        fxCtx.strokeStyle = "rgba(251, 191, 36, " + (ratio * 0.92).toFixed(2) + ")";
        fxCtx.lineWidth = ratio * 6;
        fxCtx.lineCap = "round";
        fxCtx.stroke();
      }
      fxCtx.save();
      fxCtx.beginPath();
      fxCtx.arc(px, py, 6, 0, Math.PI * 2);
      fxCtx.fillStyle = "#fef08a";
      fxCtx.shadowColor = "#f59e0b";
      fxCtx.shadowBlur = 18;
      fxCtx.fill();
      fxCtx.restore();
      if (b.t >= 1) {
        spawnBurstAt(b.ex, b.ey, "✨ 满格飞光 · 点亮 +1 灯！", true);
        if (b.onArrive) b.onArrive();
        fxBeams.splice(i, 1);
      }
    }

    for (let i = fxRings.length - 1; i >= 0; i--) {
      const rg = fxRings[i]; rg.life -= rg.milestone ? 0.022 : 0.03;
      if (rg.life <= 0) { fxRings.splice(i, 1); continue; }
      const ease = 1 - Math.pow(rg.life, 3);
      fxCtx.save();
      fxCtx.beginPath();
      fxCtx.arc(rg.x, rg.y, 10 + ease * rg.maxR, 0, Math.PI * 2);
      fxCtx.strokeStyle = "rgba(245, 158, 11, " + (rg.life * 0.65).toFixed(3) + ")";
      fxCtx.lineWidth = 2.6 * rg.life;
      fxCtx.stroke();
      if (rg.label) {
        const ly = rg.ly - ease * (rg.milestone ? 54 : 38);
        fxCtx.globalAlpha = Math.min(1, rg.life * 1.4);
        fxCtx.font = "700 " + (rg.milestone ? 14 : 13) + "px 'Segoe UI', 'Microsoft YaHei UI', sans-serif";
        const pw = fxCtx.measureText(rg.label).width + 22, ph = 28;
        fxCtx.fillStyle = "rgba(23, 28, 40, 0.92)";
        fxCtx.strokeStyle = "rgba(251, 191, 36, 0.78)";
        fxCtx.lineWidth = 1.2;
        fxCtx.beginPath();
        if (fxCtx.roundRect) fxCtx.roundRect(rg.x - pw / 2, ly - ph / 2, pw, ph, 14);
        else fxCtx.rect(rg.x - pw / 2, ly - ph / 2, pw, ph);
        fxCtx.fill();
        fxCtx.stroke();
        fxCtx.fillStyle = "#fde68a";
        fxCtx.textAlign = "center";
        fxCtx.textBaseline = "middle";
        fxCtx.fillText(rg.label, rg.x, ly + 0.5);
      }
      fxCtx.restore();
    }

    for (let i = fxParticles.length - 1; i >= 0; i--) {
      const p = fxParticles[i]; p.x += p.vx; p.y += p.vy; p.vy += 0.085; p.life -= p.decay;
      if (p.life <= 0) { fxParticles.splice(i, 1); continue; }
      const sz = p.size * (0.4 + p.life * 0.6);
      fxCtx.save();
      fxCtx.globalAlpha = Math.max(0, p.life);
      fxCtx.fillStyle = p.color;
      if (p.diamond) {
        fxCtx.translate(p.x, p.y);
        fxCtx.rotate(Math.PI / 4);
        fxCtx.fillRect(-sz, -sz, sz * 2, sz * 2);
      } else {
        fxCtx.beginPath();
        fxCtx.arc(p.x, p.y, sz, 0, Math.PI * 2);
        fxCtx.fill();
      }
      fxCtx.restore();
    }

    if (fxParticles.length > 0 || fxRings.length > 0 || fxBeams.length > 0) fxRaf = requestAnimationFrame(renderFxFrame);
    else fxRaf = null;
  }

  function drawStarfield() {
    const c = $("starCanvas"); if (!c) return;
    const dpr = window.devicePixelRatio || 1;
    c.width = Math.round(window.innerWidth * dpr);
    c.height = Math.round(window.innerHeight * dpr);
    const ctx = c.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);
    if (document.documentElement.getAttribute("data-theme") === "light" || document.documentElement.getAttribute("data-fx") === "lite") return;
    const count = Math.min(85, Math.max(36, Math.floor((window.innerWidth * window.innerHeight) / 18000)));
    for (let i = 0; i < count; i++) {
      const x = (Math.sin(i * 93.7 + 1.3) * 0.5 + 0.5) * window.innerWidth;
      const y = (Math.cos(i * 47.9 + 2.1) * 0.5 + 0.5) * window.innerHeight;
      ctx.fillStyle = "rgba(255, 255, 255, " + (0.1 + (i % 5) * 0.065).toFixed(2) + ")";
      ctx.beginPath();
      ctx.arc(x, y, i % 4 === 0 ? 1.35 : 0.8, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  // ========= 渲染模块 =========
  function renderLampRing(st) {
    const svg = $("lampRingSvg"); if (!svg || !st) return;
    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    const cx = 64, cy = 64, r = 53, count = Number(st.current_lamps || 0);
    let html = '<circle cx="64" cy="64" r="53" fill="none" stroke="rgba(245,158,11,0.09)" stroke-width="10"/>';
    for (let i = 0; i < 30; i++) {
      const angle = (-90 + i * 12) * Math.PI / 180;
      const x = (cx + Math.cos(angle) * r).toFixed(1), y = (cy + Math.sin(angle) * r).toFixed(1);
      const isLit = i < count, isTip = i === count - 1;
      const fill = isLit ? (isTip ? "#fde047" : "#f59e0b") : (isLight ? "#d6dce6" : "rgba(255,255,255,0.14)");
      const glow = isLit ? ' filter="drop-shadow(0 0 ' + (isTip ? "6" : "3") + 'px rgba(245,158,11,0.8))"' : "";
      html += '<circle cx="' + x + '" cy="' + y + '" r="' + (isTip ? "4.3" : "3.4") + '" fill="' + fill + '"' + glow + "/>";
    }
    svg.innerHTML = html;
    const bulb = $("centerBulbSvg");
    if (bulb) {
      bulb.classList.toggle("lit", Boolean(st.is_checked_on_date));
      bulb.classList.toggle("dim", !st.is_checked_on_date);
    }
  }

  function renderHabitAndCharge(s) {
    const st = s.lamp_stats, isToday = currentDate === localDateKey();
    renderLampRing(st);
    const numEl = $("lblRingCount");
    if (numEl.textContent !== String(st.current_lamps)) { numEl.textContent = String(st.current_lamps); popElement(numEl); }
    $("lblHabitName").textContent = s.habit_name || "习惯打卡";
    $("lblRoundBadge").textContent = "第 " + st.round_index + " 轮";
    $("lblBaseDays").textContent = String(st.base_checkins);
    $("lblBonusLamps").textContent = String(st.bonus_lamps);
    $("lblSunCount").textContent = String(st.sun_count);
    $("lblMoonCount").textContent = String(st.current_moons);

    const btn = $("btnMainCheckin");
    btn.classList.toggle("checked", Boolean(st.is_checked_on_date));
    btn.innerHTML = st.is_checked_on_date
      ? ("<span>✓</span><span>" + (isToday ? "今日已点亮" : "该日已点亮") + "</span>")
      : ("<span>💡</span><span>" + (isToday ? "点亮今日之灯" : "补亮该日之灯") + "</span>");

    const segs = $("chargeBar").children;
    for (let i = 0; i < segs.length; i++) segs[i].classList.toggle("lit", i < st.micro_remainder);
    $("lblMicroRem").textContent = st.micro_remainder + "/5";
    $("lblMicroToday").textContent = (isToday ? "今日 " : "当日 ") + st.date_micro_count + " 次";

    const listEl = $("microList"), items = st.date_micro_items || [];
    $("btnToggleMicroList").textContent = items.length ? ("查看记录 (" + items.length + ") " + (showMicroList ? "▴" : "▾")) : "跨天满 5 次自动飞光 +1 灯";
    listEl.classList.toggle("hidden", !showMicroList || !items.length);
    listEl.innerHTML = items.length ? items.slice().reverse().map((m) =>
      '<li class="micro-item"><span class="micro-time editable-time" data-edit-micro-time="' + escapeHtml(m.client_id) + '" title="点击修改时间">' + escapeHtml(m.time_str || "--:--") + '</span><span class="micro-text editable-text" data-edit-micro="' + escapeHtml(m.client_id) + '" data-raw="' + escapeHtml(m.note || "") + '" title="点击修改备注">' + escapeHtml(m.note || "完成 1 次充能 ⚡") + '</span><button class="row-del-btn" data-del-micro="' + escapeHtml(m.client_id) + '" title="撤销">×</button></li>'
    ).join("") : "";
  }

  function renderCalendar(meta) {
    if (!meta) return;
    const parts = meta.month.split("-").map(Number), y = parts[0], m = parts[1];
    $("lblCalMonth").textContent = y + "年" + m + "月";
    const first = new Date(y, m - 1, 1), startOffset = (first.getDay() + 6) % 7;
    const startDate = new Date(y, m - 1, 1 - startOffset);
    const todayKey = localDateKey();
    const checkedSet = new Set(meta.checked_dates || []);
    const recordedSet = new Set(meta.recorded_dates || []);
    const focusMap = meta.focus_map || {};
    let html = "";
    for (let i = 0; i < 42; i++) {
      const d = new Date(startDate.getFullYear(), startDate.getMonth(), startDate.getDate() + i);
      const key = localDateKey(d), inMonth = d.getMonth() === m - 1, mins = Number(focusMap[key] || 0);
      const heat = mins >= 180 ? " heat-3" : mins >= 50 ? " heat-2" : mins > 0 ? " heat-1" : "";
      const cls = "cal-day" + (inMonth ? "" : " other-month") + heat + (key === todayKey ? " today" : "") + (key === currentDate ? " selected" : "") + (checkedSet.has(key) ? " checked" : "") + (recordedSet.has(key) ? " recorded" : "");
      const tip = key + (checkedSet.has(key) ? " · 已点灯" : "") + (mins > 0 ? " · 专注 " + formatDuration(mins) : "");
      html += '<button class="' + cls + '" data-cal-day="' + key + '" title="' + escapeHtml(tip) + '"><span>' + d.getDate() + '</span><span class="cal-dot"></span></button>';
    }
    $("calGrid").innerHTML = html;
  }

  function renderFocusStats(s) {
    const dayMins = Number(s.record && s.record.focus_minutes || 0);
    const summary = s.focus_summary || { today_minutes: dayMins, week_minutes: dayMins, total_minutes: dayMins };
    const shownMins = focusPeriod === "week" ? summary.week_minutes : focusPeriod === "total" ? summary.total_minutes : dayMins;
    const info = cosmicInfo(dayMins);
    applyCosmicAtmosphere(dayMins);

    if (lastCosmicLevel !== null && info.cur.level > lastCosmicLevel) {
      spawnBurstOnEl($("btnCosmicModal"), "✨ 解锁「" + info.cur.name + "」Lv." + info.cur.level, true);
      showToast("🌌 专注突破！解锁宇宙等级「" + info.cur.name + "」");
    }
    lastCosmicLevel = info.cur.level;

    const durEl = $("lblFocusDuration"), nextDur = formatDuration(shownMins);
    if (durEl.textContent !== nextDur) { durEl.textContent = nextDur; popElement(durEl); }
    $("btnCosmicModal").textContent = info.cur.name + " Lv." + info.cur.level + " ▸";
    const fill = $("focusProgressFill");
    fill.style.width = info.pct + "%";
    fill.style.background = "linear-gradient(90deg, " + info.cur.ink + ", #fbbf24)";
    $("lblFocusNext").textContent = info.next
      ? ("当日再专注 " + Math.max(1, info.next.min - dayMins) + " 分钟解锁「" + info.next.name + "」")
      : "已抵达最高宇宙境界「多元宇宙」✨";

    $("cosmicTrack").innerHTML = COSMIC_TIERS.slice(1).map((tier) => {
      const unlocked = dayMins >= tier.min, isCur = tier.level === info.cur.level;
      const cls = "cosmic-tile" + (isCur ? " current" : unlocked ? "" : " locked");
      const tip = "Lv." + tier.level + " " + tier.name + " · " + formatDuration(tier.min) + "+ (" + (isCur ? "当前" : unlocked ? "已解锁" : "未解锁") + ")";
      return '<button class="' + cls + '" data-open-cosmic="1" style="--tile-ink:' + tier.ink + ';" title="' + escapeHtml(tip) + '">' + cosmicSvg(tier.level, 20) + "</button>";
    }).join("");

    const zenHint = $("lblZenLevelHint");
    if (zenHint) {
      zenHint.textContent = info.next
        ? (info.cur.name + " Lv." + info.cur.level + " · 距「" + info.next.name + "」还差 " + Math.max(1, info.next.min - dayMins) + "m")
        : "💫 多元宇宙 Lv.8 · 保持心流";
    }
  }

  function openCosmicModal() {
    const dayMins = Number(stateCache && stateCache.record && stateCache.record.focus_minutes || 0);
    const cur = cosmicInfo(dayMins).cur;
    $("cosmicTierList").innerHTML = COSMIC_TIERS.slice(1).map((tier) => {
      const unlocked = dayMins >= tier.min, isCur = tier.level === cur.level;
      const statusText = isCur ? "当前" : unlocked ? "已解锁" : "未解锁";
      const statusColor = isCur ? "var(--amber-bright)" : unlocked ? "var(--green)" : "var(--muted)";
      return '<div class="tier-row' + (isCur ? " current" : "") + '"><div style="width:28px;height:28px;display:flex;align-items:center;justify-content:center;border-radius:8px;background:var(--chip);">' + cosmicSvg(tier.level, 22) + '</div><span class="tier-name" style="color:' + (unlocked ? tier.ink : "var(--sub)") + ';">Lv.' + tier.level + " " + tier.name + '</span><span class="tier-req">' + formatDuration(tier.min) + '</span><span class="tier-status" style="color:' + statusColor + ';">' + statusText + "</span></div>";
    }).join("");
    $("cosmicModal").classList.remove("hidden");
  }

  function resolveQuickTarget(rec) {
    const allPlans = [].concat((rec.work_plans || []).map((p) => ({ kind: "work", plan: p })))
      .concat((rec.life_plans || []).map((p) => ({ kind: "life", plan: p })));
    const findById = (id) => allPlans.find((x) => x.plan.id === id) || null;
    if (overrideTarget === "") return { kind: "other", id: "", name: "其他进展" };
    if (overrideTarget) { const hit = findById(overrideTarget); if (hit) return { kind: hit.kind, id: hit.plan.id, name: hit.plan.text || "未命名计划" }; }
    const pinned = getActivePlanId();
    if (pinned) { const hit = findById(pinned); if (hit) return { kind: hit.kind, id: hit.plan.id, name: hit.plan.text || "未命名计划" }; }
    let recentHit = null, recentTs = "";
    allPlans.forEach((x) => { (x.plan.logs || []).forEach((l) => { if ((l.createdAt || "") > recentTs) { recentTs = l.createdAt || ""; recentHit = x; } }); });
    if (recentHit) return { kind: recentHit.kind, id: recentHit.plan.id, name: recentHit.plan.text || "未命名计划" };
    return { kind: "other", id: "", name: "其他进展" };
  }

  function renderPlanColumn(listEl, plans, kind) {
    const pinnedId = getActivePlanId();
    if (!plans.length) {
      listEl.innerHTML = '<p class="empty-hint">' + (kind === "work" ? "还没有工作计划，在下方输入回车即可添加。" : "还没有生活计划。") + "</p>";
      return;
    }
    listEl.innerHTML = plans.map((p) => {
      const logs = (p.logs || []).filter((l) => (l.content || "").trim() !== "");
      const isPinned = pinnedId === p.id;
      const isCollapsed = logs.length > 3 && collapsedPlans[p.id] === true;
      const showInline = inlineLogTarget && inlineLogTarget.kind === kind && inlineLogTarget.id === p.id;
      const logsHtml = (logs.length && !isCollapsed) ? '<div class="timeline">' + logs.map((l) =>
        '<div class="log-row"><span class="log-time editable-time" data-edit-plan-log-time="' + escapeHtml(kind) + ":" + escapeHtml(p.id) + ":" + escapeHtml(l.id) + '" title="点击修改时间">' + escapeHtml(l.time || "--:--") + '</span><span class="log-content editable-text" data-edit-plan-log="' + escapeHtml(kind) + ":" + escapeHtml(p.id) + ":" + escapeHtml(l.id) + '" title="点击修改进展文字">' + escapeHtml(l.content) + '</span><button class="row-del-btn" data-del-plan-log="' + escapeHtml(kind) + ":" + escapeHtml(p.id) + ":" + escapeHtml(l.id) + '" title="删除这条进展">×</button></div>'
      ).join("") + "</div>" : "";
      const inlineHtml = showInline ? '<div class="inline-log-form"><input class="input" data-inline-input="' + escapeHtml(kind) + ":" + escapeHtml(p.id) + '" type="text" placeholder="记录进展，回车保存..." maxlength="500" /><button class="btn-amber" style="height:32px;padding:0 10px;font-size:12px;" data-inline-submit="' + escapeHtml(kind) + ":" + escapeHtml(p.id) + '">保存</button></div>' : "";
      return '<div class="plan-group"><div class="plan-header' + (p.done ? " done" : "") + (isPinned ? " active" : "") + '"><div class="plan-left"><button class="chk-btn' + (p.done ? " done" : "") + '" data-toggle-plan="' + escapeHtml(kind) + ":" + escapeHtml(p.id) + '" title="标记完成">' + (p.done ? "✓" : "") + '</button><span class="plan-title editable-text" data-edit-plan="' + escapeHtml(kind) + ":" + escapeHtml(p.id) + '" title="点击修改计划文字">' + escapeHtml(p.text || "未命名计划") + '</span></div><div class="plan-tools">' + (logs.length > 3 ? '<button class="log-count-pill" data-fold-plan="' + escapeHtml(p.id) + '">' + (isCollapsed ? "▸ " : "▾ ") + logs.length + " 条</button>" : "") + '<button class="plan-tool-btn" data-edit-plan-btn="' + escapeHtml(kind) + ":" + escapeHtml(p.id) + '" title="修改计划名称">✎</button><button class="plan-tool-btn" data-open-inline="' + escapeHtml(kind) + ":" + escapeHtml(p.id) + '" title="追加进展">＋</button><button class="plan-tool-btn' + (isPinned ? " pinned" : "") + '" data-pin-plan="' + escapeHtml(p.id) + '" title="' + (isPinned ? "取消当前专注" : "设为当前专注") + '">🎯</button><button class="plan-tool-btn" data-del-plan="' + escapeHtml(kind) + ":" + escapeHtml(p.id) + '" title="删除计划（进展会保留到其他进展）">×</button></div></div>' + logsHtml + inlineHtml + "</div>";
    }).join("");
    if (inlineLogTarget && inlineLogTarget.kind === kind) {
      const inp = listEl.querySelector("[data-inline-input]");
      if (inp) setTimeout(() => inp.focus(), 10);
    }
  }

  function renderPlansAndProgress(s) {
    const rec = s.record || {};
    const workPlans = rec.work_plans || [];
    const lifePlans = rec.life_plans || [];
    const otherEntries = (rec.progress_entries || []).filter((e) => (e.text || "").trim() !== "");
    const workLogCnt = workPlans.reduce((acc, p) => acc + (p.logs ? p.logs.length : 0), 0);
    $("lblWorkMeta").textContent = workPlans.length + " 项 · " + workLogCnt + " 条进展";
    const lifeDone = lifePlans.filter((p) => p.done).length;
    $("lblLifeMeta").textContent = lifePlans.length ? (lifeDone + " / " + lifePlans.length + " 已完成") : "0 项";
    renderPlanColumn($("workPlansList"), workPlans, "work");
    renderPlanColumn($("lifePlansList"), lifePlans, "life");

    $("otherProgressBox").classList.toggle("hidden", otherEntries.length === 0);
    $("lblOtherCount").textContent = otherEntries.length + " 条";
    $("otherProgressList").innerHTML = otherEntries.map((e) =>
      '<div class="log-row"><span class="log-time editable-time" data-edit-other-time="' + escapeHtml(e.id || "") + '" title="点击修改时间">' + escapeHtml(e.time || "--:--") + '</span><span class="log-content editable-text" data-edit-other="' + escapeHtml(e.id || "") + '" title="点击修改进展文字">' + escapeHtml(e.text) + '</span><button class="row-del-btn" data-del-other="' + escapeHtml(e.id || "") + '" title="删除">×</button></div>'
    ).join("");

    const target = resolveQuickTarget(rec);
    $("btnTargetChip").textContent = (target.id ? "🎯 " : "📌 ") + target.name + " ▾";
    $("lblMobileQuickTarget").textContent = (target.id ? "🎯 " : "📌 ") + target.name;

    if (!reflectionDirty) {
      const sumEl = $("txtSummary"), tomEl = $("txtTomorrow");
      if (document.activeElement !== sumEl) sumEl.value = rec.summary || "";
      if (document.activeElement !== tomEl) tomEl.value = rec.tomorrow || "";
    }
    updateZenTaskLabel();
  }

  function updateZenTaskLabel() {
    const el = $("lblZenTask"); if (!el) return;
    if (!stateCache || !stateCache.record) { el.textContent = "🌌 自由心流专注"; return; }
    const target = resolveQuickTarget(stateCache.record);
    el.textContent = target.id ? ("🎯 正在专注：" + target.name) : "🌌 自由心流专注";
  }

  function renderTargetMenu() {
    const menu = $("targetMenu"); if (!stateCache || !stateCache.record) return;
    const rec = stateCache.record, curTarget = resolveQuickTarget(rec);
    let html = "";
    if ((rec.work_plans || []).length) {
      html += '<div class="target-menu-sec">工作计划</div>';
      rec.work_plans.forEach((p) => {
        const active = curTarget.id === p.id ? " active" : "";
        html += '<button class="target-menu-item' + active + '" data-choose-target="' + escapeHtml(p.id) + '"><span>' + escapeHtml(p.text || "未命名计划") + "</span>" + (active ? "<span>✓</span>" : "") + "</button>";
      });
    }
    if ((rec.life_plans || []).length) {
      html += '<div class="target-menu-sec">生活计划</div>';
      rec.life_plans.forEach((p) => {
        const active = curTarget.id === p.id ? " active" : "";
        html += '<button class="target-menu-item' + active + '" data-choose-target="' + escapeHtml(p.id) + '"><span>' + escapeHtml(p.text || "未命名计划") + "</span>" + (active ? "<span>✓</span>" : "") + "</button>";
      });
    }
    html += '<div class="target-menu-sec">计划外</div><button class="target-menu-item' + (!curTarget.id ? " active" : "") + '" data-choose-target=""><span>📌 其他进展</span>' + (!curTarget.id ? "<span>✓</span>" : "") + "</button>";
    menu.innerHTML = html;
  }

  function renderBacklog(s) {
    const items = s.backlog_items || [], active = items.filter((b) => !b.done), done = items.filter((b) => b.done);
    $("lblBacklogActive").textContent = active.length + " 项";
    $("btnToggleDoneBacklog").textContent = showCompletedBacklog ? ("隐藏已完成 (" + done.length + ")") : ("已完成 " + done.length);
    const visible = showCompletedBacklog ? active.concat(done) : active, list = $("backlogList");
    if (!visible.length) { list.innerHTML = '<li class="empty-hint">暂无待处理的长期工作。</li>'; return; }
    list.innerHTML = visible.map((b) =>
      '<li class="backlog-row' + (b.done ? " done" : "") + '"><button class="chk-btn' + (b.done ? " done" : "") + '" data-toggle-backlog="' + escapeHtml(b.client_id) + '" data-next-done="' + (b.done ? "0" : "1") + '">' + (b.done ? "✓" : "") + '</button><span class="backlog-text editable-text" data-edit-backlog="' + escapeHtml(b.client_id) + '" title="点击修改待办文字">' + escapeHtml(b.text) + '</span><button class="row-edit-btn" data-edit-backlog-btn="' + escapeHtml(b.client_id) + '" title="修改待办">✎</button><button class="row-del-btn" data-del-backlog="' + escapeHtml(b.client_id) + '" title="删除">×</button></li>'
    ).join("");
  }

  function renderState(s) {
    if (!s || s.date_key !== currentDate) return;
    stateCache = s;
    const d = parseLocalDate(currentDate), isToday = currentDate === localDateKey();
    $("lblDateMain").textContent = (d.getMonth() + 1) + "月" + d.getDate() + "日";
    $("lblDateSub").textContent = WEEKDAYS[d.getDay()] + (isToday ? " · 今天" : " · " + currentDate);
    $("btnToday").classList.toggle("hidden", isToday);
    renderHabitAndCharge(s);
    renderFocusStats(s);
    renderPlansAndProgress(s);
    renderBacklog(s);
    if (s.calendar_meta && s.calendar_meta.month === calendarMonth) renderCalendar(s.calendar_meta);
  }

  async function loadState(silent) {
    const seq = ++loadSeq;
    try {
      const data = await api("/api/state?date=" + encodeURIComponent(currentDate) + "&month=" + encodeURIComponent(calendarMonth));
      if (seq !== loadSeq || data.date_key !== currentDate) return;
      renderState(data);
    } catch (err) {
      if (!silent) showToast("加载失败：" + (err && err.message ? err.message : String(err)));
    }
  }

  async function loadCalendarOnly(monthKey) {
    calendarMonth = monthKey;
    try {
      const data = await api("/api/calendar?month=" + encodeURIComponent(monthKey));
      if (data.calendar_meta && calendarMonth === monthKey) renderCalendar(data.calendar_meta);
    } catch (err) {
      showToast("切换月份失败：" + (err && err.message ? err.message : String(err)));
    }
  }

  async function switchDate(nextDate) {
    if (nextDate === currentDate) return;
    await flushReflectionIfDirty();
    currentDate = nextDate;
    calendarMonth = nextDate.slice(0, 7);
    overrideTarget = null;
    inlineLogTarget = null;
    lastCosmicLevel = null;
    loadState();
  }

  // ========= 复盘防抖自动保存 =========
  async function flushReflectionIfDirty() {
    if (!reflectionDirty) return;
    clearTimeout(reflectionTimer);
    reflectionDirty = false;
    $("lblReflectStatus").textContent = "保存中…";
    try {
      const data = await api("/api/quick/reflection", {
        method: "POST",
        body: JSON.stringify({ date_key: currentDate, month: calendarMonth, summary: $("txtSummary").value, tomorrow: $("txtTomorrow").value })
      });
      if (data.date_key === currentDate) stateCache = data;
      $("lblReflectStatus").textContent = "● 已自动保存";
    } catch (err) {
      $("lblReflectStatus").textContent = "保存失败";
      showToast("复盘保存失败：" + (err && err.message ? err.message : String(err)));
    }
  }

  function scheduleReflectionSave() {
    reflectionDirty = true;
    $("lblReflectStatus").textContent = "编辑中…";
    clearTimeout(reflectionTimer);
    reflectionTimer = setTimeout(flushReflectionIfDirty, 900);
  }

  // ========= 番茄钟 =========
  function renderPomo() {
    const secs = Math.max(0, Math.ceil(pomo.remaining));
    const txt = String(Math.floor(secs / 60)).padStart(2, "0") + ":" + String(secs % 60).padStart(2, "0");
    $("pomoClock").textContent = txt;
    $("zenClock").textContent = txt;
    const frac = Math.min(1, Math.max(0, 1 - secs / Math.max(1, pomo.total)));
    $("pomoPct").textContent = Math.round(frac * 100) + "%";
    $("pomoRingArc").setAttribute("stroke-dashoffset", (169.65 * (1 - frac)).toFixed(1));
    $("zenRingArc").setAttribute("stroke-dashoffset", (666 * (1 - frac)).toFixed(1));
    const actionNoun = pomo.mode === "focus" ? "专注" : "休息";
    $("btnPomoStart").textContent = pomo.running ? ("⏸ 暂停" + actionNoun) : (secs < pomo.total ? ("▶ 继续" + actionNoun) : ("▶ 开始" + actionNoun));
    $("btnZenStart").textContent = pomo.running ? "⏸ 暂停心流" : (secs < pomo.total ? "▶ 继续心流" : "▶ 开始心流");
    document.title = pomo.running ? (txt + " · LightFlow") : "LightFlow";
  }

  async function onPomoComplete() {
    pomo.running = false;
    clearInterval(pomo.timer);
    playChime();
    if (pomo.mode === "focus") {
      const gainedMins = Math.max(1, Math.round(pomo.total / 60));
      showToast("🎉 专注完成！已自动记入 +" + gainedMins + " 分钟");
      spawnBurstOnEl($("btnPomoStart"), "🎉 专注 +" + gainedMins + "m", true);
      try {
        renderState(await api("/api/quick/focus", {
          method: "POST",
          body: JSON.stringify({ date_key: currentDate, month: calendarMonth, delta: gainedMins })
        }));
      } catch (err) { showToast("入账失败：" + err); }
      setPomoMode("short");
    } else {
      showToast("☕ 休息结束，开始下一轮专注");
      setPomoMode("focus");
    }
  }

  function tickPomo() {
    if (!pomo.running) return;
    const rem = Math.max(0, (pomo.endAt - Date.now()) / 1000);
    pomo.remaining = rem;
    renderPomo();
    if (rem <= 0) onPomoComplete();
  }

  function togglePomo() {
    if (pomo.running) {
      pomo.running = false;
      clearInterval(pomo.timer);
      pomo.remaining = Math.max(0, (pomo.endAt - Date.now()) / 1000);
    } else {
      if (pomo.remaining <= 0) pomo.remaining = pomo.total;
      pomo.running = true;
      pomo.endAt = Date.now() + pomo.remaining * 1000;
      clearInterval(pomo.timer);
      pomo.timer = setInterval(tickPomo, 250);
    }
    renderPomo();
  }

  function setPomoMode(mode) {
    pomo.running = false;
    clearInterval(pomo.timer);
    pomo.mode = mode;
    pomo.total = pomo.durations[mode] || 1500;
    pomo.remaining = pomo.total;
    document.querySelectorAll("[data-pomo-mode]").forEach((btn) => btn.classList.toggle("active", btn.getAttribute("data-pomo-mode") === mode));
    renderPomo();
  }

  // ========= 业务操作 =========
  async function handleMainCheckin(triggerEl) {
    refreshTodayIfNeeded();
    const btn = $("btnMainCheckin");
    btn.disabled = true;
    const prevMoons = stateCache ? stateCache.lamp_stats.current_moons : 0;
    const prevSuns = stateCache ? stateCache.lamp_stats.sun_count : 0;
    try {
      const data = await api("/api/quick/checkin", {
        method: "POST",
        body: JSON.stringify({ date_key: currentDate, month: calendarMonth })
      });
      renderState(data);
      const st = data.lamp_stats;
      if (st.is_checked_on_date) {
        if (st.sun_count > prevSuns) {
          spawnBurstOnEl($("lampRingWrap"), "☀️ 三月聚阳 · 解锁永久太阳！", true);
          showToast("☀️ 集齐 30 盏灯，合成 1 颗永久太阳！");
        } else if (st.current_moons > prevMoons) {
          spawnBurstOnEl($("lampRingWrap"), "🌙 点亮满 10 盏 · 升起弯月！", true);
          showToast("🌙 达成 10 盏灯，获得 1 个月亮！");
        } else {
          spawnBurstOnEl(triggerEl || $("lampRingWrap"), "💡 今日之灯已点亮", false);
          showToast("已点亮一盏灯 💡");
        }
      } else {
        showToast("已取消该日打卡");
      }
    } catch (err) {
      showToast("打卡失败：" + err);
    } finally {
      btn.disabled = false;
    }
  }

  async function handleMicroCharge(sourceEl, noteInputEl) {
    const prevBonus = stateCache ? stateCache.lamp_stats.bonus_lamps : 0;
    const prevSuns = stateCache ? stateCache.lamp_stats.sun_count : 0;
    const note = noteInputEl ? noteInputEl.value.trim() : "";
    try {
      const res = await api("/api/quick/micro", {
        method: "POST",
        body: JSON.stringify({ date_key: currentDate, month: calendarMonth, time_str: localTimeStr(), note })
      });
      if (noteInputEl) noteInputEl.value = "";
      const nextSt = res.state.lamp_stats;
      if (nextSt.bonus_lamps > prevBonus) {
        const segs = $("chargeBar").children;
        for (let i = 0; i < segs.length; i++) segs[i].classList.add("lit");
        spawnEnergyBeam(sourceEl || $("btnMicroAdd"), $("lampRingWrap"), () => {
          renderState(res.state);
          if (nextSt.sun_count > prevSuns) showToast("☀️ 满格飞光触发 30 盏灯成就，解锁 1 颗太阳！");
        });
        showToast("🎉 充能满 5 次，飞光点亮 +1 奖励灯！");
      } else {
        renderState(res.state);
        spawnBurstOnEl(sourceEl || $("btnMicroAdd"), "+1 ⚡ (" + nextSt.micro_remainder + "/5)", false);
        showToast("⚡ 充能 +1 (" + nextSt.micro_remainder + "/5)");
      }
    } catch (err) {
      showToast("充能失败：" + err);
    }
  }

  async function submitQuickLog(inputEl) {
    const text = inputEl.value.trim();
    if (!text || !stateCache) return;
    const target = resolveQuickTarget(stateCache.record || {});
    try {
      const data = target.id
        ? await api("/api/quick/plans", {
            method: "POST",
            body: JSON.stringify({ date_key: currentDate, month: calendarMonth, action: "add_log", kind: target.kind, plan_id: target.id, time: localTimeStr(), text })
          })
        : await api("/api/quick/progress", {
            method: "POST",
            body: JSON.stringify({ date_key: currentDate, month: calendarMonth, time: localTimeStr(), text })
          });
      inputEl.value = "";
      renderState(data);
      showToast("已记入「" + target.name + "」");
    } catch (err) {
      showToast("记录失败：" + err);
    }
  }

  async function addPlan(kind, inputEl) {
    const text = inputEl.value.trim();
    if (!text) return;
    try {
      renderState(await api("/api/quick/plans", {
        method: "POST",
        body: JSON.stringify({ date_key: currentDate, month: calendarMonth, action: "add_plan", kind, text })
      }));
      inputEl.value = "";
    } catch (err) { showToast("添加失败：" + err); }
  }

  async function submitBacklog() {
    const inp = $("backlogInput"), text = inp.value.trim();
    if (!text) return;
    try {
      renderState(await api("/api/quick/backlog", {
        method: "POST",
        body: JSON.stringify({ text, date_key: currentDate, month: calendarMonth })
      }));
      inp.value = "";
      showToast("已添加到长期待办");
    } catch (err) { showToast("添加失败：" + err); }
  }

  // ========= 桌面专属弹窗：云同步设置 / 修改习惯名 / 导出 TXT =========
  async function loadDesktopSettings() {
    if (!hasTauri()) { updateIdleSyncBadge(); return; }
    try {
      desktopSettings = await invokeTauri("get_desktop_settings");
    } catch (_) {}
    updateIdleSyncBadge();
  }

  function openSyncModal() {
    $("inpSyncUrl").value = desktopSettings.sync_url || "";
    $("inpSyncToken").value = desktopSettings.sync_token || "";
    $("chkSyncAuto").checked = Boolean(desktopSettings.sync_auto);
    $("chkCloseToTray").checked = desktopSettings.close_to_tray !== false;
    $("lblSyncTestMsg").textContent = desktopSettings.last_sync_at ? ("上次同步：" + desktopSettings.last_sync_at) : "";
    $("syncModal").classList.remove("hidden");
  }

  function openHabitModal() {
    $("inpHabitName").value = (stateCache && stateCache.habit_name) || "";
    $("habitModal").classList.remove("hidden");
    setTimeout(() => $("inpHabitName").focus(), 20);
  }

  async function openExportModal() {
    try {
      const txt = await invokeTauri("export_records_txt");
      $("txtExportPreview").value = txt;
      $("exportModal").classList.remove("hidden");
    } catch (err) {
      showToast("导出失败：" + err);
    }
  }

  function refreshTodayIfNeeded() {
    const today = localDateKey();
    if (today === lastToday) return;
    if (currentDate === lastToday) { currentDate = today; calendarMonth = today.slice(0, 7); }
    lastToday = today;
    loadState(true);
  }

  setInterval(refreshTodayIfNeeded, 15000);
  setInterval(() => {
    if (!document.hidden && desktopSettings.sync_auto && desktopSettings.sync_url.trim() && !reflectionDirty && !document.querySelector(".inline-edit-input")) {
      runCloudSync(true);
    }
  }, 30000);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) {
      refreshTodayIfNeeded();
      if (pomo.running) tickPomo();
    }
  });

  // ========= 绑定交互 =========
  ["btnThemeRail", "btnThemeTop"].forEach((id) => {
    const el = $(id);
    if (el) el.addEventListener("click", () => applyTheme(document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light"));
  });
  $("btnFxToggle").addEventListener("click", () => {
    const cur = document.documentElement.getAttribute("data-fx");
    applyFxMode(cur === "lite" ? "full" : "lite");
    showToast(cur === "lite" ? "已开启流光特效 ✨" : "已切换为极简省电模式 ⚡");
  });

  $("btnPrevDay").addEventListener("click", () => switchDate(shiftDate(currentDate, -1)));
  $("btnNextDay").addEventListener("click", () => switchDate(shiftDate(currentDate, 1)));
  $("btnToday").addEventListener("click", () => switchDate(localDateKey()));
  $("btnCalPrev").addEventListener("click", () => loadCalendarOnly(shiftMonth(calendarMonth, -1)));
  $("btnCalNext").addEventListener("click", () => loadCalendarOnly(shiftMonth(calendarMonth, 1)));

  $("btnSyncStatus").addEventListener("click", async () => {
    await flushReflectionIfDirty();
    if (desktopSettings.sync_url && desktopSettings.sync_url.trim()) {
      await runCloudSync(false);
    } else {
      openSyncModal();
    }
  });
  $("btnSyncSettings").addEventListener("click", openSyncModal);
  $("btnCloseSyncModal").addEventListener("click", () => $("syncModal").classList.add("hidden"));
  $("syncModal").addEventListener("click", (e) => { if (e.target === $("syncModal")) $("syncModal").classList.add("hidden"); });

  $("btnTestSync").addEventListener("click", async () => {
    const url = $("inpSyncUrl").value.trim(), token = $("inpSyncToken").value.trim();
    $("lblSyncTestMsg").textContent = "正在连接测试…";
    try {
      const res = await invokeTauri("test_sync_connection", { url, token });
      $("lblSyncTestMsg").textContent = "✓ 连接成功！云端习惯：" + (res.habit_name || "已就绪");
    } catch (err) {
      $("lblSyncTestMsg").textContent = "× 连接失败：" + err;
    }
  });

  $("btnSaveAndSync").addEventListener("click", async () => {
    const next = {
      sync_url: $("inpSyncUrl").value.trim(),
      sync_token: $("inpSyncToken").value.trim(),
      sync_auto: $("chkSyncAuto").checked,
      last_sync_at: desktopSettings.last_sync_at || "",
      close_to_tray: $("chkCloseToTray").checked
    };
    try {
      desktopSettings = await invokeTauri("save_desktop_settings", { settings: next });
      updateIdleSyncBadge();
      $("syncModal").classList.add("hidden");
      if (desktopSettings.sync_url) {
        await runCloudSync(false);
      } else {
        showToast("已保存本地桌面设置");
      }
    } catch (err) {
      $("lblSyncTestMsg").textContent = "保存失败：" + err;
    }
  });

  $("btnRenameHabit").addEventListener("click", openHabitModal);
  $("btnCloseHabitModal").addEventListener("click", () => $("habitModal").classList.add("hidden"));
  $("btnCancelHabit").addEventListener("click", () => $("habitModal").classList.add("hidden"));
  $("habitModal").addEventListener("click", (e) => { if (e.target === $("habitModal")) $("habitModal").classList.add("hidden"); });
  $("btnSaveHabit").addEventListener("click", async () => {
    const name = $("inpHabitName").value.trim();
    if (!name) return;
    try {
      const data = await invokeTauri("rename_habit", { newName: name, dateKey: currentDate, month: calendarMonth });
      renderState(data);
      $("habitModal").classList.add("hidden");
      showToast("已修改习惯名称 ✓");
      if (desktopSettings.sync_auto && desktopSettings.sync_url.trim()) scheduleAutoSync();
    } catch (err) { showToast("修改失败：" + err); }
  });
  $("inpHabitName").addEventListener("keydown", (e) => { if (isCommitEnter(e)) $("btnSaveHabit").click(); });

  $("btnExportTxt").addEventListener("click", openExportModal);
  $("btnCloseExportModal").addEventListener("click", () => $("exportModal").classList.add("hidden"));
  $("exportModal").addEventListener("click", (e) => { if (e.target === $("exportModal")) $("exportModal").classList.add("hidden"); });
  $("btnCopyExport").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText($("txtExportPreview").value);
      showToast("已复制到剪贴板 ✓");
    } catch (_) {
      $("txtExportPreview").select();
      document.execCommand("copy");
      showToast("已复制 ✓");
    }
  });
  $("btnDownloadExport").addEventListener("click", () => {
    const blob = new Blob([$("txtExportPreview").value], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "LightFlow-导出-" + localDateKey() + ".txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    showToast("已开始下载 TXT 文件");
  });

  $("btnMainCheckin").addEventListener("click", (e) => handleMainCheckin(e.currentTarget));
  $("lampRingWrap").addEventListener("click", (e) => handleMainCheckin(e.currentTarget));
  $("btnMicroAdd").addEventListener("click", (e) => handleMicroCharge(e.currentTarget, $("microNote")));
  $("microNote").addEventListener("keydown", (e) => { if (isCommitEnter(e)) handleMicroCharge($("btnMicroAdd"), $("microNote")); });
  $("btnToggleMicroList").addEventListener("click", () => { showMicroList = !showMicroList; if (stateCache) renderHabitAndCharge(stateCache); });

  $("btnPomoStart").addEventListener("click", togglePomo);
  $("btnZenStart").addEventListener("click", togglePomo);
  $("btnPomoReset").addEventListener("click", () => setPomoMode(pomo.mode));
  document.querySelectorAll("[data-pomo-mode]").forEach((btn) => btn.addEventListener("click", () => setPomoMode(btn.getAttribute("data-pomo-mode"))));
  $("btnOpenZen").addEventListener("click", () => { updateZenTaskLabel(); $("zenOverlay").classList.remove("hidden"); });
  $("btnZenExit").addEventListener("click", () => $("zenOverlay").classList.add("hidden"));
  $("btnZenCharge").addEventListener("click", (e) => handleMicroCharge(e.currentTarget, null));
  $("btnZenSound").addEventListener("click", () => {
    pomo.soundEnabled = !pomo.soundEnabled;
    localStorage.setItem(SOUND_KEY, pomo.soundEnabled ? "on" : "off");
    $("btnZenSound").textContent = pomo.soundEnabled ? "🔔 提示音：开" : "🔕 提示音：静音";
    if (pomo.soundEnabled) playChime();
  });

  document.querySelectorAll("[data-focus-period]").forEach((btn) => btn.addEventListener("click", () => {
    focusPeriod = btn.getAttribute("data-focus-period");
    document.querySelectorAll("[data-focus-period]").forEach((b) => b.classList.toggle("active", b === btn));
    if (stateCache) renderFocusStats(stateCache);
  }));
  $("btnCosmicModal").addEventListener("click", openCosmicModal);
  $("btnCloseCosmicModal").addEventListener("click", () => $("cosmicModal").classList.add("hidden"));
  $("cosmicModal").addEventListener("click", (e) => { if (e.target === $("cosmicModal")) $("cosmicModal").classList.add("hidden"); });

  $("workPlanInput").addEventListener("keydown", (e) => { if (isCommitEnter(e)) addPlan("work", e.target); });
  $("lifePlanInput").addEventListener("keydown", (e) => { if (isCommitEnter(e)) addPlan("life", e.target); });
  $("btnQuickLogSend").addEventListener("click", () => submitQuickLog($("quickLogInput")));
  $("quickLogInput").addEventListener("keydown", (e) => { if (isCommitEnter(e)) submitQuickLog(e.target); });
  $("quickLogInput").addEventListener("input", (e) => {
    const v = e.target.value;
    if (v.endsWith("#") || v.endsWith("＃")) {
      e.target.value = v.slice(0, -1);
      renderTargetMenu();
      $("targetMenu").classList.remove("hidden");
    }
  });
  $("btnTargetChip").addEventListener("click", (e) => {
    e.stopPropagation();
    const menu = $("targetMenu");
    if (menu.classList.contains("hidden")) { renderTargetMenu(); menu.classList.remove("hidden"); }
    else menu.classList.add("hidden");
  });
  $("btnMobileQuickSend").addEventListener("click", () => submitQuickLog($("mobileQuickInput")));
  $("mobileQuickInput").addEventListener("keydown", (e) => { if (isCommitEnter(e)) submitQuickLog(e.target); });

  $("txtSummary").addEventListener("input", scheduleReflectionSave);
  $("txtTomorrow").addEventListener("input", scheduleReflectionSave);
  $("backlogInput").addEventListener("keydown", (e) => { if (isCommitEnter(e)) submitBacklog(); });
  $("btnToggleDoneBacklog").addEventListener("click", () => { showCompletedBacklog = !showCompletedBacklog; if (stateCache) renderBacklog(stateCache); });

  document.querySelectorAll("[data-mtab-btn]").forEach((btn) => btn.addEventListener("click", () => {
    const tab = btn.getAttribute("data-mtab-btn");
    document.body.setAttribute("data-mtab", tab);
    document.querySelectorAll("[data-mtab-btn]").forEach((b) => b.classList.toggle("active", b === btn));
    window.scrollTo({ top: 0, behavior: "smooth" });
  }));

  document.addEventListener("click", async (e) => {
    if (!e.target.closest("#targetMenu") && !e.target.closest("#btnTargetChip")) $("targetMenu").classList.add("hidden");
    const calBtn = e.target.closest("[data-cal-day]"); if (calBtn) { switchDate(calBtn.getAttribute("data-cal-day")); return; }
    if (e.target.closest("[data-open-cosmic]")) { openCosmicModal(); return; }
    const focusBtn = e.target.closest("[data-focus-delta]");
    if (focusBtn) {
      const delta = Number(focusBtn.getAttribute("data-focus-delta"));
      try { renderState(await api("/api/quick/focus", { method: "POST", body: JSON.stringify({ date_key: currentDate, month: calendarMonth, delta }) })); showToast((delta > 0 ? "+" : "") + delta + " 分钟专注"); } catch (err) { showToast("失败：" + err); }
      return;
    }
    const editPlanBtn = e.target.closest("[data-edit-plan-btn]");
    if (editPlanBtn) {
      const header = editPlanBtn.closest(".plan-header");
      const titleEl = header && header.querySelector("[data-edit-plan]");
      if (titleEl) {
        const p = titleEl.getAttribute("data-edit-plan").split(":");
        startInlineEdit(titleEl, {
          initialValue: titleEl.textContent,
          maxLength: 240,
          placeholder: "输入计划标题",
          onSave: async (text) => {
            renderState(await api("/api/quick/plans", {
              method: "POST",
              body: JSON.stringify({ date_key: currentDate, month: calendarMonth, action: "rename_plan", kind: p[0], plan_id: p[1], text })
            }));
            showToast("已更新计划 ✓");
          }
        });
      }
      return;
    }
    const editPlan = e.target.closest("[data-edit-plan]");
    if (editPlan) {
      if (hasTextSelectionInside(editPlan)) return;
      const p = editPlan.getAttribute("data-edit-plan").split(":");
      startInlineEdit(editPlan, {
        initialValue: editPlan.textContent,
        maxLength: 240,
        placeholder: "输入计划标题",
        onSave: async (text) => {
          renderState(await api("/api/quick/plans", {
            method: "POST",
            body: JSON.stringify({ date_key: currentDate, month: calendarMonth, action: "rename_plan", kind: p[0], plan_id: p[1], text })
          }));
          showToast("已更新计划 ✓");
        }
      });
      return;
    }
    const editPlanLog = e.target.closest("[data-edit-plan-log]");
    if (editPlanLog) {
      if (hasTextSelectionInside(editPlanLog)) return;
      const p = editPlanLog.getAttribute("data-edit-plan-log").split(":");
      startInlineEdit(editPlanLog, {
        initialValue: editPlanLog.textContent,
        maxLength: 600,
        placeholder: "输入进展内容",
        onSave: async (text) => {
          renderState(await api("/api/quick/plans", {
            method: "POST",
            body: JSON.stringify({ date_key: currentDate, month: calendarMonth, action: "edit_log", kind: p[0], plan_id: p[1], log_id: p[2], text })
          }));
          showToast("已更新进展 ✓");
        }
      });
      return;
    }
    const editPlanLogTime = e.target.closest("[data-edit-plan-log-time]");
    if (editPlanLogTime) {
      const p = editPlanLogTime.getAttribute("data-edit-plan-log-time").split(":");
      startInlineEdit(editPlanLogTime, {
        initialValue: editPlanLogTime.textContent === "--:--" ? localTimeStr() : editPlanLogTime.textContent,
        maxLength: 5,
        isTime: true,
        onSave: async (time) => {
          renderState(await api("/api/quick/plans", {
            method: "POST",
            body: JSON.stringify({ date_key: currentDate, month: calendarMonth, action: "edit_log", kind: p[0], plan_id: p[1], log_id: p[2], time })
          }));
          showToast("已更新时间 ✓");
        }
      });
      return;
    }
    const editOther = e.target.closest("[data-edit-other]");
    if (editOther) {
      if (hasTextSelectionInside(editOther)) return;
      const eid = editOther.getAttribute("data-edit-other");
      if (!eid) return;
      startInlineEdit(editOther, {
        initialValue: editOther.textContent,
        maxLength: 600,
        placeholder: "输入进展内容",
        onSave: async (text) => {
          renderState(await api("/api/quick/progress/" + encodeURIComponent(eid) + "?date=" + encodeURIComponent(currentDate) + "&month=" + encodeURIComponent(calendarMonth), {
            method: "PATCH",
            body: JSON.stringify({ text })
          }));
          showToast("已更新进展 ✓");
        }
      });
      return;
    }
    const editOtherTime = e.target.closest("[data-edit-other-time]");
    if (editOtherTime) {
      const eid = editOtherTime.getAttribute("data-edit-other-time");
      if (!eid) return;
      startInlineEdit(editOtherTime, {
        initialValue: editOtherTime.textContent === "--:--" ? localTimeStr() : editOtherTime.textContent,
        maxLength: 5,
        isTime: true,
        onSave: async (time) => {
          renderState(await api("/api/quick/progress/" + encodeURIComponent(eid) + "?date=" + encodeURIComponent(currentDate) + "&month=" + encodeURIComponent(calendarMonth), {
            method: "PATCH",
            body: JSON.stringify({ time })
          }));
          showToast("已更新时间 ✓");
        }
      });
      return;
    }
    const editBlBtn = e.target.closest("[data-edit-backlog-btn]");
    if (editBlBtn) {
      const row = editBlBtn.closest(".backlog-row");
      const textEl = row && row.querySelector("[data-edit-backlog]");
      if (textEl) {
        const cid = textEl.getAttribute("data-edit-backlog");
        startInlineEdit(textEl, {
          initialValue: textEl.textContent,
          maxLength: 200,
          placeholder: "输入待办内容",
          onSave: async (text) => {
            renderState(await api("/api/quick/backlog/" + encodeURIComponent(cid) + "?date=" + encodeURIComponent(currentDate) + "&month=" + encodeURIComponent(calendarMonth), {
              method: "PATCH",
              body: JSON.stringify({ text })
            }));
            showToast("已更新待办 ✓");
          }
        });
      }
      return;
    }
    const editBl = e.target.closest("[data-edit-backlog]");
    if (editBl) {
      if (hasTextSelectionInside(editBl)) return;
      const cid = editBl.getAttribute("data-edit-backlog");
      startInlineEdit(editBl, {
        initialValue: editBl.textContent,
        maxLength: 200,
        placeholder: "输入待办内容",
        onSave: async (text) => {
          renderState(await api("/api/quick/backlog/" + encodeURIComponent(cid) + "?date=" + encodeURIComponent(currentDate) + "&month=" + encodeURIComponent(calendarMonth), {
            method: "PATCH",
            body: JSON.stringify({ text })
          }));
          showToast("已更新待办 ✓");
        }
      });
      return;
    }
    const editMicro = e.target.closest("[data-edit-micro]");
    if (editMicro) {
      if (hasTextSelectionInside(editMicro)) return;
      const cid = editMicro.getAttribute("data-edit-micro");
      startInlineEdit(editMicro, {
        initialValue: editMicro.getAttribute("data-raw") || "",
        maxLength: 120,
        allowEmpty: true,
        placeholder: "充能备注（留空为默认）",
        onSave: async (note) => {
          renderState(await api("/api/quick/micro/" + encodeURIComponent(cid) + "?date=" + encodeURIComponent(currentDate) + "&month=" + encodeURIComponent(calendarMonth), {
            method: "PATCH",
            body: JSON.stringify({ note })
          }));
          showToast("已更新充能备注 ✓");
        }
      });
      return;
    }
    const editMicroTime = e.target.closest("[data-edit-micro-time]");
    if (editMicroTime) {
      const cid = editMicroTime.getAttribute("data-edit-micro-time");
      startInlineEdit(editMicroTime, {
        initialValue: editMicroTime.textContent === "--:--" ? localTimeStr() : editMicroTime.textContent,
        maxLength: 5,
        isTime: true,
        onSave: async (time_str) => {
          renderState(await api("/api/quick/micro/" + encodeURIComponent(cid) + "?date=" + encodeURIComponent(currentDate) + "&month=" + encodeURIComponent(calendarMonth), {
            method: "PATCH",
            body: JSON.stringify({ time_str })
          }));
          showToast("已更新充能时间 ✓");
        }
      });
      return;
    }
    const delMicro = e.target.closest("[data-del-micro]");
    if (delMicro) {
      try { renderState(await api("/api/quick/micro/" + encodeURIComponent(delMicro.getAttribute("data-del-micro")) + "?date=" + encodeURIComponent(currentDate) + "&month=" + encodeURIComponent(calendarMonth), { method: "DELETE" })); showToast("已撤销该条充能"); } catch (err) { showToast("撤销失败：" + err); }
      return;
    }
    const togglePlan = e.target.closest("[data-toggle-plan]");
    if (togglePlan) {
      const p = togglePlan.getAttribute("data-toggle-plan").split(":");
      try { renderState(await api("/api/quick/plans", { method: "POST", body: JSON.stringify({ date_key: currentDate, month: calendarMonth, action: "toggle_plan", kind: p[0], plan_id: p[1] }) })); } catch (err) { showToast("操作失败：" + err); }
      return;
    }
    const pinPlan = e.target.closest("[data-pin-plan]");
    if (pinPlan) { const pid = pinPlan.getAttribute("data-pin-plan"); setActivePlanId(getActivePlanId() === pid ? "" : pid); return; }
    const foldPlan = e.target.closest("[data-fold-plan]");
    if (foldPlan) { const pid = foldPlan.getAttribute("data-fold-plan"); collapsedPlans[pid] = !collapsedPlans[pid]; if (stateCache) renderPlansAndProgress(stateCache); return; }
    const openInline = e.target.closest("[data-open-inline]");
    if (openInline) { const p = openInline.getAttribute("data-open-inline").split(":"); inlineLogTarget = { kind: p[0], id: p[1] }; collapsedPlans[p[1]] = false; if (stateCache) renderPlansAndProgress(stateCache); return; }
    const submitInline = e.target.closest("[data-inline-submit]");
    if (submitInline) {
      const key = submitInline.getAttribute("data-inline-submit"), inp = document.querySelector('[data-inline-input="' + key + '"]'), text = inp ? inp.value.trim() : "";
      if (!text) return;
      const p = key.split(":");
      try { renderState(await api("/api/quick/plans", { method: "POST", body: JSON.stringify({ date_key: currentDate, month: calendarMonth, action: "add_log", kind: p[0], plan_id: p[1], time: localTimeStr(), text }) })); inlineLogTarget = null; showToast("已记录进展"); } catch (err) { showToast("记录失败：" + err); }
      return;
    }
    const delPlan = e.target.closest("[data-del-plan]");
    if (delPlan) {
      if (!confirm("删除这条计划？已有进展将自动保留在「其他进展」中。")) return;
      const p = delPlan.getAttribute("data-del-plan").split(":");
      try { renderState(await api("/api/quick/plans", { method: "POST", body: JSON.stringify({ date_key: currentDate, month: calendarMonth, action: "delete_plan", kind: p[0], plan_id: p[1] }) })); if (getActivePlanId() === p[1]) setActivePlanId(""); showToast("计划已删除，进展已保留"); } catch (err) { showToast("删除失败：" + err); }
      return;
    }
    const delPlanLog = e.target.closest("[data-del-plan-log]");
    if (delPlanLog) {
      const p = delPlanLog.getAttribute("data-del-plan-log").split(":");
      try { renderState(await api("/api/quick/plans", { method: "POST", body: JSON.stringify({ date_key: currentDate, month: calendarMonth, action: "delete_log", kind: p[0], plan_id: p[1], log_id: p[2] }) })); } catch (err) { showToast("删除进展失败：" + err); }
      return;
    }
    const delOther = e.target.closest("[data-del-other]");
    if (delOther) {
      const eid = delOther.getAttribute("data-del-other"); if (!eid) return;
      try { renderState(await api("/api/quick/progress/" + encodeURIComponent(eid) + "?date=" + encodeURIComponent(currentDate) + "&month=" + encodeURIComponent(calendarMonth), { method: "DELETE" })); } catch (err) { showToast("删除失败：" + err); }
      return;
    }
    const chooseTarget = e.target.closest("[data-choose-target]");
    if (chooseTarget) { overrideTarget = chooseTarget.getAttribute("data-choose-target"); $("targetMenu").classList.add("hidden"); if (stateCache) renderPlansAndProgress(stateCache); $("quickLogInput").focus(); return; }
    const toggleBl = e.target.closest("[data-toggle-backlog]");
    if (toggleBl) {
      const cid = toggleBl.getAttribute("data-toggle-backlog"), nextDone = Number(toggleBl.getAttribute("data-next-done"));
      try { renderState(await api("/api/quick/backlog/" + encodeURIComponent(cid) + "?date=" + encodeURIComponent(currentDate) + "&month=" + encodeURIComponent(calendarMonth), { method: "PATCH", body: JSON.stringify({ done: nextDone }) })); showToast(nextDone ? "已完成 ✓" : "已恢复待办"); } catch (err) { showToast("操作失败：" + err); }
      return;
    }
    const delBl = e.target.closest("[data-del-backlog]");
    if (delBl) {
      try { renderState(await api("/api/quick/backlog/" + encodeURIComponent(delBl.getAttribute("data-del-backlog")) + "?date=" + encodeURIComponent(currentDate) + "&month=" + encodeURIComponent(calendarMonth), { method: "DELETE" })); showToast("已删除待办"); } catch (err) { showToast("删除失败：" + err); }
    }
  });

  // Windows 桌面快捷键 + Esc 关闭弹窗
  document.addEventListener("keydown", (e) => {
    const inp = e.target.closest && e.target.closest("[data-inline-input]");
    if (inp) {
      if (isCommitEnter(e)) { const btn = document.querySelector('[data-inline-submit="' + inp.getAttribute("data-inline-input") + '"]'); if (btn) btn.click(); return; }
      if (e.key === "Escape") { inlineLogTarget = null; if (stateCache) renderPlansAndProgress(stateCache); return; }
    }
    if (e.key === "Escape") {
      ["cosmicModal", "zenOverlay", "targetMenu", "syncModal", "habitModal", "exportModal"].forEach((id) => { const el = $(id); if (el) el.classList.add("hidden"); });
      return;
    }
    if (e.ctrlKey || e.metaKey) {
      if (e.key === "3") { e.preventDefault(); $("quickLogInput").focus(); }
      else if (e.key === "[") { e.preventDefault(); switchDate(shiftDate(currentDate, -1)); }
      else if (e.key === "]") { e.preventDefault(); switchDate(shiftDate(currentDate, 1)); }
      else if (e.key.toLowerCase() === "t") { e.preventDefault(); switchDate(localDateKey()); }
      else if (e.key.toLowerCase() === "s") {
        e.preventDefault();
        const activeEdit = document.querySelector(".inline-edit-input");
        if (activeEdit) activeEdit.blur();
        flushReflectionIfDirty().then(() => {
          if (desktopSettings.sync_url && desktopSettings.sync_url.trim()) runCloudSync(false);
          else showToast("已保存到本地 SQLite ✓");
        });
      }
    }
  });

  // 卡片微距高光跟随
  document.addEventListener("mousemove", (e) => {
    if (document.documentElement.getAttribute("data-fx") === "lite") return;
    const card = e.target.closest && e.target.closest(".card"); if (!card) return;
    const r = card.getBoundingClientRect();
    card.style.setProperty("--mx", (e.clientX - r.left) + "px");
    card.style.setProperty("--my", (e.clientY - r.top) + "px");
  }, { passive: true });

  window.addEventListener("resize", () => { resizeFxCanvas(); drawStarfield(); });

  // 监听托盘快速充能事件
  if (window.__TAURI__ && window.__TAURI__.event && typeof window.__TAURI__.event.listen === "function") {
    window.__TAURI__.event.listen("lightflow-data-changed", () => {
      loadState(true);
      if (desktopSettings.sync_auto && desktopSettings.sync_url.trim()) scheduleAutoSync();
    });
  }

  // ========= 启动初始化 =========
  applyTheme(localStorage.getItem(THEME_KEY) || "dark");
  applyFxMode(localStorage.getItem(FX_KEY) || (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "lite" : "full"));
  $("btnZenSound").textContent = pomo.soundEnabled ? "🔔 提示音：开" : "🔕 提示音：静音";
  resizeFxCanvas();
  drawStarfield();
  renderPomo();

  loadDesktopSettings().then(() => {
    loadState(false).then(() => {
      if (desktopSettings.sync_auto && desktopSettings.sync_url.trim()) {
        runCloudSync(true);
      }
    });
  });
})();
