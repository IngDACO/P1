# -*- coding: utf-8 -*-
"""v723 · WhatsApp, etapa 2 medida en producción (02/12/2026): lo que salió al usarla como oficina con los chats reales.

  (1) ⚠️ las lecturas de las hojas de WhatsApp van al libro de la EMPRESA que se pide (sin sesión caían en el maestro);
  (2) ⚠️ las personas salen de TODO lo guardado en el PC, no solo de lo nuevo (los que escribieron antes de la etapa 2 no
      salían nunca: en cliente1, 0 personas tras la 1ª pasada); un mensaje SIN teléfono (lo importado del piloto) toma
      el papel por el NOMBRE si es único;
  (3) ⚠️ lo que llegó de un chat de obra antes de que tuviera obra es de la obra que la oficina le dio después (el
      problema y el compromiso de Bryson no se veían en ningún sitio), también en la conversación;
  (4) «To confirm»: todo lo que espera a la oficina, de todas las obras, y el Home lleva ahí (caía en Chats); las
      cifras de arriba se PULSAN; la tarjeta lleva dentro el selector de obra y, si no se sabe el autor, el de autor
      (un parte de «Yo», sin teléfono, solo se podía descartar);
  (5) lo que se veía mal: «last signal» en UTC, «(E1)»/«(E5)» en pantalla, los IDs sueltos en la columna de obra,
      «0 answered» partido en dos líneas, «· ·» en el parte, el interruptor cortado, las horas de obra en texto libre
      («25:00» tumbaba las preguntas del Home).
Sin red ni hoja real: todo sustituido.
"""
import ast
import io
import json
import os
import sqlite3
import sys
import tempfile
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import streamlit as st                                            # noqa: E402
st.session_state["auth"] = {"usuario": "admin1", "nombre": "Office", "rol": "administrator", "grupo": "cliente1"}
from core import whatsapp as W, clock, timeclock, hojas          # noqa: E402
import importlib.util                                             # noqa: E402
_spec = importlib.util.spec_from_file_location("whatsapp_puente_v723", os.path.join(RAIZ, "whatsapp_puente.py"))
WP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(WP)

SYD = ZoneInfo("Australia/Sydney")
_zona_real, _sid_real, _reg_hojas_real = clock._zone, timeclock.sheet_id_para, hojas.registros
_registros_real = W._registros
clock._zone = lambda grupo=None: SYD
timeclock.sheet_id_para = lambda title="", grupo=None: "LIBRO-%s" % (grupo or "sesion")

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


sec("1. ⚠️ Las lecturas van al libro de la empresa que se pide (fuera de una sesión, también)")
LEIDAS = []
hojas.registros = lambda titulo, cabeceras=None, grupo=None: (LEIDAS.append((titulo, grupo)), [])[1]
W.invalidar()
W.ajustes("cliente7")
W.estado("cliente7")
chk("⚠️ `ajustes`, `chats`, `personas`, `propuestas` leen del libro de ESA empresa (sin sesión caían en el maestro)",
    ("WhatsAppAgent", "cliente7") in LEIDAS, LEIDAS)
chk("…y la señal del PC (`estado`), igual", ("WhatsAppStatus", "cliente7") in LEIDAS, LEIDAS)
hojas.registros = _reg_hojas_real
W.invalidar()


sec("2. ⚠️ Las personas, de todo lo guardado en el PC; sin teléfono, por el nombre si es único")
chk("`por_nombre`: el mismo nombre aunque lleve un punto o espacios («Mick.» = «Mick»)",
    W.por_nombre({"1": {"Name": "Mick", "Role": "builder"}}, " Mick. ").get("Role") == "builder")
chk("…⚠️ dos con el mismo nombre: NO se adivina (el nombre puede repetirse; el teléfono es la identidad)",
    W.por_nombre({"1": {"Name": "Vic"}, "2": {"Name": "vic"}}, "Vic") == {})
