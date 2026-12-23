# -*- coding: utf-8 -*-
"""v719 · WhatsApp → COPEX, etapa 1: el puente y la señal de vida (01/12/2026).

La captura (Baileys) vive FUERA del repo, en `C:\\CopeX\\whatsapp` (allí está la llave de la sesión), con sus propias
pruebas (`node --test pruebas.mjs`). Aquí, lo de COPEX:
  (1) D4 · `whatsapp.tachar`: contraseñas, PIN y claves fuera, y NADA más (códigos de falla, fechas, enlaces, partes);
  (2) la fila de la hoja; (3) escribir sin leer: una escritura por empresa, en crudo, y la señal SIEMPRE en la fila 2;
  (4) ⚠️ el puente (`whatsapp_puente.correr`) con una captura de mentira: a qué empresa va cada chat, el tachado por
      contexto, D2 (fotos y PDF a la obra; sin obra, esperan), no repetir, y no avanzar si falla la hoja;
  (5) la alerta (`aviso`); (6) la campana de la oficina (AppTest); (7) el lote y el código del puente.
Decisiones del usuario: D1 su número, solo los chats configurados; D2 fotos y PDF a la obra; D3 cada 5 min; D4 tachar
contraseñas, PIN y claves. Sin red ni hoja real: la hoja, Drive y la captura van en memoria o en una carpeta temporal.
"""
import ast
import io
import json
import os
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta, timezone

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import streamlit as st                                            # noqa: E402
st.session_state["auth"] = {"usuario": "admin1", "nombre": "Office", "rol": "administrator", "grupo": "cliente1"}
from core import whatsapp as W                                    # noqa: E402
from core import timeclock as T                                   # noqa: E402
import importlib.util                                             # noqa: E402
# ⚠️ El puente es un script de la RAÍZ de la app, no de `core`: se carga por su ruta, como `resumen_manana` en verif_v648
# (`check_suite_integra` solo sabe resolver `core` y lo instalado).
_spec = importlib.util.spec_from_file_location("whatsapp_puente_v719", os.path.join(RAIZ, "whatsapp_puente.py"))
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


H = W.OCULTO
sec("1. D4 · se tachan contraseñas, PIN y claves, y NADA más")
TAPA = [("PIN 4821", "PIN " + H), ("la clave es Copex2026!", "la clave es " + H), ("clave: copexlift", "clave: " + H),
        ("password is hunter2", "password is " + H), ("pass: abc", "pass: " + H),
        ("door code 1234#", "door code " + H), ("el código de acceso es 5566", "el código de acceso es " + H),
        ("key sk-ant-api03-abcdefghijklmnop", "key " + H), ("token ghp_abcdefghijklmnopqrstuvwxyz0123", "token " + H),
        ("x A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7 y", "x %s y" % H)]
for a, b in TAPA:
    chk("tapa: %r" % a, W.tachar(a) == b, W.tachar(a))
DEJA = ["Fault code 0412 on lift 2", "punto clave terminar el 15/12", "I'll pass by at 1400",
        "Install Day 74 Cabin wiring Issues: Nothing", "PRJ-0049 L4 crane Monday 07:00",
        # ⚠️ 01/12 · con el umbral en 24 esto se tapaba: un código de pedido o de plano NO es una clave (subido a 32)
        "PO 4500123456-ABCD-EFGH-0001 for the landing doors",
        "https://drive.google.com/file/d/1AbCdEfGhIjKlMnOpQrStUvWxYz012345/view"]
for a in DEJA:
    chk("⚠️ deja: %r" % a, W.tachar(a) == a, W.tachar(a))
chk("⚠️ tras hablar de una clave (el caso del piloto: «¿cómo es la clave?» y luego «prueba 789456»), el número se tapa",
    W.tachar("Intente 789456", contexto=True) == "Intente " + H and W.tachar("Intente 789456") == "Intente 789456")
