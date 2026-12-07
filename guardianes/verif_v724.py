# -*- coding: utf-8 -*-
"""v724 · WhatsApp: lo visto midiendo v723 en producción (02/12/2026).

  (1) ⚠️ dos fotos de Vic del MISMO segundo salieron con el mismo nombre en los documentos de PRJ-0038: si la obra ya
      tiene ese nombre, « (2)», « (3)»… (`nombre_libre`, como el paquete de entrega de v712);
  (2) ⚠️ lo que espera a la oficina sin obra recibe la de su chat cuando la oficina la dice (`_dar_obra`): el plano de
      VDCO subió a PRJ-0038 y su propuesta seguía pidiendo obra; una versión NUEVA, sin confirmar nada;
  (3) la obra de una persona un día, UNA definición (`whatsapp.obras_de_persona`: tablero; si no, fichaje), para el
      puente y para la conversación de la obra, que ya enseña lo de un chat de persona de los días en que esa persona
      estaba en ella (PRJ-0038 decía «0 messages» con 4 propuestas de VDCO) — la PRIMERA obra, como el puente;
  (4) lo que se veía mal: los pies de las cifras cortados a 1024 px, la columna de obra estrecha, «Confirm as Yo's…»
      con otro autor elegido y el título de una sección partido en dos líneas en una columna estrecha (toda la app).
Sin red ni hoja real: todo sustituido.
"""
import io
import json
import os
import sqlite3
import sys
import tempfile
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import streamlit as st                                            # noqa: E402
st.session_state["auth"] = {"usuario": "admin1", "nombre": "Office", "rol": "administrator", "grupo": "cliente1"}
from core import whatsapp as W, clock, timeclock                  # noqa: E402
import importlib.util                                             # noqa: E402
_spec = importlib.util.spec_from_file_location("whatsapp_puente_v724", os.path.join(RAIZ, "whatsapp_puente.py"))
WP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(WP)

SYD = ZoneInfo("Australia/Sydney")
_zona_real, _sid_real, _registros_real = clock._zone, timeclock.sheet_id_para, W._registros
clock._zone = lambda grupo=None: SYD
timeclock.sheet_id_para = lambda title="", grupo=None: "LIBRO"

n_ok, fallos = 0, []


def chk(q, cond, det=""):
    global n_ok
    if cond:
        n_ok += 1
        print("   ok   %s" % q)
    else:
        fallos.append(q)
        print("   FALLO %s%s" % (q, ("  -> " + str(det)) if det else ""))


def sec(x):
    print("\n" + x)
    print("-" * 70)


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8").read()


sec("1. ⚠️ Dos archivos con el mismo nombre en la misma obra: « (2)»")
chk("`nombre_libre`: libre → el mismo; repetido → « (2)» antes de la extensión",
    WP.nombre_libre("WhatsApp 2026-12-01 19-14 Vic.jpg", []) == "WhatsApp 2026-12-01 19-14 Vic.jpg"
    and WP.nombre_libre("WhatsApp 2026-12-01 19-14 Vic.jpg", ["WhatsApp 2026-12-01 19-14 Vic.jpg"])
    == "WhatsApp 2026-12-01 19-14 Vic (2).jpg")
chk("…sin distinguir mayúsculas y saltando los que ya existen («(2)» ocupado → «(3)»)",
    WP.nombre_libre("a.jpg", ["A.JPG", "a (2).jpg"]) == "a (3).jpg")
from core import drive_store as dr, projects as P                # noqa: E402
_dr_up, _p_ld, _p_ad, _dd = dr.upload, P.list_documents, P.add_document, WP._drive_desde
SUBIDOS, APUNTADOS = [], []
DOCS = {"PRJ-38": ["WhatsApp 2026-12-01 19-14 Vic.jpg"]}
dr.upload = lambda pid, nombre, datos, mime: (SUBIDOS.append((pid, nombre)), "F%d" % len(SUBIDOS))[1]
P.list_documents = lambda pid: [{"Name": n} for n in DOCS.get(pid, [])]
P.add_document = lambda pid, nombre, tipo, fid, subido_por="", handover_item="": (
    APUNTADOS.append((pid, nombre, tipo)), DOCS.setdefault(pid, []).append(nombre), (True, "ok"))[2]