chk("…sin nombre, nada", W.por_nombre({"1": {"Name": ""}}, "") == {})
ESQ = """CREATE TABLE events (seq INTEGER PRIMARY KEY AUTOINCREMENT, event TEXT, chat TEXT, id TEXT, target TEXT,
  time INTEGER, sender TEXT, sender_id TEXT, phone TEXT, kind TEXT, text TEXT, reply_to TEXT, extra TEXT,
  media_path TEXT, recorded INTEGER);
CREATE TABLE messages (chat TEXT, id TEXT, time INTEGER, sender TEXT, text TEXT, kind TEXT, sender_id TEXT, phone TEXT,
  reply_to TEXT, extra TEXT, media_path TEXT, edited_time INTEGER, deleted_time INTEGER, secret TEXT,
  PRIMARY KEY(chat, id));
CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT);"""
T0 = int(datetime(2026, 11, 30, 3, 20, tzinfo=timezone.utc).timestamp() * 1000)
MIN = 60000
MSGS = [("Obra", "Q1", T0, "Mick", "614000001", "rubbish?"),
        ("Obra", "R1", T0 + 17 * MIN, "Vic", "614000002", "Not rubbish"),
        ("Socio", "X1", T0 + 61 * MIN, "Yo", "614000009", "lol"),
        ("Socio", "X2", T0 + 62 * MIN, "Ana", "614000003", "hola"),
        ("Socio", "X3", T0 + 63 * MIN, "Ana B", "614000003", "otra vez"),
        ("Fuera", "F1", T0 + 64 * MIN, "Zoe", "614000077", "no es de COPEX")]


def carpeta(msgs=MSGS, seq_hecho=True):
    c = tempfile.mkdtemp(prefix="wa723_")
    os.makedirs(os.path.join(c, "local"))
    json.dump([{"name": "Obra", "type": "group", "grupo": "cliente1", "project": "PRJ-1"},
               {"name": "Socio", "type": "direct", "grupo": "cliente1", "project": ""}],
              open(os.path.join(c, "chats.json"), "w", encoding="utf-8"))
    db = sqlite3.connect(os.path.join(c, "local", "live.sqlite"))
    db.executescript(ESQ)
    for ch, i, t_, s, ph, tx in msgs:
        db.execute("INSERT INTO events (event, chat, id, target, time, sender, phone, kind, text, extra) VALUES "
                   "('message', ?, ?, '', ?, ?, ?, 'conversation', ?, '{}')", (ch, i, t_, s, ph, tx))
        db.execute("INSERT INTO messages (chat, id, time, sender, text, kind, phone, extra) VALUES "
                   "(?, ?, ?, ?, ?, 'conversation', ?, '{}')", (ch, i, t_, s, tx, ph))
    db.executemany("INSERT INTO state VALUES (?, ?)", [("alive", str(T0)), ("connection", "open"), ("since", str(T0))])
    db.commit()
    db.close()
    if seq_hecho:      # todo lo de la captura ya se subió ANTES de la etapa 2: esta pasada no trae nada nuevo
        json.dump({"seq": 999, "media": [], "subidos": {}},
                  open(os.path.join(c, "local", "puente.json"), "w", encoding="utf-8"))
    return c


class Ofi:
    def __init__(self):
        self.f = {"cliente1": {}}
        self.p = {"614000002": {"Phone": "614000002", "Name": "Vic", "Role": "crew", "Login": "campo000"},
                  "614000001": {"Phone": "614000001", "Name": "Mick", "Role": "builder", "Login": ""}}
        self.aj = dict(W.AJUSTES_POR_DEFECTO, enabled="NO")
        self.anot = []

    def chats(self, g):
        return self.f.setdefault(g, {})

    def personas(self, g):
        return dict(self.p)

    def ajustes(self, g):
        return dict(self.aj)

    def propuestas(self, g):
        return []

    def anotar(self, g, filas, hoja, cab):
        self.anot.append((hoja, [dict(zip(cab, f)) for f in filas]))
        if hoja == W.SHEET_CHATS:
            for f in filas:
                self.f[g][f[0]] = dict(zip(cab, f))

    def obras_de(self, login, g, dia):
        return []

    def nombre_obra(self, pid, g):
        return pid

    def hoy(self, g):
        return date(2026, 12, 1)


