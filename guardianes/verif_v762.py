# -*- coding: utf-8 -*-
"""v762 · los informes de Codex del 21/12 (validacion_2026-12-21.md), segunda tanda: A4, A5 y A11.

A4 · Cotas redondeadas al milímetro mientras el cálculo usa el decimal (V, AE, AN, AQ, AR, AU, BD, BH): HKP 435,5 salía
     «436 (drawing)», LFKK 1200,5 «1200», la fórmula del Belting restaba 280,5 con sumandos que daban 280, «36,0 > 36,0»
     con 0,01 de exceso. UNA forma: `num.cota` (entero sin decimales, con decimal 1, y 2 si los tiene) en pantalla,
     avisos, fórmulas, dibujos y PDF de las cinco herramientas; red por forma: ningún `:.0f` de texto en ellas.
A5 · Números que no son finitos: `num()` devolvía NaN tal cual (los «$nan» de cotizaciones, facturas y reclamaciones);
     Rails tomaba «1e309»/«inf» como lectura (−inf en la tabla y el PDF). Ahora `num()` da el valor por defecto, Rails
     dice qué celda no es un número y `tool_save_ui.render_guardar` no ofrece PDF ni guardado con un no finito.
A11 · Herramientas: Plumb dice el sentido por el SIGNO del desplazamiento (iba al lado Z aunque fuera al Omega) y la
     ficha dice «DOES NOT FIT»; Buffers hidráulico con sus títulos y «(drawing)» solo si vino del plano; el lector de
     «435.5 −5/0»; Belting: unidades de HQ en el caso I, tolerancia ≥ HGP y el aviso por ascensor en el PDF del caso
     II; Rails caso 1: la composición en lo guardado, L en metros y un corte mayor que un riel.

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



import numpy as np                                                             # noqa: E402
import pandas as pd                                                            # noqa: E402
import streamlit as st                                                         # noqa: E402,F401
from streamlit.testing.v1 import AppTest                                       # noqa: E402
from core import num as N                                                      # noqa: E402
from core import tool_save_ui as _TS0, toolruns as _TR0                      # noqa: E402
_RG_REAL, _TRC_REAL = _TS0.render_guardar, _TR0.is_configured   # trampa 48: los guiones los sustituyen

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("1. A5 · `num`: NaN e ±inf no pasan; `finito`, `no_finitos`")
_NAN, _INF = float("nan"), float("inf")
chk("⚠️ num(NaN) = 0 (devolvía NaN: los «$nan» de las cotizaciones)", N.num(_NAN) == 0.0, N.num(_NAN))
chk("num(inf) y num(−inf) = 0; con default, el default", N.num(_INF) == 0.0 and N.num(-_INF) == 0.0
    and N.num(_NAN, default=7.0) == 7.0 and N.num(-_INF, default=5) == 5, (N.num(_INF), N.num(_NAN, default=7.0)))
chk("num de un NaN de numpy y de pandas, 0", N.num(np.float64("nan")) == 0.0 and N.num(np.nan) == 0.0
    and N.num(pd.Series([None], dtype=float)[0]) == 0.0)
chk("lo de siempre sigue: 12.5, «1,234.50», «12,5», enteros", N.num(12.5) == 12.5 and N.num("1,234.50") == 1234.5
    and N.num("12,5") == 12.5 and N.num(3) == 3.0 and N.num(np.int64(4)) == 4.0)
chk("finito: números sí; NaN, ±inf, «inf», «abc», None no", N.finito(3) and N.finito("2.5") and N.finito(np.float64(1))
    and not any(N.finito(x) for x in (_NAN, _INF, -_INF, "inf", "1e309", "abc", None, "")))
_nf = N.no_finitos({"a": [1.0, {"b": _NAN}], "c": "inf", "d": (2, -_INF), "e": True, "f": None})
chk("no_finitos: las rutas de los no finitos, anidadas (un texto «inf» no es un número)", _nf == ["a[1].b", "d[1]"], _nf)
chk("no_finitos de algo limpio, []", N.no_finitos({"A": 12500.0, "elevadores": [{"CutRC": -650.5}]}) == [])
_src_num = fuente("core/num.py")
chk("⚠️ `num` filtra en la rama de los números (int/float), donde pasaba el NaN",
    "f == f and f not in (float(\"inf\"), float(\"-inf\"))" in _src_num, _src_num[:200])

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n2. A4 · `num.cota`: los decimales que tiene la cota (hasta 2)")
CASOS = [((435,), "435"), ((435.5,), "435.5"), ((36.01,), "36.01"), ((1512.4999999,), "1512.5"), ((20, 1), "20.0"),
         ((36.01, 1), "36.01"), ((2000.5,), "2000.5"), ((-0.0001,), "0"), ((8, 0, True), "+8"), ((-0.5, 0, True), "-0.5"),
         ((14045, 0, False, True), "14,045"), ((np.float64(1200.5),), "1200.5"), ((np.int64(1200),), "1200"),
         ((_NAN,), "—"), ((None,), "—"), (("",), "—"), (("abc",), "abc"), ((0.01, 1, True), "+0.01")]
_mal = [(a, e, N.cota(*a)) for a, e in CASOS if N.cota(*a) != e]
chk("⚠️ cota: entero sin «.0», con decimal 1, con dos 2; signo y miles; NaN «—»", not _mal, _mal)

from core import buffer_cut as BC, rail_cut as RC, belting as BL, plumb as PL, diagrams as DG   # noqa: E402
_fm = {"buffer_cut._mm(435.5)": (BC._mm(435.5), "435.5"), "buffer_cut._m1(20)": (BC._m1(20), "20.0"),
       "rail_cut._mm(1200.5)": (RC._mm(1200.5), "1200.5"), "rail_cut._m1(1089.55)": (RC._m1(1089.55), "1089.55"),
       "belting.mm_txt(250.5)": (BL.mm_txt(250.5), "250.5"), "belting.mm_txt(None)": (BL.mm_txt(None), "0"),
       "plumb._n(36.01)": (PL._n(36.01), "36.01"), "plumb._n(36)": (PL._n(36), "36.0"),
       "plumb._n0(2000.5)": (PL._n0(2000.5), "2000.5"), "plumb._mas(0.01)": (PL._mas(0.01), "+0.01"),
       "diagrams._mm(71.5)": (DG._mm(71.5), "71.5"), "diagrams._mm(72)": (DG._mm(72), "72")}
_malf = {k: v for k, v in _fm.items() if v[0] != v[1]}
chk("⚠️ los formateadores de las cinco herramientas pasan por `cota`", not _malf, _malf)

# la red por FORMA: ningún «:.0f» de TEXTO en las herramientas (las coordenadas de un SVG sí: x="{..:.0f}")
HERR = ["core/plumb_ui.py", "core/rail_cut_ui.py", "core/belting_ui.py", "core/buffer_cut_ui.py", "core/plumb.py",
        "core/belting.py", "core/buffer_cut.py", "core/rail_cut.py", "core/diagrams.py", "core/report.py"]
_F0 = re.compile(r"\{[^{}]*:[+,]?\.0f\}")
_ATTR = re.compile(r"""[\w-]+=["']\{[^{}]*:[+,]?\.0f\}""")
# EXENTOS, con su razón: no son cotas en mm
_EXENTO = {"core/diagrams.py": ["×{z:.0f}"]}       # el factor de ampliación del dibujo («×5»), no una medida
_quedan = []
for rel in HERR:
    for i, ln in enumerate(fuente(rel).split("\n"), 1):
        if ln.lstrip().startswith("#"):
            continue
        for m in _F0.finditer(ln):
            antes = ln[max(0, m.start() - 40):m.start()]
            if _ATTR.search(ln[max(0, m.start() - 30):m.end()]) or re.search(r"""[\w-]+=["']$""", antes):
                continue
            if any(x in ln for x in _EXENTO.get(rel, [])):
                continue
            # una coordenada dentro de `points`/`d` («{a:.1f},{b:.1f}») o de un transform
            if re.search(r"(points|transform|translate|rotate)", ln):
                continue
            _quedan.append(f"{rel}:{i}: {ln.strip()[:110]}")