WP._drive_desde = lambda g: None
_tmp = tempfile.mkdtemp(prefix="wa724_")
_foto = os.path.join(_tmp, "86FD28_2026-12-01-08-14-42.jpg")
open(_foto, "wb").write(b"\xff\xd8foto")
T0 = int(datetime(2026, 12, 1, 8, 14, 42, tzinfo=timezone.utc).timestamp() * 1000)
_ev = {"time": T0, "sender": "Vic", "extra": json.dumps({"mimetype": "image/jpeg"})}
WP.subir_archivo("cliente1", "PRJ-38", _foto, _ev)
WP.subir_archivo("cliente1", "PRJ-38", _foto, _ev)
chk("⚠️ la segunda foto del mismo segundo sale «… Vic (2).jpg» y la tercera «… (3)» (subida y apuntada así)",
    [n for _p, n in SUBIDOS] == ["WhatsApp 2026-12-01 19-14 Vic (2).jpg", "WhatsApp 2026-12-01 19-14 Vic (3).jpg"]
    and [n for _p, n, _t in APUNTADOS] == [n for _p, n in SUBIDOS], (SUBIDOS, APUNTADOS))
P.list_documents = lambda pid: (_ for _ in ()).throw(RuntimeError("429"))
WP.subir_archivo("cliente1", "PRJ-39", _foto, _ev)
chk("…y sin poder leer la lista, se sube igual (un nombre repetido no pierde nada)",
    SUBIDOS[-1] == ("PRJ-39", "WhatsApp 2026-12-01 19-14 Vic.jpg"), SUBIDOS[-1])
dr.upload, P.list_documents, P.add_document, WP._drive_desde = _dr_up, _p_ld, _p_ad, _dd


sec("2. ⚠️ Lo que espera sin obra recibe la de su chat (`_dar_obra`), sin confirmar nada")
ESQ = """CREATE TABLE events (seq INTEGER PRIMARY KEY AUTOINCREMENT, event TEXT, chat TEXT, id TEXT, target TEXT,
  time INTEGER, sender TEXT, sender_id TEXT, phone TEXT, kind TEXT, text TEXT, reply_to TEXT, extra TEXT,
  media_path TEXT, recorded INTEGER);
CREATE TABLE messages (chat TEXT, id TEXT, time INTEGER, sender TEXT, text TEXT, kind TEXT, sender_id TEXT, phone TEXT,
  reply_to TEXT, extra TEXT, media_path TEXT, edited_time INTEGER, deleted_time INTEGER, secret TEXT,
  PRIMARY KEY(chat, id));
CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT);"""


def carpeta():
    c = tempfile.mkdtemp(prefix="wa724_")
    os.makedirs(os.path.join(c, "local"))
    json.dump([{"name": "Obra", "type": "group", "grupo": "cliente1", "project": "PRJ-1"},
               {"name": "Socio", "type": "direct", "grupo": "cliente1", "project": ""}],
              open(os.path.join(c, "chats.json"), "w", encoding="utf-8"))
    db = sqlite3.connect(os.path.join(c, "local", "live.sqlite"))
    db.executescript(ESQ)
    db.executemany("INSERT INTO state VALUES (?, ?)", [("alive", str(T0)), ("connection", "open"), ("since", str(T0))])
    db.commit()
    db.close()
    return c


def _it(iid, chat, pid, estado, tel, tipo="log"):
    return {"ItemID": iid, "Group": "cliente1", "ProjectID": pid, "Chat": chat, "Type": tipo, "Status": estado,
            "Summary": iid, "Sender": "x", "SenderPhone": tel, "MessageDate": "2026-11-30 14:20:00"}


