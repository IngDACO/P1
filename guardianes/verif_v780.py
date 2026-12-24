# -*- coding: utf-8 -*-
"""v780 · 12ª de la auditoría del 22/12/2026: el puente de WhatsApp, los asistentes y las copias.

WHA-03/12 qué es una clave (y un «pin» de obra no lo es). WHA-04/06/07/08/09/10/11 el puente. WHA-13 «Ignore». WHA-14 (D7) la foto de un chat de
persona. WHA-15/17 el vocabulario. WHA-16/19/20 despliegue, copias y Actions. WHA-18 las listas. IAS-02/06/08/09/10/11/12/13/16/17.
Sin red ni escrituras: libros en memoria (mundo_falso.py), una captura de mentira en una carpeta temporal y un `leer` de mentira."""
import ast
import datetime as dt
import importlib.util
import io
import json
import os
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [r"C:\Users\diego\P1\survey_app", AQUI]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"
REPO = os.path.dirname(RAIZ)

from streamlit.testing.v1 import AppTest                                      # noqa: E402

from mundo_falso import LA, LB, MUNDO, limpia_caches, monta, soy              # noqa: E402

fallos, n = [], 0


def chk(q, bien, det=""):
    global n
    n += 1
    print(("  ok   " if bien else "  FALLO ") + q + ("" if bien else "  -> %s" % (str(det)[:800],)))
    if not bien:
        fallos.append(q)


def fuente(rel, base=RAIZ):
    with open(os.path.join(base, rel), encoding="utf-8") as f:
        return f.read()


def textos(at):
    return " ".join([str(e.value) for e in at.exception]
                    + [str(getattr(e, "value", "")) for k in ("markdown", "caption", "warning", "error", "info", "success") for e in getattr(at, k)])


from core import (alerts as AL, agente_memoria as MEM, ausencias as AU, chat_agent as CA, chat_memoria as CM, chat_tools as CT, clock,          # noqa: E402
                  drive_store as DS, i18n, jobs as J, projects as P, resumen_dia as RD, resumen_envio as RE, stages as S, tareas as TA,
                  timeclock as TC, vocabulario as V, whatsapp as W, whatsapp_agente as A)
_sp = importlib.util.spec_from_file_location("whatsapp_puente_v780", os.path.join(RAIZ, "whatsapp_puente.py"))
WP = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(WP)
H = W.OCULTO
_AUTH = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}
L = {}

# ═══════════════════ A · qué se tacha ═══════════════════
print("\n== A · WHA-03/12 · lo que se tacha, y nada más ==")
_SI = ["clave 4821", "Clave Lift2026", "contraseñas: Hola1234", "passwords: Hola1234", "las claves son Hola1234", "PINs 4821", "pw: Lift2026", "Pass Lift2026",
       "pass word Lift2026", "passphrase is Azul99", "login: diego / Lift2026", "the code for the gate is 4821", "key box code 4821", "lock box code is 4821",
       "security code 4821", "padlock code 4821", "código del portón 4821", "código del acceso 4821", "PIN 123", "pin: 4 8 2 1", "the pin is 4821", "My pin 4821",
       "pin number 4821", "gate code\n4821", "4821 is the gate code", "door code 1234#"]
_v = [x for x in _SI if re.search(r"4821|Lift2026|Hola1234|Azul99|123|8 2 1", W.tachar(x))]
chk("⚠️ WHA-03 · las formas normales de escribir una clave (%d) se tapan todas" % len(_SI), not _v, _v)
chk("…y el valor ENTERO: «password: Casa Azul» dejaba «Azul», «password is: X» no tapaba nada", W.tachar("password: Casa Azul") == "password: " + H
    and W.tachar("password is: Copexlift") == "password is: " + H and W.tachar("la clave es Casa Azul ok") == "la clave es %s ok" % H, W.tachar("la clave es Casa Azul ok"))
_NO = ["Install Day 12\nFitted the safety gear pin\nRails cut 2350 and 5000\nDone 12/11/2026", "the pin is broken on L3", "cotter pin 6x50 PRJ-0034", "fault code 0412 on lift 3",
       "the fault code for the door is 0412", "I'll pass by at 1400", "punto clave 4500", "pass M12x100 bolts up", "the pin is 120 long", "dowel pin 120 fitted", "PW 1200 HQ 45000"]
_v = [(x, W.tachar(x)) for x in _NO if W.tachar(x) != x]
chk("⚠️ WHA-12 · un «pin» de obra (un pasador), un código de falla o una cota no se tocan", not _v, _v)
chk("…y en el mismo mensaje, solo la clave", W.tachar("the gate code is 4821 and rails cut 2350") == "the gate code is %s and rails cut 2350" % H, W.tachar("the gate code is 4821 and rails cut 2350"))
_ctx = {x: W.tachar(x, True) for x in ("Rails cut 2350 and 5000, HQ 45000", "Done 12/11/2026 PRJ-0034", "delivery at 1400 tomorrow", "prueba 789456", "Lift2026",
                                       "ok mate the one for the gate is 4821 and then push it hard")}
chk("⚠️ los 15 min de después: la respuesta corta se tapa; las medidas y fechas de otro mensaje, no",
    [k for k, v in _ctx.items() if v == k] == ["Rails cut 2350 and 5000, HQ 45000", "Done 12/11/2026 PRJ-0034", "delivery at 1400 tomorrow"], _ctx)
chk("(un enlace de Drive, entero)", W.tachar("password https://drive.google.com/file/d/1AbCdEf2345/view") == "password https://drive.google.com/file/d/1AbCdEf2345/view")

# ═══════════════════ B · el puente ═══════════════════
print("\n== B · el puente ==")
ESQ = """CREATE TABLE events (seq INTEGER PRIMARY KEY AUTOINCREMENT, event TEXT, chat TEXT, id TEXT, target TEXT, time INTEGER, sender TEXT, sender_id TEXT,
 phone TEXT, kind TEXT, text TEXT, reply_to TEXT, extra TEXT, media_path TEXT, recorded INTEGER);
CREATE TABLE messages (chat TEXT, id TEXT, time INTEGER, sender TEXT, text TEXT, kind TEXT, sender_id TEXT, phone TEXT, reply_to TEXT, extra TEXT, media_path TEXT,
 edited_time INTEGER, deleted_time INTEGER, secret TEXT, PRIMARY KEY(chat, id));
CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT);"""
MIN = 60000


class Captura:
    """La carpeta del PC de la oficina: `chats.json` y la base de la captura."""

    def __init__(self, *chats):
        self.dir = tempfile.mkdtemp(prefix="wa780_")
        os.makedirs(os.path.join(self.dir, "local", "media"))
        json.dump([{"name": x, "grupo": g, "project": p, "type": tp} for x, g, p, tp in chats], open(os.path.join(self.dir, "chats.json"), "w", encoding="utf-8"))
        for f in ("a.jpg", "b.jpg", "c.jpg"):
            open(os.path.join(self.dir, "local", "media", f), "wb").write(b"x")
        self.t = int(time.time() * 1000) - 60 * MIN
        self.q(lambda c: c.executescript(ESQ))
        self.q(lambda c: c.executemany("INSERT INTO state VALUES (?,?)", [("alive", str(int(time.time() * 1000))), ("connection", "open"), ("since", str(self.t))]))

    def q(self, fn):
        c = sqlite3.connect(os.path.join(self.dir, "local", "live.sqlite"))
        try:
            fn(c)
            c.commit()
        finally:
            c.close()

    def dice(self, chat, mid, texto, tel="614", quien="Vic", kind="conversation"):
        self.t += MIN // 10

        def f(c):
            c.execute("INSERT INTO events (event,chat,id,target,time,sender,phone,kind,text,extra) VALUES ('message',?,?,'',?,?,?,?,?,'{}')", (chat, mid, self.t, quien, tel, kind, texto))
            c.execute("INSERT INTO messages (chat,id,time,sender,text,kind,phone,extra) VALUES (?,?,?,?,?,?,?,'{}')", (chat, mid, self.t, quien, texto, kind, tel))
        self.q(f)

    def foto(self, chat, mid, fich, tel="614", quien="Vic"):
        self.dice(chat, mid, "", tel, quien, "imageMessage")
        self.q(lambda c: c.execute("INSERT INTO events (event,chat,id,target,time,sender,phone,kind,text,extra,media_path) VALUES ('media',?,?,?,?,?,?,'imageMessage','',?,?)",
                                   (chat, mid + ":media", mid, self.t, quien, tel, json.dumps({"mimetype": "image/jpeg"}), "local/media/" + fich)))

    def cambia(self, chat, mid, texto=None):
        def f(c):
            if texto is None:
                c.execute("UPDATE messages SET deleted_time=1 WHERE chat=? AND id=?", (chat, mid))
            else:
                c.execute("UPDATE messages SET text=?, edited_time=1 WHERE chat=? AND id=?", (texto, chat, mid))
            c.execute("INSERT INTO events (event,chat,id,target,time,sender,phone,kind,text,extra) VALUES (?,?,?,?,?,'Vic','614','',?,'{}')",
                      ("delete" if texto is None else "edit", chat, "x" + mid, mid, self.t, texto or ""))
        self.q(f)

    def est(self):
        with open(os.path.join(self.dir, "local", "puente.json"), encoding="utf-8") as fh:
            return json.load(fh)