chk("…pero un parte con números sigue entero aun en contexto", W.tachar("Install Day 74 Cabin wiring", True)
    == "Install Day 74 Cabin wiring")
chk("un enlace con clave detrás sigue entero", W.tachar("la clave en https://x.com/a1b2c3d4e5f6g7h8i9j0k1l2m3")
    == "la clave en https://x.com/a1b2c3d4e5f6g7h8i9j0k1l2m3")
chk("«¿cómo es la clave?» cuenta como hablar de una; «punto clave» no",
    W.menciona_clave("Como es la clave") and not W.menciona_clave("punto clave terminar"))

sec("2. La fila de la hoja")
ev = {"seq": 7, "event": "message", "chat": "Obra", "id": "M1", "target": "", "time": 1796000000000,
      "sender": "Vic", "phone": "61400000002", "kind": "documentMessage", "text": "la clave es Copex2026!",
      "reply_to": "Q9", "extra": json.dumps({"fileName": "PIN 4821.pdf", "mimetype": "application/pdf"})}
f = W.fila(ev, "cliente1", "PRJ-0049", archivo="DRV1")
chk("tantas columnas como la cabecera", len(f) == len(W.HEADERS), len(f))
d = dict(zip(W.HEADERS, f))
chk("Seq, empresa, obra, evento, quién, teléfono, a qué responde y el archivo", (d["Seq"], d["Group"], d["ProjectID"],
    d["Event"], d["Sender"], d["SenderPhone"], d["ReplyTo"], d["File"]) == ("7", "cliente1", "PRJ-0049", "message",
                                                                          "Vic", "61400000002", "Q9", "DRV1"), d)
chk("⚠️ el texto va TACHADO", d["Text"] == "la clave es " + H, d["Text"])
chk("…y el nombre del archivo también", json.loads(d["Extra"])["fileName"] == "PIN %s" % H or
    H in json.loads(d["Extra"])["fileName"], d["Extra"])
chk("la fecha en la hora del grupo, como el resto de la app",
    d["Date"] == datetime.fromtimestamp(1796000000, timezone.utc).astimezone(
        __import__("core.clock", fromlist=["x"])._zone("cliente1")).strftime("%Y-%m-%d %H:%M:%S")
    and d["Date"] != datetime.fromtimestamp(1796000000, timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), d["Date"])
chk("una reacción no se tacha (es un emoji)", dict(zip(W.HEADERS, W.fila(
    {"seq": 8, "event": "reaction", "text": "👍", "time": 1796000000000}, "g", "")))["Text"] == "👍")


sec("3. Escribir sin leer: una escritura por empresa, en crudo; la señal SIEMPRE en la fila 2")


class HojaFalsa:
    def __init__(self):
        self.llamadas = []

    def append_rows(self, filas, value_input_option=None):
        self.llamadas.append(("append", len(filas), value_input_option))

    def update(self, range_name=None, values=None, value_input_option=None):
        self.llamadas.append(("update", range_name, value_input_option, values))

    def __getattr__(self, n):                      # cualquier lectura deja rastro
        self.llamadas.append(("LEE", n))
        return lambda *a, **k: []


_hojas, _grupos = {}, []
_gs_real = T.get_sheet
from core import tenant                                           # noqa: E402


def _gs(title, headers, grupo=None):
    _grupos.append((title, tenant.grupo_activo(), tuple(headers)))
    return _hojas.setdefault(title, HojaFalsa())


T.get_sheet = _gs
try:
    W.subir("cliente1", [["1"], ["2"]])
    W.marcar_estado("cliente1", ["a", 1, None])
    W.subir("cliente1", [])
finally:
    T.get_sheet = _gs_real
_a = _hojas[W.SHEET].llamadas
_e = _hojas[W.SHEET_ESTADO].llamadas
chk("subir = UNA escritura de todas las filas, en crudo (RAW, v654)", _a == [("append", 2, "RAW")], _a)
chk("…en el libro de la empresa del chat (`como_grupo`) y con su cabecera",
    _grupos[0] == (W.SHEET, "cliente1", tuple(W.HEADERS)), _grupos[:1])