OF = Ofi()
r = WP.correr(carpeta(), subir=lambda g, f: None, marcar=lambda g, v: None, archivo=lambda *a: "", oficina=OF,
              leer=lambda *a: ([], [], {"usd": 0}))
pers = {x["Phone"]: x["Name"] for h, xs in OF.anot if h == W.SHEET_PERSONAS for x in xs}
chk("⚠️ sin NADA nuevo en la pasada, salen las personas de lo guardado (antes: 0, y la oficina no podía decir quién es "
    "quién)", sorted(pers) == ["614000003", "614000009"] and r.get("eventos") == 0, (pers, r))
chk("…con su ÚLTIMO nombre (Ana → «Ana B») y nunca alguien de un chat que no es de COPEX",
    pers.get("614000003") == "Ana B" and "614000077" not in pers, pers)
chk("…y las ya conocidas no se repiten (Vic, Mick)", "614000002" not in pers and "614000001" not in pers)
OF2 = Ofi()
OF2.p.update({"614000003": {"Phone": "614000003", "Name": "Ana"}, "614000009": {"Phone": "614000009", "Name": "Yo"}})
WP.correr(carpeta(), subir=lambda g, f: None, marcar=lambda g, v: None, archivo=lambda *a: "", oficina=OF2,
          leer=lambda *a: ([], [], {"usd": 0}))
chk("…y en la pasada siguiente, con todos dados de alta, no se anota a nadie otra vez",
    not [x for h, xs in OF2.anot if h == W.SHEET_PERSONAS for x in xs], OF2.anot)
_c = carpeta()
_vieja = os.path.join(_c, "local", "vieja.sqlite")
_db = sqlite3.connect(_vieja)
_db.executescript(ESQ.split("CREATE TABLE messages")[0] + "CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT);")
_db.close()
_con = sqlite3.connect(_vieja)
chk("una captura sin la tabla `messages` (de antes de v719) no tumba la pasada: sin remitentes",
    WP._remitentes(_con, ["Obra"]) == [])
_con.close()
_con = sqlite3.connect(":memory:")
_con.row_factory = sqlite3.Row
_con.executescript(ESQ)
_con.execute("INSERT INTO messages (chat, id, time, sender, text, kind, phone, extra) VALUES "
             "('Obra', 'V1', ?, 'Mick.', 'can you move the boxes?', 'conversation', NULL, '{}')", (T0,))
_fila = _con.execute("SELECT %s FROM messages WHERE id = 'V1'" % WP._cols(_con)).fetchone()
_m = WP._mensaje(_con, _fila, {"personas": OF.p}, "cliente1")
chk("⚠️ un mensaje SIN teléfono (lo importado del piloto) toma el papel por el nombre: «Mick.» → builder",
    _m["rol"] == "builder", _m)
_m2 = WP._mensaje(_con, _fila, {"personas": dict(OF.p, x={"Phone": "x", "Name": "Mick", "Role": "client"})}, "cliente1")
chk("…pero con dos «Mick», unknown (no se adivina)", _m2["rol"] == "unknown", _m2)


sec("3. ⚠️ Lo que llegó de un chat de obra antes de tener obra es de esa obra")
ITEMS = [
    {"ItemID": "I1", "Chat": "Bryson", "ProjectID": "", "Type": "issue", "Status": "info", "MessageDate": "2026-12-01 10:00:00"},
    {"ItemID": "I2", "Chat": "VDCO", "ProjectID": "", "Type": "log", "Status": "pending", "MessageDate": "2026-12-01 11:00:00"},
    {"ItemID": "I3", "Chat": "Obra", "ProjectID": "PRJ-7", "Type": "todo", "Status": "pending", "MessageDate": "2026-12-01 09:00:00"},
    {"ItemID": "I4", "Chat": "Bryson", "ProjectID": "", "Type": "commitment", "Status": "info", "DueDate": "2026-12-04",
     "MessageDate": "2026-12-01 08:00:00"},
    {"ItemID": "I5", "Chat": "Bryson", "ProjectID": "PRJ-5", "Type": "todo", "Status": "pending", "MessageDate": "2026-12-01 07:00:00"},
    {"ItemID": "I6", "Chat": "VDCO", "ProjectID": "", "Type": "issue", "Status": "info", "MessageDate": "2026-12-01 06:00:00"},
    {"ItemID": "I7", "Chat": "Obra", "ProjectID": "PRJ-7", "Type": "question", "Status": "open", "MessageDate": "2026-12-01 05:00:00"},
    {"ItemID": "I8", "Chat": "Obra", "ProjectID": "PRJ-7", "Type": "log", "Status": "confirmed", "MessageDate": "2026-12-01 04:00:00"},
    {"ItemID": "I9", "Chat": "Obra", "ProjectID": "PRJ-7", "Type": "issue", "Status": "info", "MessageDate": "2026-12-01 03:00:00"}]
