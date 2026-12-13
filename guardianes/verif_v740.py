# -*- coding: utf-8 -*-
"""v740 · PLANNING → DAY ROUTE (diseño visual, parte 6): la pantalla de la oficina, rediseñada.

Medido en producción con v739 (oficina de cliente1) y decidido por el usuario sobre una maqueta con sus datos reales
(«D1 dejala plegada / D2 si»; «My route» del campo, cuando se mire el perfil de campo):
  1. El mapa cortaba 2 de las 3 paradas (`fit_bounds` sin margen) → margen de 40 px; el pin dice el ESTADO de su gente
     (el número dentro, el color de la peor persona, el nombre corto y las iniciales, como el mapa del Home) y tocarlo
     abre la obra; la atribución a 11 px; el mapa, tan alto como la lista.
  2. El estado de cada persona solo estaba en la tabla y con OTRA regla que «Today's crew» del Home → UNA regla
     (`operaciones_ui.estado_hoy`), en la parada y en el pin; un día pasado, lo fichado; un día futuro, «planned».
  3. En el móvil elegir el día ocupaba 282 px y las cifras iban de una en una → la barra en UNA fila (◀ fecha ▶ Today) y
     las cifras de dos en dos; las paradas antes que el mapa.
  4. Las cifras: hoy o pasado, Planned · On site · Not there · Free; un día futuro, Planned · Sites · No location · Free.
     «Free» con nombre (era «No plan 6 · 6 people»); una obra sin pin sale en su parada con «Set pin».
  5. El doble turno (el día ENTERO en dos obras) se avisa: «two sites».
  6. D1: la tabla «Who goes where» se queda, PLEGADA debajo.
  7. Cada persona (y cada libre) abre su día en el tablero; «On site» y «Not there», el fichaje.

AppTest y llamadas directas con datos inventados; ninguna hoja se toca. «Hoy» = miércoles 07/10/2026 a las 09:30.
"""
import ast
import io
import os
import re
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


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel.replace("/", os.sep)), encoding="utf-8").read()


RT, OPS = fuente("core/route_ui.py"), fuente("core/operaciones_ui.py")
A_RT, A_OP = ast.parse(RT), ast.parse(OPS)


def fn(arbol, nombre):
    return next((n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name == nombre), None)


def llamadas(nodo):
    return [c for c in ast.walk(nodo) if isinstance(c, ast.Call)]


def nombre_llamada(c):
    f = c.func
    return f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")


# ═════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("1. Estático: una sola regla, el mapa, la tabla plegada, el CSS")
_eh, _crew, _ed = fn(A_OP, "estado_hoy"), fn(A_OP, "crew"), fn(A_RT, "_estado_dia")
chk("existen `operaciones_ui.estado_hoy` / `fichaje_hoy` y `route_ui._estado_dia` / `dia_de_ruta`",
    all([_eh, _crew, _ed, fn(A_OP, "fichaje_hoy"), fn(A_RT, "dia_de_ruta")]))
chk("⚠️ «Today's crew» del Home decide con `estado_hoy` (y ya no lleva la regla dentro)",
    bool(_crew) and "estado_hoy" in [nombre_llamada(c) for c in llamadas(_crew)]
    and not any(isinstance(n, ast.Constant) and n.value == "in since {h}" for n in ast.walk(_crew)))
chk("⚠️ …y Day route, HOY, con la MISMA (`OP.estado_hoy`)",
    bool(_ed) and "estado_hoy" in [nombre_llamada(c) for c in llamadas(_ed)])
chk("…y en route_ui no hay una copia de la regla («in since» solo vive en operaciones_ui)",
    "in since" not in RT and OPS.count('"in since {h}"') == 1)
_md = fn(A_RT, "_mapa_dia")
_fb = [c for c in llamadas(_md) if nombre_llamada(c) == "fit_bounds"] if _md else []
chk("el mapa encuadra con MARGEN (`fit_bounds(…, padding=(40, 40))`)",
    len(_fb) == 1 and any(k.arg == "padding" and isinstance(k.value, ast.Tuple)
                          and [e.value for e in k.value.elts] == [40, 40] for k in _fb[0].keywords),
    ast.dump(_fb[0]) if _fb else "sin fit_bounds")
