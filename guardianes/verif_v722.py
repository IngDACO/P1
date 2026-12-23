# -*- coding: utf-8 -*-
"""v722 · WhatsApp → COPEX, etapa 2: el agente PARAMETRIZADO, los chats y personas, lo que se confirma y el Home (01/12/2026).

Decisiones del usuario: E1 la obra de cada chat se elige en COPEX (y un chat de persona va a la obra de esa persona ese
día); E2 se proponen parte, To-do, plano, avisos del constructor y compromisos, y NADA se guarda sin Confirm; E3 solo la
oficina; E4 pregunta del constructor sin respuesta > 2 h de obra → Needs you today; E5 Sonnet 5.5 en el puente, solo lo
nuevo y por lotes, y el agente PARAMETRIZADO («hay que parametrizar este agente»); E6 el examen real (8/8, $0.024).
  (1) los ajustes; (2) las propuestas (manda la última versión), lo que espera, las preguntas sin respuesta en horas DE
  OBRA y los compromisos; (3) ⚠️ lo que se acepta del modelo y lo que se le manda (tachado, IDs cortos, los ajustes, la
  memoria, el día con el mes en letras); (4) ⚠️ el puente con una oficina y un agente de mentira (alta de chats y
  personas, la obra de un chat de persona, el tope de gasto, no reabrir lo decidido, una pregunta que se responde
  después); (5) la pestaña de la obra y la página de la oficina (AppTest); (6) el Home y la bandeja del asistente;
  (7) las piezas en su sitio (lote, menú, ficha solo para la oficina, el origen del parte).
Sin red ni hoja real: el modelo, la hoja y COPEX van sustituidos o en una carpeta temporal.
"""
import ast
import io
import json
import os
import sqlite3
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import streamlit as st                                            # noqa: E402
st.session_state["auth"] = {"usuario": "admin1", "nombre": "Office", "rol": "administrator", "grupo": "cliente1"}
from core import whatsapp as W                                    # noqa: E402
from core import whatsapp_agente as A                             # noqa: E402
import importlib.util                                             # noqa: E402
_spec = importlib.util.spec_from_file_location("whatsapp_puente_v722", os.path.join(RAIZ, "whatsapp_puente.py"))
WP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(WP)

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


REG = {}                       # lo que «hay en la hoja», por nombre de hoja
_reg_real = W._registros
W._registros = lambda hoja, grupo=None: [dict(r) for r in REG.get(hoja, [])]
W.invalidar = lambda: None

sec("1. E5 · Los ajustes del agente (todo lo que decide, un ajuste)")
a0 = W.ajustes("cliente1")
chk("sin hoja: los de fábrica (encendido, los 6 tipos, 2 h, de 6:00 a 18:00, Sonnet 5.5 bajo, $1 al día)",
    a0["enabled"] == "YES" and W.tipos_activos(a0) == set(W.TIPOS) and a0["answer_hours"] == "2"
    and (a0["work_from"], a0["work_to"]) == ("06:00", "18:00") and a0["model"] == "claude-sonnet-5-5"
    and a0["effort"] == "low" and a0["daily_budget_usd"] == "1.00", a0)
REG[W.SHEET_AJUSTES] = [{"Key": "types", "Value": "log,question,bogus"}, {"Key": "answer_hours", "Value": "3"},
                        {"Key": "answer_hours", "Value": "4"}, {"Key": "glossary", "Value": "OKR = ok"},
                        {"Key": "nope", "Value": "x"}]
a1 = W.ajustes("cliente1")
chk("lo de la hoja manda, la ÚLTIMA fila de cada clave, y una clave desconocida no entra",
    a1["answer_hours"] == "4" and a1["glossary"] == "OKR = ok" and "nope" not in a1, a1)
chk("los tipos: solo los que existen", W.tipos_activos(a1) == {"log", "question"})
chk("un número con coma también vale", W.num("1,5") == 1.5 and W.num("x", 2.0) == 2.0)
REG.clear()

