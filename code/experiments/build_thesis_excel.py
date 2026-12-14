#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_thesis_excel.py
=====================

Φτιάχνει (ή ξαναφτιάχνει) το αρχείο ``benchmarks_thesis.xlsx`` από τα αρχεία
του φακέλου ``code/data/benchmarks/``.

Χρήση (από τον φάκελο thesis_source):

    python code/experiments/build_thesis_excel.py

ή με ρητές διαδρομές:

    python code/experiments/build_thesis_excel.py --benchmarks-dir code/data/benchmarks --output benchmarks_thesis.xlsx

Τι περιέχει το Excel
--------------------
* Φύλλα 1–4 (ορατά): μόνο τα δεδομένα που χρησιμοποιεί η διπλωματική, με
  παραπομπές σε πίνακες, σχήματα και σελίδες του thesis.
    1. Κλιμάκωση        (Πίνακας 4.3, Σχήματα 4.1–4.2)
    2. Ορθότητα         (Πίνακες 4.4–4.5, Σχήμα 4.3, §4.9.1)
    3. Σύγκριση 2022    (Σχήμα 4.4)
    4. Οικογένειες      (Σχήμα 4.5)
  Κάθε αριθμός είναι τύπος (formula) που διαβάζει ένα κρυφό φύλλο csv_*.
* Κρυφά φύλλα csv_*: πιστά αντίγραφα των CSV από τα οποία διαβάζουν τα φύλλα
  1–4. Ξαναγράφονται σε κάθε εκτέλεση. (Excel: δεξί κλικ σε καρτέλα → Επανεμφάνιση.)

Οι παραπομπές σε σελίδες αφορούν το thesis_final.pdf (26/9/2026) και είναι
σταθερές μέσα σε αυτό το script. Αν αλλάξει η αρίθμηση των σελίδων του thesis,
αλλάξτε τες εδώ.

Χρειάζεται μόνο την βιβλιοθήκη openpyxl (python -m pip install openpyxl).
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

try:
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, LineChart, Reference, ScatterChart, Series
    from openpyxl.chart.shapes import GraphicalProperties
    from openpyxl.drawing.line import LineProperties
    from openpyxl.formatting.rule import CellIsRule, FormulaRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
except ImportError:  # pragma: no cover - μήνυμα για τον χρήστη
    print("Λείπει η βιβλιοθήκη openpyxl. Τρέξτε:  python -m pip install openpyxl")
    sys.exit(1)

PROJECT_ROOT = Path(__file__).resolve().parents[1]          # .../thesis_source/code
DEFAULT_BENCH_DIR = PROJECT_ROOT / "data" / "benchmarks"
DEFAULT_OUTPUT = PROJECT_ROOT.parent / "benchmarks_thesis.xlsx"

# --------------------------------------------------------------------------------------
# Εμφάνιση
# --------------------------------------------------------------------------------------
FONT = "Arial"
NAVY = "1F3864"
GREY_TEXT = "595959"
BLUE_INPUT = "0000FF"
SERIES = ["2A78D6", "EB6834", "1BAF7A", "EDA100", "E87BA4", "008300"]  # σταθερή σειρά χρωμάτων
FILL_HEAD = PatternFill("solid", fgColor=NAVY)
FILL_META = PatternFill("solid", fgColor="EAF1FB")
FILL_OK = PatternFill("solid", fgColor="E2F0D9")
FILL_WARN = PatternFill("solid", fgColor="FFF2CC")
FILL_BAD = PatternFill("solid", fgColor="F8D7DA")
FILL_EXTRA = PatternFill("solid", fgColor="FFF7E6")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)

# --------------------------------------------------------------------------------------
# Κατάλογος όλων των αρχείων του φακέλου benchmarks και πού εμφανίζονται στο thesis
# --------------------------------------------------------------------------------------
S1, S2, S3, S4 = "1. Κλιμάκωση", "2. Ορθότητα", "3. Σύγκριση 2022", "4. Οικογένειες"

# Αρχεία του φακέλου benchmarks από τα οποία διαβάζουν τα φύλλα 1–4.
# (Τα υπόλοιπα αρχεία του φακέλου είναι αντίγραφα/φέτες για γραφήματα ή δεν
#  χρειάζονται στα φύλλα 1–4.)
CATALOG = [
    dict(file="runtime_scaling.csv", raw="csv_runtime_scaling"),
    dict(file="correctness_matrix.csv", raw="csv_correctness_matrix"),
    dict(file="correctness_summary.csv", raw="csv_correctness_summary"),
    dict(file="correctness_target_summary.csv", raw="csv_correctness_target"),
    dict(file="baseline_speedup_summary.csv", raw="csv_baseline_speedup"),
    dict(file="family_comparison.csv", raw="csv_family_comparison"),
    dict(file="family_target_summary.csv", raw="csv_family_target"),
]

SOLVER_INFO = {
    "solver_2026": ("solver-2026", "Ο κύριος επιλύτης της εργασίας (MCS → Init-Bonus → MCS-Ultra → επαλήθευση)."),
    "baseline_2022": ("baseline-2022", "Γραμμή τύπου MCS+ (2022): δύο περάσματα MCS, ισοπαλίες με βάση το πρώτο πέρασμα."),
    "plain_min": ("plain-min", "Απλός MCS που ξεκινά από τον στόχο· ισοπαλίες → μικρότερη ετικέτα. Χωρίς bonus."),
    "plain_max": ("plain-max", "Όπως το plain-min, αλλά ισοπαλίες → μεγαλύτερη ετικέτα."),
    "reference_late": ("reference-late", "Δεύτερο πέρασμα με ισοπαλίες υπέρ των «αργότερων» κορυφών (ίδια ιδέα με το MCS+)."),
    "reference_early": ("reference-early", "Όπως το reference-late, αλλά υπέρ των «νωρίτερων» — ο «λάθος» κανόνας ισοπαλιών."),
}
BASELINE_SOLVER_LABEL = {
    "mcs_ultra_2026": "Κύριος 2026",
    "mcs_plus_2022": "MCS+ 2022",
    "reference_anchor_late": "reference-late",
    "reference_anchor_early": "reference-early",
    "plain_target_max_label": "plain-max",
    "plain_target_min_label": "plain-min",
}


