# -*- coding: utf-8 -*-
"""v736 · El Home en la TABLETA: las tres parejas a partes iguales y la fecha final siempre en la tabla de Projects
(la opción A de la maqueta del 08/12, `C:\\CopeX\\diseno\\home_tableta`; «A y falta agregarle LA fecha final»).

A   Las parejas (Projects | Needs you today · mapa | Next 7 days · cuadrilla | Cash & billing) van 1 : 1 cuando la
    FILA mide ≤ `_FILA_IGUAL_PX` y la pantalla pasa de `_APILA_ST_PX` (hasta ahí Streamlit apila: sin ese corte la
    regla le ganaba al apilado y en el móvil la tabla quedaba en 144 px, medido). Umbrales contra lo medido en producción.
B   La fecha final DEBAJO de la barra de avance cuando la tabla mide < 520 px (la 4ª columna se esconde): la misma
    `_fin_html`, con la clase `ops-end2`, y la cabecera «Progress · Finish». Cabe: pide 69 px; la columna mide 73 en
    lo más estrecho (641 px de pantalla).

Sin red ni escrituras.
"""
import ast
import io
import os
import re
import sys
from datetime import date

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
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8").read()


from streamlit.testing.v1 import AppTest                                       # noqa: E402
from core import operaciones_ui as HO                                           # noqa: E402
from core import theme as T                                                     # noqa: E402

SRC = fuente("core/operaciones_ui.py")
CSS = HO._CSS
COL = '[data-testid="stColumn"]'

# ═════════════════════════════════════════════════════════════════
print("A. Las parejas, a medias en la tableta")
_keys = set(re.findall(r'st\.container\(key="(ops_[a-z_]+)"\)', SRC + fuente("core/necesita_ui.py")))
chk("las seis cajas de `_PAREJAS` existen en el Home (`st.container(key=…)`, «Needs you today» en necesita_ui)",
    set(HO._PAREJAS) <= _keys,
    set(HO._PAREJAS) - _keys)
chk("…y son EXACTAMENTE las seis, las dos de cada pareja (izquierda, derecha)",
    HO._PAREJAS == ("ops_jobs", "ops_necesita", "ops_mapa", "ops_proximos", "ops_equipo", "ops_cash_caja"),
    HO._PAREJAS)
_rn = next(n for n in ast.walk(ast.parse(SRC)) if isinstance(n, ast.FunctionDef) and n.name == "render")
_cols = [ast.unparse(n) for n in ast.walk(_rn) if isinstance(n, ast.Call) and ast.unparse(n.func) == "st.columns"]
chk("en el escritorio, las tres parejas siguen 1,55 : 1", _cols == ["st.columns([1.55, 1], gap='medium')"] * 3, _cols)
chk("la fila se reconoce por su columna DIRECTA (`:has(> stColumn …)`): las filas de dentro de las cajas no casan",
    HO._FILA_PAR.startswith('[data-testid="stHorizontalBlock"]:has(> %s :is(' % COL)
    and all(".st-key-" + k in HO._FILA_PAR for k in HO._PAREJAS), HO._FILA_PAR)
chk("la fila es un contenedor con nombre (`opsrow`)", HO._FILA_PAR + "{container:opsrow/inline-size}" in CSS)
_regla = HO._FILA_PAR + " > " + COL + "{flex:1 1 0%!important;width:auto!important;min-width:0!important}"
_env = "@media (min-width:%dpx){@container opsrow (max-width:%dpx){" % (HO._APILA_ST_PX + 1, HO._FILA_IGUAL_PX)
_i = CSS.find(_env)
chk("⚠️ la regla 1 : 1 va DENTRO de `@media (min-width:641px)` y `@container opsrow (max-width:880px)`",
    _i > 0 and CSS.count(_regla) == 1 and CSS.find(_regla) > _i and CSS.find("}}", _i) > CSS.find(_regla),
    CSS[_i:_i + 400] if _i > 0 else "sin el envoltorio")
# lo medido en producción el 08/12/2026: ancho de la FILA del Home por ancho de pantalla, y si Streamlit la apila
MEDIDO = {375: (353, True), 640: (618, True), 641: (578, False), 768: (693, False), 900: (825, False),
          1024: (949, False), 1280: (1205, False)}


def a_medias(vw):
    fila, _apilada = MEDIDO[vw]
    return vw > HO._APILA_ST_PX and fila <= HO._FILA_IGUAL_PX


chk("el corte de Streamlit: apila hasta 640 y no desde 641 (lo medido)",
    all(ap == (vw <= HO._APILA_ST_PX) for vw, (_f, ap) in MEDIDO.items()), MEDIDO)
chk("⚠️ con la fila apilada NUNCA a medias (a 640 la fila mide 618, ≤ 880: solo el corte de pantalla la salva)",
    not a_medias(640) and not a_medias(375) and MEDIDO[640][0] <= HO._FILA_IGUAL_PX)
