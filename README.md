# picdrop-events-data

Jadwal event lari se-Indonesia, dirangkum otomatis 1x sehari dari
[schedules.run](https://schedules.run) (situs terbuka, komunitas lari
Indonesia), buat dipakai fitur kalender jadwal lari di app Picdrop
(Picdrop Pribadi / Picdrop Desktop).

## Isinya

- `fetch_events.py` — script yang mengambil data dari schedules.run dan
  merangkumnya jadi `events.json`.
- `.github/workflows/fetch-events.yml` — menjalankan script itu
  otomatis tiap hari jam 10:20 WIB lewat GitHub Actions, lalu
  commit+push `events.json` kalau ada perubahan. Bisa juga dijalankan
  manual lewat tab **Actions** di GitHub (tombol "Run workflow").
- `events.json` — hasil akhirnya. File inilah yang diambil oleh app
  Picdrop, lewat URL:

  ```
  https://raw.githubusercontent.com/<username>/picdrop-events-data/main/events.json
  ```

  (ganti `<username>` dengan nama akun/organisasi GitHub tempat repo
  ini di-push).

## Format `events.json`

```json
{
  "source": "schedules.run",
  "source_url": "https://schedules.run",
  "generated_at": "2026-12-18T03:20:00+00:00",
  "count": 152,
  "events": [
    {
      "id": 4591,
      "slug": "run-music-night-culture-2026",
      "title": "Run Music Night Culture",
      "date": "2026-12-03",
      "held_at": "Kamis, 03 Desember 2026 · 19:00–22:45",
      "is_past": true,
      "venue": "Horison Trunojoyo",
      "city": "Kota Batu",
      "province": "Jawa Timur",
      "categories": ["5K"],
      "types": ["Fun Run", "Road Run"],
      "badge": "unverified",
      "registration_url": "https://www.journeyaswe.com",
      "schedules_run_url": "https://schedules.run/event/run-music-night-culture-2026"
    }
  ]
}
```

## Atribusi (wajib)

Data ini milik komunitas schedules.run, bukan data Picdrop. Setiap
tempat di app yang menampilkan event dari file ini **wajib**
menampilkan teks "Data jadwal: schedules.run" dan tombol/link yang
mengarah ke `schedules_run_url` event tersebut — sama seperti yang
dilakukan aplikasi lain (OviSync, pacelari.id) yang juga memakai data
dari sumber yang sama.

## Setup awal (sekali saja)

1. Buat repo GitHub baru (publik), misal `picdrop-events-data`.
2. Push folder ini ke repo tersebut:

   ```bash
   cd picdrop-events-data
   git init
   git add .
   git commit -m "init: picdrop events fetcher"
   git branch -M main
   git remote add origin https://github.com/<username>/picdrop-events-data.git
   git push -u origin main
   ```

3. Buka tab **Actions** di repo GitHub-nya, jalankan workflow "Fetch
   jadwal lari (schedules.run)" sekali secara manual (Run workflow)
   untuk memastikan `events.json` terbentuk dan ter-commit. Setelah
   itu dia jalan otomatis sendiri tiap hari.
