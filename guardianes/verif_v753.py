# -*- coding: utf-8 -*-
"""v753 · el Pending Items Tracker del 07/12 validado el 14/12 (C:\\CopeX\\tracker\\validacion_2026-12-14.md), 3ª tanda:
lo visto al medir v752, los ascensores del plano, el glosario de las siglas y «dónde se mide». «Correcto / Ya puedes
continuar con todo y no dejes nada pendiente».

(v752) una celda VACÍA de las tablas de medidas llega como NaN y `float(x or 0)` la dejaba pasar → `num.medida`; en el
       hidráulico el título decía «Result — cuts» → «shims»; con UNA cota, «enter it by hand».
#36/#40  El plano nombra los ascensores («LIFT NUMBER (S)»: «Lift 2», o «Lift 1B.1» y «Lift 1B.2» en un DUPLEX) →
       `extract_lift_numbers`; Plumb, Rails y Belting ponen ese número de ascensores y los llaman así (pantalla,
       dibujos, PDF y resumen); sin nombres, como siempre («Lift N», y 1, 2… en la tabla).
#34/#37/#39/#44  Un glosario ÚNICO (`core/glosario.py`): el (?) de cada campo con una sigla en las cinco herramientas,
       la guía del asistente y la tabla «Abbreviations» de los PDF. Fuera `schindler.PARAM_DESCRIPTIONS` (en español,
       BT «ancho del contrapeso») y las descripciones de `USER_ONLY` que contradecían a la app (RAIL, FS).
#29    Survey → «Where is it measured?»: BSR, FS y LengthTemplate DIBUJADOS con los valores de la obra (maqueta M1).

Sin red ni escrituras: lo sustituido vive dentro de los guiones de AppTest (cada uno arranca con su `from_string`).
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


def llamadas(rel, nombre):
    """Las llamadas a `nombre` (función o método) en un módulo, con su fuente."""
    src = fuente(rel)
    out = []
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Call) and (getattr(n.func, "attr", None) == nombre or getattr(n.func, "id", None) == nombre):
            out.append((n, src))
    return out


def kw(n, src, arg):
    return next((ast.get_source_segment(src, k.value) for k in n.keywords if k.arg == arg), None)


import pandas as pd                                                           # noqa: E402
from streamlit.testing.v1 import AppTest                                      # noqa: E402
from core import glosario as GL, num, plan_ui, texto_svg, svg_geom             # noqa: E402
from core import donde_se_mide as DSM                                          # noqa: E402
from extractors import schindler as S                                         # noqa: E402

HERR = ("core/survey_ui.py", "core/plumb_ui.py", "core/rail_cut_ui.py", "core/buffer_cut_ui.py",
        "core/belting_ui.py")


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n1. Una celda vacía no pasa como medida (visto al medir v752)")
_casos = {"nan": float("nan"), "None": None, "vacío": "", "texto": "abc", "inf": float("inf"), "-inf": float("-inf")}
chk("NaN, None, «», un texto o un infinito → 0.0 (y la comprobación «Fill in…» lo para)",
    all(num.medida(v) == 0.0 for v in _casos.values()), {k: num.medida(v) for k, v in _casos.items()})
chk("un número se queda como está (también uno escrito, con coma o negativo)",
    num.medida(12.5) == 12.5 and num.medida("1840") == 1840.0 and num.medida(-3) == -3.0 and num.medida(0) == 0.0,
    [num.medida(12.5), num.medida("1840"), num.medida(-3)])
chk("...y la sonda vería el fallo de antes: `float(NaN or 0)` es NaN", float(float("nan") or 0) != float(float("nan") or 0))


def _float_or_0(rel=None, src=None):
    """`float(<x> or 0)` en el código (no en comentarios ni docstrings: AST)."""
    src = fuente(rel) if src is None else src
    out = []
    for n in ast.walk(ast.parse(src)):
        if not (isinstance(n, ast.Call) and getattr(n.func, "id", None) == "float"):
            continue
        a = n.args[0] if n.args else None
        # una CELDA de tabla: `float(x or 0) for x in edit[...].tolist()` (un nombre suelto); los `float(d.get(k) or 0)`
        # leen la hoja, un número tecleado o un resultado, que no llegan como NaN
        if isinstance(a, ast.BoolOp) and isinstance(a.op, ast.Or) and isinstance(a.values[0], ast.Name) \
                and isinstance(a.values[-1], ast.Constant) and a.values[-1].value in (0, 0.0):
            out.append((n.lineno, ast.get_source_segment(src, n)))
    return out


_quedan = {r: _float_or_0(r) for r in HERR[1:]}
chk("⚠️ las cuatro herramientas ya no leen una celda de sus tablas con `float(x or 0)`", not any(_quedan.values()),
    _quedan)
chk("...y la red AST la ve cuando está (y no en un comentario)",
    len(_float_or_0(src="y = float(x or 0)  # float(z or 0)")) == 1)
_med = {r: len(llamadas(r, "medida")) for r in HERR[1:]}
chk("las cuatro usan `medida`", all(v > 0 for v in _med.values()), _med)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n2. Los ascensores del plano: «LIFT NUMBER (S)»")


def lee(paginas):
    """`extract_lift_numbers` sobre páginas inventadas [(texto, plano)] (sustituye `page_texts` solo aquí)."""
    _orig = S.page_texts
    S.page_texts = lambda f: paginas
    try:
        return S.extract_lift_numbers(object())
    finally:
        S.page_texts = _orig


chk("el nombre justo detrás de la etiqueta", lee([("HQ=14045\nLIFT NUMBER (S) LIFT 2\nNS=8", "")]) == ["Lift 2"],
    lee([("LIFT NUMBER (S) LIFT 2", "")]))
chk("las formas que trae el corpus: «Lift 1A.1», «Lift E3», «L12», «Lift 2 (WEST)»",
    [lee([(f"LIFT NUMBER (S) {x}", "")]) for x in ("Lift 1A.1", "LIFT E3", "L12", "LIFT 2 (WEST)")]
    == [["Lift 1A.1"], ["Lift E3"], ["L12"], ["Lift 2 (WEST)"]],
    [lee([(f"LIFT NUMBER (S) {x}", "")]) for x in ("Lift 1A.1", "LIFT E3", "L12", "LIFT 2 (WEST)")])
chk("un DUPLEX en tabla: la etiqueta en las cabeceras y un nombre al final de cada fila",
    lee([("A B C LIFT NUMBER (S)\n2400 630 1060 Lift 1B.1\n2400 630 1060 Lift 1B.2\nOTHER", "")])
    == ["Lift 1B.1", "Lift 1B.2"])
chk("del texto posicional y del plano, sin repetir", lee([("LIFT NUMBER (S) LIFT 2", "LIFT NUMBER (S) LIFT 2")])
    == ["Lift 2"])
chk("⚠️ sin la etiqueta, nada (aunque diga «Lift 3» en otra parte)", lee([("SEE LIFT 3 DETAIL\nLIFT 4", "")]) == [])
chk("la etiqueta sin valor, nada", lee([("LIFT NUMBER (S)\nNS=8", "")]) == [])
chk("si leer falla, [] (no rompe la lectura del plano)", lee(None) == [])
_pd = fuente("core/plan_data.py")
chk("`extraer_todo` lo lee («lifts») y no cuenta como falta", '"lifts": []' in _pd and "extract_lift_numbers" in _pd
    and 'out["lifts"] = [str(x) for x in (r or [])]' in _pd)

# los ayudantes de la pantalla
chk("`nombre_ascensor`: el del plano, o «Lift N» para los que no nombra",
    [plan_ui.nombre_ascensor(["Lift 1B.1"], i, str.format) for i in (0, 1)] == ["Lift 1B.1", "Lift 2"],
    [plan_ui.nombre_ascensor(["Lift 1B.1"], i, str.format) for i in (0, 1)])
chk("`fila_ascensor`: sin nombres, el NÚMERO de siempre (1, 2…); con nombres, texto en todas (Arrow)",
    [plan_ui.fila_ascensor([], i, str.format) for i in (0, 1)] == [1, 2]
    and [plan_ui.fila_ascensor(["A1"], i, str.format) for i in (0, 1)] == ["A1", "Lift 2"])
chk("`texto_svg.ajustado`: baja la letra hasta caber, y si no cabe ni a la mínima, corta",
    texto_svg.ajustado("Lift 1B.12", 200, 9.5, True)[0] == 9.5
    and texto_svg.ajustado("Lift 1B.12 (WEST)", 60, 9.5, True)[0] < 9.5
    and texto_svg.ajustado("Lift 1B.12 (WEST) NORTH TOWER", 30, 9.5, True)[0] == 6.0,
    [texto_svg.ajustado(x, w, 9.5, True) for x, w in (("Lift 1B.12", 200), ("Lift 1B.12 (WEST) NORTH TOWER", 30))])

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
DUPLEX = {"params": {"BKS": 1600.0, "TKSW": 900.0, "SF1": 150.0, "SF2": 150.0, "BS": 1800.0, "SG": 300.0,
                     "TG": 100.0}, "rail": "T75-3/B", "rail_altura": 62.0, "lfkk": 1200.0, "lfgk": 1000.0,
          "hq": 14045.0, "hgp": 85.0, "hkp": 210.0, "lifts": ["Lift 1B.1", "Lift 1B.2"], "faltan": [],
          "n_params": 7, "n_total": 17}
LABEL = "Obra uno (PRJ-1)"


def caps(at):
    return " | ".join(str(x.value) for x in list(at.caption) + list(at.markdown))


def tool(modulo, funcion, clave_obra, plano):
    at = AppTest.from_string(CABEZA + f"from core.{modulo} import {funcion}\n{funcion}()\n", default_timeout=120)
    at.session_state["_PLANO"] = plano
    at.session_state[clave_obra] = LABEL
    at.run()
    return at


# ── Plumb ──
at = tool("plumb_ui", "render_plumb_tab", "pl_prj_plb", DUPLEX)
chk("Plumb pinta sin errores con un DUPLEX", not at.exception, [e.value for e in at.exception])
chk("⚠️ Plumb: «How many lifts» = 2, del plano", at.number_input(key="plb_n").value == 2,
    at.number_input(key="plb_n").value)
chk("...y bajo él, de dónde salen los nombres", "Lift 1B.1" in caps(at) and "Lift 1B.2" in caps(at), caps(at)[:400])
_df = at.session_state["plb_bsr_df"] if "plb_bsr_df" in at.session_state else None
chk("la tabla del BSR, una fila por ascensor con su nombre", _df is not None
    and list(_df["Elevador"]) == ["Lift 1B.1", "Lift 1B.2"], None if _df is None else _df.to_dict())
at.number_input(key="plb_n").set_value(3).run()
_df = at.session_state["plb_bsr_df"]
chk("un 3º tecleado a mano: «Lift 3» (y manda lo tecleado)", list(_df["Elevador"]) == ["Lift 1B.1", "Lift 1B.2",
                                                                                      "Lift 3"], list(_df["Elevador"]))
at.number_input(key="plb_n").set_value(2).run()
at.number_input(key="plb_lt").set_value(300.0).run()
at.session_state["plb_bsr_df"] = pd.DataFrame({"Elevador": ["Lift 1B.1", "Lift 1B.2"], "BSR (mm)": [1800.0, float("nan")]})
at.run()
at.button(key="plb_calc").click().run()
_w = " | ".join(w.value for w in list(at.warning) + list(at.error))
chk("⚠️ una celda del BSR VACÍA (NaN) no calcula, y nombra el ascensor", "plb_res_multi" not in at.session_state
    and "Lift 1B.2" in _w, (_w, "plb_res_multi" in at.session_state))
at.session_state["plb_bsr_df"] = pd.DataFrame({"Elevador": ["Lift 1B.1", "Lift 1B.2"], "BSR (mm)": [1800.0, 1810.0]})
at.run()
at.session_state["_SVG"] = []
at.button(key="plb_calc").click().run()
chk("con las dos, calcula y guarda los nombres", not at.exception and "plb_res_multi" in at.session_state
    and at.session_state["plb_res_multi"].get("nombres") == ["Lift 1B.1", "Lift 1B.2"],
    [e.value for e in at.exception])
_tab = next((d.value for d in at.dataframe if "Lift" in d.value.columns), None)
chk("la tabla del resultado dice «Lift 1B.1» / «Lift 1B.2»", _tab is not None
    and list(_tab["Lift"]) == ["Lift 1B.1", "Lift 1B.2"], None if _tab is None else _tab.to_dict())
_g = at.session_state["_GUARDA"] if "_GUARDA" in at.session_state else {}
from pypdf import PdfReader as _PR                                            # noqa: E402
_ptx = ("".join(p.extract_text() for p in _PR(io.BytesIO(_g.get("pdf_bytes") or b"")).pages)
        if _g.get("pdf_bytes") else "")
# (el resumen de Plumb dice la plantilla, la misma para todos: «Template DBP … · 2 lifts»)
chk("el PDF guardado nombra cada ascensor como el plano", "Lift 1B.1" in _ptx and "Lift 1B.2" in _ptx, _ptx[:300])

# ── Rails ──
at = tool("rail_cut_ui", "render_rail_cut_tab", "pl_prj_rc", DUPLEX)
chk("Rails pinta sin errores; «How many lifts» = 2, del plano", not at.exception
    and at.number_input(key="rc_n").value == 2, ([e.value for e in at.exception], at.number_input(key="rc_n").value))
_df = at.session_state["rc_L_df"] if "rc_L_df" in at.session_state else None
chk("la tabla de L, con los nombres", _df is not None and list(_df["Elevador"]) == ["Lift 1B.1", "Lift 1B.2"],
    None if _df is None else _df.to_dict())

# ── Belting ──
at = tool("belting_ui", "render_belting_tab", "pl_prj_belt", DUPLEX)
chk("Belting pinta sin errores; «Number of lifts» = 2, del plano", not at.exception
    and at.number_input(key="belt_ns").value == 2, ([e.value for e in at.exception],
                                                     at.number_input(key="belt_ns").value))
chk("cada HGPR lleva el nombre del ascensor", [n.label for n in at.number_input if n.label.startswith("HGPR")]
    == ["HGPR · Lift 1B.1", "HGPR · Lift 1B.2"], [n.label for n in at.number_input])

# ── sin nombres: lo de siempre ──
_SIN = dict(DUPLEX, lifts=[])
at = tool("plumb_ui", "render_plumb_tab", "pl_prj_plb", _SIN)
chk("un plano sin LIFT NUMBER (S): 1 ascensor y «Lift 1», como siempre", not at.exception
    and at.number_input(key="plb_n").value == 1 and list(at.session_state["plb_bsr_df"]["Elevador"]) == ["Lift 1"])
_ANTES = {k: v for k, v in DUPLEX.items() if k != "lifts"}
at = tool("rail_cut_ui", "render_rail_cut_tab", "pl_prj_rc", _ANTES)
chk("un plano leído antes de v753 (sin «lifts»): no rompe ni dice nada de los nombres", not at.exception
    and at.number_input(key="rc_n").value == 1 and "LIFT NUMBER" not in caps(at)
    and "The drawing names" not in caps(at), caps(at)[:300])

# los dibujos con nombres largos: sin choques (`svg_geom`)
from core import rail_cut as RC, belting as BL                               # noqa: E402
_n = ["Lift 1B.12 (WEST)", "Lift 9999999"]
_r1 = RC.compute_case1(1200.0, 1000.0, 2, 2, [19500.0, 18200.0])
_r2 = {"elevadores": RC.compute_case2(1200.0, 1000.0, [{"RZ": 100, "RO": 120, "RF": 90, "RB": 80}] * 2, "encima")}
_b1 = BL.compute_belting(85.0, 14045.0, [300.0, 310.0])
_svgs = {"Rails 1": RC.rail_cut_svg(_r1, caso=1, n2500=2, n5000=2, proyecto="PRJ-1", nombres=_n),
         "Rails 2": RC.rail_cut_svg(_r2, caso=2, proyecto="PRJ-1", nombres=_n),
         "Belting I": BL.belting_svg(_b1, proyecto="PRJ-1", nombres=_n)}
for k, s in _svgs.items():
    _ch = svg_geom.choques(s)
    chk(f"{k}: con los nombres del plano y 0 choques", ("Lift 1B.12" in s or "Lift 1B.1" in s) and not _ch, _ch[:3])
_esc = RC.rail_cut_svg(_r1, caso=1, n2500=2, n5000=2, nombres=["A<B", "C&D"])
chk("un nombre con «<» o «&» va escapado en el SVG (es un dato del plano)",
    "A&lt;B" in _esc and "C&amp;D" in _esc and "A<B" not in _esc, _esc[:200])


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n3. El glosario: un sitio, y lo usan las cinco herramientas, el asistente y los PDF")
chk("cada sigla: nombre, cómo se lee, de dónde sale (una de las conocidas) y la leyenda o «»",
    all(len(v) == 4 and all(isinstance(x, str) for x in v) and v[0] and v[1] and v[2] in GL._FUENTE
        for v in GL.SIGLAS.values()), [k for k, v in GL.SIGLAS.items() if len(v) != 4 or v[2] not in GL._FUENTE])
_pdf = set(S.PARAMS) | {"NS", "HQ", "HGP", "HKP", "LFKK", "LFGK", "HSG", "HSS2", "HP"}
chk("⚠️ cada sigla que se lee del plano está en el glosario", _pdf <= set(GL.SIGLAS), _pdf - set(GL.SIGLAS))
from core import survey_ui as SU                                              # noqa: E402
chk("...y cada una que se mide en obra en el Survey, y las columnas de su matriz",
    set(SU.USER_ONLY) <= set(GL.SIGLAS) and set(SU.SURVEY_COLS) <= set(GL.SIGLAS),
    (set(SU.USER_ONLY) - set(GL.SIGLAS), set(SU.SURVEY_COLS) - set(GL.SIGLAS)))
chk("#39: BT es la apertura de la puerta de rellano (no el ancho de la cabina ni del contrapeso)",
    GL.SIGLAS["BT"][0] == "Landing door opening" and "Not the car width" in GL.SIGLAS["BT"][1])
chk("#37: RAIL es la altura del diente, del catálogo (no «rail head width»)",
    GL.SIGLAS["RAIL"][0] == "Rail tooth height" and GL.SIGLAS["RAIL"][2] == "catalogue"
    and "Rail tooth height" in SU.USER_ONLY["RAIL"])
chk("M1: FS es el marco y el sill como UNA pieza, desde la línea de TSW; si es mayor que TSW, sobresale",
    "one unit" in GL.SIGLAS["FS"][1] and "same line as TSW" in GL.SIGLAS["FS"][1]
    and "sticks out" in GL.SIGLAS["FS"][1] and "Frame and sill" in SU.USER_ONLY["FS"])
_ay = GL.ayuda("TSW")
chk("el (?) dice qué es, cómo se lee, de dónde sale y lo que dice el plano",
    _ay.startswith("**Front wall to landing sill.**") and "From the drawing." in _ay
    and "«HOISTWAY FRONT WALL TO LANDING SILL»" in _ay, _ay)
chk("una sigla que no está → «» (nunca rompe)", GL.ayuda("ZZZ") == "" and GL.titulo("ZZZ") == ""
    and GL.para_el_pdf(["ZZZ", "HQ", "HQ"]) == [("HQ", "Travel height")])

# ⚠️ Ningún campo con una sigla sin su (?) del glosario. Red por POSICIÓN (trampa 28): cada number_input / columna
# cuya etiqueta nombra una sigla del glosario, o la lleva en una variable (el Survey: `p`, `c`, `_M`).
_rx = {s: re.compile(r"(?<![A-Za-z0-9_])" + re.escape(s) + r"(?![A-Za-z0-9_])") for s in GL.SIGLAS}
EXENTO = {("core/belting_ui.py", "HGP tolerance"): "la TOLERANCIA del HGP: su (?) explica la tolerancia, no el HGP",
          ("core/survey_ui.py", '"Limiting stop"'): "un número de parada, no una sigla"}
_sin_help, _vistos, _otra = [], 0, []
for rel in HERR:
    for nombre in ("number_input", "Column", "NumberColumn", "TextColumn"):
        for n, src in llamadas(rel, nombre):
            lab = ast.get_source_segment(src, n.args[0]) if n.args else (kw(n, src, "label") or "")
            sig = [s for s, r in _rx.items() if r.search(lab or "")]
            f_var = bool(n.args) and isinstance(n.args[0], ast.JoinedStr) and "(mm)" in (lab or "")
            col_var = nombre == "Column" and bool(n.args) and isinstance(n.args[0], ast.Name)
            if not (sig or f_var or col_var):
                continue
            if any(rel == r and x in (lab or "") for (r, x) in EXENTO):
                continue
            _vistos += 1
            if "glosario." not in (kw(n, src, "help") or ""):
                _sin_help.append((rel, n.lineno, lab))
            # el (?) de OTRA sigla: `glosario.ayuda("X")` con X literal tiene que ser una de las que nombra la etiqueta
            _hn = next((k.value for k in n.keywords if k.arg == "help"), None)
            if (sig and isinstance(_hn, ast.Call) and getattr(_hn.func, "attr", "") == "ayuda" and _hn.args
                    and isinstance(_hn.args[0], ast.Constant) and _hn.args[0].value not in sig):
                _otra.append((rel, n.lineno, lab, _hn.args[0].value))
chk("la red ve los campos con sigla de las cinco (≥ 25: 28 al escribirlo)", _vistos >= 25, _vistos)
chk("⚠️ cada campo con una sigla lleva su (?) del glosario", not _sin_help, _sin_help)
chk("⚠️ ...y el de SU sigla (no el de otra: TKSW con el de TSW)", not _otra, _otra)
_prueba = 'st.number_input("HQ (mm)", help="x")'
_nq = next(c for c in ast.walk(ast.parse(_prueba)) if isinstance(c, ast.Call))
chk("...y la red lo caza cuando falta (una etiqueta con HQ y un (?) a mano)",
    _rx["HQ"].search(ast.get_source_segment(_prueba, _nq.args[0])) is not None
    and "glosario." not in (kw(_nq, _prueba, "help") or ""))
_svs = fuente("core/survey_ui.py")
chk("las columnas de la matriz del Survey, con su (?)", "st.column_config.Column(c, help=glosario.ayuda(c))" in _svs
    and "for c in SURVEY_COLS}))" in _svs)
_todo = "".join(fuente(os.path.relpath(os.path.join(dp, f), RAIZ)) for dp, _, fs in os.walk(RAIZ)
                for f in fs if f.endswith(".py") and "__pycache__" not in dp)
chk("⚠️ `PARAM_DESCRIPTIONS` ya no existe (las ayudas en español de la pantalla inglesa)",
    not re.search(r"PARAM_DESCRIPTIONS\s*[=\[.]|import[^\n]*PARAM_DESCRIPTIONS", _todo)
    and not hasattr(S, "PARAM_DESCRIPTIONS"))

# el asistente
from core import chat_agent as CA                                             # noqa: E402
_P = CA.SYSTEM_PROMPT
chk("la guía del asistente lleva el glosario entero (sin el hueco sin rellenar)",
    GL.para_el_asistente() in _P and "{GLOSARIO_SIGLAS}" not in _P)
chk("...y la regla: esto es todo lo que sabe; lo que no esté, «no te consta»",
    "Esto es **todo** lo que sabes de estas siglas" in _P and "di que no te consta" in _P)
chk("...y cómo nombra el plano los ascensores", "LIFT NUMBER (S)" in _P and "Lift 1B.1" in _P)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n4. Los PDF de las herramientas: la tabla «Abbreviations»")
from core.tool_pdf import tool_pdf                                            # noqa: E402
from pypdf import PdfReader                                                   # noqa: E402
from core import plumb_ui as PU, rail_cut_ui as RCU                           # noqa: E402
_b = tool_pdf("Rail cutting — Case 2", meta={"Project": "PRJ-1"}, svgs=[_svgs["Rails 2"]],
              tablas=[("Cuts per lift", [{"Lift": "Lift 1B.1", "CutRZ (mm)": 1100.0}])], notas=["n"],
              siglas=RCU.SIGLAS_PDF_2)
_tx = "".join(p.extract_text() for p in PdfReader(io.BytesIO(_b)).pages)
chk("el PDF lleva «Abbreviations» con cada sigla y su nombre", "Abbreviations" in _tx
    and all(s in _tx and n in _tx for s, n in GL.para_el_pdf(RCU.SIGLAS_PDF_2)), _tx[-600:])
_b0 = tool_pdf("x", meta={"Project": "PRJ-1"}, svgs=[], tablas=[("t", [{"a": 1}])], notas=["n"])
chk("sin `siglas`, el PDF de siempre (sin la tabla)", bool(_b0) and "Abbreviations" not in
    "".join(p.extract_text() for p in PdfReader(io.BytesIO(_b0)).pages))
_falta = {}
for rel in HERR[1:]:
    for n, src in llamadas(rel, "tool_pdf"):
        if kw(n, src, "siglas") is None:
            _falta.setdefault(rel, []).append(n.lineno)
_n_pdf = sum(len(llamadas(r, "tool_pdf")) for r in HERR[1:])
chk("los 6 PDF de las herramientas pasan sus siglas", _n_pdf == 6 and not _falta, (_n_pdf, _falta))
for nombre, lista in (("Plumb", PU.SIGLAS_PDF), ("Rails 1", RCU.SIGLAS_PDF_1), ("Rails 2", RCU.SIGLAS_PDF_2)):
    chk(f"{nombre}: todas sus siglas están en el glosario", lista and all(s in GL.SIGLAS for s in lista),
        [s for s in lista if s not in GL.SIGLAS])
_lit = []
for rel in ("core/belting_ui.py", "core/buffer_cut_ui.py"):
    for n, src in llamadas(rel, "tool_pdf"):
        _lit += re.findall(r'"([A-Za-z0-9]+)"', kw(n, src, "siglas") or "")
chk("Belting y Buffers: sus siglas, en el glosario", _lit and all(s in GL.SIGLAS for s in _lit),
    [s for s in _lit if s not in GL.SIGLAS])
_tp = fuente("core/tool_pdf.py")
chk("⚠️ `tool_pdf` no pisa su variable `d` con el `d()` del idioma (trampa 29)",
    "from core.i18n import d as _doc" in _tp and "from core.i18n import d\n" not in _tp)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n5. #29 · Survey → «Where is it measured?» (maqueta M1)")
_V = dict(BSR=1840, BS=1854, FS=140, TSW=100, TKSW=1000, LengthTemplate=600)
_barrido = [_V, dict.fromkeys(_V, 0), dict(BSR=2400.5, BS=2380, FS=80, TSW=100, TKSW=965, LengthTemplate=300),
            dict(BSR=3000, BS=3100, FS=400, TSW=60, TKSW=1500, LengthTemplate=450),
            dict(BSR=1840, BS=1854, FS=20, TSW=180, TKSW=1000, LengthTemplate=6000)]
_mal = []
for v in _barrido:
    for f in DSM.MEDIDAS:
        s = DSM.svg_de(f, v, "PRJ-0045")
        if svg_geom.choques(s) or "<marker" in s or "<defs" in s or "<pattern" in s:
            _mal.append((f, v.get("FS"), svg_geom.choques(s)[:2]))
chk("los tres dibujos, con 5 juegos de valores: 0 choques y sin <marker>/<defs>/<pattern> (svglib)", not _mal, _mal)
_fs = DSM.svg_de("FS", _V, "PRJ-0045")
chk("FS: el marco y el sill como UNA pieza, TSW y FS con sus valores y lo que sobresale (FS − TSW)",
    "Frame + sill" in _fs and "one unit" in _fs and "TSW 100" in _fs and "FS 140" in _fs
    and "Sticks out 40 (FS − TSW)" in _fs and "PRJ-0045" in _fs)
chk("FS no mayor que TSW: no sobresale", "Does not stick out of the shaft" in DSM.svg_de("FS", dict(_V, FS=80)))
_bsr = DSM.svg_de("BSR", _V)
chk("BSR: de cara a cara de los muros, con su valor, y el eje de rieles del plano",
    "BSR 1840" in _bsr and "wall face to wall face" in _bsr and "TKSW 1000 (drawing)" in _bsr)
chk("LengthTemplate: de la línea de las plomadas a la punta", "LT 600" in DSM.svg_de("LengthTemplate", _V))
chk("la nota con los valores de la obra",
    DSM.nota("BSR", _V) == "Drawing BS 1854 → measured 1840 (−14 mm): narrower than designed."
    and DSM.nota("FS", _V) == "TSW 100 → FS 140: the frame sticks out of the shaft 40 mm, in the opening (FS − TSW)."
    and "Type BSR" in DSM.nota("BSR", {}), [DSM.nota(f, _V) for f in DSM.MEDIDAS])
chk("el texto, el del glosario (el mismo del (?))", "glosario.ayuda(foco)" in fuente("core/donde_se_mide_ui.py"))
chk("un nombre de obra con «<» o «&» va escapado", "&lt;" in DSM.svg_de("FS", _V, "A<B&C") and "A<B" not in
    DSM.svg_de("FS", _V, "A<B&C"))

GS = CABEZA + r'''
from core import survey_ui as SU
SU.init_state()
SU.render_survey_tab(st.session_state["auth"]["rol"], "cliente1")
'''
at = AppTest.from_string(GS, default_timeout=180)
at.run()
chk("el Survey pinta sin errores", not at.exception, [e.value for e in at.exception])
# (romper_v753: «los campos de obra del Survey vuelven a su descripción a mano» se escapaba: la red AST ve
# `glosario.` en el `help` aunque el texto de pantalla no lo use. Lo que se mira aquí es lo PINTADO.)
_hlp = {p: (at.number_input(key=f"inp_{p}").help if not at.exception else None) for p in SU.USER_ONLY}
chk("los campos de obra del Survey: su (?) es el del glosario, tal cual", all(_hlp[p] == GL.ayuda(p)
    for p in SU.USER_ONLY), {p: (_hlp[p] or "")[:60] for p in _hlp if _hlp[p] != GL.ayuda(p)})
_bg = [b for b in at.get("button_group") if b.key == "sv_where"] if not at.exception else []
chk("«Where is it measured?» con BSR, FS y LengthTemplate, sin elegir", len(_bg) == 1
    and list(_bg[0].options) == ["BSR", "FS", "LengthTemplate"] and _bg[0].value is None,
    [(b.key, b.options, b.value) for b in at.get("button_group")])
_med = next((e for e in at.expander if e.label == "Parameters measured on site"), None)
chk("...dentro de «Parameters measured on site», debajo de los campos", _med is not None
    and any(getattr(c, "key", None) == "sv_where" for c in _med.get("button_group")))
at.number_input(key="inp_FS").set_value(140.0)
at.number_input(key="inp_TSW").set_value(100.0)
at.button_group(key="sv_where").set_value("FS")
at.session_state["_SVG"] = []
at.run()
_caja = " | ".join(str(m.value) for m in list(at.markdown) + list(at.caption))
chk("FS elegido: su texto del glosario y la nota con los valores tecleados", not at.exception
    and GL.SIGLAS["FS"][1] in _caja and "TSW 100 → FS 140" in _caja, _caja[-500:])
_svg = [h for h in at.session_state["_SVG"] if "Frame + sill" in h]
chk("...y el dibujo de la puerta con 140 y 100", len(_svg) == 1 and "FS 140" in _svg[0] and "TSW 100" in _svg[0],
    len(_svg))


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n6. Los textos de v752 y el código en LF")
_bc = fuente("core/buffer_cut_ui.py")
chk("el hidráulico: «Result — shims (mm)»", 't("Result — shims (mm)") if _rhyd else t("Result — cuts (mm)")' in _bc)
_GB = CABEZA + "from core.buffer_cut_ui import render_buffer_cut_tab\nrender_buffer_cut_tab()\n"
at = AppTest.from_string(_GB, default_timeout=90)
at.session_state["_PLANO"] = {"params": {"BKS": 1600.0}, "faltan": ["HKP"], "n_params": 1, "n_total": 17}
at.session_state["pl_prj_bc"] = LABEL
at.run()
_c = [c.value for c in at.caption if "did not give" in c.value]
chk("con UNA cota que falta: «enter it by hand»", len(_c) == 1 and "enter it by hand" in _c[0], _c)
_GR = CABEZA + "from core.rail_cut_ui import render_rail_cut_tab\nrender_rail_cut_tab()\n"
at = AppTest.from_string(_GR, default_timeout=90)
at.session_state["_PLANO"] = {"params": {"BKS": 1600.0}, "faltan": ["LFKK", "LFGK"], "n_params": 1, "n_total": 17}
at.session_state["pl_prj_rc"] = LABEL
at.run()
_c = [c.value for c in at.caption if "did not give" in c.value]
chk("con dos: «enter them by hand»", len(_c) == 1 and "enter them by hand" in _c[0], _c)
_toc = ["core/glosario.py", "core/donde_se_mide.py", "core/donde_se_mide_ui.py", "core/tool_pdf.py", "core/num.py", "core/plan_ui.py",
        "core/plan_data.py", "core/texto_svg.py", "core/rail_cut.py", "core/belting.py", "core/chat_agent.py",
        "extractors/schindler.py"] + list(HERR)
chk("lo tocado en v753, en LF (sin «\\r\\n»)", not [r for r in _toc if "\r\n" in fuente(r)],
    [r for r in _toc if "\r\n" in fuente(r)])

print(f"\n=== {N_OK[0] + len(FALLOS)} comprobaciones · {len(FALLOS)} fallos ===")
for f in FALLOS:
    print("  FALLO:", f)
sys.exit(1 if FALLOS else 0)
