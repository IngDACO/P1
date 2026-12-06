# -*- coding: utf-8 -*-
"""v716 · TRES CAMBIOS DEL HOME QUE PIDIÓ EL USUARIO (30/11/2026):

  1. «Finish» en vez de «Next step»: medido con las 16 obras activas de cliente1, «Next step» repetía otras cajas en 12
     (8 «should have started» = Needs you today; 4 hitos = Next 7 days). «Finish» es el fin del plan y, si la previsión
     es otra, «plan → previsto» (rojo si se va más tarde): lo único de la obra que no se veía. Lo siguiente del plan
     queda en la ayuda del nombre de la obra.
  2. «Today's crew» DESPLEGABLE (medía 542 px abierta): cerrada, su línea dice lo esencial y cuántas personas mirar.
  3. «el panel de Operations ocupa mucho espacio y casi no se ve el nombre del cliente»: una fila con el CLIENTE (21 px,
     marino) y la fecha | las seis cifras. Sin la palabra «Operations».
"""
import ast
import io
import os
import sys
from datetime import date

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


SRC = io.open(os.path.join(RAIZ, "core", "operaciones_ui.py"), encoding="utf-8").read()
ARB = ast.parse(SRC)


def funcion(nombre):
    n = next((n for n in ast.walk(ARB) if isinstance(n, ast.FunctionDef) and n.name == nombre), None)
    return ast.get_source_segment(SRC, n) if n else ""


from core import operaciones_ui as HO, theme as T                                     # noqa: E402

print("== 1 · «Finish» en vez de «Next step» ==")
_tb = funcion("_tabla_obras")
chk("la columna se llama «Finish» (y ya no se pinta «Next step»)", 't("Finish")' in _tb and 't("Next step")' not in _tb)
chk("…y pinta `_fin_html` (el `_sig_html` de antes ya no existe)", "_fin_html(f)" in _tb and "def _sig_html" not in SRC)
chk("la fecha prevista sale del MISMO plan que ya se lee (`ps[\"proj\"][\"fecha_cadena\"]`, la «Projected finish»)",
    '_prev = ((ps or {}).get("proj") or {}).get("fecha_cadena")' in funcion("obras") and '"prev": _prev' in funcion("obras"))
_f = {"fin": "2026-10-21", "prev": date(2027, 1, 5)}
_h = HO._fin_html(_f)
chk("⚠️ previsto más tarde que el plan: «21/10 → 05/01», la prevista en ROJO",
    "21/10 → <b style='color:%s'>05/01</b>" % HO.ROJO_TX in _h, _h)
chk("…con las dos fechas enteras al pasar el ratón", "Planned end 21/10/2026 · forecast 05/01/2027" in _h, _h)
_h = HO._fin_html({"fin": "2027-01-06", "prev": date(2027, 1, 6)})
chk("previsto = plan: UNA fecha («06/01»), sin flecha", ">06/01</div>" in _h and "→" not in _h, _h)
_h = HO._fin_html({"fin": "2027-01-06", "prev": date(2027, 1, 2)})
chk("previsto antes que el plan: la prevista en VERDE", "06/01 → <b style='color:%s'>02/01</b>" % HO.VERDE_TX in _h, _h)
_h = HO._fin_html({"fin": "", "prev": None})
chk("sin fechas: «—»", ">—</div>" in _h, _h)
_ord = HO.ordenar([{"fin": "2027-01-01", "prev": date(2027, 2, 1), "n": "A"},
                   {"fin": "2027-01-20", "prev": None, "n": "B"},
                   {"fin": "2026-12-01", "prev": date(2026, 12, 15), "n": "C"}], "fin")
chk("«By end date» ordena por la fecha que se VE (la prevista si la hay)", [x["n"] for x in _ord] == ["C", "B", "A"],
    [x["n"] for x in _ord])
chk("⚠️ lo siguiente del plan no se pierde: va en la ayuda del nombre de la obra",
    'help=t("{s} — open the project", s=f["sig"]["texto"])' in _tb)  # v727: en el Home la obra es «project»

print("\n== 2 · «Today's crew», desplegable ==")
_eq = funcion("_equipo")
chk("un desplegable CON clave (trampa 35) que sigue el convenio `exp_…` (v547)",
    'st.expander(f"**{_tit}** · {_res}", key="exp_ops_equipo")' in _eq)
