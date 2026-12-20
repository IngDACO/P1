# -*- coding: utf-8 -*-
"""v759 · lo visto al medir v758 en producción (Bobo, 20/12), sin dejar nada pendiente («Correcto / Ya puedes continuar
con todo y no dejes nada pendiente»).

(1) Las cuatro cifras de la barra de dinero, CORTADAS con el menú abierto: a 796 px la barra mide 422 px, cada botón 93
    y su texto 62, y «$3,660.80» pide 112: salían «NOT INV…» y «$3,660.8». Ahora sin céntimos (como las cifras de
    Invoices; la leyenda los lleva) y 2 por fila por el ancho del BLOQUE (`@container`) cuando las cifras de ESA obra
    no caben en cuatro (`projects_ui.umbral_cuatro_cifras`, nunca menos de 600 px: a 650, 1024 con el menú, caben).
(2) PRJ-0040, a costo: $250 facturados y $63.15 trabajados decía «Fully invoiced». A costo el «total» es lo trabajado,
    así que pasarse es ir POR DELANTE: «Invoiced ahead of the work · $186.85». Con precio cerrado, el contrato entero
    facturado sigue siendo «Fully invoiced» aunque la obra vaya por detrás.

Sin red ni escrituras: lo sustituido se guarda y se restaura (trampa 48).
"""
import ast
import io
import json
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
    return next((n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == nombre), None)


import streamlit as st                                                         # noqa: E402,F401
from streamlit.testing.v1 import AppTest                                       # noqa: E402
from core import invoices as INV, finance as F, projects as P                  # noqa: E402
from core import projects_ui as PU                                             # noqa: E402


def obra(**kw):
    """Una obra con las cabeceras REALES de la hoja (trampa 42)."""
    d = {h: "" for h in P.PROJECTS_HEADERS}
    d.update(ID="PRJ-0001", Group="cliente1")
    d.update(kw)
    return d


def factura(fid, num, lineas, estado="Pending"):
    d = {h: "" for h in INV.FACTURAS_HEADERS}
    d.update(ID=fid, Group="cliente1", Number=num, Status=estado, ClientName="Meridian",
             LinesJSON=json.dumps(lineas), Total=str(sum(x["importe"] for x in lineas)), Created="2026-12-01")
    return d


# ─────────────────────────────────────────────────────────────────────────────
print("1. (2) A costo, facturado por encima de lo trabajado = POR DELANTE (no «Fully invoiced»)")
_sav = (F.project_revenue, INV.facturado_por_proyecto)


def barra(rev, facturado, **kw):
    F.project_revenue = lambda pid, g, p=None: dict(rev)
    INV.facturado_por_proyecto = lambda g: {"PRJ-0001": facturado}
    return INV.barra_dinero("PRJ-0001", "cliente1", obra(**kw))


try:
    # PRJ-0040 tal cual se midió: 1 h de trabajo a su precio ($63.15) y dos facturas, una anulada ($250 vivas)
    _a = barra({"ingreso": 63.15, "modelo": "a_costo", "ganancia_fija": 0}, 250, Progress="0", Budget="9000")
    chk("⚠️ PRJ-0040 (a costo): $250 facturados y $63.15 trabajados → «adelantado» por $186.85, no «entera»",
        _a.get("caso") == "adelantado" and _a["adelantado"] == 186.85 and _a["pendiente"] == 0
        and not _a["cerrado"] and _a["total"] is None, _a)
    _b = barra({"ingreso": 5000, "modelo": "fija", "ganancia_fija": 1000}, 6000, Progress="50")
    chk("…con ganancia fija también (lo ganado va por avance: 4500 hechos, 6000 facturados → 1500 por delante)",
        _b["caso"] == "adelantado" and _b["adelantado"] == 1500, _b)
    _c = barra({"ingreso": 3661, "modelo": "a_costo", "ganancia_fija": 0}, 3661, Progress="20")
    chk("a costo, todo lo trabajado facturado y nada más: «entera»", _c["caso"] == "entera" and _c["adelantado"] == 0, _c)
    _d = barra({"ingreso": 100, "modelo": "a_costo", "ganancia_fija": 0}, 100.3, Progress="20")
    chk("…y unos céntimos de más (redondeos de línea) siguen siendo «entera» (el umbral de 0.5 de siempre)",
        _d["caso"] == "entera", _d)
    _e = barra({"ingreso": 10000, "modelo": "cotizado"}, 10000, Progress="40")
    chk("⚠️ precio cerrado: el contrato entero facturado con la obra al 40 % sigue siendo «entera» (la marca negra lo dice)",
        _e["cerrado"] and _e["caso"] == "entera" and _e["adelantado"] == 6000 and _e["pct_hecho"] == 40.0, _e)
    _f = barra({"ingreso": 73692, "modelo": "cotizado"}, 20812, Progress="10.6")
    chk("…y facturado por delante sin llegar al total, «adelantado» como en la maqueta (PRJ-0048)",
        _f["caso"] == "adelantado" and _f["adelantado"] == 13000.65, _f)
    _g = barra({"ingreso": 3661, "modelo": "a_costo", "ganancia_fija": 0}, 1000, Progress="20")
    chk("a costo con trabajo sin facturar sigue siendo «listo»", _g["caso"] == "listo" and _g["certificable"] == 2661, _g)
    _h = barra({"ingreso": 0, "modelo": "trabajo", "sin_precio": True}, 0)
    chk("un trabajo sin precio ni facturas: «nada»", _h["caso"] == "nada", _h)
    _i = barra({"ingreso": 0, "modelo": "trabajo", "sin_precio": True}, 300)
    chk("un trabajo SIN precio con una factura (hecha a mano): sin valor con que compararse, sigue como en v758",
        _i["caso"] == "entera" and _i["total"] is None, _i)