chk("⚠️ red por forma: ningún «:.0f» de texto en las cinco herramientas y el informe del Survey", not _quedan,
    _quedan[:8])
_pu = fuente("core/plumb_ui.py")
chk("Plumb, la tabla por ascensor: di, dd y di+DBP+dd con su centésima y escritos con `cota` (AU17/BH19)",
    '"di+DBP+dd": round(cierre, 2)' in _pu and "axis=1).format(lambda x: cota(x, 1), subset=_MM_PLB)" in _pu)
_sv = fuente("core/survey_ui.py")
chk("el Survey: el aviso «BS does not add up» con `cota` (AJ24: «2000 vs 2000, +0 mm» con BS 2000.5)",
    "a=cota(_bs['bs_plano']), b=cota(_bs['bs_componentes'])" in _sv and "c=cota(_bs['dif'], signo=True)" in _sv)
_e = sum(len(v) for v in _EXENTO.values())
chk("…y la red ve lo que debe: una línea con «:.0f» de texto se marcaría (sonda validada)",
    bool(_F0.search('st.caption(f"HKP {x:.0f} mm")')) and _ATTR.search('x="{a:.0f}"') is not None and _e == 1)

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n3. A4 en pantalla: las herramientas con cotas de medio milímetro")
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


def tool(modulo, func, clave_obra, plano, extra=""):
    g = (CABEZA + f"from core import {modulo} as _M\n"
         + "_tp = _M.tool_pdf\n"
         + "def _cap(*a, **k):\n    st.session_state['_PDFKW'] = dict(k, titulo=a[0] if a else '')\n    return _tp(*a, **k)\n"
         + "_M.tool_pdf = _cap\n" + extra + f"_M.{func}()\n")
    at = AppTest.from_string(g, default_timeout=180)
    at.session_state["_PLANO"] = plano
    at.session_state[clave_obra] = LABEL
    at.run()
    return at