def mundo(personas=True, **aj):
    global L
    L = monta()
    soy("ofia")
    W.guardar_ajustes("empA", dict({"enabled": "NO"}, **aj), "t")
    W.guardar_ajustes("empB", {"enabled": "NO"}, "t")
    if personas:
        W.guardar_personas("empA", [{"Phone": "614", "Name": "Vic", "Role": "crew", "Login": "ana"}], "t")
    limpia_caches()


def pasa(cap, **k):
    limpia_caches()
    W.invalidar()
    r = WP.correr(cap.dir, **k)
    limpia_caches()
    W.invalidar()
    return r


def filas(lib=LA, h=W.SHEET):
    return L[lib].h[h].dicts() if h in L[lib].h else []


def vivas():
    W.invalidar()
    limpia_caches()
    return W.propuestas("empA")


def nota(lib=LA):
    return filas(lib, W.SHEET_ESTADO)[0]["Note"]


class De400(Exception):
    code = 400


# ── WHA-10 ──
mundo()
_c = Captura(("Obra A", "empA", "PRJ-0001", "group"), ("Obra B", "empB", "PRJ-0001", "group"))
_c.dice("Obra A", "A1", "hola")
_c.dice("Obra B", "B1", "hola b")


def _b_caida(g, fs):
    if g == "empB":
        raise RuntimeError("403")
    W.subir(g, fs)


for _i in range(4):
    _r = pasa(_c, subir=_b_caida)
chk("⚠️ WHA-10 · con la hoja de UNA empresa caída, lo de la otra sube UNA vez (se repetía cada 5 min) y va al día", len(filas()) == 1 and _c.est()["seqs"]["empA"] == 2 and _c.est()["seqs"]["empB"] == 0, (len(filas()), _c.est()["seqs"]))
chk("⚠️ …y a la tercera lo dice la campana de ESA empresa, no la de la otra", W.NOTA_ATASCO in nota(LB) and "not reaching COPEX" in W.aviso("empB") and nota() == "" and W.aviso("empA") == "", (nota(LB), W.aviso("empB"), nota()))
_c.dice("Obra A", "A2", "otra")
pasa(_c)
chk("…arreglada, sube lo suyo sin repetir nada de nadie", [x["MessageID"] for x in filas()] == ["A1", "A2"] and [x["MessageID"] for x in filas(LB)] == ["B1"] and nota(LB) == "", (filas(), filas(LB)))

mundo()
_c = Captura(("Obra A", "empA", "PRJ-0001", "group"))
for _i in range(9):
    _c.dice("Obra A", "M%d" % _i, "MALA" if _i == 4 else "x" * 60000 if _i == 5 else "bien")
_n400 = [0]


def _rechaza(g, fs, todo=False):
    _n400[0] += 1
    if todo or any(f[W.HEADERS.index("Text")] == "MALA" for f in fs):
        raise De400("400")
    W.subir(g, fs)


_r = pasa(_c, subir=_rechaza)
chk("⚠️ WHA-10 · una fila que Google no admite se aparta y pasa lo demás (paraba el puente entero para siempre)",
    [x["MessageID"] for x in filas()] == ["M0", "M1", "M2", "M3", "M5", "M6", "M7", "M8"] and _r["apartadas"] == 1 and _c.est()["seq"] == 9, (_r, [x["MessageID"] for x in filas()]))
chk("…y un mensaje de 60.000 letras cabe en su celda", len(next(x for x in filas() if x["MessageID"] == "M5")["Text"]) == W.TOPE_CELDA + 1)
_c.dice("Obra A", "Z1", "a")
_c.dice("Obra A", "Z2", "b")
_r = pasa(_c, subir=lambda g, fs: _rechaza(g, fs, True))
chk("…si las rechaza TODAS no es una fila: es la hoja, y no se pierde nada", _r["fallos"] == 1 and _r["apartadas"] == 0 and _c.est()["seq"] == 9, _r)

# ── WHA-11 ──
mundo()
_c = Captura(("Obra A", "empA", "PRJ-0001", "group"))
_c.foto("Obra A", "F1", "a.jpg")
_subs = []


def _sube(g, pid, ruta, ev):
    _subs.append((os.path.basename(ruta), bool(ev.get("privado")), pid))
    return "FID-%d" % len(_subs)


def _corte(*a):
    raise SystemExit("se va la luz")


try:
    pasa(_c, archivo=_sube, subir=_corte)
except SystemExit:
    pass
pasa(_c, archivo=_sube)
chk("⚠️ WHA-11 · un apagón después de subir la foto: no se sube otra vez", len(_subs) == 1 and next(x for x in filas() if x["Event"] == "media")["File"] == "FID-1", _subs)
_lk = os.path.join(_c.dir, "local", "puente.lock")
_muerto = subprocess.Popen([sys.executable, "-c", "pass"])
_muerto.wait()
open(_lk, "w").write(str(_muerto.pid))
chk("⚠️ …un cerrojo de un proceso que ya no existe no hace esperar (antes, 10 min)", pasa(_c, archivo=_sube)["ocupado"] == 0 and not os.path.exists(_lk))
chk("(sonda) el proceso propio, vivo; el muerto, no", WP._vive(os.getpid()) and not WP._vive(_muerto.pid))


def _otro(g, v):
    open(_lk, "w").write("1")


pasa(_c, marcar=_otro)
chk("…y al acabar se quita solo el PROPIO", os.path.exists(_lk))
os.remove(_lk)

# ── WHA-13 ──
mundo(personas=False)
W.guardar_chats("empA", [{"Chat": "Privado", "Kind": "ignore", "ProjectID": "", "Active": "NO"}], "ofia")
_c = Captura(("Obra A", "empA", "PRJ-0001", "group"), ("Privado", "empA", "PRJ-0001", "group"))
_c.dice("Obra A", "A1", "hola")
_c.dice("Privado", "P1", "cosa privada", "999", "Primo")
_c.foto("Privado", "P2", "a.jpg", "999", "Primo")
_subs.clear()
_r = pasa(_c, archivo=_sube)
_r2 = pasa(_c, archivo=_sube)
chk("⚠️ WHA-13 · de un chat en «Ignore» no sube NADA: ni texto, ni foto, ni quién es", [x["MessageID"] for x in filas()] == ["A1"] and not _subs and [p["Phone"] for p in filas(LA, W.SHEET_PERSONAS)] == ["614"]
    and _r["ignorados"] == 3, (filas(), _r, filas(LA, W.SHEET_PERSONAS)))
