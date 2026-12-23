# -*- coding: utf-8 -*-
"""v767 · informes de Codex del 21/12 (7ª de v761–v769): A13 (partes, trabajos, clientes, To-do, cotizaciones), A14
(agrupaciones, localizaciones, Pre-Start, inventario, biblioteca, expediente), A15 (toda fecha de la hoja por
`num.parse_date`), D1 (el peso mínimo de un ascensor en su agrupación) y lo visto al medir v766 (el «+0.01 h»).

A13  el mismo parte (persona, obra, día y texto) se pregunta antes de guardarlo otra vez, y el asistente no lo duplica
     (AC10/ACL03); «Done» con foto y sin Drive pregunta y el motor no marca nada (ALL04); la cantidad de un precio se
     conserva (incluido el 0); el nombre del cliente se mira ANTES de guardar nada (AK08/AKL03); la nota de reapertura
     de una tarea no se pierde (AA08/AAL03); la v2 de una cotización lleva el nombre del cliente de hoy (AKL04).
A14  agrupaciones: solo se escribe lo que la persona CAMBIÓ, contra una lectura fresca (AGL04), y D1 (peso ≥ 0.1);
     un nombre repetido no reparte horas por el nombre (AIL04); Pre-Start = la lista de Fichaje (AI18/AIL02/AIL03);
     inventario: compra en el futuro, alta en reparación, valor ≤ compra (BA10/BAL03/AHL03); biblioteca sin Drive no
     borra; el expediente: (l) con la misma lista que adjunta y la celda de archivos corta (BGL04/BGL05).
A15  ninguna conversión de fecha fuera de `num.py` (AST, con las exentas y su razón); el orden de las actas por fecha
     (BCL02); la tarjeta «ya consta» con la charla donde consta (BCL04); el día al cambiar de documento (BC16).
Resto de v766: una colilla de antes de v766 no da «+0.01 h» por el redondeo de cada fila.

Sin red ni escrituras: sustitutos guardados al principio y devueltos al acabar (trampa 48).
"""
import ast
import io
import json
import os
import sys
import tokenize
from datetime import date, datetime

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
    return next((n for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and n.name == nombre), None)


def seg(src, nombre):
    n = funcion(src, nombre)
    return ast.get_source_segment(src, n) if n else ""


import streamlit                                                               # noqa: E402,F401
from streamlit.testing.v1 import AppTest                                      # noqa: E402
from core import projects as P, payroll as PR, timeclock as TC, clock        # noqa: E402
from core import tareas as TA, jobs as J, clientes as CL, daily_log as DL     # noqa: E402
from core import inventory as INV, handover as H, handover_pack as HP        # noqa: E402
from core import prestart as PS, prestart_ui as PSU, timeclock_ui as TCU     # noqa: E402
from core import drive_store, quotes as Q, ausencias as AU                    # noqa: E402

_G = {}


def guarda(mod, *nombres):
    for n in nombres:
        _G[(mod, n)] = getattr(mod, n)


def devuelve():
    for (mod, n), f in _G.items():
        setattr(mod, n, f)


guarda(P, "list_projects", "update_project", "_invalidate", "get_project", "_fichaje_records")
guarda(PR, "list_nominas")
guarda(TC, "horas_por_usuario_rango")
guarda(AU, "horas_pagadas_grupo")
guarda(TA, "_ws", "_ws_com", "_frescos", "_invalidate_com", "_next_id_com")
guarda(J, "get", "estado", "_guardar", "_hist", "datos")
guarda(drive_store, "is_configured")
guarda(CL, "_records", "get_cliente")
guarda(DL, "partes", "crear")
guarda(INV, "_ws", "_next_id")
guarda(clock, "today", "now")
guarda(H, "_asistieron")
guarda(PS, "_records")
guarda(TCU, "_proyectos_para")
guarda(Q, "get_cotizacion", "crear")
# lo que sustituyen los guiones de AppTest, que corren en ESTE proceso (trampa 48)
from core import falsecar as FC, falsecar_ui as FCU, flash as _FL, auth as _AUTH   # noqa: E402
from core import stage_progress as _SP                                             # noqa: E402
guarda(PS, "is_configured", "pendiente_de_firma")
guarda(FC, "_records", "dias_sin_registro")
guarda(FCU, "render")
guarda(PSU, "_projects_for", "_canvas_disponible")
guarda(TC, "open_sessions")
guarda(_SP, "creditos")
guarda(_AUTH, "list_users", "etiqueta_usuarios")
from core import jobs_ui as _JU                                                    # noqa: E402
guarda(_JU, "_drive_listo")
from core import expenses as _EX, alerts as _AL                                    # noqa: E402
guarda(P, "list_locations", "project_hours_bulk")
guarda(_EX, "group_expenses")
guarda(_AL, "is_configured")


class _W:
    def __init__(self, recs=None):
        self.recs, self.anadido, self.escrito = list(recs or []), [], []

    def append_row(self, fila, **k):
        self.anadido.append(fila)

    def get_all_records(self, **k):
        return list(self.recs)


