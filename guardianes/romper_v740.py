# -*- coding: utf-8 -*-
"""Bateria de roturas de v740 (Day route rediseñada). ⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite
(v455). Con TOPE de tiempo (v522). Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas devuelven lo medido en producción con v739 (el mapa que corta paradas, dos reglas para el mismo estado,
la barra del día en tres filas en el móvil, «No plan» sin nombre, el doble turno sin aviso).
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
G = "verif_v740"
RT = "core/route_ui.py"
OPS = "core/operaciones_ui.py"
TOPE_S = 420


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    ("⚠️ el Home vuelve a decidir el estado por su cuenta (dos reglas para lo mismo)",
     OPS, [("        est, tono = estado_hoy(u, pid, ini, hm, fich)\n",
            "        est, tono = (t(\"not clocked in\"), \"rojo\") if u not in fich[\"en_obra\"] else "
            "estado_hoy(u, pid, ini, hm, fich)\n")]),
    ("⚠️ Day route deja la regla del Home (HOY)",
     RT, [('        return OP.estado_hoy(usr, pid, ini or "07:00", hm, fich)\n',
           '        return t("not clocked in"), "rojo"\n')]),
    ("«clocked today» deja de leerse (quien fichó y cerró)",
     OPS, [('str(r.get("Clock In", "")).startswith(hoy_s)}', 'str(r.get("Clock In", "")).startswith("x")}')]),
    ("un día PASADO deja de leer lo fichado ese día",
     RT, [("    elif fecha < hoy:\n", "    elif False:\n")]),
    ("entra gente que no es de campo activa",
     RT, [('                  and str(u.get("Active", "SI")).strip().upper() in auth._ACTIVE_OK]\n', "                  ]\n")]),
    ("⚠️ el mapa vuelve a encuadrar SIN margen (paradas en el borde)",
     RT, [("[max(lats), max(lons)]], padding=(40, 40))", "[max(lats), max(lons)]])")]),
    ("la atribución del mapa vuelve a 16 px",
     RT, [('        f".leaflet-control-attribution{{font-size:{OP._ATRIB_PX}px!important}}</style>"))',
           '        "</style>"))')]),
    ("⚠️ el pin deja de decir el estado (todos azules)",
     RT, [("border-radius:11px;background:{_TONO[tono]};border:2px", "border-radius:11px;background:{T.AZUL};border:2px")]),
    ("la parada toma el color de su MEJOR persona",
     RT, [('        s["tono"] = min((p["tono"] for p in s["personas"]), key=_PEOR.index)',
           '        s["tono"] = max((p["tono"] for p in s["personas"]), key=_PEOR.index)')]),
    ("⚠️ el doble turno deja de avisarse",
     RT, [('            p["doble"] = bool(_otras) and not p["franja"] and any(not x[1] for x in _otras)',
           '            p["doble"] = False')]),
    ("el que va de una obra a otra con franjas sale como doble turno",
     RT, [('            p["doble"] = bool(_otras) and not p["franja"] and any(not x[1] for x in _otras)',
           '            p["doble"] = bool(_otras)')]),
    ("«(off)» sin decir que es descanso",
     RT, [('if _p["estado"] == "LEAVE" else t("{n} (off)", n=nom))', 'if _p["estado"] == "LEAVE" else nom)')]),
    ("D1 · la tabla vuelve a salir ABIERTA",
     RT, [('key="exp_rd_table"):', 'key="exp_rd_table", expanded=True):')]),
    # v741 · re-ancladas: la barra compacta y el apilado viven en `_BARRA_COMPACTA` / `_APILA_RUTA` (cadenas sin las
    # llaves dobles del f-string), que se pintan por la pantalla y por el ancho del bloque
    ("⚠️ móvil: la barra del día vuelve a saltar de fila",
     RT, [('{flex-wrap:nowrap!important;gap:6px!important}', '{flex-wrap:wrap!important;gap:6px!important}')]),
    ("móvil: el mapa vuelve antes que las paradas",
     RT, [("    f'{_FILA_RUTA} > [data-testid=\"stColumn\"]:has(.st-key-rt_stops){{order:-1}}')",
           "    '')")]),
    ("⚠️ «Free» vuelve a no decir quién",
     RT, [('_pie_libres = (_libres[0] + (f" +{len(_libres) - 1}" if len(_libres) > 1 else "")) if _libres',
           '_pie_libres = (str(len(_libres))) if _libres')]),
    ("un día futuro enseña «On site» / «Not there»",
     RT, [("        if futuro:\n            # un día futuro", "        if False:\n            # un día futuro")]),
    ("la obra sin pin desaparece de las paradas",
     RT, [('        orden = ruta + [s for s in d["sitios"].values() if s["lat"] is None]', "        orden = ruta")]),
    ("«Set pin» no abre la obra",
     RT, [('help=t("Open the project to set its pin on the map")):\n                            _abrir_obra(s["pid"])',
           'help=t("Open the project to set its pin on the map")):\n                            pass')]),
    ("⚠️ la persona no abre su día en el tablero",
     RT, [('                                    _dia_persona(p["usuario"], fecha)', '                                    pass')]),
    ("el libre no abre su día en el tablero",
     RT, [('                    _dia_persona(x["usuario"], fecha)', '                    pass')]),
    ("«Today» no vuelve a hoy",
     RT, [('            st.session_state["_rd_salto"] = "today"', '            st.session_state["_rd_salto"] = 0')]),
    ("«Today» encendido también cuando ya es hoy",
     RT, [('key="rd_today", width="stretch", disabled=(fecha == _hoy),', 'key="rd_today", width="stretch", disabled=False,')]),
    ("tocar un pin repetido lo vuelve a abrir en cada pasada (trampa 34)",
     RT, [('    if st.session_state.get("_rd_map_click") == cc:\n        return\n', '')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           RT, [("    # D1 · la tabla de antes se queda, PLEGADA", "    # D1 · la tabla de antes se queda, PLEGADA (control)")])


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