CHATS = [{"Chat": "Bryson", "Kind": "group", "ProjectID": "PRJ-1", "Active": "YES"},
         {"Chat": "VDCO", "Kind": "person", "ProjectID": "PRJ-3", "Person": "campo000", "Active": "YES"},
         {"Chat": "Obra", "Kind": "group", "ProjectID": "PRJ-7", "Active": "YES"},
         {"Chat": "Prueba", "Kind": "test", "ProjectID": "PRJ-1", "Active": "YES"}]
DATOS = {W.SHEET_ITEMS: ITEMS, W.SHEET_CHATS: CHATS}
W._registros = lambda hoja, grupo=None: DATOS.get(hoja, [])
_p = {x["ItemID"]: x for x in W.propuestas("cliente1")}
chk("⚠️ el problema y el compromiso de un chat de OBRA sin obra pasan a la obra que la oficina le dio (Bryson → PRJ-1)",
    _p["I1"]["ProjectID"] == "PRJ-1" and _p["I4"]["ProjectID"] == "PRJ-1", _p)
chk("…⚠️ un chat de PERSONA no (su obra depende del día: sigue sin obra aunque la fila del chat diga una)",
    _p["I2"]["ProjectID"] == "" and _p["I6"]["ProjectID"] == "")
chk("…y lo que ya tenía obra la conserva (PRJ-5 aunque el chat diga PRJ-1)", _p["I5"]["ProjectID"] == "PRJ-5")
chk("…sin tocar lo leído (la caché sigue sin obra: se escribe solo al decidir)", ITEMS[0]["ProjectID"] == "")
chk("`obra_de_chats`: solo chats de obra o de prueba CON obra", W.obra_de_chats("cliente1")
    == {"Bryson": "PRJ-1", "Obra": "PRJ-7", "Prueba": "PRJ-1"}, W.obra_de_chats("cliente1"))
chk("la pestaña de la obra los ve (`de_obra`) y Next 7 days también (`compromisos`)",
    {x["ItemID"] for x in W.de_obra("PRJ-1", "cliente1")} == {"I1", "I4"}
    and [x["ProjectID"] for x in W.compromisos("cliente1", date(2026, 12, 1), date(2026, 12, 8))] == ["PRJ-1"])
_b = [x["ItemID"] for x in W.bandeja("cliente1")]
chk("⚠️ «To confirm» (`bandeja`): lo que pide Confirm de TODAS las obras, las preguntas abiertas y lo informativo SIN obra",
    _b == ["I2", "I3", "I5", "I6", "I7"], _b)
chk("…y no lo informativo que ya tiene obra (se ve en la suya) ni lo decidido", not {"I1", "I4", "I8", "I9"} & set(_b))
from core import whatsapp_ui as U                                 # noqa: E402
FILAS = [{"Event": "message", "MessageID": "m1", "Chat": "Bryson", "ProjectID": "", "Date": "2026-11-30 10:00:00",
          "Text": "antes de tener obra"},
         {"Event": "message", "MessageID": "m2", "Chat": "Bryson", "ProjectID": "PRJ-1", "Date": "2026-12-01 10:00:00",
          "Text": "ya con obra"},
         {"Event": "message", "MessageID": "m3", "Chat": "VDCO", "ProjectID": "", "Date": "2026-12-01 11:00:00",
          "Text": "de persona"},
         {"Event": "message", "MessageID": "m4", "Chat": "Otra", "ProjectID": "PRJ-2", "Date": "2026-12-01 12:00:00",
          "Text": "de otra obra"},
         {"Event": "edit", "Target": "m1", "Chat": "Bryson", "ProjectID": "", "Text": "antes, editado"}]