try:
    # ══ Resto de v766 · el «+0.01 h» de una colilla de antes ═══════════════════════════════════════════
    print("Resto de v766 · `horas_sin_pagar` con una colilla de antes de v766")
    _NOMS = []
    PR.list_nominas = lambda g: list(_NOMS)
    AU.horas_pagadas_grupo = lambda g, d, h: {}
    _HORAS = {}
    TC.horas_por_usuario_rango = lambda g, d, h, solo_cerradas=False, **k: dict(_HORAS)
    _NOMS[:] = [{"ID": "NOM-0004", "User": "bobo", "Name": "Bobo", "PeriodFrom": "2026-11-10",
                 "PeriodTo": "2026-11-16", "Hours": "0.02", "Status": "Pagada"}]
    _HORAS.clear()
    _HORAS["bobo"] = {"nombre": "Bobo", "horas": 0.03, "exactas": 0.0263, "guardadas": 0.02}
    chk("el caso medido (0.0219 + 0.0044 h por las marcas; 0.02 + 0.00 guardadas): no es «fichado después»",
        PR.horas_sin_pagar("G") == [], PR.horas_sin_pagar("G"))
    _HORAS["bobo"] = {"nombre": "Bobo", "horas": 1.53, "exactas": 1.5263, "guardadas": 1.52}
    _r = PR.horas_sin_pagar("G")
    chk("…una hora y media fichada DESPUÉS sí sale, con la diferencia exacta", len(_r) == 1 and _r[0]["dif"] == 1.51
        and abs(_r[0]["dif_exactas"] - 1.5063) < 1e-9, _r)
    _HORAS["bobo"] = {"nombre": "Bobo", "horas": 0.03, "exactas": 0.0263}
    chk("…sin `guardadas` (una lectura de antes), la regla de v766: contra las exactas",
        len(PR.horas_sin_pagar("G")) == 1, PR.horas_sin_pagar("G"))
    _r1 = {"Status": "CERRADO", "Clock In": "2026-11-12 07:00:00", "Clock Out": "2026-11-12 07:01:19", "Hours": "0.02"}
    _s = TC._segmentos_como_antes(_r1)
    chk("`_segmentos_como_antes`: una fila de un día, sus Hours guardadas", _s == [(date(2026, 11, 12), 0.02)], _s)
    _r2 = {"Status": "CERRADO", "Clock In": "2026-11-12 23:00:00", "Clock Out": "2026-11-13 01:00:00", "Hours": "2"}
    chk("…la que cruza medianoche, sus marcas (dos días)", len(TC._segmentos_como_antes(_r2)) == 2,
        TC._segmentos_como_antes(_r2))
    _src = sin_comentarios(seg(fuente("core/timeclock.py"), "horas_por_usuario_rango"))
    chk("`horas_por_usuario_rango` da `guardadas` con esa definición", "_segmentos_como_antes ( r )" in _src
        and '"guardadas"' in _src, "")

    # ══ D1 / A14 · agrupaciones ═══════════════════════════════════════════════════════════════════════
    print("D1 · el peso mínimo")
    chk("PESO_MIN = 0.1", P.PESO_MIN == 0.1)
    chk("0, 0.05, «abc» y -1 no valen; 0.1 y 2 sí",
        [P.problema_peso(x) for x in (0, 0.05, "abc", -1, 0.1, 2, "0.1")] == [True, True, True, True, False, False, False])

    print("A14 · AGL04: solo lo que la persona cambió, contra lo de AHORA")
    _ACT = {}
    _ESCR = []
    _INV = [0]
    P._invalidate = lambda *a, **k: _INV.__setitem__(0, _INV[0] + 1)
    P.list_projects = lambda grupo=None, agrupacion_id=None, incluir_archivados=False, **k: \
        [{"ID": pid, "WeightInGrouping": w} for pid, w in _ACT.items()]
    P.update_project = lambda pid, campos, *a, **k: (_ESCR.append((pid, dict(campos))) or (True, "ok"))
    # La pantalla enseñaba A, B y C (peso 1). Mientras, otra sesión llevó C a otra agrupación.
    _ACT.clear()
    _ACT.update({"A": 1.0, "B": 1.0})
    _ESCR.clear()
    ok, msg = P.set_grouping_members("AGR-1", {"A": 1, "B": 2, "C": 1}, "G", antes={"A": 1, "B": 1, "C": 1})
    chk("⚠️ cambió el peso de B: solo B se escribe; C (movida por otra sesión) NO vuelve", ok and _ESCR ==
        [("B", {"GroupingID": "AGR-1", "WeightInGrouping": 2.0})], (ok, msg, _ESCR))
    chk("…y lo de ahora se leyó fresco (`_invalidate` antes)", _INV[0] >= 1)
    _ESCR.clear()
    ok, msg = P.set_grouping_members("AGR-1", {"A": 1}, "G", antes={"A": 1, "B": 1, "C": 1})
    chk("⚠️ quitar B y C: B se desagrupa; C ya no está aquí y no se toca", ok and _ESCR ==
        [("B", {"GroupingID": "", "WeightInGrouping": 0})], (ok, msg, _ESCR))
    _ACT.update({"D": 1.0})
    _ESCR.clear()
    ok, msg = P.set_grouping_members("AGR-1", {"A": 1}, "G", antes={"A": 1})
    chk("⚠️ D, que otra sesión AÑADIÓ mientras tanto, no se quita (no estaba en lo que se vio)",
        ok and not _ESCR, (ok, msg, _ESCR))
    _ACT.pop("D")
    _ESCR.clear()
    ok, msg = P.set_grouping_members("AGR-1", {"A": 1, "B": 0}, "G", antes={"A": 1, "B": 1})
    chk("⚠️ D1: un 0 tecleado no se guarda y se dice (nada escrito)", not ok and "at least 0.1" in msg and not _ESCR,
        (ok, msg, _ESCR))
    _ACT.update({"B": 0.0})
    _ESCR.clear()
    ok, msg = P.set_grouping_members("AGR-1", {"A": 2, "B": 0}, "G", antes={"A": 1, "B": 0})
    chk("…un 0 VIEJO que nadie tocó no bloquea guardar lo demás", ok and _ESCR ==
        [("A", {"GroupingID": "AGR-1", "WeightInGrouping": 2.0})], (ok, msg, _ESCR))
    _ESCR.clear()
    ok, msg = P.set_grouping_members("AGR-1", {"A": 1, "N": 0}, "G")
    chk("…sin `antes` (el alta): un 0 no entra", not ok and "N" in msg and not _ESCR, (ok, msg))
    P.update_project = lambda pid, campos, *a, **k: (False, "boom") if pid == "B" else (True, "ok")
    _ACT.clear()
    _ACT.update({"A": 1.0, "B": 1.0})
    ok, msg = P.set_grouping_members("AGR-1", {"A": 3, "B": 3}, "G", antes={"A": 1, "B": 1})
    chk("AGL03: con una fallida dice también lo que SÍ guardó", not ok and msg.startswith("1 project(s) updated")
        and "B: boom" in msg, msg)

    _pu = fuente("core/projects_ui.py")
    _me = sin_comentarios(seg(_pu, "_miembros_editor"))
    chk("el editor: columna con `min_value=P.PESO_MIN` y devuelve (marcados, malos)",
        "min_value = P . PESO_MIN" in _me and "return out , malos , antes" in _me.replace("  ", " "), _me[-300:])
    _gu = sin_comentarios(_pu)
    chk("guardar la agrupación pasa `antes=`", "set_grouping_members ( gid , _nuevos , grupo , antes = _act )" in _gu
        or "antes = _visto" in _gu, "")                # v771: lo que enseñaba al NACER la tabla (con lo de la pasada, AGL04 seguía)
    chk("el formulario de Data no deja un peso por debajo", "min_value = P . PESO_MIN" in sin_comentarios(_pu))

    print("A14 · AIL04: un nombre repetido no reparte horas por el nombre")
    P.list_projects = lambda grupo=None, **k: [{"ID": "PRJ-1", "Name": "Torre"}, {"ID": "PRJ-2", "Name": " torre "},
                                               {"ID": "PRJ-3", "Name": "Muelle"}]
    chk("`nombre_de_respaldo`: con otro del mismo nombre, vacío", P.nombre_de_respaldo("PRJ-1", "Torre", "G") == "")
    chk("…único, el nombre", P.nombre_de_respaldo("PRJ-3", "Muelle", "G") == "Muelle")

    def _boom(*a, **k):
        raise RuntimeError("sin red")
    P.list_projects = _boom
    chk("…sin poder leer la lista, el nombre (no se pierden horas)", P.nombre_de_respaldo("PRJ-3", "Muelle", "G") == "Muelle")
    for rel, fn, n in (("core/expenses.py", None, 2), ("core/handover_ui.py", None, 1),
                       ("core/projects.py", "project_hours", 1), ("core/projects.py", "datos_asociados", 1)):
        _s = sin_comentarios(seg(fuente(rel), fn) if fn else fuente(rel))
        chk(f"{rel}{'·' + fn if fn else ''} usa `nombre_de_respaldo` ({n})", _s.count("nombre_de_respaldo (") == n,
            _s.count("nombre_de_respaldo ("))
    _phb = sin_comentarios(seg(fuente("core/projects.py"), "project_hours_bulk"))
    chk("`project_hours_bulk` quita del índice los nombres repetidos", "_rep . add ( n )" in _phb
        and "idx . pop ( n , None )" in _phb, "")

    print("A14 · AIL05: Locations con una lectura fallida")
    GL = r'''
import streamlit as st
from core import projects_ui as PU, projects as P, expenses as E, alerts
P.list_locations = lambda g, incluir_cerradas=False: []
def _b(*a, **k):
    raise RuntimeError("429")
P.project_hours_bulk = _b if st.session_state.get("_FALLA") in ("hours", "both") else (lambda g: {})
E.group_expenses = _b if st.session_state.get("_FALLA") in ("costs", "both") else (lambda g: {"proyectos": []})
alerts.is_configured = lambda: False
PU._loc_datos("G")
'''
    for _fa, _esp in (("hours", ["hours"]), ("costs", ["costs"]), ("both", ["hours", "costs"]), ("", [])):
        a = AppTest.from_string(GL, default_timeout=60)
        a.session_state["_FALLA"] = _fa
        a.run()
        _lf = a.session_state["_loc_fallos"] if "_loc_fallos" in a.session_state else None
        chk(f"`_loc_datos` con «{_fa or 'nada'}» fallando apunta {_esp}", _lf == _esp and not a.exception, (_lf, a.exception))
    _rl = sin_comentarios(seg(_pu, "render_localizaciones"))
    chk("…y la lista lo dice ANTES de las cifras", 0 < _rl.find('st . session_state . get ( "_loc_fallos" )')
        < _rl.find("_loc_kpis ( _vis , horas , costos )"), "")

    print("A14 · AI18/AIL02/AIL03: Pre-Start = la lista de Fichaje")
    TCU._proyectos_para = lambda rol, usuario, grupo: ([{"ID": "PRJ-9", "Name": "La de Fichaje"}], False)
    chk("`_projects_for` devuelve la de `timeclock_ui._proyectos_para`",
        PSU._projects_for("field", "u", "G") == [{"ID": "PRJ-9", "Name": "La de Fichaje"}], PSU._projects_for("field", "u", "G"))
    TCU._proyectos_para = _G[(TCU, "_proyectos_para")]

    print("A14 · inventario (BA10/BAL03/AHL03)")
    clock.today = lambda *a: date(2026, 12, 22)
    clock.now = lambda *a: datetime(2026, 12, 22, 9, 0)
    chk("una compra MAÑANA no vale", INV.problema_compra("2026-12-23") == "The purchase date cannot be in the future.")
    chk("…ni en DD/MM", INV.problema_compra("23/12/2026") != "")
    chk("hoy, ayer y vacía, sí", [INV.problema_compra(x) for x in ("2026-12-22", "21/12/2026", "")] == ["", "", ""])
    _WI = _W()
    _abre = []
    INV._ws = lambda *a: (_abre.append(1) or (_WI, None))
    INV._next_id = lambda *a: "ACT-0099"
    ok, msg = INV.create_activo("G", "Taladro", fecha_compra="2027-01-05")
    chk("⚠️ el alta con la compra en el futuro se rechaza SIN abrir la hoja", not ok and "future" in msg and not _abre,
        (ok, msg, _abre))
    _WI.anadido.clear()
    ok, msg = INV.create_activo("G", "Polipasto", ubicacion_tipo=INV.REPARACION)
    _st = _WI.anadido[-1][11] if _WI.anadido else None
    chk("⚠️ AHL03: un alta EN REPARACIÓN nace en mantenimiento (no se puede prestar)", ok and _st == INV.MANTENIMIENTO,
        (ok, msg, _st))
    ok, msg = INV.create_activo("G", "Escalera")
    chk("…en el almacén, disponible", ok and _WI.anadido[-1][11] == INV.DISPONIBLE, _WI.anadido[-1][11])
    _iu = fuente("core/inventory_ui.py")
    chk("la pantalla del alta lo dice ANTES de subir la foto (no queda una foto suelta en Drive)",
        0 < _iu.find("_pc = INV.problema_compra(f_compra)") < _iu.find("foto_id = _subir_foto(_foto)"), "")
    chk("`update_activo` rechaza la compra futura", INV.update_activo("ACT-1", {"PurchaseDate": "2027-02-01"})[0] is False)
    chk("⚠️ el valor nunca pasa de lo que costó (una compra futura ya guardada)",
        INV.valor_actual({"PurchaseValue": 1461, "UsefulLifeYears": 5, "PurchaseDate": "2027-06-01"}) == 1461.0)
    _esp = round(1000 * (1 - ((date(2026, 12, 22) - date(2021, 12, 22)).days / 365.25) / 10), 2)
    chk("…y se deprecia en línea recta, con la fecha en DD/MM",
        INV.valor_actual({"PurchaseValue": 1000, "UsefulLifeYears": 10, "PurchaseDate": "22/12/2021"}) == _esp,
        (INV.valor_actual({"PurchaseValue": 1000, "UsefulLifeYears": 10, "PurchaseDate": "22/12/2021"}), _esp))

    print("A14 · biblioteca sin Drive")
    _lb = sin_comentarios(fuente("core/library_ui.py"))
    chk("con un archivo y sin Drive no se borra nada y se dice",
        "Drive is not connected, so its file cannot be deleted: nothing was removed." in fuente("core/library_ui.py")
        and "if _did and dr is None :" in _lb, "")

    print("A14 · el expediente (BGL04/BGL05)")
    H._asistieron = lambda ctx: {"ana": "2026-11-20", "luis": "2026-11-02"}
    _qt = H.quienes_trabajaron({"trabajaron": {"ana": "2026-11-10", "pepe": "2026-11-05"}})
    chk("`quienes_trabajaron` = fichó o firmó, con el último día", _qt == {"ana": "2026-11-20", "pepe": "2026-11-05",
                                                                         "luis": "2026-11-02"}, _qt)
    chk("(l) y el paquete leen esa lista", "H . quienes_trabajaron ( ctx )" in sin_comentarios(fuente("core/handover_pack.py"))
        and "quienes_trabajaron ( ctx )" in sin_comentarios(seg(fuente("core/handover.py"), "_ev_installer_certs")), "")
    chk("`en_celda` con 3, los tres", HP.en_celda(["a.pdf", "b.pdf", "c.pdf"]) == "a.pdf, b.pdf, c.pdf")
    _n10 = ["f%d.pdf" % i for i in range(10)]
    chk("…con 10, cuántos y el resto debajo", HP.en_celda(_n10) == "10 files: f0.pdf, f1.pdf, f2.pdf, and 7 more (listed below)",
        HP.en_celda(_n10))
    chk("…un nombre larguísimo, cortado en la celda", len(HP.en_celda(["x" * 300])) == 80)
    _nc = HP.nota_credenciales({"ana": "d", "luis": "d"}, [{"User": "ana", "DriveID": "D1"}], {"luis": "Luis P."})
    chk("`nota_credenciales`: cuántos comprueba y quién no tiene archivo", "2 people" in _nc and "Luis P." in _nc, _nc)
    _largos = ["Certificado de instalación del ascensor número %03d con un nombre de archivo muy largo de verdad.pdf" % i
               for i in range(100)]
    _filas = [{"letra": "a", "nombre": "Installer certs", "clave": "installer_certs", "estado": H.OK, "detalle": "ok"},
              {"letra": "b", "nombre": "Photos", "clave": "fotos", "estado": H.PARCIAL, "detalle": "x"}]
    try:
        _pdf = HP.indice_obra({"ID": "PRJ-1", "Name": "Torre"}, _filas, {"ok": 1, "parcial": 1, "falta": 0, "total": 2},
                              [], [], {"fotos": _largos, "installer_certs": ["a.pdf"]}, [], "Empresa", "Bobo",
                              "22/12/2026", nota_l=_nc)
        _e = None
    except Exception as e:                                     # noqa: BLE001
        _pdf, _e = b"", repr(e)
    chk("⚠️ el índice con 100 archivos de nombre largo se construye (antes una celda sin fin)", _pdf[:4] == b"%PDF",
        _e)
    try:
        from pypdf import PdfReader
        _txt = " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(_pdf)).pages)
        _txt1 = " ".join(_txt.split())
        chk("…dice «100 files» en la celda y los lista debajo, todos",
            "100 files:" in _txt1 and "Files in this package" in _txt1 and "número 099" in _txt1, _txt1[:400])
        chk("…y la nota de (l) va en el índice", "checks the credentials of the 2 people" in _txt1, _txt1[:300])
    except Exception as e:                                     # noqa: BLE001
        chk("el PDF se lee", False, repr(e))

    # ══ A13 ═══════════════════════════════════════════════════════════════════════════════════════════
    print("A13 · AA08/AAL03: la nota de reapertura no se pierde")
    _WT = _W([{"ID": "TSK-1", "ProjectID": "PRJ-1", "Active": "", "Group": "G"}])
    _WC = _W([{"ID": "TC-1", "TaskID": "TSK-1", "Active": "", "CreatedBy": "bobo", "Text": "Reopened by Bobo."}])
    TA._ws = lambda: _WT
    TA._ws_com = lambda: _WC
    TA._frescos = lambda w: list(w.recs)
    TA._invalidate_com = lambda: None
    TA._next_id_com = lambda recs: "TC-2"
    ok, cid = TA.comentar("TSK-1", "PRJ-1", "G", "Reopened by Bobo.", "bobo")
    chk("un doble toque (el mismo texto, `unico`) no duplica", ok and cid == "TC-1" and not _WC.anadido, (ok, cid))
    ok, cid = TA.comentar("TSK-1", "PRJ-1", "G", "Reopened by Bobo.", "bobo", unico=False)
    chk("⚠️ con `unico=False` (la nota de reabrir) SÍ se añade", ok and cid == "TC-2" and len(_WC.anadido) == 1, (ok, cid))
    chk("`marcar` reabre con `unico=False`", "unico = False" in sin_comentarios(seg(fuente("core/tareas.py"), "marcar")))

    print("A13 · ALL04: «Done» con foto y sin Drive")
    _GU = []
    J.get = lambda jid: {"ID": jid}
    J.estado = lambda job: "scheduled"
    J.datos = lambda job: {}
    J._hist = lambda d, *a, **k: d
    J._guardar = lambda jid, d, campos=None: (_GU.append((jid, campos)) or (True, "ok"))
    drive_store.is_configured = lambda: False
    ok, msg = J.marcar_hecho("JOB-1", "bobo", "hecho", fotos=[("a.jpg", b"x", "image/jpeg")])
    chk("⚠️ el motor no marca nada y lo dice", not ok and "nothing was marked" in msg and not _GU, (ok, msg, _GU))
    ok, msg = J.marcar_hecho("JOB-1", "bobo", "hecho", fotos=())
    chk("…sin la foto, sí", ok and _GU and _GU[-1][1] == {"Status": J.HECHO}, (ok, _GU))

    GJ = r'''
import streamlit as st
from core import jobs_ui as JU
JU._drive_listo = lambda: False
class F:
    name = "a.jpg"
    type = "image/jpeg"
    def getvalue(self):
        return b"x"
if st.button("Done", key="b_done"):
    JU._enviar_hecho("JOB-1", "jobd_JOB-1", "la nota", [F()])
JU._sin_foto_pendiente("JOB-1", "jobd_JOB-1", "la nota")
'''
    a = AppTest.from_string(GJ, default_timeout=60)
    a.run()
    a.button(key="b_done").click().run()
    chk("⚠️ con foto y sin Drive, la pantalla PREGUNTA (nada diferido)", "_job_accion" not in a.session_state
        and any("Drive is not connected" in w.value for w in a.warning), [w.value for w in a.warning])
    a.button(key="jobd_JOB-1_sinfoto_si").click().run()
    _acc = a.session_state["_job_accion"] if "_job_accion" in a.session_state else None
    chk("«Send without the photo» → hecho, sin fotos y con la nota", _acc == {"a": "hecho", "jid": "JOB-1",
                                                                          "nota": "la nota", "marcados": None,
                                                                          "fotos": []}, _acc)
    chk("…y la pregunta se va", not any("Drive is not connected" in w.value for w in a.warning))
    a = AppTest.from_string(GJ, default_timeout=60)
    a.run()
    a.button(key="b_done").click().run()
    a.button(key="jobd_JOB-1_sinfoto_no").click().run()
    chk("«Cancel»: nada diferido y sin pregunta", "_job_accion" not in a.session_state
        and not any("Drive is not connected" in w.value for w in a.warning))
    _ju = fuente("core/jobs_ui.py")              # (una f-string se parte en tokens: el fuente tal cual)
    chk("el botón de la oficina y el del campo pasan por `_enviar_hecho`",
        '_enviar_hecho(jid, f"jobd_{jid}"' in _ju and '_enviar_hecho(jid, f"jobc_{jid}"' in _ju, "")
    _pr = sin_comentarios(seg(fuente("core/jobs_ui.py"), "_precio"))
    chk("la cantidad de un precio se conserva (también el 0: era `or 1`)",
        '"cantidad" in ( actual or { } )' in _pr and "value = float ( _cant0 )" in _pr, _pr[:300])

    print("A13 · AK08/AKL03: el nombre del cliente se mira ANTES")
    CL._records = lambda: [{"ID": "CLI-1", "Group": "G", "Name": "Acme Lifts"},
                           {"ID": "CLI-2", "Group": "G", "Name": "Beta"}, {"ID": "CLI-3", "Group": "H", "Name": "Gamma"}]
    chk("vacío → obligatorio", CL.problema_nombre("CLI-2", "  ", "G") == "The client name is required.")
    chk("el de otro de la empresa (mayúsculas y espacios aparte) → repetido",
        CL.problema_nombre("CLI-2", " acme   lifts ", "G") == "A client with that name already exists in this group.")
    chk("…el suyo, o el de otra empresa, vale", CL.problema_nombre("CLI-1", "Acme Lifts", "G") == ""
        and CL.problema_nombre("CLI-2", "Gamma", "G") == "")
    _cu = fuente("core/clientes_ui.py")
    _i_pn, _i_up = _cu.find("_pn = C.problema_nombre("), _cu.find("ok, msg = C.update_cliente(cid, campos)")
    chk("⚠️ la ficha: `update_cliente` va en el `else` del problema (no se guarda nada con un nombre malo)",
        0 < _i_pn < _i_up and "if _pn:\n                    ok, msg = False, _pn\n                else:" in _cu, (_i_pn, _i_up))
    chk("`renombrar` usa la misma regla", "problema_nombre (" in sin_comentarios(seg(fuente("core/clientes.py"), "renombrar")))

    print("A13 · AKL04: la v2 de una cotización con el nombre de HOY")
    _CR = {}
    Q.get_cotizacion = lambda cid: {"ID": cid, "Group": "G", "ClientID": "CLI-1", "ClientName": "Acme (viejo)",
                                    "Lines": "[]", "TaxPct": "10", "Note": "", "Version": "1"}
    CL.get_cliente = lambda cid: {"ID": cid, "Group": "G", "Name": "Acme Lifts Pty"}

    def _crear(grupo, cliid, nombre, *a, **k):
        _CR["nombre"] = nombre
        return False, "parado aquí"
    Q.crear = _crear
    Q.nueva_version("COT-1", "bobo")
    chk("⚠️ lleva el nombre de la ficha de hoy", _CR.get("nombre") == "Acme Lifts Pty", _CR)
    CL.get_cliente = lambda cid: {"ID": cid, "Group": "OTRA", "Name": "No"}
    Q.nueva_version("COT-1", "bobo")
    chk("…de otra empresa no: el que traía", _CR.get("nombre") == "Acme (viejo)", _CR)

    print("A13 · AC10/ACL03: el mismo parte")
    _PARTES = [{"ID": "LOG-7", "Author": "campo000", "Date": "03/12/2026", "Text": "Bedplates  on L3.\n"}]
    DL.partes = lambda pid, *a, **k: list(_PARTES)
    chk("`igual`: el mismo texto (mayúsculas y espacios aparte), del autor y el día (DD/MM en la hoja)",
        DL.igual("PRJ-1", "campo000", date(2026, 12, 3), "bedplates on l3.").get("ID") == "LOG-7")
    chk("…otro día no", DL.igual("PRJ-1", "campo000", "2026-12-04", "Bedplates on L3.") == {})
    chk("…otro autor no", DL.igual("PRJ-1", "otro", "2026-12-03", "Bedplates on L3.") == {})
    chk("…otro texto no", DL.igual("PRJ-1", "campo000", "2026-12-03", "Bedplates on L4.") == {})
    _ct = sin_comentarios(fuente("core/chat_tools.py"))
    chk("⚠️ el asistente mira `DL.igual` antes de `DL.crear` en el parte",
        0 < _ct.find("_ya = DL . igual (") < _ct.find("ok , r = DL . crear ( str ( prj . get ( \"ID\"")
        and "if _ya : return True ," in " ".join(_ct.split()), "")

    GD = r'''
import sys, datetime
import streamlit as st
from core import clock, daily_log as DL, daily_log_ui as DLU
st.session_state.setdefault("auth", {"usuario": "campo000", "rol": "field", "grupo": "cliente1"})
clock.today = lambda g=None: datetime.date(2026, 12, 3)
DL.partes = lambda pid, *a, **k: [{"ID": "LOG-7", "Author": "campo000", "Date": "2026-12-03", "Text": "Bedplates on L3."}]
DL.crear = lambda pid, grupo, txt, usuario, dia=None: (st.session_state.setdefault("_CREA", []).append(txt) or (True, "LOG-8"))
DLU.render_campo("PRJ-T", "cliente1", "campo000", key_prefix="t")
'''
    a = AppTest.from_string(GD, default_timeout=60)
    a.run()
    a.text_area(key="t_dl_txt_PRJ-T").set_value("bedplates on L3.").run()
    a.button(key="t_dl_save_PRJ-T").click().run()
    _cr = a.session_state["_CREA"] if "_CREA" in a.session_state else []
    chk("⚠️ guardar el mismo parte PREGUNTA y no guarda", not _cr and any("You already saved this same daily log" in w.value
                                                                        for w in a.warning), [w.value for w in a.warning])
    chk("…con el ID del que ya está", any("LOG-7" in w.value for w in a.warning))
    a.button(key="t_dl_dup_si_PRJ-T").click().run()
    _cr = a.session_state["_CREA"] if "_CREA" in a.session_state else []
    chk("«Yes, save it again» → se guarda UNA vez", _cr == ["bedplates on L3."], _cr)
    a = AppTest.from_string(GD, default_timeout=60)
    a.run()
    a.text_area(key="t_dl_txt_PRJ-T").set_value("Bedplates on L3.").run()
    a.button(key="t_dl_save_PRJ-T").click().run()
    a.button(key="t_dl_dup_no_PRJ-T").click().run()
    _cr = a.session_state["_CREA"] if "_CREA" in a.session_state else []
    chk("«No, do not save it» → nada guardado y la caja vacía", not _cr and a.text_area(key="t_dl_txt_PRJ-T").value == "",
        (_cr, a.text_area(key="t_dl_txt_PRJ-T").value))
    a = AppTest.from_string(GD, default_timeout=60)
    a.run()
    a.text_area(key="t_dl_txt_PRJ-T").set_value("Bedplates on L3.").run()
    a.button(key="t_dl_save_PRJ-T").click().run()
    a.text_area(key="t_dl_txt_PRJ-T").set_value("Bedplates on L3 and L4.").run()
    chk("…si cambia el texto, la pregunta se va", not any("You already saved" in w.value for w in a.warning))
    a.button(key="t_dl_save_PRJ-T").click().run()
    _cr = a.session_state["_CREA"] if "_CREA" in a.session_state else []
    chk("…y un parte distinto se guarda sin preguntar", _cr == ["Bedplates on L3 and L4."], _cr)

    # ══ A15 · fechas ══════════════════════════════════════════════════════════════════════════════════
    print("A15 · ninguna conversión de fecha fuera de `num.py` (AST)")
    # Exentas, con su razón. Clave: (módulo, función que la contiene).
    EXENTAS = {
        ("core/credencial_lectura.py", "_fecha"): "salida del MODELO, ISO por contrato del esquema",
        ("core/whatsapp_agente.py", "_fecha"): "salida del MODELO, ISO por contrato del esquema",
        ("core/whatsapp.py", "_instante"): "un INSTANTE con zona (la captura), no una fecha de la hoja",
        ("core/whatsapp_ui.py", "_hora_local"): "un INSTANTE con zona (la captura)",
        ("core/projects_ui.py", "_curva_agrupacion"): "fechas que da el MOTOR (ISO), no la hoja",
    }
    import glob
    _hallados = []
    _vistas = set()
    for ruta in sorted(glob.glob(os.path.join(RAIZ, "core", "*.py")) + [os.path.join(RAIZ, "app.py")]):
        rel = os.path.relpath(ruta, RAIZ).replace("\\", "/")
        if rel == "core/num.py":
            continue
        src = open(ruta, encoding="utf-8").read()
        arbol = ast.parse(src)
        padres = {}
        for n in ast.walk(arbol):
            for h in ast.iter_child_nodes(n):
                padres[h] = n

        def _func(n):
            while n in padres:
                n = padres[n]
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    return n.name
            return ""
        for n in ast.walk(arbol):
            if not isinstance(n, ast.Call) or not isinstance(n.func, ast.Attribute):
                continue
            at_ = n.func.attr
            base = ast.unparse(n.func.value)
            malo = None
            if at_ == "fromisoformat":
                malo = "fromisoformat"
            elif at_ in ("Timestamp", "to_datetime") and base in ("pd", "pandas"):
                malo = f"pd.{at_}"
            elif at_ == "strptime" and len(n.args) >= 2:
                f = n.args[1]
                if isinstance(f, ast.Constant) and isinstance(f.value, str):
                    if "%H" not in f.value:
                        malo = f"strptime({f.value!r})"
                else:
                    _fs = ast.unparse(f)
                    if not (_fs == "FMT" or _fs.endswith(".FMT")):
                        malo = f"strptime({_fs})"
            if malo:
                k = (rel, _func(n))
                if k in EXENTAS:
                    _vistas.add(k)
                else:
                    _hallados.append(f"{rel}:{n.lineno} {k[1]} {malo}")
    chk("⚠️ 0 conversiones de fecha fuera de `num.parse_date` (salvo las exentas, con su razón)", not _hallados,
        _hallados)
    chk("las exentas existen todavía (si no, se quitan de la lista)", _vistas == set(EXENTAS), set(EXENTAS) - _vistas)

    print("A15 · la red sabe ver lo que busca (sonda validada)")
    _sonda = "from datetime import date\ndef f(x):\n    return date.fromisoformat(x)\n"
    chk("…un `fromisoformat` de prueba sale", any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                                                  and n.func.attr == "fromisoformat" for n in ast.walk(ast.parse(_sonda))))

    print("A15 · las fechas DD/MM de la hoja se leen")
    from core import credentials as CR, finance as F, stage_progress as SP, projects_ui as PU, jobs_ui as JU
    chk("credentials._parse", CR._parse("03/12/2026") == date(2026, 12, 3))
    chk("finance._fecha", F._fecha("03/12/2026") == date(2026, 12, 3))
    chk("jobs_ui._a_date", JU._a_date("03/12/2026") == date(2026, 12, 3))
    chk("projects_ui._a_fecha", PU._a_fecha("03/12/2026") == date(2026, 12, 3))
    clock.now = lambda *a: datetime(2026, 12, 22, 9, 0)
    chk("stage_progress._fecha_trabajo con DD/MM (era HOY)", SP._fecha_trabajo("03/12/2026", "G") == "2026-12-03",
        SP._fecha_trabajo("03/12/2026", "G"))
    chk("…una del futuro, hoy; vacía, hoy", SP._fecha_trabajo("2027-01-01", "G") == "2026-12-22"
        and SP._fecha_trabajo("", "G") == "2026-12-22")
    chk("stage_progress._fecha_de con DD/MM", SP._fecha_de({"WorkDate": "03/12/2026"}) == "2026-12-03")
    chk("timeclock: los dos rangos aceptan DD/MM", sin_comentarios(fuente("core/timeclock.py")).count(
        "from core . num import parse_date as _to_date") == 2)
    for rel, trozo in (("core/inventory_ui.py", "d0 = _pdt ( valor )"),
                       ("core/invoices_ui.py", '_pdt ( f . get ( "ExpiryDate" ) )'),
                       ("core/claim_pdf.py", '_fecha_doc = _pdt ( rec . get ( "Date" ) )'),
                       ("core/resumen_dia.py", '_pdt ( r . get ( "Date" ) ) == _hoy'),
                       ("core/resumen_envio.py", '_pdt ( r . get ( "LastSent" ) ) == hoy'),
                       ("core/daily_log_ui.py", '_pd_hoy ( r . get ( "Date" ) ) == _hoy'),
                       ("core/correcciones_ui.py", "d = _pdt ( v )"),
                       ("core/payroll_ui.py", "jornada_y_proyecto ( grupo , _pdt ( _d ) , _pdt ( _h ) )"),
                       ("core/whatsapp_ui.py", '_dd = _pdt ( r . get ( "Date" ) )')):
        chk(f"{rel}: por `parse_date`", trozo in sin_comentarios(fuente(rel)), trozo)

    print("A15 · Pre-Start: hoy, el orden y la tarjeta")
    clock.today = lambda *a: date(2026, 12, 22)
    _ATT = lambda *nu: json.dumps([{"name": n, "usuario": u} for n, u in nu])     # noqa: E731
    _PSR = [
        {"ID": "PS-1", "ProjectID": "PRJ-1", "Group": "G", "Date": "22/12/2026", "Time": "07:00", "Created": "2026-12-22 07:10:00",
         "Attendees": _ATT(("Ana", "ana"))},
        {"ID": "PS-2", "ProjectID": "PRJ-1", "Group": "G", "Date": "2026-12-22", "Time": "13:00", "Created": "2026-12-22 13:05:00",
         "Attendees": _ATT(("Luis", "luis"))},
        {"ID": "PS-3", "ProjectID": "PRJ-1", "Group": "G", "Date": "2026-11-23", "Time": "07:00", "Created": "2026-12-22 15:00:00",
         "Attendees": _ATT(("Ana", "ana"))},
        {"ID": "PS-4", "ProjectID": "PRJ-1", "Group": "G", "Date": "21/12/2026", "Time": "07:00", "Created": "2026-12-21 07:05:00",
         "Attendees": "[]"},
    ]
    PS._records = lambda: list(_PSR)
    chk("BCL03 · `de_hoy` cuenta la de «22/12/2026» (DD/MM)", {r["ID"] for r in PS.de_hoy("G")} == {"PS-1", "PS-2"},
        [r["ID"] for r in PS.de_hoy("G")])
    _ord = [r["ID"] for r in PS.list_prestarts("PRJ-1")]
    chk("⚠️ BCL02 · las actas por su DÍA: la puesta al día del 23/11, cargada hoy, NO sale primera",
        _ord == ["PS-2", "PS-1", "PS-4", "PS-3"], _ord)
    chk("⚠️ BCL04 · la tarjeta de Ana: la charla donde CONSTA (PS-1), no la última (PS-2)",
        PS.hoy_de_obra("PRJ-1", "G", persona="Ana", usuario="ana").get("id") == "PS-1",
        PS.hoy_de_obra("PRJ-1", "G", persona="Ana", usuario="ana"))
    chk("…sin persona, la última del día", PS.hoy_de_obra("PRJ-1", "G").get("id") == "PS-2")
    chk("…quien no consta en ninguna, la última", PS.hoy_de_obra("PRJ-1", "G", persona="Pepe", usuario="pepe").get("id") == "PS-2")
    chk("`_tarjeta_hecho` pasa quién mira", "_tarjeta_hecho ( pid , pgrupo , _pf_ok , nombre = nombre or usuario , usuario = usuario )"
        in sin_comentarios(fuente("core/prestart_ui.py")))
    PS._records = _G[(PS, "_records")]

    print("A15 · BC16: el día al cambiar de documento (con clics)")
    FCU._orig_render = _G[(FCU, "render")]
    GP = r'''
import sys, json
from datetime import date, datetime
import streamlit as st
from core import clock, falsecar as FC, falsecar_ui as FU, flash, prestart as PS, prestart_ui as U, projects as P, stages as S, stage_progress as SP, timeclock as T, auth
E = st.session_state["_esc"]
st.session_state["auth"] = {"usuario": "bobo", "nombre": "Bobo", "rol": E.get("rol", "administrator"), "grupo": "cliente1"}
clock.today = lambda *a: date(2026, 12, 22)
clock.now = lambda *a: datetime(2026, 12, 22, 7, 15)
PS.is_configured = lambda: True
PS._records = lambda: []
FC._records = lambda: []
U._projects_for = lambda *a: [{"ID": "PRJ-1", "Name": "Con FC", "Group": "cliente1",
                               "StagePlanJSON": P.plan_nuevo("Installation", S.FALSE_CAR)}]
T.open_sessions = lambda *a, **k: {T.TIPO_GENERAL: None, T.TIPO_PROYECTO: None}
SP.creditos = lambda pid, etapa=None: [{"Activity": S.FC_MONTAR, "Pct": "100", "WorkDate": "2026-10-20"}]
auth.list_users = lambda *a, **k: [{"User": "bobo", "Name": "Bobo"}]
auth.etiqueta_usuarios = lambda u: {"bobo": "Bobo"}
FC.dias_sin_registro = lambda g, **k: []
U._canvas_disponible = lambda: None
_r0 = FU._orig_render                  # el de verdad: los guiones comparten proceso (trampa 48)
def _rec(prj, g, rol, u, n, dia=None):
    st.session_state.setdefault("_DIAS_FC", []).append(dia)
    _r = _r0(prj, g, rol, u, n, dia)
    if st.session_state.pop("_RERUN_UNA", False):    # un botón del checklist que relanza (la pasada no acaba)
        st.rerun()
    return _r
FU.render = _rec
flash.mostrar()
U.render_prestart_tab()
'''
    a = AppTest.from_string(GP, default_timeout=60)
    a.session_state["_esc"] = {}
    a.run()
    a.selectbox(key="ps_proy").set_value("Con FC (PRJ-1)").run()
    _fi = next((d for d in a.date_input if d.key.startswith("ps_fecha_PRJ-1")), None)
    chk("la oficina ve la fecha del Pre-Start", _fi is not None, [d.key for d in a.date_input])
    _fi.set_value(date(2026, 11, 23)).run()
    a.radio(key="cpxseg_ps_doc_PRJ-1").set_value("falsecar").run()
    _fc = next((d for d in a.date_input if "fc_fecha" in d.key), None)
    chk("⚠️ al pasar al false car, el MISMO día (23/11), no hoy", _fc is not None and _fc.value == date(2026, 11, 23),
        _fc.value if _fc else [d.key for d in a.date_input])
    a.run()
    _fc = next((d for d in a.date_input if "fc_fecha" in d.key), None)
    _dias = list(a.session_state["_DIAS_FC"])
    chk("…y se pide SOLO en el cambio (una pasada más no rehace el formulario)", _fc.value == date(2026, 11, 23)
        and _dias[-1] is None and _dias.count(date(2026, 11, 23)) == 1, _dias)
    _fc.set_value(date(2026, 11, 20)).run()
    a.radio(key="cpxseg_ps_doc_PRJ-1").set_value("prestart").run()
    _fi = next((d for d in a.date_input if d.key.startswith("ps_fecha_PRJ-1")), None)
    chk("⚠️ y al volver al Pre-Start, el día del checklist (20/11)", _fi is not None and _fi.value == date(2026, 11, 20),
        _fi.value if _fi else None)
    a.run()
    _fi2 = next((d for d in a.date_input if d.key.startswith("ps_fecha_PRJ-1")), None)
    chk("…y se queda (misma clave en la pasada siguiente)", _fi2.key == _fi.key and _fi2.value == date(2026, 11, 20),
        (_fi.key, _fi2.key, _fi2.value))
    a = AppTest.from_string(GP, default_timeout=60)
    a.session_state["_esc"] = {}
    a.run()
    a.selectbox(key="ps_proy").set_value("Con FC (PRJ-1)").run()
    a.radio(key="cpxseg_ps_doc_PRJ-1").set_value("falsecar").run()
    _dias = list(a.session_state["_DIAS_FC"])
    chk("con HOY en el Pre-Start no se pide nada (lo de siempre)", _dias == [None], _dias)
    # ⚠️ Trampa 55: en una pasada ENTERA Streamlit borra el estado del Pre-Start que no se pintó, así que la pasada
    # siguiente ya no lo encuentra. La guarda «solo en el cambio» es la ÚNICA cuando la pasada del cambio se corta
    # con un `st.rerun()` (trampa 63: una pasada parada no limpia): por ese camino se prueba.
    a = AppTest.from_string(GP, default_timeout=60)
    a.session_state["_esc"] = {}
    a.run()
    a.selectbox(key="ps_proy").set_value("Con FC (PRJ-1)").run()
    _fi = next((d for d in a.date_input if d.key.startswith("ps_fecha_PRJ-1")), None)
    _fi.set_value(date(2026, 11, 23)).run()
    a.session_state["_RERUN_UNA"] = True
    a.radio(key="cpxseg_ps_doc_PRJ-1").set_value("falsecar").run()
    _dias = list(a.session_state["_DIAS_FC"])
    chk("⚠️ si la pasada del cambio se corta (`st.rerun()`), la siguiente NO vuelve a pedir el día",
        _dias == [date(2026, 11, 23), None], _dias)
finally:
    devuelve()
    if hasattr(FCU, "_orig_render"):
        del FCU._orig_render

print(f"\n{N_OK[0]} OK · {len(FALLOS)} FALLO(S)")
if FALLOS:
    print("FALLOS:\n  " + "\n  ".join(FALLOS))
    sys.exit(1)
print("TODO OK")
