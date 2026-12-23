# -*- coding: utf-8 -*-
"""v710 · Lo que se validó de los reportes de uso de Codex (27-28/11, sobre v707) y el usuario decidió arreglar (29/11):

- A1 · P-06/PLA-03: el plano dice CUÁNTO se leyó (`plan_data.calidad` / `aviso_lectura`): completo, parcial «N of 17»
  o nada; las paradas solo se rellenan si vienen del plano; al ACTUALIZAR el plano de una obra, uno del que no se lee
  nada no pisa sus datos, y los avisos van por `flash` (el de Drive, con `st.info` antes del `st.rerun()`, no se veía).
- A2 · C2-C03: el pedido que espera una actividad sale también en la que va al día, en la que está en curso y en el
  próximo hito (antes, solo en la parada y la arrastrada).
- A3 · H-05/HOM-01: una persona de «Today's schedule» con algo hoy abre SU DÍA en el tablero (y la vista baja hasta él).
- A4 · HOM-02: cada pin del mapa lleva el nombre de su obra como nombre accesible (`title`).
- A5 · F-02/FIN-01: certificar y liberar leen la hoja de AHORA (`claims._leer_fresco`), «already decided» refresca.
- B1 · PLA-01: bajo «Calculate» del Survey, que se manda el informe interno por correo.
- B2 · COST-01: el importe exacto al pasar por las tarjetas de Costs, y la cuenta exacta cuando el redondeo no cuadra.

Nada sale a la red ni escribe: sustitutos y AppTest.
"""
import ast
import os
import re
import sys
from datetime import date

RAIZ = r"C:\Users\diego\P1\survey_app"
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
FALLOS = []


def chk(nombre, cond, detalle=""):
    print(("  OK    " if cond else "  FALLO ") + nombre + ("" if cond else f"\n          → {detalle!r}"[:900]))
    if not cond:
        FALLOS.append(nombre)


def _sustituir(obj, **kw):
    viejo = {k: getattr(obj, k) for k in kw}
    for k, v in kw.items():
        setattr(obj, k, v)
    return lambda: [setattr(obj, k, v) for k, v in viejo.items()]


def _fuente(rel):
    return open(os.path.join(RAIZ, rel), encoding="utf-8").read().replace("\r\n", "\n")


def _fn(src, nombre):
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == nombre:
            return n
    return None


PU_SRC = _fuente("core/projects_ui.py")

# ═════ A1 · cuánto se leyó del plano ═════
print("== A1 · el plano dice cuánto se leyó ==")
from core import plan_data as PD                                                   # noqa: E402
_nada = {"params": {}, "ns": None, "rail": None, "modelo": None, "hq": None, "hgp": None, "hkp": None,
         "lfkk": None, "lfgk": None, "faltan": ["BS", "NS"], "n_params": 0, "n_total": 17}
_parc = dict(_nada, params={"BS": 1900, "TS": 2000, "BT": 900, "TKSW": 965}, ns=None, rail="T75-3/B",
             n_params=4, faltan=["SF1", "NS"])
_comp = dict(_nada, params={k: 1 for k in range(17)}, ns=4, rail="T75-3/B", n_params=17, faltan=[])
chk("calidad: nada / parcial / completo",
    (PD.calidad(_nada), PD.calidad(_parc), PD.calidad(_comp)) == ("nada", "parcial", "completo"),
    (PD.calidad(_nada), PD.calidad(_parc), PD.calidad(_comp)))
chk("…y con solo el número de paradas ya no es «nada»", PD.calidad(dict(_nada, ns=6)) == "parcial")
_n, _p, _c = PD.aviso_lectura(_nada), PD.aviso_lectura(_parc), PD.aviso_lectura(_comp)
chk("«nada» = error «Nothing could be read… (0 of 17)»", _n[0] == "error" and "0 of 17" in _n[1], _n)
chk("«parcial» = aviso con «4 of 17» y que las paradas NO están", _p[0] == "aviso" and "4 of 17" in _p[1]
    and "number of stops" in _p[1], _p)
chk("«completo» = el «Drawing read — it feeds your 5 technical tools» de siempre",
    _c[0] == "exito" and "Drawing read" in _c[1], _c)
chk("obra nueva: las paradas solo se rellenan si el plano las TRAE (no `ns or 2`)",
    'if _pl.get("ns") not in (None, ""):' in PU_SRC and '_pl.get("ns") or 2' not in PU_SRC)