_mc_real = U._mensajes_cached
U._mensajes_cached = lambda libro, grupo: FILAS
_cv = U._conversacion("PRJ-1", "cliente1")
chk("⚠️ la conversación de la obra incluye lo de su chat de obra de ANTES de tener obra (con su edición)",
    [x["MessageID"] for x in _cv] == ["m1", "m2"] and _cv[0]["Text"] == "antes, editado", _cv)
U._mensajes_cached = _mc_real


sec("4. Lo que se veía mal")
chk("«last signal» en la hora de la EMPRESA (13:04 UTC = 00:04 del día siguiente en Sídney)",
    U._hora_local("2026-12-01T13:04:30+00:00", "cliente1") == "02/12 00:04",
    U._hora_local("2026-12-01T13:04:30+00:00", "cliente1"))
chk("…y lo que no es una marca de tiempo no rompe nada", U._hora_local("", "cliente1") == "")
chk("el parte en la tarjeta: una línea por renglón y sin los vacíos (era «Install Day 76 · · Issues: · Nothing»)",
    U._lineas("Install Day 76\n\nIssues:\n  Nothing\n") == "Install Day 76  \nIssues:  \nNothing", U._lineas("a\n\nb"))
chk("las horas de obra: una hora de verdad o la de por defecto («25:00», «6am», vacío)",
    W.hora_hhmm("07:30", 6) == time(7, 30) and W.hora_hhmm("25:00", 6) == time(6, 0) and W.hora_hhmm("6am", 18)
    == time(18, 0) and W.hora_hhmm("", 6) == time(6, 0))
_a = datetime(2026, 12, 1, 5, 0, tzinfo=SYD)
_z = datetime(2026, 12, 1, 20, 0, tzinfo=SYD)
try:
    _h = W.horas_de_obra(_a, _z, {"work_from": "25:00", "work_to": "6am"})
except Exception as e:
    _h = e
chk("⚠️ «25:00» en los ajustes ya no revienta las horas de obra (tumbaba las preguntas sin respuesta del Home)",
    _h == 12.0, _h)
chk("…y un horario bueno se respeta (07:30–15:00 = 7,5 h)",
    W.horas_de_obra(_a, _z, {"work_from": "07:30", "work_to": "15:00"}) == 7.5)
