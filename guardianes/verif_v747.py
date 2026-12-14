# -*- coding: utf-8 -*-
"""v747 · D1 de la validación de los 8 informes de Codex del 13/12 (R02–R05), con el «dale con todo» del usuario:
To-do con «For» y «By».

1   El módulo (`tareas`): las dos columnas NUEVAS al final (la versión desplegada escribe por posición en las 12 de
    siempre), `crear` con para quién y para cuándo (validado ANTES de abrir la hoja: trampa 59), «Mine», los días de
    retraso, las de la oficina de toda la empresa y las de una persona en una obra.
2   La línea de cada tarea (`tareas_ui.linea_para_por`): «For Office · by Thu 10/12», en ROJO con los días si pasó.
3   La pantalla de To-do (AppTest, la hoja sustituida): apuntar con For y By, la caja vuelve a «Everyone» y vacía,
    «All / Mine» (la oficina ve como suyas las de la oficina) y «Delete a task» sigue ofreciendo todas.
4   El Home: «n To-do tasks for the office» en «Needs you today», en rojo si alguna pasó, cada una a su obra en
    To-do, su panel con «Done» (diferido) y la empresa mirada otra vez al hacerlo (trampa 55).
5   El campo: «n tasks for you» en su obra de My projects, que abre To-do con «Mine».
6   El asistente: «for» y «by» en las tareas abiertas de la obra.

Sin red ni escrituras: lo sustituido se guarda al principio y se devuelve al acabar (trampa 48).
"""
import ast
import io
import os
import sys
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


def sec(x):
    print("\n" + x)


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8").read()


def funcion(arbol, nombre):
    return next((n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name == nombre), None)


import streamlit as st                                                          # noqa: E402
from streamlit.testing.v1 import AppTest                                        # noqa: E402

from core import clock, hojas as H, tareas as T, tareas_ui as TU               # noqa: E402
from core import auth as A, projects as P, admin_digest as AD                  # noqa: E402
from core import operaciones_ui as OU, necesita_ui as NU, chat_tools as CT     # noqa: E402
from core import orders as O, ausencias as AU, correcciones as CO              # noqa: E402
from core import invoices as I, jobs as J, whatsapp as WA, alerts as AL        # noqa: E402
from core import finance as F                                                   # noqa: E402

_G = {}


def guarda(mod, *nombres):
    for n in nombres:
        _G[(mod, n)] = getattr(mod, n)


def devuelve():
    for (mod, n), f in _G.items():
        setattr(mod, n, f)


guarda(clock, "today", "now")
guarda(H, "siguiente_id_libre")
guarda(T, "_ws", "_records", "_invalidate", "marcar", "_ws_com", "_registros_com", "_invalidate_com", "is_configured")
guarda(A, "list_users")
guarda(P, "get_project")
guarda(AD, "nombres_usuarios")
guarda(OU, "_abrir_obra")
guarda(O, "atrasadas")
guarda(AU, "pendientes")
guarda(CO, "pendientes")
guarda(I, "list_facturas", "estado_cobro")
guarda(J, "list_jobs")
guarda(F, "precio_trabajo")
guarda(WA, "esperan", "sin_respuesta")
guarda(AL, "_alarmas_visibles")

FAKE = r'''
class HojaFalsa:
    """La hoja `Tasks` en memoria, con la forma de gspread que usa `tareas` (la de verif_v615)."""
    def __init__(self, cab):
        self.cab, self.filas, self.escrituras = list(cab), [], 0
    def get_all_records(self, **k):
        return [dict(zip(self.cab, f + [""] * (len(self.cab) - len(f)))) for f in self.filas]
    def append_row(self, fila, value_input_option=None):
        assert value_input_option == "RAW" and len(fila) == len(self.cab), fila
        self.filas.append([str(x) for x in fila]); self.escrituras += 1
    def batch_update(self, lote, value_input_option=None):
        assert value_input_option == "RAW"
        import re
        for d in lote:
            col, fila = re.match(r"([A-Z]+)(\d+)$", d["range"]).groups()
            c = 0
            for ch in col:
                c = c * 26 + ord(ch) - 64
            self.filas[int(fila) - 2][c - 1] = str(d["values"][0][0])
        self.escrituras += 1
    def delete_rows(self, n):
        del self.filas[n - 2]; self.escrituras += 1
'''
exec(FAKE)