chk("⚠️ la señal va a la fila 2 sin buscarla (cero lecturas)", _e == [("update", "A2", "RAW", [["a", "1", "None"]])], _e)
chk("nada que subir = ninguna llamada", len(_a) == 1)


sec("4. ⚠️ El puente con una captura de mentira")
ESQUEMA = """CREATE TABLE events (seq INTEGER PRIMARY KEY AUTOINCREMENT, event TEXT, chat TEXT, id TEXT, target TEXT,
  time INTEGER, sender TEXT, sender_id TEXT, phone TEXT, kind TEXT, text TEXT, reply_to TEXT, extra TEXT,
  media_path TEXT, recorded INTEGER);
CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT);"""
T0 = 1796000000000
MIN = 60000


def carpeta_de_prueba(chats):
    c = tempfile.mkdtemp(prefix="wa719_")
    os.makedirs(os.path.join(c, "local", "media", "Obra"))
    for n in ("foto.jpg", "plano.pdf"):
        open(os.path.join(c, "local", "media", "Obra", n), "wb").write(b"x")
    json.dump(chats, open(os.path.join(c, "chats.json"), "w", encoding="utf-8"))
    db = sqlite3.connect(os.path.join(c, "local", "live.sqlite"))
    db.executescript(ESQUEMA)
    ins = ("INSERT INTO events (event, chat, id, target, time, sender, phone, kind, text, extra, media_path) "
           "VALUES (?,?,?,?,?,?,?,?,?,?,?)")
    db.executemany(ins, [
        ("message", "Obra", "M1", "", T0, "Vic", "614", "conversation", "Install Day 74", "{}", None),
        ("message", "Socio", "M2", "", T0 + MIN, "Yo", "", "conversation", "Como es la clave", "{}", None),
        ("message", "Socio", "M3", "", T0 + 2 * MIN, "Socio", "", "conversation", "Intente 789456", "{}", None),
        ("message", "Socio", "M4", "", T0 + 30 * MIN, "Socio", "", "conversation", "Prueba 654321", "{}", None),
        ("media", "Obra", "M5:media", "M5", T0 + 3 * MIN, "Vic", "614", "imageMessage", "",
         json.dumps({"mimetype": "image/jpeg"}), "local/media/Obra/foto.jpg"),
        ("media", "Socio", "M6:media", "M6", T0 + 4 * MIN, "Socio", "", "documentMessage", "",
         json.dumps({"mimetype": "application/pdf"}), "local/media/Obra/plano.pdf"),
        ("message", "Privado", "M7", "", T0 + 5 * MIN, "X", "", "conversation", "no va a ninguna empresa", "{}", None),
        ("edit", "Obra", "P1", "M1", T0 + 6 * MIN, "Vic", "614", "conversation", "Install Day 75", "{}", None),
        ("reaction", "Obra", "R1", "M1", T0 + 7 * MIN, "Vic", "614", "", "👍", "{}", None),
    ])
    db.executemany("INSERT INTO state VALUES (?, ?)", [("alive", str(T0 + 8 * MIN)), ("connection", "open"),
                                                       ("since", str(T0))])
    db.commit()
    db.close()
    return c


class OficinaFalsa:
    """v722 · el puente lee y escribe COPEX por `Oficina` (E1: la obra del chat se elige en COPEX). Aquí, en memoria, y con
    el agente APAGADO: el agente se prueba en verif_v722."""

    def __init__(self):
        self.filas, self.anotado = {}, []

    def chats(self, g):
        return self.filas.setdefault(g, {})

    def personas(self, g):
        return {}

    def ajustes(self, g):
        return dict(W.AJUSTES_POR_DEFECTO, enabled="NO")

    def propuestas(self, g):
        return []

    def anotar(self, g, filas, hoja, cab):
        self.anotado.append((hoja, len(filas)))
        if hoja == W.SHEET_CHATS:
            for f in filas:
                self.filas.setdefault(g, {})[f[0]] = dict(zip(cab, f))

    def obras_de(self, login, g, dia):
        return []

    def nombre_obra(self, pid, g):
        return pid

    def hoy(self, g):
        from datetime import date
        return date(2026, 12, 1)