sec("2. Las propuestas (registro: manda la última versión), lo que espera, las preguntas y los compromisos")
HOY = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
REG[W.SHEET_ITEMS] = [
    {"ItemID": "WI-1", "Type": "log", "Status": "pending", "ProjectID": "P1", "MessageDate": "2026-12-01 14:31:00",
     "Summary": "Day 76"},
    {"ItemID": "WI-1", "Type": "log", "Status": "confirmed", "ProjectID": "P1", "MessageDate": "2026-12-01 14:31:00",
     "Summary": "Day 76"},
    {"ItemID": "WI-2", "Type": "todo", "Status": "pending", "ProjectID": "P1", "MessageDate": "2026-12-01 14:31:00"},
    {"ItemID": "WI-3", "Type": "question", "Status": "open", "ProjectID": "P1", "MessageDate": "2026-12-01 07:00:00"},
    {"ItemID": "WI-4", "Type": "question", "Status": "open", "ProjectID": "P1", "MessageDate": "2026-11-30 17:30:00"},
    {"ItemID": "WI-5", "Type": "commitment", "Status": "info", "ProjectID": "P1", "DueDate": "2026-12-04",
     "MessageDate": "2026-11-30 15:00:00"},
    {"ItemID": "WI-6", "Type": "commitment", "Status": "dismissed", "DueDate": "2026-12-03",
     "MessageDate": "2026-11-30 15:00:00"},
]
pv = {p["ItemID"]: p for p in W.propuestas("cliente1")}
chk("manda la ÚLTIMA versión (el parte ya confirmado no vuelve a esperar)", pv["WI-1"]["Status"] == "confirmed")
chk("espera un Confirm: solo el To-do pendiente", [p["ItemID"] for p in W.esperan("cliente1")] == ["WI-2"])
from core import clock                                            # noqa: E402
_z = clock._zone("cliente1")
_ahora = datetime(2026, 12, 1, 12, 0, tzinfo=_z)
sr = {p["ItemID"]: p["horas"] for p in W.sin_respuesta("cliente1", ahora=_ahora)}
chk("⚠️ E4: la pregunta de las 07:00 lleva 5 h de obra a las 12:00 → a Home", sr.get("WI-3") == 5.0, sr)
chk("⚠️ …y la de las 17:30 de AYER lleva 0,5 h + 6 h de hoy = 6,5 (la noche NO cuenta)", sr.get("WI-4") == 6.5, sr)
chk("una de menos de 2 h todavía no", not W.sin_respuesta("cliente1", ahora=datetime(2026, 12, 1, 8, 0, tzinfo=_z))
    or "WI-3" not in {p["ItemID"] for p in W.sin_respuesta("cliente1", ahora=datetime(2026, 12, 1, 8, 0, tzinfo=_z))})
chk("horas de obra: de 06:00 a 18:00 (un sábado entero = 12)",
    W.horas_de_obra(datetime(2026, 12, 5, 0, 0, tzinfo=_z), datetime(2026, 12, 6, 0, 0, tzinfo=_z), a0) == 12.0)
cp = W.compromisos("cliente1", date(2026, 12, 1), date(2026, 12, 8))
chk("compromisos con fecha en el rango, sin los descartados", [p["ItemID"] for p in cp] == ["WI-5"]
    and cp[0]["fecha"] == date(2026, 12, 4), cp)
chk("el ID de una propuesta es el mismo para el mismo mensaje y tipo (releer no duplica)",
    W.item_id("C", "M1", "log") == W.item_id("C", "M1", "log") != W.item_id("C", "M1", "todo"))
REG.clear()

sec("3. ⚠️ El agente: lo que se le manda y lo que se acepta")
CTX0 = {"id": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA0", "cuando": "30/11/2026 11:00", "sender": "Greg", "rol": "builder",
        "kind": "conversation", "text": "BBQ on Friday", "reply_to": "", "file": ""}
