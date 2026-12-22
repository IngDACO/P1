# -*- coding: utf-8 -*-
"""v770 · 2ª de la auditoría del 22/12/2026: un guardado que empieza, TERMINA; y un segundo toque no lo repite.

A  `core/sin_cortes`: desde la primera escritura de una pasada, Streamlit no la corta (otro clic, un componente que se monta,
   el móvil que pierde la conexión); la pasada que llega mientras tanto ESPERA, y si trae el mismo botón ese clic no cuenta. Con
   `ScriptRunner` REALES (`mundo_falso.Sesion`): primero SIN el arreglo, para ver el fallo (el control), y luego con él.
B  Lo mismo con las funciones de la app: el Pre-Start con near miss, la certificación con su factura, una factura, una obra.
C  La respuesta perdida (la fila llegó y Google contestó un error): la factura, la certificación, la obra, el cobro.
D  Dos personas a la vez: convertir una cotización, recibir una orden, sacar un equipo, confirmar una propuesta de WhatsApp.
E  Lo que quedaba a medias: la etapa que no llegó a la obra (DAT-06), la jornada sin abrir (HOR-11), la firma tardía sin su
   hoja (CAM-05), siete firmas a la vez (CAM-10), el PDF sin su fila (CAM-11), la tarjeta del asistente (IAS-04), el requisito del
   expediente (PRB-03) y la alarma de seguridad que no llegó a abrirse (CAM-01).

Sin red ni escrituras reales: los libros viven en memoria (`mundo_falso`).
"""
import ast
import json
import os
import sys
import tempfile
import threading
import time
import types
from datetime import datetime, timedelta

RAIZ = r"C:\Users\diego\P1\survey_app"
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FALLOS, N_OK = [], [0]


def chk(nombre, cond, detalle=""):
    print(("  OK    " if cond else "  FALLO ") + nombre + ("" if cond else f"\n          → {detalle!r}"[:900]))
    if cond:
        N_OK[0] += 1
    else:
        FALLOS.append(nombre)


def fuente(rel):
    return open(os.path.join(RAIZ, rel), encoding="utf-8").read()


import streamlit as st                                                        # noqa: E402
from streamlit.testing.v1 import AppTest                                      # noqa: E402

import mundo_falso as MF                                                      # noqa: E402
from mundo_falso import HOY, LA, MUNDO, Sesion, limpia_caches, monta, soy     # noqa: E402
from core import sin_cortes                                                   # noqa: E402

_dir = tempfile.mkdtemp(prefix="v770_")


def guion(nombre, texto):
    p = os.path.join(_dir, nombre + ".py")
    with open(p, "w", encoding="utf-8") as f:
        f.write(texto)
    return p


# ═══════════════════════════ A · la pieza ═══════════════════════════
print("\n== A · desde la primera escritura no se corta, y el mismo botón no se repite ==")
LOG = []
sys.modules["banco_v770"] = types.SimpleNamespace(LOG=LOG, marca=[True], pausa=[0.25])
MINI = guion("mini", '''
import time
import streamlit as st
import banco_v770 as B
from core import sin_cortes as SC
if st.session_state.pop(SC.REPETIDO, False):
    B.LOG.append("repetido")
def escribe(q):
    if B.marca[0]:
        SC.marcar()
    time.sleep(B.pausa[0])
    B.LOG.append(q)
def alta(q):
    escribe("fila " + q)
    st.session_state.get("auth")              # un punto de control, como `hojas.invalidar`
    escribe("alarma " + q)
if st.button("Guardar", key="g"):
    alta("g")
    st.rerun()
if st.button("Otra", key="o"):
    B.LOG.append("otra")
st.button("Con callback", key="cb", on_click=lambda: alta("cb"))
if st.button("Lenta", key="l"):
    for i in range(20):
        time.sleep(0.05); st.write(i)
    B.LOG.append("lenta entera")
if st.button("Para", key="p"):
    escribe("fila p"); st.stop(); B.LOG.append("SIGUIO")
if st.button("Suelta", key="s"):
    escribe("fila s"); SC.soltar()
    for i in range(20):
        time.sleep(0.05); st.write(i)
    B.LOG.append("suelta entera")
''')


def caso(*toques, guion_=MINI, estado=None):
    LOG.clear()
    s = Sesion(guion_, estado)
    LOG.clear()
    for clave, dt in toques:
        s.corta() if clave == "CORTE" else s.clic(clave)
        time.sleep(dt)
    s.espera()
    return list(LOG)


_CASOS = {"dos toques": (("g", .3), ("g", 0)), "conexión": (("g", .1), ("CORTE", 0)), "callback": (("cb", .3), ("cb", 0))}
_sin = {k: caso(*v) for k, v in _CASOS.items()}
chk("CONTROL · sin el arreglo, dos toques escriben DOS veces", _sin["dos toques"].count("fila g") == 2, _sin["dos toques"])
chk("CONTROL · y perder la conexión deja la fila sin su alarma", _sin["conexión"] == ["fila g"], _sin["conexión"])
chk("se instala en la versión de Streamlit fijada", sin_cortes.instalar() is True)
chk("…y repetirlo no lo pone dos veces", sin_cortes.instalar() is True and "sin_cortes" not in str(
    getattr(getattr(st.rerun, "__wrapped__", None), "__wrapped__", None)))
_con = {k: caso(*v) for k, v in _CASOS.items()}
chk("⚠️ dos toques: UNA fila con su alarma, y se dice que ya se estaba guardando", _con["dos toques"] == ["fila g", "alarma g", "repetido"],
    _con["dos toques"])
chk("⚠️ perder la conexión en medio: el guardado termina entero", _con["conexión"] == ["fila g", "alarma g"], _con["conexión"])
chk("un `on_click` que escribe, igual", _con["callback"] == ["fila cb", "alarma cb", "repetido"], _con["callback"])
_x = caso(("g", .3), ("o", 0))
chk("guardar y tocar OTRA cosa: primero acaba, y lo otro se hace después", _x == ["fila g", "alarma g", "otra"], _x)
_x = caso(("l", .3), ("o", 0))
chk("una pasada que NO escribe se corta como siempre (cambiar de pantalla no espera)", _x == ["otra"], _x)
_x = caso(("g", 1.2), ("g", 0))
chk("guardar, verlo, y volver a guardar: son dos de verdad", _x.count("fila g") == 2 and "repetido" not in _x, _x)
_x = caso(("p", 0))
chk("`st.stop()` sigue parando después de escribir", _x == ["fila p"], _x)
_x = caso(("s", .5), ("o", 0))
chk("`soltar()`: lo que tarda y ya no hace falta se puede dejar", _x == ["fila s", "otra"], _x)
_x = caso(("s", .5), ("s", 0))
chk("…pero el mismo botón no lo repite", _x == ["fila s", "repetido"], _x)
# ⚠️ v536: un despliegue sin reiniciar vuelve a importar `core.*`: el módulo nuevo tiene otra tabla de pasadas
import importlib                                                              # noqa: E402
_viejo = sys.modules.pop("core.sin_cortes")
import core as _core                                                          # noqa: E402
_nuevo = importlib.import_module("core.sin_cortes")
_core.sin_cortes = _nuevo
chk("tras un despliegue sin reiniciar (módulo nuevo) hay que volver a ponerlo, y funciona", _nuevo is not _viejo and _nuevo.instalar()
    and caso(("g", .3), ("g", 0)) == ["fila g", "alarma g", "repetido"], LOG)
