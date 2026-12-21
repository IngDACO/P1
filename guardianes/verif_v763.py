# -*- coding: utf-8 -*-
"""v763 · lo visto al medir v762 (informes de Codex del 21/12, validacion_2026-12-21.md, A4 hasta el final).

v762 escribió las cotas con `num.cota` (hasta 2 decimales, los que tienen), pero al medirlo en producción:
1. Los CÁLCULOS seguían redondeando su resultado a 1 decimal: Buffers 440 − 420.25 salía «19.8» al lado de un
   «420.25»; el DSTS y el caso II de Belting; las tablas de Plumb (`plumb_table`, `plumb_checks`) y de Rails. Y las
   tablas de la pantalla, con `tabla.mm1` (`%.1f`, un formato por COLUMNA), no podían decir «20.0» y «19.75» a la vez.
2. El Survey seguía con `.1f` (RL/FB, DBP/DBPW/RW, los cortes, el resumen guardado), sus matrices con
   `Styler.format(precision=1)`, el informe del cliente igual, y los textos que escribe la app para el cliente
   (`interpretation`) y las razones del optimizador con `%.1f`. La red de verif_v762 miraba `:.0f`, no `.1f` ni
   `round(…, 1)` (trampa 30).
3. La ficha de Plumb: el título «DOES NOT FIT — DO NOT SET OUT» iba a 9.5, más pequeño que su explicación.
Y al leer para esto: `bs_logic` escribía los rangos con el float en bruto («[0, 15.299999999999999]»), el informe de
la oficina «RL = -0.020000000000000018 mm» y «Rango / Zona / Paso» en español.

Sin red ni escrituras: lo sustituido se guarda y se restaura (trampa 48).
"""
import ast
import io
import os
import re
import sys

RAIZ = r"C:\Users\diego\P1\survey_app"
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FALLOS = []
N_OK = [0]


def chk(nombre, cond, detalle=""):
    print(("  OK    " if cond else "  FALLO ") + nombre + ("" if cond else f"\n          → {detalle!r}"[:900]))
    if cond:
        N_OK[0] += 1
    else:
        FALLOS.append(nombre)


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8", newline="").read()


def funcion(src, nombre):
    return next((n for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and n.name == nombre), None)


import pandas as pd                                                            # noqa: E402
from streamlit.testing.v1 import AppTest                                       # noqa: E402
from core import num as N                                                      # noqa: E402
from core import buffer_cut as BC, belting as BL, plumb as PL, bs_logic as BSL  # noqa: E402
from core import interpretation as I, tabla, texto_svg                          # noqa: E402
from core import tool_save_ui as _TS0, toolruns as _TR0                         # noqa: E402
_RG_REAL, _TRC_REAL = _TS0.render_guardar, _TR0.is_configured   # trampa 48: los guiones los sustituyen

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("1. Los cálculos, a la centésima")
_r = BC.compute_buffer_cut(440, [420.25, 440.04, 460])
_b = _r["buffers"]
chk("⚠️ Buffers: 440 − 420.25 = 19.75 (salía 19.8, visto al medir v762), y su «mm» igual",
    _b[0]["CutBuffer"] == 19.75 and _b[0]["mm"] == 19.75 and _b[0]["accion"] == "cortar", _b[0])
chk("…y lo que se ve distinto de 0 cuenta: 440.04 → «below» y «check» (con 0.05 era «ok» junto a un «-0.04»)",
    _b[1]["CutBuffer"] == -0.04 and _b[1]["accion"] == "debajo" and _b[1]["warn"], _b[1])
chk("…un buffer a nivel sigue «ok»", BC.compute_buffer_cut(440, [440.0])["buffers"][0]["accion"] == "ok")
_d = BL.compute_belting(85, 14000, [120.25])
chk("⚠️ Belting I: DSTS = 120.25 − 85 − 14 = 21.25 (a 1 decimal, 21.2)", _d[0]["dsts"] == 21.25, _d)
_c2 = BL.compute_caso2(1500.5, 200.25, 100, 85, 20, 100, [("Above", 10.25)])
chk("⚠️ Belting II: B, A y DTFFLCWS con su centésima (1200.25, 1015.25, 1025.5)",
    _c2["b"] == 1200.25 and _c2["a"] == 1015.25 and _c2["filas"][0]["dtf"] == 1025.5
    and _c2["filas"][0]["dcs"] == 10.25 and _c2["buf"] == 300.25, _c2)