HOY = date(2026, 12, 14)          # lunes


def fila(tid, pid="PRJ-1", texto="x", autor="u1", grupo="G", hecha="", activa="", para="", vence=""):
    return [tid, grupo, pid, texto, autor, "2026-12-01 08:00:00", hecha, "", "", activa, "", "", para, vence]


try:
    # ═════════════════════════════════════════════════════════════════════════════════════════════════════════════
    sec("0. La sonda: la hoja falsa RECHAZA la fila de 12 de antes (si no, el § 1 no probaría el largo)")
    _p = HojaFalsa(T.HEADERS)                                                   # noqa: F821
    try:
        _p.append_row(["a"] * 12, value_input_option="RAW")
        _rech = False
    except AssertionError:
        _rech = True
    chk("una fila de 12 en una hoja de 14 columnas: AssertionError", _rech and not _p.filas)

    # ═════════════════════════════════════════════════════════════════════════════════════════════════════════════
    sec("1. El módulo `tareas`")
    clock.today = lambda *a, **k: HOY
    clock.now = lambda *a, **k: datetime(2026, 12, 14, 9, 0)
    W = HojaFalsa(T.HEADERS)                                                    # noqa: F821
    ABRE = [0]

    def _ws():
        ABRE[0] += 1
        return W
    T._ws = _ws
    T._records = lambda: W.get_all_records()
    T._invalidate = lambda: None
    H.siguiente_id_libre = lambda pref, n, propia=None, ancho=4: "%s%04d" % (pref, n + 1)
    P.get_project = lambda pid: ({"ID": pid, "Name": "Ryde Shopping Centre — Lift 3", "FieldAssigned": " u1 ; u2;"}
                                 if pid == "PRJ-1" else None)

    chk("las 12 columnas de siempre, IGUALES y en su sitio (la versión desplegada escribe por posición en ellas)",
        T.HEADERS[:12] == ["ID", "Group", "ProjectID", "Text", "CreatedBy", "Created", "Done", "DoneBy", "DoneAt",
                           "Active", "DeletedBy", "DeletedAt"], T.HEADERS)
    chk("…y las dos nuevas AL FINAL: AssignedTo, Due (regla v363)", T.HEADERS[12:] == ["AssignedTo", "Due"], T.HEADERS)
    chk("«For Office» no puede ser un login (lleva «#»)", T.OFICINA.startswith("#"), T.OFICINA)

    r1 = T.crear("PRJ-1", "G", "Pick up the keys", "u1")
    chk("sin For ni By: como antes, de todos y sin fecha (14 valores, los dos últimos vacíos)",
        r1 == (True, "TSK-0001") and len(W.filas[0]) == 14 and W.filas[0][12:] == ["", ""], (r1, W.filas))
    r2 = T.crear("PRJ-1", "G", "Call the builder", "u1", para=T.OFICINA, vence="2026-12-19")
    chk("For Office, by 19/12: «#office» y la fecha en ISO", r2[0] and W.filas[1][12:] == ["#office", "2026-12-19"],
        (r2, W.filas[-1]))
    r3 = T.crear("PRJ-1", "G", "Bring the brackets", "u1", para="u2", vence="19/12/2026")
    chk("For una persona de la cuadrilla, la fecha tecleada DD/MM/YYYY: guardada en ISO",
        r3[0] and W.filas[2][12:] == ["u2", "2026-12-19"], (r3, W.filas[-1]))
    r4 = T.crear("PRJ-1", "G", "Today's one", "u1", vence=HOY)
    chk("By HOY vale (un `date`, como lo da el `date_input`)", r4[0] and W.filas[3][13] == "2026-12-14",
        (r4, W.filas[-1]))
    _n, _abre = len(W.filas), ABRE[0]
    _mal = [T.crear("PRJ-1", "G", "A", "u1", para="intruso"),
            T.crear("PRJ-2", "G", "B", "u1", para="u1"),
            T.crear("PRJ-1", "G", "C", "u1", vence="2026-12-13"),
            T.crear("PRJ-1", "G", "D", "u1", vence="31/02/2026")]
    chk("rechaza: alguien de fuera de la cuadrilla, una obra sin esa persona, una fecha pasada y una que no existe",
        [m[0] for m in _mal] == [False] * 4 and "crew" in _mal[0][1] and "crew" in _mal[1][1]
        and "already passed" in _mal[2][1] and "not valid" in _mal[3][1], _mal)
    chk("⚠️ …SIN abrir la hoja ni escribir (trampa 59: abrirla la migra)", len(W.filas) == _n and ABRE[0] == _abre,
        (len(W.filas), ABRE[0], _abre))

    r_of = {"AssignedTo": "#office", "Due": "2026-12-10", "Done": ""}
    chk("«Mine» de la oficina: lo de «For Office»; del campo, no", T.es_mia(r_of, "Admin2", True)
        and not T.es_mia(r_of, "u1", False))
    chk("«Mine» de una persona: lo que es PARA ella; lo de todos, de nadie; lo de otra, tampoco de la oficina",
        T.es_mia({"AssignedTo": "u1"}, "u1") and not T.es_mia({"AssignedTo": ""}, "u1", True)
        and not T.es_mia({"AssignedTo": "u1"}, "u2", True) and not T.es_mia({"AssignedTo": "u1"}, "", False))
    chk("días tarde: 4 si pasó (pendiente); 0 hecha, hoy, futura o sin fecha",
        [T.dias_tarde(r, HOY) for r in (r_of, dict(r_of, Done="YES"), dict(r_of, Due="2026-12-14"),
                                         dict(r_of, Due="2026-12-20"), dict(r_of, Due=""))] == [4, 0, 0, 0, 0])
    chk("la cuadrilla, de `FieldAssigned` (con espacios y «;» de más); sin obra, nadie",
        T.cuadrilla({"FieldAssigned": " u1 ; u2;"}) == ["u1", "u2"] and T.cuadrilla(None) == [])

    W.filas[:] = [fila("TSK-0001", para="#office", vence="2026-12-20", texto="later"),
                  fila("TSK-0002", para="#office", texto="no date"),
                  fila("TSK-0003", para="#office", vence="2026-12-10", texto="overdue"),
                  fila("TSK-0004", para="#office", hecha="YES"),
                  fila("TSK-0005", para="#office", activa="NO"),
                  fila("TSK-0006", para="#office", grupo="OTRA"),
                  fila("TSK-0007", para="u1", vence="2026-12-18"),
                  fila("TSK-0008", para="", texto="everyone"),
                  fila("TSK-0009", para="#office", texto=" "),
                  fila("TSK-0010", para="u1", pid="PRJ-2"),
                  fila("TSK-0011", para="u1", hecha="YES"),
                  fila("TSK-0012", para="u1", vence="2026-12-11")]
    chk("las de la oficina de la empresa: pendientes, activas, con texto y de ESTE grupo; la que vence antes primero",
        [r["ID"] for r in T.para_oficina("G")] == ["TSK-0003", "TSK-0001", "TSK-0002"],
        [r["ID"] for r in T.para_oficina("G")])
    chk("las de una persona en una obra: pendientes, de esa obra, la que vence antes primero",
        [r["ID"] for r in T.para_persona("PRJ-1", "u1")] == ["TSK-0012", "TSK-0007"],
        [r["ID"] for r in T.para_persona("PRJ-1", "u1")])

    # ═════════════════════════════════════════════════════════════════════════════════════════════════════════════
    sec("2. La línea de cada tarea (`tareas_ui.linea_para_por`)")
    A.list_users = lambda grupo=None: [{"User": "u2", "Name": "Beto Dos"}, {"User": "u3", "Name": "Ana *B*"}]
    chk("los días de la semana, los del Home (`operaciones_ui.DIAS`)", TU._DIAS == OU.DIAS)
    _casos = [({"AssignedTo": "#office", "Due": "2026-12-10"}, "Admin2", "**For Office** · :red[by Thu 10/12 · 4 d late]"),
              ({"AssignedTo": "u1", "Due": "2026-12-14"}, "u1", "**For you** · :orange[due today]"),
              ({"AssignedTo": "u2", "Due": "2026-12-19"}, "u1", "**For Beto Dos** · by Sat 19/12"),
              ({"AssignedTo": "", "Due": "2027-01-05"}, "u1", "by 05/01/2027"),
              ({"AssignedTo": "", "Due": ""}, "u1", ""),
              ({"AssignedTo": "#office", "Due": "2026-12-10", "Done": "YES"}, "u1", "**For Office**"),
              ({"AssignedTo": "u3"}, "u1", r"**For Ana \*B\***")]
    for r, u, esperado in _casos:
        _l = TU.linea_para_por(r, u, HOY)
        chk(f"{r} → «{esperado}»", _l == esperado, _l)

    # ═════════════════════════════════════════════════════════════════════════════════════════════════════════════
    sec("3. La pantalla de To-do (AppTest, el módulo REAL y la hoja sustituida)")
    APP = FAKE + r'''
import sys
from datetime import date, datetime
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
ss = st.session_state
st.session_state.setdefault("auth", {"usuario": ss.get("_u", "campo000"), "nombre": "X",
                                     "rol": ss.get("_rol", "field"), "grupo": "cliente1"})
from core import auth, clock, flash, hojas, projects, tareas as T, tareas_ui as TU
clock.today = lambda *a, **k: date(2026, 12, 14)
clock.now = lambda *a, **k: datetime(2026, 12, 14, 9, 0)
if "_hoja" not in ss:
    ss["_hoja"] = HojaFalsa(T.HEADERS)
T._ws = lambda: ss["_hoja"]
T._records = lambda: ss["_hoja"].get_all_records()
T._invalidate = lambda: None
if "_hoja_com" not in ss:
    ss["_hoja_com"] = HojaFalsa(T.HEADERS_COM)
T._ws_com = lambda: ss["_hoja_com"]
T._registros_com = lambda: ss["_hoja_com"].get_all_records()
T._invalidate_com = lambda: None
T.is_configured = lambda: True
hojas.siguiente_id_libre = lambda pref, n, propia=None, ancho=4: "%s%04d" % (pref, n + 1)
projects.get_project = lambda pid: {"ID": pid, "Name": "Obra", "FieldAssigned": "campo000;helper 1"}
auth.list_users = lambda grupo=None: [{"User": "campo000", "Name": "Carlos Campo"},
                                      {"User": "helper 1", "Name": "Helena Uno"},
                                      {"User": "Admin2", "Name": "Bobo"}]
flash.mostrar()
TU.render("PRJ-9001", "cliente1", ss["auth"]["usuario"], gestor=bool(ss.get("_gestor")),
          key_prefix=ss.get("_kp", "fld"))
'''

    def w_(lista, key):
        return next((x for x in lista if x.key == key), None)

    def todo(at):
        return [m.value for m in at.markdown] + [c.value for c in at.caption] + \
            [str(x.value) for x in list(at.success) + list(at.warning) + list(at.error) + list(at.info)]

    def pendientes(at):
        return [c.key.rsplit("_", 1)[1] for c in at.checkbox if c.key.startswith("%s_tdp_" % c.key.split("_")[0])]

    at = AppTest.from_string(APP, default_timeout=90).run()
    _for, _by = w_(at.selectbox, "fld_td_for_PRJ-9001_0"), w_(at.date_input, "fld_td_by_PRJ-9001_0")
    chk("se pinta, con «For» y «By» en la caja de apuntar", not at.exception and _for is not None and _by is not None,
        [e.value for e in at.exception][:1])
    chk("«For»: Everyone (por defecto), Office y la cuadrilla de la obra, por su NOMBRE (yo, «Me»)",
        _for is not None and list(_for.options) == ["Everyone", "Office", "Me", "Helena Uno"] and _for.value == "",
        _for and (list(_for.options), _for.value))
    chk("«By»: vacía, desde HOY y DD/MM/YYYY", _by is not None and _by.value is None
        and _by.min == date(2026, 12, 14) and _by.proto.format == "DD/MM/YYYY", _by and (_by.value, _by.min))
    # trampa 58: los campos del formulario, justo antes del clic de envío
    w_(at.text_input, "fld_td_new_PRJ-9001_0").input("Call the builder")
    w_(at.selectbox, "fld_td_for_PRJ-9001_0").set_value(T.OFICINA)
    w_(at.date_input, "fld_td_by_PRJ-9001_0").set_value(date(2026, 12, 19))
    w_(at.button, "fld_td_add_PRJ-9001").click()
    at.run()
    _h = at.session_state["_hoja"]
    chk("apuntar con For Office y By 19/12: la fila lo lleva", len(_h.filas) == 1
        and _h.filas[0][3] == "Call the builder" and _h.filas[0][12:] == ["#office", "2026-12-19"], _h.filas)
    _f1, _b1 = w_(at.selectbox, "fld_td_for_PRJ-9001_1"), w_(at.date_input, "fld_td_by_PRJ-9001_1")
    chk("…y la caja nace otra vez: «Everyone» y sin fecha", _f1 is not None and _f1.value == ""
        and _b1 is not None and _b1.value is None, _f1 and (_f1.value, _b1 and _b1.value))
    chk("la tarea dice para quién y para cuándo, delante de quién la apuntó",
        any(x.startswith("**For Office** · by Sat 19/12 · Added by Carlos Campo · 14/12/2026") for x in todo(at)),
        todo(at))
    _h.filas += [fila("TSK-0002", "PRJ-9001", "Fix the sill", "Admin2", "cliente1", para="campo000", vence="2026-12-10"),
                 fila("TSK-0003", "PRJ-9001", "Helena's", "Admin2", "cliente1", para="helper 1"),
                 fila("TSK-0004", "PRJ-9001", "For all", "campo000", "cliente1")]
    at.run()
    _r = w_(at.radio, "cpxseg_fld_tdf_PRJ-9001")
    chk("«All (4) / Mine (1)» para el campo", _r is not None and list(_r.options) == ["All (4)", "Mine (1)"]
        and _r.value == "all", _r and list(_r.options))
    chk("la suya, pasada: «For you» y en rojo con los días",
        any(x.startswith("**For you** · :red[by Thu 10/12 · 4 d late] · Added by Bobo") for x in todo(at)), todo(at))
    _r.set_value("mine")
    at.run()
    chk("«Mine»: solo la suya", pendientes(at) == ["TSK-0002"], pendientes(at))
    _sd = w_(at.selectbox, "fld_td_del_PRJ-9001")
    chk("…y «Delete a task» sigue ofreciendo TODAS las que escribió (no solo las filtradas)",
        _sd is not None and sorted(_sd.options) == ["Call the builder", "For all"], _sd and _sd.options)
    at2 = AppTest.from_string(APP, default_timeout=90)
    at2.session_state["_u"], at2.session_state["_rol"] = "Admin2", "administrator"
    at2.session_state["_gestor"], at2.session_state["_kp"] = True, "adm"
    at2.session_state["_hoja"] = _h
    at2.run()
    _r2 = w_(at2.radio, "cpxseg_adm_tdf_PRJ-9001")
    chk("la oficina: «Mine (1)», la de «For Office»", _r2 is not None and list(_r2.options) == ["All (4)", "Mine (1)"],
        _r2 and list(_r2.options))
    _r2.set_value("mine")
    at2.run()
    chk("…y con «Mine», solo esa", pendientes(at2) == ["TSK-0001"], pendientes(at2))
    at3 = AppTest.from_string(APP, default_timeout=90)
    at3.session_state["_u"] = "nadie"
    at3.session_state["_hoja"] = _h
    at3.session_state["cpxseg_fld_tdf_PRJ-9001"] = "mine"
    at3.run()
    chk("con «Mine» y nada para mí: «Nothing pending for you.»", pendientes(at3) == []
        and any("Nothing pending for you." in x for x in todo(at3)), todo(at3))

    # ═════════════════════════════════════════════════════════════════════════════════════════════════════════════
    sec("4. El Home: «Needs you today»")
    # ⚠️ trampa 48: los guiones de AppTest corren en ESTE proceso y dejan puesto lo que sustituyen (la hoja de To-do)
    T._ws, T._records, T._invalidate = _ws, (lambda: W.get_all_records()), (lambda: None)
    clock.today = lambda *a, **k: HOY
    for _m, _n in ((O, "atrasadas"), (AU, "pendientes"), (CO, "pendientes"), (I, "list_facturas"), (J, "list_jobs"),
                   (WA, "esperan"), (WA, "sin_respuesta")):
        setattr(_m, _n, lambda *a, **k: [])
    AL._alarmas_visibles = lambda: []
    I.estado_cobro = lambda f: ""
    F.precio_trabajo = lambda j: 0.0
    AD.nombres_usuarios = lambda: {"u1": "Ana Uno"}
    FILAS = [{"pid": "PRJ-1", "nombre": "Ryde Shopping Centre — Lift 3", "sig": {"tono": ""}}]
    D = {"alarmas": [], "vencidos": [], "near_miss": [], "cred_venc": [], "partes_por_revisar": [], "sin_asignar": []}
    W.filas[:] = [fila("TSK-0001", para="#office", vence="2026-12-20", texto="Order the *rails*"),
                  fila("TSK-0002", para="#office", vence="2026-12-10", texto="Call the builder"),
                  fila("TSK-0003", para="#office", grupo="OTRA"),
                  fila("TSK-0004", para="u1")]
    items, limpio = OU.necesita("G", FILAS, D)
    _t = next((x for x in items if x["slug"] == "tareas"), None)
    _CORTO = OU.corto("Ryde Shopping Centre — Lift 3")    # el nombre corto de la obra, como en las otras filas
    chk("…(la sonda: el nombre corto existe y no es el entero)", bool(_CORTO) and _CORTO != "Ryde Shopping Centre — Lift 3")
    chk("la fila «tareas»: «2 To-do tasks for the office» (las de OTRA empresa no cuentan)",
        _t is not None and _t["frase"] == "2 To-do tasks for the office", _t and _t["frase"])
    chk("…en ROJO (una pasó su fecha), con el verbo «Tick off»", _t is not None and _t["tono"] == "rojo"
        and _t["icono"].startswith(":red[") and _t["verbo"] == "Tick off", _t and (_t["tono"], _t["icono"]))
    chk("…la que vence antes primero, con su obra, y el texto ESCAPADO (va en la etiqueta de un botón)",
        _t is not None and [c["ID"] for c in _t["casos"]] == ["TSK-0002", "TSK-0001"]
        and _t["detalle"] == r"Call the builder · %s · Order the \*rails\* · %s" % (_CORTO, _CORTO),
        _t and _t["detalle"])
    _abre = []
    OU._abrir_obra = lambda pid: _abre.append(pid)
    st.session_state.pop("_prj_sec_pending", None)
    _t["irs"][0]()
    chk("tocar una: su obra, en To-do", _abre == ["PRJ-1"] and st.session_state.get("_prj_sec_pending") == "✅ Tareas",
        (_abre, st.session_state.get("_prj_sec_pending")))
    chk("…y el panel existe (`necesita_ui.PANELES`)", NU.PANELES.get("tareas") is NU._p_tareas)
    W.filas[1][13] = "2026-12-16"
    items, limpio = OU.necesita("G", FILAS, D)
    _t = next((x for x in items if x["slug"] == "tareas"), None)
    chk("sin ninguna pasada: en ámbar", _t is not None and _t["tono"] == "ambar" and _t["icono"].startswith(":orange["),
        _t and _t["tono"])
    W.filas[:] = [fila("TSK-0004", para="u1")]
    items, limpio = OU.necesita("G", FILAS, D)
    chk("sin ninguna de la oficina: sin fila, y «office tasks» en «All clear»",
        not any(x["slug"] == "tareas" for x in items) and "office tasks" in limpio, (len(items), limpio))
    W.filas[:] = [fila("TSK-0002", para="#office", vence="2026-12-10", texto="Call the builder")]
    chk("es de la empresa: la misma tarea, en su obra y su grupo; de otra empresa u otra obra, no",
        NU.es_del_grupo({"a": "tarea", "id": "TSK-0002", "pid": "PRJ-1"}, "G")
        and not NU.es_del_grupo({"a": "tarea", "id": "TSK-0002", "pid": "PRJ-1"}, "OTRA")
        and not NU.es_del_grupo({"a": "tarea", "id": "TSK-0002", "pid": "PRJ-9"}, "G"))
    _ll = []
    T.marcar = lambda *a: (_ll.append(a), (True, ""))[1]
    st.session_state["auth"] = {"usuario": "Admin2", "rol": "administrator", "grupo": "G"}
    _res = NU._hacer({"a": "tarea", "id": "TSK-0002", "pid": "PRJ-1"}, "G")
    chk("«Done»: `tareas.marcar` de la tarea, HECHA y por quien está en la sesión; «Task ticked off.»",
        _ll == [("TSK-0002", "PRJ-1", True, "Admin2")] and _res == (True, "Task ticked off."), (_ll, _res))
    T.marcar = lambda *a: (False, "Could not save it.")
    chk("…y si falla, lo dice", NU._hacer({"a": "tarea", "id": "TSK-0002", "pid": "PRJ-1"}, "G")
        == (False, "Could not save it."))
    GUION = r'''
import sys
from datetime import date
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
from core import admin_digest as AD, clock, projects as P, necesita_ui as NU
clock.today = lambda *a, **k: date(2026, 12, 14)
P.get_project = lambda pid: {"ID": pid, "Name": "Ryde Shopping Centre — Lift 3"}
AD.nombres_usuarios = lambda: {"u1": "Ana Uno"}
NU._p_tareas({"ID": "TSK-0002", "ProjectID": "PRJ-1", "Text": "Call <b>the</b> builder", "CreatedBy": "u1",
              "Due": "2026-12-10", "AssignedTo": "#office"}, "G", "kt")
'''
    at4 = AppTest.from_string(GUION, default_timeout=60).run()
    _md = " | ".join(str(m.value) for m in at4.markdown)
    chk("el panel: el texto ESCAPADO, la obra, para cuándo con los días y quién la apuntó",
        not at4.exception and "Call &lt;b&gt;the&lt;/b&gt; builder" in _md
        and OU.corto("Ryde Shopping Centre — Lift 3") + " · by 10/12/2026 · 4 d late · added by Ana Uno" in _md,
        ([e.value for e in at4.exception][:1], _md))
    _bt = w_(at4.button, "kt_ok")
    chk("…y «Done»", _bt is not None and "Done" in str(_bt.label), _bt and _bt.label)
    _bt.click()
    at4.run()
    chk("⚠️ «Done» solo APUNTA la acción (diferida, trampa 37)",
        at4.session_state[NU.ACCION] == {"a": "tarea", "id": "TSK-0002", "pid": "PRJ-1"}
        if NU.ACCION in at4.session_state else False)

    # ═════════════════════════════════════════════════════════════════════════════════════════════════════════════
    sec("5. El campo: «n tasks for you» en su obra")
    GUION_C = FAKE + r'''
import sys
from datetime import date
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
from core import clock, tareas as T, tareas_ui as TU
clock.today = lambda *a, **k: date(2026, 12, 14)
ss = st.session_state
T._records = lambda: ss["_filas"]
def _clic(pid):
    ss["_clic"] = pid
ss["_n"] = TU.boton_mias("PRJ-1", "u1", "G", key="kb", on_click=_clic, args=("PRJ-1",))
'''

    def regs(filas):
        return [dict(zip(T.HEADERS, f)) for f in filas]

    at5 = AppTest.from_string(GUION_C, default_timeout=60)
    at5.session_state["_filas"] = regs([fila("TSK-1", para="u1", vence="2026-12-10"), fila("TSK-2", para="u1"),
                                        fila("TSK-3", para="u2"), fila("TSK-4", para="u1", hecha="YES")])
    at5.run()
    _b = w_(at5.button, "kb")
    chk("dos para mí, una pasada: «2 tasks for you · 1 late»", not at5.exception and _b is not None
        and str(_b.label) == ":material/checklist: **2 tasks for you · :red[1 late]**  ›"
        and at5.session_state["_n"] == 2, _b and _b.label)
    _b.click()
    at5.run()
    chk("…y tocarlo llama a lo suyo con la obra", at5.session_state["_clic"] == "PRJ-1")
    at6 = AppTest.from_string(GUION_C, default_timeout=60)
    at6.session_state["_filas"] = regs([fila("TSK-2", para="u1")])
    at6.run()
    chk("una: «1 task for you», sin «late»", str(w_(at6.button, "kb").label) == ":material/checklist: **1 task for you**  ›")
    at7 = AppTest.from_string(GUION_C, default_timeout=60)
    at7.session_state["_filas"] = regs([fila("TSK-3", para="u2"), fila("TSK-5", para="#office")])
    at7.run()
    chk("ninguna para mí: ningún botón", w_(at7.button, "kb") is None and at7.session_state["_n"] == 0)
    from core import projects_ui as PU
    st.session_state.pop("cpxseg_fld_sec", None)
    PU._ir_tareas_mias_campo("PRJ-1")
    chk("el botón abre To-do con «Mine»", st.session_state.get("cpxseg_fld_sec") == "✅ Tareas"
        and st.session_state.get(TU.clave_filtro("fld", "PRJ-1")) == "mine"
        and TU.clave_filtro("fld", "PRJ-1") == "cpxseg_fld_tdf_PRJ-1")
    _rf = funcion(ast.parse(fuente("core/projects_ui.py")), "render_field_projects")
    _calls = [n for n in ast.walk(_rf) if isinstance(n, ast.Call)]
    _bm = next((n for n in _calls if ast.unparse(n.func).endswith("boton_mias")), None)
    _eq = next((n for n in _calls if ast.unparse(n.func) == "_equipos_en_obra_campo"), None)
    _rad = next((n for n in _calls if ast.unparse(n.func) == "st.radio"
                 and any(k.arg == "key" and ast.unparse(k.value) == "'cpxseg_fld_sec'" for k in n.keywords)), None)
    chk("en la obra de My projects: tras los equipos en obra y ANTES del selector de secciones, con su clave",
        _bm is not None and _eq is not None and _rad is not None and _eq.lineno < _bm.lineno < _rad.lineno
        and any(k.arg == "key" and "fld_td_mias_" in ast.unparse(k.value) for k in _bm.keywords)
        and any(k.arg == "on_click" and ast.unparse(k.value) == "_ir_tareas_mias_campo" for k in _bm.keywords),
        (_bm and _bm.lineno, _eq and _eq.lineno, _rad and _rad.lineno))
    _ops = next((n.value for n in ast.walk(_rf) if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "_opts"
                 and isinstance(n.value, ast.List)), None)
    _ol = [e.value for e in _ops.elts] if _ops is not None else []
    chk("«To-do» está en las secciones del campo, también en una localización interna (que pierde la primera)",
        "✅ Tareas" in _ol[1:], _ol)

    # ═════════════════════════════════════════════════════════════════════════════════════════════════════════════
    sec("6. El asistente: «for» y «by» en las tareas abiertas")
    AD.nombres_usuarios = lambda: {"u2": "Beto Dos"}
    ctx = {"usuario": "u1", "grupo": "G"}
    _pf = [CT._para_y_fecha(r, ctx) for r in ({"AssignedTo": "#office", "Due": "2026-12-10"}, {"AssignedTo": "u1"},
                                              {"AssignedTo": "u2", "Due": "2026-12-19"}, {})]
    chk("la oficina, tú, el NOMBRE de otra persona, la fecha DD/MM/YYYY y los días tarde; sin nada, nada",
        _pf == [{"for": "the office", "by": "10/12/2026", "days_late": 4}, {"for": "you"},
                {"for": "Beto Dos", "by": "19/12/2026"}, {}], _pf)
    _do = funcion(ast.parse(fuente("core/chat_tools.py")), "_detalle_obra")
    chk("…en `todo_open` de la obra", _do is not None and "_para_y_fecha(r, ctx)" in ast.unparse(_do))

    # ═════════════════════════════════════════════════════════════════════════════════════════════════════════════
    sec("7. Lo estático")
    _tu = ast.parse(fuente("core/tareas_ui.py"))
    _form = next((n for n in ast.walk(_tu) if isinstance(n, ast.Call) and ast.unparse(n.func) == "st.form"
                  and "td_form" in ast.unparse(n.args[0])), None)
    chk("el formulario de apuntar, sin Enter (tres campos, trampa 46)", _form is not None
        and any(k.arg == "enter_to_submit" and ast.unparse(k.value) == "False" for k in _form.keywords))
    _sin = [ast.unparse(n)[:80] for n in ast.walk(_tu) if isinstance(n, ast.Call)
            and ast.unparse(n.func).endswith(("button", "form_submit_button"))
            and not any(k.arg == "key" for k in n.keywords)]
    chk("todo botón de To-do lleva `key=` (trampa 39)", not _sin, _sin)
    _mig = os.path.join(os.path.dirname(RAIZ), "guardianes", "sueltos", "migrar_v747_tareas.py")
    chk("la migración de la cabecera está guardada (`sueltos/migrar_v747_tareas.py`)", os.path.exists(_mig))
finally:
    devuelve()
    for _k in ("auth", "_prj_sec_pending", "cpxseg_fld_sec", "cpxseg_fld_tdf_PRJ-1"):
        st.session_state.pop(_k, None)

print("\n=== %d OK · %d FALLOS ===" % (N_OK[0], len(FALLOS)))
if FALLOS:
    for f in FALLOS:
        print("  · " + f)
    sys.exit(1)
print("TODO OK")