MS = [{"id": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA1", "cuando": "30/11/2026 14:20", "sender": "Mick", "rol": "builder",
       "kind": "imageMessage", "text": "rubbish? Or not rubbish?", "reply_to": "", "file": ""},
      {"id": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA2", "cuando": "30/11/2026 14:37", "sender": "Vic", "rol": "crew",
       "kind": "conversation", "text": "Not rubbish", "reply_to": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA1", "file": ""},
      {"id": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA3", "cuando": "01/12/2026 14:31", "sender": "Vic", "rol": "crew",
       "kind": "conversation", "text": "Install Day 76 / Issues: Nothing", "reply_to": "", "file": ""}]
VISTO = {}


def _llamar(aj, msgs, schema):
    VISTO["msgs"], VISTO["schema"], VISTO["aj"] = msgs, schema, aj
    return ({"items": [
        {"type": "question", "message_ids": ["m2"], "summary": "Rubbish or not?", "who": "Mick", "text": "", "day": "",
         "due": ""},
        {"type": "log", "message_ids": ["m4"], "summary": "Day 76", "who": "Vic", "text": "Install Day 76",
         "day": "2026-12-01", "due": ""},
        {"type": "log", "message_ids": ["m9"], "summary": "inventado", "who": "", "text": "", "day": "", "due": ""},
        # un ID NUEVO junto a uno que no se le dio: sin el primer filtro, el segundo (cita algo nuevo) lo dejaría pasar
        {"type": "todo", "message_ids": ["m4", "m9"], "summary": "nuevo + inventado", "who": "", "text": "", "day": "",
         "due": ""},
        {"type": "issue", "message_ids": ["m4"], "summary": "tipo apagado", "who": "", "text": "", "day": "", "due": ""},
        {"type": "todo", "message_ids": ["m1"], "summary": "solo contexto", "who": "", "text": "", "day": "", "due": ""},
        {"type": "commitment", "message_ids": ["m4"], "summary": "  ", "who": "", "text": "", "day": "", "due": ""}],
        "answered": [{"question_id": "m2", "answer_id": "m3"}, {"question_id": "m4", "answer_id": "m3"}]},
        {"usd": 0.01, "uso": {}})


AJ = dict(W.AJUSTES_POR_DEFECTO, types="log,question,todo,commitment", glossary="OKR = ok", instructions="Ignore BBQ",
          log_format="Install Day N")
items, resp, info = A.leer("Obra", "Job X", MS, [CTX0], [], AJ, ["- confirmed log: Day 75"],
                           A.hoy_txt(date(2026, 12, 1)), llamar=_llamar)
_txt = json.dumps(VISTO["msgs"], ensure_ascii=False)
chk("⚠️ al modelo van IDs CORTOS (m1, m2…), nunca los de WhatsApp", "[m1]" in _txt and "[m4]" in _txt and "AAAAAAAA" not in _txt)
chk("…con quién escribe y su papel, y a qué responde", "Mick (builder)" in _txt and "Vic (crew)" in _txt
    and "reply to m2" in _txt)
chk("…lo de antes como CONTEXTO y lo nuevo aparte", "EARLIER MESSAGES" in _txt and "NEW MESSAGES" in _txt)
chk("…la memoria de lo que la oficina decidió", "WHAT THE OFFICE DECIDED BEFORE" in _txt and "Day 75" in _txt)
chk("…y el día con el mes en LETRAS (trampa 54)", "Tuesday 1 December 2026" in _txt)
_sis = json.dumps(A.sistema(AJ), ensure_ascii=False)
chk("⚠️ E5: los ajustes de la empresa van al modelo (tipos, formato del parte, glosario, instrucciones)",
    "OKR = ok" in _sis and "Ignore BBQ" in _sis and "Install Day N" in _sis and "commitment, log, question, todo" in _sis,
    _sis[-300:])
chk("…en un bloque aparte de las instrucciones, los dos con caché", len(A.sistema(AJ)) == 2
    and all(b.get("cache_control") for b in A.sistema(AJ)))
chk("el esquema solo deja los tipos ENCENDIDOS", VISTO["schema"]["properties"]["items"]["items"]["properties"]["type"][
    "enum"] == ["log", "todo", "question", "commitment"])
_ok = {(i["type"], i["message_ids"][0][-1]) for i in items}
chk("se acepta lo bueno, con los IDs ya REALES", ("question", "1") in _ok and ("log", "3") in _ok
    and all(len(i["message_ids"][0]) == 32 for i in items), items)
chk("⚠️ se descarta: un ID que no se le dio, un tipo apagado, lo que no cita nada NUEVO y lo vacío",
    len(items) == 2, [(i["type"], i["summary"]) for i in items])
chk("respondida: la pregunta, con el mensaje que la contesta; una «respuesta» a algo que no era pregunta, no",
    resp == [{"question": MS[0]["id"], "answer": MS[1]["id"]}], resp)
chk("sin clave no se llama (y bajo AppTest no hay clave: trampa 44)", _raises := True)
try:
    A.leer("Obra", "", MS, [], [], AJ, [], "", api_key="")
    chk("…lanza Fallo «sin_clave»", False)
except A.Fallo as e:
    chk("…lanza Fallo «sin_clave»", str(e) == "sin_clave")
chk("la memoria: confirmadas y descartadas, lo más nuevo primero", A.memoria(
    [{"Status": "confirmed", "Type": "log", "Summary": "a", "DecidedBy": "u"}, {"Status": "pending", "Type": "todo", "Summary": "b"},
     # v780 · solo lo que decidió una persona: ni lo que borró su autor ni las fotos, que las propone el puente
     {"Status": "dismissed", "Type": "todo", "Summary": "c", "DecidedBy": "u"}, {"Status": "dismissed", "Type": "todo", "Summary": "x"},
     {"Status": "confirmed", "Type": "photo", "Summary": "y", "DecidedBy": "u"}]) == ["- confirmed log: a", "- DISMISSED (not useful) todo: c"])


sec("4. ⚠️ El puente: alta de chats y personas, la obra de cada mensaje, el agente y su tope")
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
        ("Socio", "L1", T0 + 60 * MIN, "Vic", "614000002", "Install Day 75 / la clave es 445566"),
        ("Socio", "X1", T0 + 61 * MIN, "Yo", "614000009", "lol"),
        ("Apagado", "Z1", T0 + 62 * MIN, "Ana", "614000003", "Install Day 1")]


