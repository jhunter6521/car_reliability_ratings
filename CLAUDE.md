# CLAUDE.md

Context for Claude Code working in this repo. Keep it current: update the "Current state" and
"Decisions / notes" sections when something meaningful changes.

## Purpose

Collects J.D. Power reliability ratings for vehicles (by make, model and model year), along with
US-market generation data, and presents them in a local web app and an optional Excel spreadsheet.

## Stack

- Python 3 standard library only for the app (`http.server`, `sqlite3`, `csv`). Run with `py` (Windows).
- `openpyxl` is needed only for `build_spreadsheet.py`.
- Front end: plain HTML/CSS/JS in `web/` (no framework, no build step).

## Commands

    py server.py            # web app at http://127.0.0.1:8000 (optional port arg)
    py build_db.py          # rebuild ratings.db from data/*.csv
    py build_spreadsheet.py # rebuild jdpower_reliability_ratings.xlsx from data/*.csv

## Architecture

- `data/*.csv` are the **source of truth**. Column definitions and rules: `data/README.md`.
  - `models.csv` (make, model, body_type)
  - `generations.csv` (US generations; blank `last_model_year` = still in production)
  - `jdpower_ratings.csv` (one row per make/model/model_year: overall, quality_reliability, qr_status, note, source_url)
  - `jdpower_vds_brand.csv` (brand-level Vehicle Dependability Study, PP100)
- `ratings_data.py`: single place that loads and validates the CSVs (`load()` raises `DataError` with a list
  of problems). Also `gen_for()` and `qr_label()` (Best ≥91, Great ≥81, Average ≥70, else Fair).
- `build_db.py`: writes `ratings.db` (SQLite) atomically via a temp file. Generated; never edit by hand.
- `server.py`: serves `web/` and a read-only JSON API (`/api/meta`, `/api/year`, `/api/model`).
  Rebuilds the DB when any CSV is newer; on bad data keeps serving the last good DB and reports errors in a banner.
- `build_spreadsheet.py`: display-only xlsx built from the same CSVs.
- `web/app.js`: UI state lives in the URL hash; DOM built with `textContent` only (no innerHTML of data).

## Conventions

- Change data by editing the CSVs, never `ratings.db` or the xlsx.
- Validation rules belong in `ratings_data.py` so every output shares them.
- `quality_reliability` is filled only when `qr_status` is `rated`; statuses are `rated`, `not_rated`, `not_found`.
- Every rating year must fall inside a generation; generations of one model may not overlap.
- Keep `source_url` pointing to the J.D. Power page each value came from.
- Model renames stay one model (e.g. `86 / GR86`).

## Current state (as of 2026-12-18)

- Makes covered: Honda (14 models), Toyota (31 with ratings), Lexus (16), Ford (24), Chevrolet (25)
  (added 2026-12-17), Buick (13), Nissan (22), Dodge (12), Ram (4) (added 2026-12-18), and Hyundai (17), Kia (17),
  Jeep (10), Subaru (10), Mazda (11), GMC (6), Volkswagen (12) (added 2026-12-18, second batch).
- 1792 rating rows, model years 2006–2026. Rated (Q&R score) per make: Honda 153, Toyota 244, Lexus 87,
  Ford 142, Chevrolet 142, Buick 50, Nissan 86, Dodge 55, Ram 27, Hyundai 61, Kia 62, Jeep 39, Subaru 41,
  Mazda 42, GMC 40, Volkswagen 43.
- VDS brand data: 2026 study only (Honda, Toyota, Lexus, Chevrolet, Buick). Search results only quote the top
  brands of the 2026 VDS; the other makes' scores were not found.
- Left out (no score found in search): Ford F-150 Lightning, Transit, E-Series, Crown Victoria, GT;
  Chevrolet Express, Equinox EV, Blazer EV, Silverado EV, Bolt EUV, SS, Captiva Sport, Silverado 3500HD;
  Buick Allure (Canada only); Nissan GT-R, Z (2023+), NV200, NV, Rogue Select; Dodge Viper (pages say Not Rated),
  Stratus, Caravan (short-wheelbase, 2006–2007), Sprinter; Ram 3500 (only a 2025 "Not Rated"), ProMaster, C/V;
  Hyundai Elantra GT/Touring, Santa Fe Sport/XL (folded into Santa Fe), Entourage, Tiburon, Equus, Kona Electric;
  Kia Amanti, K900; Jeep Grand Wagoneer, Grand Cherokee L (folded into Grand Cherokee); Subaru Baja; Mazda CX-70,
  Mazda5, RX-8; GMC Yukon XL, Savana, Envoy, Hummer EV; VW Atlas Cross Sport, Arteon, Eos, e-Golf, Golf R.
- Ram pickups: make `Ram` for every year, including 2006–2010 when they were sold as Dodge Ram (note on those rows;
  source_url is the jdpower.com/cars/<year>/dodge/ram-1500 page). `1500 Classic` (old DS truck sold 2019–2024
  alongside the new one) is its own model because generations may not overlap. Dakota stays under Dodge through
  2011 (sold as "Ram Dakota" for 2011, noted on the row).
- Model naming: renamed lines are one model (`Freestyle / Taurus X`, `Optima / K5`, `Sedona / Carnival`, `Rabbit / Golf`); Five Hundred is its own model even though
  it was renamed Taurus for 2008. Chevy `TrailBlazer` covers both the 2002–2009 SUV and the 2021+ crossover.
- Impala 9th gen ends at 2013 in generations.csv (2014–2016 "Impala Limited" fleet car overlapped the 10th gen).
- Years where search found nothing are left out of `jdpower_ratings.csv` (same as Honda/Toyota); the
  generation table still shows the model as on sale that year with no score.
- Lexus end years left open (blank) where unsure whether production continues: ES 7th, LS 5th, RC, LC.
  LFA (2012, ~500 cars) left out.
- Data has been gathered by hand from jdpower.com; there is no scraper in the repo.
- Git repo: `git@github.com:jhunter6521/car_reliability_ratings.git` (branch `main`). `ratings.db` and the xlsx are
  generated and git-ignored; rebuild them with the commands above.

## Decisions / notes

- 2026-12-17: jdpower.com returns HTTP 403 to scripted requests (curl) and to WebFetch, so pages can't be
  scraped directly.
- How Honda/Toyota data was collected (and the method to reuse): **WebSearch in `extended` mode**, with queries
  like `"Toyota Camry Quality & Reliability score 2006 2007 ... 2016"` or `"2009 2013 Toyota Sequoia Quality & Reliability /100"`.
  The results quote the jdpower.com model pages (`https://www.jdpower.com/cars/<year>/<make>/<model-slug>`), and each
  score was recorded with that page as `source_url`. Gaps were re-searched with targeted year lists; anything still
  missing is `not_found`. Never fill in scores from memory.
- 2026-12-17: Requested next: add all Lexus, Ford and Chevrolet models (same coverage as Honda/Toyota). Done.
- 2026-12-18: Added Buick, Nissan, Dodge and Ram the same way. Chassis codes left blank in generations.csv where unsure.
- 2026-12-18: Added Hyundai, Kia, Jeep, Subaru, Mazda, GMC, Volkswagen (one pass per model plus a gap pass for the
  biggest sellers, so coverage is thinner than Honda/Toyota). Still missing mainstream makes: Chrysler, Mitsubishi,
  MINI, Fiat, and the discontinued Pontiac, Saturn, Mercury, Scion, Suzuki.
- 2026-12-18: Project moved into git, remote `git@github.com:jhunter6521/car_reliability_ratings.git`.
