# -*- coding: utf-8 -*-
"""v733 · «Needs you today» se RESUELVE en el Home (decisión del usuario sobre la maqueta del 07/12/2026: «que cada
opción despliegue una forma rápida de resolver… algunas se pueden resolver sin abandonar el home»; «Si me gusta dale»).

A   Las filas de siempre (`operaciones_ui.necesita`) llevan su slug, sus casos, el enlace de cada uno y su verbo; la
    de las alarmas cuenta ALARMAS (decía «1 field alarm open» con 2 en la obra, y al desplegarla salían 2).
B   `core/necesita_ui`: una fila abierta cada vez, cada caso con su acción, y cada acción es la MISMA función que su
    pantalla, DIFERIDA (trampa 37) y con la empresa mirada otra vez al hacerla (trampa 55). Se EJECUTA con AppTest y
    se pulsa cada botón (las escrituras, sustituidas por un apunte).
C   D1 (decisión del usuario): un near miss deja de contar cuando se resuelve SU alarma (`prestart.alarmas_de_near_miss`).
D   `orders.nueva_fecha` (la única función nueva: en Projects no había dónde apuntar la fecha nueva del proveedor).
E   El estilo: la raya de cada fila, solo en la fila (no bajo cada campo del panel); el verbo, 118 px (86 en el móvil).

Sin red ni escrituras: lo sustituido se guarda al principio y se devuelve al acabar (trampa 48).
"""
import ast
import io
import os
import re
import sys
from datetime import date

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
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8").read()


def funcion(arbol, nombre):
    return next((n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name == nombre), None)


def llamadas(nodo) -> list:
    return [ast.unparse(n.func) for n in ast.walk(nodo) if isinstance(n, ast.Call)] if nodo is not None else []


NU_SRC, OU_SRC = fuente("core/necesita_ui.py"), fuente("core/operaciones_ui.py")
NU_T, OU_T = ast.parse(NU_SRC), ast.parse(OU_SRC)

from core import clock                                                          # noqa: E402
from core import operaciones_ui as OU                                           # noqa: E402
from core import necesita_ui as NU                                              # noqa: E402
from core import admin_digest as AD, alerts as AL, orders as O                  # noqa: E402
from core import ausencias as AU, correcciones as CO, invoices as I            # noqa: E402
from core import jobs as J, whatsapp as WA, prestart as PS, credentials as CR  # noqa: E402
from core import projects as P, auth, expenses as E, daily_log_ui as DLU       # noqa: E402
from core import finance as F                                                   # noqa: E402

_G = {}


def guarda(mod, *nombres):
    for n in nombres:
        _G[(mod, n)] = getattr(mod, n)


def devuelve():
    for (mod, n), f in _G.items():
        setattr(mod, n, f)


guarda(clock, "today", "now")
guarda(AD, "nombres_usuarios", "group_digest")
guarda(AL, "_alarmas_visibles", "is_configured", "open_counts_all", "seguridad_abiertas_por_obra", "_admins_and_owners")
guarda(O, "atrasadas", "_ws", "_invalidate")
guarda(AU, "pendientes")
guarda(CO, "pendientes")
guarda(I, "list_facturas", "estado_cobro")
guarda(J, "list_jobs")
guarda(WA, "esperan", "sin_respuesta")
guarda(PS, "list_prestarts")
guarda(CR, "is_configured", "list_group")
guarda(P, "list_projects", "delays_for", "project_hours_bulk")
guarda(auth, "list_users")
guarda(E, "is_configured")
guarda(DLU, "partes_para_la_oficina", "_propuestas")
guarda(F, "precio_trabajo")
# lo que sustituye el guion de AppTest (corre en ESTE proceso: trampa 48)
from core import flash as FL, projects_ui as PU, ausencias_ui as AUI, correcciones_ui as CUI   # noqa: E402
from core import chat_tools as CT, daily_log as DL, whatsapp_ui as WAU, clientes as CL          # noqa: E402
guarda(FL, "exito", "error")
guarda(AL, "resolve_alert", "notify_change")
guarda(O, "list_group", "marcar_recibida", "nueva_fecha")
guarda(P, "get_project", "update_project")
guarda(I, "registrar_cobro")
guarda(J, "cuadrilla", "franja", "cerrar", "programar")
guarda(CR, "update", "upload_file")
guarda(PU, "_field_users", "_etq_us", "_avisar_asignados", "_diagnostico")
guarda(CO, "nomina_de", "list_group")
guarda(DL, "partes")
guarda(WAU, "tarjeta", "_obras")
guarda(CL, "list_clientes")
guarda(AUI, "decidir")
guarda(CUI, "hacer")
guarda(CT, "_confirmar_asignacion")
guarda(OU, "revisar")

