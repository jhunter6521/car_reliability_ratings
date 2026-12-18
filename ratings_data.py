"""Loads and checks the source-of-truth CSV files in data/.

Used by every output (build_db.py, build_spreadsheet.py), so the data rules live in one place.
See data/README.md for what each file and column means.
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
CSV_FILES = ("models.csv", "generations.csv", "jdpower_ratings.csv", "jdpower_vds_brand.csv")


class DataError(Exception):
    """The CSV data broke one or more rules. .errors lists them."""

    def __init__(self, errors):
        super().__init__(f"{len(errors)} data problem(s)")
        self.errors = errors


QR_STATUSES = {"rated", "not_rated", "not_found"}


# ---------------------------------------------------------------- load + validate
def read_csv(name):
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def to_int(v):
    v = (v or "").strip()
    return int(v) if v else None


def load():
    errors = []
    models = {(r["make"], r["model"]): r for r in read_csv("models.csv")}

    gens = {}
    for r in read_csv("generations.csv"):
        key = (r["make"], r["model"])
        if key not in models:
            errors.append(f"generations.csv: unknown model {key}")
        first, last = to_int(r["first_model_year"]), to_int(r["last_model_year"])
        if last is not None and last < first:
            errors.append(f"generations.csv: {key} {r['generation']} ends before it starts")
        gens.setdefault(key, []).append((r["generation"], r["gen_code"], first, last))
    for key, lst in gens.items():
        lst.sort(key=lambda g: g[2])
        for a, b in zip(lst, lst[1:]):
            if a[3] is None or a[3] >= b[2]:
                errors.append(f"generations.csv: {key} {a[0]} overlaps {b[0]}")

    ratings, seen = [], set()
    for i, r in enumerate(read_csv("jdpower_ratings.csv"), start=2):
        key = (r["make"], r["model"], to_int(r["model_year"]))
        where = f"jdpower_ratings.csv line {i} {key}"
        if key in seen:
            errors.append(f"{where}: duplicate row")
        seen.add(key)
        if key[:2] not in models:
            errors.append(f"{where}: model not in models.csv")
        rec = dict(make=key[0], model=key[1], year=key[2], overall=to_int(r["overall"]),
                   qr=to_int(r["quality_reliability"]), status=r["qr_status"],
                   note=r["note"], url=r["source_url"])
        if rec["status"] not in QR_STATUSES:
            errors.append(f"{where}: qr_status must be one of {sorted(QR_STATUSES)}")
        if (rec["qr"] is not None) != (rec["status"] == "rated"):
            errors.append(f"{where}: quality_reliability must be filled exactly when qr_status is 'rated'")
        for f in ("overall", "qr"):
            if rec[f] is not None and not 0 <= rec[f] <= 100:
                errors.append(f"{where}: {f} out of 0-100")
        if not gen_for(gens, *key):
            errors.append(f"{where}: no generation in generations.csv covers this year")
        ratings.append(rec)

    vds = read_csv("jdpower_vds_brand.csv")
    makes = {m for m, _ in models}
    for i, v in enumerate(vds, start=2):
        if v["make"] not in makes:
            errors.append(f"jdpower_vds_brand.csv line {i}: make '{v['make']}' not in models.csv")

    if errors:
        raise DataError(errors)
    ratings.sort(key=lambda r: (r["make"], r["model"], r["year"]))
    return models, gens, ratings, vds


def gen_for(gens, make, model, year):
    for g in gens.get((make, model), []):
        if g[2] <= year and (g[3] is None or year <= g[3]):
            return g
    return None


def qr_label(rec):
    if rec["status"] == "not_rated":
        return "Not rated"
    q = rec["qr"]
    if q is None:
        return ""
    return "Best" if q >= 91 else "Great" if q >= 81 else "Average" if q >= 70 else "Fair"