class Ofi:
    def __init__(self):
        self.f = {"cliente1": {}}
        self.p = {"614000002": {"Phone": "614000002", "Name": "Vic", "Role": "crew", "Login": "campo000"},
                  "614000001": {"Phone": "614000001", "Name": "Mick", "Role": "builder", "Login": ""}}
        self.aj = dict(W.AJUSTES_POR_DEFECTO, enabled="NO")
        self.filas = [_it("P1", "Socio", "", "pending", "614000002"), _it("P2", "Socio", "PRJ-5", "pending", "614000002"),
                      _it("P3", "Socio", "", "confirmed", "614000002"), _it("P4", "Socio", "", "pending", "614000001"),
                      _it("P5", "Obra", "", "info", "614000001", "issue")]
        self.anot, self.pedidas = [], []

    def chats(self, g):
        return self.f.setdefault(g, {})

    def personas(self, g):
        return dict(self.p)

    def ajustes(self, g):
        return dict(self.aj)

    def propuestas(self, g):
        return list(W._ultimas(self.filas, "ItemID").values())       # manda la ÚLTIMA versión, como la app

    def anotar(self, g, filas, hoja, cab):
        self.anot.append((hoja, [dict(zip(cab, f)) for f in filas]))
        if hoja == W.SHEET_CHATS:
            for f in filas:
                self.f[g][f[0]] = dict(zip(cab, f))
        if hoja == W.SHEET_ITEMS:
            self.filas += [dict(zip(cab, f)) for f in filas]

    def obras_de(self, login, g, dia):
        self.pedidas.append((login, dia))
        return ["PRJ-9"] if login == "campo000" else []

    def nombre_obra(self, pid, g):
        return pid

    def hoy(self, g):
        return date(2026, 12, 1)


OF = Ofi()
_c = carpeta()
_args = dict(subir=lambda g, f: None, marcar=lambda g, v: None, archivo=lambda *a: "", oficina=OF,
             leer=lambda *a: ([], [], {"usd": 0}))
r1 = WP.correr(_c, **_args)
_v = {x["ItemID"]: x for h, xs in OF.anot if h == W.SHEET_ITEMS for x in xs}
chk("⚠️ lo de un chat de PERSONA sin obra recibe la de esa persona EL DÍA del mensaje (Vic, crew → campo000 → PRJ-9)",
    _v.get("P1", {}).get("ProjectID") == "PRJ-9" and ("campo000", date(2026, 11, 30)) in OF.pedidas, (_v, OF.pedidas))
chk("…y lo de un chat de OBRA, la del chat (P5 → PRJ-1)", _v.get("P5", {}).get("ProjectID") == "PRJ-1", _v)
chk("…⚠️ sin confirmar nada: la versión nueva conserva su estado (pending, info)",
    _v.get("P1", {}).get("Status") == "pending" and _v.get("P5", {}).get("Status") == "info", _v)
chk("…no toca lo que ya tenía obra, lo decidido ni lo de alguien sin usuario (P2, P3, P4)",
    not {"P2", "P3", "P4"} & set(_v) and r1.get("con_obra") == 2, (sorted(_v), r1.get("con_obra")))
r2 = WP.correr(_c, **_args)
chk("⚠️ y la pasada siguiente no vuelve a escribirlas (una vez)", r2.get("con_obra") == 0, r2)
chk("el puente cuenta `con_obra` (en su registro de cada pasada)", "con_obra" in WP.CUENTAS)


sec("3. La obra de una persona un día: UNA definición, y la conversación la usa")
from core import route_ui, timeclock as TC                        # noqa: E402
_od, _opd = route_ui.obras_de_mi_dia, TC.obras_por_dia
route_ui.obras_de_mi_dia = lambda login, g, dia: [{"ID": "PRJ-7"}, {"ID": "PRJ-8"}] if login == "ana" else []
TC.obras_por_dia = lambda g, a, b: {(a, "PRJ-6"): {"usuarios": ["bob"]}}
chk("`obras_de_persona`: el TABLERO primero (en su orden)", W.obras_de_persona("ana", "g", date(2026, 12, 1))
    == ["PRJ-7", "PRJ-8"])