def _btn(a, k):
    return next((b for b in a.button if b.key == k), None)


def _txt(lst):
    return " | ".join(str(x.value) for x in lst)


def _ss(a, k, defecto=None):
    return a.session_state[k] if k in a.session_state else defecto


# ── Buffers: HKP 435.5 ──
at = tool("buffer_cut_ui", "render_buffer_cut_tab", "pl_prj_bc", {"hkp": 435.5})
chk("Buffers pinta sin errores, HKP 435.5 del plano", not at.exception and at.number_input(key="bc_hkp").value == 435.5,
    ([e.value for e in at.exception][:1], at.number_input(key="bc_hkp").value))
at.session_state["bc_df"] = pd.DataFrame({"Buffer": ["Buffer 1"], "HKPR (mm)": [430.0]})
at.run()
_btn(at, "bc_calc").click()
at.run()
_k = _btn(at, "cpxkpi_bc_hkp")
chk("⚠️ la cifra: «HKP (drawing) · 435.5 mm» (decía «436 mm (drawing)», V03/AR08)",
    _k is not None and "435.5 mm" in _k.label and "(drawing)" in _k.label, None if _k is None else _k.label)
_svg = " ".join(_ss(at, "_SVG", []))
chk("…y el dibujo dice 435.5", "435.5" in _svg and "436" not in re.sub(r'="[^"]*"', "", _svg), _svg[:200])
_pk = _ss(at, "_PDFKW", {})
chk("…y el PDF («HKP from the drawing: 435.5 mm»)", (_pk.get("meta") or {}).get("HKP from the drawing") == "435.5 mm",
    _pk.get("meta"))
chk("…y lo guardado («HKP 435.5 · Buffer 1: …»)", str((_ss(at, "_GUARDA") or {}).get("resumen", "")).startswith("HKP 435.5"),
    (_ss(at, "_GUARDA") or {}).get("resumen"))