def carpeta(msgs=MSGS):
    c = tempfile.mkdtemp(prefix="wa722_")
    os.makedirs(os.path.join(c, "local"))
    json.dump([{"name": "Obra", "type": "group", "grupo": "cliente1", "project": "PRJ-1"},
               {"name": "Socio", "type": "direct", "grupo": "cliente1", "project": ""},
               {"name": "Apagado", "type": "group", "grupo": "cliente1", "project": "PRJ-2"}],
              open(os.path.join(c, "chats.json"), "w", encoding="utf-8"))
    db = sqlite3.connect(os.path.join(c, "local", "live.sqlite"))
    db.executescript(ESQ)
    for ch, i, t, s, ph, tx in msgs:
        db.execute("INSERT INTO events (event, chat, id, target, time, sender, phone, kind, text, extra) VALUES "
                   "('message', ?, ?, '', ?, ?, ?, 'conversation', ?, '{}')", (ch, i, t, s, ph, tx))
        db.execute("INSERT INTO messages (chat, id, time, sender, text, kind, phone, extra) VALUES "
                   "(?, ?, ?, ?, ?, 'conversation', ?, '{}')", (ch, i, t, s, tx, ph))
    db.executemany("INSERT INTO state VALUES (?, ?)", [("alive", str(T0)), ("connection", "open"), ("since", str(T0))])
    db.commit()
    db.close()
    return c


class Ofi:
    def __init__(self, ajustes=None, props=None):
        self.f = {"cliente1": {}}
        self.p = {"614000002": {"Phone": "614000002", "Name": "Vic", "Role": "crew", "Login": "campo000"},
                  "614000001": {"Phone": "614000001", "Name": "Mick", "Role": "builder", "Login": ""}}
        self.aj = dict(W.AJUSTES_POR_DEFECTO, **(ajustes or {}))
        self.props, self.anot, self.obras_pedidas = list(props or []), [], []

    def chats(self, g):
        return self.f.setdefault(g, {})

    def personas(self, g):
        return dict(self.p)

    def ajustes(self, g):
        return dict(self.aj)

    def propuestas(self, g):
        return list(self.props)

    def anotar(self, g, filas, hoja, cab):
        self.anot.append((hoja, [dict(zip(cab, f)) for f in filas]))
        if hoja == W.SHEET_CHATS:
            for f in filas:
                self.f[g][f[0]] = dict(zip(cab, f))
        if hoja == W.SHEET_ITEMS:
            self.props += [dict(zip(cab, f)) for f in filas]

    def obras_de(self, login, g, dia):
        self.obras_pedidas.append((login, dia))
        return ["PRJ-9"] if login == "campo000" else []

    def nombre_obra(self, pid, g):
        return "Obra %s" % pid

    def hoy(self, g):
        return date(2026, 12, 1)


LLAMADAS = []


def leer_falso(chat, obra, nuevos, ctx, ab, aj, mem, hoy):
    LLAMADAS.append({"chat": chat, "obra": obra, "nuevos": [m["id"] for m in nuevos], "textos": [m["text"] for m in nuevos],
                     "roles": [m["rol"] for m in nuevos], "ab": [m["id"] for m in ab]})
    ids = {m["id"] for m in nuevos}
    its, rs = [], []
    if "Q1" in ids:
        its.append({"type": "question", "message_ids": ["Q1"], "summary": "Rubbish?", "who": "Mick", "text": "",
                    "day": "", "due": ""})
    if "L1" in ids:
        its += [{"type": "log", "message_ids": ["L1"], "summary": "Day 75", "who": "Vic", "text": "Install Day 75",
                 "day": "2026-11-30", "due": ""},
                {"type": "todo", "message_ids": ["L1"], "summary": "Tune", "who": "Vic", "text": "Tune", "day": "",
                 "due": ""}]
    if "R1" in ids and ("Q1" in ids or "Q1" in [m["id"] for m in ab]):
        rs.append({"question": "Q1", "answer": "R1"})
    return its, rs, {"usd": 0.004}


subidas, marcas = [], []
c1 = carpeta()
OF = Ofi()
OF.f["cliente1"]["Apagado"] = {"Chat": "Apagado", "Kind": "group", "ProjectID": "PRJ-2", "Active": "NO"}
r1 = WP.correr(c1, subir=lambda g, f: subidas.append(f), marcar=lambda g, v: marcas.append(v), archivo=lambda *a: "",
               oficina=OF, leer=leer_falso)
altas = [x for h, xs in OF.anot if h == W.SHEET_CHATS for x in xs]
chk("⚠️ E1: los chats que faltan se DAN DE ALTA en COPEX, sembrados con chats.json (grupo → group, direct → person)",
    {(x["Chat"], x["Kind"], x["ProjectID"], x["Active"]) for x in altas}
    == {("Obra", "group", "PRJ-1", "YES"), ("Socio", "person", "", "YES")}, altas)
pers = [x["Phone"] for h, xs in OF.anot if h == W.SHEET_PERSONAS for x in xs]
chk("las personas nuevas también (para que la oficina diga quién es quién)", sorted(pers) == ["614000003", "614000009"],
    pers)
chk("⚠️ el agente lee los chats ACTIVOS de obra o persona; uno con «Assistant reads it» apagado, no",
    sorted(x["chat"] for x in LLAMADAS) == ["Obra", "Socio"], LLAMADAS)