_P = PL.compute_plumb({"BKS": 1600, "RAIL": 62, "TKSW": 965, "LengthTemplate": 300, "SF1": 51, "SF2": 51,
                       "BSR": 1985.25, "BS": 1998, "SG": 300, "TG": 60, "OMEGA_SIDE": "R"})
_pt, _pc = PL.plumb_table(_P), PL.plumb_checks(_P)
_crudo = [(v["x0"], v["x"]) for v in _P["lines"].values()]
chk("(la sonda: con BSR 1985.25 las X llevan centésimas)", any(round(a, 1) != round(a, 2) for a, _ in _crudo)
    and any(round(b, 1) != round(b, 2) for _, b in _crudo), _crudo[:3])
chk("⚠️ `plumb_table`: el TEXTO de `cota(v, 1)` («69.25», no 69.2) y sus claves de siempre",
    all(isinstance(f[k], str) for f in _pt for k in ("X inicial (mm)", "X final (mm)"))
    and [f["X final (mm)"] for f in _pt] == [N.cota(b, 1) for _, b in _crudo]
    and set(_pt[0]) == {"Línea", "X inicial (mm)", "X final (mm)", "Desplazada"}, _pt[:2])
chk("⚠️ `plumb_checks`, igual («69.25»; y «82.0» con su decimal)",
    [f["Distancia (mm)"] for f in _pc] == [N.cota(_P["verif"]["plomo_izq_pared_izq"], 1),
                                           N.cota(_P["verif"]["plomo_der_pared_der"], 1)]
    and "69.25" in [f["Distancia (mm)"] for f in _pc], _pc)
_bs = BSL.find_bs_step(1985.25, 1998, 51 * 0.3, (300 - 30) * 0.3)
chk("⚠️ `bs_logic`: el rango «[0, 15.3]» (con el float en bruto, «[0, 15.299999999999999]»)",
    _bs.get("range") == "[0, 15.3]", _bs)

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n2. `tabla.mm1` y el PDF de las herramientas")
_m = tabla.mm1("HKPR (mm)", width=108, help="x")
chk("⚠️ `tabla.mm1`: una columna de TEXTO a la derecha, con su etiqueta, ancho y ayuda (ya no `%.1f`)",
    _m.get("label") == "HKPR (mm)" and _m.get("alignment") == "right" and _m.get("width") == 108
    and _m.get("help") == "x" and not (_m.get("type_config") or {}).get("format"), _m)
from core.tool_pdf import tool_pdf                                              # noqa: E402
from pypdf import PdfReader                                                     # noqa: E402
_pdf = tool_pdf("Prueba", meta={"Project": "x"},
                tablas=[("T", [{"A (mm)": 19.75, "B (mm)": 20.0, "N": 3, "C": "texto", "D": 1512.4999999}])])