# tecleado: ya no es «(drawing)»
at.number_input(key="bc_hkp").set_value(440.0).run()
_btn(at, "bc_calc").click()
at.run()
_k = _btn(at, "cpxkpi_bc_hkp")
chk("⚠️ A11 · tecleado a mano (440): «HKP (by hand)», no «(drawing)» (V09)",
    _k is not None and "(by hand)" in _k.label and "(drawing)" not in _k.label, None if _k is None else _k.label)
chk("…y el PDF lo dice («HKP entered by hand»)", "HKP entered by hand" in (_ss(at, "_PDFKW", {}).get("meta") or {}),
    _ss(at, "_PDFKW", {}).get("meta"))
# hidráulico
at.button_group(key="bc_clase").set_value("hyd").run()
_btn(at, "bc_calc").click()
at.run()
_sub = _txt(at.subheader)
_g = _ss(at, "_GUARDA") or {}
chk("⚠️ A11 · hidráulico: «Shims diagram» (decía «Cutting diagram», V08)",
    "Shims diagram" in _sub and "Cutting diagram" not in _sub, _sub)
chk("…el PDF «Buffer shims» y el archivo «Buffer_shims_…»", _ss(at, "_PDFKW", {}).get("titulo") == "Buffer shims"
    and _g.get("titulo_pdf") == "buffer shims" and str(_g.get("nombre_archivo", "")).startswith("Buffer_shims_"),
    (_ss(at, "_PDFKW", {}).get("titulo"), _g.get("titulo_pdf"), _g.get("nombre_archivo")))
at.button_group(key="bc_clase").set_value("std").run()
_btn(at, "bc_calc").click()
at.run()
_g = _ss(at, "_GUARDA") or {}
chk("…y el estándar, como siempre («Cutting diagram», «Buffer_cutting_…»)", "Cutting diagram" in _txt(at.subheader)
    and str(_g.get("nombre_archivo", "")).startswith("Buffer_cutting_"), (_txt(at.subheader), _g.get("nombre_archivo")))
chk("`_es_del_plano`: el de la obra, el del PDF suelto; lo demás no",
    "bc_leido_" in fuente("core/buffer_cut_ui.py") and funcion(fuente("core/buffer_cut_ui.py"), "_es_del_plano") is not None)

# ── Rails caso 1: LFKK 1200.5, la composición, L en metros, un corte de más ──
at = tool("rail_cut_ui", "render_rail_cut_tab", "pl_prj_rc", {"lfkk": 1200.5, "lfgk": 1000.0})
chk("Rails pinta sin errores (caso 1)", not at.exception, [e.value for e in at.exception][:1])
at.number_input(key="rc_n2500").set_value(2).run()
at.number_input(key="rc_n5000").set_value(1).run()
at.session_state["rc_L_df"] = pd.DataFrame({"Elevador": ["Lift 1"], "L (mm)": [9.2]})
at.run()
_btn(at, "rc_calc1").click()
at.run()
chk("⚠️ A11 · L = 9.2 (metros): no calcula y dice «L in mm, not in metres» (AZ17)",
    "L in mm, not in metres" in _txt(at.warning) and "rc_res" not in at.session_state, _txt(at.warning))
at.session_state["rc_L_df"] = pd.DataFrame({"Elevador": ["Lift 1"], "L (mm)": [9300.0]})
at.run()
_btn(at, "rc_calc1").click()
at.run()
_ks = [b.label for b in at.button if str(b.key).startswith("cpxkpi_rc_")]
chk("⚠️ A4 · la cifra LFKK «1200.5» (decía «1200», AE14)", any("1200.5" in k for k in _ks), _ks)
_g = _ss(at, "_GUARDA") or {}
chk("⚠️ A11 · lo guardado lleva la composición: «A 10000 (2×2500 + 1×5000)» y n2500/n5000 en los datos (AZL05)",
    "A 10000 (2×2500 + 1×5000)" in str(_g.get("resumen")) and (_g.get("datos") or {}).get("n2500") == 2
    and (_g.get("datos") or {}).get("n5000") == 1, (_g.get("resumen"), _g.get("datos")))