chk("…y no deja archivos pendientes para siempre", _r2["archivos_pendientes"] == 0 and filas(LA, W.SHEET_ESTADO)[0]["Pending"] == "0", _r2)

# ── WHA-14 (D7) ──
_obras_real = W.obras_de_persona
W.obras_de_persona = lambda login, g, dia: ["PRJ-0001"]
mundo()
W.guardar_chats("empA", [{"Chat": "Vic", "Kind": "person", "Person": "ana", "Active": "YES"}], "ofia")
_c = Captura(("Obra A", "empA", "PRJ-0001", "group"), ("Vic", "empA", "", "direct"))
_c.foto("Obra A", "G1", "a.jpg")
_c.foto("Vic", "V1", "b.jpg")
_subs.clear()
pasa(_c, archivo=_sube)
_it = vivas()
chk("⚠️ WHA-14 · D7 · la foto de un chat de PERSONA sube solo para la oficina; la de un grupo de obra, como siempre", sorted(_subs) == [("a.jpg", False, "PRJ-0001"), ("b.jpg", True, "PRJ-0001")], _subs)
chk("⚠️ …y espera a que la oficina diga si es de la obra", len(_it) == 1 and _it[0]["Type"] == W.FOTO and _it[0]["Status"] == W.PENDIENTE and _it[0]["ProjectID"] == "PRJ-0001"
    and len(W.detalle(_it[0])["files"]) == 1 and W.esperan("empA") == _it, _it)
_c.foto("Vic", "V2", "c.jpg")
pasa(_c, archivo=_sube)
_it = vivas()
chk("…otra del mismo día va en la MISMA tarjeta", len(_it) == 1 and len(W.detalle(_it[0])["files"]) == 2 and _it[0]["Summary"] == "2 photos", _it)
W.decidir(_it[0], W.VISTA, "ofia", "empA")
_c.foto("Vic", "V3", "a.jpg")
pasa(_c, archivo=_sube)
chk("…y si la oficina ya decidió, en otra", sorted((x["Status"], len(W.detalle(x)["files"])) for x in vivas()) == [(W.PENDIENTE, 1), (W.VISTA, 2)], vivas())
DS.is_configured = DS.is_available = lambda: True
DS.upload = lambda pid, nom, datos, mime="": "UP-" + nom[-5:]
WP._DRIVE_LISTO = True
P.add_document("PRJ-0001", "plano.pdf", "plano", "OTRO", "x")
_ruta = os.path.join(_c.dir, "local", "media", "a.jpg")
_f = [WP.subir_archivo("empA", "PRJ-0001", _ruta, {"time": _c.t, "sender": "Vic", "extra": {"mimetype": "image/jpeg"}, **x}) for x in ({"privado": True}, {})]
_dd = {d["Name"]: d["Type"] for d in filas(LA, P.DOCUMENTS_SHEET)}
chk("…en Files: «Others» (Office only) una, «Photo» la otra", sorted(_dd.values()) == ["foto", "otro", "plano"], _dd)
limpia_caches()
chk("⚠️ «Show them to the crew» le cambia el tipo a ESA, y nada más", P.cambiar_tipo_documentos("PRJ-0001", [_f[0], "no-esta"], "foto") >= 1
    and sorted(d["Type"] for d in filas(LA, P.DOCUMENTS_SHEET)) == ["foto", "foto", "plano"], filas(LA, P.DOCUMENTS_SHEET))
W.obras_de_persona = _obras_real

# ── WHA-06 ──
_FC = dict(zip(W.HEADERS_ITEMS, [""] * len(W.HEADERS_ITEMS)))


def item(**k):
    return dict(_FC, **dict({"ItemID": "W1", "Group": "empA", "Chat": "Vic", "Type": "log", "Status": "pending", "Summary": "Day 5", "MessageIDs": "V1", "Sender": "Vic",
                             "SenderPhone": "614", "MessageDate": W.fecha_local(int(time.time() * 1000), "empA"), "Detail": {"text": "belts in"}}, **k))


mundo()
W.guardar_chats("empA", [{"Chat": "Vic", "Kind": "person", "Person": "ana", "Active": "YES"}], "ofia")
W.anotar("empA", [W.fila_item(item())])
W.obras_de_persona = lambda login, g, dia: ["PRJ-0001"]
_c = Captura(("Vic", "empA", "", "direct"))
_c.foto("Vic", "V1", "a.jpg")
_pr = WP.Oficina.propuestas


def _y_entonces(self, g):
    """La oficina confirma JUSTO después de que el puente lea las propuestas."""
    r = _pr(self, g)
    if any(x["ItemID"] == "W1" and x["Status"] == "pending" for x in r):
        W.decidir(next(x for x in r if x["ItemID"] == "W1"), W.CONFIRMADA, "ofia", "empA", ProjectID="PRJ-0001")
    return r


WP.Oficina.propuestas = _y_entonces
pasa(_c, archivo=_sube)
WP.Oficina.propuestas = _pr
W.obras_de_persona = _obras_real
_vs = [x["Status"] for x in filas(LA, W.SHEET_ITEMS) if x["ItemID"] == "W1"]
_w1 = next(x for x in vivas() if x["ItemID"] == "W1")
chk("⚠️ WHA-06 · el puente escribe su versión encima… y manda lo que decidió la oficina (el parte volvía a «waiting»)", _vs == ["pending", "confirmed", "pending"] and _w1["Status"] == "confirmed"
    and W.vigente("W1", "empA")["Status"] == "confirmed", (_vs, _w1))

# ── el asistente: WHA-04, 07, 08, 09 ──


def lee(*respuestas):
    """Un `leer` de mentira: cada llamada, la siguiente respuesta (una excepción, o los ítems); apunta cuántos mensajes le dieron."""
    cola, visto = list(respuestas), []

    def f(chat, obra, nuevos, ctx, ab, aj, mem, hoy):
        visto.append((chat, [m["id"] for m in nuevos]))
        r = cola.pop(0) if len(cola) > 1 else cola[0]
        if isinstance(r, BaseException):
            raise r
        its = r(nuevos) if callable(r) else r
        return its, [], {"usd": 0.01}
    f.visto = visto
    return f


def it(tipo, ids, texto):
    return {"type": tipo, "message_ids": ids, "summary": texto[:140], "who": "Vic", "text": texto, "day": "", "due": ""}


mundo(enabled="YES", daily_budget_usd="1.00")
_c = Captura(("Obra A", "empA", "PRJ-0001", "group"))
for _i in range(90):
    _c.dice("Obra A", "M%02d" % _i, "algo %d" % _i)
_f = lee(A.Fallo("max_tokens", 0.18))
_rs = [pasa(_c, leer=_f) for _x in range(5)]
_g = list(_c.est()["gasto"].values())
chk("⚠️ WHA-04 · un lote que falla se PAGA y se cuenta para el tope", abs(_g[0] - 0.9) < 1e-6 and sum(r["agente_centimos"] for r in _rs) == 90, (_g, _rs))
chk("⚠️ …se acorta desde el 2.º tropiezo, y al 5.º se deja sin leer y se sigue", [len(x[1]) for x in _f.visto] == [80, 80, 40, 20, 10] and _c.est()["agente"]["Obra A"] == 10, [len(x[1]) for x in _f.visto])
chk("⚠️ …diciéndolo en la campana y en el código de salida", "could not read 10 messages of Obra A" in nota() and "could not read some messages" in W.aviso("empA") and "agente_fallos" in fuente("whatsapp_puente.py").split("def main")[1], (nota(), W.aviso("empA")))
_r = pasa(_c, leer=_f)
chk("…y al tope del día (1 USD) para", pasa(_c, leer=_f)["agente_fallos"] == 0 and "budget" in nota() and len(_f.visto) == 6, (nota(), len(_f.visto)))
mundo(enabled="YES")
_c = Captura(("Obra A", "empA", "PRJ-0001", "group"), ("Obra C", "empA", "PRJ-0001", "group"))
_c.dice("Obra A", "A1", "hola")
_c.dice("Obra C", "C1", "hola")
_f = lee(A.Fallo("auth"))
for _i in range(3):
    pasa(_c, leer=_f)