CHATS = [{"name": "Obra", "grupo": "cliente1", "project": "PRJ-0049"},
         {"name": "Socio", "grupo": "cliente1", "project": ""},
         {"name": "Privado"}]
carp = carpeta_de_prueba(CHATS)
subidas, marcas, archivos = [], [], []


def _subir(g, filas):
    subidas.append((g, [dict(zip(W.HEADERS, x)) for x in filas]))


def _archivo(g, pid, ruta, ev):
    archivos.append((g, pid, os.path.basename(ruta)))
    return "DRV-%s" % os.path.basename(ruta)


OFI = OficinaFalsa()
c1 = WP.correr(carp, oficina=OFI, subir=_subir, marcar=lambda g, v: marcas.append((g, v)), archivo=_archivo)
filas = subidas[0][1] if subidas else []
por_id = {x["MessageID"]: x for x in filas}
chk("UNA escritura para la empresa (cliente1)", [g for g, _ in subidas] == ["cliente1"], [g for g, _ in subidas])
chk("⚠️ un chat sin empresa NO sube nada", "M7" not in por_id and c1["sin_grupo"] == 1, c1)
chk("los 9 eventos leídos, 8 filas", c1["eventos"] == 9 and c1["filas"] == 8, c1)
chk("cada fila con su obra (la del chat)", por_id["M1"]["ProjectID"] == "PRJ-0049" and por_id["M2"]["ProjectID"] == "")
chk("⚠️ D4 por contexto: el número que llega 1 min después de «¿cómo es la clave?» se tapa",
    por_id["M3"]["Text"] == "Intente " + H, por_id["M3"]["Text"])
# v780 · WHA-12: en contexto ya solo se tapa lo que PARECE un código, así que el texto de la prueba tiene que parecerlo
chk("…y el que llega 28 min después, no", por_id["M4"]["Text"] == "Prueba 654321", por_id["M4"]["Text"])
chk("edición y reacción van como eventos sobre su mensaje", (por_id["P1"]["Event"], por_id["P1"]["Target"],
    por_id["R1"]["Event"], por_id["R1"]["Target"]) == ("edit", "M1", "reaction", "M1"))
chk("⚠️ D2: la foto de un chat CON obra se sube a esa obra y la fila lleva su archivo",
    archivos == [("cliente1", "PRJ-0049", "foto.jpg")] and por_id["M5:media"]["File"] == "DRV-foto.jpg", archivos)
chk("…la de un chat SIN obra se queda en el PC, esperando", por_id["M6:media"]["File"] == ""
    and c1["archivos_pendientes"] == 1, c1)
chk("la señal de vida: hora, la de la captura, conexión, chats y 1 pendiente",
    marcas and marcas[0][0] == "cliente1" and marcas[0][1][2] == "open" and marcas[0][1][4] == "Obra, Socio"
    and marcas[0][1][5] == 1 and marcas[0][1][1] == WP._iso(T0 + 8 * MIN), marcas)
est = WP.leer_estado(carp)
chk("recuerda hasta dónde subió", est["seq"] == 9, est)

subidas.clear()
marcas.clear()
archivos.clear()
c2 = WP.correr(carp, oficina=OFI, subir=_subir, marcar=lambda g, v: marcas.append((g, v)), archivo=_archivo)
chk("⚠️ otra pasada sin nada nuevo: ninguna fila repetida, ninguna subida", subidas == [] and archivos == [], subidas)
chk("…pero la señal de vida se deja igual (cada 5 min)", len(marcas) == 1)