for _m in [m for n, m in sys.modules.items() if n.startswith("core.") and getattr(m, "sin_cortes", None) is _viejo]:
    _m.sin_cortes = _nuevo
sin_cortes = _nuevo
_APP = fuente("app.py")
chk("app.py lo pone antes de la entrada", _APP.index("_sin_cortes.instalar()") < _APP.index("render_login()"))
_at = AppTest.from_string('''
import streamlit as st
from core import flash, sin_cortes
st.session_state[sin_cortes.REPETIDO] = True
if st.session_state.get("con"):
    flash.exito("Saved.")
flash.mostrar()
''', default_timeout=120)
_at.run()
chk("el toque repetido se dice…", any("already being saved" in str(i.value) for i in _at.info), [i.value for i in _at.info])
_at.session_state["con"] = True
_at.run()
chk("…salvo que el primero ya haya dejado su aviso", not _at.info and [s.value for s in _at.success] == ["Saved."],
    ([i.value for i in _at.info], [s.value for s in _at.success]))

# las capas de abajo marcan
from core import drive_store, notify, timeclock, xero                         # noqa: E402
_marcas = []
_m0 = sin_cortes.marcar
sin_cortes.marcar = lambda: _marcas.append(1)
from gspread.http_client import HTTPClient                                    # noqa: E402
_r0 = HTTPClient.request
HTTPClient.request = lambda self, *a, **k: "OK"
_cl = timeclock._http_client_cls()


def _cuantas(fn):
    _marcas.clear()
    try:
        fn()
    except Exception:
        pass
    return len(_marcas)


_U = "https://sheets.googleapis.com/v4/spreadsheets/ID"
_g = object.__new__(_cl)
chk("la hoja: escribir marca; leer, no", _cuantas(lambda: _cl.request(_g, "post", _U + "/values/X!A1:append")) == 1
    and _cuantas(lambda: _cl.request(_g, "put", _U + "/values/A1")) == 1 and _cuantas(lambda: _cl.request(_g, "get", _U)) == 0
    and _cuantas(lambda: _cl.request(_g, "get", _U + "/values:batchGet")) == 0)
HTTPClient.request = _r0
_rq = {m: getattr(m, "requests") for m in (drive_store, notify)}
import requests as _RQ                                                       # noqa: E402
_rq0 = _RQ.request
_RQ.request = lambda *a, **k: 1 / 0          # (`xero._http` la importa dentro)
_falso = types.SimpleNamespace(post=lambda *a, **k: 1 / 0, delete=lambda *a, **k: 1 / 0, patch=lambda *a, **k: 1 / 0,
                               get=lambda *a, **k: 1 / 0, request=lambda *a, **k: 1 / 0)
_h0, _pf0 = drive_store._headers, drive_store.project_folder
drive_store._headers, drive_store.project_folder = (lambda: {}), (lambda pid: "F")
for m in _rq:
    m.requests = _falso
chk("Drive: subir, crear y borrar marcan", all(_cuantas(f) >= 1 for f in (
    lambda: drive_store.upload("P", "f", b""), lambda: drive_store.upload_to("F", "f", b""), lambda: drive_store.delete("X"),
    lambda: drive_store.borrar(["X"]), lambda: drive_store._create_folder("N"))))
chk("Xero: mandar marca; mirar, no", _cuantas(lambda: xero._http("PUT", "u")) == 1 and _cuantas(lambda: xero._http("GET", "u")) == 0)
_tg0, _sm0 = notify._tg, notify.smtplib
notify._tg = lambda m: "u"
notify.smtplib = types.SimpleNamespace(SMTP=lambda *a, **k: 1 / 0)        # ni un intento de correo de verdad
chk("los avisos (correo y Telegram) marcan", _cuantas(lambda: notify.send_telegram("1", "x")) == 1
    and _cuantas(lambda: notify.send_email("a@b.c", "s", "h")) == 1)
notify._tg, notify.smtplib = _tg0, _sm0
for m, r in _rq.items():
    m.requests = r
_RQ.request = _rq0
drive_store._headers, drive_store.project_folder = _h0, _pf0
sin_cortes.marcar = _m0

# ═══════════════════════════ B · con las funciones de la app ═══════════════════════════
print("\n== B · el Pre-Start, la certificación, la factura y la obra, con dos toques y sin conexión ==")
from core import (alerts, auth, chat_tools, chat_ui, claims, credentials, daily_log, expenses, falsecar, hojas,       # noqa: E402
                  inventory, invoices, orders, prestart, projects, quotes, stage_progress, tareas, whatsapp, whatsapp_ui)

_avisos = []
notify.notify_user = lambda u, *a, **k: (_avisos.append(u), {"email": True, "telegram": False})[1]
drive_store.is_available = lambda: False
drive_store.is_configured = lambda: False


def mundo(pausa=0.0):
    L = monta()
    b = L[LA]
    b.pon("Alerts", alerts.ALERTS_HEADERS)
    b.pon("PreStarts", prestart.HEADERS)
    b.pon("FalseCarChecks", falsecar.HEADERS)
    b.pon("Documents", projects.DOCUMENTS_HEADERS)
    b.pon("Activities", projects.ACTIVITIES_HEADERS)
    b.pon("Invoices", invoices.FACTURAS_HEADERS)
    b.pon("Claims", claims.C_HEADERS)
    b.pon("Variations", claims.V_HEADERS)
    b.pon("Expenses", expenses.HEADERS)
    b.pon("PurchaseOrders", orders.HEADERS)
    b.pon("AuditTrail", ["ID"])
    lin = [{"concepto": "Lift", "cantidad": 1, "precio": 100000, "costo": 60000, "importe": 100000, "horas": 10}]
    b.pon("Quotes", quotes.HEADERS, {"ID": "COT-1", "Group": "empA", "Number": "1", "Version": "1", "ClientID": "CLI-1",
                                     "ClientName": "Cliente", "Status": quotes.ACEPTADA, "ProjectID": "PRJ-0001",
                                     "LinesJSON": json.dumps(lin), "Subtotal": "100000", "TaxPct": "10"},
          {"ID": "COT-2", "Group": "empA", "Number": "2", "Version": "1", "ClientID": "CLI-1", "ClientName": "Cliente",
           "Status": quotes.ENVIADA, "LinesJSON": json.dumps(lin), "Subtotal": "100000", "TaxPct": "10"})
    limpia_caches()
    MUNDO.pausa = pausa
    _avisos.clear()
    return L


