"""Builds ratings.db (SQLite) for the web app from the source-of-truth CSV files in data/.

The database is a generated copy: never edit it by hand. Edit the CSVs, then run:
    py build_db.py
(server.py also runs this automatically when a CSV is newer than the database.)
"""
import os
import sqlite3
import sys

from ratings_data import CSV_FILES, DATA, ROOT, DataError, load, to_int

DB = ROOT / "ratings.db"

SCHEMA = """
CREATE TABLE models (
    id         INTEGER PRIMARY KEY,
    make       TEXT NOT NULL,
    model      TEXT NOT NULL,
    body_type  TEXT NOT NULL DEFAULT '',
    UNIQUE (make, model)
);
CREATE TABLE generations (
    id               INTEGER PRIMARY KEY,
    model_id         INTEGER NOT NULL REFERENCES models(id),
    generation       TEXT NOT NULL,
    gen_code         TEXT NOT NULL DEFAULT '',
    first_model_year INTEGER NOT NULL,
    last_model_year  INTEGER              -- NULL = still in production
);
CREATE TABLE ratings (
    model_id            INTEGER NOT NULL REFERENCES models(id),
    model_year          INTEGER NOT NULL,
    overall             INTEGER CHECK (overall BETWEEN 0 AND 100),
    quality_reliability INTEGER CHECK (quality_reliability BETWEEN 0 AND 100),
    qr_status           TEXT NOT NULL CHECK (qr_status IN ('rated', 'not_rated', 'not_found')),
    note                TEXT NOT NULL DEFAULT '',
    source_url          TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (model_id, model_year)
);
CREATE TABLE vds_brand (
    study_year          INTEGER NOT NULL,
    surveyed_model_year INTEGER,
    make                TEXT NOT NULL,
    problems_per_100    INTEGER,
    industry_average    INTEGER,
    source_url          TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (study_year, make)
);
CREATE INDEX generations_model ON generations(model_id, first_model_year);
"""


def build():
    models, gens, ratings, vds = load()
    tmp = DB.with_suffix(".db.tmp")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    try:
        con.executescript(SCHEMA)
        ids = {}
        for (make, model), r in sorted(models.items()):
            cur = con.execute("INSERT INTO models (make, model, body_type) VALUES (?, ?, ?)",
                              (make, model, r["body_type"]))
            ids[(make, model)] = cur.lastrowid
        con.executemany(
            "INSERT INTO generations (model_id, generation, gen_code, first_model_year, last_model_year) "
            "VALUES (?, ?, ?, ?, ?)",
            [(ids[k], g, code, a, b) for k, lst in gens.items() for g, code, a, b in lst])
        con.executemany(
            "INSERT INTO ratings VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(ids[(r["make"], r["model"])], r["year"], r["overall"], r["qr"], r["status"], r["note"], r["url"])
             for r in ratings])
        con.executemany(
            "INSERT INTO vds_brand VALUES (?, ?, ?, ?, ?, ?)",
            [(to_int(v["study_year"]), to_int(v["surveyed_model_year"]), v["make"],
              to_int(v["problems_per_100"]), to_int(v["industry_average"]), v["source_url"]) for v in vds])
        con.commit()
    finally:
        con.close()
    os.replace(tmp, DB)  # swap in the finished file so a reader never sees a half-built database
    return len(models), len(ratings)


def is_stale():
    """True if ratings.db is missing or older than any CSV in data/."""
    if not DB.exists():
        return True
    db_time = DB.stat().st_mtime
    return any((DATA / f).stat().st_mtime > db_time for f in CSV_FILES)


def main():
    try:
        n_models, n_ratings = build()
    except DataError as e:
        print("Data problems found, database not built:", *e.errors, sep="\n  ")
        sys.exit(1)
    print(f"wrote {DB.name}: {n_models} models, {n_ratings} rating rows from {DATA.name}/")


if __name__ == "__main__":
    main()