chk("…y sin tablero, donde fichó", W.obras_de_persona("bob", "g", date(2026, 12, 1)) == ["PRJ-6"])
route_ui.obras_de_mi_dia, TC.obras_por_dia = _od, _opd
chk("el puente usa ESA definición (no una copia)", "W.obras_de_persona, login, g, dia" in fuente("whatsapp_puente.py")
    and "route_ui.obras_de_mi_dia" not in fuente("whatsapp_puente.py"))
from core import whatsapp_ui as U                                 # noqa: E402
CHATS = [{"Chat": "VDCO", "Kind": "person", "ProjectID": "", "Person": "campo000", "Active": "YES"},
         {"Chat": "Sin", "Kind": "person", "ProjectID": "", "Person": "", "Active": "YES"}]
W._registros = lambda hoja, grupo=None: {W.SHEET_CHATS: CHATS}.get(hoja, [])
_odp = W.obras_de_persona
DIAS = {date(2026, 11, 30): ["PRJ-1", "PRJ-2"], date(2026, 12, 1): ["PRJ-2", "PRJ-1"]}
W.obras_de_persona = lambda login, g, dia: DIAS.get(dia, []) if login == "campo000" else []
FILAS = [{"Event": "message", "MessageID": "m1", "Chat": "VDCO", "ProjectID": "", "Date": "2026-11-30 10:00:00",
          "Text": "del 30"},
         {"Event": "message", "MessageID": "m2", "Chat": "VDCO", "ProjectID": "", "Date": "2026-12-01 10:00:00",
          "Text": "del 1"},
         {"Event": "message", "MessageID": "m3", "Chat": "VDCO", "ProjectID": "PRJ-3", "Date": "2026-11-30 11:00:00",
          "Text": "con obra"},
         {"Event": "message", "MessageID": "m4", "Chat": "Sin", "ProjectID": "", "Date": "2026-11-30 11:00:00",
          "Text": "chat sin persona"},
         {"Event": "edit", "Target": "m1", "Chat": "VDCO", "ProjectID": "", "Date": "2026-12-01 09:00:00",
          "Text": "del 30, editado el 1"}]
_mc = U._mensajes_cached
U._mensajes_cached = lambda libro, grupo: FILAS
_c1, _c2 = U._conversacion("PRJ-1", "cliente1"), U._conversacion("PRJ-2", "cliente1")
chk("⚠️ la conversación de la obra trae lo del chat de PERSONA de los días en que estaba en ELLA (PRJ-1: el 30)",
    [m["MessageID"] for m in _c1] == ["m1"], _c1)
chk("…solo la PRIMERA obra de ese día, como el puente (el 1/12 es de PRJ-2, no de PRJ-1)",
    [m["MessageID"] for m in _c2] == ["m2"], _c2)
chk("…con su edición aunque sea de OTRO día, y nunca lo que ya tiene otra obra ni un chat sin persona",
    _c1 and _c1[0]["Text"] == "del 30, editado el 1" and not {"m3", "m4"} & {m["MessageID"] for m in _c1 + _c2})
U._mensajes_cached, W.obras_de_persona = _mc, _odp