_sf = [c for c in llamadas(_md) if nombre_llamada(c) == "st_folium"] if _md else []
_kw = {k.arg: k.value for k in _sf[0].keywords} if _sf else {}
chk("st_folium a todo el ancho (v307) y devolviendo el clic",
    len(_sf) == 1 and getattr(_kw.get("use_container_width"), "value", None) is True
    and "last_object_clicked" in ast.dump(_kw.get("returned_objects", ast.Constant(None))))
chk("la atribución, a la medida del Home (`_ATRIB_PX`)", "_ATRIB_PX" in ast.unparse(_md) if _md else False)
_rr = fn(A_RT, "render_ruta_dia")
_exp = [c for c in llamadas(_rr) if nombre_llamada(c) == "expander"] if _rr else []
chk("D1 · la tabla va en un desplegable CON clave (trampa 35) y PLEGADO (sin `expanded`)",
    len(_exp) == 1 and any(k.arg == "key" for k in _exp[0].keywords)
    and not any(k.arg == "expanded" for k in _exp[0].keywords) and len(_exp[0].args) == 1)
_df = [c for c in llamadas(_rr) if nombre_llamada(c) == "dataframe"] if _rr else []
chk("…y el `dataframe` está DENTRO del desplegable",
    len(_df) == 1 and any(w for w in ast.walk(_rr) if isinstance(w, ast.With)
                          and any(isinstance(i.context_expr, ast.Call) and nombre_llamada(i.context_expr) == "expander"
                                  for i in w.items) and _df[0] in list(ast.walk(w))))
# v741 · el CSS se lee del MÓDULO (lo que de verdad se pinta), no del fuente: desde v741 la barra compacta y el apilado
# van en variables (`_BARRA_COMPACTA`, `_APILA_RUTA`) que el f-string mete por la pantalla y por el contenedor (trampa 27)
from core import route_ui as _RU_CSS                                    # noqa: E402
_css = _RU_CSS._CSS.split("<style>", 1)[-1].split("</style>", 1)[0]
chk("se encontró el CSS de la pantalla (no es un paso en vacío)", len(_css) > 500, len(_css))
chk("trampa 61 · sin comentarios dentro del CSS", "/*" not in _css)
_claves = set(re.findall(r"st-key-([a-z_]+)", _css)) | set(re.findall(r"\.(rt-[a-z-]+)", _css))
_ES = {"dia", "obra", "obras", "sin", "sitio", "sitios", "hoy", "libres", "barra", "caja", "dir", "pie", "fecha"}
chk("trampa 61 · las clases del CSS en inglés (ninguna palabra en español)",
    bool(_claves) and not [k for k in _claves if set(re.split(r"[_-]", k)) & _ES], sorted(_claves))
chk("móvil: la barra en UNA fila (sin saltar) y sin el día en letras",
    'st-key-rt_bar [data-testid="stHorizontalBlock"]{flex-wrap:nowrap!important' in _css
    and ':nth-child(5){display:none!important}' in _css)
chk("móvil: las cifras de DOS en dos (contenedor y pantalla)",
    _css.count("calc(50% - ") >= 4 and "@container (max-width:600px)" in _css)
# v741 · CADUCADA la regla de la PANTALLA (`@media` ≤640 con `.st-key-rt_main [data-testid="stColumn"]:has(...)`):
# el apilado va por el ancho del bloque (`@container rtmain`), que también cubre el móvil. verif_v741 vigila los umbrales.
chk("móvil: las paradas ANTES que el mapa (por el ancho del bloque, también en el móvil)",
    '[data-testid="stColumn"]:has(.st-key-rt_stops){order:-1}' in _css and "@container rtmain (max-width:" in _css)

# ═════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n2. Los datos del día y la regla (llamadas directas)")
import datetime as dt                                                   # noqa: E402

from core import auth, clock, roster, projects as P, timeclock as TC   # noqa: E402
from core import location_ui as LU, operaciones_ui as OP, route_ui as RU  # noqa: E402
from core import theme as T                                            # noqa: E402

HOY = dt.date(2026, 10, 7)
_orig = (clock.today, clock.now, LU.geocode, auth.list_users, roster.asignaciones_dia, P.get_project,
         TC.open_now, TC._cached_records, TC.proyectos_por_usuario_dia)