chk("…y lo guardado con el decimal del corte (500.5 = 9300 + 1200.5 − 10000)", "500.5" in str(_g.get("resumen")),
    _g.get("resumen"))
_r1 = _g.get("resumen")
# la MISMA A con otra composición: otra firma (era «Saved» igual)
at.number_input(key="rc_n2500").set_value(0).run()
at.number_input(key="rc_n5000").set_value(2).run()
_btn(at, "rc_calc1").click()
at.run()
_g2 = _ss(at, "_GUARDA") or {}
chk("…0×2500 + 2×5000 (misma A) es OTRO resumen", _g2.get("resumen") != _r1 and "(0×2500 + 2×5000)" in str(_g2.get("resumen")),
    (_r1, _g2.get("resumen")))
chk("sin aviso de «longer than a whole rail» con un corte normal", "longer than a whole" not in _txt(at.warning))
at.session_state["rc_L_df"] = pd.DataFrame({"Elevador": ["Lift 1"], "L (mm)": [30000.0]})
at.number_input(key="rc_n5000").set_value(0).run()
at.number_input(key="rc_n2500").set_value(1).run()
_btn(at, "rc_calc1").click()
at.run()
chk("⚠️ A11 · un corte mayor que un riel entero: aviso en pantalla y en el PDF (AZ17)",
    "longer than a whole 2500 mm rail" in _txt(at.warning)
    and any("WARNING" in str(n) and "2500 mm rail" in str(n) for n in (_ss(at, "_PDFKW", {}).get("notas") or [])),
    (_txt(at.warning), (_ss(at, "_PDFKW", {}).get("notas") or [])[:1]))

# ── Rails caso 2: «inf», «1e309», «abc» ──
at = tool("rail_cut_ui", "render_rail_cut_tab", "pl_prj_rc", {"lfkk": 1200.0, "lfgk": 1000.0})
at.radio(key="rc_caso").set_value("Case 2 — last installed (the top one)").run()
at.session_state["rc_in_df"] = pd.DataFrame({"Riel": ["RZ", "RO", "RF", "RB"],
                                             "Elevador 1": ["1e309", "200", "inf", "abc"]})
at.run()
_btn(at, "rc_calc2").click()
at.run()
_er = _txt(at.error)
chk("⚠️ A5 · «1e309», «inf», «abc»: no calcula y dice cada celda («Not a number: RZ of lift 1; RF…; RB…»)",
    "Not a number" in _er and "RZ of lift 1" in _er and "RF of lift 1" in _er and "RB of lift 1" in _er
    and "rc_res" not in at.session_state, _er)
chk("…y no las cuenta como «Fill in» (están llenas)", "RZ" not in _txt(at.warning), _txt(at.warning))
at.session_state["rc_in_df"] = pd.DataFrame({"Riel": ["RZ", "RO", "RF", "RB"],
                                             "Elevador 1": ["100", "200", "90.5", "80"]})
at.run()
_btn(at, "rc_calc2").click()
at.run()
chk("con números, calcula como siempre", _ss(at, "rc_res") is not None and not at.error, _txt(at.error))
from core import rail_cut_ui as RU                                              # noqa: E402
chk("`_lect`: «inf», «1e309» → None (no es una lectura); «12.5» → 12.5; vacío → None",
    RU._lect("inf") is None and RU._lect("1e309") is None and RU._lect("12.5") == 12.5 and RU._lect("") is None)
# v776 · el texto lo para ya la forma del número (`_NUMERO`); un infinito que llega como NÚMERO (un cálculo guardado y reabierto), no
chk("⚠️ `_lect`: un infinito que ya es un número tampoco es una lectura", RU._lect(_INF) is None and RU._lect(-_INF) is None and RU._lect(12.5) == 12.5,
    (RU._lect(_INF), RU._lect(-_INF)))
chk("`_no_es_numero`: lo escrito que no es número sí; lo vacío no",
    RU._no_es_numero("inf") and RU._no_es_numero("abc") and not RU._no_es_numero("") and not RU._no_es_numero(None)
    and not RU._no_es_numero(_NAN) and not RU._no_es_numero("0"))

