# Car reliability ratings

J.D. Power reliability scores by make, model and model year, with generation data.

## Run the web app

    py server.py

Then open http://127.0.0.1:8000 in a browser. Pick a model year to see every model's scores for that year.
Click a model name to see all of its years. Stop the server with Ctrl+C.
Needs only Python 3 (standard library).

## Where things live

| Path | What it is |
|---|---|
| `data/*.csv` | **Source of truth.** All the data. Edit these. See `data/README.md` |
| `ratings_data.py` | Loads and checks the CSVs (shared by everything below) |
| `build_db.py` | Builds `ratings.db` (SQLite) from the CSVs |
| `ratings.db` | Generated database the web app reads. Don't edit it by hand |
| `server.py` | Local web server: serves `web/` plus a read-only JSON API |
| `web/` | The page: `index.html`, `style.css`, `app.js` |
| `build_spreadsheet.py` | Optional: builds `jdpower_reliability_ratings.xlsx` from the same CSVs |

## Changing the data

Edit the CSVs in `data/`. The server notices and rebuilds `ratings.db` on the next page load.
If the data breaks a rule (duplicate row, score over 100, unknown model and so on), the page shows the
problems in a banner and keeps showing the last good data until they're fixed.

To rebuild by hand: `py build_db.py` (database) or `py build_spreadsheet.py` (spreadsheet).

## API (used by the page)

| Endpoint | Returns |
|---|---|
| `/api/meta` | available years, makes, and any data problems |
| `/api/year?year=2019` | every model on sale that year with its scores and generation, plus per-make summaries |
| `/api/model?make=Honda&model=Civic` | one model's generations and all of its yearly scores |