clock.today = lambda *a, **k: HOY
clock.now = lambda *a, **k: dt.datetime(2026, 10, 7, 9, 30)
LU.geocode = lambda *a, **k: None
_GENTE = (("ana", "Ana Uno"), ("beto", "Beto Dos"), ("carl", "Carl Tres"), ("dani", "Dani Cuatro"),
          ("eva", "Eva Cinco"), ("fede", "Fede Seis"), ("gus", "Gus Siete"))
auth.list_users = lambda *a, **k: [{"User": u, "Name": n, "Role": "field", "Active": "SI"} for u, n in _GENTE] + [
    {"User": "jefe", "Name": "Jefe", "Role": "administrator", "Active": "SI"},
    {"User": "baja", "Name": "Baja", "Role": "field", "Active": "NO"}]


def _a(pid, ini="", fin="", asig=None, estado=False):
    return {"proyecto_id": pid, "etiqueta": asig or pid, "asig": asig or pid, "ini": ini, "fin": fin,
            "es_estado": estado}


def _asig(g, u, f):
    if f.weekday() > 4:
        return []
    return {"ana": [_a("PRJ-1"), _a("PRJ-2")],                 # el día ENTERO en dos obras = doble turno
            "beto": [_a("PRJ-3")],                             # obra sin pin
            "dani": [_a("PRJ-3", "10:00", "14:00")],          # empieza más tarde
            "eva": [_a("", asig="OFF", estado=True)],
            "fede": [_a("PRJ-2")],
            "gus": [_a("PRJ-1", "07:00", "11:00"), _a("PRJ-2", "11:30", "15:30")]   # con franjas: NO es doble
            }.get(u, [])


roster.asignaciones_dia = _asig
P.get_project = lambda pid: {
    "PRJ-1": {"Name": "Torre Norte", "Lat": "-33.80", "Lng": "151.20", "Location": "Calle 1"},
    "PRJ-2": {"Name": "Redfen Lift 2", "Lat": "-33.90", "Lng": "151.10", "Location": "Calle 2"},
    "PRJ-3": {"Name": "Sinpin", "Lat": "", "Lng": "", "Location": ""}}.get(pid)
TC.open_now = lambda g: [
    {"usuario": "ana", "nombre": "Ana Uno", "tipo": "project", "proyecto": "Torre Norte", "proyecto_id": "PRJ-1",
     "clock_in": "2026-10-07 07:02:00", "segundos": 0},
    {"usuario": "fede", "nombre": "Fede Seis", "tipo": TC.TIPO_GENERAL, "proyecto": "", "proyecto_id": "",
     "clock_in": "2026-10-07 07:10:00", "segundos": 0}]
TC._cached_records = lambda: [{"User": "gus", "Group": "G", "Clock In": "2026-10-07 06:58:00"}]
TC.proyectos_por_usuario_dia = lambda g, f: ({"ana": [{"pid": "PRJ-2", "nombre": "Redfen Lift 2"}],
                                              "beto": [{"pid": "PRJ-3", "nombre": "Sinpin"}]}
                                             if f == dt.date(2026, 10, 6) else {})

d = RU.dia_de_ruta("G", HOY)
_per = {(s["pid"], p["usuario"]): p for s in d["sitios"].values() for p in s["personas"]}
chk("solo la gente de CAMPO y ACTIVA (7 de 9 cuentas)", d["n"] == 7, d["n"])
chk("hoy, Ana en Torre: «in since 07:02» (verde)",
    (_per[("PRJ-1", "ana")]["estado"], _per[("PRJ-1", "ana")]["tono"]) == ("in since 07:02", "verde"))
chk("…y en Redfen: «clocked in at Torre Norte» (ámbar)",
    (_per[("PRJ-2", "ana")]["estado"], _per[("PRJ-2", "ana")]["tono"]) == ("clocked in at Torre Norte", "ambar"),
    _per[("PRJ-2", "ana")])
chk("Fede, en la jornada sin obra: «on the clock, no project» (ámbar)",
    _per[("PRJ-2", "fede")]["estado"] == "on the clock, no project")
chk("Dani, que empieza a las 10:00: «starts 10:00» (gris)",
    (_per[("PRJ-3", "dani")]["estado"], _per[("PRJ-3", "dani")]["tono"]) == ("starts 10:00", "gris"))
