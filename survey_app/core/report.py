"""
Reporte PDF con trazabilidad completa — Fórmula → Sustitución → Resultado
Incluye cada paso del optimizador.
"""
import io
import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT

from core.i18n import d as _d
from core.highlighting import (
    cell_state, ctrl_applies_to_cell, reportlab_commands, OR_OL_COLS,
)
from core.diagrams import floor_plan_svg
from core.schedule import schedule_svg, schedule_table
from core.plumb    import (plumb_svg, plumb_table, plumb_checks,
                           plumb_iso_svg, plumb_card_svg)
from core import clock
from core import limites as LM
from core.interpretation import muro_librado
from core.num import cota                  # v762 · A4: las cotas con sus decimales

# ── Color para bloques de interpretación IA ──────────────
C_IA_BG     = colors.HexColor("#f0f7ff")
C_IA_BORDER = colors.HexColor("#2e6da4")

# ── Paleta de colores ────────────────────────────────────────
C_HEADER   = colors.HexColor("#1a3a5c")
C_SUBHEAD  = colors.HexColor("#2e6da4")
C_RED_BG   = colors.HexColor("#f1948a")
C_RED_DARK = colors.HexColor("#c0392b")
C_GREEN_BG = colors.HexColor("#eafaf1")
C_GREEN    = colors.HexColor("#1e8449")
C_GREY     = colors.HexColor("#f5f5f5")
C_FORMULA  = colors.HexColor("#f0f4ff")
C_ORANGE   = colors.HexColor("#e67e22")
C_BEST     = colors.HexColor("#d4efdf")
C_WHITE    = colors.white
C_BLACK    = colors.black

W = 170 * mm


from core.pdf_texto import esc_pdf, svg_letras       # v653 · el texto de la hoja, escapado


def _styles():
    s = getSampleStyleSheet()
    s.add(ParagraphStyle("ReportTitle",  fontSize=16, textColor=C_WHITE,    alignment=TA_CENTER, fontName="Helvetica-Bold", spaceAfter=2))
    s.add(ParagraphStyle("ReportSub",    fontSize=9,  textColor=colors.HexColor("#b0c8e8"), alignment=TA_CENTER, fontName="Helvetica", spaceAfter=4))
    s.add(ParagraphStyle("SectionHead",  fontSize=11, textColor=C_WHITE,    alignment=TA_LEFT,   fontName="Helvetica-Bold", spaceBefore=6, spaceAfter=2))
    s.add(ParagraphStyle("SubHead",      fontSize=10, textColor=C_SUBHEAD,  alignment=TA_LEFT,   fontName="Helvetica-Bold", spaceBefore=4, spaceAfter=2))
    s.add(ParagraphStyle("SubHead2",     fontSize=9,  textColor=C_SUBHEAD,  alignment=TA_LEFT,   fontName="Helvetica-Bold", spaceBefore=3, spaceAfter=1))
    s.add(ParagraphStyle("FormulaLine",  fontSize=9,  textColor=C_BLACK,    alignment=TA_LEFT,   fontName="Courier",        spaceBefore=0, spaceAfter=0))
    s.add(ParagraphStyle("ResultLine",   fontSize=10, textColor=C_GREEN,    alignment=TA_LEFT,   fontName="Courier-Bold",   spaceBefore=0, spaceAfter=2))
    s.add(ParagraphStyle("Normal2",      fontSize=9,  textColor=C_BLACK,    alignment=TA_LEFT,   fontName="Helvetica",      spaceAfter=2))
    s.add(ParagraphStyle("SmallCenter",  fontSize=7,  textColor=colors.grey,alignment=TA_CENTER, fontName="Helvetica"))
    s.add(ParagraphStyle("Note",         fontSize=8,  textColor=colors.HexColor("#777777"), alignment=TA_LEFT, fontName="Helvetica-Oblique", spaceAfter=2))
    s.add(ParagraphStyle("Mono",         fontSize=8,  textColor=C_BLACK,    alignment=TA_LEFT,   fontName="Courier",        spaceAfter=1))
    return s


def sp(n=5): return Spacer(1, n)


def _section_header(text, styles):
    t = Table([[Paragraph(text, styles["SectionHead"])]], colWidths=[W])
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), C_HEADER),
        ("TOPPADDING",    (0,0),(-1,-1), 5),
        ("BOTTOMPADDING", (0,0),(-1,-1), 5),
        ("LEFTPADDING",   (0,0),(-1,-1), 8),
    ]))
    return t


def _subheader(text, styles):
    t = Table([[Paragraph(text, styles["SectionHead"])]], colWidths=[W])
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), C_SUBHEAD),
        ("TOPPADDING",    (0,0),(-1,-1), 3),
        ("BOTTOMPADDING", (0,0),(-1,-1), 3),
        ("LEFTPADDING",   (0,0),(-1,-1), 8),
    ]))
    return t


def _calc_block(label, formula, substitution, result_str, styles, ok=None):
    if ok is True:    res_color = "#1e8449"
    elif ok is False: res_color = "#c0392b"
    else:             res_color = "#1a5276"
    rows = [
        [Paragraph(f"<b>{label}</b>", styles["Normal2"]), ""],
        [Paragraph(f"  Formula:       {formula}",        styles["FormulaLine"]), ""],
        [Paragraph(f"  {_d('Substitution')}:   = {substitution}", styles["FormulaLine"]), ""],
        [Paragraph(f'  <font color="{res_color}"><b>{_d('Result')}:      {result_str}</b></font>', styles["ResultLine"]), ""],
    ]
    t = Table(rows, colWidths=[W*0.7, W*0.3])
    t.setStyle(TableStyle([
        ("BACKGROUND",   (0,0),(-1,-1), C_FORMULA),
        ("BACKGROUND",   (0,3),(1,3),   C_GREEN_BG if ok else (C_RED_BG if ok is False else C_FORMULA)),
        ("GRID",         (0,0),(-1,-1), 0.3, colors.HexColor("#c8d8f0")),
        ("SPAN",         (0,0),(1,0)), ("SPAN",(0,1),(1,1)),
        ("SPAN",         (0,2),(1,2)), ("SPAN",(0,3),(1,3)),
        ("TOPPADDING",   (0,0),(-1,-1), 2),
        ("BOTTOMPADDING",(0,0),(-1,-1), 2),
        ("LEFTPADDING",  (0,0),(-1,-1), 6),
    ]))
    return t


def _param_table(data_dict, styles, cols=4):
    items = [(k, f"{v:.2f}" if isinstance(v, float) else str(v))
             for k,v in data_dict.items() if v is not None]
    if not items:
        return sp(2)
    rows, row = [], []
    for i, (k, v) in enumerate(items):
        row += [Paragraph(f"<b>{k}</b>", styles["Normal2"]), Paragraph(v, styles["Normal2"])]
        if (i + 1) % cols == 0:
            rows.append(row); row = []
    if row:
        while len(row) < cols * 2:
            row.append(Paragraph("", styles["Normal2"]))
        rows.append(row)
    t = Table(rows, colWidths=[W/(cols*2)] * cols * 2)
    t.setStyle(TableStyle([
        ("GRID",         (0,0),(-1,-1), 0.3, colors.lightgrey),
        ("BACKGROUND",   (0,0),(-1,-1), C_GREY),
        ("TOPPADDING",   (0,0),(-1,-1), 3),
        ("BOTTOMPADDING",(0,0),(-1,-1), 3),
        ("LEFTPADDING",  (0,0),(-1,-1), 4),
    ]))
    return t


def _svg_flowable(svg_str, max_width):
    """Convierte un SVG (string) en un flowable Drawing escalado al ancho dado."""
    try:
        from svglib.svglib import svg2rlg
        drawing = svg2rlg(io.BytesIO(svg_letras(svg_str).encode("utf-8")))          # v779 · CAM-08: el nombre de la obra en el dibujo
        if drawing is None or drawing.width <= 0:
            return None
        sc = max_width / drawing.width
        drawing.width  *= sc
        drawing.height *= sc
        drawing.scale(sc, sc)
        drawing.hAlign = "CENTER"
        return drawing
    except Exception:
        return None


def _ia_block(text, styles, title=_d("🤖 Technical interpretation")):
    """Bloque visual para la interpretación generada por IA."""
    if not text or text.startswith("[Interpretation unavailable"):
        return sp(2)
    rows = [
        [Paragraph(f"<b>{title}</b>", styles["Note"])],
        [Paragraph(esc_pdf(text), styles["Normal2"])],
    ]
    t = Table(rows, colWidths=[W])
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,0),  C_IA_BORDER),
        ("TEXTCOLOR",     (0,0),(-1,0),  C_WHITE),
        ("BACKGROUND",    (0,1),(-1,-1), C_IA_BG),
        ("BOX",           (0,0),(-1,-1), 0.8, C_IA_BORDER),
        ("TOPPADDING",    (0,0),(-1,-1), 4),
        ("BOTTOMPADDING", (0,0),(-1,-1), 4),
        ("LEFTPADDING",   (0,0),(-1,-1), 8),
        ("RIGHTPADDING",  (0,0),(-1,-1), 8),
    ]))
    return t


