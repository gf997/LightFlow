# -*- coding: utf-8 -*-
"""计划文本、自动编号、带时间工作进展与高频微打卡导出格式。"""


def plans_to_text(items):
    return "\n".join(str(item.get("text", "")).strip() for item in items if str(item.get("text", "")).strip())


def text_to_plans(text, previous_items, kind):
    plans = []
    for line in text.splitlines():
        value = line.strip()
        if not value:
            continue
        index = len(plans)
        item = dict(previous_items[index]) if index < len(previous_items) else {}
        item["text"] = value
        item.setdefault("done", False)
        if kind == "work":
            item.setdefault("prio", "中")
        else:
            item.setdefault("tag", "生活")
        plans.append(item)
    return plans


def numbered_text_lines(text):
    lines = []
    for line in text.splitlines():
        value = line.strip()
        if value:
            lines.append(f"{len(lines) + 1}. {value}")
    return lines


def numbered_plan_lines(items):
    lines = []
    for n, item in enumerate(items, 1):
        done = " [已完成]" if item.get("done") else ""
        lines.append(f"{n}. {item['text']}{done}")
        for entry in item.get("logs", []):
            stamp = entry.get("time", "")
            value = str(entry.get("content", "")).replace("\n", "\n        ")
            lines.append("    - " + (f"{stamp}  " if stamp else "") + value)
    return lines


def progress_entries_to_text(entries):
    return "\n".join(str(item.get("text", "")) for item in entries)


def text_to_progress_entries(text):
    return [{"time": "", "text": line} for line in text.splitlines()]


def timestamped_progress_lines(entries, fallback_text=""):
    lines = []
    source = entries if entries else text_to_progress_entries(fallback_text)
    for item in source:
        value = str(item.get("text", "")).strip()
        if not value:
            continue
        ts = str(item.get("time", "")).strip()
        lines.append(f"{ts}  {value}" if ts else value)
    return lines


def micro_checkin_lines(items):
    lines = []
    for item in items:
        ts = str(item.get("time_str", "")).strip()
        note = str(item.get("note", "")).strip()
        if ts and note:
            lines.append(f"{ts}  {note}")
        elif note:
            lines.append(note)
        elif ts:
            lines.append(f"{ts}  ⚡ 充能 +1")
        else:
            lines.append("⚡ 充能 +1")
    return lines