finally:
    F.project_revenue, INV.facturado_por_proyecto = _sav

# ─────────────────────────────────────────────────────────────────────────────
print("\n2. (1) Las cuatro cifras: sin céntimos, y 2 por fila cuando las de ESTA obra no caben en cuatro")
U = PU.umbral_cuatro_cifras
chk("la regla, sola y probable: `projects_ui.umbral_cuatro_cifras`", callable(U))
chk("cifras cortas → 600 px (por debajo ya no caben las etiquetas: «BUDGET (COST)», ~95 px)",
    U(["$3,661", "$0", "$3,661", "$95,000"]) == 600 and U(["—"]) == 600 and U([]) == 600)
# medido en producción (v758): «$3,660.80» pedía 112 px → la regla da 113; la columna pierde 31 de relleno
chk("la medida de producción: «$3,660.80» = 113 px de cifra → 4 × (113 + 34) + 52 = 640", U(["$3,660.80"]) == 640)
chk("⚠️ lo que NO se pinta no ocupa: la barra del «\\$» de markdown (`dinero()` la pone) no cuenta",
    U(["\\$3,660.80"]) == 640 and U(["\\$1,234,567"]) == 696, (U(["\\$3,660.80"]), U(["\\$1,234,567"])))
chk("una cifra grande sube el umbral (un contrato de $1,234,567 → 696) y manda la MAYOR de las cuatro",
    U(["$1,234,567"]) == 696 and U(["$0", "$1,234,567", "$5", "—"]) == 696 and U(["$228,854"]) == 612)
chk("⚠️ con el menú abierto a 796 px (bloque de 422) van 2 por fila; a 1024 (bloque de 650) con las de PRJ-0034, cuatro",
    U(["$0", "$6,323", "$6,323", "$95,000"]) > 422 and U(["$0", "$6,323", "$6,323", "$95,000"]) < 650)