# v775 · SUR-16: una errata daba miles de soluciones empatadas y un informe de miles de tablas (~0,03 s cada una)
TOPE_SOLUCIONES, TOPE_PASOS = 15, 200


def _survey_table(df, lim_map, min_vals, styles, cut_cols=None,
                  ctrl_in_frame=False, ctrl_side=None, max_vals=None):
    """
    Tabla SURVEY con resaltado.  Usa core.highlighting para decidir colores.
    cut_cols: columnas OR/OL en Caso 2 (naranja en lugar de rojo).
    """
    cut_cols = cut_cols or []
    max_vals = max_vals or {}
    total_rows = len(df)
    cols   = list(df.columns)
    header = [Paragraph("<b>#</b>", styles["Normal2"])] + \
             [Paragraph(f"<b>{c}</b>", styles["Normal2"]) for c in cols]
    rows = [header]
    for idx, row in df.iterrows():
        cells = [Paragraph(esc_pdf(idx + 1), styles["Normal2"])]
        for c in cols:
            val = row[c]
            cells.append(Paragraph(
                cota(val, 1) if isinstance(val, (int, float)) else str(val),
                styles["Normal2"],
            ))
        rows.append(cells)
    col_w = [12*mm] + [(W - 12*mm) / len(cols)] * len(cols)
    t = Table(rows, colWidths=col_w)
    cmds = [
        ("GRID",         (0,0),(-1,-1), 0.3, colors.lightgrey),
        ("BACKGROUND",   (0,0),(-1,0),  C_SUBHEAD),
        ("TEXTCOLOR",    (0,0),(-1,0),  C_WHITE),
        ("FONTNAME",     (0,0),(-1,0),  "Helvetica-Bold"),
        ("BACKGROUND",   (0,1),(0,-1),  C_GREY),
        ("TOPPADDING",   (0,0),(-1,-1), 3),
        ("BOTTOMPADDING",(0,0),(-1,-1), 3),
        ("LEFTPADDING",  (0,0),(-1,-1), 4),
        ("ALIGN",        (0,0),(-1,-1), "CENTER"),
    ]
    for ri_off, (_, row) in enumerate(df.iterrows()):
        ri = ri_off + 1
        for ci_off, col in enumerate(cols):
            ci = ci_off + 1
            if col not in lim_map:
                continue
            val = row[col]
            if not isinstance(val, (int, float)):
                continue
            state = cell_state(
                value       = val,
                col         = col,
                lim         = lim_map[col],
                min_val     = min_vals.get(f"MIN_{col}"),
                max_val     = max_vals.get(f"MAX_{col}"),
                in_cut_cols = col in cut_cols,
                ctrl_applies= ctrl_applies_to_cell(ri_off, total_rows, col, ctrl_in_frame, ctrl_side),
            )
            for attr, value in reportlab_commands(state, colors):
                cmds.append((attr, (ci, ri), (ci, ri), value))
    t.setStyle(TableStyle(cmds))
    return t


def _diagram_block(title, lines, styles):
    """Caja esquemática con texto monoespaciado (esquema no proporcional)."""
    content = [[Paragraph(f"<b>{title}</b>", styles["SubHead2"])]]
    for line in lines:
        safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        content.append([Paragraph(safe, styles["Mono"])])
    t = Table(content, colWidths=[W])
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,0),  C_HEADER),
        ("TEXTCOLOR",     (0,0), (-1,0),  C_WHITE),
        ("BACKGROUND",    (0,1), (-1,-1), colors.HexColor("#f4f7fb")),
        ("GRID",          (0,0), (-1,-1), 0.4, colors.HexColor("#b0c0d8")),
        ("TOPPADDING",    (0,0), (-1,-1), 3),
        ("BOTTOMPADDING", (0,0), (-1,-1), 3),
        ("LEFTPADDING",   (0,0), (-1,-1), 8),
    ]))
    return t


# ── Diagramas ASCII actualizados ───────────────────────────────
def _dg_bc_calc(ts, tksw, tk, bc_calc):
    tk2 = tk / 2
    return [
        "  Longitudinal profile (side view, not to scale):",   # v685 · en inglés (era «Perfil longitudinal…»)
        "",
        "  FRONT                                              SHAFT",
        "  WALL                                               REAR",
        "    |                                                  |",
        "    |<-- TKSW -->@-- TK/2 --|-- ... --|<-- BC_CALC -->|",
        "    |          rail         |   car   |               |25|",
        "    +---------------------------------+---------------+--+",
        "    |        CAR BLOCK = TL                           |  |",
        "    +-------------------------------------------------+--+",
        "",
        f"    TKSW    = {cota(tksw)} mm   (front wall -> rail centre)",
        f"    TK/2    = {cota(tk2)} mm   (rail centre -> car rear)",
        f"    BC_CALC = {cota(bc_calc)} mm   (free space behind the car)",
        "    25 mm    (minimum safety clearance at the rear)",
        f"    TS      = {cota(ts)} mm  =  TKSW + TK/2 + BC_CALC + 25",
    ]


def _dg_lateral_limits(lwl, lol, lwr, lor, bks, rail, offset_cabin, offset_side):
    return [
        # ⚠️ v685 · En inglés, y WL/WR hasta la LÍNEA del riel (la plomada), como decidió el usuario en H11 del ciclo 4:
        # v681 corrigió los dibujos SVG y el glosario, y este seguía midiéndolos a la cara del bloque.
        "  Cross-section (top view, not to scale):",
        "",
        f"  {_d('Car offset towards')}: {offset_side}   OFFSET_CABIN = {cota(offset_cabin)} mm",
        "",
        "  LEFT WALL" + " " * 49 + "RIGHT WALL",
        "    |<----- WL ----->@<-------- BKS + RAIL -------->@<----- WR ----->|",
        "    |" + " " * 16 + "@" + " " * 30 + "@" + " " * 16 + "|",
        "    |" + " " * 13 + "+" + "-" * 36 + "+" + " " * 13 + "|",
        "    |" + " " * 13 + "|" + "  CAR BLOCK (BKS + 2*RAIL)".ljust(36) + "|" + " " * 13 + "|",
        "    |" + " " * 13 + "|" + " <-OL->|<---- BT (door) ---->|<-OR->".ljust(36) + "|" + " " * 13 + "|",
        "    |" + " " * 13 + "+" + "-" * 36 + "+" + " " * 13 + "|",
        "",
        "    @ = rail line (where the plumb line hangs): WL and WR are measured to it,",
        "        and BKS + RAIL is the distance between the two rail lines.",
        "",
        f"    LIMIT WL = {cota(lwl, 1)} mm   |   LIMIT WR = {cota(lwr, 1)} mm",
        f"    LIMIT OL = {cota(lol, 1)} mm   |   LIMIT OR = {cota(lor, 1)} mm",
        f"    BKS = {cota(bks)} mm   |   RAIL = {cota(rail)} mm",
        "",
        "  OR/OL: if v > LIMIT -> a CUT is required at the door opening",
    ]


def _dg_rl(lr, ll, max_rl):
    return [
        "  (not to scale)   RL < 0 = to the right   |   RL > 0 = to the left",
        "",
        "         SKIP                 VALID                 SKIP",
        "  <-----------[------------------------------------]----------->  RL (mm)",
        "          -LIMIT_R                            +LIMIT_L",
        f"          = {cota(-lr, 1)} mm                        = +{cota(ll, 1)} mm",
        "",
        f"  {_d('Total range evaluated')}: -{cota(max_rl, 1)} mm  to  +{cota(max_rl, 1)} mm  ({_d('step')} 0.5 mm)",
    ]


def _dg_fb(max_fb, fb_max_back, bc_calc, dif_tsw_fs):
    lines = ["  (not to scale)   FB < 0 = towards the front   |   FB > 0 = towards the rear", ""]
    if fb_max_back <= 0:
        lines += [
            "           VALID               |              SKIP",
            "  <----------------------------|]-------------------------------->  FB (mm)",
            f"  -MAX_OFF_FB={cota(-max_fb, 1)}              0                      +MAX_OFF_FB=+{cota(max_fb, 1)}",
            "                         FB_MAX_BACK = 0.0  (no rearward displacement)",
        ]
    elif fb_max_back >= max_fb:
        lines += [
            "                     VALID  (BC_CALC does not restrict the FB range)",
            "  <----------------------------------------------------------->  FB (mm)",
            f"  -MAX_OFF_FB={cota(-max_fb, 1)}                         +MAX_OFF_FB=+{cota(max_fb, 1)}",
        ]
    else:
        lines += [
            "             VALID                               |   SKIP",
            "  <-------------------------------------[--------]------------>  FB (mm)",
            f"  -MAX_OFF_FB={cota(-max_fb, 1)}             FB_MAX_BACK=+{cota(fb_max_back, 1)}   +MAX_OFF_FB=+{cota(max_fb, 1)}",
        ]
    lines += [
        "",
        f"  BC_CALC = {cota(bc_calc, 1)} mm  |  DIF_TSW_FS = {cota(dif_tsw_fs, 1)} mm  |  FB_MAX_BACK = {cota(fb_max_back, 1)} mm",
    ]
    return lines