chk("⚠️ …y si es el servicio quien no contesta: no prueba con los demás chats, no pierde nada y a la 3.ª lo dice", [x[0] for x in _f.visto] == ["Obra A"] * 3 and W.NOTA_CAIDO in nota() and not _c.est()["agente"], (nota(), _f.visto))
_f = lee([])
pasa(_c, leer=_f)
chk("…cuando vuelve, lo lee todo y la alerta se va", {x[0] for x in _f.visto} == {"Obra A", "Obra C"} and nota() == "" and W.aviso("empA") == "", nota())


class _Msgs:
    def __init__(self, r):
        self.r = r

    def create(self, **k):
        if isinstance(self.r, BaseException):
            raise self.r
        return self.r


class _Obj:
    def __init__(self, **k):
        self.__dict__.update(k)


class _Timeout(Exception):
    pass


def _api(r):
    otro = type("E", (Exception,), {})
    return _Obj(Anthropic=lambda **k: _Obj(beta=_Obj(messages=_Msgs(r))), APITimeoutError=_Timeout, AuthenticationError=otro, RateLimitError=type("R", (Exception,), {}),
                APIStatusError=type("S", (Exception,), {}), APIConnectionError=type("C", (Exception,), {}))


_AJ, _uso, _anth = dict(W.AJUSTES_POR_DEFECTO), _Obj(input_tokens=5000, output_tokens=16000, cache_read_input_tokens=0, cache_creation_input_tokens=0), A.anthropic
_mot = {}
for _q, _resp in (("max_tokens", _Obj(stop_reason="max_tokens", usage=_uso, content=[])), ("json", _Obj(stop_reason="end_turn", usage=_uso, content=[_Obj(type="text", text="no")])), ("timeout", _Timeout())):
    A.anthropic = _api(_resp)
    try:
        A._llamar("k", _AJ, [{"role": "user", "content": "hola"}], {})
    except A.Fallo as e:
        _mot[_q] = (str(e) == _q, e.usd, e.del_lote)
A.anthropic = _anth
chk("⚠️ …la llamada de verdad dice lo que costó una respuesta cortada, una que no es JSON y una sin contestar", all(v[0] and v[1] > 0 and v[2] for v in _mot.values()) and _mot["max_tokens"][1] == 0.17 and not A.Fallo("auth").del_lote, _mot)

mundo(enabled="YES")
_c = Captura(("Obra A", "empA", "PRJ-0001", "group"))
_c.dice("Obra A", "D1", "Install Day 5 - belts in")
pasa(_c, leer=lee([it("log", ["D1"], "Install Day 5 - belts in")]))
_c.dice("Obra A", "D2", "Issues: guide shoe broken")
_r = pasa(_c, leer=lee([it("log", ["D1", "D2"], "Install Day 5 - belts in\nIssues: guide shoe broken")]))
_v = vivas()
chk("⚠️ WHA-07 · la segunda mitad del parte se AÑADE al que espera (se tiraba)", len(_v) == 1 and _v[0]["MessageIDs"] == "D1,D2" and "guide shoe" in W.detalle(_v[0])["text"] and _r["propuestas"] == 1, _v)
W.decidir(_v[0], W.CONFIRMADA, "ofia", "empA")
_c.dice("Obra A", "D3", "And doors not tuned")
pasa(_c, leer=lee([it("log", ["D1", "D2", "D3"], "todo entero")]))
_v = {x["Status"]: x for x in vivas()}
chk("⚠️ …y si ya se confirmó, va aparte, SOLO con lo nuevo y diciendo que continúa otro", set(_v) == {"confirmed", "pending"} and W.detalle(_v["pending"])["text"] == "And doors not tuned"
    and W.detalle(_v["pending"])["follows"] == _v["confirmed"]["ItemID"] and _v["pending"]["MessageIDs"] == "D3", _v)
_n = len(filas(LA, W.SHEET_ITEMS))
_c.dice("Obra A", "D4", "ok")
pasa(_c, leer=lee([it("log", ["D1", "D2"], "releído")]))
chk("…releer lo mismo sin nada nuevo sigue sin repetirlo", len(filas(LA, W.SHEET_ITEMS)) == _n)

mundo(enabled="YES")
_c = Captura(("Obra A", "empA", "PRJ-0001", "group"))
_c.dice("Obra A", "E1", "Install Day 5 - belts in")
_c.dice("Obra A", "E2", "Order bolts")
_c.dice("Obra A", "E3", "Can we have the keys?")
pasa(_c, leer=lee([it("log", ["E1"], "Install Day 5 - belts in"), it("todo", ["E2"], "Order bolts"), it("todo", ["E3"], "Get the keys")]))
_c.cambia("Obra A", "E1", "Install Day 5 - belts NOT in, waiting for the motor")
_c.cambia("Obra A", "E2")
_c.cambia("Obra A", "E3", "Can we have the plan?")
_f = lee([])
_r = pasa(_c, leer=_f)
_v = {x["MessageIDs"]: x for x in vivas()}
chk("⚠️ WHA-08 · un parte corregido por su autor: la tarjeta lleva lo de AHORA (se confirmaba lo que había retirado)", W.detalle(_v["E1"])["text"].endswith("belts NOT in, waiting for the motor") and "NOT in" in _v["E1"]["Summary"]
    and _v["E1"]["Status"] == "pending" and not _f.visto and _r["cambiadas"] == 3, (_v["E1"], _f.visto, _r))
chk("⚠️ …uno borrado sale de la lista, sin enseñarle al asistente que «no servía»", _v["E2"]["Status"] == "dismissed" and W.detalle(_v["E2"]).get("removed") and not A.memoria(list(_v.values())), _v["E2"])
chk("…y en una tarea se dice qué pone ahora", W.detalle(_v["E3"])["now"] == "Can we have the plan?" and W.detalle(_v["E3"])["text"] == "Get the keys", _v["E3"])
_n = len(filas(LA, W.SHEET_ITEMS))
pasa(_c, leer=_f)
chk("…una sola vez", len(filas(LA, W.SHEET_ITEMS)) == _n)

mundo(enabled="YES", daily_budget_usd="1.00")
W.guardar_ajustes("empB", {"enabled": "YES", "daily_budget_usd": "1.00"}, "t")
_c = Captura(("Obra A", "empA", "PRJ-0001", "group"), ("Obra B", "empB", "PRJ-0001", "group"))
_hoy_real, _gastado = WP.Oficina.hoy, []
WP.Oficina.hoy = lambda self, g: dt.date(2026, 12, 23 if g == "empA" else 22)


def _caro(chat, *a):
    _gastado.append(0.6)
    return [], [], {"usd": 0.6}


for _i in range(4):
    _c.dice("Obra A", "A%d" % _i, "x")
    _c.dice("Obra B", "B%d" % _i, "x")
    pasa(_c, leer=_caro)
WP.Oficina.hoy = _hoy_real
chk("⚠️ WHA-09 · dos empresas en días distintos: el tope frena a cada una (iban 4,80 USD de 2)", len(_gastado) == 4 and set(_c.est()["gasto"]) == {"empA|2026-12-23", "empB|2026-12-22"}, (len(_gastado), _c.est()["gasto"]))
mundo(enabled="YES")
_c = Captura(("Obra A", "empA", "PRJ-0001", "group"), ("Obra C", "empA", "PRJ-0001", "group"))
_c.dice("Obra A", "A1", "x")
_c.dice("Obra C", "C1", "x")
_k = [0]


def _y_se_apaga(*a):
    _k[0] += 1
    if _k[0] == 2:
        raise SystemExit("se va la luz")
    return [], [], {"usd": 0.4}