# ⚠️ v722 · E1: la obra del chat se elige en COPEX (`WhatsAppChats`), ya no en chats.json
OFI.filas["cliente1"]["Socio"]["ProjectID"] = "PRJ-0050"
subidas.clear()
c3 = WP.correr(carp, oficina=OFI, subir=_subir, marcar=lambda g, v: None, archivo=_archivo)
_f3 = subidas[0][1] if subidas else []
chk("cuando el chat tiene obra, el que esperaba se sube con una fila nueva",
    archivos == [("cliente1", "PRJ-0050", "plano.pdf")] and len(_f3) == 1 and _f3[0]["File"] == "DRV-plano.pdf"
    and c3["archivos_pendientes"] == 0, (archivos, _f3))

carp2 = carpeta_de_prueba(CHATS)


def _falla(g, filas):
    raise RuntimeError("cuota")


archivos.clear()
OFI2 = OficinaFalsa()
c4 = WP.correr(carp2, oficina=OFI2, subir=_falla, marcar=lambda g, v: marcas.append((g, v)), archivo=_archivo)
chk("⚠️ si la hoja falla, NO avanza (se reintenta en la pasada siguiente)", WP.leer_estado(carp2)["seq"] == 0
    and c4["fallos"] == 1, (WP.leer_estado(carp2), c4))
_n = len(archivos)
subidas.clear()
c5 = WP.correr(carp2, oficina=OFI2, subir=_subir, marcar=lambda g, v: None, archivo=_archivo)
chk("⚠️ …y al reintentar no vuelve a subir a Drive lo que ya subió", len(archivos) == _n and subidas
    and [x for x in subidas[0][1] if x["MessageID"] == "M5:media"][0]["File"] == "DRV-foto.jpg", (_n, len(archivos)))
chk("…y entonces sí avanza", WP.leer_estado(carp2)["seq"] == 9)


sec("4a. Una sola pasada a la vez (01/12: una a mano y la programada subieron los mismos 3 eventos)")
carp3 = carpeta_de_prueba(CHATS)
_lock = os.path.join(carp3, "local", "puente.lock")
open(_lock, "w").write(str(os.getpid()))        # v780 · de un proceso que SIGUE en marcha (el de uno muerto ya no estorba)
subidas.clear()
marcas.clear()
OFI3 = OficinaFalsa()
c6 = WP.correr(carp3, oficina=OFI3, subir=_subir, marcar=lambda g, v: marcas.append((g, v)), archivo=_archivo)
chk("⚠️ con otra pasada en curso, esta no sube NADA (ni la señal) y lo dice", c6["ocupado"] == 1 and subidas == []
    and marcas == [] and WP.leer_estado(carp3)["seq"] == 0, (c6, len(subidas)))
os.utime(_lock, (os.path.getmtime(_lock) - 700, os.path.getmtime(_lock) - 700))
c6b = WP.correr(carp3, oficina=OFI3, subir=_subir, marcar=lambda g, v: marcas.append((g, v)), archivo=_archivo)
chk("⚠️ v780 · una pasada LARGA (12 min) que sigue trabajando no deja entrar a otra a la vez", c6b["ocupado"] == 1 and subidas == [], c6b)
os.utime(_lock, (os.path.getmtime(_lock) - 3600, os.path.getmtime(_lock) - 3600))
c7 = WP.correr(carp3, oficina=OFI3, subir=_subir, marcar=lambda g, v: marcas.append((g, v)), archivo=_archivo)
chk("un cerrojo de más de una hora (una pasada colgada) se quita y la pasada sigue",
    c7["ocupado"] == 0 and c7["filas"] == 8, c7)
chk("al acabar una pasada no queda cerrojo", not os.path.exists(_lock))