# --------------------------------------------------------------------------------------
# Φόρτωση δεδομένων
# --------------------------------------------------------------------------------------
_INT = re.compile(r"-?\d+")
_FLOAT = re.compile(r"-?(\d+\.\d*|\.\d+|\d+)([eE][-+]?\d+)?")


def _convert(value: str):
    if value == "True":
        return True
    if value == "False":
        return False
    if _INT.fullmatch(value):
        return int(value)
    if _FLOAT.fullmatch(value):
        return float(value)
    return value


class Table:
    """Ένα CSV φορτωμένο στη μνήμη + πού θα γραφτεί στο Excel."""

    def __init__(self, sheet: str, file: str, headers: list[str], rows: list[list]):
        self.sheet, self.file, self.headers, self.rows = sheet, file, headers, rows

    @property
    def n(self) -> int:
        return len(self.rows)

    def col(self, header: str) -> str:
        if header not in self.headers:
            raise KeyError(f"Η στήλη '{header}' λείπει από το {self.file}")
        return get_column_letter(self.headers.index(header) + 1)

    def cell(self, header: str, i: int) -> str:
        return f"{self.sheet}!${self.col(header)}${i + 2}"

    def rng(self, header: str) -> str:
        c = self.col(header)
        return f"{self.sheet}!${c}$2:${c}${max(self.n, 1) + 1}"

    def value(self, header: str, i: int):
        return self.rows[i][self.headers.index(header)]

    def find(self, **criteria) -> int | None:
        for i in range(self.n):
            if all(self.value(k, i) == v for k, v in criteria.items()):
                return i
        return None

    def find_all(self, **criteria) -> list[int]:
        return [i for i in range(self.n) if all(self.value(k, i) == v for k, v in criteria.items())]


def load_csv(path: Path) -> tuple[list[str], list[list]]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        headers = next(reader)
        rows = [[_convert(v) for v in row] for row in reader if row]
    return headers, rows


# --------------------------------------------------------------------------------------
# Βοηθητικά για τύπους
# --------------------------------------------------------------------------------------
class X(str):
    """Κομμάτι τύπου (όχι κείμενο)."""


def _lit(text: str) -> str:
    # Το Excel δέχεται έως 255 χαρακτήρες ανά σταθερό κείμενο μέσα σε τύπο.
    text = text.replace('"', '""')
    chunks = [text[i:i + 200] for i in range(0, len(text), 200)] or [""]
    return "&".join(f'"{c}"' for c in chunks)


def fjoin(*parts) -> str:
    """Φτιάχνει τύπο ="κείμενο"&τιμή&"κείμενο"…"""
    out = []
    for p in parts:
        out.append(str(p) if isinstance(p, X) else _lit(str(p)))
    return "=" + "&".join(out)



# --------------------------------------------------------------------------------------
# Βοηθητικά για μορφοποίηση
# --------------------------------------------------------------------------------------
def put(ws, row, col, value, fmt=None, bold=False, color=None, fill=None, align=None, border=True, size=10, italic=False):
    c = ws.cell(row=row, column=col, value=value)
    c.font = Font(name=FONT, size=size, bold=bold, italic=italic, color=color)
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    if align:
        c.alignment = align
    if border:
        c.border = BOX
    return c


def merged_text(ws, row, col1, col2, text, bold=False, italic=False, color=None, fill=None, size=10, height=None):
    ws.merge_cells(start_row=row, start_column=col1, end_row=row, end_column=col2)
    c = ws.cell(row=row, column=col1, value=text)
    c.font = Font(name=FONT, size=size, bold=bold, italic=italic, color=color)
    c.alignment = WRAP
    if fill:
        for cc in range(col1, col2 + 1):
            ws.cell(row=row, column=cc).fill = fill
    if height:
        ws.row_dimensions[row].height = height
    return c


def est_height(text: str, width_chars: float, line=13.5, min_lines=1) -> float:
    lines = 0
    for para in str(text).split("\n"):
        lines += max(1, int(len(para) / max(width_chars, 1)) + 1)
    return max(min_lines, lines) * line


def title_block(ws, title, what, source, refs, span, extra=None):
    ws.sheet_view.showGridLines = False
    c = ws.cell(row=1, column=1, value=title)
    c.font = Font(name=FONT, size=14, bold=True, color=NAVY)
    ws.row_dimensions[1].height = 22
    width = sum((ws.column_dimensions[get_column_letter(i)].width or 10) for i in range(2, span + 1))
    rows = [("Τι δείχνει", what), ("Πηγή δεδομένων", source), ("Στο thesis", refs)]
    if extra:
        rows.append(extra)
    r = 3
    for label, text in rows:
        put(ws, r, 1, label, bold=True, fill=FILL_META, align=WRAP)
        merged_text(ws, r, 2, span, text, fill=FILL_META)
        for cc in range(1, span + 1):
            ws.cell(row=r, column=cc).border = BOX
        ws.row_dimensions[r].height = est_height(text if not str(text).startswith("=") else "x" * 120, width * 1.1)
        r += 1
    return r + 1