chk("Beto, sin fichar a las 09:30: «not clocked in» (rojo)",
    (_per[("PRJ-3", "beto")]["estado"], _per[("PRJ-3", "beto")]["tono"]) == ("not clocked in", "rojo"))
chk("Gus fichó a las 06:58 y cerró: «clocked today»", _per[("PRJ-1", "gus")]["estado"] == "clocked today")
chk("⚠️ el doble turno: Ana (el día entero en dos) sí; Gus (con franjas) no",
    _per[("PRJ-1", "ana")]["doble"] and _per[("PRJ-2", "ana")]["doble"]
    and not _per[("PRJ-1", "gus")]["doble"] and not _per[("PRJ-2", "gus")]["doble"])
chk("el color de cada parada es el de su PEOR persona (Torre verde, Redfen ámbar, Sinpin rojo)",
    [d["sitios"][p]["tono"] for p in ("PRJ-1", "PRJ-2", "PRJ-3")] == ["verde", "ambar", "rojo"],
    [d["sitios"][p]["tono"] for p in ("PRJ-1", "PRJ-2", "PRJ-3")])
chk("las cifras: con obra Ana, Beto, Dani, Fede y Gus; dentro Ana y Gus; no están Beto y Fede (Fede, en otra cosa)",
    (d["gente"], d["dentro"], d["no_en"], d["en_otra"])
    == ({"ana", "beto", "dani", "fede", "gus"}, {"ana", "gus"}, {"beto", "fede"}, {"fede"}),
    (d["gente"], d["dentro"], d["no_en"], d["en_otra"]))
chk("libre Carl; Eva de descanso «Eva Cinco (off)»; la obra sin pin, por ID",
    [x["usuario"] for x in d["free"]] == ["carl"] and d["fuera"] == ["Eva Cinco (off)"] and d["sin_coord"] == ["PRJ-3"],
    (d["free"], d["fuera"], d["sin_coord"]))
chk("la tabla tiene una fila por persona y obra, con el emoji de su color",
    len(d["filas"]) == 7 and {"🟢 in since 07:02", "🟠 clocked in at Torre Norte", "⚪ starts 10:00",
                              "🔴 not clocked in"} <= {r["Status"] for r in d["filas"]}, [r["Status"] for r in d["filas"]])

print("   a) ⚠️ la MISMA respuesta que «Today's crew» del Home, persona por persona")
_eq = {"obras": [], "lunes": roster.lunes_de(HOY), "dia": "mie"}
for pid, s in d["sitios"].items():
    _eq["obras"].append({"pid": pid, "nombre": s["nombre"], "gente": [], "personas": [
        {"usuario": u, "nombre": n, "ini": a["ini"], "fin": a["fin"]}
        for u, n in _GENTE for a in _asig("G", u, HOY) if a["proyecto_id"] == pid]})
_c = OP.crew("G", _eq, [])
_home = {(o["pid"], p["usuario"]): (p["estado"], p["tono"]) for o in _c["obras"] for p in o["personas"]}
_ruta = {k: (p["estado"], p["tono"]) for k, p in _per.items()}
chk("el Home y Day route dicen lo mismo de las 7 asignaciones de hoy", _home == _ruta and len(_ruta) == 7,
    {k: (_home.get(k), v) for k, v in _ruta.items() if _home.get(k) != v})

print("   b) un día PASADO (martes 06/10) y uno FUTURO (jueves 08/10)")
_p = RU.dia_de_ruta("G", dt.date(2026, 10, 6))
_pp = {(s["pid"], p["usuario"]): (p["estado"], p["tono"]) for s in _p["sitios"].values() for p in s["personas"]}
chk("pasado: lo fichado ESE día (Ana en Redfen sí, en Torre «clocked in at Redfen Lift L2»; Dani «did not clock in»)",
    _pp[("PRJ-2", "ana")] == ("clocked in here", "verde")
    and _pp[("PRJ-1", "ana")] == ("clocked in at Redfen Lift L2", "ambar")
    and _pp[("PRJ-3", "dani")] == ("did not clock in", "rojo"), _pp)
_f = RU.dia_de_ruta("G", dt.date(2026, 10, 8))
chk("futuro: todos «planned» (azul), sin mirar el fichaje",
    {(p["estado"], p["tono"]) for s in _f["sitios"].values() for p in s["personas"]} == {("planned", "azul")})

