# -*- coding: utf-8 -*-
"""v766 · informes de Codex del 21/12 (6ª de v761–v769): nóminas, horas y previsión (A12) y la regla del 10 % en todas
partes (D5 = a).

D5   `expenses.publica_prevision`: la cifra de cierre, desde el 10 % de avance o con lo gastado ya por encima del
     presupuesto; la aplican `cost_projection` (la ficha y el asistente) y `group_expenses` (la cartera de Expenses y el
     Home), con `prematuro` (AS12/AS18/ASL04).
A12  «% used» de Expenses = lo gastado por las obras CON presupuesto (ASL02); el titular de la ficha con lo gastado ya
     por encima, sin tolerancia (ASL05); el filtro «Paid» de Payroll no acusa a quien tiene su colilla sin pagar (AT12);
     el pago tardío recorta la ausencia del mismo día (ATL03), con el % guardado o el del lote, solo PAYG y
     Superannuation (ATL04/ATL05) y el PDF con el ID en el nombre; el editor de conceptos conserva `origen`, `pct` y
     `horas` (ADL03); la conciliación cuenta los demás devengos y va con las horas exactas (ADL04); Horas marca DÍA A
     DÍA la obra sin jornada (AYL04); y el dinero de las horas EXACTAS en la obra, Horas y la nómina (AYL05).

Sin red ni escrituras: sustitutos guardados al principio y devueltos al acabar (trampa 48).
"""
import ast
import io
import json
import os
import sys
import tokenize
from datetime import datetime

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
    return open(os.path.join(RAIZ, rel), encoding="utf-8").read()


def sin_comentarios(src):
    """El código sin comentarios ni docstrings (trampa 2: un comentario mío no es uso)."""
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            continue
        out.append(tok.string if tok.type != tokenize.STRING or not tok.string.startswith(('"""', "'''")) else '""')
    return " ".join(out)


def funcion(src, nombre):
    return next((n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == nombre), None)


def seg(src, nombre):
    n = funcion(src, nombre)
    return ast.get_source_segment(src, n) if n else ""


import streamlit                                                               # noqa: E402,F401
from streamlit.testing.v1 import AppTest                                      # noqa: E402
from core import expenses as E, projects as P, payroll as PR, finance as F     # noqa: E402
from core import timeclock as TC, ausencias as AU, auth, orders as O          # noqa: E402

_G = {}


def guarda(mod, *nombres):
    for n in nombres:
        _G[(mod, n)] = getattr(mod, n)


def devuelve():
    for (mod, n), f in _G.items():
        setattr(mod, n, f)


guarda(E, "project_cost", "costo_al_terminar", "desglose_cotizado", "_records", "group_expenses", "is_configured")
guarda(P, "get_project", "list_projects", "es_trabajo", "es_interno", "_fichajes_visibles")
guarda(PR, "_ws", "get_nomina", "_find_row", "_invalidate", "list_nominas", "_max_num")
guarda(TC, "_cached_records", "mapa_nombres", "_ids_internos", "_nombre_actual", "jornada_y_proyecto",
       "horas_por_usuario_rango")
guarda(TC.clock, "now")
guarda(AU, "horas_pagadas_grupo")
guarda(auth, "rate_map", "claves_conocidas", "group_num_setting")
guarda(O, "comprometido_por_proyecto")
# lo que sustituyen los guiones de AppTest, que corren en ESTE proceso (trampa 48)
from core import payroll_ui as _NU                       # noqa: E402
guarda(E, "labor_breakdown")
guarda(TC, "group_hours", "is_configured")
guarda(auth, "list_users")
guarda(P, "list_locations")
guarda(PR, "saldar_horas", "horas_sin_pagar")
guarda(_NU, "_creado_por")
# `_margen_section` ya no existe en projects_ui: el guion lo pone y `devuelve` no lo toca


class _W:
    def __init__(self):
        self.escrito, self.anadido = [], []

    def batch_update(self, rangos, **k):
        self.escrito.append(rangos)

    def append_rows(self, filas, **k):
        self.anadido.extend(filas)


def _escritos(w):
    """{nombre de columna: valor} de la ÚLTIMA escritura de una colilla."""
    _inv = {PR._col_letter(i) + "2": h for h, i in PR._NCOL.items()}
    return {_inv.get(x["range"], x["range"]): x["values"][0][0] for x in (w.escrito[-1] if w.escrito else [])}