_AUTH = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}
_PS = {"grupo": "empA", "proyecto_id": "PRJ-0001", "proyecto_nombre": "Torre de A", "fecha": HOY, "hora": "07:00", "location": "x",
       "facilitador": "Ana", "activities_notes": "", "s1": {}, "near_miss": "YES", "near_miss_desc": "fall from landing 3",
       "s3": {}, "general_notes": "", "attendees": [{"name": "Ana", "initial": "A", "usuario": "ana"}], "creado_por": "ana", "gestor": True}
sys.modules["banco_v770"].PS = _PS
GUARDA = guion("guarda", '''
import streamlit as st
import banco_v770 as B
from core import claims, invoices, prestart, projects, flash
flash.mostrar()
if st.button("ps", key="ps"):
    r = prestart.submit(dict(B.PS)); B.LOG.append(("ps", r["ok"], r["alarma"])); st.rerun()
if st.button("claim", key="claim"):
    r = claims.crear_reclamacion("PRJ-0001", "empA", 50, creado_por="ofia"); B.LOG.append(("claim",) + tuple(r)); st.rerun()
if st.button("fac", key="fac"):
    r = invoices.create_factura("empA", "CLI-1", "Cliente", [{"concepto": "x", "importe": 500, "proyecto_id": ""}]); B.LOG.append(r); st.rerun()
if st.button("obra", key="obra"):
    r = projects.create_project("empA", "Nueva", activities=[{"nombre": "Rails", "duracion": 2, "peso": 1}]); B.LOG.append(r); st.rerun()
''')
L = mundo(pausa=0.15)
LOG.clear()
_s = Sesion(GUARDA, {"auth": _AUTH}).clic("ps")
_t0 = time.monotonic()
while not sin_cortes._ULTIMA.get(_s.id) and time.monotonic() - _t0 < 20:      # hasta que EMPIEZA a escribir (antes, el PDF)
    time.sleep(0.01)
_s.corta().espera()
chk("⚠️ el móvil pierde la conexión al enviar el Pre-Start: la alarma del near miss se abre igual, y se avisa",
    len(L[LA].h["PreStarts"].filas) == 1 and len(L[LA].h["Alerts"].filas) == 1 and "ofia" in _avisos,
    (len(L[LA].h["PreStarts"].filas), L[LA].h["Alerts"].filas, _avisos))
L = mundo(pausa=0.15)
_x = caso(("claim", .25), ("claim", 0), guion_=GUARDA, estado={"auth": _AUTH})
_f = [x["Subtotal"] for x in L[LA].h["Invoices"].dicts()]
chk("⚠️ dos toques en «Issue claim»: UNA certificación con SU factura, de 47.500", len(L[LA].h["Claims"].filas) == 1 and _f == ["47500.0"],
    (L[LA].h["Claims"].filas, _f, _x))
L = mundo(pausa=0.15)
_x = caso(("fac", .1), ("fac", 0), guion_=GUARDA, estado={"auth": _AUTH})
chk("⚠️ dos toques en «Issue invoice»: una factura", [x["Number"] for x in L[LA].h["Invoices"].dicts()] == ["0001"], (L[LA].h["Invoices"].filas, _x))
L = mundo(pausa=0.15)
_x = caso(("obra", .1), ("obra", 0), guion_=GUARDA, estado={"auth": _AUTH})
chk("⚠️ dos toques en «Create project»: una obra, con sus actividades", len(L[LA].h["Projects"].filas) == 2 and len(L[LA].h["Activities"].filas) == 1,
    (len(L[LA].h["Projects"].filas), L[LA].h["Activities"].filas, _x))

# ═══════════════════════════ C · la respuesta perdida ═══════════════════════════
print("\n== C · la fila llegó y Google contestó un error ==")
_LN = [{"concepto": "x", "importe": 500, "proyecto_id": ""}]
L = mundo()
soy("ofia")
MUNDO.respuesta_perdida = {"Invoices"}
_r1 = invoices.create_factura("empA", "CLI-1", "Cliente", _LN, marca="m1")
chk("una factura cuya respuesta se perdió se da por emitida (se mira si llegó)", _r1[0] and len(L[LA].h["Invoices"].filas) == 1, _r1)
_r2 = invoices.create_factura("empA", "CLI-1", "Cliente", _LN, marca="m1")
chk("y repetirla con la misma marca devuelve ESA", _r2 == _r1 and len(L[LA].h["Invoices"].filas) == 1, (_r1, _r2))
_r3 = invoices.create_factura("empA", "CLI-1", "Cliente", _LN, marca="m2")
chk("otra alta (otra marca), otra factura", _r3[0] and _r3[1] != _r1[1] and len(L[LA].h["Invoices"].filas) == 2, _r3)
MUNDO.no_escribe = {"Invoices"}
_r = invoices.create_factura("empA", "CLI-1", "Cliente", _LN, marca="m3")
chk("si no llegó, dice que no (y no una traza)", not _r[0] and "Error saving" in _r[1], _r)
MUNDO.sano()
chk("la pantalla lleva una marca por alta abierta y la cambia al salir bien", 'marca=st.session_state.setdefault("_fac_marca", I.marca_cobro())'
    in fuente("core/invoices_ui.py") and 'st.session_state.pop("_fac_marca", None)' in fuente("core/invoices_ui.py"))

L = mundo()
soy("ofia")
_ef0 = claims._emitir_factura
claims._emitir_factura = lambda *a, **k: (_ef0(*a, **k), (False, "read timed out"))[1]        # llegó, y contesta que no
_r = claims.crear_reclamacion("PRJ-0001", "empA", 50, creado_por="ofia")
claims._emitir_factura = _ef0
_c, _f = L[LA].h["Claims"].dicts(), L[LA].h["Invoices"].dicts()
chk("⚠️ la factura de la certificación llegó: no se anula la certificación (el reintento facturaba lo mismo otra vez)",
    _r[0] and [x["Status"] for x in _c] == [claims.EMITIDA] and len(_f) == 1, (_r, _c, len(_f)))