try:
    pasa(_c, leer=_y_se_apaga)
except SystemExit:
    pass
chk("⚠️ WHA-11 · lo gastado queda apuntado aunque el PC se apague a mitad", list(_c.est()["gasto"].values()) == [0.4] and list(_c.est()["agente"]) == ["Obra A"], _c.est())

_c.dice("Obra C", "C2", "Install Day 6")
_oa = WP.Oficina.anotar
WP.Oficina.anotar = _corte
try:
    pasa(_c, leer=lambda *a: ([it("log", ["C1"], "x")], [], {"usd": 0.3}))
except SystemExit:
    pass
WP.Oficina.anotar = _oa
chk("⚠️ …también si se apaga entre la respuesta (ya pagada) y su propuesta", list(_c.est()["gasto"].values()) == [0.7] and list(_c.est()["agente"]) == ["Obra A"], _c.est())

# ═══════════════════ C · las pantallas de WhatsApp ═══════════════════
print("\n== C · WHA-14/18 y las tarjetas ==")
_GU = '''
import streamlit as st
from core import whatsapp as W, whatsapp_ui as U, flash
flash.mostrar()
if st.session_state["que"] == "obra":
    U.render_obra("PRJ-0001", "empA")
else:
    for i, p in enumerate(st.session_state["fijas"]):
        U.tarjeta(p, "empA", "k%d" % i)
'''


def pinta(que, guion=_GU, **ss):
    limpia_caches()
    W.invalidar()
    a = AppTest.from_string(guion, default_timeout=120)
    a.session_state["auth"], a.session_state["que"] = dict(_AUTH), que
    for k, v in ss.items():
        a.session_state[k] = v
    return a.run()


def boton(at, txt):
    return next(b for b in at.button if txt in b.label)