# ── Belting caso I: HGP 250.5, la fórmula; HQ en metros ──
at = tool("belting_ui", "render_belting_tab", "pl_prj_belt", {"hq": 30000.0, "hgp": 250.5})
chk("Belting pinta sin errores (caso I)", not at.exception, [e.value for e in at.exception][:1])
at.number_input(key="belt_hgpr_0").set_value(400.0).run()
_btn(at, "belt_calc").click()
at.run()
_cp = _txt(at.caption)
chk("⚠️ A4 · la fórmula con los sumandos que suma: «HGP(250.5) − HQ(30000)/1000 = HGPR − 280.5» (AN06/AN07)",
    "HGP(250.5)" in _cp and "HQ(30000)" in _cp and "HGPR − 280.5 mm" in _cp, _cp[:400])
_ks = [b.label for b in at.button if str(b.key).startswith("cpxkpi_belt_")]
chk("…y la cifra del HGP «250.5 mm»", any("250.5 mm" in k for k in _ks), _ks)
at.number_input(key="belt_hq").set_value(14.045).run()
_btn(at, "belt_calc").click()
at.run()
chk("⚠️ A11 · caso I con HQ 14.045 (metros): no calcula y lo dice, como el caso II (AN09)",
    "HQ in mm, not in metres" in _txt(at.warning) and "belt_res" not in at.session_state, _txt(at.warning))

# ── Belting caso II: tolerancia ≥ HGP; el aviso por ascensor en el PDF ──
_P2 = {"hq": 101325, "hgp": 250, "hgp_tol": 300, "hsg": 2300, "hss2": 400, "hp": 1125}
at = tool("belting_ui", "render_belting_tab", "pl_prj_belt", _P2)
at.button_group(key="belt_caso").set_value("Case II").run()
at.button_group(key="belt_pos_0").set_value("Level").run()
_btn(at, "belt_calc2").click()
at.run()
chk("⚠️ A11 · HGP 250 −300/0 (mínimo −50): no calcula y lo dice (BD14)",
    "an HGP tolerance smaller than the HGP" in _txt(at.warning) and "minimum HGP of -50" in _txt(at.warning)
    and "belt_res2" not in at.session_state, _txt(at.warning))
at.number_input(key="belt_hgptol").set_value(30.0).run()
at.number_input(key="belt_hsg").set_value(1600.0).run()
at.number_input(key="belt_ns").set_value(2).run()
at.button_group(key="belt_pos_1").set_value("Level").run()
_btn(at, "belt_calc2").click()
at.run()
_n2 = _ss(at, "_PDFKW", {}).get("notas") or []
chk("⚠️ A11 · DTFFLCWS ≤ 0 en los dos: el aviso en pantalla Y en el PDF (AN23)",
    "DTFFLCWS is 0 or less on lift 1, 2" in _txt(at.warning)
    and any(str(n).startswith("WARNING: DTFFLCWS is 0 or less on lift 1, 2") for n in _n2),
    (_txt(at.warning), _n2[:1]))
at.number_input(key="belt_hsg").set_value(2300.0).run()
_btn(at, "belt_calc2").click()
at.run()
chk("…y sin ascensores en negativo, el PDF sin «WARNING»",
    not any("WARNING" in str(n) for n in (_ss(at, "_PDFKW", {}).get("notas") or [])), _ss(at, "_PDFKW", {}).get("notas"))

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n4. A11 · Plumb: el sentido por el signo, y la ficha que no encaja")
from core import plumb_ui as PU                                                 # noqa: E402
_E = {"BKS": 1676, "RAIL": 62, "TKSW": 965, "LengthTemplate": 300, "SF1": 100, "SF2": 100, "BS": 2000, "SG": 300,
      "TG": 100, "OMEGA_SIDE": "R"}