L = mundo()
soy("ofia")
MUNDO.no_escribe = {"Invoices"}
_r = claims.crear_reclamacion("PRJ-0001", "empA", 50, creado_por="ofia")
MUNDO.sano()
chk("si la factura NO llegó, la certificación se anula y se dice", not _r[0] and [x["Status"] for x in L[LA].h["Claims"].dicts()] == [claims.ANULADA], _r)
L = mundo()
soy("ofia")
MUNDO.respuesta_perdida = {"Claims"}
_r = claims.crear_reclamacion("PRJ-0001", "empA", 50, creado_por="ofia")
claims._invalidate()
invoices._invalidate()
_s = claims.sin_su_factura("PRJ-0001", "empA")
chk("la certificación llegó y su respuesta no: la obra sabe que le falta su factura", not _r[0] and _s.get("ID") == "CLM-PRJ-0001-001", (_r, _s))
_r2 = claims.crear_reclamacion("PRJ-0001", "empA", 80, creado_por="ofia")
chk("…y no deja emitir OTRA encima: primero la que falta", not _r2[0] and "no invoice yet" in _r2[1] and len(L[LA].h["Claims"].filas) == 1, _r2)
_r3 = claims.emitir_la_que_falta("PRJ-0001", "empA", "ofia")
_f = L[LA].h["Invoices"].dicts()
chk("⚠️ «Issue its invoice» emite la suya, con las cifras congeladas (50.000 − 5 %)", _r3[0] and [x["Subtotal"] for x in _f] == ["47500.0"]
    and "CLM-PRJ-0001-001" in _f[0]["LinesJSON"] and not claims.sin_su_factura("PRJ-0001", "empA"), (_r3, _f))
_r4 = claims.emitir_la_que_falta("PRJ-0001", "empA", "ofia")
chk("…una sola vez", not _r4[0] and len(L[LA].h["Invoices"].filas) == 1, _r4)
_CUI = fuente("core/claims_ui.py")
chk("la pantalla ofrece «Issue its invoice» en vez de «Mark paid», y sin poder leer la factura no ofrece ninguna",
    _CUI.index("elif not _fac_leida:") < _CUI.index("Issue its invoice") < _CUI.index('elif b1.button(t("Mark paid")'))
invoices._invalidate()
hojas.invalidar("Invoices")
MUNDO.lote_caido, MUNDO.sueltas_caidas = True, {"Invoices"}
try:
    claims.factura_de("CLM-PRJ-0001-001", "empA")
    _z = "no lanza"
except hojas.LecturaFallida:
    _z = "lanza"
MUNDO.sano()
limpia_caches()
chk("«esta certificación no tiene factura» no se dice sin haber podido leerlas", _z == "lanza", _z)

L = mundo()
soy("ofia")
MUNDO.no_escribe = {"Activities"}
_r = projects.create_project("empA", "Tower", activities=[{"nombre": "Rails", "duracion": 2, "peso": 1}])
chk("⚠️ si fallan las actividades no queda una obra sin cronograma", not _r[0] and len(L[LA].h["Projects"].filas) == 1, _r)
MUNDO.sano()
MUNDO.respuesta_perdida = {"Projects"}
_r = projects.create_project("empA", "Tower", activities=[{"nombre": "Rails", "duracion": 2, "peso": 1}])
chk("si la obra llegó y se perdió la respuesta, es un sí", _r[0] and len(L[LA].h["Projects"].filas) == 2 and len(L[LA].h["Activities"].filas) == 1, _r)
MUNDO.no_escribe = {"Projects"}
_r = projects.create_project("empA", "Tower 2", activities=[])
MUNDO.sano()
chk("si no llegó, un no con su motivo", not _r[0] and "nothing was created" in _r[1], _r)

L = mundo()
soy("ofia")
_fid = invoices.create_factura("empA", "CLI-1", "Cliente", [{"concepto": "x", "importe": 5000, "proyecto_id": ""}])[1]
_col = lambda k: L[LA].h["Invoices"].dicts()[0][k]                            # noqa: E731
_sal = lambda: float(invoices.get_factura(_fid).get("Collected") or 0)        # noqa: E731
_sal()
MUNDO.respuesta_perdida = {"Invoices"}
_r = invoices.registrar_cobro(_fid, 1000, "2026-12-01", marca="k1")
chk("un cobro con la respuesta perdida: tras el error, la pantalla lee lo que hay (1.000)", not _r[0] and _sal() == 1000, (_r, _sal()))
# la pantalla de otra persona la leyó ANTES del cobro (sin esto, la caché ya traía los 1.000 y la rotura se escapaba)
L[LA].h["Invoices"].filas[0][invoices.FACTURAS_HEADERS.index("Collected")] = "0"
limpia_caches()
invoices.get_factura(_fid)
L[LA].h["Invoices"].filas[0][invoices.FACTURAS_HEADERS.index("Collected")] = "1000"
_r = invoices.registrar_cobro(_fid, 1000, "2026-12-01", marca="k1")
chk("…y el reintento no lo suma, y la pantalla enseña los 1.000", _r[0] and "already recorded" in _r[1] and _sal() == 1000, (_r, _sal()))
invoices.registrar_cobro(_fid, 500, "2026-12-05", marca="k2")
_i, _ = invoices.ultimo_cobro_quitable(invoices.get_factura(_fid))
_r = invoices.quitar_ultimo_cobro(_fid, "ofia", indice=_i)
chk("al quitar el último cobro, la fecha pasa a la del anterior", _r[0] and _col("CollectionDate") == "2026-12-01", _col("CollectionDate"))
_i, _ = invoices.ultimo_cobro_quitable(invoices.get_factura(_fid))
invoices.quitar_ultimo_cobro(_fid, "ofia", indice=_i)
chk("…y sin ninguno, vacía", _col("CollectionDate") == "" and float(_col("Collected")) == 0, (_col("CollectionDate"), _col("Collected")))

# ═══════════════════════════ D · dos personas a la vez ═══════════════════════════
print("\n== D · dos personas a la vez ==")


def a_la_vez(*fns, retraso=0.12):
    """Cada una en su hilo, con `retraso` entre ellas."""
    out = [None] * len(fns)

    def _uno(i, f):
        try:
            out[i] = f()
        except Exception as e:
            out[i] = ("EXC", repr(e))
    hs = [threading.Thread(target=_uno, args=(i, f), daemon=True) for i, f in enumerate(fns)]
    for h in hs:
        h.start()
        time.sleep(retraso)
    for h in hs:
        h.join(60)
    return out


_leido_antes = [None]
L = mundo(pausa=0.2)
soy("ofia")
quotes.get_cotizacion("COT-2")
_k = dict(nombre="Nueva", tipo="Other", creado_por="ofia")
_r = a_la_vez(lambda: quotes.aceptar_y_crear_proyecto("COT-2", **_k), lambda: quotes.aceptar_y_crear_proyecto("COT-2", **_k))
_c2 = [q for q in L[LA].h["Quotes"].dicts() if q["ID"] == "COT-2"][0]
chk("⚠️ convertir la misma cotización a la vez: UNA obra, y la cotización apunta a ella", len(L[LA].h["Projects"].filas) == 2
    and sum(bool(x[0]) for x in _r) == 1 and _c2["ProjectID"] == L[LA].h["Projects"].dicts()[1]["ID"], (_r, _c2["ProjectID"]))