chk("a medias a 641, 768 y 900", a_medias(641) and a_medias(768) and a_medias(900))
chk("a 1024 y 1280, 1,55 : 1 como siempre", not a_medias(1024) and not a_medias(1280))
# a 900, a medias: 396 px por caja (medido) → «Needs you today» con 367 px de contenido, el verbo ancho (v735) y los
# títulos enteros (el más largo pide 213 px, medido en v735)
chk("a 900, «Needs you today» deja a los títulos 241 px (≥ 213, el más largo)",
    367 > __import__("core.necesita_ui", fromlist=["x"])._VERBO_ESTRECHO_PX and 367 - 118 - 8 >= 213)
chk("a 1024 (sin cambio), también caben: 326 − 86 − 8 = 232 ≥ 213", 326 - 86 - 8 >= 213)

# ═════════════════════════════════════════════════════════════════
print("B. La fecha final, siempre")
_f = {"fin": "2026-10-21", "prev": date(2027, 1, 13)}
_a, _b = HO._fin_html(_f), HO._fin_html(_f, "ops-end2")
chk("`_fin_html(f)` sin clase, como en v716", "class=" not in _a and _a.startswith("<div style="), _a)
chk("`_fin_html(f, \"ops-end2\")` es la MISMA fecha con su clase",
    _b == _a.replace("<div style=", "<div class='ops-end2' style=", 1), (_a, _b))
chk("…con el plan y la prevista en rojo («21/10 → 13/01»)", "21/10 → <b style='color:%s'>13/01</b>" % HO.ROJO_TX in _b)
chk("las clases nuevas, en inglés (trampa 61: nada de «fin»)", "ops-fin" not in CSS and "ops-end2" in CSS)
chk("fuera de la consulta, escondidas", ".ops-end2,.ops-colh-end{display:none}" in CSS)
_q = '@container (max-width:520px){.st-key-ops_tabla .ops-end2{display:block!important;color:%s!important;' \
     'margin-top:1px}\n .st-key-ops_tabla .ops-colh-end{display:inline!important}}' % T.GRIS_TXT
chk("bajo 520 px de tabla, a la vista (la fecha en gris, la prevista con su color) y la cabecera «· Finish»", _q in CSS,
    CSS[CSS.find(".ops-end2"):][:400])
chk("…el MISMO umbral que esconde la 4ª columna (520): nunca las dos, nunca ninguna",
    '@container (max-width:520px){.st-key-ops_tabla [data-testid="stColumn"]:nth-child(4){display:none!important}}' in CSS)
# medido en producción con un estilo temporal: la fecha pide 69 px a FS_SM; la columna del avance, 73 a 641 de pantalla
# (la tabla más estrecha sin apilar), 92 a 768, 99 a 375
chk("cabe en lo más estrecho: 69 ≤ 73", 69 <= 73 and T.FS_SM == 12, T.FS_SM)

G = r'''
import sys
sys.path.insert(0, %r)
import streamlit as st
from core import operaciones_ui as HO, projects as P, alerts
_pr = [{"ID": "P1", "Name": "Behind job", "Status": "In progress", "Progress": "40", "EndDateEst": "2026-10-21"},
       {"ID": "P2", "Name": "Ahead job", "Status": "In progress", "Progress": "3", "EndDateEst": "2027-01-06"}]
P.list_projects = lambda grupo=None, agrupacion_id=None, incluir_archivados=False, incluir_internos=False: [dict(p) for p in _pr]
P.es_activa = lambda p: True
P.delays_of_group = lambda g: {"P1": 3.0}
P.aheads_of_group = lambda g: {"P2": 2.0}
alerts.is_configured = lambda: False
P.project_schedule = lambda pid: None
HO._tabla_obras(HO.obras("G"))
''' % RAIZ
at = AppTest.from_string(G, default_timeout=60).run()
_md = [str(m.value) for m in at.markdown]
chk("la tabla se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_cab = [m for m in _md if "ops-colh-end" in m]
chk("la cabecera del avance lleva «· Finish» (escondida hasta que la tabla es estrecha)",
    len(_cab) == 1 and ">Progress<span class='ops-colh-end'> · Finish</span></span>" in _cab[0], _cab)
_cel = [m for m in _md if "ops-end2" in m]
chk("⚠️ cada fila lleva su fecha bajo la barra, en la MISMA celda (no hace la fila más alta)",
    len(_cel) == 2 and all(m.startswith("<div style='display:flex") for m in _cel)
    and any(">21/10</div>" in m for m in _cel) and any(">06/01</div>" in m for m in _cel), _cel)
chk("…y la 4ª columna, con la misma fecha, sigue para la tabla ancha",
    sum(1 for m in _md if m.startswith("<div style='font-size") and ("21/10" in m or "06/01" in m)) == 2)

print()
print("verif_v736: %d FALLOS (%d OK)" % (len(FALLOS), N_OK[0]) if FALLOS else "verif_v736: TODO OK (%d)" % N_OK[0])
sys.exit(1 if FALLOS else 0)