def _violations_block(surv_list, lim_map, survey_cols, styles,
                       ctrl_in_frame=False, ctrl_side=None):
    """
    Devuelve elementos de story con el análisis de violaciones:
      - Tabla resumen: col | límite | criterio | # viol | niveles | DIF | estado
      - Matriz por nivel: # | WR | FR | OR | WL | FL | OL | viol.
    """
    elements = []
    total_rows = len(surv_list)

    # ── Calcular violaciones ────────────────────────────────────
    col_viols = {}
    cell_data = {}
    for col in survey_cols:
        if col not in lim_map:
            continue
        lim = lim_map[col]
        col_viols[col] = []
        for i, row in enumerate(surv_list):
            v  = row.get(col, 0) if isinstance(row, dict) else float(row[col])
            el = lim
            if ctrl_applies_to_cell(i, total_rows, col, ctrl_in_frame, ctrl_side):
                el -= 70
            # v763 · a la CENTÉSIMA (A4): la celda se escribe con `cota(val, 1)` y llegaba ya redondeada a 1 decimal
            if col in OR_OL_COLS:
                viol   = v > el
                excess = round(v - el, 2)
            else:
                viol   = v < el
                excess = round(el - v, 2)
            if viol:
                col_viols[col].append(i + 1)
            cell_data[(i, col)] = (viol, round(v, 2), el, excess)

    # ── Tabla resumen por columna ───────────────────────────────
    hdr_s = [Paragraph(f"<b>{h}</b>", styles["Normal2"]) for h in
             [_d("Col."), _d("Limit"), _d("Criterion"), _d("# Viol."), _d("Levels out of limit"), _d("DIF (mm)"), _d("Status")]]
    rows_s = [hdr_s]
    for col in survey_cols:
        if col not in lim_map:
            continue
        lim   = lim_map[col]
        viols = col_viols.get(col, [])
        n     = len(viols)
        crit  = "v > LIM" if col in OR_OL_COLS else "v < LIM"
        vals  = [row.get(col, 0) if isinstance(row, dict) else float(row[col])
                 for row in surv_list]
        dif   = max(vals) - lim if col in OR_OL_COLS else lim - min(vals)
        rows_s.append([
            Paragraph(f"<b>{col}</b>",                                       styles["Normal2"]),
            Paragraph(cota(lim, 1),                                          styles["Normal2"]),
            Paragraph(crit,                                                   styles["Normal2"]),
            Paragraph(esc_pdf(n),                                                 styles["Normal2"]),
            Paragraph(", ".join(str(l) for l in viols) if viols else "—",   styles["Normal2"]),
            Paragraph(f"{dif:.2f}",                                          styles["Normal2"]),
            Paragraph("FAIL" if n else "OK",                                  styles["Normal2"]),
        ])
    cw_s = [20*mm, 20*mm, 22*mm, 16*mm, 44*mm, 26*mm, 22*mm]
    t_s  = Table(rows_s, colWidths=cw_s)
    cmds_s = [
        ("GRID",         (0,0), (-1,-1), 0.3, colors.lightgrey),
        ("BACKGROUND",   (0,0), (-1,0),  C_SUBHEAD),
        ("TEXTCOLOR",    (0,0), (-1,0),  C_WHITE),
        ("FONTNAME",     (0,0), (-1,0),  "Helvetica-Bold"),
        ("BACKGROUND",   (0,1), (-1,-1), C_GREY),
        ("TOPPADDING",   (0,0), (-1,-1), 3),
        ("BOTTOMPADDING",(0,0), (-1,-1), 3),
        ("LEFTPADDING",  (0,0), (-1,-1), 4),
    ]
    for ri, col in enumerate(survey_cols, start=1):
        if col_viols.get(col):
            cmds_s.append(("BACKGROUND", (0, ri), (-1, ri), C_RED_BG))
    t_s.setStyle(TableStyle(cmds_s))
    elements += [t_s, sp(4)]

    # ── Matriz por nivel ────────────────────────────────────────
    ncols = len(survey_cols)
    hdr_l = ([Paragraph("<b>#</b>", styles["Normal2"])] +
              [Paragraph(f"<b>{c}</b>", styles["Normal2"]) for c in survey_cols] +
              [Paragraph("<b>Viol.</b>", styles["Normal2"])])
    rows_l = [hdr_l]
    cmds_l = [
        ("GRID",         (0,0), (-1,-1), 0.3, colors.lightgrey),
        ("BACKGROUND",   (0,0), (-1,0),  C_SUBHEAD),
        ("TEXTCOLOR",    (0,0), (-1,0),  C_WHITE),
        ("FONTNAME",     (0,0), (-1,0),  "Helvetica-Bold"),
        ("TOPPADDING",   (0,0), (-1,-1), 3),
        ("BOTTOMPADDING",(0,0), (-1,-1), 3),
        ("LEFTPADDING",  (0,0), (-1,-1), 3),
        ("ALIGN",        (0,0), (-1,-1), "CENTER"),
    ]
    cw_l = [12*mm] + [(W - 26*mm) / ncols] * ncols + [14*mm]
    for i in range(len(surv_list)):
        n_viol = 0
        cells  = [Paragraph(esc_pdf(i + 1), styles["Normal2"])]
        for ci, col in enumerate(survey_cols, start=1):
            viol, val, el, excess = cell_data.get((i, col), (False, 0, 0, 0))
            cells.append(Paragraph(cota(val, 1), styles["Normal2"]))
            cmds_l.append(("BACKGROUND", (ci, i+1), (ci, i+1),
                            C_RED_BG if viol else C_GREEN_BG))
            if viol:
                n_viol += 1
        cells.append(Paragraph(esc_pdf(n_viol) if n_viol else "OK", styles["Normal2"]))
        if n_viol:
            cmds_l.append(("BACKGROUND", (ncols+1, i+1), (ncols+1, i+1), C_RED_BG))
        rows_l.append(cells)
    t_l = Table(rows_l, colWidths=cw_l)
    t_l.setStyle(TableStyle(cmds_l))
    elements.append(t_l)

    return elements


def _summary_table(summary_list, styles):
    if not summary_list:
        return sp(2)
    header = [Paragraph(f"<b>{k}</b>", styles["Normal2"]) for k in summary_list[0]]
    rows   = [header] + [[Paragraph(esc_pdf(v), styles["Normal2"]) for v in item.values()] for item in summary_list]
    t = Table(rows, colWidths=[W/len(summary_list[0])] * len(summary_list[0]))
    t.setStyle(TableStyle([
        ("GRID",         (0,0),(-1,-1), 0.3, colors.lightgrey),
        ("BACKGROUND",   (0,0),(-1,0),  C_SUBHEAD),
        ("TEXTCOLOR",    (0,0),(-1,0),  C_WHITE),
        ("FONTNAME",     (0,0),(-1,0),  "Helvetica-Bold"),
        ("BACKGROUND",   (0,1),(-1,-1), C_GREY),
        ("TOPPADDING",   (0,0),(-1,-1), 3),
        ("BOTTOMPADDING",(0,0),(-1,-1), 3),
        ("LEFTPADDING",  (0,0),(-1,-1), 4),
    ]))
    return t