try:
    # ═════════════════════════════════════════════════════════════════════════════════════════════════════════════
    print("A. Las filas: slug, casos, enlace de cada uno y su verbo")
    clock.today = lambda *a, **k: date(2026, 12, 8)
    AD.nombres_usuarios = lambda: {"u2": "Beto Dos"}
    O.atrasadas = lambda g: [{"ID": "ORD-1", "ProjectID": "P2", "Description": "Rails", "dias": 5}]
    AU.pendientes = lambda g: [{"ID": "AUS-1", "Name": "Ceci", "Type": "vacaciones"}]
    CO.pendientes = lambda g: [{"ID": "CO-1", "Name": "Ana", "Project": ""}]
    I.list_facturas = lambda g: [{"ID": "F6", "Number": "0006", "ClientName": "C1", "Total": 250, "Collected": 0},
                                 {"ID": "F7", "Number": "0007", "ClientName": "C1", "Total": 99, "Collected": 0}]
    I.estado_cobro = lambda f: "vencida" if f["ID"] == "F6" else "pendiente"
    J.list_jobs = lambda g: [{"ID": "JOB-1", "Name": "Delivery", "ParentID": "", "Status": "Done"}]
    F.precio_trabajo = lambda j: 800.0
    WA.esperan = lambda g: [{"ItemID": "W1", "ProjectID": "P2", "Summary": "Day 80", "Sender": "Vic"}]
    WA.sin_respuesta = lambda g: [{"ItemID": "Q1", "ProjectID": "", "Sender": "Mick", "horas": 5}]
    _alv = []

    def _alarmas_vis():
        _alv.append(1)
        return [{"ID": "A1", "ProjectID": "P2", "Group": "G", "Type": "problema", "Status": "abierta", "Date": "2"},
                {"ID": "A0", "ProjectID": "P2", "Group": "G", "Type": "problema", "Status": "abierta", "Date": "1"},
                {"ID": "A2", "ProjectID": "P2", "Group": "G", "Type": "problema", "Status": "resuelta"},
                {"ID": "A3", "ProjectID": "P2", "Group": "G", "Type": "cambio", "Status": "abierta"},
                {"ID": "A4", "ProjectID": "P2", "Group": "OTRO", "Type": "problema", "Status": "abierta"},
                {"ID": "A5", "ProjectID": "P9", "Group": "G", "Type": "problema", "Status": "abierta"}]
    AL._alarmas_visibles = _alarmas_vis
    FILAS = [{"pid": "P2", "nombre": "Ryde Shopping Centre — Lift 3", "sig": {"actividad": "Shaft", "tono": "rojo"}},
             {"pid": "P1", "nombre": "Bondi Junction Tower — Lift 2", "sig": {"tono": ""}}]
    D = {"alarmas": [{"id": "P2", "nombre": "Ryde Shopping Centre — Lift 3", "n": 2}],
         "vencidos": [{"id": "P1", "nombre": "Bondi Junction Tower — Lift 2", "fin": "2026-10-21", "dias": -48}],
         "near_miss": [{"proyecto": "Ryde Shopping Centre — Lift 3", "fecha": "2026-12-08", "desc": "x", "id": "P2",
                        "ps": "PS-1", "autor": "u1", "drive_id": "", "archivo": "", "alarma": "A1"}],
         "cred_venc": [{"usuario": "u2", "tipo": "White Card", "vencimiento": "2026-11-19", "dias": -19, "id": "CR-1"}],
         "partes_por_revisar": [{"id": "P2", "nombre": "Ryde Shopping Centre — Lift 3", "log": "L1", "autor": "Ana",
                                 "dias": 3}],
         "sin_asignar": [{"id": "P1", "nombre": "Bondi Junction Tower — Lift 2"}]}
    items, limpio = OU.necesita("G", FILAS, D)
    _s = {x["slug"]: x for x in items}
    chk("las 15 filas, cada una con su slug", sorted(_s) == sorted(
        ["alarmas", "pedidos", "paradas", "vencidos", "near_miss", "credenciales", "ausencias", "correcciones", "partes",
         "facturas", "sin_asignar", "jobs_hechos", "whatsapp", "preguntas"]), sorted(_s))
    chk("…y cada slug tiene su panel (y ningún panel sobra: también «jobs_programar»)",
        # v747 · al día: «tareas» (las de To-do «For Office», D1) solo sale con tareas de la oficina, y aquí no hay
        # (la prueba verif_v747 § 4 con su hoja sustituida)
        # v756 · y «vencen_pronto» (nivel bajo, #16): solo con credenciales a 31-60 días, y aquí no hay
        set(_s) <= set(NU.PANELES) and set(NU.PANELES) - set(_s) == {"jobs_programar", "tareas", "vencen_pronto"},
        set(NU.PANELES) ^ set(_s))
    chk("⚠️ la frase de las alarmas cuenta ALARMAS: «2 field alarms open» (una fila por obra, 2 en ella)",
        _s["alarmas"]["frase"] == "2 field alarms open" and "2 open" in _s["alarmas"]["detalle"], _s["alarmas"]["frase"])
    chk("…y sus casos se leen SOLO al desplegar (una función; ninguna lectura al pintar la fila)",
        callable(_s["alarmas"]["casos"]) and not _alv, (_s["alarmas"]["casos"], len(_alv)))
    _ca = NU.casos_de(_s["alarmas"])
    chk("…al desplegar: las abiertas, de las obras de la fila, de la empresa y que le piden algo a la oficina, por fecha",
        [a["ID"] for a in _ca] == ["A0", "A1"], [a["ID"] for a in _ca])
    chk("cada fila, tantos enlaces («Open … ›») como items, y casos alineados con ellos (menos las alarmas)",
        all(len(x["irs"]) == (1 if x["slug"] == "alarmas" else len(x["casos"])) for x in items),
        {x["slug"]: (len(x["irs"]), len(x["casos"]) if not callable(x["casos"]) else "f") for x in items})
    chk("los casos son los objetos de su pantalla: el pedido con su obra, la factura con lo que debe, la credencial con su "
        "ID y su nombre", _s["pedidos"]["casos"][0]["_obra"] == "Ryde Shopping Centre — Lift 3"
        and _s["facturas"]["casos"] == [dict(I.list_facturas("G")[0], _debe=250.0)]
        and _s["credenciales"]["casos"][0]["id"] == "CR-1" and _s["credenciales"]["casos"][0]["nombre"] == "Beto Dos",
        (_s["pedidos"]["casos"], _s["facturas"]["casos"]))
    chk("los verbos de la maqueta aprobada", {k: x["verbo"] for k, x in _s.items()} == {
        "alarmas": "Resolve", "pedidos": "Chase", "paradas": "See", "vencidos": "New date", "near_miss": "Read",
        "credenciales": "Renew", "ausencias": "Decide", "correcciones": "Decide", "partes": "Confirm",
        "facturas": "Collect", "sin_asignar": "Assign", "jobs_hechos": "Close", "whatsapp": "Confirm",
        "preguntas": "See"}, {k: x["verbo"] for k, x in _s.items()})
    chk("el texto del enlace, con uno y con varios", _s["alarmas"]["abrir"] == ("Open the project", "Open in Projects")
        and _s["facturas"]["abrir"] == ("Open Invoices", "Open Invoices")
        and _s["jobs_hechos"]["abrir"] == ("Open the job", "Open Jobs")
        and _s["whatsapp"]["abrir"] == ("Open in WhatsApp", "Open WhatsApp"))
    chk("v727 · el trabajo hecho y aislado sigue diciendo «to close and invoice» con su precio",
        _s["jobs_hechos"]["frase"] == "1 job done — to close and invoice" and "$800" in _s["jobs_hechos"]["detalle"],
        _s["jobs_hechos"])
    _r = [x["slug"] for x in items]
    chk("lo rojo primero (y la pregunta del constructor es roja)",
        _r.index("preguntas") < _r.index("near_miss") and all(_r.index(a) < _r.index("near_miss")
                                                               for a in ("alarmas", "pedidos", "paradas", "vencidos")), _r)

    # ═════════════════════════════════════════════════════════════════════════════════════════════════════════════
    print("\nB. El cuadro EJECUTADO: una fila abierta cada vez, y cada botón con la función de su pantalla")
    from streamlit.testing.v1 import AppTest                                    # noqa: E402

    GUION = r'''
import sys
sys.path.insert(0, r"__RAIZ__")
import streamlit as st
from datetime import date, datetime
st.session_state["auth"] = {"rol": "administrator", "usuario": "adm", "nombre": "Adm", "grupo": "G"}
from core import (clock, flash, alerts as AL, orders as O, projects as P, projects_ui as PU, admin_digest as AD,
                  ausencias_ui as AUI, correcciones as CO, correcciones_ui as CUI, invoices as I, chat_tools as CT,
                  jobs as J, credentials as C, daily_log as DL, daily_log_ui as DLU, whatsapp_ui as WAU,
                  clientes as CL, finance as F, operaciones_ui as OU, necesita_ui as NU)
HOY = date(2026, 12, 8)
clock.today = lambda *a, **k: HOY
clock.now = lambda *a, **k: datetime(2026, 12, 8, 9, 30)
SS = st.session_state
def _rec(nombre, ret=(True, "hecho")):
    def f(*a, **k):
        SS.setdefault("_fk_ll", []).append((nombre, a, k))
        return ret
    return f
flash.exito = lambda m: SS.setdefault("_fk_flash", []).append(("ok", str(m)))
flash.error = lambda m: SS.setdefault("_fk_flash", []).append(("error", str(m)))
ALS = [{"ID": "A1", "ProjectID": "P2", "Group": "G", "Type": "problema", "Status": "abierta", "Message": "Door jammed",
        "CreatedBy": "u1", "Date": "2026-12-07 09:00"},
       {"ID": "A2", "ProjectID": "P2", "Group": "G", "Type": "problema", "Status": "abierta",
        "Message": "Near Miss/Hazard reported in the Pre-Start: bracket", "CreatedBy": "u1", "Date": "2026-12-08 07:00"}]
AL._alarmas_visibles = lambda: [dict(a) for a in ALS] + [dict(ALS[0], ID="A-OTRA", Group="OTRA")]
ORD = {"ID": "ORD-1", "ProjectID": "P2", "Group": "G", "Supplier": "Liftparts", "Description": "Rails",
       "Amount": "1240", "ExpectedDate": "2026-12-03", "Status": "pending", "dias": 5, "_obra": "Ryde L3"}
O.list_group = lambda g, est=None: [dict(ORD)]
PRJS = [{"ID": "P%d" % i, "Name": "Obra %d" % i, "FieldAssigned": "", "StartDate": "2026-10-01",
         "EndDateEst": "2026-10-21"} for i in range(1, 8)]
PRJS[0].update({"FieldAssigned": "u1;u2"})
PRJS[2].update({"RequiredCerts": "White Card", "EndDateEst": "2027-01-10"})
P.list_projects = lambda grupo=None, **k: [dict(p) for p in PRJS]
P.get_project = lambda pid: next((dict(p) for p in PRJS if p["ID"] == pid), None)
FACT = {"ID": "F6", "Number": "0006", "ClientName": "C1", "Total": 250, "Collected": 0, "ExpiryDate": "2026-11-20",
        "_debe": 250.0}
I.list_facturas = lambda g: [dict(FACT)]
JOBS = [{"ID": "JOB-1", "Name": "Delivery", "ParentID": ""}, {"ID": "JOB-2", "Name": "Scaffold", "ParentID": "P1"},
        {"ID": "JOB-3", "Name": "Rails delivery", "ParentID": ""}]
J.list_jobs = lambda g, incluir_archivados=False: [dict(j) for j in JOBS]
F.precio_trabajo = lambda j: 800.0 if j.get("ID") == "JOB-1" else 0.0
J.cuadrilla = lambda j: ["u3"] if j.get("ID") == "JOB-3" else []
J.franja = lambda j: ("07:00", "15:00")
C.list_group = lambda g: [{"ID": "CR-1", "User": "u2", "Type": "White Card"}]
AD.nombres_usuarios = lambda: {"u1": "Ana Uno", "u2": "Beto Dos", "u3": "Ceci Tres"}
PU._field_users = lambda g: ["u1", "u2", "u3"]
PU._etq_us = lambda ls: {u: {"u1": "Ana Uno", "u2": "Beto Dos", "u3": "Ceci Tres"}.get(u, u) for u in ls}
PU._avisar_asignados = lambda *a, **k: SS.__setitem__("_fk_avisos", (a, k))
PU._diagnostico = lambda ps: {"paradas": [{"desde": date(2026, 12, 1)}]}
CO.nomina_de = lambda r, g: ""
CO.list_group = lambda g: []
DL.partes = lambda pid, autor=None, dia=None: [{"ID": "LOG-%d" % i, "ProjectID": pid} for i in (1, 2, 3)]
DLU._propuestas = lambda r, pid, grupo, usuario, kp, oficina=False: st.markdown("PARTE %s %s %s" % (r["ID"], pid, oficina))
WAU.tarjeta = lambda item, grupo, clave, pid_elegido="", obras=None: st.markdown(
    "TARJETA %s %s" % (item["ItemID"], "con obras" if obras is not None else "sin obras"))
WAU._obras = lambda g: {"P1": "Obra 1"}
CL.list_clientes = lambda g=None, incluir_inactivos=False: []
AL.resolve_alert = _rec("resolve_alert")
O.marcar_recibida = _rec("marcar_recibida")
O.nueva_fecha = _rec("nueva_fecha")
P.update_project = _rec("update_project")
AL.notify_change = _rec("notify_change", (True, "ALR-9"))
AUI.decidir = _rec("decidir")
CUI.hacer = _rec("hacer")
I.registrar_cobro = _rec("registrar_cobro")
CT._confirmar_asignacion = _rec("confirmar_asignacion")
J.cerrar = _rec("cerrar")
J.programar = _rec("programar")
C.update = _rec("cred_update")
def _subir(*a, **k):
    SS.setdefault("_fk_ll", []).append(("upload_file", a, k))
    return SS.get("_fk_subida", "DRIVE-1")
C.upload_file = _subir
def _irr(nombre):
    return lambda *a: SS.__setitem__("_fk_ir", nombre)
def _it(slug, verbo, tono, casos, n_items=None):
    n = n_items if n_items is not None else len(casos)
    return {"slug": slug, "icono": ":red[:material/notifications:]", "frase": "frase " + slug, "detalle": "det " + slug,
            "verbo": verbo, "tono": tono, "ir": _irr("TODOS:" + slug), "irs": [_irr("uno:%s:%d" % (slug, i)) for i in range(n)],
            "casos": casos, "abrir": ("Open the project", "Open in Projects")}
VENC = [{"id": "P%d" % i, "nombre": "Obra %d" % i, "fin": "2026-10-21", "dias": -48} for i in range(1, 8)]
ITEMS = [
    _it("alarmas", "Resolve", "rojo", lambda: [dict(a) for a in ALS], 1),
    _it("pedidos", "Chase", "rojo", [dict(ORD)]),
    _it("paradas", "See", "rojo", [{"pid": "P2", "nombre": "Obra 2", "sig": {"actividad": "Shaft Wiring", "tono": "rojo"}, "ps": {}},
                                   {"pid": "P9", "nombre": "Obra 9", "sig": {"actividad": "Rails", "tono": "rojo"}, "ps": {}}]),
    _it("vencidos", "New date", "rojo", VENC),
    _it("near_miss", "Read", "ambar", [{"proyecto": "Obra 2", "fecha": "2026-12-08", "desc": "bracket", "id": "P2",
                                        "ps": "PS-1", "autor": "u1", "drive_id": "", "archivo": "", "alarma": "A2"}]),
    _it("credenciales", "Renew", "ambar", [{"usuario": "u2", "tipo": "White Card", "vencimiento": "2026-11-19",
                                            "dias": -19, "id": "CR-1", "nombre": "Beto Dos"}]),
    _it("ausencias", "Decide", "ambar", [{"ID": "AUS-1", "User": "u3", "Name": "Ceci Tres", "Type": "vacaciones",
                                          "From": "2026-12-14", "To": "2026-12-18", "Days": "5", "Reason": ""}]),
    _it("correcciones", "Decide", "ambar", [{"ID": "CO-1", "User": "u1", "Name": "Ana Uno", "Field": CO.CAMPO_IN,
                                             "OldValue": "", "NewValue": "2026-12-07 07:00:00", "Project": ""}]),
    _it("partes", "Confirm", "ambar", [{"id": "P2", "nombre": "Obra 2", "log": "LOG-%d" % i, "autor": "Ana Uno",
                                        "desde": "2026-11-28", "dias": 10} for i in (1, 2, 3)]),
    _it("facturas", "Collect", "ambar", [dict(FACT)]),
    _it("sin_asignar", "Assign", "ambar", [{"id": "P3", "nombre": "Obra 3"}]),
    _it("jobs_hechos", "Close", "ambar", [dict(JOBS[0]), dict(JOBS[1])]),
    _it("jobs_programar", "Schedule", "ambar", [dict(JOBS[2])]),
    _it("whatsapp", "Confirm", "ambar", [{"ItemID": "W1", "ProjectID": "P1"}, {"ItemID": "W2", "ProjectID": ""},
                                         {"ItemID": "W3", "ProjectID": "P1"}]),
    _it("preguntas", "See", "rojo", [{"ItemID": "Q1", "ProjectID": "P1", "horas": 5}]),
]
# ⚠️ v769 · al día (INI-07): el cuadro pide `revisar` (lo mismo, y lo que NO se pudo mirar)
OU.revisar = lambda g, f, d: ([dict(x) for x in ITEMS], ["credentials"], [])
FILAS = [{"pid": "P1", "prev": date(2027, 1, 13), "av_x": 15.0}]
EQ = {"obras": [{"pid": "P9", "gente": ["Ana Uno"]}]}
NU.render("G", FILAS, {}, EQ)
'''.replace("__RAIZ__", RAIZ)

    def nuevo(todas=True, **kw):
        at = AppTest.from_string(GUION, default_timeout=120)
        at.session_state["_ops_todas"] = todas
        for k, v in kw.items():
            at.session_state[k] = v
        at.run()
        return at

    def ss(at, k, defecto=None):
        try:
            return at.session_state[k]
        except KeyError:
            return defecto

    def boton(at, key):
        return next((b for b in at.button if b.key == key), None)

    def clic(at, key):
        b = boton(at, key)
        if b is None:
            return None
        b.click()
        at.run()
        return at

    def ll(at, nombre):
        return [(a, k) for n, a, k in (ss(at, "_fk_ll") or []) if n == nombre]

    def flashes(at):
        return ss(at, "_fk_flash") or []

    def texto(at):
        return " | ".join(str(m.value) for m in at.markdown) + " | " + " | ".join(str(c.value) for c in at.caption)

    # ⚠️ v771 (INI-01): cada caso lleva su ID en la clave (`opsn_alarmas_A1_ok`); era su puesto, y al resolver uno el siguiente lo heredaba
    SLUGS = ["alarmas", "pedidos", "paradas", "vencidos", "near_miss", "credenciales", "ausencias", "correcciones",
             "partes", "facturas", "sin_asignar", "jobs_hechos", "jobs_programar", "whatsapp", "preguntas"]
    at = nuevo()
    chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:2])
    _k = [b.key for b in at.button]
    chk("una fila por tipo: título y verbo con la clave de su slug (`opsn_t_*`, `opsn_v_*`)",
        all(f"opsn_t_{s}" in _k and f"opsn_v_{s}" in _k for s in SLUGS), _k[:20])
    chk("cerrado: ningún panel y cada verbo, el suyo", not any(k.startswith("opsn_ir_") for k in _k)
        and str(boton(at, "opsn_v_alarmas").label) == "Resolve" and str(boton(at, "opsn_v_facturas").label) == "Collect")

    at = nuevo(todas=False)
    _k = [b.key for b in at.button]
    chk("sin «Show all», las primeras %d filas y el botón" % OU.FILAS_ACCIONES,
        sum(1 for k in _k if str(k).startswith("opsn_v_")) == OU.FILAS_ACCIONES and "ops_todas_btn" in _k, _k)
    at = nuevo(todas=False, **{NU.ABIERTA: "preguntas"})
    _k = [b.key for b in at.button]
    chk("…pero la ABIERTA se ve siempre (la última, abierta sin «Show all»)", "opsn_v_preguntas" in _k
        and "opsn_ir_preguntas" in _k, _k)

    at = clic(nuevo(), "opsn_v_alarmas")
    _k = [b.key for b in at.button]
    chk("el verbo DESPLIEGA la fila (no va a otra pantalla) y pasa a «Hide»", ss(at, NU.ABIERTA) == "alarmas"
        and str(boton(at, "opsn_v_alarmas").label) == "Hide" and ss(at, "_admin_nav_pending") is None,
        (ss(at, NU.ABIERTA), ss(at, "_admin_nav_pending")))
    chk("…con CADA alarma y su «Resolve» (2)", "opsn_alarmas_A1_ok" in _k and "opsn_alarmas_A2_ok" in _k, _k)
    _ti = {t.key: t for t in at.text_input}
    chk("…la de seguridad pide la nota («What was done *»), la otra no", str(_ti["opsn_alarmas_A2_nota"].label)
        == "What was done *" and str(_ti["opsn_alarmas_A1_nota"].label) == "What was done",
        [str(x.label) for x in at.text_input])
    chk("⚠️ «Resolve» nunca APAGADO esperando la nota (el clic que deja la caja caía en él apagado: dos clics)",
        not boton(at, "opsn_alarmas_A2_ok").disabled)
    at.text_input(key="opsn_alarmas_A1_nota").input("door adjusted")
    at = clic(at, "opsn_alarmas_A1_ok")
    chk("Resolve → `alerts.resolve_alert(id, quien, gestor=True, nota=…)`, diferido y con su aviso",
        ll(at, "resolve_alert") == [(("A1", "adm"), {"gestor": True, "nota": "door adjusted"})]
        and ("ok", "hecho") in flashes(at) and ss(at, NU.ACCION) is None, (ll(at, "resolve_alert"), flashes(at)))
    chk("…y la fila sigue abierta (para el caso siguiente)", ss(at, NU.ABIERTA) == "alarmas")
    at = clic(nuevo(), "opsn_t_ausencias")
    chk("el TÍTULO también la despliega", ss(at, NU.ABIERTA) == "ausencias")
    at = clic(at, "opsn_v_pedidos")
    _k = [b.key for b in at.button]
    chk("UNA abierta cada vez: abrir otra cierra la de antes", ss(at, NU.ABIERTA) == "pedidos"
        and "opsn_ausencias_AUS-1_si" not in _k and "opsn_pedidos_ORD-1_rec" in _k, _k)
    at = clic(at, "opsn_v_pedidos")
    chk("«Hide» la pliega", ss(at, NU.ABIERTA) is None and "opsn_pedidos_ORD-1_rec" not in [b.key for b in at.button])

    # la empresa, otra vez al hacerlo (trampa 55)
    at = nuevo(**{NU.ACCION: {"a": "alarma", "id": "A-DE-OTRA", "nota": "x"}})
    chk("⚠️ trampa 55: una acción con un ID que no es de la empresa NO llega a la función",
        not ll(at, "resolve_alert") and ("error", "That is not from this company.") in flashes(at), flashes(at))
    at = nuevo(**{NU.ACCION: {"a": "alarma", "id": "A-OTRA", "nota": "x"}})
    chk("…ni una alarma que SÍ está entre las visibles, si es de OTRA empresa (el ID no basta)",
        not ll(at, "resolve_alert") and ("error", "That is not from this company.") in flashes(at), flashes(at))
    for acc in ({"a": "recibido", "id": "ORD-X"}, {"a": "pedido_fecha", "id": "ORD-X", "fecha": "2026-12-20"},
                {"a": "fin", "pid": "P99", "fecha": "2027-01-01"}, {"a": "cobro", "id": "F99", "monto": 1, "fecha": "x"},
                {"a": "cerrar_job", "id": "JOB-99"}, {"a": "programar", "id": "JOB-99", "desde": "x"},
                {"a": "renovar", "id": "CR-99", "usuario": "u", "tipo": "x", "fecha": "2027-01-01"}):
        at = nuevo(**{NU.ACCION: acc})
        chk("…tampoco «%s» con un ID de otra empresa" % acc["a"], ("error", "That is not from this company.")
            in flashes(at) and not [n for n, _a, _k2 in (ss(at, "_fk_ll") or [])], (flashes(at), ss(at, "_fk_ll")))

    # Pedido atrasado
    at = nuevo(**{NU.ABIERTA: "pedidos"})
    chk("pedido: «New date» apagado hasta elegir fecha (la fecha se guarda al elegirla)",
        boton(at, "opsn_pedidos_ORD-1_nf").disabled is True)
    at.number_input(key="opsn_pedidos_ORD-1_v").set_value(1300.0)
    at = clic(at, "opsn_pedidos_ORD-1_rec")
    chk("Received → `orders.marcar_recibida(id, valor, quien)`", ll(at, "marcar_recibida")
        == [(("ORD-1", 1300.0, "adm"), {})], ll(at, "marcar_recibida"))
    at = nuevo(**{NU.ABIERTA: "pedidos"})
    at.date_input(key="opsn_pedidos_ORD-1_f").set_value(date(2026, 12, 18))
    at.run()
    at = clic(at, "opsn_pedidos_ORD-1_nf")
    chk("New date → `orders.nueva_fecha(id, fecha)`", ll(at, "nueva_fecha") == [(("ORD-1", "2026-12-18"), {})],
        ll(at, "nueva_fecha"))

    # Lo que debía empezar
    at = nuevo(**{NU.ABIERTA: "paradas"})
    _tx = texto(at)
    chk("lo que debía empezar: se VE (desde cuándo y quién está hoy) y sin nadie, «Plan it»",
        "Shaft Wiring" in _tx and "planned from 01/12" in _tx and "nobody on the board today" in _tx
        and boton(at, "opsn_paradas_P2_plan") is not None, _tx[:300])
    chk("…con alguien en la obra hoy, dice quién y NO ofrece «Plan it»", "On site today: Ana Uno" in _tx
        and boton(at, "opsn_paradas_P9_plan") is None, _tx[:400])
    at = clic(at, "opsn_paradas_P2_plan")
    chk("…«Plan it» → Planning → Assign con ESA obra", ss(at, "ai_prj") == "P2"
        and ss(at, "_admin_nav_pending") == ("planificacion", "🎛 Panel"), (ss(at, "ai_prj"), ss(at, "_admin_nav_pending")))

    # Pasada de fecha
    at = nuevo(**{NU.ABIERTA: "vencidos"})
    _di = {d.key: d for d in at.date_input}
    chk("pasada de fecha: propone la PROYECTADA (13/01/2027) si es futura; sin proyectada, vacía",
        _di["opsn_vencidos_P1_f"].value == date(2027, 1, 13) and _di["opsn_vencidos_P2_f"].value is None,
        {k: v.value for k, v in _di.items()})
    chk("…hasta 5 casos y el resto, «2 more — Open in Projects ›»", "opsn_vencidos_P5_ok" in [b.key for b in at.button]
        and "opsn_vencidos_P6_ok" not in [b.key for b in at.button]
        and str(boton(at, "opsn_ir_vencidos").label) == "2 more — Open in Projects ›", str(boton(at, "opsn_ir_vencidos").label))
    at2 = clic(nuevo(**{NU.ABIERTA: "vencidos"}), "opsn_ir_vencidos")
    chk("…y ese enlace, con varios, es el de la fila (la cartera con todas)", ss(at2, "_fk_ir") == "TODOS:vencidos")
    at = clic(at, "opsn_vencidos_P1_ok")
    _up, _nc = ll(at, "update_project"), ll(at, "notify_change")
    chk("Save → `projects.update_project(pid, {EndDateEst})` (queda en el rastro de cambios)",
        _up == [(("P1", {"EndDateEst": "2027-01-13"}), {})], _up)
    chk("…y se le dice a la cuadrilla asignada QUÉ cambió (en inglés: el mensaje es para ella)",
        len(_nc) == 1 and _nc[0][0][0] == "P1" and _nc[0][0][3] == "adm" and _nc[0][0][4] == ["u1", "u2"]
        and "13/01/2027" in _nc[0][0][2], _nc)
    # v756 · al día: «field user(s)» → «of the crew» (#24 del tracker)
    chk("…con su aviso: «New end date: 13/01/2027. 2 of the crew told.»",
        ("ok", "New end date: 13/01/2027. 2 of the crew told.") in flashes(at), flashes(at))

    # Near miss
    at = nuevo(**{NU.ABIERTA: "near_miss"})
    _tx = texto(at)
    chk("near miss: se LEE (lo reportado, la obra, quién, el día) y dice cuándo sale", "bracket" in _tx
        and "Ana Uno" in _tx and "08/12/2026" in _tx and "It leaves this list when its alarm is resolved." in _tx, _tx[:300])
    at = clic(at, "opsn_near_miss_PS-1_al")
    chk("…«Resolve its alarm» abre la fila de las alarmas (D1: se resuelve allí)", ss(at, NU.ABIERTA) == "alarmas")

    # Credencial
    at = nuevo(**{NU.ABIERTA: "credenciales"})
    at = clic(at, "opsn_credenciales_CR-1_ok")
    chk("credencial: sin fecha nueva, lo dice y no guarda", ("error", "Set the new expiry date.") in flashes(at)
        and not ll(at, "cred_update"), flashes(at))
    at = nuevo(**{NU.ABIERTA: "credenciales"})
    at.date_input(key="opsn_credenciales_CR-1_f").set_value(date(2027, 11, 19))
    at = clic(at, "opsn_credenciales_CR-1_ok")
    chk("…con ella → `credentials.update(id, {ExpiryDate, UpdatedBy})` (la de Users), sin subir nada si no hay tarjeta",
        ll(at, "cred_update") == [(("CR-1", {"ExpiryDate": "2027-11-19", "UpdatedBy": "adm"}), {})]
        and not ll(at, "upload_file") and ("ok", "Credential renewed until 19/11/2027.") in flashes(at),
        (ll(at, "cred_update"), flashes(at)))

    _arch = ("card.jpg", b"card-bytes", "image/jpeg")
    _ren = {"a": "renovar", "id": "CR-1", "usuario": "u2", "tipo": "White Card", "fecha": "2027-11-19", "archivo": _arch}
    at = nuevo(**{NU.ACCION: dict(_ren), "_fk_subida": ""})
    chk("⚠️ …con tarjeta nueva que NO sube: no se guarda NADA (ni la fecha: quedaría renovada sin documento)",
        len(ll(at, "upload_file")) == 1 and not ll(at, "cred_update")
        and any(e[0] == "error" and "could not be uploaded" in e[1] for e in flashes(at)), (ll(at, "cred_update"), flashes(at)))
    at = nuevo(**{NU.ACCION: dict(_ren)})
    chk("…y si sube: la de Users con su DriveID y su nombre, y la tarjeta subida con `upload_file` (la del alta)",
        ll(at, "upload_file") == [(("u2", "White Card", "card.jpg", b"card-bytes", "image/jpeg"), {})]
        and ll(at, "cred_update") == [(("CR-1", {"ExpiryDate": "2027-11-19", "UpdatedBy": "adm", "DriveID": "DRIVE-1",
                                                 "File": "card.jpg"}), {})], (ll(at, "upload_file"), ll(at, "cred_update")))

    # Ausencia
    at = nuevo(**{NU.ABIERTA: "ausencias"})
    at.text_input(key="opsn_ausencias_AUS-1_n").input("covered by Ana")
    at = clic(at, "opsn_ausencias_AUS-1_no")
    # ⚠️ v744 · B7 (validación de Codex del 13/12): «Reject» avisa a la persona al instante, así que PREGUNTA
    # antes, como en Absences; la llamada a `decidir` va en «Yes, reject» y es la misma de siempre.
    chk("v744 · Reject pregunta antes: todavía no decide nada", ll(at, "decidir") == []
        and "opsn_ausencias_AUS-1_nook" in [b.key for b in at.button], ll(at, "decidir"))
    at = clic(at, "opsn_ausencias_AUS-1_nook")
    chk("ausencia: Reject → `ausencias_ui.decidir(grupo, id, False, quien, nota)` (la de Absences)",
        ll(at, "decidir") == [(("G", "AUS-1", False, "adm", "covered by Ana"), {})], ll(at, "decidir"))

    # Corrección
    at = nuevo(**{NU.ABIERTA: "correcciones"})
    _k = [b.key for b in at.button]
    chk("corrección: como su tarjeta, lo que no vale ni se ofrece (cerró una entrada abierta: sin «Revert»)",
        "opsn_correcciones_CO-1_si" in _k and "opsn_correcciones_CO-1_no" not in _k, _k)
    at = clic(at, "opsn_correcciones_CO-1_si")
    chk("…Approve → `correcciones_ui.hacer({cid, accion, nota}, grupo, quien)`",
        ll(at, "hacer") == [(({"cid": "CO-1", "accion": "aprobar", "nota": ""}, "G", "adm"), {})], ll(at, "hacer"))

    # Partes, de uno en uno
    at = nuevo(**{NU.ABIERTA: "partes"})
    _tx = texto(at)
    chk("partes: la tarjeta del parte (la de la obra, en nombre del autor), UNO cada vez, «1 of 3»",
        "PARTE LOG-1 P2 True" in _tx and "PARTE LOG-2" not in _tx and "1 of 3" in _tx, _tx[:300])
    at = clic(at, "opsn_pg_b_partes")
    _tx = texto(at)
    chk("…› pasa al siguiente", "PARTE LOG-2 P2 True" in _tx and "2 of 3" in _tx, _tx[:200])
    chk("…y el enlace es el del caso que se VE", str(boton(at, "opsn_ir_partes").label) == "Open the project ›")
    at = clic(at, "opsn_ir_partes")
    chk("…(el del segundo)", ss(at, "_fk_ir") == "uno:partes:1", ss(at, "_fk_ir"))

    # Factura
    at = nuevo(**{NU.ABIERTA: "facturas"})
    at.number_input(key="opsn_facturas_F6_m25000").set_value(100.0)
    at = clic(at, "opsn_facturas_F6_ok")
    # ⚠️ v768 · al día con su razón (ABL03, Codex): el cobro lleva su MARCA (`marca=`), para que un reintento no lo
    # sume dos veces; el resto, lo mismo
    _rc = ll(at, "registrar_cobro")
    chk("factura: Record payment → `invoices.registrar_cobro(id, importe, fecha, marca=…)` (la de Invoices)",
        len(_rc) == 1 and _rc[0][0] == ("F6", 100.0, "2026-12-08") and list(_rc[0][1]) == ["marca"]
        and len(str(_rc[0][1]["marca"])) == 32, _rc)
    chk("…con un solo caso, el enlace es el suyo", str(boton(at, "opsn_ir_facturas").label) == "Open the project ›")

    # Sin cuadrilla
    at = nuevo(**{NU.ABIERTA: "sin_asignar"})
    chk("sin cuadrilla: «Assign» apagado sin nadie elegido", boton(at, "opsn_sin_asignar_P3_ok").disabled is True)
    at.multiselect(key="opsn_sin_asignar_P3_q").set_value(["u1", "u3"])
    at.run()
    chk("…con dos: «Assign 2» y los MISMOS avisos que la ficha, con los certificados que pide la obra",
        str(boton(at, "opsn_sin_asignar_P3_ok").label) == "Assign 2"
        and (ss(at, "_fk_avisos") or ((), {}))[1].get("certs_req") == ["White Card"]
        and (ss(at, "_fk_avisos") or ((), {}))[1].get("exclude_pid") == "P3", ss(at, "_fk_avisos"))
    at = clic(at, "opsn_sin_asignar_P3_ok")
    _ca = ll(at, "confirmar_asignacion")
    chk("…Assign → la de Confirm del asistente (`_confirmar_asignacion`), una persona cada vez",
        [a[0] for a, _k2 in _ca] == [{"project_id": "P3", "user": "u1"}, {"project_id": "P3", "user": "u3"}]
        and all(a[1]["grupo"] == "G" and a[1]["usuario"] == "adm" for a, _k2 in _ca), _ca)

    # Trabajos
    at = nuevo(**{NU.ABIERTA: "jobs_hechos"})
    chk("trabajo hecho y AISLADO con precio: «Close and invoice $800» y «Close»; el de una obra, «Close» y «Open»",
        str(boton(at, "opsn_jobs_hechos_JOB-1_cyf").label).replace("\\", "") == "Close and invoice $800"
        and boton(at, "opsn_jobs_hechos_JOB-1_ok") is not None and boton(at, "opsn_jobs_hechos_JOB-2_cyf") is None
        and boton(at, "opsn_jobs_hechos_JOB-2_ver") is not None, [b.key for b in at.button if "jobs" in str(b.key)])
    at = clic(at, "opsn_jobs_hechos_JOB-1_cyf")
    chk("…Close and invoice → `jobs.cerrar` y la factura nueva para revisarla (lo de su ficha)",
        ll(at, "cerrar") == [(("JOB-1", "adm"), {})] and ss(at, "_admin_nav_pending") == ("finanzas", "🧾 Facturas")
        and ss(at, "_fac_prj_pending") == "JOB-1", (ll(at, "cerrar"), ss(at, "_admin_nav_pending")))
    at = nuevo(**{NU.ABIERTA: "jobs_programar"})
    _ms = {m.key: m for m in at.multiselect}
    chk("trabajo por programar: la cuadrilla que ya tiene, puesta", _ms["opsn_jobs_programar_JOB-3_c"].value == ["u3"],
        _ms["opsn_jobs_programar_JOB-3_c"].value)
    at.date_input(key="opsn_jobs_programar_JOB-3_d").set_value(date(2026, 12, 10))
    at.run()
    at = clic(at, "opsn_jobs_programar_JOB-3_ok")
    chk("…Schedule → `jobs.programar(id, quien, día, '', su franja, cuadrilla)`",
        ll(at, "programar") == [(("JOB-3", "adm", "2026-12-10", "", "07:00", "15:00", ["u3"]), {"avisos": []})], ll(at, "programar"))

    # WhatsApp y preguntas
    at = nuevo(**{NU.ABIERTA: "whatsapp"})
    _tx = texto(at)
    chk("WhatsApp: su tarjeta (con su Confirm), de una en una", "TARJETA W1 sin obras" in _tx and "W2" not in _tx, _tx[:200])
    at = clic(at, "opsn_pg_b_whatsapp")
    chk("…la que no tiene obra, CON el selector de obra dentro (si no, solo se podría descartar)",
        "TARJETA W2 con obras" in texto(at), texto(at)[:200])
    at = nuevo(**{NU.ABIERTA: "preguntas"})
    _tx = texto(at)
    chk("pregunta del constructor: su tarjeta, y que se contesta en WhatsApp", "TARJETA Q1" in _tx
        and "5 h with no answer" in _tx and "answered in WhatsApp" in _tx, _tx[:300])
    at = nuevo(**{NU.ABIERTA: "alarmas"})
    chk("las alarmas (una obra): el enlace es el de ESA obra", str(boton(at, "opsn_ir_alarmas").label)
        == "Open the project ›")
    at = clic(at, "opsn_ir_alarmas")
    chk("…(su `ir`)", ss(at, "_fk_ir") == "uno:alarmas:0", ss(at, "_fk_ir"))

    # ═════════════════════════════════════════════════════════════════════════════════════════════════════════════
    devuelve()                                     # lo del guion fuera (si no, D probaría el sustituto: trampa 48)
    clock.today = lambda *a, **k: date(2026, 12, 8)
    chk("lo sustituido por el guion, devuelto (D prueba la `orders.nueva_fecha` de verdad)",
        O.nueva_fecha is _G[(O, "nueva_fecha")] and "SS" not in getattr(O.nueva_fecha, "__qualname__", ""))
    print("\nB2. Lo que no se ve pulsando: cada acción, por la función de su pantalla, y diferida")
    _hz = funcion(NU_T, "_hacer")
    _todo = (llamadas(_hz) + llamadas(funcion(NU_T, "_nuevo_fin")) + llamadas(funcion(NU_T, "_asignar"))
             + llamadas(funcion(NU_T, "_renovar")))
    for f in ("AL.resolve_alert", "O.marcar_recibida", "O.nueva_fecha", "AUI.decidir", "CUI.hacer",
              "I.registrar_cobro", "J.cerrar", "J.programar", "P.update_project", "AL.notify_change",
              "CT._confirmar_asignacion", "C.update", "C.upload_file", "_ir_a_facturar"):
        chk(f"`{f}` (la de su pantalla)", f in _todo, sorted(set(_todo)))
    _esc = {"AL.resolve_alert", "O.marcar_recibida", "O.nueva_fecha", "AUI.decidir", "CUI.hacer", "I.registrar_cobro",
            "J.cerrar", "J.programar", "P.update_project", "AL.notify_change", "CT._confirmar_asignacion", "C.update",
            "C.upload_file", "TA.marcar"}      # v747 · «tareas»: marcarla es de `_hacer`, nunca del panel
    _dir = {n.name: sorted(set(llamadas(n)) & _esc) for n in ast.walk(NU_T)
            if isinstance(n, ast.FunctionDef) and n.name.startswith("_p_")}
    chk("⚠️ trampa 37: ningún panel escribe; todo va por `_pedir` y se hace arriba, antes de pintar",
        # v747 · el número, DERIVADO de `PANELES` (trampa 16): eran 15 y «tareas» hace 16
        # v756 · las FUNCIONES distintas: «vencen_pronto» usa el mismo `_p_credenciales` (el mismo «Renew»)
        len(_dir) == len({f.__name__ for f in NU.PANELES.values()}) and not any(_dir.values()), _dir)
    _rd = funcion(NU_T, "render")
    _cuerpo = [ast.unparse(s) for s in _rd.body if not isinstance(s, (ast.Import, ast.ImportFrom, ast.Expr))
               or (isinstance(s, ast.Expr) and not isinstance(s.value, ast.Constant))]
    chk("…`_hacer_pendiente(grupo)` es lo PRIMERO de `render` (tras sus imports)",
        _cuerpo and _cuerpo[0] == "_hacer_pendiente(grupo)", _cuerpo[:2])
    _hp = ast.unparse(funcion(NU_T, "_hacer_pendiente"))
    chk("…y el aviso por `flash` con un `st.rerun()` detrás (trampa 41)", "flash.exito if ok else flash.error" in _hp
        and _hp.rstrip().endswith("st.rerun()"), _hp[-200:])
    chk("…y la empresa se mira ANTES de hacer nada", ast.unparse(_hz).split("\n")[2].strip().startswith(
        "if not es_del_grupo(acc, grupo):"), ast.unparse(_hz).split("\n")[:4])
    _forms = [n for n in ast.walk(NU_T) if isinstance(n, ast.Call) and ast.unparse(n.func) == "st.form"]
    chk("trampa 46: los formularios, sin enviar con Enter", _forms and all(
        any(k.arg == "enter_to_submit" and ast.unparse(k.value) == "False" for k in f.keywords) for f in _forms),
        len(_forms))
    _bot = [n for n in ast.walk(NU_T) if isinstance(n, ast.Call) and getattr(n.func, "attr", "")
            in ("button", "form_submit_button", "download_button")]
    chk("v562: todo botón con `key=`", _bot and all(any(k.arg == "key" for k in b.keywords) for b in _bot),
        [ast.unparse(b)[:60] for b in _bot if not any(k.arg == "key" for k in b.keywords)])
    _pa = funcion(NU_T, "_p_alarmas")
    chk("«Resolve» de la alarma, sin `disabled=` (la nota se mira en `resolve_alert`)",
        not any(k.arg == "disabled" for n in ast.walk(_pa) if isinstance(n, ast.Call) for k in n.keywords))
    chk("`operaciones_ui._necesita` delega en `necesita_ui.render(grupo, filas, d, eq)` y el Home se lo pasa",
        "necesita_ui.render(grupo, filas, d, eq)" in ast.unparse(funcion(OU_T, "_necesita"))
        and "_necesita(grupo, filas, d, eq)" in ast.unparse(funcion(OU_T, "render")))

    # ═════════════════════════════════════════════════════════════════════════════════════════════════════════════
    print("\nC. D1: un near miss deja de contar cuando se resuelve SU alarma")
    _ps = {"ID": "PS-1", "ProjectID": "P2", "CreatedBy": "u1", "NearMissDesc": "loose  bracket ", "NearMiss": "YES",
           "Date": "2026-12-08", "Created": "2026-12-08 07:00"}
    _msg = PS.MSG_NEAR_MISS + ": loose  bracket "

    def _al(i, **kw):
        return dict({"ID": i, "ProjectID": "P2", "CreatedBy": "u1", "Type": "problema", "Message": _msg,
                     "Date": "2026-12-08 07:00", "Status": "abierta"}, **kw)
    chk("la suya: misma obra, mismo autor, el mensaje de `submit` con su descripción y de ese momento",
        PS.alarmas_de_near_miss([_ps], [_al("A1")]).get("PS-1", {}).get("ID") == "A1")
    chk("…aunque `ampliar` le haya añadido texto al final", PS.alarmas_de_near_miss(
        [_ps], [_al("A1", Message=_msg + " · More: and the cable")]).get("PS-1", {}).get("ID") == "A1")
    chk("…NO la de otro autor, otra obra, anterior al Pre-Start, ni un aviso de la oficina", not PS.alarmas_de_near_miss(
        [_ps], [_al("X1", CreatedBy="u9"), _al("X2", ProjectID="P3"), _al("X3", Date="2026-12-08 06:59"),
                _al("X4", Type="cambio")]))
    chk("…ni la de OTRO near miss de la obra", not PS.alarmas_de_near_miss(
        [_ps], [_al("X5", Message=PS.MSG_NEAR_MISS + ": something else")]))
    _ps2 = dict(_ps, ID="PS-2", Created="2026-12-08 07:30")
    _par = PS.alarmas_de_near_miss([_ps2, _ps], [_al("A2", Date="2026-12-08 07:30"), _al("A1")])
    chk("dos iguales el mismo día: una alarma cada uno, por orden", {k: v["ID"] for k, v in _par.items()}
        == {"PS-1": "A1", "PS-2": "A2"}, {k: v["ID"] for k, v in _par.items()})
    # ⚠️ en el MISMO minuto la fecha no los separa (en el caso de arriba sí, y quitar `usadas` pasaba en vacío: trampa 1)
    _par = PS.alarmas_de_near_miss([dict(_ps, ID="PS-2"), _ps], [_al("A1"), _al("A2", Date="2026-12-08 07:01")])
    chk("…y en el MISMO minuto (un reenvío): una alarma no sirve a dos", sorted(v["ID"] for v in _par.values())
        == ["A1", "A2"], {k: v["ID"] for k, v in _par.items()})
    _sub = ast.unparse(funcion(ast.parse(fuente("core/prestart.py")), "submit"))
    chk("`submit` abre la alarma con la MISMA constante con la que se encuentra", "msg = MSG_NEAR_MISS" in _sub
        and "Near Miss/Hazard reported in the Pre-Start'" not in _sub)

    # el resumen (de donde salen la fila, la píldora y el correo de la mañana)
    _st = {"al": [], "lect": 0}
    P.list_projects = lambda grupo=None, **k: [{"ID": "P2", "Name": "Ryde L3", "Status": "In progress"}]
    P.delays_for = lambda proys: {}
    P.project_hours_bulk = lambda g: {}
    AL.is_configured = lambda: True
    AL.open_counts_all = lambda: {}
    AL.seguridad_abiertas_por_obra = lambda: {}
    AL._admins_and_owners = lambda g: []

    def _vis():
        _st["lect"] += 1
        return [dict(a) for a in _st["al"]]
    AL._alarmas_visibles = _vis
    auth.list_users = lambda *a, **k: []
    CR.is_configured = lambda: False
    E.is_configured = lambda: False
    DLU.partes_para_la_oficina = lambda g: []

    def _dig(prestarts, alarmas):
        PS.list_prestarts = lambda pid: [dict(x) for x in prestarts]
        _st["al"], _st["lect"] = alarmas, 0
        AD.group_digest.clear()
        return AD.group_digest("G")
    _d = _dig([_ps], [_al("A1")])
    chk("con su alarma ABIERTA cuenta, y lleva la obra, el Pre-Start, quién, su PDF y su alarma",
        len(_d["near_miss"]) == 1 and {k: _d["near_miss"][0].get(k) for k in ("id", "ps", "autor", "alarma")}
        == {"id": "P2", "ps": "PS-1", "autor": "u1", "alarma": "A1"}, _d["near_miss"])
    _d = _dig([_ps], [_al("A1", Status="resuelta")])
    chk("⚠️ D1: con su alarma RESUELTA ya no cuenta", _d["near_miss"] == [], _d["near_miss"])
    _d = _dig([_ps], [])
    chk("sin alarma encontrada sigue contando (no se da por revisado)", len(_d["near_miss"]) == 1
        and _d["near_miss"][0]["alarma"] == "", _d["near_miss"])
    _d = _dig([dict(_ps, NearMiss="NO")], [_al("A1")])
    chk("sin ningún near miss, las alarmas NI se leen (las mismas lecturas que antes)", _st["lect"] == 0
        and _d["near_miss"] == [], _st["lect"])
    _d = _dig([dict(_ps, Date="2026-11-20")], [])
    chk("los 7 días siguen valiendo", _d["near_miss"] == [], _d["near_miss"])

    # ═════════════════════════════════════════════════════════════════════════════════════════════════════════════
    print("\nD. `orders.nueva_fecha`: la fecha que dio el proveedor, solo en una pendiente y nunca en el pasado")

    class _W:
        def __init__(s, recs):
            s.recs, s.lotes = recs, []

        def get_all_records(s, **k):
            return [dict(r) for r in s.recs]

        def batch_update(s, lote, **k):
            s.lotes.append(lote)

    def _orden(**kw):
        r = {h: "" for h in O.HEADERS}
        r.update({"ID": "ORD-1", "Group": "G", "ProjectID": "P2", "Status": O.PENDIENTE,
                  "ExpectedDate": "2026-12-03", "Note": "urgent"}, **kw)
        return r

    def _nf(fecha, **kw):
        w = _W([_orden(**kw)])
        O._ws = lambda: w
        O._invalidate = lambda: None
        return O.nueva_fecha("ORD-1", fecha), w.lotes
    (ok, msg), lotes = _nf("2026-12-18")
    _vals = {x["range"]: x["values"][0][0] for x in (lotes[0] if lotes else [])}
    _col = {h: i for i, h in enumerate(O.HEADERS)}
    chk("guarda la fecha (ISO) y en la nota la de antes, sin borrar lo que había", ok and msg == "New delivery date: "
        "18/12/2026." and "2026-12-18" in _vals.values()
        and "urgent · New date 18/12/2026 (was 03/12/2026)" in _vals.values(), (ok, msg, _vals))
    chk("…en UNA llamada y solo esas dos columnas", len(lotes) == 1 and len(_vals) == 2, lotes)
    (ok, msg), lotes = _nf("2026-12-07")
    chk("no en el pasado (volvería a salir atrasada)", not ok and "past" in msg and not lotes, (ok, msg))
    (ok, msg), lotes = _nf("2026-12-18", Status=O.RECIBIDA)
    chk("solo una PENDIENTE", not ok and "no longer pending" in msg and not lotes, (ok, msg))
    (ok, msg), lotes = _nf("mañana")
    chk("una fecha que no se lee, no", not ok and not lotes, (ok, msg))
    (ok, msg), lotes = _nf("2026-12-18", ExpectedDate="")
    chk("sin fecha de antes, la nota no inventa una", ok and any(
        x["values"][0][0] == "urgent · New date 18/12/2026" for x in lotes[0]), lotes)

    print("\nE. La credencial con su ID, y el estilo")
    CR.list_group = lambda g: [{"ID": "CR-7", "User": "u2", "Type": "White Card", "ExpiryDate": "2026-11-19"}]
    _ex = CR.expiring("G")
    chk("`credentials.expiring` lleva el ID (Renew la actualiza por él, no por usuario+tipo+fecha)",
        _ex and _ex[0].get("id") == "CR-7", _ex)
    _r_ops = re.search(r'\.st-key-ops_necesita \[data-testid="stHorizontalBlock"\]\{\{([^}]*)\}\}', OU_SRC)
    chk("la raya de cada fila, SOLO en la fila: no en todo bloque del cuadro (salía bajo cada campo del panel)",
        _r_ops and "border-bottom" not in _r_ops.group(1)
        and re.search(r'\[class\*="st-key-opsn_fila_"\] \[data-testid="stHorizontalBlock"\]\{\{border-bottom', NU_SRC),
        _r_ops.group(1) if _r_ops else None)
    chk("el verbo, 118 px (86 en el móvil, sin el icono)", 'stColumn"]:last-child{{flex:0 0 118px!important}}' in NU_SRC
        and 'stColumn"]:last-child{{flex:0 0 86px!important}}' in NU_SRC
        and 'span:has(> [data-testid="stIconMaterial"]){{display:none!important}}' in NU_SRC)
    chk("los tamaños, de la escala de `theme` (ningún número suelto)", not re.search(r"font-size:\s*\d", NU_SRC))
finally:
    devuelve()

print(f"\n=== {N_OK[0]} ok · {len(FALLOS)} fallo(s) ===")
if FALLOS:
    print("FALLOS:", FALLOS)
sys.exit(1 if FALLOS else 0)