sec("4b. El nombre en Drive (1ª prueba real, 01/12: salía «[hidden].jpg»)")
_RUTA = "local/media/Obra/2026-12-01-08-54-04_AC84F898EBAB192E1C3E81CDC2F8475F_2026-12-01-08-54-04.jpg"
_n1 = WP.nombre_archivo({"time": T0, "sender": "Vic", "extra": "{}"}, _RUTA, "cliente1")
chk("⚠️ una foto: «WhatsApp fecha quién.jpg», SIN el id del mensaje ni nada tapado",
    _n1.startswith("WhatsApp 2026-") and _n1.endswith(" Vic.jpg") and "AC84F898" not in _n1 and H not in _n1, _n1)
_n2 = WP.nombre_archivo({"time": T0, "sender": "Vic", "extra": json.dumps({"fileName": "11870312_L1-2_Rev 4.pdf"})},
                        "local/media/Obra/x_ACF1F639F36472C6BD2F9D77980A3AF3_y.pdf", "cliente1")
chk("un PDF lleva su nombre ORIGINAL (un plano), entero", _n2.endswith(" 11870312_L1-2_Rev 4.pdf") and H not in _n2, _n2)
_n3 = WP.nombre_archivo({"time": T0, "sender": "Vic", "extra": json.dumps({"fileName": "PIN 4821.pdf"})},
                        "local/media/Obra/z.pdf", "cliente1")
chk("…y si el nombre original lleva una clave, se tacha (D4) sin perder la extensión", H in _n3 and "4821" not in _n3
    and _n3.endswith(".pdf"), _n3)


sec("5. La alerta (`aviso`)")
AHORA = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


def _iso(m):
    return (AHORA - timedelta(minutes=m)).isoformat()


def con(fila):
    _real = W.estado
    W.estado = lambda grupo=None: fila
    try:
        return W.aviso("cliente1", ahora=AHORA)
    finally:
        W.estado = _real


chk("sin captura en esa empresa: nada", con(None) == "")
chk("todo al día: nada", con({"Updated": _iso(3), "CaptureAlive": _iso(1), "Connection": "open",
                               "Since": _iso(300)}) == "")
chk("⚠️ el PC sin noticias más de 30 min: avisa", "no news from the office PC" in con(
    {"Updated": _iso(45), "CaptureAlive": _iso(46), "Connection": "open", "Since": _iso(300)}))
chk("la captura parada (el puente sí corre): avisa", "is not running" in con(
    {"Updated": _iso(2), "CaptureAlive": _iso(40), "Connection": "open", "Since": _iso(300)}))
chk("sin poder conectar más de 30 min: avisa", "can't connect" in con(
    {"Updated": _iso(2), "CaptureAlive": _iso(1), "Connection": "closed 428", "Since": _iso(40)}))
chk("…menos de 30 min reconectando: todavía no", con(
    {"Updated": _iso(2), "CaptureAlive": _iso(1), "Connection": "closed 428", "Since": _iso(5)}) == "")
chk("⚠️ WhatsApp la desvinculó: avisa aunque esté al día", "unlinked" in con(
    {"Updated": _iso(1), "CaptureAlive": _iso(1), "Connection": "logged_out", "Since": _iso(1)}))
chk("la sesión abierta en otro sitio: avisa", "opened somewhere else" in con(
    {"Updated": _iso(1), "CaptureAlive": _iso(1), "Connection": "replaced", "Since": _iso(1)}))
chk("la hora del aviso, en la del grupo (07:15 UTC = 18:15 en Sídney, no «07:15»)", "18:15" in con(
    {"Updated": _iso(105), "CaptureAlive": _iso(1), "Connection": "open", "Since": _iso(1)}),
    con({"Updated": _iso(105), "CaptureAlive": _iso(1), "Connection": "open", "Since": _iso(1)}))