_tx = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(_pdf)).pages)
chk("⚠️ `tool_pdf`: un float de una tabla sale como cota («19.75», «20.0», «1512.5»); un entero y un texto, tal cual",
    all(x in _tx for x in ("19.75", "20.0", "1512.5", "texto")) and "1512.4999999" not in _tx and "3.0" not in _tx,
    _tx[:300])

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n3. En pantalla: las tablas dicen lo mismo que el PDF")
CABEZA = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "nombre": "Bobo", "rol": "administrator", "grupo": "cliente1"})
from core import projects as P, plan_data, plan_ui, incrustar, toolruns, tool_save_ui, estado_vivo
PRJ = {"ID": "PRJ-1", "Name": "Obra uno", "Type": "Installation", "Status": "In progress", "Group": "cliente1", "NS": "10"}
P.is_configured = lambda: True
P.list_projects = lambda *a, **k: [PRJ]
P.list_projects_for_field = lambda *a, **k: [PRJ]
P.head_installers_label = lambda *a, **k: "Head"
plan_data.del_proyecto = lambda pid: st.session_state.get("_PLANO", {})
st.session_state.setdefault("_SVG", [])
incrustar.dibujo = lambda html, *a, **k: st.session_state["_SVG"].append(html)
incrustar.script = lambda html, *a, **k: None
toolruns.is_configured = lambda: False
tool_save_ui.render_guardar = lambda **kw: st.session_state.__setitem__("_GUARDA", kw)
estado_vivo.pasada()
'''
LABEL = "Obra uno (PRJ-1)"


def tool(modulo, func, clave_obra, plano):
    g = (CABEZA + f"from core import {modulo} as _M\n"
         + "_tp = _M.tool_pdf\n"
         + "def _cap(*a, **k):\n    st.session_state['_PDFKW'] = dict(k, titulo=a[0] if a else '')\n    return _tp(*a, **k)\n"
         + "_M.tool_pdf = _cap\n" + f"_M.{func}()\n")
    at = AppTest.from_string(g, default_timeout=180)
    at.session_state["_PLANO"] = plano
    at.session_state[clave_obra] = LABEL
    at.run()
    return at


def _btn(a, k):
    return next((b for b in a.button if b.key == k), None)


def _ss(a, k, defecto=None):
    return a.session_state[k] if k in a.session_state else defecto


def _tabla(at, columna):
    """(valores, config de esa columna) de la ÚLTIMA tabla pintada que la lleva."""
    import json
    for x in reversed(list(at.dataframe)):
        df = x.value
        df = df.data if hasattr(df, "data") and not isinstance(df, pd.DataFrame) else df
        if columna in getattr(df, "columns", []):
            cfg = json.loads(x.proto.columns or "{}").get(columna) or {}
            return list(df[columna]), cfg
    return None, None


def _tablas(at, columna):
    """[(valores, config)] de TODAS las tablas pintadas que llevan esa columna."""
    import json
    out = []
    for x in at.dataframe:
        df = x.value
        if columna in getattr(df, "columns", []):
            out.append((list(df[columna]), json.loads(x.proto.columns or "{}").get(columna) or {}))
    return out


def _es_texto(cfg):
    return cfg is not None and (cfg.get("type_config") or {}).get("type") != "number" and cfg.get("alignment") == "right"


# ── Buffers ──
at = tool("buffer_cut_ui", "render_buffer_cut_tab", "pl_prj_bc", {"hkp": 440.0})
at.number_input(key="bc_n").set_value(2).run()
at.session_state["bc_df"] = pd.DataFrame({"Buffer": ["Buffer 1", "Buffer 2"], "HKPR (mm)": [420.25, 420.0]})
at.run()
_btn(at, "bc_calc").click()
at.run()
chk("Buffers calcula sin errores", not at.exception and _ss(at, "bc_res") is not None,
    [e.value for e in at.exception][:1])
_v, _c = _tabla(at, "Cut (mm)")
_vh, _ch = _tabla(at, "HKPR (mm)")
chk("⚠️ la tabla: «19.75» y «20.0» en la misma columna, como TEXTO a la derecha (salía «19.8»)",
    _v == ["19.75", "20.0"] and _es_texto(_c), (_v, _c))
chk("…y el HKPR «420.25» / «420.0»", _vh == ["420.25", "420.0"] and _es_texto(_ch), (_vh, _ch))
_pk = _ss(at, "_PDFKW", {})
_fil = ((_pk.get("tablas") or [[None, []]])[0][1]) or []
chk("…el PDF con las mismas celdas", [f.get("Cut (mm)") for f in _fil] == ["19.75", "20.0"], _fil)
chk("…y lo guardado («19.75»)", "19.75" in str((_ss(at, "_GUARDA") or {}).get("resumen", "")),
    (_ss(at, "_GUARDA") or {}).get("resumen"))

# ── Rails caso 1 y 2: LFKK 1200.25 ──
at = tool("rail_cut_ui", "render_rail_cut_tab", "pl_prj_rc", {"lfkk": 1200.25, "lfgk": 1000.0})
at.number_input(key="rc_n2500").set_value(2).run()
at.number_input(key="rc_n5000").set_value(1).run()
at.session_state["rc_L_df"] = pd.DataFrame({"Elevador": ["Lift 1"], "L (mm)": [9300.0]})
at.run()
_btn(at, "rc_calc1").click()
at.run()
chk("Rails caso 1 calcula sin errores", not at.exception and _ss(at, "rc_res") is not None,
    [e.value for e in at.exception][:1])
_todas = _tablas(at, "Lift 1")
_vs = [x for v, _ in _todas for x in v]
chk("⚠️ caso 1: «500.25» (= 9300 + 1200.25 − 10000) y «10500.25» (RC) en las tablas, como texto (a 1 decimal, «500.2»)",
    len(_todas) >= 2 and "500.25" in _vs and "10500.25" in _vs and all(_es_texto(c) for _, c in _todas),
    _todas)
_fil = ((_ss(at, "_PDFKW", {}).get("tablas") or [[None, []]])[0][1]) or []
chk("…el PDF: «500.25» y «10500.25» (RC)", bool(_fil) and _fil[0].get("CutRC (mm)") == "500.25"
    and _fil[0].get("RC (mm)") == "10500.25", _fil)
at.radio(key="rc_caso").set_value("Case 2 — last installed (the top one)").run()
at.session_state["rc_in_df"] = pd.DataFrame({"Riel": ["RZ", "RO", "RF", "RB"], "Elevador 1": ["100", "200.5", "90", "80"]})
at.run()
_btn(at, "rc_calc2").click()
at.run()
_v, _c = _tabla(at, "Lift 1")
chk("⚠️ caso 2: «1100.25» (LFKK − 100… según el subcaso, con su centésima) en la tabla, como texto",
    _v is not None and any(x.endswith(".25") for x in _v) and _es_texto(_c), (_v, _c))
_fil = ((_ss(at, "_PDFKW", {}).get("tablas") or [[None, []]])[0][1]) or []
chk("…y en el PDF", bool(_fil) and any(str(x).endswith(".25") for x in _fil[0].values()), _fil)

# ── Belting I y II ──
at = tool("belting_ui", "render_belting_tab", "pl_prj_belt", {"hq": 14000.0, "hgp": 85.0})
at.number_input(key="belt_hgpr_0").set_value(120.25).run()
_btn(at, "belt_calc").click()
at.run()
chk("Belting I calcula sin errores", not at.exception and _ss(at, "belt_res") is not None,
    [e.value for e in at.exception][:1])
_v, _c = _tabla(at, "DSTS (mm)")
_vh, _ch = _tabla(at, "HGPR (mm)")
chk("⚠️ Belting I: DSTS «21.25» y HGPR «120.25», como texto (a 1 decimal, «21.2»)",
    _v == ["21.25"] and _vh == ["120.25"] and _es_texto(_c) and _es_texto(_ch), (_v, _vh, _c))
_P2 = {"hq": 101325, "hgp": 85, "hgp_tol": 20, "hsg": 1500.5, "hss2": 200.25, "hp": 100}
at = tool("belting_ui", "render_belting_tab", "pl_prj_belt", _P2)
at.button_group(key="belt_caso").set_value("Case II").run()
at.button_group(key="belt_pos_0").set_value("Level").run()
_btn(at, "belt_calc2").click()
at.run()
chk("Belting II calcula sin errores", not at.exception and _ss(at, "belt_res2") is not None,
    [e.value for e in at.exception][:1])
_v, _c = _tabla(at, "DTFFLCWS (mm)")
chk("⚠️ Belting II: DTFFLCWS con su centésima (B 1200.25 − (E + 85)), como texto",
    _v is not None and len(_v) == 1 and _v[0].endswith(".25") and _es_texto(_c), (_v, _c))
from core import belting_ui as BU                                               # noqa: E402
chk("`_posicion`: 0.03 es «0.03 mm below» (con 0.05 decía «at the top FFL» junto a «0.03»); 0.004, a nivel",
    BU._posicion(0.03).startswith("0.03 mm below") and BU._posicion(0.004) == "at the top FFL",
    (BU._posicion(0.03), BU._posicion(0.004)))
chk("el pie del dibujo del caso II: HQ «14.045 m» (decía «14.0 m»)",
    'h=f"{hq_mm/1000:.3f}"' in fuente("core/belting.py") and 'h=f"{hq_mm/1000:.1f}"' not in fuente("core/belting.py"))

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n4. El Survey: las matrices, las cifras y los textos del cliente")
from core import survey_ui as SU                                                # noqa: E402
chk("`_cota1`: un float con `cota(v, 1)`; un entero y un texto, tal cual",
    SU._cota1(31.25) == "31.25" and SU._cota1(76.0) == "76.0" and SU._cota1(3) == 3 and SU._cota1("OK") == "OK")
import pyarrow as pa                                                            # noqa: E402
G_S = r'''
import pandas as pd
import streamlit as st
from core import survey_ui as SU
df = pd.DataFrame({"WR": [31.25, 82.5], "n": [1, 2], "Status": ["a", "b"]})
f = lambda d: pd.DataFrame("", index=d.index, columns=d.columns)
st.dataframe(df.style.apply(f, axis=None).format(SU._cota1))
'''
at = AppTest.from_string(G_S, default_timeout=60)
at.run()
_dv = at.dataframe[0].proto.arrow_data.styler.display_values if len(at.dataframe) else b""
_pv = pa.ipc.open_stream(io.BytesIO(_dv)).read_all().to_pandas().to_dict("list") if _dv else {}
chk("⚠️ lo que viaja al navegador con `format(_cota1)`: «31.25» y «82.5» (con `precision=1`, «31.2»), «1», «a»",
    _pv.get("WR") == ["31.25", "82.5"] and _pv.get("n") == ["1", "2"] and _pv.get("Status") == ["a", "b"], _pv)
_sv = fuente("core/survey_ui.py")
_tsv = ast.parse(_sv)
_sty = [ast.unparse(n.args[0]) for n in ast.walk(_tsv) if isinstance(n, ast.Call)
        and ast.unparse(n.func) == "st.dataframe" and n.args and ".style." in ast.unparse(n.args[0])]
chk("las tres tablas coloreadas del Survey, con `format(_cota1)`", len(_sty) == 3 and all(s.endswith(".format(_cota1)")
                                                                                        for s in _sty), _sty)
# los textos que escribe la app para el cliente
chk("⚠️ `interpretation`: «3.25 mm to the RIGHT» (era «3.2»); 0.02 sí es un desplazamiento; 0.004, no",
    I._txt_lateral(-3.25) == "3.25 mm to the RIGHT" and I._txt_frontal(0.02) == "0.02 mm towards the REAR"
    and I._txt_lateral(0.004) == "no lateral shift", (I._txt_lateral(-3.25), I._txt_frontal(0.02)))
chk("…los cortes: «cut 17.25 mm on the left side»",
    "17.25 mm on the left side" in I.texto_cortes({"solution": {"x": 1},
                                                   "cuts": [{"floor": 2, "cut_left_side_of_opening_mm": 17.25}]}))
_lim = {"LIMIT_OR": 100.25, "LIMIT_OL": 100.0}
_cps = I.cortes_por_piso(_lim, {"matrix": [{"OR": 117.5, "OL": 90.0}]}, {})
chk("⚠️ `cortes_por_piso`: 117.5 − 100.25 = 17.25 (salía 17.2)", _cps == [{"cortar_OR_mm": 17.25, "piso": 1}], _cps)
_best = {"rl": -3.25, "fb": 1.5, "fb_applied": 1.75, "fb_extra_applied": True, "matrix": [], "total_off": 0,
         "off_by_col": {}}
_f = I.hechos({"limits": {"LIMIT_WR": 31.25}, "analysis": {}, "optimizer_result": {"best": _best}, "bs_result": {}},
              {"NS": 3, "WALL_LIMITING": True, "WALL_STOP": 2, "WALL_SIDE": "R", "BKS": 1600, "RAIL": 62.5})
_s = _f.get("solution") or {}
chk("⚠️ `hechos`: los mm a la centésima (3.25, 1.75, el límite 31.25, el empuje extra 0.25)",
    _s.get("lateral_shift_mm") == 3.25 and _s.get("front_back_shift_mm") == 1.75
    and _f["limits_mm"]["WR"]["limit"] == 31.25 and I.empuje_extra(_best) == 0.25
    and "1.75 mm shift towards the REAR" in (_s.get("limiting_wall") or {}).get("how_it_is_handled", ""), _s)
_rv = I.revisar({"a": "Shift the template 3.25 mm to the right.", "b": "Shift it 3.3 mm to the right.",
                 "c": "Shift it 3.4 mm to the right."}, _f)
chk("⚠️ `revisar`: «3.25» y «3.3» (redondeo del modelo) valen para 3.25; «3.4» no",
    "a" not in _rv and "b" not in _rv and "c" in _rv, _rv)
chk("`solucion_de` se queda a 1 decimal A PROPÓSITO (es la identidad guardada en `_sol`, no una cota)",
    I.solucion_de({"optimizer_result": {"best": _best}}) == [round(-3.25, 1), round(1.75, 1)]
    and "A PROPÓSITO" in (ast.get_docstring(funcion(fuente("core/interpretation.py"), "solucion_de")) or ""))
_um = I.texto_muro({"stop": 2, "side": "R"}, _best)
chk("…y la nota del muro bajo la matriz del cliente: «the 1.75 mm shift»", "the 1.75 mm shift" in _um, _um)

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n5. El informe de la oficina, el optimizador y la ficha de Plumb")
_rp = fuente("core/report.py")
chk("report.py: el título de cada solución con `cota` (en bruto, «RL = -0.020000000000000018 mm»)",
    "RL = {cota(sol['rl'], 1)} mm" in _rp and "RL = {sol['rl']} mm" not in _rp)
_rp_sin = "\n".join(ln for ln in _rp.split("\n") if not ln.lstrip().startswith("#"))
chk("…y el paso BSR vs BS en el idioma del documento («Range… Zone… Step»; decía «Rango… Zona… Paso»)",
    '_d("Range: {r}  |  Zone: {z}"' in _rp and '_d("Step = {s} mm"' in _rp
    and "Rango:" not in _rp_sin and "Paso =" not in _rp_sin)
_op = fuente("core/optimizer.py")
chk("las razones del optimizador con `cota` («|RL|=3.25 > LIMIT R=3.2»; con `.1f`, «3.2 > 3.2»)",
    "|RL|={cota(abs(rl), 1)} > LIMIT R={cota(limit_r, 1)}" in _op and "%.1f" not in _op and ":.1f}" not in _op)
_rn = PL.compute_plumb({"BKS": 1676, "RAIL": 62, "TKSW": 965, "LengthTemplate": 300, "SF1": 100, "SF2": 100,
                        "BS": 2000, "SG": 300, "TG": 100, "OMEGA_SIDE": "R", "BSR": 1700})
_card = PL.plumb_card_svg(_rn, proyecto="PRJ-1")
_tit = re.search(r'font-size="([\d.]+)"[^>]*>DOES NOT FIT — DO NOT SET OUT<', _card)
_exp = re.search(r'font-size="([\d.]+)"[^>]*>The shaft is', _card)
chk("⚠️ la ficha que no encaja: el título a 14 y MÁS GRANDE que su explicación (iba a 9.5 contra 10)",
    _tit is not None and _exp is not None and float(_tit.group(1)) == 14.0
    and float(_tit.group(1)) > float(_exp.group(1)), (_tit and _tit.group(1), _exp and _exp.group(1)))
_vw = float(re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', _card).group(1))
_vh = float(re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', _card).group(2))
_rc = [m for m in re.finditer(r'<rect x="0" y="([\d.]+)" width="[\d.]+" height="([\d.]+)" fill="#fcebeb"/>', _card)]
chk("…el bloque rojo dentro del dibujo, y el título cabe en el ancho",
    len(_rc) == 1 and float(_rc[0].group(1)) + float(_rc[0].group(2)) <= _vh
    and 20 + texto_svg.ancho("DOES NOT FIT — DO NOT SET OUT", 14.0, True) <= _vw - 20, (_rc and _rc[0].groups(), _vw, _vh))

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n6. La red por FORMA: ni `.0f`/`.1f` de texto ni `round(…, 0|1)` sobre una cota")
MODS = ["core/plumb_ui.py", "core/rail_cut_ui.py", "core/belting_ui.py", "core/buffer_cut_ui.py", "core/plumb.py",
        "core/belting.py", "core/buffer_cut.py", "core/rail_cut.py", "core/diagrams.py", "core/report.py",
        "core/survey_ui.py", "core/user_report.py", "core/interpretation.py", "core/optimizer.py", "core/bs_logic.py",
        "core/tool_pdf.py", "core/tool_save_ui.py", "core/survey_calc.py", "core/calculations.py"]
# EXENTOS, con su razón: no son cotas que se escriban
EXENTO_F = {("core/diagrams.py", "z"): "el factor de ampliación del dibujo («×5»), no una medida (v762)"}
EXENTO_FUNC_F = {("core/diagrams.py", "_poly"): "los `points` de un polígono (coordenadas del SVG)",
                 ("core/plumb.py", "_pol"): "los `points` de un polígono (coordenadas del SVG)"}
EXENTO_R = {("core/interpretation.py", "solucion_de"): "la identidad de la solución guardada en `_sol` (ver su docstring)"}


def _func_de(arbol):
    """nodo → nombre de la función que lo contiene."""
    out = {}
    for f in ast.walk(arbol):
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for n in ast.walk(f):
                out.setdefault(id(n), f.name)
    return out


def _red(rel, src=None):
    src = fuente(rel) if src is None else src
    arbol = ast.parse(src)
    fn = _func_de(arbol)
    malos = []
    for n in ast.walk(arbol):
        if isinstance(n, ast.JoinedStr):
            prev = ""
            for v in n.values:
                if isinstance(v, ast.Constant):
                    prev += str(v.value)
                    continue
                if isinstance(v, ast.FormattedValue) and v.format_spec is not None:
                    spec = "".join(str(c.value) for c in v.format_spec.values if isinstance(c, ast.Constant))
                    if re.fullmatch(r"[+]?,?\.[01]f", spec):
                        cola = prev[-40:]
                        attr = bool(re.search(r'[\w:-]+="[^"]*$', cola)) or bool(re.search(r"(translate|rotate)\([^)]*$", cola))
                        ex = (rel, ast.unparse(v.value)) in EXENTO_F or (rel, fn.get(id(n))) in EXENTO_FUNC_F
                        if not attr and not ex:
                            malos.append(f"{rel}:{v.lineno}: {{{ast.unparse(v.value)}:{spec}}}")
                prev += "{}"
        elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod) and isinstance(n.left, ast.Constant) \
                and isinstance(n.left.value, str) and re.search(r"%[+]?\.[01]f", n.left.value):
            malos.append(f"{rel}:{n.lineno}: «%.1f» {n.left.value[:50]!r}")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "round":
            nd = n.args[1].value if len(n.args) >= 2 and isinstance(n.args[1], ast.Constant) else (None if len(n.args) >= 2 else 0)
            if nd in (0, 1) and (rel, fn.get(id(n))) not in EXENTO_R:
                malos.append(f"{rel}:{n.lineno}: {ast.unparse(n)[:70]}")
        elif isinstance(n, ast.keyword) and n.arg == "precision":
            malos.append(f"{rel}:{getattr(n.value, 'lineno', 0)}: precision=")
    return malos


_quedan = [m for rel in MODS for m in _red(rel)]
chk("⚠️ red por forma: ninguna cota a 0 o 1 decimal en las cinco herramientas, el Survey y sus dos informes",
    not _quedan, _quedan[:10])
# la sonda, validada con casos conocidos-malos (trampa 12)
# (en memoria: un guardián no escribe en el árbol de la app, v573)
_SONDA = ('a = f"RL {rl:+.1f} mm"\nb = "%.1f mm" % x\nc = round(v, 1)\nd = df.style.format(precision=1)\n'
          'e = f\'<rect x="{x:.1f}"/>\'\nf = round(v, 2)\n')
_sonda = _red("sonda", _SONDA)
chk("…y la red ve lo que debe: «:+.1f» de texto, «%.1f», `round(v, 1)` y `precision=` sí; un atributo `x=` y "
    "`round(v, 2)`, no", sorted(int(x.split(":")[1]) for x in _sonda) == [1, 2, 3, 4], _sonda)
chk("…con sus exentos, y cada uno con su razón", len(EXENTO_F) + len(EXENTO_FUNC_F) + len(EXENTO_R) == 4
    and all(EXENTO_F.values()) and all(EXENTO_FUNC_F.values()) and all(EXENTO_R.values()))
# cada exento existe de verdad (un exento que ya no está es un hueco de la red)
_ex_ok = []
for (rel, fnom) in list(EXENTO_FUNC_F) + list(EXENTO_R):
    _ex_ok.append(funcion(fuente(rel), fnom) is not None)
chk("…y los exentos existen de verdad (`_poly`, `_pol`, `solucion_de`)", all(_ex_ok), _ex_ok)

# ── una cifra del cálculo que llega a un texto SIN formato (ni `.1f` ni `cota`): el float en bruto ──
# (la 1ª tanda: romper_v763 escapaba «el paso de BSR vs BS vuelve en bruto» — `t(…, s=bs_result['step'])` no es ni
# una f-string ni un `round`, y la red de arriba no lo ve: trampa 30)
NUMERICAS = {"step", "dif_original", "dif", "rl", "fb", "fb_applied", "dbp", "dbpw", "rw", "bs_plano", "bs_componentes",
             "desp_conjunto", "lateral_shift_mm", "front_back_shift_mm", "cut", "mm", "dsts", "dtf", "CutBuffer", "HKPR",
             "HKP", "x", "x0"}


def _clave_num(v):
    if isinstance(v, ast.Subscript) and isinstance(v.slice, ast.Constant):
        return v.slice.value
    if isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and v.func.attr == "get" and v.args \
            and isinstance(v.args[0], ast.Constant):
        return v.args[0].value
    return None


def _red_cruda(rel, src=None):
    arbol = ast.parse(fuente(rel) if src is None else src)
    malos = []
    for n in ast.walk(arbol):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("t", "_d", "d"):
            malos += [f"{rel}:{n.lineno}: {k.arg}={ast.unparse(k.value)[:50]}" for k in n.keywords
                      if _clave_num(k.value) in NUMERICAS]
        elif isinstance(n, ast.FormattedValue) and n.format_spec is None and _clave_num(n.value) in NUMERICAS:
            malos.append(f"{rel}:{n.lineno}: {{{ast.unparse(n.value)[:50]}}}")
    return malos


_crudas = [m for rel in MODS for m in _red_cruda(rel)]
chk("⚠️ ninguna cifra del cálculo llega a un texto en bruto (`t(…, s=bs_result['step'])`, `f\"{r['dsts']}\"`)",
    not _crudas, _crudas[:10])
_sonda_c = _red_cruda("sonda", 't("Step = {s}", s=bs["step"])\nt("Step = {s}", s=cota(bs["step"], 1))\n'
                               'f"DSTS {r[\'dsts\']} mm"\nf"DSTS {cota(r[\'dsts\'], 1)} mm"\n_d("x {n}", n=r.get("rl"))\n')
chk("…y la red ve lo que debe: el paso, el DSTS y el RL en bruto sí; con `cota`, no",
    sorted(int(x.split(":")[1]) for x in _sonda_c) == [1, 3, 5], _sonda_c)

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n7. Lo tocado, en LF")
_toc = MODS + ["core/tabla.py"]
chk("lo tocado en v763, en LF (sin «\\r\\n»)", not [r for r in _toc if "\r\n" in fuente(r)],
    [r for r in _toc if "\r\n" in fuente(r)])

_TS0.render_guardar, _TR0.is_configured = _RG_REAL, _TRC_REAL
print(f"\n=== {N_OK[0] + len(FALLOS)} comprobaciones · {len(FALLOS)} fallos ===")
sys.exit(1 if FALLOS else 0)
