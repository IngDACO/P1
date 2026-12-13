# -*- coding: utf-8 -*-
"""v741 · Day route: la barra del día se compacta y el bloque mapa | paradas se APILA por el ancho del PROPIO bloque.

Medido en producción con v740 (13/12, oficina, menú lateral ABIERTO): Streamlit apila columnas solo con la PANTALLA
≤640 px, y con el menú el contenido mide 650 px a 1024 y 394 a 768 → la caja de paradas a 244 y 141 px de ancho (752 y
2369 de alto: los nombres partidos letra a letra), «Today» partido en dos líneas a 768, y el día en letras 7 px bajo el
centro de la barra (el −16 px del markdown). Los umbrales se comprueban contra esos anchos MEDIDOS, no contra sí mismos.
"""
import ast
import io
import os
import sys

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FALLOS, N_OK = [], 0


def chk(q, cond, det=""):
    global N_OK
    if cond:
        N_OK += 1
        print("  ok   %s" % q)
    else:
        FALLOS.append(q)
        print("  FALLO %s%s" % (q, ("  -> " + str(det)[:400]) if det != "" else ""))


# anchos del bloque MEDIDOS en producción (v740) y en la mini app con el código de v741
APILA_SI = {"1024 con menú": 650, "768 con menú": 394, "375": 353, "620": 588}
APILA_NO = {"1280 con menú": 906, "1280 sin menú": 1205}
COMPACTA_SI = {"768 con menú": 394, "375": 353}          # «Today» se partía (a 394) o no cabe el día en letras
COMPACTA_NO = {"1024 con menú": 650, "1280 con menú": 906}  # ahí la barra normal cabe («Today» 97 px, una línea)

from core import route_ui as R                                         # noqa: E402

CSS = R._CSS.split("<style>", 1)[-1].split("</style>", 1)[0]
FUENTE = io.open(os.path.join(RAIZ, "core", "route_ui.py"), encoding="utf-8").read()
ARBOL = ast.parse(FUENTE)

print("1. El CSS que se pinta")
chk("se encontró el CSS (no es un paso en vacío)", len(CSS) > 500 and bool(R._BARRA_COMPACTA) and bool(R._APILA_RUTA),
    len(CSS))
chk("trampa 61 · sin comentarios dentro del CSS", "/*" not in CSS)
chk("la barra y el bloque son CONTENEDORES con nombre",
    ".st-key-rt_bar{container:rtbar/inline-size}" in CSS and ".st-key-rt_main{container:rtmain/inline-size}" in CSS)
chk("la barra compacta por el ancho del BLOQUE…",
    "@container rtbar (max-width:%dpx){%s}" % (R._BARRA_COMPACTA_PX, R._BARRA_COMPACTA) in CSS)
chk("…y TAMBIÉN por la pantalla ≤640 (de 583 a 640 el bloque mide más de %d y Streamlit ya apila sus columnas)"
    % R._BARRA_COMPACTA_PX, "@media (max-width:640px){%s}" % R._BARRA_COMPACTA in CSS)
chk("la barra compacta: en una fila, ◀ y ▶ de 44, «Today» de 72, sin el día en letras",
    "{flex-wrap:nowrap!important" in R._BARRA_COMPACTA and R._BARRA_COMPACTA.count("{flex:0 0 44px!important}") == 1
    and ":nth-child(4){flex:0 0 72px!important}" in R._BARRA_COMPACTA
    and ":nth-child(5){display:none!important}" in R._BARRA_COMPACTA)
chk("el bloque mapa | paradas se apila por el ancho del BLOQUE",
    "@container rtmain (max-width:%dpx){%s}" % (R._APILA_RUTA_PX, R._APILA_RUTA) in CSS)
_fila = R._FILA_RUTA
chk("la fila que se apila es la de su columna DIRECTA con la caja de paradas (no las filas de cada parada)",
    _fila.endswith(':has(> [data-testid="stColumn"] .st-key-rt_stops)') and _fila.startswith(".st-key-rt_main "))
