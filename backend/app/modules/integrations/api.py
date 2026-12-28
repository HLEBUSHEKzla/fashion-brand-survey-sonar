"""Інтеграції. У MVP — Google Таблиці через експорт у CSV за посиланням з доступом на перегляд."""
import re

import httpx

_SHEET = re.compile(r"docs\.google\.com/spreadsheets/d/([A-Za-z0-9_-]+)")
_GID = re.compile(r"[#&?]gid=(\d+)")


def sheet_csv_url(url: str) -> str:
    m = _SHEET.search(url)
    if not m:
        raise ValueError("Це не посилання на Google Таблицю")
    gid = _GID.search(url)
    return f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=csv&gid={gid.group(1) if gid else 0}"


def fetch_sheet_csv(url: str) -> bytes:
    r = httpx.get(sheet_csv_url(url), follow_redirects=True, timeout=30)
    if r.status_code != 200 or "text/csv" not in r.headers.get("content-type", ""):
        raise ValueError("Таблиця недоступна. Відкрийте доступ «усі, хто має посилання, можуть переглядати».")
    return r.content