_ui = fuente("core/whatsapp_ui.py")
_cadenas = [n.value for n in ast.walk(ast.parse(_ui)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
chk("ninguna etiqueta interna mía en pantalla («(E1)», «(E5)»…)",
    not [c for c in _cadenas if any("(E%d)" % i in c for i in range(1, 7))])
_sel = [n for n in ast.walk(ast.parse(_ui)) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and n.func.attr == "SelectboxColumn"]
chk("las columnas de elegir (tipo, obra, persona, papel, usuario) enseñan NOMBRES, no códigos (`format_func`)",
    len(_sel) == 5 and all(any(k.arg == "format_func" for k in n.keywords) for n in _sel), len(_sel))
_op = fuente("core/operaciones_ui.py")
chk("el Home lleva a «To confirm» (una propuesta sin obra, y «ver todas»), nunca a la pestaña de Chats",
    _op.count('cpxseg_wa_sec="inbox"') == 3 and "nojob" not in _op)


sec("5. Las pantallas (AppTest)")
from streamlit.testing.v1 import AppTest                          # noqa: E402
GUION = r'''
import sys, json
from zoneinfo import ZoneInfo
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
from core import whatsapp as W, whatsapp_ui as U, daily_log as DL, tareas as TA, flash, clock, timeclock
E = st.session_state["_esc"]
st.session_state["auth"] = {"usuario": "admin1", "nombre": "Office", "rol": "administrator", "grupo": "cliente1"}
clock._zone = lambda grupo=None: ZoneInfo("Australia/Sydney")
timeclock.sheet_id_para = lambda title="", grupo=None: "LIBRO"
P = [dict(x) for x in E["props"]]
CH = [{"Chat": "Obra", "Kind": "group", "ProjectID": "PRJ-1", "Person": "", "Active": "YES"},
      {"Chat": "VDCO", "Kind": "person", "ProjectID": "", "Person": "campo000", "Active": "YES"}]
W._registros = lambda hoja, grupo=None: {W.SHEET_ITEMS: P, W.SHEET_CHATS: CH}.get(hoja, [])
# v770 · WHA-05: antes de guardar se mira la propuesta en la HOJA y si el parte ya está (aquí no hay hoja: nada nuevo)
W.vigente, DL.igual, DL._invalidate = (lambda *a: {}), (lambda *a: {}), (lambda: None)
W.personas = lambda g=None: {"614000002": {"Phone": "614000002", "Name": "Vic", "Role": "crew", "Login": "campo000"}}
W.ajustes = lambda g=None: dict(W.AJUSTES_POR_DEFECTO, work_from="07:00")
W.estado = lambda g=None: {"Updated": "2026-12-01T13:04:00+00:00", "Chats": "Obra, VDCO"}
W.aviso = lambda g=None, ahora=None: ""
W.anotar = lambda g, filas, hoja=None, cabeceras=None: st.session_state.setdefault("_anot", []).extend(filas)
W.guardar_ajustes = lambda g, v, q: st.session_state.__setitem__("_aj", v)
DL.crear = lambda *a, **k: (st.session_state.__setitem__("_dl", (a, k)), (True, "DL-0009"))[1]
TA.crear = lambda *a, **k: (True, "TD-1")
U._conversacion = lambda pid, g: []
U._obras = lambda g: {"PRJ-1": "Obra uno", "PRJ-2": "Obra dos"}
U._usuarios = lambda g: {"campo000": "campo000 · Vic", "Admin2": "Admin2 · Bobo"}
flash.mostrar()
if E["v"] == "obra":
    U.render_obra("PRJ-1", "cliente1")
else:
    U.render_ajustes("cliente1")
'''
_D = lambda **k: json.dumps(k)                                    # noqa: E731
PROPS = [
    {"ItemID": "WI-Y", "Type": "log", "Status": "pending", "ProjectID": "PRJ-1", "Chat": "Obra", "Sender": "Yo",
     "SenderPhone": "", "Summary": "Install Day 74", "MessageDate": "2026-11-29 18:00:00",
     "Detail": _D(text="Install Day 74\n\nIssues:\nNothing", day="2026-11-29", author_login="")},
    {"ItemID": "WI-V", "Type": "log", "Status": "pending", "ProjectID": "PRJ-1", "Chat": "Obra", "Sender": "Vic",
     "SenderPhone": "", "Summary": "Install Day 75", "MessageDate": "2026-11-30 18:00:00",
     "Detail": _D(text="Install Day 75", day="2026-11-30", author_login="")},
    {"ItemID": "WI-N", "Type": "todo", "Status": "pending", "ProjectID": "", "Chat": "VDCO", "Sender": "Vic",
     "SenderPhone": "614000002", "Summary": "Tune the door headers", "MessageDate": "2026-12-01 14:31:00",
     "Detail": _D(text="Tune the door headers")},
    {"ItemID": "WI-Q", "Type": "question", "Status": "open", "ProjectID": "PRJ-1", "Chat": "Obra", "Sender": "Mick",
     "Summary": "Rubbish?", "MessageDate": "2026-12-01 09:00:00", "Detail": "{}"},
    {"ItemID": "WI-R", "Type": "question", "Status": "answered", "ProjectID": "PRJ-1", "Chat": "Obra", "Sender": "Mick",
     "Summary": "Boxes?", "AnsweredBy": "Vic", "AnsweredAt": "2026-11-30 14:37:00",
     "MessageDate": "2026-11-30 14:20:00", "Detail": "{}"}]


def app(v, props=PROPS):
    a = AppTest.from_string(GUION, default_timeout=60)
    a.session_state["_esc"] = {"v": v, "props": props}
    a.run()
    return a


at = app("ajustes")
chk("la página de la oficina se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_r = at.radio(key="cpxseg_wa_sec")
chk("⚠️ abre en «To confirm» (todo lo que espera, de todas las obras), con Chats, People y Assistant settings",
    _r.value == "inbox" and list(_r.options) and len(_r.options) == 4, (_r.value, _r.options))
_kb = {b.key: b.label for b in at.button if str(b.key).startswith("cpxkpi_wa_")}
chk("⚠️ las cifras de arriba se PULSAN: Capture, Chats y Waiting for the office (4: 2 partes, To-do, pregunta)",
    set(_kb) == {"cpxkpi_wa_capture", "cpxkpi_wa_chats", "cpxkpi_wa_waiting"}
    and "\n\n4\n\n" in _kb["cpxkpi_wa_waiting"] and "1 with no project yet" in _kb["cpxkpi_wa_waiting"], _kb)
chk("…«last signal» en la hora de la empresa (02/12 00:04, no 01/12 13:04)", "02/12 00:04" in _kb["cpxkpi_wa_capture"],
    _kb.get("cpxkpi_wa_capture"))
_sb = {s.key: s for s in at.selectbox}
chk("⚠️ lo SIN obra lleva el selector de obra DENTRO de su tarjeta; lo que ya tiene obra, no",
    "wa_nj_pid_WI-N" in _sb and "wa_nj_pid_WI-Y" not in _sb and "wa_nj_pid_WI-Q" not in _sb, list(_sb))
_md = " ".join(m.value for m in at.markdown)
chk("…y la tarjeta con obra dice cuál («Obra uno»)", "Obra uno" in _md)
_aut = [k for k in _sb if str(k).startswith("wa_autor_")]
chk("⚠️ un parte de «Yo» (sin teléfono ni nombre conocido): la tarjeta pide el AUTOR en COPEX",
    len(_aut) == 1 and _sb[_aut[0]].label == "Who wrote it, in COPEX?", _aut)
_bts = [b for b in at.button if b.label.startswith("Confirm as")]
_by = {b.label: b for b in _bts}
chk("…sin autor elegido, su Confirm está apagado; el de Vic (sin teléfono, por su NOMBRE) no",
    _by["Confirm as Yo's daily log"].disabled and not _by["Confirm as Vic's daily log"].disabled, list(_by))
at.selectbox(key=_aut[0]).set_value("Admin2").run()
# v724 · con el autor elegido, el botón dice SU nombre («Confirm as Bobo's…»; antes seguía diciendo «Yo»)
_b = [b for b in at.button if b.label == "Confirm as Bobo's daily log"][0]
chk("…al elegirlo se enciende", not _b.disabled)
_b.click().run()
_a, _k = at.session_state["_dl"]
chk("⚠️ y el parte se guarda con el autor ELEGIDO, en su obra y su día",
    _a[:2] == ("PRJ-1", "cliente1") and _a[3] == "Admin2" and _k["dia"] == date(2026, 11, 29), (_a, _k))
at = app("ajustes")
[b for b in at.button if b.label == "Confirm as Vic's daily log"][0].click().run()
chk("⚠️ el parte de Vic sin teléfono: autor por su NOMBRE (campo000)", at.session_state["_dl"][0][3] == "campo000",
    at.session_state["_dl"][0])
at = app("ajustes")
at.button(key="cpxkpi_wa_chats").click().run()
chk("pulsar «Chats» abre la pestaña de los chats", at.radio(key="cpxseg_wa_sec").value == "chats"
    and any(b.key == "wa_chats_save" for b in at.button))


def _etiquetas(a, col):
    """Lo que ENSEÑA la columna de elegir (de la configuración que llega al navegador), {valor: etiqueta}."""
    cols = json.loads(a.dataframe[0].proto.columns)
    return {o["value"]: o["label"] for o in cols[col]["type_config"]["options"]}


chk("⚠️ la tabla de chats enseña NOMBRES: la obra («Obra uno», no «PRJ-1»), el tipo y la persona",
    _etiquetas(at, "Job").get("PRJ-1") == "Obra uno" and _etiquetas(at, "Kind").get("group") == "Project group"
    and _etiquetas(at, "Person").get("campo000") == "campo000 · Vic", json.loads(at.dataframe[0].proto.columns))
at.radio(key="cpxseg_wa_sec").set_value("people").run()
chk("…y la de personas, el papel («Crew») y el usuario («campo000 · Vic»)",
    _etiquetas(at, "Role").get("crew") == "Crew" and _etiquetas(at, "COPEX user").get("campo000") == "campo000 · Vic")
at.button(key="cpxkpi_wa_waiting").click().run()
chk("…y «Waiting for the office», «To confirm»", at.radio(key="cpxseg_wa_sec").value == "inbox")
at.radio(key="cpxseg_wa_sec").set_value("settings").run()
chk("ajustes sin excepción", not at.exception, [e.value for e in at.exception][:1])
_ti = {x.label: x for x in at.time_input}
chk("⚠️ las horas de obra con un selector de HORA (era texto libre)", "Site hours from" in _ti and "to" in _ti
    and _ti["Site hours from"].value == time(7, 0), list(_ti))
_mod = [s for s in at.selectbox if s.label == "Model"][0]
chk("el modelo con su nombre («Claude Sonnet 5.5», no «claude-sonnet-5-5»)",
    "Claude Sonnet 5.5" in list(_mod.options), list(_mod.options))
chk("el interruptor, fuera de las columnas (no sale cortado)", any(x.label == "The assistant reads the work chats"
                                                                   for x in at.toggle))
_ti["to"].set_value(time(15, 30))
at.button[[b.label for b in at.button].index("Save settings")].click().run() if "Save settings" in [
    b.label for b in at.button] else [b for b in at.button if "Save settings" in b.label][0].click().run()
chk("⚠️ y se guardan como «HH:MM»", at.session_state["_aj"]["work_from"] == "07:00"
    and at.session_state["_aj"]["work_to"] == "15:30", at.session_state["_aj"] if "_aj" in at.session_state else None)

at = app("obra")
chk("la pestaña de la obra se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_ko = {b.key: b.label for b in at.button if str(b.key).startswith("cpxkpi_wao_")}
chk("⚠️ sus cifras se PULSAN (bajan a su lista): Waiting for you, Builder questions, From WhatsApp",
    set(_ko) == {"cpxkpi_wao_waiting", "cpxkpi_wao_questions", "cpxkpi_wao_all"}, _ko)
chk("…⚠️ la de preguntas, la CIFRA sola (1 abierta) y lo demás en el pie (era «0 answered» partido en dos líneas)",
    _ko.get("cpxkpi_wao_questions", "").split("\n\n")[1:2] == ["1"] and "1 answered" in _ko.get("cpxkpi_wao_questions", ""),
    _ko.get("cpxkpi_wao_questions"))
_n0 = at.session_state["_bajar_n"] if "_bajar_n" in at.session_state else 0
at.button(key="cpxkpi_wao_waiting").click().run()
chk("…y pulsar una baja a su lista (`_bajar_a`)", (at.session_state["_bajar_n"] if "_bajar_n" in at.session_state
                                                  else 0) == _n0 + 1 and not at.exception)
_cap = " ".join(c.value for c in at.caption)
chk("el parte en la tarjeta, línea a línea y sin «· ·»", "· ·" not in _cap and "Install Day 74  \nIssues:" in _cap, _cap)


sec("6. Las piezas en su sitio")
_wp = fuente("whatsapp_puente.py")
chk("el puente da de alta personas de lo NUEVO y de lo GUARDADO", "for chat, tel, nombre in fuentes + remitentes:" in _wp
    and "remitentes = _remitentes(con, list(chats))" in _wp)
chk("el puente y la tarjeta usan UNA sola búsqueda por nombre (`W.por_nombre`)",
    "W.por_nombre(of[\"personas\"], r[\"sender\"])" in _wp and "W.por_nombre(ps, item.get(\"Sender\"))" in _ui
    and "def _por_nombre" not in _wp)

clock._zone, timeclock.sheet_id_para, W._registros = _zona_real, _sid_real, _registros_real
print("\n=== %d verde · %d rojo ===" % (n_ok, len(fallos)))
if fallos:
    for f in fallos:
        print("  ✗", f)
    sys.exit(1)