MUNDO.pausa = 0
quotes._invalidate()
quotes.get_cotizacion("COT-2")
L[LA].h["Quotes"].filas[1][quotes.HEADERS.index("ProjectID")] = "PRJ-0099"           # la caché aún la ve con la otra
_r = quotes.aceptar_y_crear_proyecto("COT-2", **_k)
chk("y con la caché vieja se mira la fila de la hoja", not _r[0] and "PRJ-0099" in _r[1] and len(L[LA].h["Projects"].filas) == 2, _r)

L = mundo(pausa=0.15)
soy("ofia")
L[LA].pon("PurchaseOrders", orders.HEADERS, {"ID": "ORD-1", "Group": "empA", "ProjectID": "PRJ-0001", "Description": "Rails", "Amount": "39000",
                                            "Status": orders.PENDIENTE})
limpia_caches()
MUNDO.pausa = 0.15
_r = a_la_vez(lambda: orders.marcar_recibida("ORD-1", None, "ana"), lambda: orders.marcar_recibida("ORD-1", None, "bob"))
_g = L[LA].h["Expenses"].dicts()
chk("⚠️ recibir la misma orden a la vez: UN gasto de 39.000, enlazado", len(_g) == 1 and L[LA].h["PurchaseOrders"].dicts()[0]["ExpenseID"] == _g[0]["ID"]
    and sum(bool(x[0]) for x in _r) == 1, (_r, _g))
MUNDO.pausa = 0
L[LA].h["PurchaseOrders"].filas[0][orders.HEADERS.index("ExpenseID")] = ""            # se escribió el gasto y no se enlazó
_fg = L[LA].h["Expenses"].filas.pop()                       # …y los gastos se habían leído justo antes de que llegara
limpia_caches()
expenses.project_expenses("PRJ-0001")
L[LA].h["Expenses"].filas.append(_fg)
_r = orders.marcar_recibida("ORD-1", None, "ana")
chk("una recibida sin enlazar, recibida otra vez: se ENLAZA su gasto, no se carga otro", _r[0] and len(L[LA].h["Expenses"].filas) == 1
    and L[LA].h["PurchaseOrders"].dicts()[0]["ExpenseID"] == _g[0]["ID"], (_r, len(L[LA].h["Expenses"].filas)))
L[LA].h["PurchaseOrders"].filas[0][orders.HEADERS.index("Status")] = orders.CANCELADA
chk("una cancelada no se recibe", not orders.marcar_recibida("ORD-1", None, "ana")[0])

L = mundo()
soy("ofia")
L[LA].pon("Assets", inventory.ACTIVOS_HEADERS, {"ID": "ACT-1", "Group": "empA", "Name": "Taladro", "Status": inventory.DISPONIBLE, "Active": "SI",
                                             "LocationType": "warehouse", "LocationRef": "Shelf A"})
L[LA].pon("AssetMovements", inventory.MOV_HEADERS)
limpia_caches()
inventory.get_activo("ACT-1")
_ga0 = inventory.get_activo
_foto = dict(inventory.get_activo("ACT-1"))
_r1 = inventory.salida("ACT-1", "empA", usuario="ana", hacia_tipo="user", hacia_ref="ana")
inventory.get_activo = lambda aid: dict(_foto)                                        # Bob miró antes que Ana lo sacara
_r2 = inventory.salida("ACT-1", "empA", usuario="bob", hacia_tipo="user", hacia_ref="bob")
inventory.get_activo = _ga0
_a = L[LA].h["Assets"].dicts()[0]
chk("⚠️ dos salidas del mismo equipo: la segunda se niega, y sigue en manos de la primera", _r1[0] and not _r2[0] and "just changed" in _r2[1]
    and _a["AssignedTo"] == "ana" and len(L[LA].h["AssetMovements"].filas) == 1, (_r1, _r2, _a["AssignedTo"]))
_r3 = inventory.entrada("ACT-1", "empA", bodega="Shelf A")
chk("y lo normal (devolverlo) sigue yendo", _r3[0] and L[LA].h["Assets"].dicts()[0]["Status"] == inventory.DISPONIBLE, _r3)
chk("las cinco acciones que mueven un equipo comparan con cómo estaba", fuente("core/inventory.py").count("si=a)") == 5,
    fuente("core/inventory.py").count("si=a)"))

L = mundo()
soy("ofia")
L[LA].pon("DailyLogs", daily_log.HEADERS)
L[LA].pon("Tasks", tareas.HEADERS)
L[LA].pon("WhatsAppPeople", whatsapp.HEADERS_PERSONAS)


def propuesta(tipo="log", **k):
    d = {"ItemID": "W1", "Group": "empA", "ProjectID": "PRJ-0001", "Chat": "Obra", "Type": tipo, "Status": whatsapp.PENDIENTE,
         "Summary": "Belts in", "Detail": json.dumps({"day": HOY.isoformat(), "text": "Belts in", "author_login": "ana"}), "Sender": "Ana"}
    d.update(k)
    L[LA].pon("WhatsAppItems", whatsapp.HEADERS_ITEMS, d)
    limpia_caches()
    st.session_state.pop("_flash", None)
    return d


from core import flash                                                        # noqa: E402
_dichos = []
flash.poner = lambda tipo, texto: _dichos.append((tipo, texto))
_it = propuesta()
whatsapp_ui._hacer("log", _it, "empA")
_dichos.clear()
whatsapp_ui._hacer("log", _it, "empA")                                       # otra persona, con su tarjeta de antes
chk("⚠️ confirmar el mismo parte de WhatsApp dos veces: un parte, y se dice quién lo hizo", len(L[LA].h["DailyLogs"].filas) == 1
    and len(_dichos) == 1 and "already dealt with" in _dichos[0][1], (len(L[LA].h["DailyLogs"].filas), _dichos))
L[LA].h["DailyLogs"].filas.clear()
_it = propuesta()
whatsapp.vigente("W1", "empA")
whatsapp._registros(whatsapp.SHEET_ITEMS, "empA")                             # la caché, con la propuesta esperando…
L[LA].h["WhatsAppItems"].append_row([str(dict(_it, Status=whatsapp.DESCARTADA, DecidedBy="bob").get(h, "")) for h in whatsapp.HEADERS_ITEMS])
_dichos.clear()
whatsapp_ui._hacer("log", _it, "empA")
chk("descartada hace un momento desde otro sitio (la caché aún la da por pendiente): no se guarda y se dice",
    not L[LA].h["DailyLogs"].filas and len(_dichos) == 1 and "already dealt with by bob" in _dichos[0][1], _dichos)