def section(ws, row, text, span):
    c = ws.cell(row=row, column=1, value=text)
    c.font = Font(name=FONT, size=11, bold=True, color=NAVY)
    for cc in range(1, span + 1):
        ws.cell(row=row, column=cc).border = Border(bottom=Side(style="medium", color=NAVY))
    ws.row_dimensions[row].height = 18
    return row + 1


def header_row(ws, row, labels, col0=1, height=30):
    for j, label in enumerate(labels):
        put(ws, row, col0 + j, label, bold=True, color="FFFFFF", fill=FILL_HEAD, align=CENTER)
    ws.row_dimensions[row].height = height
    return row + 1


def note(ws, row, text, span, height=None):
    width = sum((ws.column_dimensions[get_column_letter(i)].width or 10) for i in range(1, span + 1))
    merged_text(ws, row, 1, span, text, italic=True, color=GREY_TEXT,
                height=height or est_height(text, width * 1.1))
    return row + 1


def widths(ws, values):
    for i, w in enumerate(values, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def style_chart(chart, title, x_title, y_title, y_fmt="0.0"):
    chart.title = title
    chart.style = 2
    chart.height = 8.0
    chart.width = 16.5
    chart.x_axis.title = x_title
    chart.y_axis.title = y_title
    chart.y_axis.number_format = y_fmt
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.legend.position = "b"
    chart.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill="E0E0E0"))


def color_series(s, color, line=False, dash=None, marker=True):
    if line:
        s.graphicalProperties.line.solidFill = color
        s.graphicalProperties.line.width = 22000
        s.smooth = False
        if dash:
            s.graphicalProperties.line.dashStyle = dash
        if marker:
            s.marker.symbol = "circle"
            s.marker.size = 7
            s.marker.graphicalProperties = GraphicalProperties(solidFill=color)
            s.marker.graphicalProperties.line.solidFill = color
    else:
        s.graphicalProperties.solidFill = color
        s.graphicalProperties.line.solidFill = "FFFFFF"


def check_formatting(ws, rng):
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"✓"'], fill=FILL_OK))
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"≈"'], fill=FILL_WARN))
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"✗"'], fill=FILL_BAD))
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"ΟΧΙ"'], fill=FILL_BAD))


def missing(ws, row, files):
    put(ws, row, 1, "Λείπει: " + ", ".join(files) + " — τρέξτε ξανά τα benchmarks (--suite full).",
        bold=True, color="C00000", border=False)
    return row + 2


# --------------------------------------------------------------------------------------
# Φύλλα csv_* (πιστά αντίγραφα)
# --------------------------------------------------------------------------------------
def write_raw(wb, t: Table):
    ws = wb.create_sheet(t.sheet)
    ws.sheet_properties.tabColor = "A6A6A6"
    ws.append(t.headers)
    for row in t.rows:
        ws.append(row)
    for j, h in enumerate(t.headers, start=1):
        c = ws.cell(row=1, column=j)
        c.font = Font(name=FONT, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="7F7F7F")
        c.alignment = CENTER
        longest = max([len(str(h))] + [len(str(r[j - 1])) for r in t.rows[:200]])
        ws.column_dimensions[get_column_letter(j)].width = min(max(10, longest + 2), 45)
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.font = Font(name=FONT, size=10)
    ws.freeze_panes = "A2"
    if t.n:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(t.headers))}{t.n + 1}"
    return ws