print("   c) el pin")
_pin = RU._pin_parada(2, "ambar", "Bondi Junction Tower — Lift 2", "AU FS")
chk("el número dentro, el color de su estado, el nombre CORTO y las iniciales",
    ">2</span>" in _pin and f"background:{T.AMBAR}" in _pin and "Bondi Junction L2" in _pin and ">AU FS</span>" in _pin)
chk("en un mapa estrecho la etiqueta se esconde (clase `rt-lbl`)", "class='rt-lbl'" in _pin)
_mapas = []
import streamlit_folium as _SF                                           # noqa: E402
_sf_orig = _SF.st_folium
_SF.st_folium = lambda m, **k: (_mapas.append((m, k)), None)[1]
try:
    _ruta3 = [dict(s, lat=float(-33.8 - 0.05 * i), lon=151.2) for i, s in enumerate(d["sitios"].values())]
    RU._mapa_dia(_ruta3, 500)
finally:
    _SF.st_folium = _sf_orig
_html = _mapas[0][0].get_root().render() if _mapas else ""
chk("se dibujó el mapa (no es un paso en vacío)", len(_mapas) == 1 and _mapas[0][1].get("height") == 500)
chk("⚠️ encuadre con margen de 40 px (sin él, 2 de 3 paradas en el borde)",
    re.search(r'"padding":\s*\[40,\s*40\]', _html) is not None)
chk("cada pin con el nombre ACCESIBLE de su obra (v710)",
    all(('"title": "%s"' % s["nombre"]) in _html for s in _ruta3))
chk("la atribución a %d px" % OP._ATRIB_PX, ".leaflet-control-attribution{font-size:%dpx" % OP._ATRIB_PX in _html)
chk("el tooltip dice quién y cómo va («Ana Uno (in since 07:02)»)", "Ana Uno (in since 07:02)" in _html)

print("   d) tocar un pin abre la obra, UNA vez (trampa 34)")
import streamlit as st                                                   # noqa: E402
_nav = []
_kn = RU._KPI_NAV
RU._KPI_NAV = lambda s_, sub: _nav.append((s_, sub))
try:
    for _k in ("_rd_map_click", "_rd_map_gen", "_prjsel_pending"):
        st.session_state.pop(_k, None)
    RU._clic_parada(_ruta3, {"lat": _ruta3[1]["lat"], "lng": _ruta3[1]["lon"]})
    chk("el clic en el pin 2 abre ESA obra y sube la generación del mapa",
        st.session_state.get("_prjsel_pending") == _ruta3[1]["pid"] and st.session_state.get("_rd_map_gen") == 1
        and _nav == [("proyectos", "📊 Proyectos")], (st.session_state.get("_prjsel_pending"), _nav))
    _nav.clear()
    st.session_state["_rd_map_click"] = (round(_ruta3[0]["lat"], 6), round(_ruta3[0]["lon"], 6))
    RU._clic_parada(_ruta3, {"lat": _ruta3[0]["lat"], "lng": _ruta3[0]["lon"]})
    chk("el MISMO clic repetido en la pasada siguiente no vuelve a abrir", _nav == [], _nav)
    RU._clic_parada(_ruta3, {"lat": _ruta3[0]["lat"] + 0.3, "lng": _ruta3[0]["lon"]})
    chk("un clic en el mapa lejos de todo pin no abre nada", _nav == [], _nav)
finally:
    RU._KPI_NAV = _kn
(clock.today, clock.now, LU.geocode, auth.list_users, roster.asignaciones_dia, P.get_project,
 TC.open_now, TC._cached_records, TC.proyectos_por_usuario_dia) = _orig

# ═════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n3. Con clics reales (AppTest)")
from streamlit.testing.v1 import AppTest                                # noqa: E402

