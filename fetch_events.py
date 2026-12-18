#!/usr/bin/env python3
"""
fetch_events.py
----------------
Mengambil jadwal event lari dari schedules.run (sumber data publik,
komunitas lari Indonesia) dan merangkumnya jadi 1 file JSON ringkas
(events.json) yang dipakai oleh app Picdrop (Android & Desktop) untuk
menampilkan kalender jadwal lari.

PENTING - soal sumber data & atribusi:
  - Data berasal dari https://schedules.run (situs terbuka, komunitas).
  - Setiap event yang kita simpan WAJIB menyertakan field "schedules_run_url"
    yang menunjuk balik ke halaman event aslinya di schedules.run, supaya
    app selalu menampilkan atribusi "Data jadwal: schedules.run" + link,
    sama seperti yang dilakukan aplikasi lain yang memakai data ini
    (misal OviSync, pacelari.id).
  - Script ini TIDAK login/scrape halaman privat, hanya membaca halaman
    publik yang sama seperti yang dibuka orang lewat browser biasa.
  - Dijalankan terjadwal 1x sehari lewat GitHub Actions (lihat
    .github/workflows/fetch-events.yml), bukan dari tiap HP/komputer user
    satu-satu, supaya tidak membebani schedules.run.

Cara kerja teknis:
  schedules.run dibangun pakai Laravel + Inertia.js. Setiap halaman
  bulan (https://schedules.run/<tahun>/<bulan>) mengirim HTML yang di
  dalamnya ada 1 tag:

      <script data-page="app" type="application/json"> ... </script>

  isinya adalah JSON lengkap (Inertia page props) termasuk daftar semua
  event bulan itu di `props.schedules.data`. Jadi kita tidak perlu
  browser/JS, cukup HTTP GET biasa + regex ambil isi tag itu + json.loads.
"""

import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta, date

WIB = timezone(timedelta(hours=7))
DATE_FIELD_RE = re.compile(r"^(\d{4})/(\d{2})/(\d{2})$")

BASE = "https://schedules.run"
USER_AGENT = "PicdropEventsFetcher/1.0 (+https://github.com/; kontak lewat repo ini)"
INERTIA_SCRIPT_RE = re.compile(
    r'<script[^>]*data-page="app"[^>]*type="application/json"[^>]*>(.*?)</script>',
    re.DOTALL,
)

# Berapa bulan ke depan yang diambil (bulan berjalan + N bulan berikutnya).
MONTHS_AHEAD = 4
# Jeda antar-request (detik) - sopan ke server, tidak memberondong.
REQUEST_DELAY_SEC = 1.5


def fetch_page(year: int, month: int, page: int) -> dict:
    """Ambil 1 halaman (Laravel pagination, ?page=N) dari bulan tertentu.
    Return dict kosong {} kalau gagal/struktur tidak ketemu."""
    url = f"{BASE}/{year}/{month}" + (f"?page={page}" if page > 1 else "")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        html = resp.read().decode("utf-8", errors="replace")

    m = INERTIA_SCRIPT_RE.search(html)
    if not m:
        print(f"  [!] Tidak ketemu blok data di {url} (struktur situs mungkin berubah)", file=sys.stderr)
        return {}

    raw = m.group(1).replace("&amp;", "&")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"  [!] Gagal parse JSON di {url}: {e}", file=sys.stderr)
        return {}

    return payload.get("props", {}).get("schedules", {}) or {}


def fetch_month(year: int, month: int) -> list[dict]:
    """Ambil SEMUA event bulan ini, menelusuri semua halaman (pagination) --
    halaman bulan di schedules.run bisa berisi ratusan event (150+), dan
    1 request HTTP cuma dapat 1 halaman (biasanya ~30-50 event/halaman).
    Melewatkan ini bikin sebagian besar tanggal di bulan itu hilang."""
    all_data: list[dict] = []
    page = 1
    while True:
        sched = fetch_page(year, month, page)
        data = sched.get("data") or []
        all_data.extend(data)
        last_page = sched.get("last_page") or page
        current_page = sched.get("current_page") or page
        if not data or current_page >= last_page:
            break
        page += 1
        time.sleep(REQUEST_DELAY_SEC)
    return all_data


def normalize(ev: dict) -> dict | None:
    try:
        slug = ev["slug"]
        title = ev["title"]
        started_at = ev.get("started_at")  # ISO UTC
        if not started_at:
            return None
        dt = datetime.fromisoformat(started_at.replace("Z", "+00:00"))

        # 2026-12-18 FIX: event lari biasanya start pagi buta WIB (05:00-07:00),
        # kalau diambil tanggalnya dari jam UTC (started_at) itu bisa MUNDUR
        # 1 hari (UTC = WIB - 7 jam, mis. 05:00 WIB tgl 20 = 22:00 UTC tgl 19).
        # Situs sendiri sudah kasih field "date" ("yyyy/mm/dd") yang berupa
        # tanggal LOKAL WIB -- pakai itu dulu; started_at (dikonversi ke WIB)
        # cuma jadi fallback kalau field "date" tidak ada/formatnya berubah.
        raw_date = ev.get("date") or ""
        m_date = DATE_FIELD_RE.match(raw_date)
        if m_date:
            date_str = f"{m_date.group(1)}-{m_date.group(2)}-{m_date.group(3)}"
        else:
            date_str = dt.astimezone(WIB).date().isoformat()

        place = ev.get("place") or {}
        district = (place.get("district") or {})
        region = (district.get("region") or {})
        venue = (place.get("venue") or {})

        categories = ev.get("categories") or []
        types = [t.get("title") for t in (ev.get("types") or []) if t.get("title")]

        return {
            "id": ev.get("id"),
            "slug": slug,
            "title": title,
            "date": date_str,
            "held_at": ev.get("held_at"),
            "is_past": bool(ev.get("is_past")),
            "venue": venue.get("name"),
            "city": district.get("name"),
            "province": region.get("name"),
            "categories": categories,
            "types": types,
            "badge": ev.get("badge"),  # "unverified" / "verified" / dst
            "registration_url": ev.get("url"),
            "schedules_run_url": f"{BASE}/event/{slug}",
        }
    except Exception as e:  # jangan sampai 1 event rusak gagalkan semuanya
        print(f"  [!] Lewati event rusak ({ev.get('slug')}): {e}", file=sys.stderr)
        return None


def month_sequence(start: date, count: int):
    y, m = start.year, start.month
    for _ in range(count):
        yield y, m
        m += 1
        if m > 12:
            m = 1
            y += 1


def main():
    today = datetime.now(timezone.utc).date()
    all_events: dict[int, dict] = {}

    for y, m in month_sequence(today.replace(day=1), MONTHS_AHEAD):
        print(f"Mengambil {y}/{m:02d} ...")
        raw_events = fetch_month(y, m)
        print(f"  -> {len(raw_events)} event mentah")
        for ev in raw_events:
            norm = normalize(ev)
            if norm and norm["id"] is not None:
                all_events[norm["id"]] = norm
        time.sleep(REQUEST_DELAY_SEC)

    events = sorted(all_events.values(), key=lambda e: (e["date"], e["title"]))

    output = {
        "source": "schedules.run",
        "source_url": BASE,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(events),
        "events": events,
    }

    with open("events.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Selesai. Total {len(events)} event disimpan ke events.json")


if __name__ == "__main__":
    main()