# --------------------------------------------------------------------------------------
# 1. Κλιμάκωση
# --------------------------------------------------------------------------------------
def build_scaling(wb, T):
    ws = wb.create_sheet(S1)
    widths(ws, [11, 13, 13, 15, 15, 14, 14, 3])
    span = 7
    S = T.get("runtime_scaling.csv")
    reps = X(S.cell("repetitions", 0)) if S and S.n else "?"
    r = title_block(
        ws, "1. Κλιμάκωση: μεγαλώνει ο χρόνος γραμμικά με το μέγεθος του γράφου;",
        "Αν ο αλγόριθμος είναι γραμμικός, όταν το n + m διπλασιάζεται, ο χρόνος πρέπει περίπου να διπλασιάζεται. "
        "Άρα η στήλη ms / (n + m) πρέπει να μένει περίπου σταθερή.",
        "runtime_scaling.csv  (το runtime_breakdown.csv είναι πανομοιότυπο αντίγραφο και δεν χρειάζεται)",
        "Πίνακας 4.3 (σ. 29) · Σχήμα 4.1 (σ. 29) · Σχήμα 4.2 (σ. 30) · §4.6 (σ. 30) · §4.11 (σ. 39) · §5.2 (σ. 41)",
        span,
        extra=("Ρυθμίσεις", fjoin("Οικογένεια random_sparse, μόνο θετικοί στόχοι, ", reps,
                                   " επαναλήψεις ανά μέγεθος (benchmarking.py → run_runtime_scaling).")),
    )
    if not S or not S.n:
        return missing(ws, r, ["runtime_scaling.csv"])

    r = section(ws, r, "Πίνακας 4.3 + Σχήμα 4.1 — συνολικός χρόνος ανά μέγεθος (σ. 29)", span)
    head = r
    r = header_row(ws, r, ["n", "m (μ.ο.)", "n + m (μ.ο.)", "Συνολικός χρόνος (ms)", "Τυπ. απόκλιση (ms)",
                           "ms / (n + m)", "Διακύμανση (τυπ. απόκλ. / μ.ο.)"], height=42)
    first = r
    for i in range(S.n):
        put(ws, r, 1, f"={S.cell('n', i)}", "0")
        put(ws, r, 2, f"={S.cell('mean_m', i)}", "0.0")
        put(ws, r, 3, f"={S.cell('mean_n_plus_m', i)}", "#,##0.0")
        put(ws, r, 4, f"={S.cell('mean_total_ms', i)}", "0.00")
        put(ws, r, 5, f"={S.cell('std_total_ms', i)}", "0.00")
        put(ws, r, 6, f"={S.cell('mean_ms_per_unit', i)}", "0.00000")
        put(ws, r, 7, f"=IFERROR(E{r}/D{r},0)", "0.0%")
        r += 1
    last = r - 1
    r += 1
    put(ws, r, 1, "Το n + m μεγάλωσε", bold=True, border=False)
    put(ws, r, 4, f"=C{last}/C{first}", '0.0"×"', bold=True)
    r += 1
    put(ws, r, 1, "Ο χρόνος μεγάλωσε", bold=True, border=False)
    put(ws, r, 4, f"=D{last}/D{first}", '0.0"×"', bold=True)
    r += 1
    put(ws, r, 1, "ms/(n+m): μέγιστο ÷ ελάχιστο", bold=True, border=False)
    put(ws, r, 4, f"=MAX(F{first}:F{last})/MIN(F{first}:F{last})", '0.00"×"', bold=True)
    r += 1
    r = note(ws, r, "Ανάγνωση: αν ο χρόνος μεγαλώνει περίπου όσο και το n + m, ο αλγόριθμος συμπεριφέρεται γραμμικά. "
                    "Ένας λόγος μέγιστο/ελάχιστο κοντά στο 1 σημαίνει σταθερό κόστος ανά ακμή/κορυφή· "
                    "ένας τετραγωνικός αλγόριθμος θα έδινε λόγο ≈ 68 σε αυτό το εύρος.", span)

    ch = ScatterChart()
    style_chart(ch, "Σχήμα 4.1 — Συνολικός χρόνος ως προς n + m", "n + m", "ms", "0")
    ch.x_axis.number_format = "#,##0"
    s = Series(Reference(ws, min_col=4, min_row=first, max_row=last),
               Reference(ws, min_col=3, min_row=first, max_row=last), title="Κύριος επιλύτης 2026")
    color_series(s, SERIES[0], line=True)
    ch.series.append(s)
    ch.legend = None
    ws.add_chart(ch, f"I{head}")

    r += 1
    r = section(ws, r, "Σχήμα 4.2 — χρόνος ανά στάδιο του αλγορίθμου (σ. 30)", span)
    head2 = r
    r = header_row(ws, r, ["n", "MCS (ms)", "Init-Bonus (ms)", "MCS-Ultra (ms)", "Επαλήθευση (ms)",
                           "Σύνολο (ms)", "Μερίδιο Init-Bonus"], height=30)
    f2 = r
    for i in range(S.n):
        put(ws, r, 1, f"={S.cell('n', i)}", "0")
        put(ws, r, 2, f"={S.cell('mean_mcs_ms', i)}", "0.00")
        put(ws, r, 3, f"={S.cell('mean_bonus_ms', i)}", "0.00")
        put(ws, r, 4, f"={S.cell('mean_ultra_ms', i)}", "0.00")
        put(ws, r, 5, f"={S.cell('mean_validation_ms', i)}", "0.00")
        put(ws, r, 6, f"={S.cell('mean_total_ms', i)}", "0.00")
        put(ws, r, 7, f"=IFERROR(C{r}/F{r},0)", "0%")
        r += 1
    l2 = r - 1
    r += 1
    put(ws, r, 1, "Η Init-Bonus είναι το βαρύτερο στάδιο σε", bold=True, border=False)
    put(ws, r, 5, f'=SUMPRODUCT((C{f2}:C{l2}>=B{f2}:B{l2})*(C{f2}:C{l2}>=D{f2}:D{l2})*(C{f2}:C{l2}>=E{f2}:E{l2}))'
                  f'&" από "&COUNT(A{f2}:A{l2})&" μεγέθη"', bold=True)
    r += 1
    r = note(ws, r, "Σύνολο = άθροισμα των 4 σταδίων (έτσι το υπολογίζει ο κώδικας). Δεν περιλαμβάνει τους προκαταρκτικούς "
                    "ελέγχους μιας πλήρους κλήσης του επιλύτη (έλεγχος χορδικότητας, απομόνωση συνιστώσας).", span)

    ch2 = BarChart()
    ch2.type = "col"
    ch2.grouping = "stacked"
    ch2.overlap = 100
    ch2.gapWidth = 60
    style_chart(ch2, "Σχήμα 4.2 — Χρόνος ανά στάδιο", "n", "ms", "0")
    ch2.add_data(Reference(ws, min_col=2, max_col=5, min_row=f2 - 1, max_row=l2), titles_from_data=True)
    ch2.set_categories(Reference(ws, min_col=1, min_row=f2, max_row=l2))
    for s, colr in zip(ch2.series, SERIES):
        color_series(s, colr)
    ws.add_chart(ch2, f"I{head2}")
    return r


