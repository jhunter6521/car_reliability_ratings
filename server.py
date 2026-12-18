"""Local web app for the J.D. Power reliability ratings.

    py server.py            then open http://127.0.0.1:8000
    py server.py 8080       to use another port

Serves the page in web/ and a small read-only JSON API backed by ratings.db.
If any CSV in data/ is newer than ratings.db, the database is rebuilt automatically
(on start and on each request), so edits to the CSVs show up on the next page load.
Uses only the Python standard library.
"""
import json
import sqlite3
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from statistics import mean
from urllib.parse import parse_qs, urlparse

import build_db
from ratings_data import ROOT, DataError, qr_label

WEB = ROOT / "web"
HOST = "127.0.0.1"  # local only
_lock = threading.Lock()
_data_errors = []  # problems from the last failed rebuild, shown as a banner in the page


def refresh_db():
    """Rebuild ratings.db if a CSV changed. On bad data, keep serving the last good database."""
    global _data_errors
    if not build_db.is_stale():
        return
    try:
        build_db.build()
        _data_errors = []
        print("ratings.db rebuilt from data/", flush=True)
    except DataError as e:
        _data_errors = e.errors
        print("Data problems found, still serving the previous database:", *e.errors, sep="\n  ", flush=True)
        if not build_db.DB.exists():
            raise


def query(sql, args=()):
    con = sqlite3.connect(build_db.DB.as_uri() + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql, args)]
    finally:
        con.close()


# ------------------------------------------------------------------ API
def api_meta(_params):
    years = [r["y"] for r in query("SELECT DISTINCT model_year AS y FROM ratings ORDER BY y DESC")]
    makes = [r["make"] for r in query("SELECT DISTINCT make FROM models ORDER BY make")]
    return {"years": years, "makes": makes, "data_errors": _data_errors}


YEAR_SQL = """
SELECT m.make, m.model, m.body_type,
       g.generation, g.gen_code, g.first_model_year, g.last_model_year,
       r.overall, r.quality_reliability AS qr, r.qr_status AS status, r.note, r.source_url
FROM models m
JOIN generations g
  ON g.model_id = m.id AND g.first_model_year <= :y
 AND (g.last_model_year IS NULL OR g.last_model_year >= :y)
LEFT JOIN ratings r ON r.model_id = m.id AND r.model_year = :y
ORDER BY m.make, m.model
"""


def api_year(params):
    year = int(params["year"])
    rows = query(YEAR_SQL, {"y": year})
    for r in rows:
        r["label"] = qr_label(r) if r["status"] else ""
        r["years_in_gen"] = year - r["first_model_year"] + 1
    brands = []
    for make in sorted({r["make"] for r in rows}):
        mine = [r for r in rows if r["make"] == make]
        rated = [r for r in mine if r["qr"] is not None]
        best = max(rated, key=lambda r: r["qr"], default=None)
        worst = min(rated, key=lambda r: r["qr"], default=None)
        overall = [r["overall"] for r in mine if r["overall"] is not None]
        brands.append({
            "make": make, "on_sale": len(mine), "rated": len(rated),
            "avg_qr": round(mean(r["qr"] for r in rated), 1) if rated else None,
            "best": best and {"model": best["model"], "qr": best["qr"]},
            "worst": worst and {"model": worst["model"], "qr": worst["qr"]},
            "avg_overall": round(mean(overall), 1) if overall else None,
        })
    vds = query("SELECT * FROM vds_brand WHERE study_year = ? OR surveyed_model_year = ? ORDER BY make",
                (year, year))
    return {"year": year, "rows": rows, "brands": brands, "vds": vds}


def api_model(params):
    make, model = params["make"], params["model"]
    gens = query("""SELECT g.generation, g.gen_code, g.first_model_year, g.last_model_year
                    FROM generations g JOIN models m ON m.id = g.model_id
                    WHERE m.make = ? AND m.model = ? ORDER BY g.first_model_year""", (make, model))
    ratings = query("""SELECT r.model_year AS year, r.overall, r.quality_reliability AS qr,
                              r.qr_status AS status, r.note, r.source_url
                       FROM ratings r JOIN models m ON m.id = r.model_id
                       WHERE m.make = ? AND m.model = ? ORDER BY r.model_year DESC""", (make, model))
    for r in ratings:
        r["label"] = qr_label(r)
    return {"make": make, "model": model, "generations": gens, "ratings": ratings}


ROUTES = {"/api/meta": api_meta, "/api/year": api_year, "/api/model": api_model}


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if not url.path.startswith("/api/"):
            return super().do_GET()  # static files from web/
        route = ROUTES.get(url.path)
        if route is None:
            return self.send_json({"error": "unknown endpoint"}, 404)
        params = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            with _lock:
                refresh_db()
                body = route(params)
        except (KeyError, ValueError):
            return self.send_json({"error": "missing or invalid parameter"}, 400)
        self.send_json(body)

    def send_json(self, body, status=200):
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def end_headers(self):
        if not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")  # always pick up edited page files
        super().end_headers()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    try:
        with _lock:
            refresh_db()
    except DataError:
        sys.exit(1)
    server = ThreadingHTTPServer((HOST, port), partial(Handler, directory=str(WEB)))
    print(f"Serving on http://{HOST}:{port}  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