chk("obra nueva: el encabezado sale de `aviso_lectura` (no un «Drawing read» fijo)",
    "_niv, _txt = plan_data.aviso_lectura(_plano)" in PU_SRC
    and 'st.success(t(":material/check_circle: Drawing read — it feeds your **5 technical tools**:"))' not in PU_SRC)
chk("obra nueva: un plano sin nada no deja «datos del plano» vacíos",
    'if plan_data.calidad(_plano) != "nada":\n                        _okd, _msgd = plan_data.guardar(res, _plano)' in PU_SRC)     # v779 · y se mira si se guardó
_cp = _fn(PU_SRC, "_cargar_plano")
_cps = ast.unparse(_cp) if _cp else ""
chk("se extrajo `_cargar_plano` (no pasar en vacío)", len(_cps) > 500, len(_cps))
chk("actualizar el plano: solo se GUARDA si se leyó algo", re.search(
    r"if _cal != 'nada':\s+_okd, _msgd = plan_data\.guardar\(pid, res\)|if _cal != 'nada':\s+\(_okd, _msgd\) = plan_data\.guardar\(pid, res\)", _cps) is not None)
chk("…y los avisos van por `flash` (ningún `st.info`/`st.success` antes del `st.rerun()`)",
    "st.info(" not in _cps and "st.success(" not in _cps and "flash.error(" in _cps and "flash.aviso(" in _cps)