# --------------------------------------------------------------------------------------
# 2. Ορθότητα
# --------------------------------------------------------------------------------------
def build_correctness(wb, T):
    ws = wb.create_sheet(S2)
    widths(ws, [17, 50, 12, 12, 13, 13, 3])
    span = 6
    CS, CT, CM = T.get("correctness_summary.csv"), T.get("correctness_target_summary.csv"), T.get("correctness_matrix.csv")
    r = title_block(
        ws, "2. Ορθότητα: απαντά σωστά ο επιλύτης;",
        "Σε μικρούς γράφους (n = 6, 8) μπορούμε να βρούμε τη σωστή απάντηση δοκιμάζοντας ΟΛΕΣ τις διατάξεις MCS. "
        "Εδώ φαίνεται πόσο συχνά κάθε επιλύτης συμφωνεί με αυτή την «ακριβή» απάντηση.",
        "correctness_summary.csv · correctness_target_summary.csv · correctness_matrix.csv  "
        "(το correctness_summary_display.csv είναι αντίγραφο για το γράφημα)",
        "Πίνακας 4.4 (σ. 31) · Σχήμα 4.3 (σ. 31) · Πίνακας 4.5 (σ. 32) · §4.7 (σ. 31–32) · §4.9.1 (σ. 35–36) · §4.11 (σ. 39)",
        span,
    )
    if not (CS and CT and CM):
        return missing(ws, r, [f for f, t in [("correctness_summary.csv", CS), ("correctness_target_summary.csv", CT),
                                              ("correctness_matrix.csv", CM)] if not t])

    r = section(ws, r, "Πίνακας 4.4 + Σχήμα 4.3 — συνολική εικόνα (σ. 31)", span)
    head = r
    r = header_row(ws, r, ["Επιλύτης", "Τι είναι", "Περιπτώσεις", "Συμφωνία", "Ανάκληση θετικών", "Ειδικότητα αρνητικών"])
    first = r
    for i in range(CS.n):
        name = CS.value("solver_name", i)
        put(ws, r, 1, f'=SUBSTITUTE({CS.cell("solver_name", i)},"_","-")', bold=True)
        put(ws, r, 2, SOLVER_INFO.get(name, ("", ""))[1], align=WRAP)
        put(ws, r, 3, f"={CS.cell('total_cases', i)}", "0")
        put(ws, r, 4, f"={CS.cell('agreement_rate', i)}", "0.000")
        put(ws, r, 5, f"={CS.cell('positive_recall', i)}", "0.000")
        put(ws, r, 6, f"={CS.cell('negative_specificity', i)}", "0.000")
        ws.row_dimensions[r].height = 27
        r += 1
    last = r - 1
    r = note(ws, r,
             "Συμφωνία = ποσοστό περιπτώσεων με σωστή απάντηση. Ανάκληση θετικών = από τις κορυφές που ΜΠΟΡΟΥΝ να βγουν "
             "τελευταίες, πόσες βρήκε. Ειδικότητα αρνητικών = από όσες ΔΕΝ μπορούν, πόσες απέρριψε σωστά. "
             "Παράδειγμα: ένας συναγερμός που δεν χτυπά ποτέ δεν κάνει ποτέ ψεύτικο συναγερμό (ειδικότητα 1.0), "
             "αλλά χάνει κάθε φωτιά (ανάκληση 0.0) — ακριβώς αυτό κάνουν τα plain-min / plain-max.", span)

    ch = BarChart()
    ch.type = "col"
    ch.grouping = "clustered"
    ch.gapWidth = 80
    ch.overlap = -10
    style_chart(ch, "Σχήμα 4.3 — Ορθότητα ανά επιλύτη", "", "", "0.0")
    ch.y_axis.scaling.min = 0
    ch.y_axis.scaling.max = 1.05
    ch.add_data(Reference(ws, min_col=4, max_col=6, min_row=first - 1, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=first, max_row=last))
    for s, colr in zip(ch.series, SERIES):
        color_series(s, colr)
    ws.add_chart(ch, f"H{head}")

    r += 1
    r = section(ws, r, "Πίνακας 4.5 — συμφωνία ανά κατηγορία στόχου (σ. 32)", span)
    kinds = [("positive_end_vertex", "Θετικοί στόχοι"), ("negative_simplicial", "Αρνητικοί simplicial"),
             ("negative_non_simplicial", "Αρνητικοί μη simplicial")]
    r = header_row(ws, r, ["Επιλύτης", "", *[k[1] for k in kinds], ""])
    put(ws, r, 1, "Πλήθος περιπτώσεων", italic=True)
    put(ws, r, 2, "(πόσες περιπτώσεις έχει κάθε κατηγορία)", italic=True, color=GREY_TEXT)
    for j, (kind, _) in enumerate(kinds):
        i = CT.find(solver_name="solver_2026", target_kind=kind)
        put(ws, r, 3 + j, f"={CT.cell('total_cases', i)}" if i is not None else "—", "0", italic=True)
    r += 1
    for i in range(CS.n):
        name = CS.value("solver_name", i)
        put(ws, r, 1, f'=SUBSTITUTE({CS.cell("solver_name", i)},"_","-")', bold=True)
        put(ws, r, 2, "")
        for j, (kind, _) in enumerate(kinds):
            k = CT.find(solver_name=name, target_kind=kind)
            put(ws, r, 3 + j, f"={CT.cell('agreement_rate', k)}" if k is not None else "—", "0.000")
        r += 1
    r = note(ws, r, "Η στήλη «Ποσοστό θετικής απόφασης» του Πίνακα 4.5 δεν προσθέτει πληροφορία: στους θετικούς στόχους "
                    "ισούται με τη συμφωνία, στους αρνητικούς με 1 − συμφωνία. Γι' αυτό παραλείπεται εδώ.", span)

    r += 1
    r = section(ws, r, "Από πού βγαίνουν οι 392 περιπτώσεις (§4.9.1, σ. 35–36) — μετρημένο από το correctness_matrix.csv", span)
    r = header_row(ws, r, ["Μέτρηση", "Τι μετράει", "Από τα δεδομένα", "Στο thesis", "Ταιριάζει;", ""])
    fam, nn, seed, kind = CM.rng("family"), CM.rng("n"), CM.rng("seed"), CM.rng("target_kind")
    rows = [
        ("Περιπτώσεις", "Γραμμές του correctness_matrix.csv", f"=COUNTA({fam})", 392),
        ("Οικογένειες", "Διαφορετικές οικογένειες γράφων", f"=SUMPRODUCT(1/COUNTIF({fam},{fam}))", 7),
        ("Μεγέθη n", "Διαφορετικά μεγέθη γράφων", f"=SUMPRODUCT(1/COUNTIF({nn},{nn}))", 2),
        ("Seeds", "Διαφορετικές τιμές εκκίνησης της γεννήτριας", f"=SUMPRODUCT(1/COUNTIF({seed},{seed}))", 4),
        ("Γράφοι", "Διαφορετικοί συνδυασμοί οικογένεια × n × seed",
         f"=SUMPRODUCT(1/COUNTIFS({fam},{fam},{nn},{nn},{seed},{seed}))", 56),
        ("Με n = 6", "28 γράφοι × 6 κορυφές", f"=COUNTIF({nn},6)", 168),
        ("Με n = 8", "28 γράφοι × 8 κορυφές", f"=COUNTIF({nn},8)", 224),
        ("Θετικές", "Κορυφές που ΜΠΟΡΟΥΝ να βγουν τελευταίες", f'=COUNTIF({kind},"positive_end_vertex")', 226),
        ("Αρνητικές simplicial", "Simplicial κορυφές που ΔΕΝ μπορούν — η δύσκολη κατηγορία",
         f'=COUNTIF({kind},"negative_simplicial")', 14),
        ("Αρνητικές μη simplicial", "Μη simplicial κορυφές — απορρίπτονται αμέσως",
         f'=COUNTIF({kind},"negative_non_simplicial")', 152),
        ("solver-2026 σωστός", "Περιπτώσεις όπου η απόφαση = ακριβής απάντηση",
         f"=SUMPRODUCT(--({CM.rng('solver_2026_decision')}={CM.rng('exact_decision')}))", 392),
    ]
    c0 = r
    for label, what, formula, thesis in rows:
        put(ws, r, 1, label, bold=True)
        put(ws, r, 2, what, align=WRAP)
        put(ws, r, 3, formula, "0")
        put(ws, r, 4, thesis, "0", color=BLUE_INPUT)
        put(ws, r, 5, f'=IF(ROUND(C{r},6)=D{r},"✓","✗")', align=CENTER)
        r += 1
    check_formatting(ws, f"E{c0}:E{r - 1}")
    r = note(ws, r, "Μπλε = αριθμός όπως γράφεται στο κείμενο του thesis. Μαύρο = τύπος που μετράει τις γραμμές του CSV.", span)
    return r