# ════════════════════════════════════════════════════════════
def generate_report(project_params, calculated, survey_original,
                    survey_adjusted, lim_map, analysis,
                    optimizer_result, bs_result, survey_cols,
                    interpretation=None, schedule=None, plumb=None):

    best          = optimizer_result.get("best")          if optimizer_result else None
    all_solutions = optimizer_result.get("all_solutions", []) if optimizer_result else []
    step_log      = optimizer_result.get("step_log", [])  if optimizer_result else []

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
        leftMargin=20*mm, rightMargin=20*mm, topMargin=20*mm, bottomMargin=20*mm)
    styles = _styles()
    story  = []
    p      = project_params
    ia     = interpretation or {}   # dict con interpretaciones por sección

    def fv(key):
        v = p.get(key, calculated.get(key, 0.0))
        return float(v) if v is not None else 0.0
    def fstr(key, d=2):
        v = p.get(key, calculated.get(key, 0.0))
        return f"{float(v):.{d}f}" if v is not None else "0.00"

    # ── PORTADA ──────────────────────────────────────────────
    tt = Table([
        [Paragraph("ELEVATOR SURVEY ANALYZER", styles["ReportTitle"])],
        [Paragraph(_d("Calculation report with full traceability — including every optimiser step"), styles["ReportSub"])]
    ], colWidths=[W])
    tt.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), C_HEADER),
        ("TOPPADDING",    (0,0),(-1,-1), 10),
        ("BOTTOMPADDING", (0,0),(-1,-1), 10),
    ]))
    story += [tt, sp(4),
              Paragraph(f"{_d('Generated')}: {clock.now().strftime('%d/%m/%Y  %H:%M')}", styles["SmallCenter"]),
              sp(10)]

    # ── 1. PARÁMETROS DE ENTRADA ─────────────────────────────
    story += [_section_header(_d("1. INPUT PARAMETERS"), styles), sp(4)]
    story += [Paragraph(_d("1.1  Extracted from the PDF"), styles["SubHead"])]
    story += [_param_table({k: p.get(k) for k in
        ["BS","BT","BK","BKS","TK","TKA","TKS","TSW","TKSW","TS","SF1","SF2","SG","TG","BGS","BKF1","BKF2"]
    }, styles), sp(6)]
    story += [Paragraph(_d("1.2  Entered by the user"), styles["SubHead"])]
    story += [_param_table({k: p.get(k) for k in
        ["BSR","FS","FRAME","RAIL","OFFSET_CABIN"]
    }, styles, cols=5), sp(6)]

    # ── 1.3  Condiciones y configuración ──────────────────────
    story += [Paragraph(_d("1.3  Project conditions and configuration"), styles["SubHead"])]
    wall_lim   = p.get("WALL_LIMITING", False)
    ctrl_fr    = p.get("CTRL_IN_FRAME", False)
    wall_stop_ = p.get("WALL_STOP")
    wall_side_ = p.get("WALL_SIDE")
    ctrl_s_    = p.get("CTRL_SIDE")
    ns_        = p.get("NS", "—")

    def _yn(b):   return "YES" if b else "NO"
    def _side(s): return str(s) if s else "—"

    cfg_rows = [
        [Paragraph(f"<b>{_d('Condition / Parameter')}</b>", styles["Normal2"]),
         Paragraph(f"<b>{_d('Value')}</b>",        styles["Normal2"]),
         Paragraph(f"<b>{_d('Condition / Parameter')}</b>", styles["Normal2"]),
         Paragraph(f"<b>{_d('Value')}</b>",        styles["Normal2"])],
        [Paragraph(_d("Number of stops (NS)"),        styles["Normal2"]),
         Paragraph(esc_pdf(ns_),                        styles["Normal2"]),
         Paragraph(_d("Omega side"),                styles["Normal2"]),
         Paragraph(_side(p.get("OMEGA_SIDE")),      styles["Normal2"])],
        # v681 · en el idioma base: salían en español en el informe interno (visto ejercitando el ciclo 4)
        [Paragraph(_d("Car offset side"),           styles["Normal2"]),
         Paragraph(_side(p.get("OFFSET_SIDE")),     styles["Normal2"]),
         Paragraph(_d("Car offset (mm)"),           styles["Normal2"]),
         Paragraph(cota(p.get('OFFSET_CABIN', 0), 1), styles["Normal2"])],
        [Paragraph(_d("Limiting wall?"),            styles["Normal2"]),
         Paragraph(_yn(wall_lim),                   styles["Normal2"]),
         Paragraph(_d("Limiting stop / Wall side"), styles["Normal2"]),
         Paragraph(f"{int(wall_stop_) if wall_stop_ is not None else '—'} / {_side(wall_side_)}", styles["Normal2"])],
        [Paragraph(_d("Controller in frame?"),         styles["Normal2"]),
         Paragraph(_yn(ctrl_fr),                    styles["Normal2"]),
         Paragraph(_d("Controller side"),          styles["Normal2"]),
         Paragraph(_side(ctrl_s_),                  styles["Normal2"])],
    ]
    cfg_cw = [W*0.35, W*0.15, W*0.35, W*0.15]
    cfg_t  = Table(cfg_rows, colWidths=cfg_cw)
    cfg_cmds = [
        ("GRID",          (0,0), (-1,-1), 0.3, colors.lightgrey),
        ("BACKGROUND",    (0,0), (-1,0),  C_HEADER),
        ("TEXTCOLOR",     (0,0), (-1,0),  C_WHITE),
        ("FONTNAME",      (0,0), (-1,0),  "Helvetica-Bold"),
        ("BACKGROUND",    (0,1), (-1,-1), C_GREY),
        ("TOPPADDING",    (0,0), (-1,-1), 4),
        ("BOTTOMPADDING", (0,0), (-1,-1), 4),
        ("LEFTPADDING",   (0,0), (-1,-1), 5),
    ]
    if wall_lim:
        cfg_cmds += [("BACKGROUND",(1,3),(1,3), C_GREEN_BG),
                     ("FONTNAME",  (1,3),(1,3), "Helvetica-Bold")]
    if ctrl_fr:
        cfg_cmds += [("BACKGROUND",(1,4),(1,4), C_GREEN_BG),
                     ("FONTNAME",  (1,4),(1,4), "Helvetica-Bold")]
    cfg_t.setStyle(TableStyle(cfg_cmds))
    story += [cfg_t, sp(4)]
    story += [_ia_block(ia.get("parametros"), styles,
                        _d("🤖 Interpretation — Project geometry and configuration")), sp(8)]

    # ── 2. DIMENSIONES DE CABINA ─────────────────────────────
    story += [_section_header(_d("2. CAR DIMENSIONS"), styles), sp(4)]
    cs        = fv("TK") + fv("TKA")
    tl        = cs + fv("TKS") + fv("TSW")
    bc_calc_v = fv("BC_CALC")
    tlbc      = tl + bc_calc_v
    story += [
        _calc_block(_d("CS — Total car depth"),
            "CS = TK + TKA",
            f"{fstr('TK')} + {fstr('TKA')}",
            f"CS = {cs:.2f} mm", styles), sp(3),
        _calc_block(_d("TL — Car block depth (rail to rail)"),
            "TL = CS + TKS + TSW",
            f"{cs:.2f} + {fstr('TKS')} + {fstr('TSW')}",
            f"TL = {tl:.2f} mm", styles), sp(3),
        _calc_block(_d("BC_CALC — Free space behind the car"),
            "BC_CALC = TS - TKSW - (TK / 2) - 25",
            f"{fstr('TS')} - {fstr('TKSW')} - ({fstr('TK')} / 2) - 25",
            f"BC_CALC = {bc_calc_v:.2f} mm", styles), sp(3),
        _calc_block(_d("TLBC — Total length including rear clearance"),
            "TLBC = TL + BC_CALC",
            f"{tl:.2f} + {bc_calc_v:.2f}",
            f"TLBC = {tlbc:.2f} mm", styles), sp(4),
        _diagram_block(_d("Longitudinal shaft profile"),
            _dg_bc_calc(fv("TS"), fv("TKSW"), fv("TK"), bc_calc_v), styles), sp(8),
    ]

    # ── 3. LÍMITES GEOMÉTRICOS ───────────────────────────────
    story += [_section_header(_d("3. GEOMETRIC LIMITS"), styles), sp(4)]
    lwr = fv("SF2") + fv("RAIL") / 2
    lfr = fv("TKSW") - 150
    lwl = fv("SF1") + fv("RAIL") / 2
    lfl = fv("TKSW") - 150
    _base_ol = fv("BKS")/2 + fv("RAIL")/2 - fv("BT")/2 - fv("FRAME")
    _off_c   = fv("OFFSET_CABIN")
    _off_s   = p.get("OFFSET_SIDE", "R")
    lor = _base_ol + _off_c if _off_s == "L" else _base_ol - _off_c
    lol = _base_ol - _off_c if _off_s == "L" else _base_ol + _off_c
    lob_raw = (fv("SG") - fv("TG")/2) * 0.3
    omega   = p.get("OMEGA_SIDE", "R")
    if omega == "R":
        lzb_raw = fv("SF1") * 0.3
        lob, lzb, lr, ll = lor, lol, lob_raw, lzb_raw
        z_side, zb_sf   = "L", "SF1"
    else:
        lzb_raw = fv("SF2") * 0.3
        lob, lzb, lr, ll = lol, lor, lzb_raw, lob_raw
        z_side, zb_sf   = "R", "SF2"

    story += [
        Paragraph(_d("3.1  Side limits"), styles["SubHead"]),
        _calc_block("LIMIT WR",  "LIMIT WR = SF2 + (RAIL / 2)",
            f"{fstr('SF2')} + ({fstr('RAIL')} / 2)", f"LIMIT WR = {lwr:.2f} mm", styles), sp(3),
        _calc_block("LIMIT WL",  "LIMIT WL = SF1 + (RAIL / 2)",
            f"{fstr('SF1')} + ({fstr('RAIL')} / 2)", f"LIMIT WL = {lwl:.2f} mm", styles), sp(3),
        _calc_block("Base OR/OL", "Base = (BKS/2) + (RAIL/2) - (BT/2) - FRAME",
            f"({fstr('BKS')}/2) + ({fstr('RAIL')}/2) - ({fstr('BT')}/2) - {fstr('FRAME')}",
            f"Base = {_base_ol:.2f} mm", styles), sp(3),
        _calc_block("LIMIT OR",
            f"LIMIT OR = Base {'+ OFFSET_CABIN' if _off_s=='L' else '- OFFSET_CABIN'}  (offset side {_off_s})",
            f"{_base_ol:.2f} {'+' if _off_s=='L' else '-'} {fstr('OFFSET_CABIN')}",
            f"LIMIT OR = {lor:.2f} mm", styles), sp(3),
        _calc_block("LIMIT OL",
            f"LIMIT OL = Base {'- OFFSET_CABIN' if _off_s=='L' else '+ OFFSET_CABIN'}  (offset side {_off_s})",
            f"{_base_ol:.2f} {'-' if _off_s=='L' else '+'} {fstr('OFFSET_CABIN')}",
            f"LIMIT OL = {lol:.2f} mm", styles), sp(6),
        _diagram_block("Cross section — Lateral limits",
            _dg_lateral_limits(lwl, lol, lwr, lor, fv("BKS"), fv("RAIL"),
                               fv("OFFSET_CABIN"), _off_s), styles), sp(6),
        Paragraph(_d("3.2  Front limits"), styles["SubHead"]),
        _calc_block("LIMIT FR",  "LIMIT FR = TKSW - 150",
            f"{fstr('TKSW')} - 150", f"LIMIT FR = {lfr:.2f} mm", styles), sp(3),
        _calc_block("LIMIT FL",  "LIMIT FL = TKSW - 150",
            f"{fstr('TKSW')} - 150", f"LIMIT FL = {lfl:.2f} mm", styles), sp(6),
        Paragraph(_d("3.3  Omega / Zone B limits"), styles["SubHead"]),
        _calc_block("LIMIT OB (raw)", "LIMIT OB = (SG - (TG/2)) x 0.3",
            f"({fstr('SG')} - ({fstr('TG')}/2)) x 0.3",
            f"LIMIT OB raw = {lob_raw:.2f} mm", styles), sp(3),
        _calc_block("LIMIT ZB (raw)",
            f"LIMIT ZB = {zb_sf} x 0.3  (Z side {z_side}, opposite Omega={omega})",
            f"{fstr(zb_sf)} x 0.3",
            f"LIMIT ZB raw = {lzb_raw:.2f} mm", styles), sp(4),
        Paragraph(
            f"<b>Omega side {omega}  |  Z side {z_side}:</b>  "
            f"LIMIT OB = {lob:.2f} mm  |  LIMIT ZB = {lzb:.2f} mm  |  "
            f"LIMIT R = {lr:.2f} mm  |  LIMIT L = {ll:.2f} mm",
            styles["Normal2"]), sp(8),
    ]

    # ── 4. OFFSETS ───────────────────────────────────────────
    story += [PageBreak(), _section_header(_d("4. OFFSET CALCULATION"), styles), sp(4)]
    wrt = fv("WRT"); frt = fv("FRT"); wlt = fv("WLT"); flt = fv("FLT")
    bsr = fv("BSR"); bs  = fv("BS")
    off_fr = lfr - frt
    off_fl = lfl - flt
    off_wr = lwr - wrt + (bsr - bs) / 2
    off_wl = lwl - wlt + (bsr - bs) / 2
    story += [
        Paragraph(_d("Totals from the last row of the SURVEY matrix:"), styles["Note"]),
        _param_table({"WRT": wrt, "FRT": frt, "ORT": fv("ORT"), "WLT": wlt, "FLT": flt, "OLT": fv("OLT")}, styles, cols=3), sp(4),
        _calc_block("Offset FR", "Offset FR = LIMIT FR - FRT",
            f"{lfr:.2f} - {frt:.2f}", f"Offset FR = {off_fr:.2f} mm", styles), sp(3),
        _calc_block("Offset FL", "Offset FL = LIMIT FL - FLT",
            f"{lfl:.2f} - {flt:.2f}", f"Offset FL = {off_fl:.2f} mm", styles), sp(3),
        _calc_block("Offset WR", "Offset WR = LIMIT WR - WRT + ((BSR-BS)/2)",
            f"{lwr:.2f} - {wrt:.2f} + (({bsr:.2f}-{bs:.2f})/2)",
            f"Offset WR = {off_wr:.2f} mm", styles), sp(3),
        _calc_block("Offset WL", "Offset WL = LIMIT WL - WLT + ((BSR-BS)/2)",
            f"{lwl:.2f} - {wlt:.2f} + (({bsr:.2f}-{bs:.2f})/2)",
            f"Offset WL = {off_wl:.2f} mm", styles), sp(3),
        _calc_block("Offset OR", _d("Offset OR = Offset WR  (same lateral shift)"),
            f"= {off_wr:.2f} mm",
            f"Offset OR = {off_wr:.2f} mm", styles), sp(3),
        _calc_block("Offset OL", _d("Offset OL = Offset WL  (same lateral shift)"),
            f"= {off_wl:.2f} mm",
            f"Offset OL = {off_wl:.2f} mm", styles), sp(8),
    ]

    # ── 5. MATRIZ ORIGINAL ───────────────────────────────────
    story += [_section_header(_d("5. SURVEY MATRIX — FIELD MEASUREMENTS"), styles), sp(4),
              Paragraph(_d("Values measured on site before applying offsets:"), styles["Note"]), sp(4),
              # v775 · SUR-18: sin límites (eran 9999, y WR, WL, FR y FL salían TODAS en rojo «fuera de límite»)
              _survey_table(survey_original, {}, {}, styles), sp(8)]

    # ── 6. MATRIZ AJUSTADA ───────────────────────────────────
    story += [_section_header(_d("6. ADJUSTED SURVEY MATRIX AND ANALYSIS"), styles), sp(4)]
    min_vals = {f"MIN_{c}": analysis[f"MIN_{c}"] for c in survey_cols}
    max_vals = {f"MAX_{c}": analysis.get(f"MAX_{c}", analysis[f"MIN_{c}"]) for c in survey_cols}
    wall_limiting  = p.get("WALL_LIMITING", False)
    rpt_cut_cols   = ["OR", "OL"] if not wall_limiting else []
    rpt_ctrl       = p.get("CTRL_IN_FRAME", False)
    rpt_ctrl_side  = p.get("CTRL_SIDE", None)
    story += [_survey_table(survey_adjusted, lim_map, min_vals, styles,
                            cut_cols=rpt_cut_cols, max_vals=max_vals,
                            ctrl_in_frame=rpt_ctrl, ctrl_side=rpt_ctrl_side), sp(6)]

    # DIF por columna
    story += [Paragraph(_d("6.1  Differences against limits (column by column)"), styles["SubHead"]), sp(3)]
    for col in survey_cols:
        lim   = lim_map[col]; min_v = analysis[f"MIN_{col}"]
        max_v = analysis.get(f"MAX_{col}", min_v)
        dif_v = analysis[f"DIF_{col}"]; off_c = analysis[f"{col}_OFF_COUNT"]
        if col in OR_OL_COLS:
            formula_text = f"DIF {col} = MAX {col} - LIMIT {col}"
            subst_text   = f"{max_v:.2f} - {lim:.2f}"
        else:
            formula_text = f"DIF {col} = LIMIT {col} - MIN {col}"
            subst_text   = f"{lim:.2f} - {min_v:.2f}"
        story += [_calc_block(f"DIF {col}",
            formula_text, subst_text,
            # v590 · con su plural (decía «1 value(s)»)
            f"DIF {col} = {dif_v:.2f} mm  |  "
            + (_d("1 value out of limit") if off_c == 1
               else _d("{n} values out of limit", n=off_c)),
            styles, ok=(dif_v <= 0)), sp(3)]

    max_rl = analysis["MAX_OFF_RL"]; max_fb = analysis["MAX_OFF_FB"]
    if wall_limiting:
        max_rl_formula = "MAX OFF RL = max(DIF WR, DIF WL, max(0,DIF OR), max(0,DIF OL))  [Case 1: OR/OL count]"
        max_rl_subst   = (f"max({analysis['DIF_WR']:.2f}, {analysis['DIF_WL']:.2f}, "
                          f"{max(0.0,analysis['DIF_OR']):.2f}, {max(0.0,analysis['DIF_OL']):.2f})")
    else:
        max_rl_formula = "MAX OFF RL = max(DIF WR, DIF WL)  [Case 2: OR/OL do not count as OFF]"
        max_rl_subst   = f"max({analysis['DIF_WR']:.2f}, {analysis['DIF_WL']:.2f})"
    story += [sp(3),
        _calc_block("MAX OFF RL", max_rl_formula, max_rl_subst,
            f"MAX OFF RL = {max_rl:.2f} mm", styles), sp(3),
        _calc_block("MAX OFF FB", "MAX OFF FB = max(DIF FR, DIF FL)",
            f"max({analysis['DIF_FR']:.2f}, {analysis['DIF_FL']:.2f})",
            f"MAX OFF FB = {max_fb:.2f} mm", styles), sp(6)]

    # ── 6.2 ESTADO INICIAL ─────────────────────────────────────
    story += [
        Paragraph(_d("6.2  Initial state — limits breached before optimisation"),
                  styles["SubHead"]),
        sp(2),
        Paragraph(
            _d("State of the adjusted car BEFORE applying any optimisation "
               "displacement. It shows which limits are breached and at which "
               "levels, as the starting point for judging the improvement."),
            styles["Note"]),
        sp(3),
    ]
    surv_list_adj = (survey_adjusted.to_dict("records")
                     if hasattr(survey_adjusted, "to_dict") else list(survey_adjusted))
    story += _violations_block(surv_list_adj, lim_map, survey_cols, styles,
                                rpt_ctrl, rpt_ctrl_side)
    story += [sp(4),
              _ia_block(ia.get("estado_inicial"), styles,
                        _d("🤖 Interpretation — Initial shaft state")), sp(3),
              _ia_block(ia.get("desplazamientos"), styles,
                        _d("🤖 Interpretation — Required displacements")), sp(8)]

    # ── 7. OPTIMIZACIÓN ───────────────────────────────────────
    story += [PageBreak(), _section_header(_d("7. OPTIMISATION — FULL TRACEABILITY OF EVERY STEP"), styles), sp(4)]

    story += [
        Paragraph(_d("7.1  Optimiser parameters"), styles["SubHead"]),
        _calc_block(_d("RL search range"),
            "RL ∈ [-MAX OFF RL, +MAX OFF RL]  step 0.5 mm",
            f"[{-abs(max_rl):.2f}, {abs(max_rl):.2f}]",
            # v775 · SUR-18: los que se probaron de verdad (con holgura, el radio es negativo y decía «[1.00, -1.00] … -3»)
            f"{_d('Total RL steps evaluated')}: {len({s.get('rl') for s in step_log})}", styles), sp(3),
        _calc_block(_d("FB search range"),
            "FB ∈ [-MAX OFF FB, +MAX OFF FB]  step 0.5 mm",
            f"[{-abs(max_fb):.2f}, {abs(max_fb):.2f}]",
            f"{_d('Total FB steps evaluated')}: {len({s.get('fb') for s in step_log if s.get('fb') is not None})}", styles), sp(4),
        Paragraph(_d("Constraints applied at each step:"), styles["SubHead2"]),
        # v681 · en el idioma base (salían «Si», «Pared limitante», «Parada», «lado», «No aplica», «ultimo nivel») y con la
        # regla del muro que decidió el usuario (H3 del ciclo 4)
        Paragraph(f"  - If RL < 0: |RL| <= LIMIT R = {lr:.2f} mm", styles["Normal2"]),
        Paragraph(f"  - If RL > 0: |RL| <= LIMIT L = {ll:.2f} mm", styles["Normal2"]),
        Paragraph("  - " + (_d("Limiting wall: stop {s}, side {l}. It is never cut: if it is over its limit at its stop, "
                               "the car is pushed towards the rear to clear it (whichever way RL goes), or the step is "
                               "discarded.", s=p.get('WALL_STOP', '?'), l=p.get('WALL_SIDE', '?'))
                            if wall_limiting else _d("Limiting wall: not applicable")), styles["Normal2"]),
        Paragraph(f"  - TSW={fstr('TSW')} vs FS={fstr('FS')} - FS-TSW={cota(fv('FS')-fv('TSW'), 1)} mm - FB extra active: {'Yes' if fv('FS') > fv('TSW') and wall_limiting else 'No'}", styles["Normal2"]),
        Paragraph(
            f"  - Controller in frame: {'Yes - side ' + str(p.get('CTRL_SIDE','?')) + ' -> top level: LIMIT_O' + str(p.get('CTRL_SIDE','?')) + ' - 70 mm' if rpt_ctrl else 'No'}",
            styles["Normal2"]),
        sp(4),
        _diagram_block(_d("RL range diagram"),
            _dg_rl(lr, ll, abs(max_rl)), styles), sp(4),
        _diagram_block(_d("FB range diagram"),
            _dg_fb(abs(max_fb), fv("FB_MAX_BACK"), fv("BC_CALC"), fv("DIF_TSW_FS")), styles), sp(6),
    ]

    # ── 7.2  Log de todos los pasos ─────────────────────────────
    story += [Paragraph(_d("7.2  Log of every step evaluated"), styles["SubHead"]), sp(3)]

    valid_steps = [s for s in step_log if s.get("status") == "VALID"]

    story += [Paragraph(f"Total combinations evaluated: {len(step_log)}  |  Valid: {len(valid_steps)}", styles["Note"]), sp(3)]

    best_total = best["total_off"] if best else None
    min_off_steps = [s for s in valid_steps if s.get("total_off") == best_total] \
                    if best_total is not None else valid_steps

    # v775 · SUR-16: si son demasiados, los de menor desplazamiento (el elegido está entre ellos), en su orden
    _ver_pasos = min_off_steps
    if len(min_off_steps) > TOPE_PASOS:
        _corta = sorted(min_off_steps, key=lambda s: abs(s["rl"]) + abs(s.get("fb_applied", s["fb"])))[:TOPE_PASOS]
        _ids = {id(s) for s in _corta}
        _ver_pasos = [s for s in min_off_steps if id(s) in _ids]
    story += [
        Paragraph(
            f"Iterations with the fewest OFF values ({best_total if best_total is not None else 'N/A'}):",
            styles["SubHead2"]
        ),
        Paragraph(
            _d("Showing {a} of {b} valid iterations (only those reaching the minimum of "
               "{n} out of limit).", a=len(_ver_pasos), b=len(valid_steps), n=best_total),
            styles["Note"]
        ),
        sp(2)
    ]

    opt_pairs = {(s["rl"], s["fb"]) for s in all_solutions}

    hdr = [Paragraph(f"<b>{h}</b>", styles["Normal2"]) for h in
           ["RL", "FB", "FB applied", "OFF", "WR", "FR", "OR", "WL", "FL", "OL", "Status"]]
    valid_rows = [hdr]
    for s in _ver_pasos:
        obc        = s.get("off_by_col", {})
        fb_aplic   = s.get("fb_applied", s["fb"])
        is_opt     = (s["rl"], s["fb"]) in opt_pairs
        estado     = Paragraph("OPTIMAL" if is_opt else "", styles["Normal2"])
        fb_extra   = abs(fb_aplic - s["fb"]) > 0.01
        fb_aplic_p = Paragraph(
            f'<font color="#e67e22"><b>{cota(fb_aplic, 1)}*</b></font>' if fb_extra
            else cota(fb_aplic, 1),
            styles["Mono"])
        row = [
            Paragraph(cota(s['rl'], 1),     styles["Mono"]),
            Paragraph(cota(s['fb'], 1),     styles["Mono"]),
            fb_aplic_p,
            Paragraph(f"{s['total_off']}",  styles["Mono"]),
            Paragraph(f"{obc.get('WR',0)}", styles["Mono"]),
            Paragraph(f"{obc.get('FR',0)}", styles["Mono"]),
            Paragraph(f"{obc.get('OR',0)}", styles["Mono"]),
            Paragraph(f"{obc.get('WL',0)}", styles["Mono"]),
            Paragraph(f"{obc.get('FL',0)}", styles["Mono"]),
            Paragraph(f"{obc.get('OL',0)}", styles["Mono"]),
            estado,
        ]
        valid_rows.append(row)

    cw = [W*0.08]*10 + [W*0.20]
    t_valid = Table(valid_rows, colWidths=cw)
    cmds_v = [
        ("GRID",       (0,0),(-1,-1), 0.3, colors.lightgrey),
        ("BACKGROUND", (0,0),(-1,0),  C_SUBHEAD),
        ("TEXTCOLOR",  (0,0),(-1,0),  C_WHITE),
        ("FONTNAME",   (0,0),(-1,0),  "Helvetica-Bold"),
        ("BACKGROUND", (0,1),(-1,-1), C_GREY),
        ("TOPPADDING", (0,0),(-1,-1), 2),
        ("BOTTOMPADDING",(0,0),(-1,-1),2),
        ("LEFTPADDING",(0,0),(-1,-1), 3),
        ("FONTSIZE",   (0,1),(-1,-1), 7),
    ]
    for ri, s in enumerate(_ver_pasos, start=1):
        if (s["rl"], s["fb"]) in opt_pairs:
            cmds_v.append(("BACKGROUND", (0,ri),(-1,ri), C_BEST))
            cmds_v.append(("FONTNAME",   (0,ri),(-1,ri), "Helvetica-Bold"))
        obc = s.get("off_by_col", {})
        for ci, col in enumerate(["WR","FR","OR","WL","FL","OL"], start=4):
            if obc.get(col, 0) > 0:
                cmds_v.append(("BACKGROUND", (ci,ri),(ci,ri), C_RED_BG))
    t_valid.setStyle(TableStyle(cmds_v))
    story += [t_valid, sp(6)]

    # ── 7.3  Resultado final ────────────────────────────────────
    story += [Paragraph(f"7.3  {_d('Final result')}", styles["SubHead"]), sp(3)]
    if best:
        n_sol     = len(all_solutions)
        best_pair_r = (best["rl"], best["fb"])
        # Ordenar consistente con el optimizer: usar fb_applied
        sorted_sols = sorted(
            all_solutions,
            key=lambda s: (
                0 if (s["rl"], s["fb"]) == best_pair_r else 1,
                abs(s["rl"]) + abs(s.get("fb_applied", s["fb"]))
            )
        )
        story += [
            _calc_block(_d("Optimisation summary"),
                _d("Criterion 1: fewest values out of limit\nCriterion 2 (tie-break): lowest total displacement |RL| + |FB applied|"),
                f"Candidates with minimum OFF: {n_sol}  |  Values out of limit: {best['total_off']}",
                f"{_d('Selected')}: RL={cota(best['rl'], 1)} mm, FB iterated={cota(best['fb'], 1)} mm, FB applied={cota(best.get('fb_applied', best['fb']), 1)} mm",
                styles, ok=(best["total_off"] == 0)),
            sp(6),
        ]
        if n_sol > TOPE_SOLUCIONES:
            story += [Paragraph(_d("{n} solutions tie: the {k} with the smallest shift are detailed here.", n=n_sol, k=TOPE_SOLUCIONES),
                                styles["Note"]), sp(3)]
        for idx_sol, sol in enumerate(sorted_sols[:TOPE_SOLUCIONES]):
            is_best   = (sol["rl"], sol["fb"]) == best_pair_r
            prefix    = _d("SELECTED") + " - " if is_best else ""
            fb_ap     = sol.get("fb_applied", sol["fb"])
            fb_suffix = f"  |  FB applied = {cota(fb_ap, 1)} mm" if abs(fb_ap - sol["fb"]) > 0.01 else ""
            story += [
                # v763 · con `cota`: en bruto, un paso de un radio de 3.02 salía «RL = -0.020000000000000018 mm»
                _subheader(f"{prefix}Solution {idx_sol+1} of {n_sol} — RL = {cota(sol['rl'], 1)} mm  |  "
                           f"FB = {cota(sol['fb'], 1)} mm{fb_suffix}", styles),
                sp(3),
                Paragraph(_d("Matrix with displacements applied:"), styles["Note"]), sp(3),
            ]
            sol_df  = pd.DataFrame(sol["matrix"])
            sol_min = {f"MIN_{c}": min(sol_df[c]) for c in survey_cols}
            sol_max = {f"MAX_{c}": max(sol_df[c]) for c in survey_cols}
            # ⚠️ v681 · H3 del ciclo 4: las columnas de corte en los DOS casos (con muro se corta todo menos el muro), con la
            # MISMA definición que el informe del cliente y la pantalla (`interpretation.cortes_por_piso`).
            from core.interpretation import cortes_por_piso as _cpp, muro_de as _mdf, texto_muro as _txm
            _cps = {c["piso"]: c for c in _cpp({"LIMIT_OR": lim_map["OR"], "LIMIT_OL": lim_map["OL"]}, sol, p)}
            sol_df.insert(3, "CUT OR", [cota(_cps[i + 1]['cortar_OR_mm'], 1) if _cps.get(i + 1, {}).get("cortar_OR_mm")
                                        else "" for i in range(len(sol_df))])
            sol_df.insert(7, "CUT OL", [cota(_cps[i + 1]['cortar_OL_mm'], 1) if _cps.get(i + 1, {}).get("cortar_OL_mm")
                                        else "" for i in range(len(sol_df))])
            story  += [_survey_table(sol_df, lim_map, sol_min, styles,
                                     cut_cols=rpt_cut_cols, max_vals=sol_max,
                                     ctrl_in_frame=rpt_ctrl, ctrl_side=rpt_ctrl_side), sp(3)]
            story += [Paragraph(
                _d("CUT OR = OR - LIMIT OR  /  CUT OL = OL - LIMIT OL  "
                   "(amount to cut if it exceeds the limit; blank = within)"),
                styles["Note"]), sp(3)]
            if wall_limiting and _mdf(p):
                story += [Paragraph(esc_pdf(_txm(_mdf(p), sol)), styles["Note"]), sp(3)]
            sol_sum = []
            for col in survey_cols:
                lim = lim_map[col]
                # v775 · SUR-15: con el −70 del controlador en el último piso, como cuenta el optimizador
                _rc = LM.resumen_columna([r[col] for r in sol["matrix"]], col, lim, p, muro_librado(p, sol))
                ext, dif, viols = _rc["extremo"], _rc["dif"], [str(x) for x in _rc["pisos"]]
                off = len(viols)
                lbl = _d("Maximum (mm)") if col in OR_OL_COLS else _d("Minimum (mm)")
                sol_sum.append({
                    # v685 · la cabecera de esta tabla salía en español en el informe de gestión
                    _d("Column"):       col,
                    _d("Limit (mm)"):   f"{lim:.2f}",
                    _d("Out of limit"): off,
                    _d("Levels"):       ", ".join(viols) if viols else "—",
                    lbl:             f"{ext:.2f}",
                    _d("Diff vs Limit"): f"{dif:.2f}",
                })
            story += [_summary_table(sol_sum, styles), sp(6)]
    else:
        story += [Paragraph(_d("No valid combination was found."), styles["Normal2"]), sp(4)]

    story += [_ia_block(ia.get("solucion_optima"), styles,
                        _d("🤖 Interpretation — Optimal solution found")), sp(3)]
    if ia.get("evasion_pared"):
        story += [_ia_block(ia.get("evasion_pared"), styles,
                            _d("🤖 Interpretation — Limiting wall avoidance")), sp(3)]
    story += [sp(4)]

    # ── 8. DIAGRAMA DE POSICIONAMIENTO — PLANTA POR PISO ──────
    story += [PageBreak(), _section_header(_d("8. POSITIONING DIAGRAM — FLOOR PLAN PER LEVEL"), styles), sp(2),
              Paragraph(_d("Top view of how the car fits in the shaft, floor by floor "
                           "(matrix of the selected solution). Green = within limit, "
                           "orange = at the limit, red = out."), styles["Note"]), sp(4)]
    diag_sol = best if best else None
    if diag_sol and diag_sol.get("matrix"):
        mat        = diag_sol["matrix"]
        n_fl       = len(mat)
        rpt_limmap = {c: lim_map[c] for c in ["WR", "FR", "OR", "WL", "FL", "OL"]}
        c_in_frame = p.get("CTRL_IN_FRAME", False)
        c_side     = p.get("CTRL_SIDE", None)
        drawn = 0
        for i, row in enumerate(mat):
            svg  = floor_plan_svg(p, calculated, row, i, rpt_limmap,
                                  c_in_frame, c_side, is_last=(i == n_fl - 1),
                                  rl=best.get("rl", 0),
                                  fb=best.get("fb_applied", best.get("fb", 0)),
                                  n_floors=n_fl, proyecto=str(p.get("PROYECTO", "")), librado=muro_librado(p, best))
            draw = _svg_flowable(svg, W * 0.66)
            if draw is not None:
                story += [draw, sp(6)]
                drawn += 1
                if drawn % 2 == 0 and i < n_fl - 1:
                    story += [PageBreak()]
        if drawn == 0:
            story += [Paragraph(_d("Diagram not available in this environment."), styles["Note"]), sp(6)]
    else:
        story += [Paragraph(_d("No solution to plot."), styles["Note"]), sp(6)]

    # ── 9. BSR vs BS ─────────────────────────────────────────
    story += [PageBreak(), _section_header(_d("9. BSR vs BS ANALYSIS"), styles), sp(4)]
    if not bs_result.get("needed"):
        story += [_calc_block(_d("Condition"), _d("BSR >= BS  ->  No adjustment required"),
            f"{fstr('BSR')} >= {fstr('BS')}", _d("No shaft adjustment required"),
            styles, ok=True), sp(6)]
    else:
        dif_bs = bs_result.get("dif_original", 0)
        story += [
            _calc_block("DIF BS", _d("DIF BS = BS - BSR  (when BSR < BS)"),
                f"{fstr('BS')} - {fstr('BSR')}", f"DIF BS = {dif_bs:.2f} mm",
                styles, ok=False), sp(4),
            Paragraph(_d("Step search across the 3 ranges (0.5 mm step):"), styles["SubHead2"]),
            _calc_block(_d("Range 1 — Zone ZB"), _d("Cycles from 0 to LIMIT ZB"),           # v685 · era «Rango 1 — Zona ZB»
                f"[0  ->  {lzb:.2f}]", _d("Looking for the step where the DIF BS subtraction reaches 0"), styles), sp(3),
            _calc_block(_d("Range 2 — Zone OB"), _d("Cycles from LIMIT ZB to (LIMIT ZB + LIMIT OB)"),
                f"[{lzb:.2f}  ->  {lzb+lob:.2f}]", _d("Looking for the step where the DIF BS subtraction reaches 0"), styles), sp(3),
            _calc_block(_d("Range 3 — Extended zone"), _d("Cycles from (LIMIT ZB + LIMIT OB) to 1000"),
                f"[{lzb+lob:.2f}  ->  1000]", _d("Looking for the step where the DIF BS subtraction reaches 0"), styles), sp(4),
        ]
        if bs_result.get("step") is not None:
            story += [_calc_block(_d("Result"), _d("Step found"),
                # v763 · en el idioma del documento (decía «Rango», «Zona» y «Paso», visto al leer para A4) y el paso con `cota`
                _d("Range: {r}  |  Zone: {z}", r=bs_result.get('range'), z=bs_result.get('range_name')),
                _d("Step = {s} mm", s=cota(bs_result.get('step'), 1)), styles, ok=True)]
        else:
            story += [Paragraph(_d("No step was found in any range."), styles["Normal2"])]
        story.append(sp(4))

    story += [_ia_block(ia.get("bsr_vs_bs"), styles,
                        _d("🤖 Interpretation — BSR vs BS analysis")), sp(6)]

    # ── 10. CONSIDERACIONES FINALES ──────────────────────────
    if ia.get("consideraciones"):
        story += [
            _section_header(_d("10. FINAL CONSIDERATIONS AND POINTS TO CHECK ON SITE"), styles),
            sp(4),
            _ia_block(ia.get("consideraciones"), styles,
                      _d("🤖 Critical points for the installation team")),
            sp(8),
        ]

    # ── 11. CRONOGRAMA Y CURVA S ─────────────────────────────
    if schedule and schedule.get("activities"):
        story += [PageBreak(), _section_header(_d("11. PROJECT MANAGEMENT — SCHEDULE AND S-CURVE"), styles), sp(2),
                  Paragraph(f"Start: {schedule['start_date'].strftime('%d/%m/%Y')}  |  "
                            f"Estimated finish: {schedule['fecha_fin'].strftime('%d/%m/%Y')}  |  "
                            f"Duration: {schedule['total_dias']} days", styles["Note"]), sp(4)]
        sdraw = _svg_flowable(schedule_svg(schedule), W)
        if sdraw is not None:
            story += [sdraw, sp(6)]
        srows = schedule_table(schedule)
        thead = [Paragraph(f"<b>{h}</b>", styles["Normal2"]) for h in
                 [_d("Activity"), _d("Start"), _d("End"), _d("Days"), _d("Weight %")]]
        trows = [thead]
        for r in srows:
            trows.append([
                Paragraph(esc_pdf(r["Actividad"]), styles["Normal2"]),
                Paragraph(esc_pdf(r["Inicio"]), styles["Normal2"]),
                Paragraph(esc_pdf(r["Fin"]), styles["Normal2"]),
                Paragraph(esc_pdf(r["Duración (d)"]), styles["Normal2"]),
                Paragraph(esc_pdf(r["Peso (%)"]), styles["Normal2"]),
            ])
        stab = Table(trows, colWidths=[W*0.42, W*0.16, W*0.16, W*0.10, W*0.16])
        stab.setStyle(TableStyle([
            ("GRID", (0,0),(-1,-1), 0.3, colors.lightgrey),
            ("BACKGROUND", (0,0),(-1,0), C_SUBHEAD),
            ("TEXTCOLOR", (0,0),(-1,0), C_WHITE),
            ("TOPPADDING", (0,0),(-1,-1), 3), ("BOTTOMPADDING", (0,0),(-1,-1), 3),
        ]))
        story += [stab, sp(8)]

    # ── 12. ESQUEMA DE PLOMADO DEFINITIVO ────────────────────
    if plumb:
        _pd = plumb.get("displacement") or {}
        story += [PageBreak(),
                  _section_header(_d("12. FINAL PLUMB LINE LAYOUT"), styles), sp(2),
                  Paragraph(_d("Plumb lines with the displacements determined by the survey. The "
                               "assembly (plumb lines + theoretical walls + template) moves "
                               "as a block; the real walls stay fixed. Zero axis = left "
                               "real wall."), styles["Note"]), sp(2)]
        if _pd.get("origen") == "survey":
            story += [Paragraph(
                f"{_d('Applied shift')}: lateral (rl) = {cota(_pd.get('rl', 0), 1)} mm · "
                f"frontal (fb) = {cota(_pd.get('fb', 0), 1)} mm.   "
                f"DBP = {cota(plumb['dbp'], 1)} mm · DBPW = {cota(plumb['dbpw'], 1)} mm · RW = {cota(plumb['rw'], 1)} mm.",
                styles["Normal2"]), sp(4)]
        pdraw = _svg_flowable(plumb_svg(plumb, proyecto=str(p.get("PROYECTO", ""))), W)
        if pdraw is not None:
            story += [pdraw, sp(6)]
        piso = _svg_flowable(plumb_iso_svg(plumb, proyecto=str(p.get("PROYECTO", ""))), W * 0.50)
        if piso is not None:
            story += [piso, sp(8)]
        pfic = _svg_flowable(plumb_card_svg(plumb, proyecto=str(p.get("PROYECTO", ""))), W * 0.62)
        if pfic is not None:
            story += [pfic, sp(6)]
        phead = [Paragraph(f"<b>{h}</b>", styles["Normal2"]) for h in
                 [_d("Line"), _d("X start (mm)"), _d("X end (mm)"), _d("Shifted")]]
        ptrows = [phead]
        for r in plumb_table(plumb):
            ptrows.append([Paragraph(esc_pdf(r["Línea"]), styles["Normal2"]),
                           Paragraph(esc_pdf(r["X inicial (mm)"]), styles["Normal2"]),
                           Paragraph(esc_pdf(r["X final (mm)"]), styles["Normal2"]),
                           Paragraph(esc_pdf(r["Desplazada"]), styles["Normal2"])])
        ptab = Table(ptrows, colWidths=[W*0.40, W*0.20, W*0.20, W*0.20])
        ptab.setStyle(TableStyle([
            ("GRID", (0,0),(-1,-1), 0.3, colors.lightgrey),
            ("BACKGROUND", (0,0),(-1,0), C_SUBHEAD),
            ("TEXTCOLOR", (0,0),(-1,0), C_WHITE),
            ("TOPPADDING", (0,0),(-1,-1), 3), ("BOTTOMPADDING", (0,0),(-1,-1), 3),
        ]))
        story += [ptab, sp(6)]

        # Distancias de verificación en campo (plomo ↔ pared real)
        story += [Paragraph(f"<b>{_d('Field check — plumb line ↔ real wall distances')}</b>",
                            styles["Normal2"]), sp(2)]
        # v589 · la cabecera en el idioma del documento (salía «Medida» / «Distancia (mm)»)
        chead = [Paragraph(f"<b>{h}</b>", styles["Normal2"]) for h in [_d("Measurement"), _d("Distance (mm)")]]
        ctrows = [chead]
        for r in plumb_checks(plumb):
            ctrows.append([Paragraph(esc_pdf(r["Medida"]), styles["Normal2"]),
                           Paragraph(esc_pdf(r["Distancia (mm)"]), styles["Normal2"])])
        ctab = Table(ctrows, colWidths=[W*0.72, W*0.28])
        ctab.setStyle(TableStyle([
            ("GRID", (0,0),(-1,-1), 0.3, colors.lightgrey),
            ("BACKGROUND", (0,0),(-1,0), C_SUBHEAD),
            ("TEXTCOLOR", (0,0),(-1,0), C_WHITE),
            ("TOPPADDING", (0,0),(-1,-1), 3), ("BOTTOMPADDING", (0,0),(-1,-1), 3),
        ]))
        story += [ctab, sp(8)]

    # ── PIE ──────────────────────────────────────────────────
    story += [sp(8), HRFlowable(width="100%", thickness=0.5, color=colors.lightgrey), sp(4),
              Paragraph(_d("Elevator Survey Analyzer — Automatically generated report"), styles["SmallCenter"]),
              Paragraph(f"Date: {clock.now().strftime('%d/%m/%Y %H:%M')}", styles["SmallCenter"])]

    doc.build(story)
    buf.seek(0)
    return buf.getvalue()
