"""
Exportar e importar la matriz SURVEY como Excel.

Hojas:
  - SURVEY: la matriz editable
  - INFO  : parámetros del proyecto (PDF + usuario)
  - CONFIG: condiciones (omega, pared limitante, controlador, paradas)

import_survey_excel devuelve un dict con:
  - df:     DataFrame con la matriz survey
  - info:   dict con parámetros numéricos (PDF + usuario)
  - config: dict con condiciones (puede estar vacío si Excel antiguo)
"""
import io
import re
import pandas as pd
import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side

from core.num import num

SURVEY_COLS = ["WR", "FR", "OR", "WL", "FL", "OL"]

# Condiciones del proyecto que se guardan en hoja CONFIG
CONFIG_KEYS = [
    "OMEGA_SIDE", "WALL_LIMITING", "WALL_STOP", "WALL_SIDE",
    "OFFSET_SIDE", "CTRL_IN_FRAME", "CTRL_SIDE", "NS",
]

_HEADER_FILL = PatternFill("solid", fgColor="1A3A5C")
_HEADER_FONT = Font(color="FFFFFF", bold=True, name="Calibri", size=11)
_NORMAL_FONT = Font(name="Calibri", size=10)
_CENTER      = Alignment(horizontal="center", vertical="center")
_BORDER      = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin"),
)


def _write_styled_header(ws, row, col, text, fill=_HEADER_FILL):
    cell = ws.cell(row=row, column=col, value=text)
    cell.font      = _HEADER_FONT
    cell.fill      = fill
    cell.alignment = _CENTER
    cell.border    = _BORDER
    return cell


def export_survey_excel(df: pd.DataFrame, project_info: dict = None,
                         project_config: dict = None) -> bytes:
    """
    Genera un Excel con hojas SURVEY, INFO y CONFIG.
    project_info:   dict de parámetros numéricos (PDF + usuario)
    project_config: dict de condiciones (omega side, wall limiting, etc.)
    """
    wb = openpyxl.Workbook()

    # ── Hoja SURVEY ──
    ws = wb.active
    ws.title = "SURVEY"

    # Título
    ws.merge_cells("A1:G1")
    ws["A1"] = "SURVEY ANALYZER — Field measurement matrix (mm)"
    ws["A1"].font      = Font(color="FFFFFF", bold=True, name="Calibri", size=12)
    ws["A1"].fill      = _HEADER_FILL
    ws["A1"].alignment = _CENTER

    # Encabezados
    # v590 · «Stop», «Parameter», «Value» (salían en español en el Excel que se descarga).
    # v775 · la importación busca las seis medidas por su NOMBRE; la primera columna se llame como se llame («Stop», «Parada»).
    headers = ["Stop"] + SURVEY_COLS
    for col_idx, h in enumerate(headers, start=1):
        _write_styled_header(ws, 2, col_idx, h)

    # Datos
    for row_idx, (_, row) in enumerate(df.iterrows(), start=3):
        cell = ws.cell(row=row_idx, column=1, value=row_idx - 2)
        cell.font      = Font(bold=True, name="Calibri", size=10)
        cell.alignment = _CENTER
        cell.border    = _BORDER
        for col_idx, col in enumerate(SURVEY_COLS, start=2):
            _v = _celda(row[col])
            c = ws.cell(row=row_idx, column=col_idx, value=None if _v != _v else _v)      # v775 · una celda vacía, vacía
            c.font      = _NORMAL_FONT
            c.alignment = _CENTER
            c.border    = _BORDER

    ws.column_dimensions["A"].width = 10
    for col_letter in ["B", "C", "D", "E", "F", "G"]:
        ws.column_dimensions[col_letter].width = 14

    # ── Hoja INFO (parámetros numéricos) ──
    if project_info:
        _write_info_sheet(wb, "INFO", "Project parameters", project_info)

    # ── Hoja CONFIG (condiciones del proyecto) ──
    if project_config:
        _write_info_sheet(wb, "CONFIG", "Project conditions", project_config)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()


def _write_info_sheet(wb, sheet_name: str, title: str, data: dict) -> None:
    ws = wb.create_sheet(sheet_name)
    ws.merge_cells("A1:B1")
    ws["A1"]           = title
    ws["A1"].font      = Font(color="FFFFFF", bold=True, name="Calibri", size=11)
    ws["A1"].fill      = _HEADER_FILL
    ws["A1"].alignment = _CENTER

    _write_styled_header(ws, 2, 1, "Parameter", fill=PatternFill("solid", fgColor="2E6DA4"))
    _write_styled_header(ws, 2, 2, "Value",     fill=PatternFill("solid", fgColor="2E6DA4"))

    row_idx = 3
    for k, v in data.items():
        if v is None:
            continue
        if isinstance(v, bool):
            disp = "True" if v else "False"
        elif isinstance(v, float):
            disp = str(round(v, 3))
        else:
            disp = str(v)
        c1 = ws.cell(row=row_idx, column=1, value=str(k))
        c2 = ws.cell(row=row_idx, column=2, value=disp)
        c1.font = _NORMAL_FONT; c1.border = _BORDER
        c2.font = _NORMAL_FONT; c2.border = _BORDER
        row_idx += 1

    ws.column_dimensions["A"].width = 20
    ws.column_dimensions["B"].width = 20