_r = PL.compute_plumb(dict(_E, BSR=1930))
_dp = _r["displacement"]
chk("el caso de Codex (AJ31): BSR 1930, Omega derecha, el lado Z no da la mitad → desp +5 (hacia el Omega)",
    _dp.get("z_side") == "L" and abs(_dp.get("desp_conjunto", 0) - 5.0) < 1e-9, _dp)
chk("⚠️ el texto: «move 5.0 mm towards the right» (decía «left», el lado Z)",
    PU._encaje_txt(_dp) == "move 5.0 mm towards the right", PU._encaje_txt(_dp))
_rz = PL.compute_plumb(dict(_E, BSR=1990, SF1=200, SF2=200, BKS=1476))
chk("con el lado Z que basta, hacia el Z como siempre («left»)", PU._sentido(_rz["displacement"]) == "L"
    and "towards the left" in PU._encaje_txt(_rz["displacement"]), _rz["displacement"])
_cero = dict(_dp, desp_conjunto=0.004)
chk("⚠️ con 0 (a la centésima): «no shift», nunca «move 0.0 mm left» (AJ27)",
    PU._sentido(_cero) == "" and PU._encaje_txt(_cero).startswith("no shift"), PU._encaje_txt(_cero))
_ui = fuente("core/plumb_ui.py")
chk("el aviso de pantalla usa el mismo sentido (`_lado(_sentido(disp))`), no `z_side`",
    "s=_lado(_sentido(disp))" in _ui and "s=_lado(disp['z_side'])" not in _ui)
_rn = PL.compute_plumb(dict(_E, BSR=1700))
_card = PL.plumb_card_svg(_rn, proyecto="PRJ-1")
_tx = re.findall(r">([^<>]+)</text>", _card)
chk("⚠️ la ficha que NO encaja: «DOES NOT FIT — DO NOT SET OUT», sin «CHECK» (AJ18/AJ20)",
    "DOES NOT FIT — DO NOT SET OUT" in _tx and "CHECK" not in _tx, _tx[-5:])
chk("…con cuánto falta («300.0 mm narrower… 195.0 mm short on the Omega side»)",
    any("300.0 mm narrower" in x and "195.0 mm short" in x for x in _tx), _tx[-4:])
import xml.dom.minidom as _mx                                                   # noqa: E402
try:
    _mx.parseString(_card)
    _xml = True
except Exception as e:                                                          # noqa: BLE001
    _xml = repr(e)
chk("…y sigue siendo XML", _xml is True, _xml)
_ok = re.findall(r">([^<>]+)</text>", PL.plumb_card_svg(_r, proyecto="PRJ-1"))
chk("la que encaja, como siempre («CHECK»)", "CHECK" in _ok and not any("DOES NOT FIT" in x for x in _ok), _ok[-3:])
_cs = funcion(fuente("core/plumb.py"), "plumb_card_svg")
chk("la frase larga de la ficha, ajustada al ancho (`texto_svg.ajustado`)",
    _cs is not None and "texto_svg.ajustado" in ast.unparse(_cs))

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n5. A5 · `render_guardar`: con un no finito, ni PDF ni guardado")
_TS0.render_guardar, _TR0.is_configured = _RG_REAL, _TRC_REAL         # los de verdad (trampa 48)
G_RG = r'''
import streamlit as st
from core import tool_save_ui as TS, toolruns
toolruns.is_configured = lambda: False
TS.render_guardar(herramienta="rieles", titulo_pdf="rail cutting", pdf_bytes=b"%PDF-1.4", resumen="x",
                  datos=st.session_state.get("_DATOS", {}), nombre_archivo="a.pdf", key="t1", vigente=True)
'''
at = AppTest.from_string(G_RG, default_timeout=60)
at.session_state["_DATOS"] = {"A": 12500.0, "elevadores": [{"CutRC": float("-inf"), "CutRCW": float("nan")}]}
at.run()
_dl = [x for x in at.get("download_button")]
chk("⚠️ con −inf/NaN: «The result has a value that is not a number (elevadores[0].CutRC, …)» y SIN descarga",
    not at.exception and "not a number" in _txt(at.error) and "elevadores[0].CutRC" in _txt(at.error) and not _dl,
    ([e.value for e in at.exception][:1], _txt(at.error), len(_dl)))