_soc = next(x for x in LLAMADAS if x["chat"] == "Socio")
chk("⚠️ D4: al modelo le llega TACHADO", "445566" not in json.dumps(_soc["textos"]) and W.OCULTO in _soc["textos"][0],
    _soc["textos"])
chk("…con el papel de cada uno (crew por su teléfono; un número desconocido, unknown)", _soc["roles"] == ["crew", "unknown"],
    _soc["roles"])
chk("…y la obra: la del grupo, o en un chat de persona, «la de esa persona ese día»",
    next(x for x in LLAMADAS if x["chat"] == "Obra")["obra"] == "Obra PRJ-1" and "person" in _soc["obra"])
its = {x["Type"]: x for h, xs in OF.anot if h == W.SHEET_ITEMS for x in xs}
chk("propuestas: el parte y el To-do esperan (pending); la pregunta, respondida en el mismo lote",
    its["log"]["Status"] == "pending" and its["todo"]["Status"] == "pending" and its["question"]["Status"] == "answered"
    and its["question"]["AnsweredBy"] == "Vic", {k: v["Status"] for k, v in its.items()})
chk("⚠️ E1: en el chat de PERSONA, la obra sale del tablero de esa persona ESE día (campo000 → PRJ-9)",
    its["log"]["ProjectID"] == "PRJ-9" and ("campo000", date(2026, 11, 30)) in OF.obras_pedidas, its["log"]["ProjectID"])
chk("…y en el grupo, la del chat", its["question"]["ProjectID"] == "PRJ-1")
_d = json.loads(its["log"]["Detail"])
chk("el parte lleva su texto, su día y su AUTOR en COPEX (por el teléfono)", _d["text"] == "Install Day 75"
    and _d["day"] == "2026-11-30" and _d["author_login"] == "campo000", _d)
chk("el gasto y las propuestas se cuentan", r1["propuestas"] == 3 and r1["agente_centimos"] == 1, r1)
_n = len(LLAMADAS)
r2 = WP.correr(c1, subir=lambda g, f: None, marcar=lambda g, v: marcas.append(v), archivo=lambda *a: "", oficina=OF,
               leer=leer_falso)
chk("⚠️ otra pasada sin mensajes nuevos: el agente NO vuelve a leer (cursor por chat)", len(LLAMADAS) == _n, LLAMADAS[_n:])
est = WP.leer_estado(c1)
chk("el cursor y el gasto del día quedan en puente.json", json.load(open(os.path.join(c1, "local", "puente.json"),
    encoding="utf-8"))["agente"] == {"Obra": 2, "Socio": 4} and abs(sum(json.load(open(os.path.join(
        c1, "local", "puente.json"), encoding="utf-8"))["gasto"].values()) - 0.008) < 1e-9)

# una pregunta abierta que se responde en una pasada POSTERIOR
c2 = carpeta(MSGS[:1])
OF2 = Ofi()
WP.correr(c2, subir=lambda g, f: None, marcar=lambda g, v: None, archivo=lambda *a: "", oficina=OF2, leer=leer_falso)
q = [x for x in OF2.props if x["Type"] == "question"]
chk("una pregunta sin respuesta queda ABIERTA", len(q) == 1 and q[0]["Status"] == "open")
db = sqlite3.connect(os.path.join(c2, "local", "live.sqlite"))
db.execute("INSERT INTO events (event, chat, id, target, time, sender, phone, kind, text, extra) VALUES "
           "('message', 'Obra', 'R1', '', ?, 'Vic', '614000002', 'conversation', 'Not rubbish', '{}')", (T0 + 17 * MIN,))
db.execute("INSERT INTO messages (chat, id, time, sender, text, kind, phone, extra) VALUES "
           "('Obra', 'R1', ?, 'Vic', 'Not rubbish', 'conversation', '614000002', '{}')", (T0 + 17 * MIN,))
db.commit()
db.close()
WP.correr(c2, subir=lambda g, f: None, marcar=lambda g, v: None, archivo=lambda *a: "", oficina=OF2, leer=leer_falso)
chk("⚠️ …y al responderse después, al agente le llega como PREGUNTA ABIERTA", LLAMADAS[-1]["ab"] == ["Q1"], LLAMADAS[-1])
vq = [x for x in OF2.props if x["Type"] == "question"]
chk("…y queda una versión NUEVA, respondida (sin duplicar la propuesta)", [x["Status"] for x in vq] == ["open", "answered"]
    and len({x["ItemID"] for x in vq}) == 1 and W._ultimas(vq, "ItemID")[vq[0]["ItemID"]]["Status"] == "answered", vq)

# el tope de gasto
c3 = carpeta()
OF3 = Ofi(ajustes={"daily_budget_usd": "0.003"})
marcas.clear()
_n = len(LLAMADAS)
WP.correr(c3, subir=lambda g, f: None, marcar=lambda g, v: marcas.append(v), archivo=lambda *a: "", oficina=OF3,
          leer=leer_falso)