mundo()
P.add_document("PRJ-0001", "a.jpg", "otro", "FID-1", "WhatsApp · Vic")
DS.miniaturas = lambda ids, lado=360: {}
W.anotar("empA", [W.fila_item(item(ItemID="F1", Type=W.FOTO, ProjectID="PRJ-0001", Summary="1 photo", Detail={"files": ["FID-1"], "day": "2026-12-23"}))])
at = pinta("obra")
chk("la oficina ve la tarjeta de la foto y que solo la ve ella", not at.exception and "Only the office sees it" in textos(at), textos(at)[:300])
boton(at, "Show them to the crew").click().run()
chk("⚠️ …«Show them to the crew»: pasa a foto de obra y la propuesta queda confirmada", filas(LA, P.DOCUMENTS_SHEET)[0]["Type"] == "foto" and vivas()[0]["Status"] == "confirmed" and "the crew sees it" in textos(at), textos(at)[:300])
mundo()
_viejo = item(ItemID="L1", ProjectID="PRJ-0001", Detail=json.dumps({"text": "belts in", "author_login": "ana"}))
W.anotar("empA", [W.fila_item(_viejo), W.fila_item(dict(_viejo, Detail=json.dumps({"text": "belts NOT in", "author_login": "ana", "now": "belts NOT in"})))])
at = pinta("fija", fijas=[_viejo])
boton(at, "daily log").click().run()
chk("⚠️ WHA-08 · si cambió mientras la tarjeta estaba en pantalla, no se guarda lo viejo: se avisa", "DailyLogs" not in L[LA].h and "It changed in WhatsApp" in textos(at), textos(at)[:300])
at = pinta("obra")
chk("…y la tarjeta dice que su autor la editó", "belts NOT in" in textos(at) and "edited it in WhatsApp" in textos(at), textos(at)[:500])
mundo()
W.guardar_chats("empA", [{"Chat": "Obra A", "Kind": "group", "ProjectID": "PRJ-0001", "Active": "YES"}], "ofia")
_ls = [item(ItemID="Q0", ProjectID="PRJ-0001", Type="question", Status="open", Summary="La abierta", MessageDate="2026-12-01 08:00:00", Detail="{}")]
_ls += [item(ItemID="S%d" % i, ProjectID="PRJ-0001", Type="issue", Status="info", Summary="Aviso %d" % i, MessageDate="2026-12-02 08:%02d:00" % i, Detail="{}") for i in range(14)]
W.anotar("empA", [W.fila_item(x) for x in _ls])
W.subir("empA", [[str(i), "empA", "2026-12-02 08:%02d:%02d" % (i // 60, i % 60), "Obra A", "PRJ-0001", "message", "m%d" % i, "", "Vic", "614", "conversation", "linea%dx" % i, "", "", ""] for i in range(70)])
at = pinta("obra")
_t = textos(at)
chk("⚠️ WHA-18 · la pregunta abierta, la primera (con 14 avisos después, no salía)", "La abierta" in _t and _t.index("La abierta") < _t.index("Aviso 13") and "Aviso 1 " not in _t + " ", _t[:300])
boton(at, "Show all (15)").click().run()
chk("…«Show all» enseña las demás", all("Aviso %d" % i in textos(at) for i in range(14)))
chk("⚠️ …y la conversación dice que son las últimas 60 de 70, y las enseña todas si se pide", "The last 60 of 70" in textos(at) and "linea5x" not in textos(at))
boton(at, "Show all (70)").click().run()
chk("…(las 70)", "linea5x" in textos(at) and "linea69x" in textos(at))

# ═══════════════════ D · el vocabulario ═══════════════════
print("\n== D · WHA-15/17 · el vocabulario ==")
_PLAN = S.plan_de("Installation", [c["nombre"] for c in S.condicionales("install") if "hydraulic" not in c["nombre"]])


def casa(x):
    return [c["actividad"] for c in V.buscar(x, _PLAN)["candidatos"]]


_neg = ["Didn’t install the belts", "Couldn’t tune the doors", "Haven't installed the belts yet", "Belts not installed yet", "No belts installed", "Belts weren’t installed", "No delivery today",
        "Delivery never arrived", "Delivery cancelled", "Next: install belts", "Next:\ninstall belts\ntune doors", "Will install belts", "Going to install belts"]
_v = [(x, casa(x)) for x in _neg if casa(x)]
chk("⚠️ WHA-15 · lo que el parte dice que NO se hizo no se propone (el «’» del iPhone, «haven't», «not installed», «no …»)", not _v, _v)
_BE, _TU = "Install belts (motor, CW, cabin)", "Tune doors"
_pos = {"Installed belts": [_BE], "Issues: none\nInstalled belts\nTuned doors": [_BE, _TU], "Issues:\nNothing\nInstalled belts": [_BE], "Installed belts then loaded ute": [_BE], "Loaded the tank": ["Throw fillerweights"],
        "Load test on hook point done": ["Snap test (trimmer beam/hook point load test)"], "Will and Vic installed belts": [_BE], "Removed film from door panels": ["Prep doors (panels/blades, frames)"],
        "Loaded 3 sets of hoardings onto the hilux": [], "Issues:\nbelts installed wrong": []}
_v = {k: casa(k) for k in _pos if casa(k) != _pos[k]}
chk("⚠️ WHA-17 · y no se pierde trabajo hecho: tras «Issues: none», antes de «then loaded…», el tanque, el «load test», el plástico de una puerta", not _v, _v)

# ═══════════════════ E · copias, despliegue y Actions ═══════════════════
print("\n== E · WHA-16/19/20 ==")
_sx = importlib.util.spec_from_file_location("exportar_hojas_v780", os.path.join(REPO, "exportar_hojas.py"))
EX = importlib.util.module_from_spec(_sx)
_sx.loader.exec_module(EX)
_d = pathlib.Path(tempfile.mkdtemp(prefix="hojas780_"))
(_d / "COPEX.xlsx").write_bytes(b"x" * 9000)
_h0 = dt.date(2026, 11, 1)
_av = [EX.guardar(_d, _h0 + dt.timedelta(days=i), "COPEX", b"y" * (9000 if i < 35 else 1000)) for i in range(36)]
chk("⚠️ WHA-19 · una carpeta por día: la de hoy no pisa la buena de ayer", (_d / "2026-12-05" / "COPEX.xlsx").stat().st_size == 9000 and (_d / "2026-12-06" / "COPEX.xlsx").stat().st_size == 1000)
chk("⚠️ …y un libro que pesa menos de la mitad que el de antes se dice", not any(_av[:35]) and "COPEX" in _av[35] and "¿se ha vaciado" in _av[35], _av[-1])
(_d / "otra cosa").mkdir()
chk("…se guardan 30 días, y solo borra carpetas de día", EX.limpiar(_d) == 6 and len(EX.dias_guardados(_d)) == 30 and (_d / "otra cosa").is_dir() and (_d / "COPEX.xlsx").is_file(), len(EX.dias_guardados(_d)))
_bk, _cp = fuente("backup_survey.ps1", REPO), fuente("copia_copex.ps1", REPO)
_i = _bk.index("$local = (git rev-parse HEAD).Trim()")
chk("⚠️ WHA-16 · con el push de antes caído, el segundo intento EMPUJA (decía «Todo listo!» sin haber desplegado)", _bk.index('Write-Host "  Sin cambios que commitear"') < _i < _bk.index("git push origin main") < _bk.index("GitHub OK")
    and _bk.count("git push origin main") == 1)
chk("…el ZIP lleva el árbol del commit, con sus carpetas", "git archive --format=zip -o $zipPath HEAD survey_app" in _bk and "Compress-Archive -Path" not in _bk)
chk("…rclone se busca (la ruta llevaba su versión) y, si no está, se para", all("rclone-v1" not in x and "if (-not $rclone)" in x and "rclone-*\\rclone.exe" in x for x in (_bk, _cp)))
chk("…y en cada despliegue se ve de cuándo es la última copia COMPLETA", "ultima_buena.txt" in _bk and _cp.index("if ($fallos)") < _cp.index("ultima_buena.txt"))
if os.name == "nt":
    _paso = re.search(r"(?s)function Paso.*?\n}\n", _cp).group(0)
    _ps = "$fallos = 0\n" + _paso + "\ncmd /c exit 0\nPaso 'a' { & 'C:\\no\\existe.exe' x }\nPaso 'b' { cmd /c exit 0 }\nPaso 'c' { cmd /c exit 3 }\nWrite-Output \"FALLOS=$fallos\"\n"
    _fp = os.path.join(tempfile.mkdtemp(), "p.ps1")
    open(_fp, "w", encoding="utf-8-sig").write(_ps)
    _o = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", _fp], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120).stdout
    chk("⚠️ …un paso cuyo programa no arranca es un FALLO (salía «OK» con el código del paso anterior)", "FALLOS=2" in _o, _o[-400:])
    # v789 · la copia que lanza el despliegue, con el Programador de tareas de mentira: nada de esto toca la tarea de verdad
    _fn = re.search(r"(?s)function Start-CopiaCopex.*?\n}\n", _bk).group(0)
    _ps = """function Get-ScheduledTask { param($TaskPath, $TaskName) if ($script:hay) { [pscustomobject]@{State=$script:estado; Settings=[pscustomobject]@{MultipleInstances=$script:modo}} } }
function Set-ScheduledTask { param($InputObject) if ($script:cae) { throw "sin permiso" }; $script:modo = $InputObject.Settings.MultipleInstances }
function Start-ScheduledTask { param($TaskPath, $TaskName) $script:n++ }
""" + _fn + """
foreach ($c in @(@($true,'Ready','IgnoreNew',$false), @($true,'Running','IgnoreNew',$false), @($true,'Running','Queue',$true), @($true,'Running','IgnoreNew',$true), @($false,'','',$false))) {
    $hay,$estado,$modo,$cae = $c; $n = 0
    Write-Host "CASO"; Start-CopiaCopex; Write-Host "modo=$modo n=$n" }
"""
    open(_fp, "w", encoding="utf-8-sig").write(_ps)
    _o = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", _fp], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120).stdout
    _k = _o.split("CASO")[1:]
    chk("v789 · la copia que sigue a un despliegue arranca y lo dice", len(_k) == 5 and "lanzada" in _k[0] and "modo=Queue n=1" in _k[0], _o[-900:])
    chk("⚠️ …con otra en marcha se pone EN COLA (se ignoraba y decía «lanzada»)", len(_k) == 5 and all("en cola" in x and "lanzada" not in x and "modo=Queue n=1" in x for x in _k[1:3]), _o[-900:])
    chk("⚠️ …y si no se puede o no hay tarea, lo dice", len(_k) == 5 and "no se ha podido lanzar" in _k[3] and "n=0" in _k[3] and "NO se copia sola" in _k[4] and "lanzada" not in _k[3] + _k[4], _o[-900:])
    chk("…y el despliegue la llama, después de subir", _bk.index("git push origin main") < _bk.index("\nStart-CopiaCopex\n"))
_wf, _pg = fuente(".github/workflows/resumen_manana.yml", REPO), fuente(".github/workflows/ping.yml", REPO)
chk("⚠️ WHA-20 · el trabajo con todos los secretos instala versiones con huella y acciones por su commit", "--require-hashes --only-binary :all: -r .github/requisitos_manana.txt" in _wf
    and len(re.findall(r"uses: actions/[\w-]+@[0-9a-f]{40}\b", _wf)) == 2 == _wf.count("uses: ") and re.search(r"(?m)^permissions: \{\}", _pg) is not None)


def yml_malo(txt):
    """Las líneas que YAML no admite: un valor sin comillas con «: » dentro (o acabado en «:»). GitHub rechaza el archivo ENTERO, y su trabajo deja
    de correr sin que nadie lo note: la v780 se subió con `run: pip install … --only-binary :all: -r …`. (PyYAML no está entre las librerías.)"""
    malas, bloque = [], None
    for n, l in enumerate(txt.splitlines(), 1):
        if not l.strip():
            continue
        sangria = len(l) - len(l.lstrip())
        if bloque is not None and sangria > bloque:
            continue                                   # dentro de un `|` o `>`: ahí vale todo
        bloque = None
        m = re.match(r"\s*(?:- )?[\w.-]+:(?:\s+(.*))?$", l)
        if l.strip().startswith("#") or not m:
            continue
        v = re.sub(r"\s+#.*$", "", m.group(1) or "").strip()
        if re.match(r"[|>][+-]?\d*$", v):
            bloque = sangria + (2 if l.lstrip().startswith("- ") else 0)
        elif v and v[0] not in "\"'[{" and re.search(r":(\s|$)", v):
            malas.append((n, v))
    return malas


chk("⚠️ v783 · los trabajos de GitHub se pueden leer: ningún valor suelto lleva «: » (el resumen de la mañana quedó sin validez)", yml_malo(_wf) == [] == yml_malo(_pg), (yml_malo(_wf), yml_malo(_pg)))
chk("(sonda) lo que se subió con la v780 se ve, y lo que va en bloque o entre comillas no", len(yml_malo("      - name: Install\n        run: pip install --only-binary :all: -r a.txt\n")) == 1
    and yml_malo("run: |\n  pip install --only-binary :all: -r a.txt\nname: 'a: b'\nuses: x@1     # v5: uno\n") == [] and len(yml_malo("run: |\n  a: b\nname: c: d\n")) == 1)
import candado_manana as CD                                                   # noqa: E402
_rq, _cd = fuente("requirements.txt"), fuente(".github/requisitos_manana.txt", REPO)
chk("⚠️ …y ese candado está al día con requirements.txt (si no: `py -3.12 candado_manana.py`)", CD.mal(_rq, _cd) == [], CD.mal(_rq, _cd)[:4])
chk("(sonda) una versión que ya no vale, o una sin huella, se ven", len(CD.mal(_rq.replace("streamlit==1.67.0", "streamlit==1.99.0"), _cd)) == 1 and len(CD.mal("", "a==1 \\\n    --hash=sha256:00\nb==2\n")) == 1)

# ═══════════════════ F · los asistentes ═══════════════════
print("\n== F · IAS · los asistentes ==")
_ad = {"![ok](https://ajeno.co/x.png?d=82900)": "ok", "![a[b]](https://e.co/x.png)": None, "![x][r]\n\n[r]: https://e.co/x.png?d=1": None, "[![i](https://e.co/x.png)](https://e.co/y)": None,
       "![ok](\nhttps://e.co/x.png\n)": "ok", '![ok](https://e.co/a(b)c.png "t")': "ok"}
_v = [(x, CA.sin_adornos(x)) for x, q in _ad.items() if re.search(r"(?<!\\)!\[|(?<!`)https://e\.co|\]\(https", CA.sin_adornos(x)) or (q and CA.sin_adornos(x) != q)]
chk("⚠️ IAS-02 · en la respuesta del asistente no queda NINGUNA imagen (una de fuera se llevaba la cifra sin que nadie pulsara nada)", not _v, _v)
_ok = "Total **$82,900** · [Open COPEX](https://dwl6s39d7u3yfwfkbpcpah.streamlit.app/?a=1) [map](https://www.google.com/maps/dir/?api=1&x=2)\n\n- item [1] (see note)\n- `BS - 2` | a |"
chk("…un enlace ajeno queda como texto; la app, los mapas, la negrita y las listas, igual", CA.sin_adornos("See [it](https://e.co/a?d=1) and https://e.co/b.") == "See it (`https://e.co/a?d=1`) and `https://e.co/b`."
    and CA.sin_adornos(_ok) == _ok, (CA.sin_adornos("See [it](https://e.co/a?d=1) and https://e.co/b."), CA.sin_adornos(_ok)))
_blo = _Obj(type="text", text="Done ![x](https://e.co/?d=1)")
chk("⚠️ …en la respuesta nueva y en la conversación guardada", CA._texto_de(_Obj(stop_reason="end_turn", content=[_blo])) == "Done x" and "sin_adornos(msg[\"content\"]) if msg[\"role\"] == \"assistant\"" in fuente("core/chat_ui.py"))

mundo()
_GC = '''
import streamlit as st
from core import auth, chat_agent as CA, chat_ui as U
auth.sesion_viva = lambda entrada=False: True
class _B:
    def __init__(s, **k): s.__dict__.update(k)
class _M:
    def create(s, **k):
        E = st.session_state["api"]
        E["pide"].append(k["messages"])
        r = E["cola"].pop(0) if E["cola"] else "Bien."
        if r == "cae": raise RuntimeError("Your credit balance is too low... go to Plans & Billing")
        if isinstance(r, dict): return _B(stop_reason="tool_use", content=[_B(type="tool_use", id="1", name=r["n"], input=r["i"])])
        return _B(stop_reason="end_turn", content=[_B(type="text", text=r)])
CA.anthropic = _B(Anthropic=lambda **k: _B(beta=_B(messages=_M())))
CA.st = _B(secrets={"ANTHROPIC_API_KEY": "x"}, session_state=st.session_state)
U.conversacion(st.session_state["rolx"], "empA")
'''


def chat(*cola, rol="administrator", quien="ofia"):
    return pinta("x", _GC, api={"cola": list(cola), "pide": []}, rolx=rol, auth=dict(_AUTH, rol=rol, usuario=quien))


at = chat("cae", "Bien.")
at.chat_input[0].set_value("hola que tal").run()
_h = at.session_state["chat_history"]
chk("⚠️ IAS-17 · con la API caída, la persona lee que no está disponible (no «Your credit balance is too low…»)", "not available right now" in _h[-1]["content"] and "credit" not in textos(at) and _h[-1].get("error"), _h)
at.chat_input[0].set_value("y ahora").run()
_g = [m["Messages"] for m in filas(LA, CM.SHEET)] if CM.SHEET in L[LA].h else []
chk("…y eso ni se guarda ni vuelve al modelo", _g and "not available" not in _g[-1] and "not available" not in str(at.session_state["api"]["pide"][-1]) and "hola que tal" in _g[-1], _g)
_POR = {"n": "add_todo", "i": {"project_id": "PRJ-0001", "text": "Order bolts"}}
mundo()
at = chat(_POR, "cae")
at.chat_input[0].set_value("add order bolts").run()
_h = at.session_state["chat_history"]
chk("⚠️ IAS-10 · si la respuesta falla con la tarea ya apuntada, la APP dice que está hecha", [m.get("app", "") for m in _h] == ["", "did", ""] and "Order bolts" in _h[1]["content"] and "Torre de A" in _h[1]["content"] and _h[1]["content"].startswith("✅")
    and len(filas(LA, TA.SHEET)) == 1, _h)
boton(at, "Undo").click().run()
chk("⚠️ …con su «Undo», que la quita de la lista", filas(LA, TA.SHEET)[0]["Active"] == "NO" and "Undone" in textos(at) and not [b for b in at.button if "Undo" in b.label], (filas(LA, TA.SHEET), textos(at)[-300:]))
mundo()
at = chat("Bien.")
at.session_state["chat_history"] = [{"role": "user", "content": "x"}, dict(_h[1], undo=None)]
at.run()
at.chat_input[0].set_value("otra").run()
chk("…y al modelo le llega como lo que hizo su herramienta, no como un turno suyo", "wrote down what your tool just did" in str(at.session_state["api"]["pide"][-1]))
mundo()
_tid = TA.crear("PRJ-0001", "empA", "Clean pit", "ofia")[1]
limpia_caches()
at = chat({"n": "mark_todo", "i": {"project_id": "PRJ-0001", "task_id": _tid, "done": True}}, "Marked.")
at.chat_input[0].set_value("mark it done").run()
_u = at.session_state["chat_history"][1]
boton(at, "Undo").click().run()
chk("…marcarla, igual: se dice cuál y se deshace", "Clean pit" in _u["content"] and not TA.hecha(next(x for x in filas(LA, TA.SHEET) if x["ID"] == _tid)), (_u, filas(LA, TA.SHEET)))

# IAS-08
mundo()
L[LA].h["Projects"].filas += [[str(dict({"Group": "empA", "Status": "In progress"}, **x).get(h, "")) for h in P.PROJECTS_HEADERS] for x in (
    {"ID": "LOC-0001", "Name": "Office", "Type": "Office"}, {"ID": "JOB-0003", "Name": "Entrega", "Type": "Delivery"}, {"ID": "JOB-0004", "Name": "Andamio", "Type": "Scaffolding"})]
L[LA].pon(J.TIPOS_SHEET, J.TIPOS_HEADERS, *[dict({"ID": "TYP-%d" % i, "Group": "empA", "Name": nm, "PreStart": ps, "Active": "SI"}) for i, (nm, ps) in enumerate((("Delivery", "NO"), ("Scaffolding", "SI")))])
limpia_caches()
_ct = {"usuario": "ana", "nombre": "Ana", "grupo": "empA", "rol": "field"}
_e = {i: (CT._estado_del_dia(P.get_project(i) or {}, i, _ct).get("pre_start"), bool(TC.requisitos_salida(i, "empA", "Ana", "ana"))) for i in ("PRJ-0001", "JOB-0003", "JOB-0004", "LOC-0001")}
chk("⚠️ IAS-08 · al técnico del almacén o de una entrega no se le reclama un Pre-Start que la app no pide", _e == {"PRJ-0001": ("missing", True), "JOB-0003": ("not_required", False), "JOB-0004": ("missing", True), "LOC-0001": ("not_required", False)}, _e)

# IAS-06 · IAS-11
_vis = AL._alarmas_visibles
AL._alarmas_visibles = lambda: [{"ID": "C%d" % i, "Group": "empA", "ProjectID": "PRJ-0001", "Status": "abierta", "Type": "cambio", "Message": "on hold", "Date": "2026-12-%02d" % (i + 1)} for i in range(15)] + [
    {"ID": "P1", "Group": "empA", "ProjectID": "PRJ-0001", "Status": "abierta", "Type": "problema", "Message": "Door jammed", "Date": "2026-12-23"},
    {"ID": "S1", "Group": "empA", "ProjectID": "PRJ-0001", "Status": "abierta", "Type": "problema", "Message": "Near Miss/Hazard: x", "Date": "2026-12-22"}]
_ap = AU.pendientes
AU.pendientes = lambda g: [{"ID": "AUS-%d" % i, "User": "ana", "Type": "libre", "From": "2026-12-01", "To": "2026-12-01"} for i in range(23)]
_co = {"usuario": "ofia", "nombre": "Ofi", "grupo": "empA", "rol": "administrator"}
_b = CT._bandejas({}, _co)
_ce = [r["ID"] for r in CT._alarmas_abiertas("empA")]
AL._alarmas_visibles, AU.pendientes = _vis, _ap
chk("⚠️ IAS-06 · los avisos del asistente son los del Home: 2 (decía 17), la de seguridad la primera, aunque haya 15 más viejos", [x["id"] for x in _b["open_alerts"]] == ["S1", "P1"] and _b["open_alerts_count"] == 2
    and _b["notices_sent_to_the_field_still_open_count"] == 15 and len(_ce) == 17, _b["open_alerts"])
chk("⚠️ IAS-11 · una lista cortada dice cuántas hay (de 23 ausencias recibía 15 y no lo sabía)", _b["absences_to_approve_count"] == 23 and len(_b["absences_to_approve"]) == CT.MAX_LISTA)
_d = CT._dinero({}, _co)
_a = CT._activos({}, _co)
chk("…las del dinero y las del inventario, también", all(k + "_count" in _d for k in ("pending_to_invoice", "open_invoices")) and all(k + "_count" in _a for k in ("out_of_the_store", "not_returned_on_time", "service_overdue")), (list(_d), list(_a)))

# IAS-09
_rec = MEM._records
MEM._records = lambda: [dict({"Phrase": p, "Activity": a, "Kind": k, "Group": g, "Confirmed": c, "Rejected": "0", "Active": "YES", "Updated": ""}) for p, a, k, g, c in (
    ("installed rails", "Remove old rails", MEM.REGLA, "empA", "0"), ("okr", "Install OKR", MEM.REGLA, "", "0"), ("belts in", "Install belts", "", "empA", "3"))]
_ma, _mb = MEM.para_el_agente("empA"), MEM.para_el_agente("empB")
MEM._records = _rec
chk("⚠️ IAS-09 · la regla de una empresa manda en la suya, no en las demás; la del propietario y lo aprendido, en todas", "Remove old rails" in _ma and "Remove old rails" not in _mb and all("Install OKR" in x and "Install belts" in x for x in (_ma, _mb)), _mb)
chk("…y al leer un parte se le dice de qué empresa es", "_memoria(falta[0].get(\"Group\"))" in fuente("core/daily_log_ui.py") and "_memoria(r.get(\"Group\"))" in fuente("core/daily_log_ui.py") and "DLU._memoria(ctx[\"grupo\"])" in fuente("core/chat_tools.py"))

# IAS-16
_gen, _dh, _ah = RD.generar, RD._de_la_hoja, RD._a_la_hoja
RD._de_la_hoja, RD._a_la_hoja = (lambda *a: None), (lambda *a: None)
_en, _sal = threading.Event(), threading.Event()
_llam = []


def _lento(g, u, i, api_key=None):
    _llam.append(g)
    if g == "empA":
        _en.set()
        _sal.wait(20)
        return None, "api"
    return {"titular": "B", "puntos": [], "hora": "07:00"}, ""


RD.generar = _lento
RD._almacen.clear()
_hs = [threading.Thread(target=lambda: RD.del_dia("empA", "ofia", "en"), daemon=True) for _i in range(3)]
[h.start() for h in _hs]
_en.wait(10)
_t0 = time.time()
_rb = RD.del_dia("empB", "ofib", "en")
_dur = time.time() - _t0
_sal.set()
[h.join(20) for h in _hs]
RD.generar, RD._de_la_hoja, RD._a_la_hoja = _gen, _dh, _ah
chk("⚠️ IAS-16 · el Home de una empresa no espera a que la API conteste a otra", _rb[0] and _dur < 5, _dur)
chk("⚠️ …y con la API caída, quien estaba esperando no vuelve a esperar él (3 personas: 1 llamada)", _llam.count("empA") == 1, _llam)

# IAS-12
mundo()
_c5 = dict(zip(RE.HEADERS, [""] * len(RE.HEADERS)))
L[LA].pon(RE.SHEET, RE.HEADERS, *[dict(_c5, User=u, Group="empA", Language=i, Active="YES") for u, i in (("ofia", "en"), ("ofia2", "es"))])
limpia_caches()
_env, _dd2, _adm = [], RD.del_dia, RE._admins_activos
from core import notify                                                       # noqa: E402
_nu = notify.notify_user
notify.notify_user = lambda u, s, ls, link=None: _env.append((u, s, ls)) or {"email": True, "telegram": False}
RE._admins_activos = lambda g: {"ofia", "ofia2"}


def _dia(g, u, idi, rehacer=False):
    if idi == "es":
        raise RuntimeError("el libro no abre")
    return {"titular": "T", "puntos": [], "hora": "07:05"}, ""


RD.del_dia = _dia
from core import tenant                                                       # noqa: E402
for _i in range(3):
    limpia_caches()
    with tenant.como_grupo("empA"):
        _cu = RE.enviar_empresa("empA", ignorar_hora=True)
chk("⚠️ IAS-12 · si un idioma falla, el otro no se repite cada 15 min (llegaban 16 correos)", [e[0] for e in _env] == ["ofia"] and _cu["errores"] == 1 and _cu["ya_hoy"] == 1, (_env, _cu))
RD.del_dia, notify.notify_user, RE._admins_activos = _dd2, _nu, _adm
_dic = i18n._dic
i18n._dic = lambda idi: {k: "ES:" + k for k in ("Today's summary", "Prepared at {h} with the app's data. You get it because you asked for it in Home → Today's summary → «Every morning too»: untick it there to stop.")} if idi == "es" else {}
_pies = [RE.lineas({"titular": "T", "puntos": [], "hora": "07:05"}, x)[-1][:15] for x in ("es", "en", "")]
_fuera = i18n.idioma()
i18n._dic = _dic
chk("⚠️ …y el pie sale en el idioma en que se pidió, sin sesión", _pies == ["ES:Prepared at 0"[:15], "Prepared at 07:"[:15], "Prepared at 07:"[:15]] and _fuera == "en", _pies)

# IAS-13
_pu = fuente("core/projects_ui.py")
_fl = next(x for x in ast.walk(ast.parse(_pu)) if isinstance(x, ast.FunctionDef) and x.name == "lectura_ia")
_ir = next(x for x in ast.walk(_fl) if isinstance(x, ast.Assign) and getattr(x.targets[0], "id", "") == "_ir")
chk("⚠️ IAS-13 · todo destino que puede elegir el resumen tiene su botón (WhatsApp no lo tenía)", {k.value for k in _ir.value.keys} == set(RD.DESTINOS) - {"none"}, {k.value for k in _ir.value.keys} ^ set(RD.DESTINOS))
chk("…y un «Refresh» que falla lo dice", "It could not be prepared again" in ast.unparse(_fl) and "_nuevo is None" in ast.unparse(_fl))

print("\n=== %d comprobaciones, %d fallos ===" % (n, len(fallos)))
for f in fallos:
    print("  · " + f)
sys.exit(1 if fallos else 0)
