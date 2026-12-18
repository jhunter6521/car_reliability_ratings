"""Builds jdpower_reliability_ratings.xlsx (a display only) from the CSV files in data/.

The CSV files in data/ are the source of truth. Edit them, then run:
    py build_spreadsheet.py
See data/README.md for what each file and column means.
"""
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.chart.series import SeriesLabel
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from ratings_data import DataError, gen_for, load, qr_label, to_int

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "jdpower_reliability_ratings.xlsx"


# ---------------------------------------------------------------- display helpers
HDR_FILL = PatternFill("solid", fgColor="1F3864")
HDR_FONT = Font(bold=True, color="FFFFFF")


def style_header(ws, ncols, freeze):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill, cell.font = HDR_FILL, HDR_FONT
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = freeze


def color_scale(ws, rng, lo, hi):
    ws.conditional_formatting.add(rng, ColorScaleRule(
        start_type="num", start_value=lo, start_color="F8696B",
        mid_type="num", mid_value=80, mid_color="FFEB84",
        end_type="num", end_value=hi, end_color="63BE7B"))


def widths(ws, ws_widths):
    for i, w in enumerate(ws_widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def link(ws, row, col, url):
    if url:
        c = ws.cell(row=row, column=col)
        c.hyperlink = url
        c.style = "Hyperlink"


# ---------------------------------------------------------------- sheets
def sheet_latest(wb, models, gens, ratings):
    latest = max(r["year"] for r in ratings)
    ws = wb.active
    ws.title = "Ratings"
    ws.append(["Make", "Model", "Model Year", "Body Type", "Generation", "Gen Code", "Gen Start (MY)",
               "Years in Current Gen", "J.D. Power Overall (/100)", "Quality & Reliability (/100)",
               "Q&R Label", "Notes", "Source"])
    for r in (r for r in ratings if r["year"] == latest):
        g = gen_for(gens, r["make"], r["model"], r["year"])
        i = ws.max_row + 1
        ws.append([r["make"], r["model"], r["year"], models[(r["make"], r["model"])]["body_type"],
                   g[0], g[1], g[2], f"=C{i}-G{i}+1", r["overall"], r["qr"],
                   qr_label(r) or "Not found", r["note"], r["url"]])
        link(ws, i, 13, r["url"])
    last = ws.max_row
    style_header(ws, 13, "C2")
    ws.auto_filter.ref = f"A1:M{last}"
    color_scale(ws, f"I2:J{last}", 70, 86)
    widths(ws, [9, 22, 11, 18, 12, 10, 12, 12, 13, 14, 11, 60, 52])
    return last


def sheet_brand(wb, last, vds, makes):
    bs = wb.create_sheet("Brand Comparison")
    bs.append(["Metric"] + makes)
    R = f"Ratings!$A$2:$A${last}"
    col = lambda c: f"Ratings!${c}$2:${c}${last}"
    metrics = [
        ("Models listed", lambda b: f'=COUNTIF({R},"{b}")'),
        ("Models with a Q&R score", lambda b: f'=COUNTIFS({R},"{b}",{col("J")},">0")'),
        ("Avg Quality & Reliability", lambda b: f'=IFERROR(AVERAGEIF({R},"{b}",{col("J")}),"")'),
        ("Best Q&R", lambda b: f'=IF(COUNTIFS({R},"{b}",{col("J")},">0")=0,"",MAXIFS({col("J")},{R},"{b}"))'),
        ("Worst Q&R", lambda b: f'=IF(COUNTIFS({R},"{b}",{col("J")},">0")=0,"",MINIFS({col("J")},{R},"{b}"))'),
        ('Models rated "Great" or "Best" Q&R', lambda b: f'=COUNTIFS({R},"{b}",{col("J")},">=81")'),
        ("Avg J.D. Power Overall", lambda b: f'=IFERROR(AVERAGEIF({R},"{b}",{col("I")}),"")'),
        ("Avg years into current generation", lambda b: f'=IFERROR(AVERAGEIF({R},"{b}",{col("H")}),"")'),
    ]
    for name, f in metrics:
        bs.append([name] + [f(b) for b in makes])
    bs.append([])
    for year in sorted({v["study_year"] for v in vds}, reverse=True):
        by = {v["make"]: v for v in vds if v["study_year"] == year}
        get = lambda m, f: to_int(by[m][f]) if m in by else None
        bs.append([f"{year} VDS brand score (PP100, lower = better)"] + [get(m, "problems_per_100") for m in makes])
        bs.append([f"{year} VDS industry average (PP100)"] + [get(m, "industry_average") for m in makes])
        n = bs.max_row
        bs.append([f"{year} better(-)/worse(+) than industry avg"] +
                  [f'=IF(OR({c}{n-1}="",{c}{n}=""),"",{c}{n-1}-{c}{n})'
                   for c in (get_column_letter(2 + i) for i in range(len(makes)))])
    for row in bs.iter_rows(min_row=2, min_col=2, max_col=1 + len(makes)):
        for c in row:
            c.number_format = "0.0"
    style_header(bs, 1 + len(makes), "B2")
    widths(bs, [44] + [12] * len(makes))


def sheet_history(wb, gens, ratings):
    hs = wb.create_sheet("History")
    hs.append(["Make", "Model", "Model Year", "Generation", "Gen Code", "Gen Years",
               "J.D. Power Overall (/100)", "Quality & Reliability (/100)", "Q&R Label", "Notes", "Source"])
    for r in ratings:
        g = gen_for(gens, r["make"], r["model"], r["year"])
        hs.append([r["make"], r["model"], r["year"], g[0], g[1], f"{g[2]}-{g[3] or 'present'}",
                   r["overall"], r["qr"], qr_label(r), r["note"], r["url"]])
        link(hs, hs.max_row, 11, r["url"])
    last = hs.max_row
    style_header(hs, 11, "D2")
    hs.auto_filter.ref = f"A1:K{last}"
    color_scale(hs, f"G2:H{last}", 62, 92)
    widths(hs, [9, 18, 11, 13, 10, 13, 13, 14, 11, 55, 50])
    return last


def sheet_matrix(wb, title, col, what, gens, ratings, hlast, years, makes):
    ms = wb.create_sheet(title)
    ms.append(["Make", "Model", f"Generations ({years[0]}-{years[-1]})"] + years + ["Average", "Lowest", "Highest"])
    rng = lambda c: f"History!${c}$2:${c}${hlast}"
    first, lastc = get_column_letter(4), get_column_letter(3 + len(years))
    for mk, md in sorted({(r["make"], r["model"]) for r in ratings}):
        row = ms.max_row + 1
        gl = [f"{g} {a}-{b or 'now'}" for g, _, a, b in gens.get((mk, md), []) if (b or 9999) >= years[0]]
        cells = [mk, md, "; ".join(gl)]
        cells += [f'=IFERROR(AVERAGEIFS({rng(col)},{rng("A")},$A{row},{rng("B")},$B{row},{rng("C")},{y}),"")' for y in years]
        span = f"{first}{row}:{lastc}{row}"
        cells += [f'=IFERROR(AVERAGE({span}),"")',
                  f'=IF(COUNT({span})=0,"",MIN({span}))', f'=IF(COUNT({span})=0,"",MAX({span}))']
        ms.append(cells)
    ms.append([])
    for brand in makes:
        row = ms.max_row + 1
        cells = [brand, f"Brand average ({what})", ""]
        cells += [f'=IFERROR(AVERAGEIFS({rng(col)},{rng("A")},"{brand}",{rng("C")},{y}),"")' for y in years]
        cells.append(f'=IFERROR(AVERAGEIFS({rng(col)},{rng("A")},"{brand}"),"")')
        ms.append(cells)
        for c in range(1, 5 + len(years)):
            ms.cell(row=row, column=c).font = Font(bold=True)
    style_header(ms, 6 + len(years), "D2")
    color_scale(ms, f"D2:{get_column_letter(4 + len(years))}{ms.max_row}", 62, 92)
    for row in ms.iter_rows(min_row=2, min_col=4, max_col=6 + len(years)):
        for c in row:
            c.number_format = "0"
    widths(ms, [9, 26, 40] + [8] * (len(years) + 3))
    return ms


def add_brand_chart(ms, years, makes):
    ch = LineChart()
    ch.title = "Average J.D. Power Quality & Reliability by Model Year"
    ch.y_axis.title, ch.x_axis.title = "Q&R (/100)", "Model year"
    ch.height, ch.width = 9, 28
    r1 = ms.max_row - len(makes) + 1
    ch.add_data(Reference(ms, min_col=3, max_col=3 + len(years), min_row=r1, max_row=ms.max_row),
                from_rows=True, titles_from_data=True)
    ch.set_categories(Reference(ms, min_col=4, max_col=3 + len(years), min_row=1))
    ch.y_axis.scaling.min, ch.y_axis.scaling.max = 70, 92
    for s, brand in zip(ch.series, makes):
        s.tx = SeriesLabel(v=brand)
    ms.add_chart(ch, f"B{ms.max_row + 3}")


def sheet_about(wb, ratings):
    ab = wb.create_sheet("About")
    yrs = sorted({r["year"] for r in ratings})
    notes = [
        "Makes included: " + ", ".join(sorted({r["make"] for r in ratings})) + ". Add a make by adding its rows to the data/ CSV files.",
        "THIS WORKBOOK IS A GENERATED DISPLAY. Do not edit it: changes are lost on the next build.",
        "Source of truth: the CSV files in the data/ folder (see data/README.md). Edit those, then run:  py build_spreadsheet.py",
        f"Covers model years {yrs[0]}-{yrs[-1]}: {len(ratings)} model-year rows, "
        f"{sum(r['status'] == 'rated' for r in ratings)} with a Quality & Reliability score.",
        "Scores: J.D. Power consumer pages (jdpower.com/cars/<year>/<make>/<model>), read via search-engine copies of those pages "
        "because jdpower.com blocks automated access. Some copies are months old: check the Source link.",
        "Quality & Reliability (/100): J.D. Power owner-reported problems (initial quality + 3-year dependability). Higher = fewer problems.",
        "Labels (derived): Best 91+, Great 81-90, Average 70-80, Fair below 70.",
        "Blank score = J.D. Power showed no score ('Not rated') or none could be found.",
        "Notes saying prior-year data / redesign year: J.D. Power reused an earlier year's data for that score.",
        "J.D. Power's methods changed over the years, so compare scores far apart in time with care.",
        "VDS = Vehicle Dependability Study: problems per 100 three-year-old vehicles (PP100), lower is better.",
        "Generation data is US-market and was added from general knowledge, not J.D. Power.",
    ]
    ab.append(["Notes"])
    for n in notes:
        ab.append([n])
    style_header(ab, 1, "A2")
    ab.column_dimensions["A"].width = 130


def main():
    try:
        models, gens, ratings, vds = load()
    except DataError as e:
        print("Data problems found, spreadsheet not built:", *e.errors, sep="\n  ")
        sys.exit(1)
    makes = sorted({m for m, _ in models})
    wb = Workbook()
    last = sheet_latest(wb, models, gens, ratings)
    sheet_brand(wb, last, vds, makes)
    hlast = sheet_history(wb, gens, ratings)
    years = list(range(min(r["year"] for r in ratings), max(r["year"] for r in ratings) + 1))
    qr = sheet_matrix(wb, "Q&R by Year", "H", "Q&R", gens, ratings, hlast, years, makes)
    add_brand_chart(qr, years, makes)
    sheet_matrix(wb, "Overall by Year", "G", "Overall", gens, ratings, hlast, years, makes)
    sheet_about(wb, ratings)
    try:
        wb.save(OUT)
    except PermissionError:
        print(f"Could not write {OUT.name}: it is probably open in Excel. Close it and run again.")
        sys.exit(1)
    print(f"wrote {OUT.name}: {len(ratings)} rating rows from {DATA.name}/")


if __name__ == "__main__":
    main()