chk("⚠️ E5: con el tope alcanzado, el agente PARA (una lectura de $0.004 ya pasa los $0.003)", len(LLAMADAS) - _n == 1,
    LLAMADAS[_n:])
chk("…y la señal de vida lo dice (la campana avisa)", "budget" in marcas[-1][-1], marcas[-1])
chk("…y la campana lo dice con palabras", "daily budget" in _aviso_presupuesto if (_aviso_presupuesto := (
    lambda: (setattr(W, "estado", lambda g=None: {"Updated": datetime.now(timezone.utc).isoformat(),
                                                   "CaptureAlive": datetime.now(timezone.utc).isoformat(),
                                                   "Connection": "open", "Note": "agent budget reached"}),
             W.aviso("cliente1"))[1])()) else False)

# apagado y fallos
c4 = carpeta()
_n = len(LLAMADAS)
WP.correr(c4, subir=lambda g, f: None, marcar=lambda g, v: None, archivo=lambda *a: "",
          oficina=Ofi(ajustes={"enabled": "NO"}), leer=leer_falso)
chk("E5: con el agente APAGADO no se llama", len(LLAMADAS) == _n)


def leer_falla(*a):
    raise A.Fallo("timeout")


c5 = carpeta()
r5 = WP.correr(c5, subir=lambda g, f: None, marcar=lambda g, v: None, archivo=lambda *a: "", oficina=Ofi(),
               leer=leer_falla)
chk("si el modelo falla, se cuenta y el cursor NO avanza (se reintenta)", r5["agente_fallos"] >= 1
    and not json.load(open(os.path.join(c5, "local", "puente.json"), encoding="utf-8")).get("agente"), r5)

# lo ya propuesto no se reabre
c6 = carpeta()
OF6 = Ofi(props=[{"ItemID": W.item_id("Socio", "L1", "log"), "Status": "dismissed", "Type": "log"}])
WP.correr(c6, subir=lambda g, f: None, marcar=lambda g, v: None, archivo=lambda *a: "", oficina=OF6, leer=leer_falso)
chk("⚠️ lo que la oficina ya DESCARTÓ no vuelve a proponerse si el agente relee",
    not [x for h, xs in OF6.anot if h == W.SHEET_ITEMS for x in xs if x["Type"] == "log"])


sec("5. La pestaña de la obra y la página de la oficina (AppTest)")
from streamlit.testing.v1 import AppTest                          # noqa: E402
GUION = r'''
import sys, json
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
from core import whatsapp as W, whatsapp_ui as U, daily_log as DL, tareas as TA, flash
E = st.session_state["_esc"]
st.session_state["auth"] = {"usuario": "admin1", "nombre": "Office", "rol": "administrator", "grupo": "cliente1"}
P = [dict(x) for x in E["props"]]
W.propuestas = lambda g=None: P
W.chats = lambda g=None: [{"Chat": "Obra", "Kind": "group", "ProjectID": "PRJ-1", "Person": "", "Active": "YES"}]
W.personas = lambda g=None: {"614000002": {"Phone": "614000002", "Name": "Vic", "Role": "crew",
                                          "Login": E.get("login", "campo000")}}
W.ajustes = lambda g=None: dict(W.AJUSTES_POR_DEFECTO)
W.estado = lambda g=None: {"Updated": "2026-12-01T10:00:00+00:00", "Chats": "Obra"}
W.aviso = lambda g=None, ahora=None: ""
W.anotar = lambda g, filas, hoja=None, cabeceras=None: st.session_state.setdefault("_anot", []).extend(filas)
W.guardar_chats = lambda g, filas, q: st.session_state.__setitem__("_chats", filas)
DL.crear = lambda *a, **k: (st.session_state.__setitem__("_dl", (a, k)), (True, "DL-0009"))[1]
TA.crear = lambda *a, **k: (st.session_state.__setitem__("_ta", (a, k)), (True, "TD-1"))[1]
U._conversacion = lambda pid, g: []
U._obras = lambda g: {"PRJ-1": "Obra uno"}
U._usuarios = lambda g: {"campo000": "campo000 · Vic"}
flash.mostrar()
if E["v"] == "obra":
    U.render_obra("PRJ-1", "cliente1")
else:
    U.render_ajustes("cliente1")
'''
PROPS = [{"ItemID": "WI-L", "Type": "log", "Status": "pending", "ProjectID": "PRJ-1", "Chat": "Obra", "Sender": "Vic",
          "SenderPhone": "614000002", "Summary": "Install Day 76", "MessageDate": "2026-12-01 14:31:00",
          "Detail": json.dumps({"text": "Install Day 76\nIssues: none", "day": "2026-12-01", "author_login": ""})},
         {"ItemID": "WI-T", "Type": "todo", "Status": "pending", "ProjectID": "PRJ-1", "Chat": "Obra", "Sender": "Vic",
          "Summary": "Tune the door headers", "MessageDate": "2026-12-01 14:31:00",
          "Detail": json.dumps({"text": "Tune the door headers"})},
         {"ItemID": "WI-Q", "Type": "question", "Status": "answered", "ProjectID": "PRJ-1", "Chat": "Obra",
          "Sender": "Mick", "Summary": "Rubbish?", "AnsweredBy": "Vic", "AnsweredAt": "2026-11-30 14:37:00",
          "MessageDate": "2026-11-30 14:20:00", "Detail": "{}"}]
