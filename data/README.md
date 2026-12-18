# Data: source of truth

These CSV files hold all the data. `jdpower_reliability_ratings.xlsx` is only a display.
`build_spreadsheet.py` rebuilds it from these files:

    py build_spreadsheet.py

The script checks the data first. If anything is inconsistent, it lists the problems and builds nothing.

Rules for every file: UTF-8, comma-separated, first row is the header, a blank cell means "no value".
Each car is identified by `make` + `model`, spelled exactly as in `models.csv`.

## models.csv: one row per vehicle nameplate
| column | meaning |
|---|---|
| make | Brand name, e.g. `Honda`, `Toyota`, `Ford`. Spell it the same way everywhere: the spreadsheet adds a column, brand-average row and chart line for each make it finds here |
| model | Display name, e.g. `CR-V`. A renamed line is kept as one model, e.g. `86 / GR86`, `bZ4X / bZ` |
| body_type | e.g. `Compact SUV` |

## generations.csv: one row per generation (US market)
| column | meaning |
|---|---|
| make, model | must exist in models.csv |
| generation | e.g. `5th`, `250 Series`, `1st (US)` |
| gen_code | chassis/platform code, e.g. `XA50`; may be blank |
| first_model_year | first US model year of this generation |
| last_model_year | last model year; **blank = still in production** |

Generations of one model may not overlap. Every rating's year must fall inside a generation.

## jdpower_ratings.csv: one row per model per model year
| column | meaning |
|---|---|
| make, model | must exist in models.csv |
| model_year | e.g. `2019` |
| overall | J.D. Power overall consumer rating, 0-100; blank if not shown |
| quality_reliability | J.D. Power Quality & Reliability score, 0-100; filled **only** when qr_status is `rated` |
| qr_status | `rated` (score shown), `not_rated` (J.D. Power says "Not Rated"), `not_found` (no score could be found) |
| note | free text, e.g. "Redesign year: J.D. Power applied prior model year's rating" |
| source_url | the J.D. Power page for this model year |

The Great/Average label is not stored. The build script works it out from the score.
(make, model, model_year) must be unique.

## jdpower_vds_brand.csv: J.D. Power Vehicle Dependability Study, brand level
| column | meaning |
|---|---|
| study_year | year the study was published |
| surveyed_model_year | model year of the 3-year-old cars surveyed |
| make | brand, spelled as in models.csv |
| problems_per_100 | brand score (PP100, lower = better) |
| industry_average | industry average PP100 that year |
| source_url | press release |

## Adding data
- New model year for an existing car: add a row to `jdpower_ratings.csv`. If a new generation started, add it to `generations.csv` and fill in the previous one's `last_model_year`.
- New make (brand): just add its models, generations and ratings. Nothing in the script needs to change.
- New car: add it to `models.csv` and `generations.csv`, then add its ratings.
- New VDS study year: add one row per brand to `jdpower_vds_brand.csv`.
