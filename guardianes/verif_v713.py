# -*- coding: utf-8 -*-
"""v713 · EL HOME DE LA OFICINA ES «OPERATIONS» (diseño visual, parte 2) — y lo que protegía el Home viejo, en el nuevo.

El usuario eligió el 30/11/2026, sobre una maqueta con los datos reales de cliente1, el Home «Operations» con lo que le
gustaba del diseño del 24/11 (el estado de cada obra EN el mapa, «Needs you today», «Next 7 days») y «Today's crew»
cruzado con el fichaje, el Pre-Start y las credenciales; tabla y mapa con una caja al lado. `core/operaciones_ui.py`.

Se EJECUTA el Home entero con AppTest y datos de mentira (nada sale a la red: el geocodificador, el mapa y la lectura de
la IA, sustituidos) y se pulsa cada cosa. Y las reglas del Home de v303-v712 que siguen valiendo, aquí:
  v422 el nombre de la obra por ID (con las internas) · v544 el MISMO pin se vuelve a abrir, días enteros, «pending» sin
  plural · v558 cada indicador abre la cartera con LO QUE SE TOCÓ · v561 la credencial con nombre y plazo dicho ·
  v646 los partes por revisar · v647 la lectura de la IA AL FINAL · v667 «activa» = `P.es_activa` (la de en pausa no) ·
  v697 «Nd behind» / «Nd ahead» · v710 la persona → su día en el tablero, y el pin con nombre accesible ·
  v711 «Today is Sunday».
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


def _fuente(f):
    return io.open(os.path.join(RAIZ, f), encoding="utf-8").read()


def _func(arbol, nombre):
    return next((n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name == nombre), None)


HO_SRC, HU_SRC, PU_SRC = _fuente("core/operaciones_ui.py"), _fuente("core/home_ui.py"), _fuente("core/projects_ui.py")
HO_T, HU_T, PU_T = ast.parse(HO_SRC), ast.parse(HU_SRC), ast.parse(PU_SRC)

# ═════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("== 1 · El Home de la oficina es «Operations», y el viejo se fue ENTERO ==")
_rh = _func(HU_T, "render_home")
_llam = [ast.unparse(n.func) for n in ast.walk(_rh) if isinstance(n, ast.Call)] if _rh else []
chk("`home_ui.render_home` llama a `operaciones_ui.render(grupo)`", "operaciones_ui.render" in _llam, _llam)
chk("…y no pinta nada más (ni columnas, ni mapa, ni agenda)",
    _rh is not None and not [x for x in _llam if x.startswith("st.") or x.startswith("PU.")], _llam)
_vivas = [n for n in ("_mapa_proyectos", "_mapa_sin_clic", "_resumen_proyecto_home", "_proyectos_home", "_agenda_hoy")
          if _func(HU_T, n)] + [n for n in ("render_group_header", "render_kpis", "_kpi_pies", "_resumen_del_dia")
                                if _func(PU_T, n)]
chk("las funciones del Home viejo ya no existen (home_ui y projects_ui): nada muerto que un guardián pruebe", not _vivas,
    _vivas)
_resto = []
for raiz, _d, fs in os.walk(os.path.join(RAIZ)):
    for f in fs:
        if f.endswith(".py"):
            s = io.open(os.path.join(raiz, f), encoding="utf-8").read()
            for n in ("render_group_header", "render_kpis", "_kpi_pies", "_resumen_del_dia", "_agenda_hoy",
                      "_proyectos_home", "_mapa_proyectos", "_mapa_sin_clic", "_resumen_proyecto_home"):
                if f"{n}(" in s:
                    _resto.append((f, n))
chk("…ni nadie las llama", not _resto, _resto)

_rd = _func(HO_T, "render")
_cuerpo = [ast.unparse(s) for s in _rd.body] if _rd else []
# ⚠️ v716 · la cabecera (el cliente y la fecha) lleva DENTRO las cifras, en una fila: `_cabecera(grupo, eq)`
# ⚠️ CADUCADO por v733 (a propósito): «Needs you today» recibe también el tablero de hoy (`eq`): «Plan it» del panel
# de lo que debía empezar solo sale si nadie está hoy en la obra
_orden = [x for x in ("_cabecera(grupo, eq)", "lectura = _resumen(grupo, d)", "_tabla_obras(filas)",
                      "_necesita(grupo, filas, d, eq)", "_mapa(filas, eq)", "_proximos(grupo, filas)",
                      "_equipo(grupo, eq, filas)", "_cash(grupo, filas)", "PU.lectura_ia(grupo)")]
_pos = [next((i for i, c in enumerate(_cuerpo) if x in c), -1) for x in _orden]
chk("el orden: cabecera, cifras, resumen, Projects | Needs, mapa | Next 7 days, crew | Cash", -1 not in _pos
    and _pos == sorted(_pos), list(zip(_orden, _pos)))
_cols = [ast.unparse(n) for n in ast.walk(_rd) if isinstance(n, ast.Call) and ast.unparse(n.func) == "st.columns"]
chk("tres filas de DOS, la caja ancha a la izquierda (tabla y mapa CON caja al lado: decisión del usuario)",
    _cols == ["st.columns([1.55, 1], gap='medium')"] * 3, _cols)
chk("⚠️ v647 · la lectura de la IA es LO ÚLTIMO, dentro del sitio que deja el resumen",
    _cuerpo and "with lectura:" in _cuerpo[-1] and "PU.lectura_ia(grupo)" in _cuerpo[-1], _cuerpo[-1:])
_pop = [n for n in ast.walk(_func(HO_T, "_resumen")) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "popover"]
chk("…en un desplegable CON clave (trampa 35: sin ella se cierra solo cuando cambia lo de encima)",
    len(_pop) == 1 and any(k.arg == "key" and ast.literal_eval(k.value) == "ops_lectura" for k in _pop[0].keywords))

# los destinos: IDs que existen (v303: un display en vez del ID navegaba a ninguna parte, sin error)
from core import home_ui as H                                                                     # noqa: E402
_ids = {k: [i for i, _d in subs] for k, (_sk, subs) in H._SUBSECCIONES.items()}
_secs = {k for k, _l in H._SECCIONES}
_saltos = []
for n in ast.walk(HO_T):
    if isinstance(n, ast.Call) and ast.unparse(n.func) in ("_ir", "PU._ir_a") and n.args \
            and isinstance(n.args[0], ast.Constant):
        _sub = n.args[1].value if len(n.args) > 1 and isinstance(n.args[1], ast.Constant) else None
        _saltos.append((n.args[0].value, _sub))
_malos = [s for s in _saltos if s[0] not in _secs or (s[1] is not None and s[1] not in _ids.get(s[0], []))]
chk("hay saltos que revisar (no es un paso en vacío)", len(_saltos) >= 15, len(_saltos))
chk("TODOS los saltos del Home van a una sección y sub-pestaña que existen", not _malos, _malos)
# v725 · la vista «Free» («👀 Disponibilidad») se fue del tablero (D1 del usuario): el Home ya no la abre
chk("…y la vista del tablero también ('📋 Tablero'; la de «Free» ya no existe, v725)",
    "\"📋 Tablero\"" in HO_SRC and "Disponibilidad" not in HO_SRC and "📋 Tablero" in _fuente("core/roster_ui.py"))
_hk = _fuente("core/projects_ui.py")
chk("«Hours, last 7 days» cuenta lo mismo que Hours → «Last 7 days» (days=6, v577) y abre ESE periodo",
    "TC.group_hours(grupo, days=6)" in HO_SRC and '_gh_per_pending="Week"' in HO_SRC
    and '"Week": "Last 7 days"' in _hk and 'days = {"Week": 6' in _hk)
chk("v667 · las obras del Home son las de `P.es_activa` (la cifra «Active jobs» cuenta lo mismo)",
    "[p for p in P.list_projects(grupo) if P.es_activa(p)]" in HO_SRC and "k[\"activos\"]" in HO_SRC)
# ⚠️ v726 · CADUCADO con su razón: la misma llamada pide ahora TAMBIÉN los trabajos (JOB-####): quien está hoy en una
# entrega sale en Today's crew con el nombre del trabajo, no con su ID. Lo de v422 (por ID y con las internas) sigue.
chk("v422 · el nombre de la obra de hoy, por ID y con las internas (y v726: con los trabajos)",
    "P.list_projects(grupo, incluir_archivados=True, incluir_internos=True,\n"
    "                                         incluir_trabajos=True)" in HO_SRC)
chk("v710 · el pin lleva el nombre de su obra como nombre ACCESIBLE (`title=`)", 'title=p["nombre"]' in HO_SRC)

# ═════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n== 2 · El Home entero, EJECUTADO, con datos de mentira ==")
from streamlit.testing.v1 import AppTest                                                         # noqa: E402

GUION = r'''
import sys, types
sys.path.insert(0, r"%s")
import streamlit as st
from datetime import date, datetime
st.session_state["auth"] = {"rol": "administrator", "usuario": "adm", "nombre": "Adm", "grupo": "G"}
# st_folium de mentira con la conducta del de verdad: el ÚLTIMO clic de ESA clave en cada pasada (trampa 34)
_m = types.ModuleType("streamlit_folium")
def st_folium(m, key=None, **kw):
    clicks = st.session_state.setdefault("_fk_clicks", {})
    nuevo = st.session_state.pop("_fk_nuevo", None)
    if nuevo:
        clicks[key] = nuevo
    st.session_state["_fk_mapkey"] = key
    return {"last_object_clicked": clicks.get(key)}
_m.st_folium = st_folium
sys.modules["streamlit_folium"] = _m
from core import (clock, projects as P, projects_ui as PU, alerts, admin_digest as AD, roster as R, auth, auth_ui,
                  timeclock as TC, credentials as CR, prestart as PS, location_ui as LU, invoices as I, quotes as Q,
                  expenses as E, orders as O, ausencias as AU, correcciones as CO, operaciones_ui as HO)
DOM = st.session_state.get("_fk_domingo", False)
HOY = date(2026, 11, 29) if DOM else date(2026, 11, 25)
clock.today = lambda *a, **k: HOY
clock.now = lambda *a, **k: datetime(HOY.year, HOY.month, HOY.day, 9, 30)
auth_ui._empresa = lambda g: "Empresa X"
PRJS = [
    {"ID": "P1", "Name": "Bondi Junction Tower — Lift 2", "Status": "In progress", "Progress": "15", "Lat": -33.89,
     "Lng": 151.25, "EndDateEst": "2026-11-27"},
    {"ID": "P2", "Name": "Ryde Shopping Centre — Lift 3", "Status": "In progress", "Progress": "40", "Lat": -33.81,
     "Lng": 151.10, "EndDateEst": "2027-01-10"},
    {"ID": "P3", "Name": "Bondi Junction Tower — Lift 1", "Status": "Planned", "Progress": "0", "Lat": -33.8901,
     "Lng": 151.2501, "EndDateEst": "2027-02-01"},
    {"ID": "P4", "Name": "Manly Pacific Hotel", "Status": "In progress", "Progress": "80", "Lat": "", "Lng": "",
     "Location": "Manly", "EndDateEst": "2027-03-01"},
    {"ID": "P5", "Name": "Pausada — Lift 9", "Status": "On hold", "Progress": "10", "Lat": -33.7, "Lng": 151.0},
]
# ⚠️ v726 · la firma de la de verdad (`incluir_trabajos`): sin ella, la llamada del Home fallaba DENTRO de su try y el
# nombre de la obra de hoy quedaba vacío sin que nada se rompiera (trampa 42: el sustituto copia la forma real)
def _lp(grupo=None, agrupacion_id=None, incluir_archivados=False, incluir_internos=False, incluir_trabajos=False):
    st.session_state.setdefault("_fk_lp", []).append((incluir_archivados, incluir_internos))
    return [dict(p) for p in PRJS]
P.list_projects = _lp
P.is_configured = lambda: True
P.delays_of_group = lambda g: {"P1": 18.0, "P2": 3.4}
P.aheads_of_group = lambda g: {"P4": 2.0}
P.get_project = lambda pid: next((dict(p) for p in PRJS if p["ID"] == pid), None)
def _sched(pid):
    if pid != "P2":
        return None
    return {"sched": {"activities": [
                {"nombre": "Pit Wiring", "fecha_inicio": date(2026, 11, 25), "fecha_fin": date(2026, 11, 27)},
                {"nombre": "Set Up", "fecha_inicio": date(2026, 11, 20), "fecha_fin": date(2026, 11, 26)}]},
            "avances": [0, 50]}
P.project_schedule = _sched
PU._diagnostico = lambda ps: {"paradas": [{"nombre": "Shaft Wiring"}], "proximo": None, "en_curso": []}
alerts.is_configured = lambda: True
alerts.open_counts_all = lambda: {"P2": 2}
# v733 · al desplegar la fila de las alarmas se leen sus casos: aquí, sin ir a la hoja
alerts._alarmas_visibles = lambda: [{"ID": "A" + str(i), "ProjectID": "P2", "Group": "G", "Type": "problema",
                                     "Status": "abierta", "Message": "Door " + str(i), "CreatedBy": "u2",
                                     "Date": "2026-11-2" + str(i) + " 09:00"} for i in (3, 4)]
PU._kpis = lambda g=None: {"total": 5, "activos": 4, "avg": 34, "riesgo": 2, "alarmas": 0, "horas": 9}
def _lect(g):
    st.session_state.setdefault("_fk_orden", []).append("lectura")
    st.write("LECTURA DE LA IA")
PU.lectura_ia = _lect
_c, _e = HO._cash, HO._equipo
HO._cash = lambda *a: (st.session_state.setdefault("_fk_orden", []).append("cash"), _c(*a))
HO._equipo = lambda *a: (st.session_state.setdefault("_fk_orden", []).append("equipo"), _e(*a))
D = {"retrasos": [{"id": "P1", "nombre": "Bondi Junction Tower — Lift 2", "dias": 18},
                  {"id": "P2", "nombre": "Ryde Shopping Centre — Lift 3", "dias": 3}],
     "vencidos": [{"id": "P1", "nombre": "Bondi Junction Tower — Lift 2", "fin": "2026-10-21", "dias": -35}],
     "por_vencer": [], "sin_asignar": [{"id": "P3", "nombre": "Bondi Junction Tower — Lift 1"}],
     "cred_venc": [{"tipo": "Working at Heights", "usuario": "u2", "dias": -11}],
     "alarmas": [{"id": "P2", "nombre": "Ryde Shopping Centre — Lift 3", "n": 2}], "near_miss": [],
     "campo_sin_contacto": ["u4"], "sobre_presupuesto": [],
     "partes_por_revisar": [{"id": "P2", "nombre": "Ryde Shopping Centre — Lift 3", "autor": "Ana Uno", "dias": 2}]}
if st.session_state.get("_fk_near"):
    D["near_miss"] = [{"id": "P2", "proyecto": "Ryde Shopping Centre — Lift 3", "fecha": "2026-11-20", "desc": ""}]
AD.group_digest = lambda g: D
AD.nombres_usuarios = lambda: {"u2": "Beto Dos"}
STAFF = [{"User": "u1", "Name": "Ana Uno", "Role": "field"}, {"User": "u2", "Name": "Beto Dos", "Role": "field"},
         {"User": "u3", "Name": "Ceci Tres", "Role": "field"}, {"User": "u4", "Name": "Dani Cuatro", "Role": "field"},
         {"User": "u5", "Name": "Eva Cinco", "Role": "field"}, {"User": "adm", "Name": "Adm", "Role": "administrator"}]
auth.list_users = lambda *a, **k: [dict(u) for u in STAFF]
CELDAS = {"u1": [{"asig": "P1", "ini": "", "fin": ""}],
          "u2": [{"asig": "P1", "ini": "", "fin": ""}, {"asig": "P4", "ini": "", "fin": ""}],
          "u3": [{"asig": "P4", "ini": "10:00", "fin": "14:00"}],
          "u4": [], "u5": [{"asig": "OFF", "ini": "", "fin": ""}]}
R.get_semana = lambda g, l: {}
R.trabajos_idx = lambda g: {}
R.dia_tiene_datos = lambda sem, d: not DOM
R.celda_items = lambda sem, u, d: [dict(x) for x in CELDAS.get(u, [])]
R.etiqueta_de = lambda a, tidx: {"P1": "Bondi L2", "P4": "Manly"}.get(a, a)
R.color_de = lambda a, tidx: "#2e6da4"
R.proyecto_de = lambda a, tidx: a if a.startswith("P") else ""
TC.open_now = lambda g: [{"usuario": "u1", "nombre": "Ana Uno", "tipo": TC.TIPO_PROYECTO, "proyecto": "Bondi Junction Tower — Lift 2",
                          "proyecto_id": "P1", "clock_in": "2026-11-25 07:02:00", "segundos": 9000},
                         {"usuario": "u1", "nombre": "Ana Uno", "tipo": TC.TIPO_GENERAL, "proyecto": "", "proyecto_id": "",
                          "clock_in": "2026-11-25 07:00:00", "segundos": 9100}]
TC._cached_records = lambda: ([{"User": "u2", "Group": "G", "Clock In": "2026-11-25 06:58:00"},
                                {"User": "u2", "Group": "OTRO", "Clock In": "2026-11-25 06:00:00"}]
                               if st.session_state.get("_fk_cerro") else [])
TC.group_hours = lambda g, days=None: (st.session_state.__setitem__("_fk_days", days),
                                       [{"general": 7.5}, {"general": 8}])[1]
CR.expiring = lambda g, days=None: [{"usuario": "u2", "tipo": "Working at Heights", "vencimiento": "2026-11-14",
                                     "dias": -11, "estado": "vencida"}]
PS.hecho_hoy = lambda pid, grupo="": pid == "P1"
LU.geocode = lambda s: None                     # nada a la red: P4 queda «sin ubicación»
I.list_facturas = lambda g: [{"Number": "0006", "ClientName": "C1", "Total": 250, "Collected": 0, "Status": "emitida",
                              "_e": "vencida"},
                             {"Number": "0007", "ClientName": "C1", "Total": 1000, "Collected": 0, "Status": "emitida",
                              "_e": "pendiente"}]
I.estado_cobro = lambda f: f.get("_e")
# v773 · al día (INI-03): «Work to bill» es la MISMA lista que Summary (`finance.sin_facturar_ids`), que pide el diccionario entero
I.por_certificar = lambda pid, grupo, prj=None: {"certificable": 500.0 if pid == "P2" else 0, "pendiente": 500.0 if pid == "P2" else 0,
                                                 "adelanto": 0.0, "retenido": 0.0}
Q.resumen = lambda g: {"por_estado": {Q.ENVIADA: 2}, "en_calle": 5000}
E.group_expenses = lambda g: {"proyectos": [{"id": "P2", "over_proj": True}]}
O.atrasadas = lambda g: [{"ProjectID": "P2", "Description": "Rails", "dias": 3}]
O.list_group = lambda g, est=None: [{"ProjectID": "P2", "ExpectedDate": "2026-11-27", "Description": "Doors"}]
AU.pendientes = lambda g: []
CO.pendientes = lambda g: []
HO.render("G")
''' % RAIZ


def corre(at):
    at.run()
    return at


def nuevo(**kw):
    at = AppTest.from_string(GUION, default_timeout=120)
    for k, v in kw.items():
        at.session_state[k] = v
    return corre(at)


def ss(at, k, defecto=None):
    try:
        return at.session_state[k]
    except KeyError:
        return defecto


def _ayuda(at, key):
    b = next((b for b in at.button if b.key == key), None)
    return str(getattr(b, "help", None) or getattr(getattr(b, "proto", None), "help", "") or "") if b else ""


def boton(at, key):
    return next((b for b in at.button if b.key == key), None)


def pulsa(key, **kw):
    at = nuevo(**kw)
    b = boton(at, key)
    if b is None:
        return at, False
    b.click()
    return corre(at), True


at = nuevo()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:2])
_keys = [b.key for b in at.button]
_lbl = {b.key: str(b.label) for b in at.button}
_md = " | ".join(str(m.value) for m in at.markdown) + " | " + " | ".join(str(c.value) for c in at.caption)
# ⚠️ CADUCADO por v727 (a propósito): «Open jobs» (E3 aprobada el 06/12), detrás del avance
chk("las siete cifras, cada una un botón", [k for k in _keys if k.startswith("opsk_")]
    == ["opsk_activas", "opsk_avance", "opsk_jobs", "opsk_fichados", "opsk_horas", "opsk_asig", "opsk_libres"],
    [k for k in _keys if k.startswith("opsk_")])
chk("…con la cuenta de su pantalla: 4 activas, 34 %, 1 fichada, 16 h en 7 días, 3 en obra, 1 libre",
    _lbl.get("opsk_activas", "").startswith("4\n") and _lbl.get("opsk_avance", "").startswith("34%")
    and _lbl.get("opsk_fichados", "").startswith("1\n") and _lbl.get("opsk_horas", "").startswith("16 h")
    and _lbl.get("opsk_asig", "").startswith("3\n") and _lbl.get("opsk_libres", "").startswith("1\n")
    and ss(at, "_fk_days") == 6, {k: v for k, v in _lbl.items() if k.startswith("opsk_")})
chk("los 10 indicadores del resumen, como píldoras", len([k for k in _keys if k.startswith("opsr_")]) == 10,
    [k for k in _keys if k.startswith("opsr_")])
chk("v544 · «5 urgent · 9 pending» («pending» sin plural)", "5 urgent" in _md and "9 pending" in _md
    and "pendings" not in _md, _md[:300])
chk("v647 · la lectura de la IA se pinta DESPUÉS de lo demás",
    ss(at, "_fk_orden", [])[-3:] == ["equipo", "cash", "lectura"], ss(at, "_fk_orden"))
chk("v561 · el detalle de «Credentials», con el NOMBRE y el plazo dicho (en el `help`)",
    "Working at Heights · Beto Dos (expired 11 d ago)" in _ayuda(at, "opsr_cred"), _ayuda(at, "opsr_cred"))
chk("v646 · «Logs to review 1»", _lbl.get("opsr_partes", "").endswith("Logs to review 1"), _lbl.get("opsr_partes"))

# la tabla
_filas = [k for k in _keys if k.startswith("opsp_")]
chk("v667 · la tabla: las 4 ACTIVAS (la de en pausa no)", len(_filas) == 4 and "Pausada — Lift 9" not in _lbl.values(),
    [_lbl[k] for k in _filas])
chk("…ordenadas por urgencia: la de 18 días primero", _lbl.get("opsp_0") == "Bondi Junction Tower — Lift 2"
    and _lbl.get("opsp_1") == "Ryde Shopping Centre — Lift 3", [_lbl[k] for k in _filas])
chk("v544/v697 · «18d behind» (entero, no «18.0d»), «3d behind» y «2d ahead» (no lo mismo adelantada que atrasada)",
    "18d behind" in _md and "3d behind" in _md and "2d ahead" in _md and "18.0" not in _md, _md[:600])
# ⚠️ v716 · la columna «Next step» pasó a «Finish» (repetía Needs you today y Next 7 days): lo siguiente del plan va en la
# ayuda del nombre de la obra
chk("lo siguiente del plan (lo que debía empezar), en la ayuda del nombre de la obra",
    "Shaft Wiring should have started" in _ayuda(at, "opsp_1"), _ayuda(at, "opsp_1"))

# Needs you today
chk("«Needs you today»: 6 filas y «Show all 8»", len([k for k in _keys if k.startswith("opsn_t_")]) == 6
    and _lbl.get("ops_todas_btn") == "Show all 8",
    (len([k for k in _keys if k.startswith("opsn_t_")]), _lbl.get("ops_todas_btn")))
_at8 = nuevo(_ops_todas=True)
_l8 = {b.key: str(b.label) for b in _at8.button}
_nec = [_l8[k] for k in _l8 if k.startswith("opsn_t_")]
# ⚠️ CADUCADO por v733 (a propósito): la frase cuenta ALARMAS, no obras (una obra con 2 decía «1 field alarm open» y al
# desplegarla salían 2); antes este guardián exigía justo lo contrario
chk("«Needs you today»: primero lo rojo (alarmas, pedidos tarde, lo que debía empezar, vencidas)",
    len(_nec) >= 4 and "2 field alarms open" in _nec[0] and "1 field alarm open" not in _nec[0]
    and "1 delivery late" in _nec[1] and "1 activity should have started" in _nec[2]
    and "1 project past its end date" in _nec[3], _nec)  # v727: en el Home la obra es «project»
chk("…y lo ámbar después: la credencial con NOMBRE, el parte, la factura y la obra sin gente",
    any("1 credential to renew" in x and "Beto Dos (expired 11 d ago)" in x for x in _nec)
    and any("1 daily log to confirm" in x for x in _nec) and any("1 invoice overdue" in x for x in _nec)
    and any("1 project with no field staff" in x for x in _nec), _nec)  # v727
# ⚠️ CADUCADO por v733 (a propósito, maqueta aprobada «Si me gusta dale»): el verbo dice lo que se HACE al desplegar
chk("…con su verbo al lado", [_l8[k] for k in _l8 if k.startswith("opsn_v_")]
    == ["Resolve", "Chase", "See", "New date", "Renew", "Confirm", "Collect", "Assign"],
    [_l8[k] for k in _l8 if k.startswith("opsn_v_")])
chk("⚠️ v309 · dos importes en la misma etiqueta van ESCAPADOS (si no, LaTeX)",
    all(v.count("$") == v.count("\\$") for v in list(_lbl.values()) + list(_l8.values()))
    and any("\\$" in v for v in _l8.values()))
chk("«All clear» con lo que está a cero", "All clear" in _md and "near misses" in _md)
_atn = nuevo(_fk_near=True, _ops_todas=True)
_nn = [str(b.label) for b in _atn.button if str(b.key or "").startswith("opsn_t_") and "near miss" in str(b.label)]
chk("v584 · el near miss, con la fecha en DD/MM/YYYY («Ryde Shopping L3 · 20/11/2026»)",
    len(_nn) == 1 and "1 near miss reported" in _nn[0] and "Ryde Shopping L3 · 20/11/2026" in _nn[0], _nn)

# Next 7 days
_px = [_lbl[k] for k in _keys if k.startswith("opsx_")]
chk("«Next 7 days» del plan: lo que arranca, lo que debe acabar, lo que llega y la obra que se entrega",
    any("Pit Wiring starts" in x for x in _px) and any("Set Up should finish · 50% done" in x for x in _px)
    and any("Delivery due: Doors" in x for x in _px) and any("The project is due to finish" in x for x in _px), _px)  # v727
chk("…agrupado por día, con hoy primero", "TODAY" not in _md and "Today · " in _md, _md[:200])

# Today's crew
_per = {k: _lbl[k] for k in _keys if k.startswith("opsw_p_")}
_txt_per = " | ".join(_per.values())
chk("Today's crew: una píldora por persona y obra (Ana, Beto ×2, Ceci)", len(_per) == 4, _per)
chk("…con el NOMBRE entero y su estado: Ana «in since 07:02», Ceci «starts 10:00», Beto «not clocked in»",
    "**Ana Uno** · :green[● in since 07:02]" in _txt_per and "**Ceci Tres** · :gray[● starts 10:00] · 10:00–14:00"
    in _txt_per and "**Beto Dos** · :red[● not clocked in]" in _txt_per, _txt_per)
chk("…Beto, el día entero en DOS obras, y con la credencial vencida en rojo",
    "also all day on Manly" in _txt_per and ":red[:material/warning: Working at Heights expired 11 d ago]" in _txt_per,
    _txt_per)
_job = {k: _lbl[k] for k in _keys if k.startswith("opsw_j_")}
chk("…por obra, su estado y el Pre-Start", any("Pre-Start done" in v and "18d behind" in v for v in _job.values())
    and any("no Pre-Start yet" in v for v in _job.values()), _job)
_atc = nuevo(_fk_cerro=True)
_pc = " | ".join(str(b.label) for b in _atc.button if str(b.key or "").startswith("opsw_p_"))
chk("quien fichó HOY en esta empresa y ya cerró: «clocked today» (no «not clocked in»)",
    "**Beto Dos** · :green[● clocked today]" in _pc and "not clocked in" not in _pc, _pc)
_sin = [_lbl[k] for k in _keys if k.startswith("opsw_s_")]
chk("«Behind and nobody on it today»: Ryde (3 d), y no Bondi L2 (tiene gente)",
    _sin == [":red[3d] Ryde Shopping L3"], _sin)
chk("«Free today» con NOMBRE (Dani) y «Not working today» (Eva, off)",
    [_lbl[k] for k in _keys if k.startswith("opsw_l_")] == ["Dani Cuatro"] and "Eva Cinco (off)" in _md,
    [_lbl[k] for k in _keys if k.startswith("opsw_l_")])
chk("v422 · los nombres de las obras de hoy, pedidos CON las internas",
    (True, True) in (ss(at, "_fk_lp") or []), ss(at, "_fk_lp"))

# el mapa y el dinero
chk("el mapa: «3 mapped · 1 without location» (Manly sin coordenadas)", "3 mapped · 1 without location" in _md)
_cash = {k: _lbl[k] for k in _keys if k.startswith("opsc_")}
chk("Cash & billing: vencidas, por facturar, cotizaciones, presupuestos en riesgo",
    list(_cash) == ["opsc_vencido", "opsc_facturar", "opsc_cotiz", "opsc_riesgo"]
    and _cash["opsc_facturar"].startswith("\\$500") and _cash["opsc_cotiz"].startswith("2\n")
    and _cash["opsc_riesgo"].startswith("1\n"), _cash)

# ═════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n== 3 · Cada cosa se PULSA y lleva a donde se resuelve ==")
P_PROY = ("proyectos", "📊 Proyectos")
at, _b = pulsa("opsr_retrasos")
chk("v558 · «Behind» → la cartera FILTRADA por retraso", _b and ss(at, "_admin_nav_pending") == P_PROY
    and ss(at, "_cart_pending") == {"filtro": "🔴 Retraso"}, (ss(at, "_admin_nav_pending"), ss(at, "_cart_pending")))
at, _b = pulsa("opsr_vencidos")
chk("v558 · «Overdue» → la cartera con ESAS obras", _b and ss(at, "_cart_pending")
    == {"solo": {"motivo": "Overdue", "ids": ["P1"]}}, ss(at, "_cart_pending"))
at, _b = pulsa("opsr_cred")
chk("«Credentials» → Users", _b and ss(at, "_admin_nav_pending") == ("planificacion", "👷 Usuarios"))
at, _b = pulsa("opsk_horas")
chk("⚠️ v544 · «Hours, last 7 days» → Hours EN el periodo que cuenta («Week»)",
    _b and ss(at, "_admin_nav_pending") == ("finanzas", "⏱ Horas") and ss(at, "_gh_per_pending") == "Week",
    (ss(at, "_admin_nav_pending"), ss(at, "_gh_per_pending")))
at, _b = pulsa("opsk_libres")
chk("«Free today» → la SEMANA del tablero, esta semana (v725: sin la vista «Free», los huecos se ven ahí)",
    _b and ss(at, "_admin_nav_pending") == ("planificacion", "🎛 Panel") and ss(at, "cpxseg_vista") == "📋 Tablero"
    and ss(at, "ros_lunes") == "2026-11-23")
at, _b = pulsa("opsp_0")
chk("una fila de la tabla → ESA obra (por `_prjsel_pending`, el camino de siempre)",
    _b and ss(at, "_prjsel_pending") == "P1" and ss(at, "_admin_nav_pending") == P_PROY, ss(at, "_prjsel_pending"))
# ⚠️ CADUCADO por v733 (a propósito): el verbo DESPLIEGA la fila en el Home; ir a la obra es el enlace de abajo
at, _b = pulsa("opsn_v_alarmas")
chk("v733 · «Resolve» de la alarma DESPLIEGA sus casos, sin salir del Home", _b and ss(at, "_opsn_abierta") == "alarmas"
    and ss(at, "_prjsel_pending") is None and len([b for b in at.button if str(b.key or "").startswith("opsn_alarmas_") and str(b.key).endswith("_ok")]) >= 2,      # v771: por su ID
    (ss(at, "_opsn_abierta"), ss(at, "_prjsel_pending")))
at, _b = pulsa("opsn_ir_alarmas", _opsn_abierta="alarmas")
chk("…y su enlace de abajo (una obra) → esa obra", _b and ss(at, "_prjsel_pending") == "P2")
at, _b = pulsa("opsx_0")
chk("una fila de «Next 7 days» → su obra", _b and ss(at, "_prjsel_pending") == "P2")
from core import roster as _R                                                                    # noqa: E402
at, _b = pulsa("opsw_p_0_0")
chk("⚠️ v710 · una persona → SU día en el tablero (persona, día y semana) y baja hasta él",
    _b and ss(at, "_admin_nav_pending") == ("planificacion", "🎛 Panel")
    and ss(at, "_dia_abierto") == {"u": "u1", "d": _R.DIAS_TODOS[2], "wk": "2026-11-23"} and ss(at, "_ros_dia_bajar") is True
    and ss(at, "cpxseg_vista") == "📋 Tablero", (ss(at, "_dia_abierto"), ss(at, "cpxseg_vista")))
at, _b = pulsa("opsw_s_0")
chk("«Behind and nobody» → Planning → Assign con ESA obra (v666, por callback)",
    _b and ss(at, "ai_prj") == "P2" and ss(at, "_panel_tool") == "asignar"
    and ss(at, "_admin_nav_pending") == ("planificacion", "🎛 Panel"), (ss(at, "ai_prj"), ss(at, "_panel_tool")))
at, _b = pulsa("opsc_vencido")
chk("«Overdue invoices» → Invoices", _b and ss(at, "_admin_nav_pending") == ("finanzas", "🧾 Facturas"))
at, _b = pulsa("ops_tablero")
chk("«Open today's board» → el tablero", _b and ss(at, "cpxseg_vista") == "📋 Tablero")

print("\n== 4 · El mapa: el estado EN el pin, y el MISMO pin se vuelve a abrir (v544, trampa 34) ==")
from core import operaciones_ui as HO                                                         # noqa: E402
_f = {"retraso": 18, "adelanto": 0, "nombre": "Bondi Junction Tower — Lift 2"}
chk("dentro del pin, los días: «18» en rojo; «+2» y «✓» en verde",
    HO.estado(_f)[:2] == (HO.ROJO_TX, "18") and HO.estado(dict(_f, retraso=0, adelanto=2))[:2] == (HO.VERDE_TX, "+2")
    and HO.estado(dict(_f, retraso=0))[1] == "✓")
chk("el nombre corto: «Bondi Junction L2», «Manly Pacific»", HO.corto(_f["nombre"]) == "Bondi Junction L2"
    and HO.corto("Manly Pacific Hotel") == "Manly Pacific")
_s = HO.sitios([{"pid": "A", "plat": -33.89, "plng": 151.25, "retraso": 0, "adelanto": 0},
                {"pid": "B", "plat": -33.8901, "plng": 151.2501, "retraso": 18, "adelanto": 0},
                {"pid": "C", "plat": -33.81, "plng": 151.10, "retraso": 3, "adelanto": 0}])
chk("dos obras en el mismo edificio = UN pin, con la peor delante", [[x["pid"] for x in s] for s in _s]
    == [["B", "A"], ["C"]], [[x["pid"] for x in s] for s in _s])
PIN_P2 = {"lat": -33.81, "lng": 151.10}
PIN_BONDI = {"lat": -33.89, "lng": 151.25}
at = nuevo()
at.session_state["_fk_nuevo"] = dict(PIN_P2)
corre(at)
chk("el pin de Ryde abre Ryde", ss(at, "_prjsel_pending") == "P2", ss(at, "_prjsel_pending"))
chk("…y el mapa vuelve a nacer sin clic (sube la generación de su clave)", ss(at, "_ops_map_gen") == 1
    and ss(at, "_ops_map_click") is None, (ss(at, "_ops_map_gen"), ss(at, "_ops_map_click")))
at.session_state["_prjsel_pending"] = None
corre(at)
chk("…así que en la pasada siguiente nadie vuelve a abrirla sola", ss(at, "_prjsel_pending") is None)
at.session_state["_fk_nuevo"] = dict(PIN_P2)
corre(at)
chk("⚠️ el MISMO pin otra vez → Ryde otra vez (el fallo visto en producción en v544)", ss(at, "_prjsel_pending") == "P2")
at = nuevo()
at.session_state["_fk_nuevo"] = dict(PIN_BONDI)
corre(at)
chk("el pin de un edificio con dos obras → la cartera con ESAS DOS", ss(at, "_cart_pending")
    == {"solo": {"motivo": "Same site", "ids": ["P1", "P3"]}}, ss(at, "_cart_pending"))
at = nuevo()
at.session_state["_ops_map_click"] = (-33.81, 151.1)
corre(at)
chk("un mapa SIN clic olvida el último pin (volver al Home desde otra pantalla)", ss(at, "_ops_map_click") is None)

print("\n== 5 · El fin de semana (v390, v711) ==")
at = nuevo(_fk_domingo=True)
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:2])
_cap = " | ".join(str(c.value) for c in at.caption)
chk("⚠️ v711 · domingo sin nada: «Today is Sunday and nothing is planned» (no «Today is sun»)",
    "Today is Sunday and nothing is planned" in _cap and "Today is sun " not in _cap, _cap[:300])
chk("…y sin las cifras de hoy (en obra / libres)", not [b for b in at.button if b.key in ("opsk_asig", "opsk_libres")])

print()
print("%d comprobaciones OK" % N_OK)
if FALLOS:
    print("HAY FALLOS: %d" % len(FALLOS))
    sys.exit(1)
print("TODO OK")
