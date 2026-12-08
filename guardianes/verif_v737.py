# -*- coding: utf-8 -*-
"""v737 · Lo visto al medir v736 («Ok dale»):
A   el nombre de la obra, ENTERO en la tabla de Projects: parte línea (sin `wrap=False`), hasta `_NOMBRE_LINEAS` con
    interlineado `_NOMBRE_LH`; dos líneas caben en el alto del botón (la fila sigue de 39 px) y el botón va arriba
    (`vertical-align:top`: en la línea base la fila pasaba a 43, medido a 375). Medido con v736: cortados 6 de 8 a 1024
    y 7 de 8 a 768; con la regla, 0 de 8 a 1280, 1024, 900, 768, 700, 641 y 375.
B   la atribución del mapa del Home a `_ATRIB_PX` (salía a 16 px y en el mapa de 243 px ocupaba 2 líneas, 45 px).

Sin red ni escrituras.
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


from streamlit.testing.v1 import AppTest                                       # noqa: E402
from core import operaciones_ui as HO                                           # noqa: E402
from core import theme as T                                                     # noqa: E402

SRC = io.open(os.path.join(RAIZ, "core", "operaciones_ui.py"), encoding="utf-8").read()
ARBOL = ast.parse(SRC)
CSS = HO._CSS
SEL = '.st-key-ops_tabla [class*="st-key-opsp_"] button'

# ═════════════════════════════════════════════════════════════════
print("A. El nombre de la obra, entero")
_bt = [n for n in ast.walk(ARBOL) if isinstance(n, ast.Call) and ast.unparse(n.func).endswith(".button")
       and any(k.arg == "key" and "opsp_" in ast.unparse(k.value) for k in n.keywords)]
chk("el botón del nombre (clave `opsp_`) es uno solo", len(_bt) == 1, len(_bt))
chk("⚠️ …sin `wrap=False`: parte línea con el defecto de la app (v549)",
    _bt and not any(k.arg == "wrap" for k in _bt[0].keywords), _bt and ast.unparse(_bt[0]))
chk("el botón, arriba (`vertical-align:top`): en la línea base la fila ganaba el descendente (43 px a 375)",
    SEL + "{vertical-align:top!important}" in CSS)
_m = re.search(re.escape(SEL + " p{") + r"([^}]*)\}", CSS)
_r = _m.group(1).replace("\n", "") if _m else ""
for _p in ("white-space:normal!important", "display:-webkit-box!important", "-webkit-box-orient:vertical!important",
           "-webkit-line-clamp:%d!important" % HO._NOMBRE_LINEAS, "overflow:hidden!important",
           "line-height:%s!important" % HO._NOMBRE_LH, "overflow-wrap:anywhere!important", "text-align:left!important"):
    chk("…el texto: `%s`" % _p.replace("!important", ""), _p in _r, _r)
chk("la letra del nombre sigue en FS_MD (13 px; con ella se midió)",
    '[class*="st-key-opsp_"] button p{font-size:%dpx!important' % T.FS_MD in CSS and T.FS_MD == 13, T.FS_MD)
_dos = 2 * T.FS_MD * HO._NOMBRE_LH
chk("⚠️ DOS líneas caben en el alto del botón (2 × 13 × 1,25 = 32,5 ≤ 36): la fila sigue de 39 px",
    _dos <= HO.ALTO_TOQUE, (_dos, HO.ALTO_TOQUE))
chk("…y con el interlineado de siempre (1,6) no cabían: 41,6 > 36 (por eso se fija)", 2 * T.FS_MD * 1.6 > HO.ALTO_TOQUE)
# medido en producción: a 641 de pantalla la columna del nombre mide 97 px y los dos nombres de 35 caracteres piden
# TRES líneas; desde ~700 (110 px) caben en dos
chk("⚠️ hasta TRES líneas (a 641, los nombres de 35 caracteres en 97 px piden tres: con dos, «…»)",
    HO._NOMBRE_LINEAS >= 3, HO._NOMBRE_LINEAS)
chk("…y no más de tres (un nombre larguísimo no estira la fila sin fin)", HO._NOMBRE_LINEAS <= 3)
chk("las reglas nuevas no traen `min-height` (v715 mira las del botón)",
    "min-height" not in _r and "min-height" not in SEL + "{vertical-align:top!important}")

G = r'''
import sys
sys.path.insert(0, %r)
import streamlit as st
from core import operaciones_ui as HO, projects as P, alerts
_pr = [{"ID": "P1", "Name": "C1 — Harbour Lifts — Lift 2 (survey)", "Status": "In progress", "Progress": "40",
        "EndDateEst": "2026-10-21"},
       {"ID": "P2", "Name": "Short", "Status": "In progress", "Progress": "3", "EndDateEst": "2027-01-06"}]
P.list_projects = lambda grupo=None, agrupacion_id=None, incluir_archivados=False, incluir_internos=False: [dict(p) for p in _pr]
P.es_activa = lambda p: True
P.delays_of_group = lambda g: {"P1": 3.0}
P.aheads_of_group = lambda g: {}
alerts.is_configured = lambda: False
P.project_schedule = lambda pid: None
HO._tabla_obras(HO.obras("G"))
''' % RAIZ
at = AppTest.from_string(G, default_timeout=60).run()
chk("la tabla se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_lb = {str(b.key): str(b.label) for b in at.button if str(b.key or "").startswith("opsp_")}
chk("el nombre va ENTERO en el botón (nada se recorta en el servidor: lo corta, si acaso, el CSS)",
    "C1 — Harbour Lifts — Lift 2 (survey)" in _lb.values() and "Short" in _lb.values(), _lb)

# ═════════════════════════════════════════════════════════════════
print("B. La atribución del mapa")
_el = [n for n in ast.walk(ARBOL) if isinstance(n, ast.Call) and ast.unparse(n.func) == "folium.Element"]
chk("el estilo del mapa del Home es uno solo (`folium.Element`)", len(_el) == 1, len(_el))
_html = eval(compile(ast.Expression(_el[0].args[0]), "<estilo>", "eval"), {"_ATRIB_PX": HO._ATRIB_PX}) if _el else ""
chk("⚠️ la atribución a 11 px, FUERA de la consulta del móvil (en todo ancho)",
    _html == "<style>@media (max-width:480px){.ops-lbl{display:none!important}}"
             ".leaflet-control-attribution{font-size:11px!important}</style>", _html)
chk("…y los nombres de los pines siguen escondidos en un mapa estrecho (lo de antes, intacto)",
    "@media (max-width:480px){.ops-lbl{display:none!important}}" in _html)
# medido en producción, mapa de 243 px (641 de pantalla): a 16 px, «Leaflet | © OpenStreetMap contributors» en 2 líneas
# (45 px); a 11, una línea de 15 px y 215 de ancho
chk("cabe en una línea en el mapa más estrecho: 215 ≤ 243 (a 16 px no: 309 > 243)",
    HO._ATRIB_PX == 11 and 215 <= 243 < 309, HO._ATRIB_PX)
chk("no se quita (la pide la licencia de OpenStreetMap)", "leaflet-control-attribution{display:none" not in _html
    and "attr=" not in ast.unparse(next(n for n in ast.walk(ARBOL) if isinstance(n, ast.Call)
                                        and ast.unparse(n.func) == "folium.Map")))

print()
print("verif_v737: %d FALLOS (%d OK)" % (len(FALLOS), N_OK[0]) if FALLOS else "verif_v737: TODO OK (%d)" % N_OK[0])
sys.exit(1 if FALLOS else 0)