chk("…cerrado al entrar (sin `expanded=True`)", "expanded=True" not in _eq)
chk("…y dentro, lo de siempre (`_equipo_dentro`)", "_equipo_dentro(grupo, eq, filas, c)" in _eq
    and "def _equipo_dentro(grupo, eq, filas, c=None):" in SRC)

from streamlit.testing.v1 import AppTest                                              # noqa: E402

GUION = r'''
import sys
sys.path.insert(0, r"%s")
import streamlit as st
from datetime import date, datetime
from core import operaciones_ui as HO, roster as R, auth, clock, projects as P, timeclock as TC, credentials as CR, prestart as PS
clock.today = lambda *a, **k: date(2026, 11, 25)
clock.now = lambda *a, **k: datetime(2026, 11, 25, 9, 30)
R.get_semana = lambda g, l: {}
R.trabajos_idx = lambda g: {}
CEL = {"u1": [{"asig": "P1", "ini": "", "fin": ""}, {"asig": "P2", "ini": "", "fin": ""}],
       "u2": [{"asig": "P1", "ini": "", "fin": ""}], "u3": []}
R.celda_items = lambda sem, u, d: [dict(x) for x in CEL.get(u, [])]
R.etiqueta_de = lambda a, tidx: a
R.color_de = lambda a, tidx: "#2e6da4"
R.proyecto_de = lambda a, tidx: a
auth.list_users = lambda *a, **k: [{"User": "u1", "Name": "Ana Uno", "Role": "field"},
                                   {"User": "u2", "Name": "Beto Dos", "Role": "field"},
                                   {"User": "u3", "Name": "Ceci Tres", "Role": "field"}]
P.list_projects = lambda *a, **k: [{"ID": "P1", "Name": "Obra Uno"}, {"ID": "P2", "Name": "Obra Dos"}]
TC.open_now = lambda g: []
TC._cached_records = lambda: []
CR.expiring = lambda g, days=None: [{"usuario": "u2", "tipo": "White Card", "dias": -2, "estado": "vencida"}]
PS.hecho_hoy = lambda pid, grupo="": False
HO._equipo("G", HO.equipo_hoy("G"), [])
''' % RAIZ
at = AppTest.from_string(GUION, default_timeout=60).run()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:2])
_ex = [e for e in at.expander if "Today's crew" in str(e.label)]
_lab = str(_ex[0].label) if _ex else ""
chk("UN desplegable «Today's crew»", len(_ex) == 1, [str(e.label) for e in at.expander])
# ⚠️ CADUCADO por v727 (a propósito): «on jobs» decía obras; ahora «assigned» (asignados hoy)
chk("⚠️ cerrado, su línea dice lo esencial: «2 assigned · 0 clocked in now · 1 free»",
    "2 assigned · 0 clocked in now · 1 free" in _lab, _lab)
chk("…y cuántas PERSONAS mirar (Ana, dos obras el día entero; Beto, credencial vencida: 2, no 3 píldoras)",
    "2 to check" in _lab, _lab)
chk("dentro, las personas de siempre (que se pulsan)", len([b for b in at.button if str(b.key).startswith("opsw_p_")]) == 3,
    [b.key for b in at.button])

print("\n== 3 · El cliente, visible, y la cabecera en una fila con las cifras ==")
_cb = funcion("_cabecera")
chk("⚠️ el NOMBRE DEL CLIENTE es el título (`auth_ui._empresa`), sin la palabra «Operations»",
    "<div class='tit'>" in _cb and "auth_ui._empresa(grupo)" in _cb and "Operations" not in _cb.split('"""')[-1])
chk("…a 21 px y en marino (era gris a 14 px)", ".ops-head .tit{font-size:%dpx;font-weight:800;color:%s;" % (T.FS_H3, T.MARINO)
    in HO._CSS, HO._CSS[:300])
chk("⚠️ en UNA fila con las cifras (la cabecera y `_cifras` en el mismo contenedor, dos columnas)",
    'with st.container(key="ops_top"):' in _cb and "st.columns([1.3, 6]" in _cb and "_cifras(grupo, eq)" in _cb)
_rd = funcion("render")
chk("`render` pide la cabecera con las cifras una vez (y solo la cabecera si no hay hoja)",
    _rd.count("_cabecera(grupo, eq)") == 1 and "_cifras(" not in _rd, _rd[:400])

print()
print("%d comprobaciones OK" % N_OK)
if FALLOS:
    print("HAY FALLOS: %d" % len(FALLOS))
    sys.exit(1)
print("TODO OK")