# --------------------------------------------------------------------------------------
# 3. Σύγκριση με τη γραμμή 2022 και τις άλλες γραμμές αναφοράς
# --------------------------------------------------------------------------------------
def build_baselines(wb, T):
    ws = wb.create_sheet(S3)
    widths(ws, [13, 15, 14, 14, 14, 14, 3])
    span = 6
    B = T.get("baseline_speedup_summary.csv")
    r = title_block(
        ws, "3. Σύγκριση: πόσο γρήγορος είναι σε σχέση με τις άλλες μεθόδους;",
        "Λόγος = χρόνος της άλλης μεθόδου ÷ χρόνος του κύριου επιλύτη 2026. Πάνω από 1: η άλλη μέθοδος είναι πιο αργή. "
        "Κάτω από 1: είναι πιο γρήγορη. Μόνο θετικοί στόχοι.",
        "baseline_speedup_summary.csv  (το baseline_speedup_random_sparse.csv του Σχ. 4.4 είναι απλώς φέτα του)",
        "Σχήμα 4.4 (σ. 33) · §4.8 (σ. 34) · Πίνακας 4.6 (σ. 32–33, ρόλος κάθε γραμμής)",
        span,
    )
    if not B or not B.n:
        return missing(ws, r, ["baseline_speedup_summary.csv"])

    fam = "random_sparse"
    ns = sorted({B.value("n", i) for i in B.find_all(family=fam)})
    r = section(ws, r, "Σχήμα 4.4 — οικογένεια random_sparse (σ. 33)", span)
    head = r
    solvers = ["mcs_ultra_2026", "mcs_plus_2022", "reference_anchor_late", "plain_target_max_label"]
    r = header_row(ws, r, ["n", "Χρόνος κύριου 2026 (ms)"] + [BASELINE_SOLVER_LABEL[s] for s in solvers])
    first = r
    for n in ns:
        put(ws, r, 1, n, "0")
        i0 = B.find(family=fam, n=n, solver_name="mcs_ultra_2026")
        put(ws, r, 2, f"={B.cell('mean_runtime_ms', i0)}" if i0 is not None else "—", "0.00")
        for j, s in enumerate(solvers):
            i = B.find(family=fam, n=n, solver_name=s)
            put(ws, r, 3 + j, f"={B.cell('relative_to_mcs_ultra', i)}" if i is not None else "—", "0.00")
        r += 1
    last = r - 1
    for rr in range(first, last + 1):
        ws.cell(row=rr, column=1).value = f"={B.cell('n', B.find(family=fam, n=ws.cell(row=rr, column=1).value, solver_name='mcs_ultra_2026'))}"
    ws.conditional_formatting.add(f"D{first}:F{last}", CellIsRule(operator="lessThan", formula=["1"], fill=FILL_BAD))
    ws.conditional_formatting.add(f"D{first}:F{last}", CellIsRule(operator="greaterThan", formula=["1"], fill=FILL_OK))
    r = note(ws, r, "Πράσινο: η μέθοδος είναι πιο αργή από τον κύριο επιλύτη. Κόκκινο: είναι πιο γρήγορη. "
                    "Προσοχή: τα plain-* είναι γρήγορα αλλά απαντούν λάθος σε κάθε θετική περίπτωση (φύλλο 2).", span)

    ch = LineChart()
    style_chart(ch, "Σχήμα 4.4 — Λόγος χρόνου προς τον κύριο 2026 (random_sparse)", "n", "λόγος", "0.0")
    ch.y_axis.scaling.min = 0
    ch.add_data(Reference(ws, min_col=3, max_col=6, min_row=first - 1, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=first, max_row=last))
    for k, (s, colr) in enumerate(zip(ch.series, ["404040"] + SERIES[:3])):
        color_series(s, colr, line=True, dash="dash" if k == 0 else None)
    ws.add_chart(ch, f"H{head}")

    r += 1
    fams = []
    for i in range(B.n):
        f = B.value("family", i)
        if f not in fams:
            fams.append(f)
    all_ns = sorted({B.value("n", i) for i in range(B.n)})
    r = section(ws, r, "ΕΚΤΟΣ thesis — λόγος MCS+ 2022 ÷ κύριος 2026 σε ΟΛΕΣ τις οικογένειες", span)
    r = note(ws, r, "Το Σχ. 4.4 δείχνει μόνο τα random_sparse. Εδώ φαίνονται και οι υπόλοιπες οικογένειες του ίδιου αρχείου — "
                    "χρήσιμο αν η επιτροπή ρωτήσει «ισχύει το ίδιο παντού;».", span)
    r = header_row(ws, r, ["n"] + fams)
    f2 = r
    for n in all_ns:
        put(ws, r, 1, n, "0", fill=FILL_EXTRA)
        for j, f in enumerate(fams):
            i = B.find(family=f, n=n, solver_name="mcs_plus_2022")
            put(ws, r, 2 + j, f"={B.cell('relative_to_mcs_ultra', i)}" if i is not None else "—", "0.00", fill=FILL_EXTRA)
        r += 1
    l2 = r - 1
    put(ws, r, 1, "Η 2022 ταχύτερη σε", bold=True, align=WRAP)
    for j in range(len(fams)):
        c = get_column_letter(2 + j)
        put(ws, r, 2 + j, f'=COUNTIF({c}{f2}:{c}{l2},"<1")&" / "&COUNT({c}{f2}:{c}{l2})', align=CENTER, bold=True)
    ws.row_dimensions[r].height = 30
    r += 1
    rng = f"B{f2}:{get_column_letter(1 + len(fams))}{l2}"
    ws.conditional_formatting.add(rng, CellIsRule(operator="lessThan", formula=["1"], fill=FILL_BAD))
    ws.conditional_formatting.add(rng, CellIsRule(operator="greaterThanOrEqual", formula=["1"], fill=FILL_OK))
    r = note(ws, r, "Κόκκινο (< 1): η γραμμή 2022 είναι ταχύτερη. Στα split graphs είναι ταχύτερη σε όλα τα μεγέθη. "
                    "Πιθανή εξήγηση: στον κώδικα το δεύτερο πέρασμα της γραμμής 2022 (priority_scored_search) σαρώνει "
                    "σε κάθε βήμα όλες τις υπόλοιπες κορυφές (≈ n² βήματα). Αυτό βαραίνει στους αραιούς γράφους όσο "
                    "μεγαλώνει το n, αλλά όχι στους πυκνούς split, όπου το m είναι ήδη της τάξης του n².", span)
    return r