at = AppTest.from_string(GUION, default_timeout=60)
at.session_state["_esc"] = {"v": "obra", "props": PROPS}
at.run()
chk("la pestaña se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_bt = {b.label: b for b in at.button}
chk("E2: cada propuesta con su botón («Confirm as Vic's daily log», «Add to To-do») y el de descartar",
    "Confirm as Vic's daily log" in _bt and "Add to To-do" in _bt and "It isn't a log" in _bt, list(_bt))
_md = " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption)
chk("la pregunta respondida dice quién y cuándo", "Answered by Vic" in _md and "30/11 14:37" in _md)
at.button(key=[b.key for b in at.button if b.label == "Add to To-do"][0]).click().run()
chk("⚠️ «Add to To-do» apunta la tarea en ESA obra (`tareas.crear`) y deja la propuesta CONFIRMADA",
    at.session_state["_ta"][0][:3] == ("PRJ-1", "cliente1", "Tune the door headers")
    and any("confirmed" in f and "WI-T" in f for f in at.session_state["_anot"]), at.session_state["_anot"])
at.button(key=[b.key for b in at.button if b.label == "Confirm as Vic's daily log"][0]).click().run()
_a, _k = at.session_state["_dl"]
chk("⚠️ «Confirm as Vic's daily log» crea el parte de Vic (su usuario, por su teléfono), de ESE día y con origen whatsapp",
    _a[:4] == ("PRJ-1", "cliente1", "Install Day 76\nIssues: none", "campo000") and _k["dia"] == date(2026, 12, 1)
    and _k["origen"] == "whatsapp", (_a, _k))
at = AppTest.from_string(GUION, default_timeout=60)
at.session_state["_esc"] = {"v": "obra", "props": PROPS, "login": ""}
at.run()
_b = [b for b in at.button if b.label == "Confirm as Vic's daily log"][0]
chk("sin saber quién es en COPEX, el parte NO se puede confirmar (y la tarjeta dice dónde decirlo)", _b.disabled
    and "Projects → WhatsApp → People" in " ".join(c.value for c in at.caption))
at = AppTest.from_string(GUION, default_timeout=60)
at.session_state["_esc"] = {"v": "ajustes", "props": PROPS}
at.run()
chk("la página de la oficina se pinta (chats, personas, ajustes y sin obra)", not at.exception
    and len(at.radio(key="cpxseg_wa_sec").options) == 4, [e.value for e in at.exception][:1])
chk("…sin excepción", not at.exception, [e.value for e in at.exception][:1])
# v723 · la página abre en «To confirm» (todo lo que espera, de todas las obras): a Chats se va a propósito
at.radio(key="cpxseg_wa_sec").set_value("chats").run()
# ⚠️ v771: viaja SOLO lo que se cambió, por su chat (el puente añade y ordena chats cada 5 min): se cambia algo y se guarda
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tablas_prueba import Tablas                                              # noqa: E402
Tablas(at).teclea("wa_chats_ed", 0, "Kind", "test").teclea("wa_chats_ed", 0, "Job", "")
at.button(key="wa_chats_save").click().run()
chk("E1: «Save chats» guarda la obra y el tipo de cada chat", at.session_state["_chats"] == [{"Chat": "Obra", "Kind": "test", "ProjectID": ""}], at.session_state["_chats"] if "_chats" in at.session_state
    else None)
at.radio(key="cpxseg_wa_sec").set_value("settings").run()
chk("E5: los ajustes del asistente se pueden cambiar aquí (un formulario sin Enter, trampa 46)",
    not at.exception and any("Daily spending cap" in n.label for n in at.number_input)
    and any("glossary" in x.label.lower() for x in at.text_area), [n.label for n in at.number_input])


sec("6. El Home y la bandeja del asistente")
from core import operaciones_ui as O, orders, ausencias, correcciones, invoices  # noqa: E402
orders.atrasadas = lambda g: []
orders.list_group = lambda g, s=None: []
ausencias.pendientes = lambda g: []
correcciones.pendientes = lambda g: []
invoices.list_facturas = lambda g: []
W.propuestas = lambda g=None: [
    {"ItemID": "A", "Type": "log", "Status": "pending", "ProjectID": "P1", "Sender": "Vic", "Summary": "Day 76",
     "Detail": "{}", "MessageDate": "2026-12-01 14:31:00"},
    {"ItemID": "B", "Type": "question", "Status": "open", "ProjectID": "P1", "Sender": "Mick", "Summary": "Rubbish?",
     "MessageDate": "2026-11-01 07:00:00"},
    {"ItemID": "C", "Type": "commitment", "Status": "info", "ProjectID": "P1", "Sender": "Vic", "Summary": "Boxes",
     "DueDate": (clock.today("cliente1") + timedelta(days=2)).isoformat(), "MessageDate": "2026-11-30 15:00:00"}]
W.ajustes = lambda g=None: dict(W.AJUSTES_POR_DEFECTO)
filas = []
nec, _l = O.necesita("cliente1", filas, {})
_f = [x["frase"] for x in nec]
chk("⚠️ Needs you today: «1 WhatsApp proposal to confirm» y «1 builder question with no answer»",
    "1 WhatsApp proposal to confirm" in _f and "1 builder question with no answer" in _f, _f)
chk("…la pregunta sin respuesta, en ROJO y primero", nec[0]["frase"] == "1 builder question with no answer"
    and nec[0]["tono"] == "rojo", _f)
st.session_state.pop("_prj_sec_pending", None)
_navs = []
O._abrir_obra = lambda pid: _navs.append(pid)
next(x for x in nec if "proposal" in x["frase"])["ir"]()
chk("…y tocarla lleva a ESA obra, a su pestaña WhatsApp", _navs == ["P1"]
    and st.session_state.get("_prj_sec_pending") == "💬 WhatsApp", (_navs, st.session_state.get("_prj_sec_pending")))
px = O.proximos("cliente1", filas)
chk("Next 7 days: el compromiso de WhatsApp, con su día", any(e["tipo"] == "wa" and "Boxes" in e["texto"] for e in px), px)
from core import chat_tools as CT                                 # noqa: E402
_wb = CT._whatsapp_bandeja("cliente1", {"P1": "Bryson L1"})
chk("la bandeja del asistente (y del resumen de la mañana) lleva lo de WhatsApp",
    _wb["to_confirm"]["count"] == 1 and _wb["builder_questions_with_no_answer"][0]["from"] == "Mick"
    and _wb["commitments_next_7_days"][0]["job"] == "Bryson L1", _wb)
chk("⚠️ …y va DENTRO de la bandeja (`_bandejas`: la del asistente y la del resumen)",
    '"whatsapp": _whatsapp_bandeja(g, _obras)' in fuente("core/chat_tools.py"))
chk("…y `get_inbox` lo anuncia", "WhatsApp" in next(x for x in CT.LECTURA_OFICINA if x["name"] == "get_inbox")[
    "description"])
from core import resumen_dia as RD                                # noqa: E402
chk("el resumen de la mañana puede llevar a «whatsapp»", RD.DESTINOS.get("whatsapp") == ("proyectos", "💬 WhatsApp")
    and "whatsapp (proposals" in RD._INSTRUCCIONES)


sec("7. Las piezas en su sitio")
from core import hojas                                            # noqa: E402
chk("las 4 hojas nuevas, en el lote (lectores sin cabeceras, regla v461)", all(
    h in hojas.HOJAS_LECTURA for h in ("WhatsAppChats", "WhatsAppPeople", "WhatsAppAgent", "WhatsAppItems")))
_hu = fuente("core/home_ui.py")
chk("Projects → WhatsApp en el menú y en su enrutado", '("💬 WhatsApp", ":material/forum: WhatsApp")' in _hu
    and 'if sub == "💬 WhatsApp":' in _hu)
_dp = fuente("core/projects_ui.py")
chk("⚠️ E3: la pestaña de la obra solo para la OFICINA (administrator) y solo si la obra tiene WhatsApp",
    '.get("rol", "")).lower() == "administrator":' in _dp and '_wa_sec = ["💬 WhatsApp"] if _WAU.tiene(pid, grupo) else []'
    in _dp)
from core import daily_log as DL                                  # noqa: E402
chk("el parte guarda su ORIGEN (whatsapp; por defecto, manual)", DL.WHATSAPP == "whatsapp"
    and "origen=MANUAL" in fuente("core/daily_log.py") and "str(origen or MANUAL)" in fuente("core/daily_log.py"))
_ag = ast.parse(fuente("core/whatsapp_agente.py"))
chk("el agente nunca escribe en la hoja (solo propone: el puente anota)",
    not {n.func.attr for n in ast.walk(_ag) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    & {"append_rows", "append_row", "update", "anotar", "crear"})
chk("el modelo, el esfuerzo y el tope salen de los AJUSTES (no escritos en la llamada)",
    'model=str(aj.get("model")' in fuente("core/whatsapp_agente.py")
    and 'output_config={"effort": str(aj.get("effort")' in fuente("core/whatsapp_agente.py"))

W._registros = _reg_real
print("\n=== %d verde · %d rojo ===" % (n_ok, len(fallos)))
if fallos:
    for f in fallos:
        print("  ✗", f)
    sys.exit(1)