_it = propuesta()
MUNDO.no_escribe = {"WhatsAppItems"}
_dichos.clear()
whatsapp_ui._hacer("log", _it, "empA")
_d1 = list(_dichos)
MUNDO.sano()
whatsapp_ui._hacer("log", _it, "empA")
chk("si falla apuntar que se confirmó, se dice que el parte SÍ está, y repetir no lo duplica", len(L[LA].h["DailyLogs"].filas) == 1
    and "is saved" in _d1[0][1] and whatsapp.vigente("W1", "empA").get("Status") == whatsapp.CONFIRMADA, (_d1, L[LA].h["DailyLogs"].filas))
_it = propuesta("todo")
tareas.crear("PRJ-0001", "empA", "Belts in", "ofia")
_dichos.clear()
whatsapp_ui._hacer("todo", _it, "empA")
chk("una tarea que ya está en la lista queda confirmada (no «Not needed»)", whatsapp.vigente("W1", "empA").get("Status") == whatsapp.CONFIRMADA
    and len(L[LA].h["Tasks"].filas) == 1, (_dichos, whatsapp.vigente("W1", "empA").get("Status")))

# ═══════════════════════════ E · lo que quedaba a medias ═══════════════════════════
print("\n== E · lo que quedaba a medias ==")
from core import stages as ST                                                 # noqa: E402
L = mundo()
soy("ana", "field")
_plan = projects.plan_nuevo("Installation", ())
_filas = __import__("core.schedule", fromlist=["x"]).filas_de_etapas("Installation", 8, ())
L[LA].pon("Activities", projects.ACTIVITIES_HEADERS, *[{"ProjectID": "PRJ-0001", "Order": i + 1, "Name": f.get("nombre", "e"),
                                                     "DurationDays": "1", "Weight": f.get("peso", 1), "Progress": "0"} for i, f in enumerate(_filas)])
L[LA].h["Projects"].filas[0][L[LA].h["Projects"].cab.index("StagePlanJSON")] = _plan
L[LA].h["Projects"].filas[0][L[LA].h["Projects"].cab.index("Progress")] = "0"
L[LA].pon("StageProgress", stage_progress.HEADERS)
limpia_caches()
_prj = projects.get_project("PRJ-0001")
_det = stage_progress.detalle("PRJ-0001", _prj)
_et = _det[0]
MUNDO.no_escribe = {"Activities"}
_r = stage_progress.acreditar("PRJ-0001", "empA", _prj, [{"etapa": _et["orden"], "actividad": a["nombre"], "pct": 100} for a in _et["actividades"]], "ana")
MUNDO.sano()
limpia_caches()
_atras = stage_progress.desfasadas("PRJ-0001", _prj)
chk("DAT-06 · falló la segunda escritura: la etapa sale al 100 % y la obra no, y se SABE", not _r[0] and _atras == [(_et["orden"], 100.0, 0.0)], (_r, _atras))
_r = stage_progress.acreditar("PRJ-0001", "empA", _prj, [], "ana", recalcular=[o for o, _a, _b in _atras])
limpia_caches()
chk("…y «Update the project» lo pone al día sin volver a marcar nada", _r[0] and not stage_progress.desfasadas("PRJ-0001", _prj)
    and float(L[LA].h["Projects"].dicts()[0]["Progress"]) > 0 and len(L[LA].h["StageProgress"].filas) == len(_et["actividades"]),
    (_r, L[LA].h["Projects"].dicts()[0]["Progress"]))
_SPU = fuente("core/stage_progress_ui.py")
chk("la pantalla lo ofrece", "SP.desfasadas(pid, prj) if editable" in _SPU and "recalcular=[o for o, _a, _b in _atras]" in _SPU)

L = mundo()
soy("ana", "field")
_ci0 = timeclock.clock_in
timeclock.clock_in = lambda n, p, *a, **k: (False, "429") if k.get("tipo") == timeclock.TIPO_GENERAL else _ci0(n, p, *a, **k)
_r = timeclock.fichar_proyecto("Ana", "Torre de A", "empA", "ana", "PRJ-0001")
chk("HOR-11 · si no se abre la jornada, no se ficha la obra (ese día no se pagaba), y se dice", not _r[0] and "workday could not be opened" in _r[1]
    and not L[LA].h["Sheet1"].filas, _r)
timeclock.clock_in = _ci0
timeclock.clock_in("Ana", "", "", "empA", tipo=timeclock.TIPO_GENERAL, usuario="ana")
_os0, _n = timeclock.open_sessions, [0]


def _vieja(*a, **k):
    _n[0] += 1
    return {timeclock.TIPO_GENERAL: None, timeclock.TIPO_PROYECTO: None} if _n[0] == 1 else _os0(*a, **k)


timeclock.open_sessions = _vieja
_r = timeclock.fichar_proyecto("Ana", "Torre de A", "empA", "ana", "PRJ-0001")
timeclock.open_sessions = _os0
chk("…pero si la jornada YA estaba abierta (la caché iba atrasada), la obra se ficha", _r[0] and len(L[LA].h["Sheet1"].filas) == 2, _r)

# Firmar tarde
from reportlab.pdfgen import canvas as _cv                                    # noqa: E402
import io                                                                     # noqa: E402


def _pdf():
    b = io.BytesIO()
    c = _cv.Canvas(b)
    c.drawString(50, 50, "x")
    c.save()
    return b.getvalue()


_drive, _falla = {}, {"sube": False}


def _sube(pid, fname, data, mime=""):
    if _falla["sube"]:
        raise OSError("Drive caído")
    time.sleep(_falla.get("tarda", 0))
    k = f"D{len(_drive) + 1}"
    _drive[k] = data
    return k


drive_store.is_available = drive_store.is_configured = lambda: True
drive_store.upload, drive_store.download, drive_store.delete = _sube, (lambda did: _drive[did]), (lambda did: bool(_drive.pop(did, None)) or True)


def _paginas(did):
    from pypdf import PdfReader
    return len(PdfReader(io.BytesIO(_drive[did])).pages)