try:
    # ══ D5 · la regla del 10 % ════════════════════════════════════════════════════════════════════════
    print("D5 · `publica_prevision`, una regla")
    chk("al 5 % con lo gastado bajo el presupuesto: NO se publica", E.publica_prevision(5, 100, 1000) is False)
    chk("al 10 %: sí", E.publica_prevision(10, 100, 1000) is True)
    chk("al 5 % con lo gastado YA por encima del presupuesto: sí (es un hecho)", E.publica_prevision(5, 1100, 1000))
    chk("al 5 % sin presupuesto: no", E.publica_prevision(5, 100, 0) is False)
    _pu = fuente("core/projects_ui.py")
    _am = [n for n in ast.walk(ast.parse(_pu)) if isinstance(n, ast.Assign) and any(
        isinstance(x, ast.Name) and x.id == "AVANCE_MIN_PROYECCION" for x in n.targets)]
    chk("el umbral de la ficha es el de `expenses` (10)", len(_am) == 1 and isinstance(_am[0].value, ast.Constant)
        and _am[0].value.value == E.AVANCE_MIN_PROYECCION == 10, [ast.dump(x.value) for x in _am])

    _C = {}
    E.project_cost = lambda pid, grupo, comprometido=0.0: dict(_C[pid])
    E.costo_al_terminar = lambda c, av, d: {"proyectado": (round(c["total"] * 100 / av, 2) if av > 0 else None),
                                            "metodo": "ritmo"}
    E.desglose_cotizado = lambda pid: {}
    _PR = {}
    P.get_project = lambda pid: dict(_PR.get(pid, {}))

    def _cost(pid, av, total, pres):
        _C[pid] = {"total": float(total), "presupuesto": float(pres), "compras": 0.0, "mano_obra": float(total),
                   "pct": (100 * total / pres if pres else 0), "over": bool(pres and total > pres),
                   "comprometido": 0.0, "total_comp": float(total), "over_comp": False}
        _PR[pid] = {"ID": pid, "Name": pid, "Progress": str(av)}

    _cost("P5", 5, 85, 1000)
    cp = E.cost_projection("P5", "G")
    chk("AS12/ASL04 · `cost_projection` al 5 %: sin cifra de cierre y `prematuro`",
        cp["prematuro"] is True and cp["proyectado"] is None and cp["desvio"] is None, cp)
    chk("…y el coste por punto sigue (lo usa el asistente)", cp["por_punto"] == 17.0, cp.get("por_punto"))
    _cost("P10", 10, 85, 1000)
    cp = E.cost_projection("P10", "G")
    chk("…al 10 %: la de siempre (850)", cp["prematuro"] is False and cp["proyectado"] == 850.0, cp)
    _cost("PX", 5, 1100, 1000)
    cp = E.cost_projection("PX", "G")
    chk("…al 5 % pero ya pasado del presupuesto: se publica (22,000)", cp["prematuro"] is False
        and cp["proyectado"] == 22000.0, cp)

    print("D5 · `group_expenses` (la cartera de Expenses y el Home)")
    P.list_projects = lambda grupo=None, incluir_archivados=False, incluir_internos=False, incluir_trabajos=False, **k: \
        [] if incluir_trabajos else [dict(_PR[x]) for x in ("P5", "P10", "PX")]
    P.es_trabajo = lambda p: False
    P.es_interno = lambda p: False
    E._records = lambda: []
    O.comprometido_por_proyecto = lambda g: {}
    ge = {f["id"]: f for f in E.group_expenses("G")["proyectos"]}
    chk("AS18 · al 5 %: «Forecast» vacío, `prematuro` y NO «at risk» (era $1,700 at risk)",
        ge["P5"]["proyectado"] is None and ge["P5"]["prematuro"] is True and ge["P5"]["over_proj"] is False, ge["P5"])
    chk("…al 10 %, la previsión", ge["P10"]["proyectado"] == 850.0 and ge["P10"]["prematuro"] is False, ge["P10"])
    chk("…ya pasada del presupuesto, se publica", ge["PX"]["proyectado"] == 22000.0 and ge["PX"]["over_proj"], ge["PX"])

    # ══ A12 · la ficha de costes (ASL05 y D5) ═════════════════════════════════════════════════════════
    print("A12 · ASL05: el titular de la ficha")
    COST = r'''
import streamlit as st
from core import projects_ui as PU, projects as P, expenses as E
_av, _tot, _pres = st.session_state["_AV"], st.session_state["_TOT"], st.session_state["_PRES"]
P.get_project = lambda pid: {"ID": pid, "Progress": str(_av), "Type": "Installation"}
P.es_interno = lambda prj: False
E.project_cost = lambda pid, g, comprometido=0.0: {"total": _tot, "presupuesto": _pres, "compras": 0.0,
                                                   "mano_obra": _tot, "pct": 0, "over": _tot > _pres}
E.costo_al_terminar = lambda c, av, d: {"proyectado": round(c["total"] * 100 / av, 2) if av else None, "metodo": "x"}
E.desglose_cotizado = lambda pid: {}
E.labor_breakdown = lambda pid, g: {"items": [], "horas": 0}
PU._margen_section = lambda *a, **k: None
try:
    PU._costos_section("PRJ-47", "G", {}, False, "k")       # `gastos` es el dict de `project_expenses`
except Exception as e:
    st.session_state["_ERR"] = repr(e)
'''

    def _ficha(av, tot, pres):
        a = AppTest.from_string(COST, default_timeout=60)
        a.session_state["_AV"], a.session_state["_TOT"], a.session_state["_PRES"] = av, tot, pres
        a.run()
        _e = a.session_state["_ERR"] if "_ERR" in a.session_state else ""
        return (" ".join(str(x.value) for x in list(a.info) + list(a.success) + list(a.error)),
                " ".join(str(x.value) for x in a.error), _e or [x.value for x in a.exception][:1])

    _t, _er, _x = _ficha(50, 1010.0, 1000.0)
    chk("1,010 gastados de 1,000 al 50 %: «$10.00 over budget already» en rojo, no «within the budget»",
        not _x and "over budget" in _er and "already" in _er and "$10.00" in _er.replace("\\$", "$")
        and "within the budget" not in _t, (_t[:300], _x))
    chk("…y al ritmo, lo que costará («At this rate it will cost $2,020»)",
        "At this rate it will cost" in _t and "2,020" in _t, _t[:300])
    _t, _er, _x = _ficha(5, 1010.0, 1000.0)
    chk("…al 5 % también (lo gastado es un hecho), sin «Too early»", not _x and "over budget" in _er
        and "Too early" not in _t, (_t[:300], _x))
    _t, _er, _x = _ficha(5, 85.0, 1000.0)
    chk("al 5 % bajo el presupuesto: «Too early to project the cost»", not _x and "Too early to project" in _t
        and "within the budget" not in _t, (_t[:300], _x))
    _t, _er, _x = _ficha(50, 400.0, 1000.0)
    chk("al 50 % con 400 de 1,000: «within the budget» (la de siempre)", not _x and "within the budget" in _t, _t[:300])
    _sc = sin_comentarios(seg(_pu, "_costos_section"))
    chk("la ficha lee la marca de `cost_projection` (la regla, en UN sitio)", 'cp . get ( "prematuro" )' in _sc
        and "AVANCE_MIN_PROYECCION and not" not in _sc, "")

    # ══ A12 · Expenses: «% used» y el «—» de Forecast (ASL02) ══════════════════════════════════════════
    print("A12 · ASL02: «% used» de Expenses")
    E.is_configured = lambda: True
    _GE = {"proyectos": [
        {"id": "PA", "nombre": "Obra A", "compras": 0.0, "mano_obra": 800.0, "total": 800.0, "presupuesto": 1000.0,
         "pct": 80.0, "over": False, "comprometido": 0.0, "total_comp": 800.0, "over_comp": False, "avance": 50.0,
         "proyectado": 1600.0, "prematuro": False, "interno": False, "trabajo": False, "trabajos": 0.0,
         "trabajos_mo": 0.0, "trabajos_compras": 0.0, "over_proj": True},
        {"id": "PB", "nombre": "Obra B", "compras": 0.0, "mano_obra": 500.0, "total": 500.0, "presupuesto": 0.0,
         "pct": 0.0, "over": False, "comprometido": 0.0, "total_comp": 500.0, "over_comp": False, "avance": 50.0,
         "proyectado": 1000.0, "prematuro": False, "interno": False, "trabajo": False, "trabajos": 0.0,
         "trabajos_mo": 0.0, "trabajos_compras": 0.0, "over_proj": False},
        {"id": "PC", "nombre": "Obra C", "compras": 0.0, "mano_obra": 100.0, "total": 100.0, "presupuesto": 1000.0,
         "pct": 10.0, "over": False, "comprometido": 0.0, "total_comp": 100.0, "over_comp": False, "avance": 5.0,
         "proyectado": None, "prematuro": True, "interno": False, "trabajo": False, "trabajos": 0.0,
         "trabajos_mo": 0.0, "trabajos_compras": 0.0, "over_proj": False}],
        "por_categoria": {"Materials": 300.0}, "huerfanos": {"n": 1, "total": 300.0}, "compras_grupo": 300.0}
    E.group_expenses = lambda g: json.loads(json.dumps(_GE))
    P.get_project = lambda pid: {"ID": pid, "Name": pid}
    GE = r'''
import streamlit as st
from core import botones as _b
_b.instalar()
st.session_state.setdefault("auth", {"usuario": "ofi", "nombre": "Ofi", "rol": "administrator", "grupo": "G"})
from core import projects_ui as PU
try:
    PU.render_group_expenses("G")
except Exception as e:
    st.session_state["_ERR"] = repr(e)
_b.fin_de_pasada()
'''
    a = AppTest.from_string(GE, default_timeout=120)
    a.run()
    _e = (a.session_state["_ERR"] if "_ERR" in a.session_state else "") or [x.value for x in a.exception][:1]
    _kp = {b.key: str(b.label) for b in a.button if str(b.key).startswith("cpxkpi_")}
    _pct = next((v for k, v in _kp.items() if k.endswith("_pct")), "")
    chk("«% used» = (800 + 100) / 2,000 = 45 % (con los 500 sin presupuesto y los 300 sin obra, salía 85 %)",
        not _e and "45%" in _pct and "85%" not in _pct, (_pct, _e, list(_kp)[:8]))
    _cap = " ".join(str(x.value) for x in a.caption)
    chk("…y el «—» de Forecast con algo de avance se explica (la regla de la ficha)",
        "is not projected yet" in _cap and "10%" in _cap, _cap[:400])
    chk("(la red: `pct_grupo` sale de `tot_con_pres`, no de `tot`)",
        "pct_grupo = ( 100.0 * tot_con_pres / tot_pres )" in sin_comentarios(seg(_pu, "render_group_expenses")), "")

    # ══ A12 · Horas: día a día (AYL04) y las horas exactas (AYL05) ═══════════════════════════════════
    print("A12 · AYL04: un día con obra y sin jornada, aunque el periodo cuadre")
    _ahora = datetime(2026, 12, 22, 18, 0, 0)
    TC.clock.now = lambda *a, **k: _ahora
    TC.mapa_nombres = lambda g="": {}
    TC._ids_internos = lambda g: set()
    TC._nombre_actual = lambda pid, n: n or pid
    auth.rate_map = lambda g: {"u1": 48.0, "u2": 48.0}
    guarda(auth, "tarifas")
    from dobles_nomina import tarifas as _tt
    auth.tarifas = _tt(auth)                                  # v774
    auth.claves_conocidas = lambda: set()

    def _f(ci, co, tipo, u="u1", pid="", horas=""):
        return {"Group": "G", "User": u, "Name": u.upper(), "Type": tipo, "Clock In": ci, "Clock Out": co,
                "Status": "CERRADO", "Hours": horas, "ProjectID": pid, "Project": pid}
    _REG = [_f("2026-12-21 08:00:00", "2026-12-21 12:00:00", "general"),
            _f("2026-12-22 08:00:00", "2026-12-22 11:00:00", "project", pid="PRJ-1"),
            _f("2026-12-22 07:00:00", "2026-12-22 15:00:00", "general", u="u2"),
            _f("2026-12-22 08:00:00", "2026-12-22 12:00:00", "project", u="u2", pid="PRJ-1")]
    TC._cached_records = lambda: [dict(r) for r in _REG]
    gh = {d["usuario"]: d for d in TC.group_hours("G", days=7)}
    chk("«Last 7 days»: 4 h de jornada ayer y 3 h de obra hoy sin jornada → INDETERMINADO (antes «1 h unallocated»)",
        gh["u1"]["sin_asignar_indet"] is True and gh["u1"]["dias_indet"] == ["2026-12-22"]
        and gh["u1"]["exceso_obra"] == 3.0, gh["u1"])
    chk("…quien tiene obra DENTRO de su jornada, no", gh["u2"]["sin_asignar_indet"] is False
        and gh["u2"]["dias_indet"] == [], gh["u2"])
    gh1 = {d["usuario"]: d for d in TC.group_hours("G", days=1)}
    chk("…«Today» lo marcaba ya (y lo sigue marcando)", gh1["u1"]["sin_asignar_indet"] is True, gh1["u1"])
    _sh = sin_comentarios(seg(_pu, "render_group_hours"))
    chk("Horas dice el exceso (`exceso_obra`) y los días (`dias_indet`), no `tot_proy - tot_jorn`",
        "exceso_obra" in _sh and "dias_indet" in _sh and "tot_proy - tot_jorn" not in _sh, "")

    HR = r'''
import streamlit as st
from core import projects_ui as PU, timeclock, projects as P, auth as _AU
st.session_state["auth"] = {"rol": "administrator", "usuario": "adm", "nombre": "Adm", "grupo": "G"}
_D = [{"usuario": "ana", "nombre": "Ana", "general": 4.0, "proyecto": 3.0, "interno": 0.0, "sin_asignar": 1.0,
       "sin_asignar_indet": True, "dias_indet": ["2026-12-22"], "exceso_obra": 3.0, "tarifa": 48.0, "existe": True,
       "costo": 144.0, "costo_interno": 0.0, "por_proyecto_id": {"PRJ-1": 3.0}, "nombres_proyecto": {"PRJ-1": "Torre"}},
      {"usuario": "bob", "nombre": "Bob", "general": 8.0, "proyecto": 6.0, "interno": 0.0, "sin_asignar": 2.0,
       "sin_asignar_indet": False, "dias_indet": [], "exceso_obra": 0.0, "tarifa": 48.0, "existe": True,
       "costo": 288.0, "costo_interno": 0.0, "por_proyecto_id": {"PRJ-1": 6.0}, "nombres_proyecto": {"PRJ-1": "Torre"}}]
timeclock.is_configured = lambda: True
timeclock.group_hours = lambda g, days=None: [dict(d) for d in _D]
_AU.list_users = lambda grupo=None, **k: [{"User": "ana", "Role": "field"}, {"User": "bob", "Role": "field"}]
P.list_locations = lambda g=None, incluir_cerradas=False: []
from core import flash
flash.mostrar()
PU.render_group_hours("G")
'''
    a = AppTest.from_string(HR, default_timeout=90)
    a.run()
    _er = " ".join(str(e.value) for e in a.error)
    chk("la pantalla: «+3.00 h» y «Ana — 22/12» (el periodo daba −1 h: 3 de obra y 4 de jornada)",
        not a.exception and "**+3.00 h**" in _er and "(Ana — 22/12)" in _er and "Bob" not in _er,
        ([x.value for x in a.exception][:1], _er[:300]))

    print("A12 · AYL05: las horas EXACTAS en la obra, Horas y la nómina")
    _cruza = _f("2026-12-20 22:42:00", "2026-12-21 06:13:00", "project", pid="PRJ-1", horas="7.52")
    _undia = _f("2026-12-21 08:00:00", "2026-12-21 15:31:00", "project", pid="PRJ-1", horas="7.52")
    _x = 451 / 60
    chk("`horas_fila`: 22:42 → 06:13 = 451 min exactos (no las 7.52 guardadas)", abs(TC.horas_fila(_cruza) - _x) < 1e-9,
        TC.horas_fila(_cruza))
    chk("…y una fila de UN día también (antes daba sus `Hours`: 7.52)", abs(TC.horas_fila(_undia) - _x) < 1e-9,
        TC.horas_fila(_undia))
    chk("…con lo que 451 min a 48 $/h son $360.80 en todas partes (eran 360.96 en la obra y la nómina)",
        round(TC.horas_fila(_undia) * 48, 2) == 360.80)
    # v781 · `expenses._horas_de` se quitó (desde v774 no la llamaba nadie): se mira el coste de VERDAD, `labor_breakdown`
    _lb = sin_comentarios(seg(fuente("core/expenses.py"), "labor_breakdown"))
    chk("el coste de la obra (`expenses.labor_breakdown`) usa esas: de las marcas, no de las `Hours` guardadas",
        "timeclock . _row_segmentos ( r )" in _lb and '"Hours"' not in _lb, _lb[-300:])
    _ab = dict(_undia, Status="ABIERTO", **{"Clock Out": ""})
    chk("`horas_fila(abiertas=False)` de una ABIERTA = 0 (como sus `Hours` vacías)",
        TC.horas_fila(_ab, abiertas=False) == 0.0)
    P._fichajes_visibles = lambda g=None: [dict(_undia), dict(_cruza)]
    chk("las horas de la obra (`projects.project_hours`) también: 2 × 451 min = 15.03 (antes 15.04)",
        P.project_hours("PRJ-1", "G", pid="PRJ-1") == round(2 * _x, 2), P.project_hours("PRJ-1", "G", pid="PRJ-1"))
    _pj = sin_comentarios(seg(fuente("core/projects.py"), "project_hours_bulk"))
    chk("…y `project_hours_bulk` (la cartera)", "timeclock . horas_fila ( r , abiertas = False )" in _pj
        and '"Hours"' not in _pj, "")
    _jorn = _f("2026-12-21 08:00:00", "2026-12-21 15:31:00", "general", horas="7.52")   # la nómina paga la JORNADA
    TC._cached_records = lambda: [dict(_jorn)]
    _rg = TC.horas_por_usuario_rango("G", "2026-12-21", "2026-12-21", solo_cerradas=True)
    chk("`horas_por_usuario_rango` da `exactas` (para el dinero) y `horas` a 2 decimales (para leer)",
        abs(_rg["u1"]["exactas"] - _x) < 1e-9 and _rg["u1"]["horas"] == 7.52, _rg)
    _g = sin_comentarios(seg(fuente("core/payroll.py"), "generar"))
    chk("`generar`: la base de las exactas y `Hours` con 4 decimales", "_exactas , base = info [" in _g          # v774 · la cuenta, en `calculo`
        and "exactas = True )" in sin_comentarios(seg(fuente("core/payroll.py"), "calculo")) and "str ( round ( _exactas , 4 ) )" in _g, "")
    chk("…y guarda el % en el PAYG y el Superannuation, y las horas en la ausencia",
        '"pct" : float ( ret_pct )' in _g and '"pct" : float ( super_pct )' in _g and '"horas" : _ah' in _g, "")
    TC.jornada_y_proyecto = _G[(TC, "jornada_y_proyecto")]
    TC._cached_records = lambda: [dict(_undia), _f("2026-12-21 07:50:00", "2026-12-21 15:40:00", "general")]
    _jp = TC.jornada_y_proyecto("G", None, None, exactas=True)
    chk("`jornada_y_proyecto(exactas=True)` no redondea", abs(_jp["u1"]["proyecto"] - _x) < 1e-9, _jp)
    chk("…y sin él, como siempre (2 decimales)", TC.jornada_y_proyecto("G")["u1"]["proyecto"] == 7.52)
    # v774 · al día (GAS-05): el dinero sale de aquí (`importes`), hora a hora y sin redondear las horas
    _im = TC.jornada_y_proyecto("G", None, None, exactas=True, tarifas=auth.tarifas("G"))["u1"]["importes"]["proyecto"]
    chk("…y su dinero es el de las horas EXACTAS (7.5167 h × 48)", abs(_im - _x * 48.0) < 1e-6, (_im, _x * 48.0))

    # ══ A12 · nóminas ═══════════════════════════════════════════════════════════════════════════════════
    print("A12 · ATL03: el pago tardío recorta la ausencia del mismo día")
    auth.group_num_setting = lambda g, k, d=None: {"DefaultSuper": 11.5, "DefaultWithholding": 0.0}.get(k, d)
    _w = _W()
    PR._ws = lambda: (_w, None)
    PR._find_row = lambda w, nid: 2
    PR._invalidate = lambda: None
    PR._max_num = lambda: 40
    _NOM = {}
    PR.get_nomina = lambda nid: json.loads(json.dumps(_NOM[nid]))
    PR.list_nominas = lambda grupo=None, usuario=None, incluir_anuladas=False: [json.loads(json.dumps(x))
                                                                                for x in _NOM.values()]

    def _nom(nid, hours, base, con, status="emitida", tarifa=50, created="2026-12-15 09:00:00", note=""):
        _NOM[nid] = {"ID": nid, "Group": "G", "User": "u1", "Name": "U1", "PeriodFrom": "2026-12-08",
                     "PeriodTo": "2026-12-14", "Hours": str(hours), "HourlyRate": str(tarifa), "Base": str(base),
                     "ConceptsJSON": json.dumps(con), "Net": "0", "PaymentDate": "", "Status": status, "Note": note,
                     "CreatedBy": "adm", "Created": created}

    _AUS = [{"concepto": "Annual leave — 8 h", "tipo": "devengo", "monto": 400.0, "origen": "ausencia", "horas": 8},
            {"concepto": "Income tax withheld (PAYG)", "tipo": "deduccion", "monto": 40.0, "pct": 10.0},
            {"concepto": "Superannuation", "tipo": "aporte", "monto": 48.0, "pct": 12.0}]
    _nom("NOM-1", 0, 0, _AUS)
    TC.horas_por_usuario_rango = lambda g, d, h, solo_cerradas=False: {"u1": {"nombre": "U1", "horas": 3.0,
                                                                              "exactas": 3.0}}
    AU.horas_pagadas_grupo = lambda g, d, h: {"u1": {"horas": 5.0}}
    hsp = PR.horas_sin_pagar("G")
    chk("`horas_sin_pagar`: +3 h trabajadas y −3 h de la ausencia (un día vale una jornada)",
        len(hsp) == 1 and hsp[0]["dif"] == 3.0 and hsp[0]["aus_dif"] == -3.0 and hsp[0]["aus_en"] == 8.0, hsp)
    ok, msg = PR.saldar_horas("NOM-1", 3.0, "adm", aus_horas=-3.0)
    _r = _escritos(_w)
    _c = json.loads(_r.get("ConceptsJSON", "[]"))
    _a = next((c for c in _c if c.get("origen") == "ausencia"), {})
    chk("SIN pagar: 3 h a la colilla y la ausencia baja a 5 h (250): bruto 400, no 550",
        ok and _r.get("Hours") == "3.0" and _r.get("Base") == "150.0" and _a.get("monto") == 250.0
        and _a.get("horas") == 5.0 and _a.get("concepto") == "Annual leave — 5 h", (ok, msg, _r))
    chk("…retención 40 y super 48 (su % guardado) y neto 360", _r.get("Net") == "360.0"
        and [c["monto"] for c in _c if PR.es_retencion(c)] == [40.0]
        and [c["monto"] for c in _c if PR.es_super(c)] == [48.0], _c)
    chk("…y el mensaje lo dice, con el % usado", "less of paid absence" in msg and "super 12% · withholding 10%" in msg,
        msg)
    _nom("NOM-1", 0, 0, _AUS, status="pagada")
    _w.anadido.clear()
    ok, msg = PR.saldar_horas("NOM-1", 3.0, "adm", aus_horas=-3.0)
    _fa = dict(zip(PR.NOMINAS_HEADERS, _w.anadido[0])) if _w.anadido else {}
    _ca = json.loads(_fa.get("ConceptsJSON", "[]"))
    chk("PAGADA: un ajuste con +3 h y la ausencia −3 h: neto $0.00 (antes, 150 más)",
        ok and _fa.get("Hours") == "3.0" and _fa.get("Base") == "150.0" and _fa.get("Net") == "0.0"
        # v774 · al día (GAS-08): y su PAYG y su super con su %, aunque hoy sean $0 (la hora que se le añada después los usa)
        and [(c["monto"], c.get("pct")) for c in _ca] == [(-150.0, None), (0.0, 10.0), (0.0, 12.0)] and _ca[0].get("origen") == "ausencia" and _ca[0].get("horas") == -3.0,
        (ok, msg, _fa))
    chk("…y el mensaje da el neto («net $0.00»)", "net $0.00" in msg, msg)

    print("A12 · ATL04: el % de una colilla de ANTES (sin `pct`)")
    _VIEJA = [{"concepto": "Income tax withheld (PAYG)", "tipo": "deduccion", "monto": 0.07},
              {"concepto": "Superannuation", "tipo": "aporte", "monto": 0.10}]
    _NOM.clear()
    _nom("NOM-2", 0.018, 0.90, _VIEJA, status="pagada")
    chk("sola, una de 0.90 con 0.07 de retención es ambigua (7.5 y 8 dan 0.07): el % redondo más cercano",
        PR._pcts(PR.get_nomina("NOM-2")) == (11.5, 8.0), PR._pcts(PR.get_nomina("NOM-2")))
    _nom("NOM-3", 8, 400, [{"concepto": "Income tax withheld (PAYG)", "tipo": "deduccion", "monto": 30.0},
                           {"concepto": "Superannuation", "tipo": "aporte", "monto": 46.0}], status="pagada")
    chk("con su LOTE (misma empresa, periodo y minuto): 7.5 % y 11.5 % (antes 7.78 %)",
        PR._pcts(PR.get_nomina("NOM-2")) == (11.5, 7.5), PR._pcts(PR.get_nomina("NOM-2")))
    _w.anadido.clear()
    ok, msg = PR.saldar_horas("NOM-2", 7.2, "adm")
    _fa = dict(zip(PR.NOMINAS_HEADERS, _w.anadido[0])) if _w.anadido else {}
    _ca = json.loads(_fa.get("ConceptsJSON", "[]"))
    chk("el ajuste de 360: retención 27 (no 28), super 41.40 y neto 333",
        ok and [c["monto"] for c in _ca if PR.es_retencion(c)] == [27.0]
        and [c["monto"] for c in _ca if PR.es_super(c)] == [41.4] and _fa.get("Net") == "333.0", (ok, msg, _ca))
    chk("…y guarda el % en sus conceptos", [c.get("pct") for c in _ca] == [7.5, 11.5], _ca)
    chk("(`_redondeo` es de mitad hacia arriba: 0.125 → 0.13)", PR._redondeo(0.125) == 0.13 and PR._redondeo(2.675) == 2.68)

    _NOM.clear()
    _nom("NOM-6", 0.018, 0.90, [{"concepto": "Income tax withheld (PAYG)", "tipo": "deduccion", "monto": 0.07,
                                 "pct": 7.5},
                                {"concepto": "Superannuation", "tipo": "aporte", "monto": 0.10, "pct": 11.5}])
    chk("una colilla de v766 (con `pct`): manda el guardado (7.5), no el deducido (8)",
        PR._pcts(PR.get_nomina("NOM-6")) == (11.5, 7.5), PR._pcts(PR.get_nomina("NOM-6")))
    _nom("NOM-7", 0, 0, [{"concepto": "Superannuation", "tipo": "aporte", "monto": 0.0, "pct": 12.0}])
    ok, msg = PR.saldar_horas("NOM-7", 2.9967, "adm")
    _r = _escritos(_w)
    chk("el pago tardío con las horas EXACTAS: 2.9967 h a 50 → `Hours` 2.9967 y base 149.83 (con 3.00 h, 150.00)",
        ok and _r.get("Hours") == "2.9967" and _r.get("Base") == str(round(2.9967 * 50, 2)), (ok, msg, _r))

    print("A12 · ATL03: el botón «Settle» pasa la ausencia y las horas exactas")
    SET = r'''
import streamlit as st
from core import payroll_ui as NU, payroll
payroll.horas_sin_pagar = lambda g: [{"nid": "NOM-1", "usuario": "u1", "nombre": "U1", "desde": "2026-12-08",
                                      "hasta": "2026-12-14", "en_colilla": 0.0, "ahora": 3.0, "dif": 3.0,
                                      "dif_exactas": 2.9967, "aus_dif": -3.0, "aus_en": 8.0, "pagada": False,
                                      "tarifa": 50.0}]

def _saldar(nid, horas, creado_por="", aus_horas=0.0, en_colilla=None):     # v768 · D3: y lo que vio
    st.session_state["_LLAMADA"] = {"nid": nid, "horas": horas, "aus": aus_horas}
    return True, "ok"
payroll.saldar_horas = _saldar
NU._creado_por = lambda: "adm"
NU._accion_pendiente()
NU.horas_sin_pagar_section("G", "t")
'''
    a = AppTest.from_string(SET, default_timeout=60)
    a.run()
    _cp = " ".join(str(x.value) for x in a.caption)
    chk("dice que la ausencia de esos días baja 3 h (de 8)", "goes down by **3.00 h**" in _cp and "8.00 h" in _cp,
        _cp[:300])
    _bt = next((b for b in a.button if str(b.key).startswith("t_saldar_NOM-1_")), None)
    if _bt is not None:
        _bt.click().run()
    _ll = a.session_state["_LLAMADA"] if "_LLAMADA" in a.session_state else {}
    chk("«Add +3.00 h» llama a `saldar_horas` con las horas EXACTAS (2.9967) y la ausencia (−3)",
        not a.exception and _ll == {"nid": "NOM-1", "horas": 2.9967, "aus": -3.0}, (_ll, [x.value for x in a.exception]))
    PR.saldar_horas, PR.horas_sin_pagar = _G[(PR, "saldar_horas")], _G[(PR, "horas_sin_pagar")]

    print("A12 · ATL05: un aporte FIJO no es parte del super")
    _NOM.clear()
    _nom("NOM-4", 8, 400, [{"concepto": "Income tax withheld (PAYG)", "tipo": "deduccion", "monto": 40.0},
                           {"concepto": "Superannuation", "tipo": "aporte", "monto": 48.0},
                           {"concepto": "Workers compensation", "tipo": "aporte", "monto": 25.0}])
    chk("`_pcts`: 12 % y 10 % (con el fijo de 25, el super salía 18.25 %)",
        PR._pcts(PR.get_nomina("NOM-4")) == (12.0, 10.0), PR._pcts(PR.get_nomina("NOM-4")))
    ok, msg = PR.saldar_horas("NOM-4", 2.0, "adm")
    _r = _escritos(_w)
    _c = json.loads(_r.get("ConceptsJSON", "[]"))
    _ap = {c["concepto"]: c["monto"] for c in _c if c["tipo"] == "aporte"}
    chk("+2 h: base 500, super 60, el fijo sigue en 25, retención 50 y neto 450 (coste 585)",
        ok and _r.get("Base") == "500.0" and _ap == {"Superannuation": 60.0, "Workers compensation": 25.0}
        and _r.get("Net") == "450.0", (ok, msg, _r))

    print("A12 · AT12: el filtro «Paid» y las colillas del periodo")
    _ru = sin_comentarios(seg(fuente("core/payroll_ui.py"), "render_nominas"))
    _arb = funcion(fuente("core/payroll_ui.py"), "render_nominas")
    _con = [n for n in ast.walk(_arb) if isinstance(n, ast.Assign) and any(
        isinstance(x, ast.Name) and x.id == "_con" for x in n.targets)]
    chk("`_con` (quién TIENE colilla en el periodo) sale de TODAS las del periodo, no de las del filtro",
        len(_con) == 1 and isinstance(_con[0].value, ast.SetComp)
        and isinstance(_con[0].value.generators[0].iter, ast.Name) and _con[0].value.generators[0].iter.id == "noms"
        and "PeriodFrom" in ast.dump(_con[0].value), [ast.dump(x.value)[:200] for x in _con])
    chk("(y el aviso sigue ahí)", "No payslip in this period despite having hours" in _ru, "")

    print("A12 · ADL03: el editor conserva `origen`, `pct` y `horas`")
    import pandas as pd
    _dt = seg(fuente("core/payroll_ui.py"), "_detalle")
    _i0 = _dt.find("        conceptos = []")
    _i1 = _dt.find("        ok, msg = payroll.update_conceptos(nid, conceptos)")
    _blk = "\n".join(x[8:] for x in _dt[_i0:_i1].splitlines())
    chk("(el bloque de guardar se encuentra)", _i0 > 0 and _i1 > _i0 and "origen" in _blk, (_i0, _i1))
    _cs = [{"concepto": "Annual leave — 8 h", "tipo": "devengo", "monto": 400.0, "origen": "ausencia", "horas": 8},
           {"concepto": "Income tax withheld (PAYG)", "tipo": "deduccion", "monto": 40.0, "pct": 10.0},
           {"concepto": "Superannuation", "tipo": "aporte", "monto": 48.0, "pct": 12.0}]
    _TL = {"devengo": "Earning", "deduccion": "Deduction", "aporte": "Employer contribution"}
    _ed = pd.DataFrame([{"Concepto": c["concepto"], "Type": _TL[c["tipo"]], "Monto": c["monto"]} for c in _cs])
    _ed.loc[1, "Monto"] = 45.0                                     # la retención, cambiada a mano
    _ed.loc[3] = {"Concepto": "Bonus", "Type": "Earning", "Monto": 50.0}    # una fila nueva
    _ns = {"_ed": _ed, "_cs": _cs, "_inv": {v: k for k, v in _TL.items()}, "_num": PR._num}
    exec(compile(_blk, "<guardar>", "exec"), _ns)
    _cc = _ns["conceptos"]
    chk("la ausencia guarda `origen` y `horas` (sin ellos, el pago tardío volvía a sumar sus horas)",
        _cc[0].get("origen") == "ausencia" and _cc[0].get("horas") == 8, _cc[0])
    chk("…la retención cambiada a mano pierde su `pct` (ya no es el suyo); el super lo conserva",
        "pct" not in _cc[1] and _cc[2].get("pct") == 12.0, _cc[1:3])
    chk("…y la fila nueva no hereda nada", _cc[3] == {"concepto": "Bonus", "tipo": "devengo", "monto": 50.0}, _cc[3:])
    _ed2 = _ed.copy()
    _ed2.loc[0, "Monto"] = 200.0
    _ns = {"_ed": _ed2, "_cs": _cs, "_inv": {v: k for k, v in _TL.items()}, "_num": PR._num}
    exec(compile(_blk, "<guardar>", "exec"), _ns)
    chk("…la ausencia a la mitad del importe: la mitad de horas (4)", _ns["conceptos"][0].get("horas") == 4.0,
        _ns["conceptos"][0])
    _ed3 = _ed.copy()
    _ed3.loc[0, "Type"] = "Deduction"
    _ns = {"_ed": _ed3, "_cs": _cs, "_inv": {v: k for k, v in _TL.items()}, "_num": PR._num}
    exec(compile(_blk, "<guardar>", "exec"), _ns)
    chk("…y si cambia de TIPO, ya no es la ausencia (sin `origen`)", "origen" not in _ns["conceptos"][0],
        _ns["conceptos"][0])

    print("A12 · el PDF de la colilla, con el ID")
    _pu2 = fuente("core/payroll_ui.py")
    _fn = [n for n in ast.walk(ast.parse(_pu2)) if isinstance(n, ast.keyword) and n.arg == "file_name"
           and isinstance(n.value, ast.JoinedStr) and "Payslip_" in ast.dump(n.value)]
    chk("las dos descargas (oficina y campo) llevan el ID en el nombre (la colilla y su ajuste se llamaban igual)",
        len(_fn) == 2 and all("nid" in ast.dump(x.value) or "'ID'" in ast.dump(x.value) for x in _fn),
        [ast.dump(x.value)[:160] for x in _fn])

    print("A12 · ADL04: la conciliación cuenta los demás devengos y va con las horas exactas")
    _kw = {}

    from dobles_nomina import importes, tarifas as _tt

    def _jyp(g, desde=None, hasta=None, exactas=False, tarifas=None):          # v774 · con su dinero, a la tarifa de cada día
        _kw["exactas"] = exactas
        return importes({"u1": {"nombre": "U1", "jornada": 8.0, "proyecto": 8.0, "interno": 0.0}}, {"u1": 50.0})
    TC.jornada_y_proyecto = _jyp
    auth.rate_map = lambda g: {"u1": 50.0}
    auth.claves_conocidas = lambda: {"u1"}
    _NOM.clear()
    _nom("NOM-5", 8, 400, [{"concepto": "Site allowance", "tipo": "devengo", "monto": 50.0},
                           {"concepto": "Superannuation", "tipo": "aporte", "monto": 54.0, "pct": 12.0}])
    from datetime import date as _date
    cc = F.conciliacion_mo("G", _date(2026, 12, 1), _date(2026, 12, 31))
    chk("«real cost of labour» = base 400 + la dieta 50 + super 54 = 504 (el P&L: base + devengos + aportes)",
        cc["costo_real"] == 504.0 and cc["otros_devengos"] == 50.0, cc)
    chk("…con las horas EXACTAS (`exactas=True`)", _kw.get("exactas") is True, _kw)
    _pn = sin_comentarios(seg(fuente("core/finance.py"), "pnl"))
    chk("(el P&L sigue siendo base + TODOS los devengos + aportes)", "costo_nomina = round ( nbase + ndev + nap , 2 )"
        in _pn, "")
    chk("la pantalla enseña la línea «+ other earnings in payslips»", "+ other earnings in payslips (bonuses, allowances)"
        in _pu and 'cc . get ( "otros_devengos"' in sin_comentarios(_pu), "")

    print("D5 · el asistente")
    _ct = sin_comentarios(fuente("core/chat_tools.py"))
    chk("`cost_at_completion_too_early` sale de la marca de `cost_projection`",
        '"cost_at_completion_too_early" : bool ( _cp . get ( "prematuro" ) )' in _ct, "")
finally:
    devuelve()

print(f"\n{N_OK[0]} OK · {len(FALLOS)} FALLO(S)")
if FALLOS:
    print("FALLOS:\n  " + "\n  ".join(FALLOS))
    sys.exit(1)
print("TODO OK")