sec("4. Lo que se veía mal (AppTest)")
from streamlit.testing.v1 import AppTest                          # noqa: E402
GUION = r'''
import sys, json
from zoneinfo import ZoneInfo
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
from core import whatsapp as W, whatsapp_ui as U, daily_log as DL, flash, clock, timeclock
E = st.session_state["_esc"]
st.session_state["auth"] = {"usuario": "admin1", "nombre": "Office", "rol": "administrator", "grupo": "cliente1"}
clock._zone = lambda grupo=None: ZoneInfo("Australia/Sydney")
timeclock.sheet_id_para = lambda title="", grupo=None: "LIBRO"
P = [dict(x) for x in E["props"]]
CH = [{"Chat": "Obra", "Kind": "group", "ProjectID": "PRJ-1", "Person": "", "Active": "YES"}]
W._registros = lambda hoja, grupo=None: {W.SHEET_ITEMS: P, W.SHEET_CHATS: CH}.get(hoja, [])
W.personas = lambda g=None: {}
W.ajustes = lambda g=None: dict(W.AJUSTES_POR_DEFECTO)
W.estado = lambda g=None: {"Updated": "2026-12-01T13:04:00+00:00", "Chats": "Obra"}
W.aviso = lambda g=None, ahora=None: ""
W.anotar = lambda g, filas, hoja=None, cabeceras=None: None
DL.crear = lambda *a, **k: (st.session_state.__setitem__("_dl", (a, k)), (True, "DL-1"))[1]
U._conversacion = lambda pid, g: []
U._obras = lambda g: {"PRJ-1": "Obra uno"}
U._usuarios = lambda g: {"campo000": "campo000 · Vic", "Admin2": "Admin2 · Bobo"}
flash.mostrar()
if E["v"] == "obra":
    U.render_obra("PRJ-1", "cliente1")
else:
    U.render_ajustes("cliente1")
'''
PROPS = [{"ItemID": "WI-Y", "Type": "log", "Status": "pending", "ProjectID": "PRJ-1", "Chat": "Obra", "Sender": "Yo",
          "SenderPhone": "", "Summary": "Install Day 74", "MessageDate": "2026-11-29 18:00:00",
          "Detail": json.dumps({"text": "Install Day 74", "day": "2026-11-29", "author_login": ""})},
         {"ItemID": "WI-R", "Type": "question", "Status": "answered", "ProjectID": "PRJ-1", "Chat": "Obra",
          "Sender": "Mick", "Summary": "Boxes?", "AnsweredBy": "Vic", "AnsweredAt": "2026-11-30 14:37:00",
          "MessageDate": "2026-11-30 14:20:00", "Detail": "{}"}]


def app(v):
    a = AppTest.from_string(GUION, default_timeout=60)
    a.session_state["_esc"] = {"v": v, "props": PROPS}
    a.run()
    return a


at = app("obra")
chk("la pestaña de la obra sin excepción", not at.exception, [e.value for e in at.exception][:1])
_ko = {b.key: b.label for b in at.button if str(b.key).startswith("cpxkpi_wao_")}
chk("⚠️ los pies de las cifras, CORTOS (a 1024 px salían «… Home after …» y «… is b…»)",
    _ko.get("cpxkpi_wao_questions", "").endswith("open · 1 answered")
    and _ko.get("cpxkpi_wao_all", "").endswith("proposals for this project"), _ko)
_sb = [s for s in at.selectbox if str(s.key).startswith("wa_autor_")]
_sb[0].set_value("Admin2").run()
chk("⚠️ con el autor ELEGIDO, el botón dice su nombre («Confirm as Bobo's daily log», no «Yo's»)",
    any(b.label == "Confirm as Bobo's daily log" for b in at.button)
    and not any(b.label == "Confirm as Yo's daily log" for b in at.button), [b.label for b in at.button])
at = app("ajustes")
at.radio(key="cpxseg_wa_sec").set_value("chats").run()
_cols = json.loads(at.dataframe[0].proto.columns)
# v729 · al día: «large» (400) dejaba sin sitio a «Kind» y «Person» (cortadas a 800 y a 1024 px); ahora 300 fijos, que
# llevan entera «QA COPEX 2026-11-27 - Lift 4 - prueba integral» (~287 px con el relleno, medido en producción)
_wj = _cols.get("Job", {}).get("width")
chk("la columna de la obra, ANCHA (el nombre salía cortado): fija y de al menos 290 px",
    isinstance(_wj, int) and _wj >= 290, _cols.get("Job"))
_th = fuente("core/theme.py")
chk("el título de una sección no se parte en dos: no se corta y el subtítulo BAJA si no cabe (toda la app)",
    "display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 9px;" in _th
    and ".cpx-sec .t {{ font-size:16px; font-weight: 700; color: {AZUL_OSC}; white-space: nowrap; }}" in _th)

clock._zone, timeclock.sheet_id_para, W._registros = _zona_real, _sid_real, _registros_real
print("\n=== %d verde · %d rojo ===" % (n_ok, len(fallos)))
if fallos:
    for f in fallos:
        print("  ✗", f)
    sys.exit(1)