GUION = r'''
import datetime as dt
import streamlit as st
from core import route_ui as RT, auth, roster, projects as P, timeclock as TC, clock
from core import location_ui as LU
import streamlit_folium as SF
HOY = dt.date(2026, 10, 7)
clock.today = lambda *a, **k: HOY
clock.now = lambda *a, **k: dt.datetime(2026, 10, 7, 9, 30)
LU.geocode = lambda *a, **k: None
SF.st_folium = lambda m, **k: None                                 # el mapa, sin componente (se prueba en 2)
auth.list_users = lambda *a, **k: [{"User": u, "Name": n, "Role": "field", "Active": "SI"} for u, n in
                                   (("ana", "Ana Uno"), ("beto", "Beto Dos"), ("carl", "Carl Tres"), ("eva", "Eva Cinco"))]
def _a(pid, asig=None, estado=False):
    return {"proyecto_id": pid, "etiqueta": asig or pid, "asig": asig or pid, "ini": "", "fin": "", "es_estado": estado}
def _asig(g, u, f):
    if f.weekday() > 4:
        return []
    return {"ana": [_a("PRJ-1"), _a("PRJ-2")], "beto": [_a("PRJ-3")],
            "eva": [_a("", "LEAVE", True)]}.get(u, [])
roster.asignaciones_dia = _asig
roster.get_semana = lambda g, l: {}
P.get_project = lambda pid: {
    "PRJ-1": {"Name": "Torre", "Lat": "-33.80", "Lng": "151.20", "Location": "Calle 1"},
    "PRJ-2": {"Name": "Redfen", "Lat": "-33.90", "Lng": "151.10", "Location": "Calle 2"},
    "PRJ-3": {"Name": "Sinpin", "Lat": "", "Lng": "", "Location": ""}}.get(pid)
TC.open_now = lambda g: [{"usuario": "ana", "nombre": "Ana Uno", "tipo": "project", "proyecto": "Torre",
                          "proyecto_id": "PRJ-1", "clock_in": "2026-10-07 07:02:00", "segundos": 0}]
TC._cached_records = lambda: []
TC.proyectos_por_usuario_dia = lambda g, f: {}
RT.render_ruta_dia("G")
'''


def b(at, k):
    x = [y for y in at.button if y.key == k]
    return x[0] if x else None


def lbl(at, k):
    x = b(at, k)
    return x.label.replace("\n\n", " | ") if x else None


def textos(at):
    return " | ".join([m.value for m in at.markdown] + [m.value for m in at.info] + [m.value for m in at.caption])


def limpia(at):
    for k in ("_admin_nav_pending", "_prjsel_pending", "_dia_abierto", "ros_lunes", "cpxseg_vista", "_ros_dia_bajar"):
        if k in at.session_state:
            del at.session_state[k]


at = AppTest.from_string(GUION, default_timeout=90)
at.run()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
print("   a) HOY")
chk("la barra: ◀ fecha ▶ Today, en su contenedor", all(b(at, k) for k in ("rd_prev", "rd_next", "rd_today"))
    and len(at.date_input) == 1 and at.date_input[0].key == "rutadia_fecha")
chk("«Today» apagado cuando ya es hoy", b(at, "rd_today").disabled)
chk("las cifras de hoy: Planned · On site · Not there · Free (sin Sites ni No location)",
    [lbl(at, k) for k in ("cpxkpi_rd_obra", "cpxkpi_rd_onsite", "cpxkpi_rd_away", "cpxkpi_rd_sinplan")] == [
        ":material/engineering: Planned | 2 | of 4 people",
        ":material/where_to_vote: On site | 1 | of 2 planned · now 09:30",
        ":material/person_alert: Not there | 1 | not clocked in",
        ":material/person_off: Free | 1 | Carl Tres"]
    and b(at, "cpxkpi_rd_sitios") is None and b(at, "cpxkpi_rd_sinubic") is None,
    [lbl(at, k) for k in ("cpxkpi_rd_obra", "cpxkpi_rd_onsite", "cpxkpi_rd_away", "cpxkpi_rd_sinplan")])
chk("la caja: «Stops in travel order · 3 sites · 2 people»",
    "Stops in travel order" in textos(at) and "3 sites · 2 people" in textos(at))
chk("las paradas: las dos con pin (con «Go») y la sin pin al final, con «Set pin»",
    [b(at, "rd_prj_%d" % i).label for i in (1, 2, 3)] == ["**Torre**", "**Redfen**", "**Sinpin**"]
    and len(at.get("link_button")) == 3 and b(at, "rt_pin_3") is not None and b(at, "rt_pin_1") is None,
    ([b(at, "rd_prj_%d" % i).label for i in (1, 2, 3) if b(at, "rd_prj_%d" % i)], len(at.get("link_button"))))
