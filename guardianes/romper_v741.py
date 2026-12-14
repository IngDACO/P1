# -*- coding: utf-8 -*-
"""Bateria de roturas de v741 (Day route: apilar por el ancho del bloque). ⚠️ Verde de BASE primero (v459) y NO en
paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas devuelven lo medido en producción con v740 (con el menú lateral abierto, la caja de paradas a 244 y
141 px de ancho; «Today» partido en dos líneas a 768; el día en letras 7 px bajo el centro de la barra).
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
G = "verif_v741"
RT = "core/route_ui.py"
TOPE_S = 420


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


_KPI2 = (' .st-key-rt_kpis [data-testid="stColumn"]{{min-width:calc(50% - 4px)!important;'
         'flex:1 1 calc(50% - 4px)!important}}\n')

ROTURAS = [
    ("⚠️ el bloque mapa | paradas deja de ser contenedor (vuelve a apilar solo por la pantalla)",
     RT, [(".st-key-rt_main{{container:rtmain/inline-size}}\n", "")]),
    ("⚠️ el apilado vuelve al umbral de la pantalla (640: a 1024 con menú, 650 px, lado a lado)",
     RT, [("_APILA_RUTA_PX = 820\n", "_APILA_RUTA_PX = 640\n")]),
    ("se apila también donde lado a lado cabe (1280 con menú, 906 px)",
     RT, [("_APILA_RUTA_PX = 820\n", "_APILA_RUTA_PX = 1000\n")]),
    ("⚠️ la barra deja de compactarse por el ancho del bloque («Today» en dos líneas a 768 con menú)",
     RT, [("@container rtbar (max-width:{_BARRA_COMPACTA_PX}px){{{_BARRA_COMPACTA}}}\n", "")]),
    ("la barra deja de compactarse por la pantalla (de 583 a 640 Streamlit la apila en 5 filas)",
     RT, [("@media (max-width:640px){{{_BARRA_COMPACTA}}}\n", "")]),
    ("⚠️ la barra compacta por debajo de lo medido (380: a 768 con menú, 394 px, «Today» partido)",
     RT, [("_BARRA_COMPACTA_PX = 560\n", "_BARRA_COMPACTA_PX = 380\n")]),
    ("la barra compacta también a 1024 con menú (650 px: el día en letras se va sin falta)",
     RT, [("_BARRA_COMPACTA_PX = 560\n", "_BARRA_COMPACTA_PX = 700\n")]),
    ("apilada, el mapa vuelve antes que las paradas",
     RT, [("    f'{_FILA_RUTA} > [data-testid=\"stColumn\"]:has(.st-key-rt_stops){{order:-1}}')", "    '')")]),
    ("⚠️ apilada, TODAS las columnas al 100 % (el nombre y «Go» de cada parada, cada uno en su fila)",
     RT, [("    f'{_FILA_RUTA} > [data-testid=\"stColumn\"]{{flex:1 1 100%",
           "    f'{_FILA_RUTA} [data-testid=\"stColumn\"]{{flex:1 1 100%")]),
    ("apilada, la fila no salta (las columnas al 100 % se aplastan en una)",
     RT, [("    f'{_FILA_RUTA}{{flex-wrap:wrap!important;row-gap:1rem!important}}'\n", "")]),
    ("la fila que se apila deja de ser la de la columna DIRECTA",
     RT, [(":has(> [data-testid=\"stColumn\"] .st-key-rt_stops)'", ":has(.st-key-rt_stops)'")]),
    ("⚠️ el día en letras vuelve a quedar 7 px bajo los botones",
     RT, [('.st-key-rt_bar [data-testid="stColumn"]:nth-child(5) [data-testid="stMarkdownContainer"]'
           '{{margin-bottom:0!important}}\n', "")]),
    ("la barra compacta sin «Today» a 72 px",
     RT, [("    '.st-key-rt_bar [data-testid=\"stColumn\"]:nth-child(4){flex:0 0 72px!important}'\n", "")]),
    ("vuelve un apilado aparte por la pantalla (dos reglas para lo mismo)",
     RT, [(_KPI2, _KPI2 + ' .st-key-rt_main [data-testid="stColumn"]:has(.st-key-rt_stops){{order:-1}}\n')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           RT, [("# la fila mapa | paradas, por su columna DIRECTA", "# la fila mapa | paradas, por su columna DIRECTA (c)")])


def aplica(rel, cambios):
    """Aplica TODOS los cambios o ninguno. Devuelve (ok, bak, p, detalle)."""
    p = os.path.join(RAIZ, rel.replace("/", os.sep))
    bak = io.open(p, encoding="utf-8").read()
    txt = bak
    for viejo, nuevo in cambios:
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


print("0. Verde de base")
_base = corre()
if not _base:
    print("   ⚠️ el guardian YA esta %s: la tanda saldria «cazada» sin probar nada"
          % ("COLGADO" if _base is None else "rojo"))
    sys.exit(1)
print("   verde")

print("")
print("1. Roturas (cada una debe ponerse ROJA)")
cazadas = total = 0
saltadas, colgadas = [], []
for desc, rel, cambios in ROTURAS:
    _ok, bak, p, det = aplica(rel, cambios)
    if _ok is None:
        print("  ??      ancla %s en %s -> %s" % (det, rel, desc))
        saltadas.append(desc)
        continue
    total += 1
    try:
        verde = corre()
    finally:
        io.open(p, "w", encoding="utf-8", newline="").write(bak)   # ⚠️ SIEMPRE
    if verde is None:
        colgadas.append(desc)
        print("  COLGADA  %s" % desc)
        continue
    cazadas += (not verde)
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
    print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado"
          % len(saltadas))
if colgadas:
    print("⚠️ %d rotura(s) COLGARON el guardian (tope %d s): no son detecciones"
          % (len(colgadas), TOPE_S))
sys.exit(0 if cazadas == total and not saltadas and not colgadas and control_ok else 1)