at = AppTest.from_string(G_RG, default_timeout=60)
at.session_state["_DATOS"] = {"A": 12500.0, "elevadores": [{"CutRC": -650.5}]}
at.run()
chk("con todo finito, la descarga como siempre", not at.error and len(list(at.get("download_button"))) == 1,
    (_txt(at.error), len(list(at.get("download_button")))))
_rg = ast.unparse(funcion(fuente("core/tool_save_ui.py"), "render_guardar"))
chk("la red va DESPUÉS de «vigente» y ANTES del botón de descarga",
    _rg.index("if not vigente") < _rg.index("no_finitos(datos)") < _rg.index("download_button"))

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n6. A11 · el lector de «435.5 −5/0» (un PDF sintético)")
from extractors import schindler as XS                                          # noqa: E402
chk("la tolerancia: nominal con decimal y el menos tipográfico",
    XS._VAL_TOL.findall(" [MM] 435.5 -5/0 85 -20/0") == ["435.5", "85"]
    and XS._VAL_TOL.findall(" 70 \u22125/0 85 \u221220/0") == ["70", "85"]
    and XS._VAL_TOL.findall(" 70 -10/+10 85 -20/0") == ["70", "85"], XS._VAL_TOL.findall(" [MM] 435.5 -5/0 85 -20/0"))
chk("…y lo que no es valor con tolerancia sigue sin casar («72 / 72», «70 85»)",
    XS._VAL_TOL.findall(" 72 / 72") == [] and XS._VAL_TOL.findall(" 70 85") == [])
from reportlab.pdfgen import canvas as _cv                                       # noqa: E402
from reportlab.lib.pagesizes import A4 as _A4                                   # noqa: E402


def _pdf(lineas):
    b = io.BytesIO()
    c = _cv.Canvas(b, pagesize=_A4)
    for i, ln in enumerate(lineas):
        c.drawString(60, 760 - 30 * i, ln)
    c.save()
    b.seek(0)
    b.name = "sintetico_v762.pdf"
    return b


_h = XS.extract_hkp(_pdf(["LIFT DATA", "HKP/HGP [mm] 435.5 -5/0 85 -20/0"]))
chk("⚠️ extract_hkp de «HKP/HGP [mm] 435.5 -5/0 85 -20/0» → 435.5 (daba 5, AR02/AR06)", _h.get("HKP") == 435.5, _h)
_h2 = XS.extract_hkp(_pdf(["HKP/HGP [mm] 70 \u22125/0 85 \u221220/0"]))
chk("…con el menos tipográfico «70 −5/0» → 70 (daba 2)", _h2.get("HKP") == 70.0, _h2)
_h3 = XS.extract_hkp(_pdf(["HKP/HGP [mm] 70 -5/0 85 -20/0"]))
chk("…y el de siempre «70 -5/0» → 70", _h3.get("HKP") == 70.0, _h3)
chk("hgp_de_fila de la fila con decimales: (85.5, 20)", XS.hgp_de_fila("HKP/HGP [mm] 435.5 -5/0 85.5 -20/0") == (85.5, 20.0),
    XS.hgp_de_fila("HKP/HGP [mm] 435.5 -5/0 85.5 -20/0"))

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n7. Lo tocado, en LF")
_toc = ["core/num.py", "core/tool_save_ui.py", "extractors/schindler.py", "core/survey_ui.py"] + HERR
chk("lo tocado en v762, en LF (sin «\\r\\n»)", not [r for r in _toc if "\r\n" in fuente(r)],
    [r for r in _toc if "\r\n" in fuente(r)])

_TS0.render_guardar, _TR0.is_configured = _RG_REAL, _TRC_REAL
print(f"\n=== {N_OK[0] + len(FALLOS)} comprobaciones · {len(FALLOS)} fallos ===")
for f in FALLOS:
    print("  FALLO:", f)
sys.exit(1 if FALLOS else 0)