_ps = {y.key: y.label for y in at.button if y.key.startswith("rt_p_")}
chk("cada persona en su parada con su estado y el doble turno",
    _ps == {"rt_p_1_0": "**Ana Uno** · :green[● in since 07:02] · :orange[:material/call_split: two sites]",
            "rt_p_2_0": "**Ana Uno** · :orange[● clocked in at Torre] · :orange[:material/call_split: two sites]",
            "rt_p_3_0": "**Beto Dos** · :red[● not clocked in]"}, _ps)
chk("debajo: «Free today · 1» con Carl, y Eva de baja",
    "Free today" in textos(at) and b(at, "rt_f_0").label == "Carl Tres"
    and "Not working today: Eva Cinco (on leave)" in textos(at), textos(at)[-300:])
_ex = [e for e in at.expander if "Who goes where" in str(e.label)]
chk("D1 · «Who goes where», desplegable y con la tabla dentro", len(_ex) == 1 and len(_ex[0].dataframe) == 1)
chk("…PLEGADO", len(_ex) == 1 and not _ex[0].proto.expanded, _ex[0].proto if _ex else None)

print("   b) cada cosa lleva a su sitio")
limpia(at)
b(at, "rt_p_3_0").click()
at.run()
chk("⚠️ la persona → SU día en el tablero, en su semana (Planning → Panel)",
    at.session_state["_dia_abierto"] == {"u": "beto", "d": "mie", "wk": "2026-10-05"}
    and at.session_state["ros_lunes"] == "2026-10-05" and at.session_state["cpxseg_vista"] == "📋 Tablero"
    and at.session_state["_admin_nav_pending"] == ("planificacion", "🎛 Panel"))
limpia(at)
b(at, "rt_f_0").click()
at.run()
chk("el libre → su día en el tablero (para asignarle)",
    at.session_state["_dia_abierto"]["u"] == "carl"
    and at.session_state["_admin_nav_pending"] == ("planificacion", "🎛 Panel"))
limpia(at)
b(at, "rt_pin_3").click()
at.run()
chk("«Set pin» abre la obra sin pin (allí se pone)", at.session_state["_prjsel_pending"] == "PRJ-3")
for _k in ("cpxkpi_rd_onsite", "cpxkpi_rd_away"):
    limpia(at)
    b(at, _k).click()
    at.run()
    chk("«%s» → el fichaje" % _k[10:], at.session_state["_admin_nav_pending"] == ("fichaje", None))
limpia(at)

print("   c) un día FUTURO, y «Today» vuelve")
b(at, "rd_next").click()
at.run()
chk("las cifras de un día futuro: Planned · Sites · No location · Free",
    [lbl(at, k) for k in ("cpxkpi_rd_obra", "cpxkpi_rd_sitios", "cpxkpi_rd_sinubic", "cpxkpi_rd_sinplan")] == [
        ":material/engineering: Planned | 2 | of 4 people", ":material/location_on: Sites | 3 | to visit",
        ":material/wrong_location: No location | 1 | set the pin", ":material/person_off: Free | 1 | Carl Tres"]
    and b(at, "cpxkpi_rd_onsite") is None,
    [lbl(at, k) for k in ("cpxkpi_rd_obra", "cpxkpi_rd_sitios", "cpxkpi_rd_sinubic", "cpxkpi_rd_sinplan")])
chk("…todos «planned»", all(":blue[● planned]" in y.label for y in at.button if y.key.startswith("rt_p_")))
chk("…y lo de debajo dice el día", "Free on Thursday 8 October" in textos(at)
    and "Not working on Thursday 8 October: Eva Cinco (on leave)" in textos(at))
chk("«Today» encendido en otro día", not b(at, "rd_today").disabled)
b(at, "rd_today").click()
at.run()
chk("⚠️ «Today» vuelve a hoy", at.date_input[0].value == dt.date(2026, 10, 7) and "now 09:30" in
    (lbl(at, "cpxkpi_rd_onsite") or ""), at.date_input[0].value)
chk("sin excepción en todo el recorrido", not at.exception, [e.value for e in at.exception][:1])

print("\n" + "=" * 70)
print("%d comprobaciones — %s" % (N_OK + len(FALLOS), "TODO OK" if not FALLOS else "%d FALLOS" % len(FALLOS)))
sys.exit(1 if FALLOS else 0)