for _mod, _hoja, _quien, _id in ((prestart, "PreStarts", "Attendees", "PS-0001"), (falsecar, "FalseCarChecks", "Signers", "FC-0001")):
    _nom = "Pre-Start" if _mod is prestart else "false car"
    L = mundo()
    soy("bob", "field")
    _drive.clear()
    _drive["D0"] = _pdf()
    _falla.update(sube=True, tarda=0)
    L[LA].pon(_hoja, _mod.HEADERS, {"ID": _id, "ProjectID": "PRJ-0001", "Group": "empA", "Date": HOY.isoformat(), "File": "f.pdf", "DriveID": "D0",
                                    _quien: json.dumps([{"name": "Ana", "usuario": "ana", "firmado": True}])})
    L[LA].pon("Documents", projects.DOCUMENTS_HEADERS, {"ProjectID": "PRJ-0001", "Name": "f.pdf", "Type": "x", "DriveID": "D0"})
    limpia_caches()
    _r = _mod.firmar(_id, "empA", "Bob", "B", None, "bob")
    _as = lambda: json.loads(L[LA].h[_hoja].dicts()[0][_quien])               # noqa: E731
    chk(f"CAM-05 · {_nom}: si el PDF no se pudo rehacer, consta y se sabe que le falta su hoja", _r["ok"] and not _r["archivado"]
        and prestart.firma_sin_hoja(_as(), "Bob", "bob") and not prestart.firma_sin_hoja(_as(), "Ana", "ana"), (_r, _as()))
    _falla["sube"] = False
    _r = _mod.firmar(_id, "empA", "Bob", "B", None, "bob")
    _did = L[LA].h[_hoja].dicts()[0]["DriveID"]
    chk(f"…{_nom}: vuelve a firmar, su hoja entra en el PDF y no sale dos veces", _r["ok"] and _r["archivado"] and _did != "D0" and _paginas(_did) == 2
        and [x["name"] for x in _as()] == ["Ana", "Bob"] and not prestart.firma_sin_hoja(_as(), "Bob", "bob"), (_r, _as(), _did))
    _n0 = len(_drive)
    _r = _mod.firmar(_id, "empA", "Bob", "B", None, "bob")
    chk(f"…{_nom}: y una tercera vez no añade nada", _r["ok"] and len(_as()) == 2 and len(_drive) == _n0, (_r, len(_drive)))
    L[LA].h[_hoja].filas[0] = [str({"ID": _id, "ProjectID": "PRJ-0001", "Group": "empA", "Date": HOY.isoformat(), "File": "f.pdf", "DriveID": _did,
                                   _quien: json.dumps(_as())}.get(c, "")) for c in _mod.HEADERS]
    _esc0 = len(MUNDO.escrito)
    _mod.firmar(_id, "empA", "Cy", "C", None, "cy")
    _suyas = [q for h, q in MUNDO.escrito[_esc0:] if h == _hoja]
    chk(f"…{_nom}: quién firmó y su PDF, en UNA escritura", _suyas == ["batch"], _suyas)
    # CAM-10 · siete a la vez, en siete documentos: nadie espera a los demás
    L = mundo()
    soy("bob", "field")
    _drive.clear()
    _drive["D0"] = _pdf()
    _falla["tarda"] = 0.5
    L[LA].pon(_hoja, _mod.HEADERS, *[{"ID": f"X-{i}", "ProjectID": "PRJ-0001", "Group": "empA", "Date": HOY.isoformat(), "File": f"{i}.pdf",
                                     "DriveID": "D0", _quien: "[]"} for i in range(7)])
    limpia_caches()
    _mod._ws()
    _cs0, hojas.CERROJO_S = hojas.CERROJO_S, 1.5
    _t0 = time.monotonic()
    _r = a_la_vez(*[lambda i=i: _mod.firmar(f"X-{i}", "empA", "Bob", "B", None, "bob")["ok"] for i in range(7)], retraso=0.0)
    _seg = time.monotonic() - _t0
    hojas.CERROJO_S = _cs0
    chk(f"CAM-10 · {_nom}: siete firmas a la vez, en obras distintas, firman las siete", _r == [True] * 7
        and all(len(json.loads(d[_quien])) == 1 for d in L[LA].h[_hoja].dicts()), (_r, round(_seg, 1)))
    _falla["tarda"] = 0.2
    L[LA].h[_hoja].filas[0][_mod.HEADERS.index(_quien)] = "[]"
    L[LA].h[_hoja].filas[0][_mod.HEADERS.index("DriveID")] = "D0"
    _drive["D0"] = _pdf()
    _r = a_la_vez(*[lambda u=u: _mod.firmar("X-0", "empA", u, "x", None, u)["ok"] for u in ("u1", "u2", "u3")], retraso=0.0)
    _d0 = L[LA].h[_hoja].dicts()[0]
    chk(f"…{_nom}: y tres en el MISMO documento salen las tres, con sus tres hojas", _r == [True] * 3 and len(json.loads(_d0[_quien])) == 3
        and _paginas(_d0["DriveID"]) == 4, (_r, _d0[_quien], _paginas(_d0["DriveID"])))
_falla["tarda"] = 0

# CAM-11
L = mundo()
soy("ana", "field")
_drive.clear()
MUNDO.no_escribe = {"PreStarts"}
_r = prestart.submit(dict(_PS))
chk("CAM-11 · si la fila del Pre-Start falla, su PDF no se queda en Files con un número que no existe", not _r["ok"] and not _drive
    and not L[LA].h["Documents"].filas and not _r["drive_id"], (_r["error"], list(_drive), L[LA].h["Documents"].filas))
MUNDO.no_escribe = {"FalseCarChecks"}
_rs = {k: {"res": falsecar.PASA} for k, _t in falsecar.CHECKS}
_r = falsecar.submit({"grupo": "empA", "proyecto_id": "PRJ-0001", "resultados": _rs, "nombre": "Ana", "iniciales": "A", "usuario": "ana", "firma": None,
                      "gestor": True, "fecha": HOY})
chk("…y el del false car tampoco", not _r["ok"] and not _drive and not L[LA].h["Documents"].filas, (_r["error"], list(_drive)))
MUNDO.sano()