sec("6. La campana de la oficina (AppTest)")
from streamlit.testing.v1 import AppTest                          # noqa: E402
GUION_BELL = r'''
import sys
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import streamlit as st
from core import falsecar as FC, home_ui as H, admin_digest, toolruns, quotes, credentials, inventory
from core import whatsapp as WA
E = st.session_state["_esc"]
st.session_state["auth"] = {"usuario": "admin1", "nombre": "Office", "rol": E["rol"], "grupo": "cliente1"}
admin_digest.group_digest = lambda g: {}
toolruns.survey_por_decidir = lambda g: []
quotes.seguimiento = lambda g: []
credentials.is_configured = lambda: False
inventory.is_configured = lambda: False
FC.sin_encargado = lambda g: []
WA.estado = lambda grupo=None: E.get("fila")
st.session_state["_items"] = H._alertas_items("cliente1")
'''
VIEJA = {"Updated": "2020-01-01T00:00:00+00:00", "CaptureAlive": "2020-01-01T00:00:00+00:00",
         "Connection": "open", "Since": "2020-01-01T00:00:00+00:00"}
at = AppTest.from_string(GUION_BELL, default_timeout=60)
at.session_state["_esc"] = {"rol": "administrator", "fila": VIEJA}
at.run()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:1])
_wa = [i for i in at.session_state["_items"] if "WhatsApp" in i["texto"]]
chk("⚠️ la oficina tiene la alerta cuando el PC deja de dar noticias", len(_wa) == 1
    and "no news from the office PC" in _wa[0]["texto"], at.session_state["_items"])
chk("…sin destino (se arregla en ese PC)", _wa and _wa[0]["destino"] is None)
at = AppTest.from_string(GUION_BELL, default_timeout=60)
at.session_state["_esc"] = {"rol": "administrator", "fila": None}
at.run()
chk("sin captura: ninguna alerta de WhatsApp", not [i for i in at.session_state["_items"] if "WhatsApp" in i["texto"]])
at = AppTest.from_string(GUION_BELL, default_timeout=60)
at.session_state["_esc"] = {"rol": "field", "fila": VIEJA}
at.run()
chk("al campo no le sale", not [i for i in at.session_state["_items"] if "WhatsApp" in i["texto"]])


sec("7. El lote y el código del puente")
from core import hojas                                            # noqa: E402
chk("`WhatsAppStatus` en el lote (su lector va sin cabeceras, regla v461)", "WhatsAppStatus" in hojas.HOJAS_LECTURA)
chk("…y la de los mensajes todavía NO (la app no la lee hasta la etapa 2, y crece)",
    "WhatsApp" not in hojas.HOJAS_LECTURA)
_arbol = ast.parse(fuente("whatsapp_puente.py"))
_llamadas = {n.func.attr for n in ast.walk(_arbol) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
chk("⚠️ el puente no LEE la hoja (ni get_all_records, ni registros, ni get_values)",
    not (_llamadas & {"get_all_records", "registros", "get_values", "get_all_values", "row_values", "col_values"}),
    _llamadas & {"get_all_records", "registros", "get_values", "get_all_values"})
_conn = [n for n in ast.walk(_arbol) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "connect"]
chk("la base de la captura se abre de SOLO lectura", _conn and all("mode=ro" in ast.unparse(n) for n in _conn),
    [ast.unparse(n) for n in _conn])
_main = [n for n in _arbol.body if isinstance(n, ast.FunctionDef) and n.name == "main"][0]
chk("solo imprime cuentas (un fallo, por su tipo)", "type(e).__name__" in ast.unparse(_main)
    and "str(e)" not in ast.unparse(_main))
chk("las credenciales de Drive se leen en memoria del .toml de la app, sin imprimirlas",
    "print" not in ast.unparse([n for n in _arbol.body if isinstance(n, ast.FunctionDef)
                                and n.name == "_drive_desde"][0]))

print("\n=== %d verde · %d rojo ===" % (n_ok, len(fallos)))
if fallos:
    for f in fallos:
        print("  ✗", f)
    sys.exit(1)