# --------------------------------------------------------------------------------------
# 4. Οικογένειες γράφων
# --------------------------------------------------------------------------------------
def build_families(wb, T):
    ws = wb.create_sheet(S4)
    widths(ws, [19, 13, 13, 13, 14, 14, 3])
    span = 6
    FT, FC = T.get("family_target_summary.csv"), T.get("family_comparison.csv")
    r = title_block(
        ws, "4. Οικογένειες γράφων: αλλάζει η συμπεριφορά ανάλογα με τον τύπο του γράφου;",
        "Για κάθε οικογένεια (n = 128): χρόνος για θετικούς στόχους (η κορυφή ΜΠΟΡΕΙ να βγει τελευταία) και για αρνητικούς. "
        "Οι αρνητικοί είναι φθηνότεροι γιατί απορρίπτονται νωρίς.",
        "family_target_summary.csv · family_comparison.csv  "
        "(τα family_target_128*.csv του Σχ. 4.5 είναι φέτες του family_target_summary.csv)",
        "Σχήμα 4.5 (σ. 34) · §4.8 (σ. 34) · Πίνακας 4.2 (σ. 27, ποιες οικογένειες) · §4.11 (σ. 39)",
        span,
    )
    if not FT or not FT.n:
        return missing(ws, r, ["family_target_summary.csv"])
    n_sel = 128 if FT.find(n=128) is not None else max(FT.value("n", i) for i in range(FT.n))

    r = section(ws, r, f"Σχήμα 4.5 — θετικοί vs αρνητικοί στόχοι, n = {n_sel} (σ. 34)", span)
    head = r
    r = header_row(ws, r, ["Οικογένεια", "Θετικοί (ms)", "Αρνητικοί (ms)", "Θετικοί ÷ Αρνητικοί",
                           "Απόφαση «ναι» στους θετικούς", "Απόφαση «ναι» στους αρνητικούς"], height=42)
    first = r
    for i in FT.find_all(n=n_sel):
        put(ws, r, 1, f"={FT.cell('family', i)}", bold=True)
        put(ws, r, 2, f"={FT.cell('positive_runtime_ms', i)}", "0.00")
        put(ws, r, 3, f"={FT.cell('negative_runtime_ms', i)}", "0.00")
        put(ws, r, 4, f"=IFERROR(B{r}/C{r},0)", '0.0"×"')
        put(ws, r, 5, f"={FT.cell('positive_decision_rate', i)}", "0.0")
        put(ws, r, 6, f"={FT.cell('negative_decision_rate', i)}", "0.0")
        r += 1
    last = r - 1
    r = note(ws, r, "Η οικογένεια complete δεν εμφανίζεται στο Σχ. 4.5: σε πλήρη γράφο κάθε κορυφή μπορεί να βγει τελευταία, "
                    "άρα δεν υπάρχει αρνητικός στόχος. Απόφαση 1.0 / 0.0 = όλοι οι θετικοί αναγνωρίστηκαν, κανένας αρνητικός.", span)

    ch = BarChart()
    ch.type = "col"
    ch.grouping = "clustered"
    ch.gapWidth = 80
    ch.overlap = -10
    style_chart(ch, f"Σχήμα 4.5 — Θετικοί vs αρνητικοί στόχοι (n = {n_sel})", "", "ms", "0")
    ch.add_data(Reference(ws, min_col=2, max_col=3, min_row=first - 1, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=first, max_row=last))
    for s, colr in zip(ch.series, SERIES):
        color_series(s, colr)
    ws.add_chart(ch, f"H{head}")

    if FC and FC.n:
        r += 1
        r = section(ws, r, f"ΕΚΤΟΣ thesis — κόστος ανά (n + m), θετικοί στόχοι, n = {n_sel}", span)
        r = note(ws, r, "Απαντά στην ερώτηση «ισχύει η γραμμικότητα και σε πυκνούς γράφους;». Ο Πίνακας 4.3 μετρά μόνο αραιούς "
                        "(random_sparse). Εδώ φαίνεται ότι στους πυκνούς (split, m ≈ 5.000) το κόστος ανά μονάδα είναι "
                        "μικρότερο, όχι μεγαλύτερο. Χρόνοι πλήρους κλήσης του επιλύτη (όχι μόνο των 4 σταδίων).", span)
        r = header_row(ws, r, ["Οικογένεια", "m (μ.ο.)", "n + m", "Χρόνος (ms)", "ms / (n + m)", ""])
        f2 = r
        for i in FC.find_all(n=n_sel, target_kind="positive_end_vertex"):
            put(ws, r, 1, f"={FC.cell('family', i)}", bold=True, fill=FILL_EXTRA)
            put(ws, r, 2, f"={FC.cell('mean_m', i)}", "#,##0.0", fill=FILL_EXTRA)
            put(ws, r, 3, f"={FC.cell('n', i)}+B{r}", "#,##0.0", fill=FILL_EXTRA)
            put(ws, r, 4, f"={FC.cell('mean_runtime_ms', i)}", "0.00", fill=FILL_EXTRA)
            put(ws, r, 5, f"=IFERROR(D{r}/C{r},0)", "0.00000", fill=FILL_EXTRA)
            if FC.value("family", i) == "complete":
                put(ws, r, 6, "συντόμευση*", italic=True, color=GREY_TEXT, border=False)
            r += 1
        r = note(ws, r, "* complete: ο κώδικας (end_vertex.py) απαντά αμέσως «ναι» χωρίς να τρέξει MCS-Ultra, "
                        "άρα ο χρόνος του δεν μετράει τον αλγόριθμο.", span)
    return r


