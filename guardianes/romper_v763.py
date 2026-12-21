# -*- coding: utf-8 -*-
"""Bateria de roturas de v763 (lo visto al medir v762: los cálculos y las tablas a la centésima, el Survey y sus dos
informes sin `.1f`, los textos que escribe la app para el cliente, las razones del optimizador, los rangos de BSR vs
BS y el título de la ficha de Plumb que no encaja).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un corte o un desplazamiento que en obra se lee con un decimal
menos del calculado, una tabla que dice otra cosa que su PDF, y la ficha que PARA el replanteo dicha en pequeño.
⚠️ Trampa 55: `tool_pdf` formatea los floats y las herramientas ya le pasan texto — la rotura de cada lado se prueba
por el camino donde es la ÚNICA (el PDF de las herramientas con su texto; `tool_pdf` con un float directo).
"""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v763"
TOPE_S = 900
TB = "core/tabla.py"
TP = "core/tool_pdf.py"
BM = "core/buffer_cut.py"
BC = "core/buffer_cut_ui.py"
BL = "core/belting.py"
BE = "core/belting_ui.py"
PM = "core/plumb.py"
RC = "core/rail_cut_ui.py"
BS = "core/bs_logic.py"
SV = "core/survey_ui.py"
IN = "core/interpretation.py"
OP = "core/optimizer.py"
RP = "core/report.py"
UR = "core/user_report.py"
DG = "core/diagrams.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── los cálculos ──
    ("⚠️ Buffers vuelve a redondear el corte a 1 decimal (440 − 420.25 = «19.8»)", BM,
     [("        cut = round(hkp - v, 2)", "        cut = round(hkp - v, 1)")]),
    ("Buffers: el umbral vuelve a 0.05 («-0.04» junto a «ok»)", BM, [("\n_TOL = 0.005\n", "\n_TOL = 0.05\n")]),
    ("⚠️ Belting I: el DSTS vuelve a 1 decimal (21.25 → 21.2)", BL,
     [('                    "dsts": round(compute_dsts(hgp, hq, h), 2)})', '                    "dsts": round(compute_dsts(hgp, hq, h), 1)})')]),
    ("⚠️ Belting II: DTFFLCWS vuelve a 1 decimal", BL,
     [('                      "dtf": round(a + s, 2), "dtf_tol": round(a_tol + s, 2)})',
       '                      "dtf": round(a + s, 1), "dtf_tol": round(a_tol + s, 1)})')]),
    ("Belting II: B y A vuelven a 1 decimal", BL,
     [('    return {"buf": round(buf, 2), "b": round(b, 2), "a": round(a, 2), "a_tol": round(a_tol, 2),',
       '    return {"buf": round(buf, 1), "b": round(b, 1), "a": round(a, 1), "a_tol": round(a_tol, 1),')]),
    ("Belting II: el pie del dibujo vuelve a «HQ 14.0 m»", BL,
     [('    _orig = (_d("HQ {h} m ≤ {t} m", h=f"{hq_mm/1000:.3f}", t=e_tope) if e_tope else',
       '    _orig = (_d("HQ {h} m ≤ {t} m", h=f"{hq_mm/1000:.1f}", t=e_tope) if e_tope else')]),
    ("Belting: `_posicion` vuelve a 0.05 («at the top FFL» con un DSTS de 0.03)", BE,
     [("    if abs(v) < 0.005:", "    if abs(v) < 0.05:")]),
    ("⚠️ `plumb_table` vuelve a `round(…, 1)` (X final «69.2» con 69.25)", PM,
     [('            "X final (mm)":   cota(d["x"], 1),', '            "X final (mm)":   round(d["x"], 1),')]),
    ("`plumb_table`: X inicial vuelve a `round(…, 1)`", PM,
     [('            "X inicial (mm)": cota(d["x0"], 1),', '            "X inicial (mm)": round(d["x0"], 1),')]),
    ("`plumb_checks` vuelve a `round(…, 1)`", PM,
     [('         "Distancia (mm)": cota(v.get("plomo_izq_pared_izq", 0.0), 1)},',
       '         "Distancia (mm)": round(v.get("plomo_izq_pared_izq", 0.0), 1)},')]),
    ("`bs_logic`: el rango vuelve al float en bruto («[0, 15.299999999999999]»)", BS,
     [('        (0.0,                 limit_zb,                 "ZB",       f"[0, {cota(limit_zb)}]"),',
       '        (0.0,                 limit_zb,                 "ZB",       f"[0, {limit_zb}]"),')]),
    # ── las tablas y el PDF ──
    ("⚠️ `tabla.mm1` vuelve a una columna numérica `%.1f`", TB,
     [('        return st.column_config.Column(label, width=width, help=help, alignment="right")',
       '        return st.column_config.NumberColumn(label, format="%.1f", width=width, help=help)')]),
    ("⚠️ `tool_pdf`: un float de una tabla vuelve a `str()` («1512.4999999»)", TP,
     [('        data.append([Paragraph(esc_pdf(cota(f.get(c), 1) if isinstance(f.get(c), float) else f.get(c, "")),',
       '        data.append([Paragraph(esc_pdf(f.get(c, "")),')]),
    ("⚠️ Buffers: la celda del corte vuelve a ser el número (la tabla pierde el «.0» y el PDF va por `tool_pdf`)", BC,
     [('        _col_mm: cota(b["CutBuffer"], 1),', '        _col_mm: b["CutBuffer"],')]),
    ("Buffers: la celda del HKPR vuelve a `round(…, 1)`", BC,
     [('        f"{_rM} (mm)":  cota(b["HKPR"], 1),', '        f"{_rM} (mm)":  round(b["HKPR"], 1),')]),
    ("⚠️ Rails: la matriz de resultados vuelve a `round(…, 1)` («500.2»)", RC,
     [("    cols = {f\"{d('Lift')} {i+1}\": [cota(per_elev_values[i][lab], 1) for lab in labels]",
       "    cols = {f\"{d('Lift')} {i+1}\": [round(per_elev_values[i][lab], 1) for lab in labels]")]),
    ("⚠️ Rails caso 1: el PDF vuelve a `round(…, 1)` (el `tool_pdf` lo escribe, pero ya sin la centésima)", RC,
     [('                       "RC (mm)": cota(x["RC"], 1), "CutRC (mm)": cota(x["CutRC"], 1),',
       '                       "RC (mm)": round(x["RC"], 1), "CutRC (mm)": round(x["CutRC"], 1),')]),
    ("Rails caso 2: el PDF vuelve a `round(…, 1)`", RC,
     [('                       **{k: cota(float(x.get(k) or 0), 1)                   # v763 · como la pantalla',
       '                       **{k: round(float(x.get(k) or 0), 1)')]),
    ("⚠️ Belting I: la celda del DSTS vuelve a ser el número", BE,
     [('        "DSTS (mm)": cota(r["dsts"], 1),', '        "DSTS (mm)": r["dsts"],')]),
    ("Belting I: la celda del HGPR vuelve a `round(…, 1)`", BE,
     [('        "HGPR (mm)": cota(r["hgpr"], 1),', '        "HGPR (mm)": round(float(r["hgpr"]), 1),')]),
    ("Belting II: la celda de DTFFLCWS vuelve a ser el número", BE,
     [('"DTFFLCWS (mm)": cota(f["dtf"], 1)}   # v763 · texto', '"DTFFLCWS (mm)": f["dtf"]}')]),
    # ── el Survey ──
    ("⚠️ el Survey: `_cota1` vuelve a 1 decimal («31.2» con un WR de 31.25)", SV,
     [("    return cota(v, 1) if isinstance(v, float) else v", "    return round(v, 1) if isinstance(v, float) else v")]),
    ("el Survey: la matriz de la solución vuelve a `precision=1`", SV,
     [("st.dataframe(_por_paradas(sol_df).style.apply(sol_highlighter, axis=None).format(_cota1),",
       "st.dataframe(_por_paradas(sol_df).style.apply(sol_highlighter, axis=None).format(precision=1),")]),
    ("⚠️ el Survey: la cifra de RL vuelve a `:+.1f`", SV,
     [("""            _K = [("rl", t("Lateral (RL)"), f"{cota(_b['rl'], 1, signo=True)} mm", t("see the plumb setting"),""",
       """            _K = [("rl", t("Lateral (RL)"), f"{_b['rl']:+.1f} mm", t("see the plumb setting"),""")]),
    ("el Survey: el título de cada solución vuelve a `:+.1f`", SV,
     [("""                             f"RL = {cota(sol['rl'], 1, signo=True)} mm  |  FB = {cota(sol['fb'], 1, signo=True)} mm{fb_suffix}")""",
       """                             f"RL = {sol['rl']:+.1f} mm  |  FB = {sol['fb']:+.1f} mm{fb_suffix}")""")]),
    ("el Survey: lo guardado vuelve a `:+.1f`", SV,
     [("""                        _resumen = (f"RL {cota(_best.get('rl', 0), 1, signo=True)} · "              # v763 · A4""",
       """                        _resumen = (f"RL {_best.get('rl', 0):+.1f} · \"""")]),
    ("el Survey: DBP vuelve a `.1f`", SV,
     [("""            pm1.metric(t("DBP"),  f"{cota(plumb_res['dbp'], 1)} mm")""",
       """            pm1.metric(t("DBP"),  f"{plumb_res['dbp']:.1f} mm")""")]),
    ("el Survey: el paso de BSR vs BS vuelve en bruto", SV,
     [("""                         "Zone: **{z}**", s=cota(bs_result['step'], 1), r=bs_result['range'],""",
       """                         "Zone: **{z}**", s=bs_result['step'], r=bs_result['range'],""")]),
    # ── los textos del cliente (interpretation) ──
    ("⚠️ `interpretation`: el desplazamiento lateral vuelve a «%.1f» («3.2 mm to the RIGHT» con −3.25)", IN,
     [('    return "no lateral shift" if s == "none" else "%s mm to the %s" % (cota(abs(rl), 1), s.upper())   # v763 · A4',
       '    return "no lateral shift" if s == "none" else "%.1f mm to the %s" % (abs(rl), s.upper())')]),
    ("`interpretation`: el umbral del sentido vuelve a 0.05", IN,
     [('    return "rear" if fb > 0.005 else "front" if fb < -0.005 else "none"          # v763 · ídem',
       '    return "rear" if fb > 0.05 else "front" if fb < -0.05 else "none"')]),
    ("⚠️ `cortes_por_piso` vuelve a 1 decimal (17.25 → 17.2)", IN,
     [('        c_or = round(float(row.get("OR", 0) or 0) - (lim_or - (70 if _ult and ctrl == "R" else 0)), 2)',
       '        c_or = round(float(row.get("OR", 0) or 0) - (lim_or - (70 if _ult and ctrl == "R" else 0)), 1)')]),
    ("`hechos`: el desplazamiento lateral vuelve a 1 decimal", IN,
     [('        rl = round(_num(best.get("rl")), 2)', '        rl = round(_num(best.get("rl")), 1)')]),
    ("`hechos`: los límites vuelven a 1 decimal", IN,
     [('    limite = {c: round(_num(lim.get("LIMIT_%s" % c)), 2) for c in _COLS}',
       '    limite = {c: round(_num(lim.get("LIMIT_%s" % c)), 1) for c in _COLS}')]),
    ("`texto_cortes` vuelve a «%.1f»", IN,
     [('            partes.append("%s mm on the left side" % cota(c["cut_left_side_of_opening_mm"], 1))     # v763 · A4',
       '            partes.append("%.1f mm on the left side" % c["cut_left_side_of_opening_mm"])')]),
    ("`revisar` vuelve a redondear los hechos a 1 decimal («3.3» deja de valer para 3.25)", IN,
     [('        out.add(round(abs(float(x)), 2))          # v763 · a la centésima, como los hechos (con ±0.051 al comparar)',
       '        out.add(round(abs(float(x)), 1))')]),
    ("`empuje_extra` vuelve a 1 decimal", IN,
     [('    return round(abs(_num(b.get("fb_applied", b.get("fb"))) - _num(b.get("fb"))), 2)        # v763 · A4',
       '    return round(abs(_num(b.get("fb_applied", b.get("fb"))) - _num(b.get("fb"))), 1)')]),
    ("`texto_muro` vuelve a «%.1f»", IN,
     [('                % (muro["stop"], lado, cota(abs(_num(b.get("fb_applied", b.get("fb")))), 1)))       # v763 · A4',
       '                % (muro["stop"], lado, round(abs(_num(b.get("fb_applied", b.get("fb")))), 1)))')]),
    # ── el optimizador, los dos informes, la ficha ──
    ("el optimizador: la razón de |RL| vuelve a `.1f` («3.2 > 3.2»)", OP,
     [('                "reason": f"|RL|={cota(abs(rl), 1)} > LIMIT R={cota(limit_r, 1)}",',
       '                "reason": f"|RL|={abs(rl):.1f} > LIMIT R={limit_r:.1f}",')]),
    ("el informe de la oficina: el título de la solución vuelve en bruto", RP,
     [("""                _subheader(f"{prefix}Solution {idx_sol+1} of {n_sol} — RL = {cota(sol['rl'], 1)} mm  |  \"""",
       """                _subheader(f"{prefix}Solution {idx_sol+1} of {n_sol} — RL = {sol['rl']} mm  |  \"""")]),
    ("el informe de la oficina: el paso vuelve a «Rango / Zona / Paso»", RP,
     [("""                _d("Range: {r}  |  Zone: {z}", r=bs_result.get('range'), z=bs_result.get('range_name')),""",
       """                f"Rango: {bs_result.get('range')}  |  Zona: {bs_result.get('range_name')}",""")]),
    ("el informe de la oficina: la matriz vuelve a llegar redondeada a 1 decimal", RP,
     [("            cell_data[(i, col)] = (viol, round(v, 2), el, excess)",
       "            cell_data[(i, col)] = (viol, round(v, 1), el, excess)")]),
    ("⚠️ el informe del cliente: la cifra de RL vuelve a `:+.1f`", UR,
     [('            (d("Lateral shift (RL)"), f"{cota(rl, 1, signo=True)} mm", None),',
       '            (d("Lateral shift (RL)"), f"{rl:+.1f} mm", None),')]),
    ("el informe del cliente: la matriz vuelve a `.1f`", UR,
     [('                cells.append(Paragraph(cota(v, 1), styles["UCell"]))       # v763 · A4 (un WR 31.25 salía «31.2»)',
       '                cells.append(Paragraph(f"{v:.1f}", styles["UCell"]))')]),
    ("el dibujo de planta: RL vuelve a `:+.1f`", DG,
     [("""                 f'RL {cota(_rl, 1, signo=True)} mm  ({_d("lateral")})</text>')      # v763 · A4""",
       """                 f'RL {_rl:+.1f} mm  ({_d("lateral")})</text>')""")]),
    ("⚠️ la ficha que no encaja: el título vuelve a 9.5 (más pequeño que su explicación)", PM,
     [('        _fs, _tx = texto_svg.ajustado(_d("DOES NOT FIT — DO NOT SET OUT"), VW - 40, 14, True)',
       '        _fs, _tx = texto_svg.ajustado(_d("DOES NOT FIT — DO NOT SET OUT"), VW - 40, 9.5, True)')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           SV, [("def _cota1(v):", "def _cota1(v):  # control")])


def aplica(rel, cambios):
    p = os.path.join(RAIZ, rel)
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
    crlf = "\r\n" in txt
    for viejo, nuevo in cambios:
        if crlf:
            viejo, nuevo = viejo.replace("\n", "\r\n"), nuevo.replace("\n", "\r\n")
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    print("0. Verde de base")
    if not corre():
        print("  MAL    el guardián NO está en verde sin roturas: no se sigue")
        sys.exit(1)
    print("  ok")
    print("")
    print("1. Roturas (cada una debe ponerlo ROJO)")
    cazadas, total, saltadas, colgadas = 0, len(ROTURAS), [], []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, det = aplica(rel, cambios)
        if ok is None:
            saltadas.append(desc)
            print("  ??       %s  (ancla %s)" % (desc, det))
            continue
        try:
            verde = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        if verde is None:
            colgadas.append(desc)
            print("  COLGADA  %s" % desc)
            continue
        if not verde:
            cazadas += 1
        print("  %s %s" % ("CAZADA  " if not verde else "ESCAPADA", desc))

    print("")
    print("2. Control (debe seguir VERDE)")
    _d, _r, _c = CONTROL
    _ok, bak, p, det = aplica(_r, _c)
    control_ok = False
    if _ok is None:
        print("  ??      ancla del control %s" % det)
    else:
        try:
            control_ok = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        print("  %s %s" % ("ok     " if control_ok else "MAL    ", _d))

    print("")
    print("=== %d de %d roturas cazadas ===" % (cazadas, total))
    if saltadas:
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado" % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGADAS (superaron %d s)" % (len(colgadas), TOPE_S))
    sys.exit(0 if (cazadas == total and control_ok and not saltadas and not colgadas) else 1)