# ═════ A2 · el pedido que espera, en toda actividad abierta ═════
print("\n== A2 · el pedido que espera, junto a la actividad ==")
_es = _fn(PU_SRC, "_estado_section")
_ll = [n for n in ast.walk(_es) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_espera"] if _es else []
chk("`_espera` en la parada, la del día, la en curso y el próximo hito (4)", len(_ll) == 4, len(_ll))
_ess = ast.unparse(_es) if _es else ""
chk("…en la en curso, vaya tarde o no (fuera del `if x['tarde']`)",
    "_dueno(x) if x['tarde'] else '') + _espera(x)" in _ess, _ess[_ess.find("en_curso"):][:300])
from core import projects_ui as PU                                                 # noqa: E402
_ps = {"sched": {"activities": [{"nombre": "Set Up", "inicio": 0, "duracion": 3, "orden": 1},
                                {"nombre": "Landing Doors", "inicio": 10, "duracion": 5, "orden": 7}],
                 "total_dias": 20, "start_date": date(2026, 11, 2), "cal": None},
       "avances": [40, 0], "owners": ["", ""], "proj": {"ev": 10.0, "pv": 15.0}, "today_day": 2}
_d = PU._diagnostico(_ps)
chk("el próximo hito lleva su nº de Orden (para su pedido)", (_d.get("proximo") or {}).get("orden") == 7, _d.get("proximo"))

# ═════ A3 · la agenda abre el día de la persona ═════
print("\n== A3 · «Today's schedule» → el día de la persona en el tablero ==")
# ⚠️ v713 · la agenda de Home es ahora «Today's crew» del Home «Operations» (`operaciones_ui._equipo`): una píldora por
# persona y obra, que abre SU día en el tablero (la regla de A3, igual). Quien no tiene nada hoy sale con su nombre en
# «Free today», que abre el tablero en «Disponibilidad» (decidido con la maqueta del 30/11: antes, su ficha en Users).
from streamlit.testing.v1 import AppTest                                           # noqa: E402
_GUION = '''
import sys
sys.path.insert(0, r"C:\\Users\\diego\\P1\\survey_app")
import streamlit as st
from datetime import date
from core import operaciones_ui as HO, roster as R, auth, clock, projects as P
from core import timeclock as TC, credentials as CR, prestart as PS
from datetime import datetime
clock.today = lambda *a, **k: date(2026, 11, 25)
clock.now = lambda *a, **k: datetime(2026, 11, 25, 9, 30)
TC.open_now = lambda g: []
TC._cached_records = lambda: []
CR.expiring = lambda g, days=None: []
PS.hecho_hoy = lambda pid, grupo="": False
R.get_semana = lambda g, l: {}
R.trabajos_idx = lambda g: {}
R.celda_items = lambda sem, u, d: ([{"asig": "PRJ-1", "ini": "", "fin": ""}] if u == "con" else [])
R.celda = lambda sem, u, d: {}
R.etiqueta_de = lambda a, tidx: "Obra 1"
R.color_de = lambda a, tidx: "#2e6da4"
R.proyecto_de = lambda a, tidx: "PRJ-1"
auth.list_users = lambda g=None: [{"User": "con", "Name": "Con Trabajo", "Role": "field"},
                                  {"User": "sin", "Name": "Sin Trabajo", "Role": "field"}]
P.list_projects = lambda *a, **k: [{"ID": "PRJ-1", "Name": "Obra 1"}]
from core import projects_ui as PU
PU._ir_a = lambda s, sub=None: st.session_state.__setitem__("_nav_visto", (s, sub))
HO._equipo("G", HO.equipo_hoy("G"), [])
'''
_at = AppTest.from_string(_GUION, default_timeout=60).run()
chk("el guion pinta la agenda sin errores", not _at.exception, [e.value for e in _at.exception][:2])
_b0 = [b for b in _at.button if b.key == "opsw_p_0_0"]
_b1 = [b for b in _at.button if b.key == "opsw_l_0"]
chk("dos personas en la cuadrilla de hoy: una en obra y una libre (no pasar en vacío)", bool(_b0) and bool(_b1),
    [b.key for b in _at.button])
if _b0:
    _b0[0].click().run()
    ss = _at.session_state
    chk("con trabajo hoy → Planning → Panel", ss["_nav_visto"] == ("planificacion", "🎛 Panel"),
        ss["_nav_visto"] if "_nav_visto" in ss else None)
    from core import roster as _R                                                  # noqa: E402
    _esperado = {"u": "con", "d": _R.DIAS_TODOS[date(2026, 11, 25).weekday()], "wk": "2026-11-23"}
    chk("…con SU día abierto (persona, día y semana)",
        "_dia_abierto" in ss and ss["_dia_abierto"] == _esperado,
        ss["_dia_abierto"] if "_dia_abierto" in ss else None)
    chk("…en la vista Week, en esa semana, y bajando hasta él",
        ss["cpxseg_vista"] == "📋 Tablero" and ss["ros_lunes"] == "2026-11-23" and ss["_ros_dia_bajar"] is True)
if _b1:
    _at2 = AppTest.from_string(_GUION, default_timeout=60).run()
    [b for b in _at2.button if b.key == "opsw_l_0"][0].click().run()
    ss2 = _at2.session_state
    # v725 · la vista «Free» se fue (D1 del usuario): los huecos se ven en la SEMANA, que es a donde lleva ahora
    chk("sin nada hoy → «Free today», que abre la semana del tablero (v713; v725, sin la vista «Free»)",
        ss2["_nav_visto"] == ("planificacion", "🎛 Panel") and ss2["cpxseg_vista"] == "📋 Tablero"
        and "_dia_abierto" not in ss2 and str(_b1[0].label) == "Sin Trabajo")
RU_SRC = _fuente("core/roster_ui.py")
chk("el día abierto vive en un bloque con clave que baja hasta sí (`_bajar_a` DENTRO del bloque)",
    'with st.container(key="ros_dia_abierto"):\n                _PU._bajar_a("ros_dia_abierto", "_ros_dia_bajar")'
    in RU_SRC)

# ═════ A4 · el nombre accesible de los pines ═════
print("\n== A4 · cada pin lleva el nombre de su obra ==")
HO_SRC, RO_SRC = _fuente("core/operaciones_ui.py"), _fuente("core/route_ui.py")   # v713 · el mapa del Home «Operations»
chk("Home: `title=` con el nombre de la obra", 'tooltip=_tip, title=p["nombre"]' in HO_SRC)
chk("Ruta del día: `title=` con su etiqueta", 'title=str(mk.get("label", "") or "")' in RO_SRC)
import folium                                                                      # noqa: E402
_m = folium.Map(location=[-33.8, 151.2])
folium.Marker([-33.8, 151.2], tooltip="Obra", title="Bondi Junction Tower — Lift 2").add_to(_m)
chk("…y folium lo pasa a Leaflet como opción del marcador", '"title": "Bondi Junction Tower' in
    _m.get_root().render().replace("\\u2014", "—"))

# ═════ A5 · certificar con la hoja de AHORA ═════
print("\n== A5 · certificar y liberar con lecturas frescas ==")
from core import claims as CL, invoices as INV                                     # noqa: E402
_traza = []
_r = [_sustituir(CL, _invalidate=lambda: _traza.append("claims"), _ws=lambda h, c: object(),
                 calcular=lambda *a, **k: (_traza.append("calcular"), {"hay_contrato": False})[1],
                 puede_liberar=lambda *a, **k: (_traza.append("puede"), (False, "no"))[1]),
      _sustituir(INV, _invalidate=lambda: _traza.append("facturas"))]
try:
    CL.crear_reclamacion("PRJ-X", "G")
    chk("certificar: tira las cachés (certificaciones y facturas) ANTES de calcular",
        _traza[:3] == ["claims", "facturas", "calcular"], _traza)
    _traza.clear()
    CL.crear_liberacion("PRJ-X", "G")
    chk("liberar la retención: igual, antes de mirar lo retenido", _traza[:3] == ["claims", "facturas", "puede"], _traza)
finally:
    for _x in _r:
        _x()
_traza.clear()
_r = [_sustituir(CL, _invalidate=lambda: _traza.append("claims"), _ws=lambda h, c: object(),
                 _fila=lambda w, h, vid: (2, {"Status": CL.APROBADA, "Group": "G"}))]
try:
    _ok, _msg = CL.decidir_variacion("VAR-1", True, "u", "G")
    chk("«already decided» tira la caché (la pantalla la creía «Proposed»)",
        (not _ok) and "already decided" in _msg and _traza == ["claims"], (_ok, _msg, _traza))
finally:
    for _x in _r:
        _x()
_cu = _fuente("core/claims_ui.py")
_blk = _cu[_cu.index('if a1.button(t("Approve")'):_cu.index("if editable:", _cu.index('if a1.button(t("Approve")'))]
chk("Approve / Reject repintan SIEMPRE (no solo si salió bien) y el aviso va por `flash`",
    _blk.count("st.rerun()") == 2 and "if ok:" not in _blk and "st.error" not in _blk, _blk[:400])

# ═════ B1 · el correo del Survey ═════
print("\n== B1 · «Calculate» dice que manda el correo interno ==")
from core import email_notify as EN                                                # noqa: E402
_r = _sustituir(EN, _secrets=lambda: ("a@b.c", "x", "o@b.c"))
chk("configurado() con los tres secretos", EN.configurado() is True)
_r()
_r = _sustituir(EN, _secrets=lambda: ("a@b.c", "", "o@b.c"))
chk("…y no sin la contraseña", EN.configurado() is False)
_r()
SV = _fuente("core/survey_ui.py")
_i = SV.index('key="btn_calc_datos"')
chk("bajo «Calculate and see the results», el aviso del correo (solo si está configurado)",
    "if _EN.configurado():" in SV[_i:_i + 900] and "emails the internal management report" in SV[_i:_i + 900])

# ═════ B2 · las cifras exactas de Costs ═════
print("\n== B2 · Costs: el importe exacto ==")
_h = PU._kpi_card("Purchases", "$120", exacto="Exact: $120.50")
chk("la tarjeta lleva el exacto al pasar por ella (`title`)", 'title="Exact: $120.50"' in _h, _h[:160])
chk("…y sin `exacto`, sin `title` (el resto de tarjetas no cambia)", "title=" not in PU._kpi_card("A", "1"))
chk("debajo, la cuenta exacta SOLO cuando lo redondeado no suma a la vista",
    # ⚠️ CADUCADO por v727 (a propósito): el coste de la obra suma también sus TRABAJOS, así que la cuenta lleva
    # los tres sumandos (y con trabajos, la frase los nombra)
    "if (int(f\"{cp['compras']:.0f}\") + int(f\"{cp['mano_obra']:.0f}\") + int(f\"{_trj:.0f}\")) != int(f\"{cp['total']:.0f}\"):" in PU_SRC
    and "Rounded to whole dollars. Exact: purchases {c} + labour {m} = {tot}." in PU_SRC
    and "Rounded to whole dollars. Exact: purchases {c} + labour {m} + jobs {j} = " in PU_SRC)
chk("…con los importes ESCAPADOS (`_T.dinero`: dos `$` en markdown son LaTeX)",
    # v727 · las DOS frases (con trabajos y sin ellos), cada una con sus importes escapados: contar, no `in`
    # (con `in`, romper una de las dos pasaba: la otra seguía casando)
    PU_SRC.count('c=_T.dinero(cp["compras"], 2), m=_T.dinero(cp["mano_obra"], 2),\n') == 2
    and 'j=_T.dinero(_trj, 2), tot=_T.dinero(cp["total"], 2)' in PU_SRC
    and PU_SRC.count('tot=_T.dinero(cp["total"], 2)))') == 2)
chk("la cuenta que dispara el aviso: 120.50 + 0.45 → «$120» + «$0» ≠ «$121»",
    (int(f"{120.50:.0f}") + int(f"{0.45:.0f}")) != int(f"{120.95:.0f}"))

print()
if FALLOS:
    print("HAY FALLOS: %d" % len(FALLOS))
    sys.exit(1)
print("TODO OK")