G_BD = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import projects_ui as PU, invoices as INV
INV.barra_dinero = lambda pid, g, prj=None: st.session_state["_B"]
INV.facturas_de_proyecto = lambda g, pid: st.session_state.get("_FACS", [])
PU._ir_a_facturar = lambda pid, g: st.session_state.__setitem__("_IR", pid)
PU._barra_dinero("PRJ-0001", "cliente1", {}, st.session_state.get("_PEND", 0.0))
'''
_E = {"modelo": "a_costo", "cerrado": False, "total": None, "ingreso": 3660.8, "facturado": 0.0, "pendiente": 3660.8,
      "ganado": 3660.8, "certificable": 3660.8, "adelantado": 0.0, "avance": 20.0, "caso": "listo",
      "pct_facturado": 0.0, "pct_listo": 100.0, "pct_hecho": 100.0, "presupuesto": 95000.0}
_G = {"modelo": "cotizado", "cerrado": True, "total": 1234567.0, "ingreso": 1234567.0, "facturado": 234567.0,
      "pendiente": 1000000.0, "ganado": 123456.7, "certificable": 0.0, "adelantado": 111110.3, "avance": 10.0,
      "caso": "adelantado", "pct_facturado": 19.0, "pct_listo": 0.0, "pct_hecho": 10.0, "presupuesto": 0.0}
_X = {"modelo": "a_costo", "cerrado": False, "total": None, "ingreso": 63.15, "facturado": 250.0, "pendiente": 0.0,
      "ganado": 63.15, "certificable": 0.0, "adelantado": 186.85, "avance": 0.0, "caso": "adelantado",
      "pct_facturado": 100.0, "pct_listo": 0.0, "pct_hecho": 100.0, "presupuesto": 9000.0}
_savA = (INV.barra_dinero, INV.facturas_de_proyecto, PU._ir_a_facturar)


def corre(b, pend, facs=None):
    at = AppTest.from_string(G_BD, default_timeout=60)
    at.session_state["_B"] = b
    at.session_state["_PEND"] = pend
    at.session_state["_FACS"] = facs or []
    at.run()
    return at


def estilo(at):
    return " ".join(m.value for m in at.markdown if "<style>" in m.value)


try:
    at = corre(_E, 3660.8)
    _k = {b.key: b.label.replace("\\$", "$") for b in at.button}   # la etiqueta es markdown: «\$» se pinta «$»
    chk("sin errores", not at.exception, [e.value for e in at.exception][:1])
    chk("⚠️ las cifras SIN céntimos: «$3,661» (en producción salía «$3,660.8» cortado); la leyenda los conserva",
        _k["cpxkpi_money_pend_PRJ-0001"].split("\n\n")[1] == "$3,661"
        and _k["cpxkpi_money_done_PRJ-0001"].split("\n\n")[1] == "$3,661"
        and _k["cpxkpi_money_bud_PRJ-0001"].split("\n\n")[1] == "$95,000"
        and _k["cpxkpi_money_fac_PRJ-0001"].split("\n\n")[1] == "$0"
        and "Work done, not invoiced <b>$3,660.80</b>" in " ".join(m.value for m in at.markdown), _k)
    chk("…y cada una sigue en TRES líneas (la cifra en grande, trampa 49)",
        all(len(v.split("\n\n")) == 3 for k, v in _k.items() if k.startswith("cpxkpi_money_")), _k)
    _s = estilo(at)
    chk("⚠️ el bloque de las cuatro es un contenedor de CSS (`container-type:inline-size`, su clave en inglés)",
        ".st-key-cpx_money_kpis_PRJ-0001{container-type:inline-size}" in _s, _s[:700])
    chk("…y bajo su umbral (600 px con estas cifras) las columnas van 2 por fila",
        "@container (max-width:600px){.st-key-cpx_money_kpis_PRJ-0001 [data-testid='stHorizontalBlock']"
        "{flex-wrap:wrap!important}" in _s
        and ".st-key-cpx_money_kpis_PRJ-0001 [data-testid='stHorizontalBlock']>[data-testid='stColumn']"
        "{flex:0 1 calc(50% - 0.5rem)!important;min-width:calc(50% - 0.5rem)!important;"
        "width:calc(50% - 0.5rem)!important}" in _s, _s[:900])
    _llaves = re.findall(r"\{", _s)
    chk("…con las llaves del CSS cerradas (una f-string con «{{» de más rompe la regla entera, sin error)",
        len(_llaves) == len(re.findall(r"\}", _s)), _s)
    at = corre(_G, 1000000.0, [factura("F1", "0016", [{"proyecto_id": "PRJ-0001", "importe": 234567.0}])])
    _k = {b.key: b.label.replace("\\$", "$") for b in at.button}   # la etiqueta es markdown: «\$» se pinta «$»
    chk("un millón sin facturar («$1,000,000») sube el umbral a 696 px (2 por fila antes); el total del contrato no cuenta",
        "@container (max-width:696px)" in estilo(at) and _k["cpxkpi_money_pend_PRJ-0001"].split("\n\n")[1] == "$1,000,000"
        and _k["cpxkpi_money_fac_PRJ-0001"].split("\n\n")[1] == "$234,567", (_k, estilo(at)[:300]))
    chk("sin presupuesto la cifra es «—» (no «$0»)", _k["cpxkpi_money_bud_PRJ-0001"].split("\n\n")[1] == "—", _k)
    at = corre(_X, 0.0, [factura("F1", "0016", [{"proyecto_id": "PRJ-0001", "importe": 250}])])
    chk("⚠️ (2) en pantalla: PRJ-0040 dice «Invoiced ahead of the work · $186.85» y no «Fully invoiced»",
        "Invoiced ahead of the work · $186.85" in " ".join(m.value for m in at.markdown)
        and "Fully invoiced" not in " ".join(m.value for m in at.markdown))
finally:
    INV.barra_dinero, INV.facturas_de_proyecto, PU._ir_a_facturar = _savA

_bd = funcion(fuente("core/projects_ui.py"), "_barra_dinero")
_bds = ast.unparse(_bd) if _bd else ""
chk("las cuatro columnas salen DEL contenedor con clave (si no, la regla de CSS no las alcanza)",
    "st.container(key=f'cpx_money_kpis_{pid}').columns(4)" in _bds and "st.columns(4)" not in _bds)
chk("las cuatro etiquetas usan las MISMAS cifras con que se calcula el umbral (`_cifras`), no otra fórmula",
    all(f"_cifras[{i}]" in _bds for i in range(4)) and "_umbral = umbral_cuatro_cifras(_cifras)" in _bds
    and "@container (max-width:{_umbral}px)" in _bds)

# ─────────────────────────────────────────────────────────────────────────────
print("\n3. Lo de siempre")
_neg = io.open(r"C:\Users\diego\P1\NEGOCIO.md", encoding="utf-8").read()
_hasta = re.search(r"\(v532-v(\d+)\)", _neg.strip().splitlines()[-1])
chk("NEGOCIO.md al día: su última línea llega AL MENOS a v759 (sube con cada versión: no se ata al literal, trampa 16)",
    bool(_hasta) and int(_hasta.group(1)) >= 759 and "facturada por delante" in _neg, _neg.strip().splitlines()[-1])

print(f"\n=== {N_OK[0] + len(FALLOS)} comprobaciones · {len(FALLOS)} fallos ===")
sys.exit(1 if FALLOS else 0)