# CAM-01 · la red: una alarma que no llegó a abrirse
drive_store.is_available = drive_store.is_configured = lambda: False
_viejo_t = (datetime.now() - timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M")
from core import clock                                                        # noqa: E402
_now0 = clock.now
clock.now = lambda g=None: datetime.now()
_fila = {"ID": "PS-1", "ProjectID": "PRJ-0001", "Group": "empA", "Date": clock.today("empA").isoformat(), "NearMiss": "YES", "NearMissDesc": "fall",
         "S1JSON": json.dumps({prestart.CHECKS_S1[0][0]: "NO"}), "S3JSON": "{}", "Attendees": "[]", "CreatedBy": "ana", "Created": _viejo_t}
L = mundo()
soy("ofia")
L[LA].pon("PreStarts", prestart.HEADERS, _fila)
limpia_caches()
_n1 = prestart.reponer_alarmas("PRJ-0001", "empA", "Torre")
_n2 = prestart.reponer_alarmas("PRJ-0001", "empA", "Torre")
_ms = [a["Message"] for a in L[LA].h["Alerts"].dicts()]
chk("CAM-01 · un Pre-Start con near miss y un NO sin alarma: se abren las dos, una vez", (_n1, _n2) == (2, 0) and len(_ms) == 2
    and _ms[0].startswith(prestart.MSG_NEAR_MISS) and "marked NO" in _ms[1], (_n1, _n2, _ms))
L[LA].pon("Alerts", alerts.ALERTS_HEADERS)
L[LA].pon("PreStarts", prestart.HEADERS, dict(_fila, Created=datetime.now().strftime("%Y-%m-%d %H:%M")))
limpia_caches()
chk("…pero no la de uno que se está guardando ahora mismo", prestart.reponer_alarmas("PRJ-0001", "empA") == 0)
_kx = falsecar.CHECKS[0][0]
L[LA].pon("FalseCarChecks", falsecar.HEADERS, {"ID": "FC-1", "ProjectID": "PRJ-0001", "Group": "empA", "Date": clock.today("empA").isoformat(),
                                               "ResultsJSON": json.dumps({_kx: {"res": falsecar.FALLA, "nota": "hoist loose"}}), "Signers": "[]",
                                               "CreatedBy": "ana", "Created": _viejo_t})
limpia_caches()
_d = falsecar.del_dia("PRJ-0001", clock.today("empA"))
_n1, _n2 = falsecar.reponer_alarma(_d, "empA", "Torre"), falsecar.reponer_alarma(_d, "empA", "Torre")
chk("…y la X del false car, igual", (_n1, _n2) == (True, False) and "hoist loose" in L[LA].h["Alerts"].dicts()[0]["Message"], (_n1, _n2))
clock.now = _now0
chk("las dos tarjetas de «ya hecho» lo miran", "PS.reponer_alarmas(pid, grupo" in fuente("core/prestart_ui.py")
    and "FC.reponer_alarma(d, grupo" in fuente("core/falsecar_ui.py"))

# PRB-03 · el expediente
_HO = '''
import streamlit as st
from core import handover as H, handover_ui as HU
_f = lambda c, n, e: {"clave": c, "nombre": n, "estado": e, "letra": c, "detalle": "d", "fuente": H.TERCERO, "nota": ""}
_h = st.session_state.setdefault("hechos", [])
HU.contexto = lambda *a, **k: {}
HU.H = type("X", (), {"estado": staticmethod(lambda c: [_f(k, n, H.OK if k in [x[1] for x in _h] else H.FALTA) for k, n in
    (("b", "OM manuals"), ("d", "Manufacturer"), ("e", "Other"))]), "resumen": staticmethod(lambda f: {"ok": 0, "parcial": 0, "falta": 3, "total": 3}),
    "incoherencias": staticmethod(lambda c: []), "OK": H.OK, "FALTA": H.FALTA, "PARCIAL": H.PARCIAL, "TERCERO": H.TERCERO, "COPEX": H.COPEX})
HU._subir = lambda pid, fh, item: (_h.append((fh.name, item)), (True, "ok"))[1]
HU.boton_paquete = lambda *a, **k: None
HU.render("P1", "empA", {})
'''
_at = AppTest.from_string(_HO, default_timeout=120).run()
_sb = _at.selectbox[0]
chk("PRB-03 · el requisito nace sin elegir", _sb.value is None and not _at.exception, (_sb.value, [e.message for e in _at.exception]))
_boton = lambda at: next(b for b in at.button if "Attach" in b.label)         # noqa: E731
_sb.set_value("OM manuals")
_at.file_uploader[0].set_value([("om.pdf", b"x", "application/pdf")]) if hasattr(_at.file_uploader[0], "set_value") else None
_boton(_at).click()
_at.run()
_h1 = list(_at.session_state["hechos"])
_vacio = _at.selectbox[0].value is None
_boton(_at).click()
_at.run()
chk("⚠️ …y tras adjuntar, otro toque no adjunta el mismo archivo al requisito siguiente", len(_h1) == 1 and _h1[0][1] == "b" and _vacio
    and list(_at.session_state["hechos"]) == _h1, (_h1, _vacio, _at.session_state["hechos"], [e.message for e in _at.exception]))

# IAS-04 · la tarjeta del asistente
print("\n== IAS-04 · cerrar el panel mientras guarda ==")
_mem0 = chat_ui.memorizar
chat_ui.memorizar = lambda: None
soy("ana", "field")
_acc = {"id": "t1", "titulo": "Daily log", "detalle": "x", "tipo": "parte", "datos": {}}


class Corte(BaseException):
    """Como `RerunException`: ningún `except Exception` la ve."""


def _ejecuta(guarda):
    st.session_state["chat_history"] = []
    st.session_state[chat_ui._LISTA] = [dict(_acc)]
    st.session_state[chat_ui._PET] = {"id": "t1", "si": True}

    def _conf(a, ctx):
        if guarda:
            ctx["apuntar"]("Daily log saved.")
        raise Corte()
    _c0, chat_tools.confirmar = chat_tools.confirmar, _conf
    try:
        chat_ui.atender()
    except Corte:
        pass
    finally:
        chat_tools.confirmar = _c0
    chat_ui.recoger_lo_cortado()
    return [m["content"] for m in st.session_state["chat_history"]], [x["id"] for x in chat_ui.pendientes()]


_h, _p = _ejecuta(False)
chk("cortada antes de guardar: la tarjeta VUELVE y se dice", _p == ["t1"] and "interrupted" in _h[-1], (_h, _p))
_h, _p = _ejecuta(True)
chk("cortada con el parte ya guardado: se dice que está, y la tarjeta no vuelve", _p == [] and _h == ["✅ Daily log saved."], (_h, _p))
st.session_state["chat_history"] = []
st.session_state[chat_ui._LISTA] = [dict(_acc)]
st.session_state[chat_ui._PET] = {"id": "t1", "si": False}
chat_ui.atender()
chat_ui.recoger_lo_cortado()
chk("«Cancel» no deja nada pendiente", len(st.session_state["chat_history"]) == 1 and not chat_ui.pendientes())
st.session_state["chat_history"] = []
st.session_state[chat_ui._LISTA] = [dict(_acc)]
st.session_state[chat_ui._PET] = {"id": "t1", "si": True}
_c0, chat_tools.confirmar = chat_tools.confirmar, lambda a, ctx: (True, "Daily log saved.")
chat_ui.atender()
chat_tools.confirmar = _c0
chat_ui.recoger_lo_cortado()
chk("confirmada hasta el final: se dice una vez y no vuelve", [m["content"] for m in st.session_state["chat_history"]] == ["✅ Daily log saved."]
    and not chat_ui.pendientes(), [m["content"] for m in st.session_state["chat_history"]])
chat_ui.memorizar = _mem0
_CT = fuente("core/chat_tools.py")
chk("el parte se apunta como guardado ANTES de soltar la pasada para leerlo", _CT.index('ctx.get("apuntar")') < _CT.index("sin_cortes.soltar()")
    < _CT.index("reg, _m = AG.leer(texto, plan, dia, mapa"))

print("\n" + ("TODO OK" if not FALLOS else "FALLOS: " + "; ".join(FALLOS)) + f"  ({N_OK[0]} comprobaciones)")
sys.exit(1 if FALLOS else 0)