# ── Importar ─────────────────────────────────────────────────
def _parse_config_value(key: str, raw: str):
    """Convierte el valor crudo (string) al tipo apropiado."""
    if raw is None or str(raw).strip() == "":
        return None
    s = str(raw).strip()
    if key in ("WALL_LIMITING", "CTRL_IN_FRAME"):
        return s.lower() in ("true", "1", "yes", "y", "sí", "si")
    if key in ("WALL_STOP", "NS"):
        try:    return int(float(s))
        except Exception: return None
    if key in ("OMEGA_SIDE", "WALL_SIDE", "OFFSET_SIDE", "CTRL_SIDE"):
        return s if s in ("R", "L") else None
    return s


def _celda(v) -> float:
    """El número de una celda; vacía o con un texto que no es un número, NaN (nunca 0). «210,5» vale 210.5.

    ⚠️ v775 · SUR-03: iba `to_numeric(errors="coerce").fillna(0)`: una OR vacía, «n/a» o con coma decimal entraba como 0, que para
    OR y OL es una medida posible, y su corte desaparecía sin un aviso."""
    if v is None or isinstance(v, bool):
        return float("nan")
    try:
        return float(v)
    except (TypeError, ValueError):
        pass
    s = str(v).strip().replace("\u00a0", "").replace(" ", "")
    s = re.sub(r"mm$", "", s, flags=re.I)
    # la regla de `num`: «210,5» es 210.5 y «1,250» es 1250 (miles); lo que no es un número entero, vacío
    if re.fullmatch(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:[.,]\d+)?", s):
        return num(s, float("nan"))
    return float("nan")


def _matriz(crudo) -> pd.DataFrame:
    """La matriz de la hoja SURVEY (leída sin cabecera): por el NOMBRE de las seis columnas y en el orden de las paradas.

    ⚠️ v775 · SUR-07: iba por posición. Con las columnas en otro orden, cruzaba las medidas en silencio (los WL en FR, los FR en
    OR…); sin la fila del título se perdía el primer piso; y con las paradas de arriba abajo la matriz entraba al revés."""
    filas = crudo.values.tolist()
    cab = None
    for i, f in enumerate(filas[:15]):
        nombres = [str(x).strip().upper() if x is not None else "" for x in f]
        if sum(c in nombres for c in SURVEY_COLS) >= 3:
            cab = (i, nombres)
            break
    if cab is None:
        raise ValueError("the SURVEY sheet has no row with the column names " + ", ".join(SURVEY_COLS))
    i, nombres = cab
    faltan = [c for c in SURVEY_COLS if c not in nombres]
    if faltan:
        raise ValueError("the SURVEY sheet is missing the column(s) " + ", ".join(faltan))
    pos = {c: nombres.index(c) for c in SURVEY_COLS}
    k_par = next((j for j in range(len(nombres)) if j not in pos.values()), None)
    datos = [([_celda(f[pos[c]]) for c in SURVEY_COLS], _celda(f[k_par]) if k_par is not None else float("nan"))
             for f in filas[i + 1:]]
    while datos and all(x != x for x in datos[-1][0]):          # las filas de abajo, en blanco
        datos.pop()
    paradas = [p for _m, p in datos]
    if datos and all(p == p for p in paradas) and sorted(paradas) == [float(k) for k in range(1, len(datos) + 1)]:
        datos.sort(key=lambda x: x[1])
    # ⚠️ SUR-17: siempre `float`. Con medidas enteras salía `int64` y la tabla recortaba los decimales que se tecleaban después
    return pd.DataFrame([m for m, _p in datos], columns=SURVEY_COLS).astype(float)


def import_survey_excel(file) -> dict:
    """
    Lee un Excel generado por export_survey_excel.

    Returns dict con keys:
      - df:     DataFrame con la matriz survey
      - info:   dict de parámetros numéricos (puede estar vacío)
      - config: dict de condiciones (puede estar vacío)
    """
    result = {"df": None, "info": {}, "config": {}}

    try:
        crudo = pd.read_excel(file, sheet_name="SURVEY", header=None, dtype=object)
    except Exception as e:
        raise ValueError(f"Could not read the SURVEY sheet: {e}")
    result["df"] = _matriz(crudo.where(pd.notna(crudo), None))

    # ── INFO (opcional) ──
    try:
        info_df = pd.read_excel(file, sheet_name="INFO", header=1)
        for _, row in info_df.iterrows():
            k = str(row.iloc[0]).strip() if len(row) > 0 else ""
            v = row.iloc[1] if len(row) > 1 else None
            if k and pd.notna(v):
                try:    result["info"][k] = float(v)
                except Exception: pass
    except Exception:
        pass

    # ── CONFIG (opcional) ──
    try:
        cfg_df = pd.read_excel(file, sheet_name="CONFIG", header=1)
        for _, row in cfg_df.iterrows():
            k = str(row.iloc[0]).strip() if len(row) > 0 else ""
            v = row.iloc[1] if len(row) > 1 else None
            if k and pd.notna(v) and k in CONFIG_KEYS:
                parsed = _parse_config_value(k, v)
                if parsed is not None:
                    result["config"][k] = parsed
    except Exception:
        pass

    return result