# --------------------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------------------
def main(argv=None):
    parser = argparse.ArgumentParser(description="Φτιάχνει το benchmarks_thesis.xlsx από τον φάκελο benchmarks.")
    parser.add_argument("--benchmarks-dir", type=Path, default=DEFAULT_BENCH_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    bench = args.benchmarks_dir.resolve()
    if not bench.is_dir():
        print(f"Δεν βρέθηκε ο φάκελος: {bench}")
        return 1

    T: dict[str, Table] = {}
    for cat in CATALOG:
        p = bench / cat["file"]
        if not p.exists():
            print(f"  ! λείπει: {cat['file']}")
            continue
        headers, rows = load_csv(p)
        T[cat["file"]] = Table(cat["raw"], cat["file"], headers, rows)

    wb = Workbook()
    default = wb.active
    build_scaling(wb, T)
    build_correctness(wb, T)
    build_baselines(wb, T)
    build_families(wb, T)
    wb.remove(default)
    for cat in CATALOG:
        t = T.get(cat["file"])
        if t:
            write_raw(wb, t).sheet_state = "hidden"

    for ws in wb.worksheets:
        ws.page_setup.orientation = "landscape"
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    wb.active = 0
    wb.calculation.fullCalcOnLoad = True
    out = args.output.resolve()
    try:
        wb.save(out)
    except PermissionError:
        print(f"Δεν μπορώ να γράψω το {out}. Μήπως είναι ανοιχτό στο Excel; Κλείστε το και ξανατρέξτε.")
        return 1
    print(f"OK: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