chk("apilada: la fila salta, y SOLO sus columnas directas van al 100 % (el nombre y «Go» de cada parada, no)",
    _fila + "{flex-wrap:wrap!important" in R._APILA_RUTA
    and _fila + ' > [data-testid="stColumn"]{flex:1 1 100%!important;width:100%!important;min-width:100%!important}'
    in R._APILA_RUTA)
chk("apilada: las paradas ANTES que el mapa",
    _fila + ' > [data-testid="stColumn"]:has(.st-key-rt_stops){order:-1}' in R._APILA_RUTA)
chk("ya no hay un apilado por la PANTALLA aparte (una sola regla: el contenedor cubre el móvil)",
    CSS.count("{order:-1}") == 1, CSS.count("{order:-1}"))
chk("el día en letras CENTRADO con los botones (sin el −16 px del markdown), en todo ancho",
    '.st-key-rt_bar [data-testid="stColumn"]:nth-child(5) [data-testid="stMarkdownContainer"]{margin-bottom:0!important}'
    in CSS.split("@media")[0].split("@container")[0])

print("\n2. Los umbrales contra lo MEDIDO")
_c = R._APILA_RUTA_PX
chk("se apila donde la caja se estrechaba: %s" % APILA_SI, all(w <= _c for w in APILA_SI.values()), _c)
chk("NO se apila donde lado a lado cabe: %s" % APILA_NO, all(w > _c for w in APILA_NO.values()), _c)
_b = R._BARRA_COMPACTA_PX
chk("barra compacta donde «Today» se partía: %s" % COMPACTA_SI, all(w <= _b for w in COMPACTA_SI.values()), _b)
chk("barra normal donde cabe (con el día en letras): %s" % COMPACTA_NO, all(w > _b for w in COMPACTA_NO.values()), _b)

print("\n3. La forma de la pantalla que el CSS supone")
_rr = next(n for n in ast.walk(ARBOL) if isinstance(n, ast.FunctionDef) and n.name == "render_ruta_dia")


def _con_clave(w, clave):
    return any(isinstance(i.context_expr, ast.Call) and any(
        k.arg == "key" and isinstance(k.value, ast.Constant) and k.value.value == clave for k in i.context_expr.keywords)
        for i in w.items)


_withs = [w for w in ast.walk(_rr) if isinstance(w, ast.With)]
_bar = [w for w in _withs if _con_clave(w, "rt_bar")]
_main = [w for w in _withs if _con_clave(w, "rt_main")]
chk("hay UN `rt_bar` y UN `rt_main`", len(_bar) == 1 and len(_main) == 1, (len(_bar), len(_main)))
_cols_bar = [c for c in ast.walk(_bar[0]) if isinstance(c, ast.Call) and getattr(c.func, "attr", "") == "columns"] \
    if _bar else []
chk("la barra: CINCO columnas (◀ fecha ▶ Today · el día en letras), en el orden que numera el CSS",
    len(_cols_bar) == 1 and isinstance(_cols_bar[0].args[0], ast.List) and len(_cols_bar[0].args[0].elts) == 5)
_src_bar = ast.get_source_segment(FUENTE, _bar[0]) if _bar else ""
_pos = [_src_bar.find(k) for k in ('"rd_prev"', '"rutadia_fecha"', '"rd_next"', '"rd_today"', "_fecha_txt")]
chk("…◀, fecha, ▶, Today y el día en letras, en ese orden", -1 not in _pos and _pos == sorted(_pos), _pos)
_cols_main = [c for c in ast.walk(_main[0]) if isinstance(c, ast.Call) and getattr(c.func, "attr", "") == "columns"
              and isinstance(c.args[0] if c.args else None, ast.List)] if _main else []
_stops = [w for w in ast.walk(_main[0]) if isinstance(w, ast.With) and _con_clave(w, "rt_stops")] if _main else []
chk("dentro de `rt_main`: la fila de dos columnas y la caja `rt_stops` en una de ellas",
    any(len(c.args[0].elts) == 2 for c in _cols_main) and len(_stops) == 1)

print("\n" + "=" * 70)
print("%d comprobaciones — %s" % (N_OK + len(FALLOS), "TODO OK" if not FALLOS else "%d FALLOS" % len(FALLOS)))
for f in FALLOS:
    print("  FALLO:", f)
sys.exit(1 if FALLOS else 0)
